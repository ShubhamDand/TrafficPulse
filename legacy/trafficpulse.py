"""Time-dependent route search on a synthetic road network."""

import csv
import hashlib
import heapq
import os
import sys
from collections import defaultdict, deque
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from time import perf_counter

WIDTH, HEIGHT = 9, 7
ORIGIN, DESTINATION = (0, 3), (8, 3)
DIRECTIONS = {(1, 0): "RIGHT", (-1, 0): "LEFT", (0, -1): "UP", (0, 1): "DOWN"}
DATA = Path(__file__).resolve().parents[1] / "config/pune_traffic_counts_cleaned_15min.csv"
CAMERA, DATE, DEFAULT_WINDOW = "a2", "2023-01-11", "09:15:00"
WORKERS = max(1, min(4, os.cpu_count() or 1))
_TIMING_OPTIMIZER_CONTEXT = None


def load_profiles():
    profiles = defaultdict(dict)
    with DATA.open(newline="", encoding="utf-8") as stream:
        for row in csv.DictReader(stream):
            if (row["camera_id"], row["date"], row["quality_flags"]) != (CAMERA, DATE, "ok"):
                continue
            profiles[row["interval_start"]][row["camera_direction"]] = (
                int(row["total_vehicles"]) / int(row["observed_seconds"]))
    return {window: rates for window, rates in sorted(profiles.items())
            if rates.keys() == set(DIRECTIONS.values())}


@dataclass(frozen=True)
class Road:
    destination: tuple[int, int]
    seconds: float
    load: float


def build_network(profile):
    roads = {}
    for y in range(HEIGHT):
        for x in range(WIDTH):
            outgoing = []
            for (dx, dy), direction in DIRECTIONS.items():
                nx, ny = x + dx, y + dy
                if not (0 <= nx < WIDTH and 0 <= ny < HEIGHT):
                    continue
                arterial = dy == 0 and y == 3
                free_flow = 16 if arterial else 25 if dy == 0 else 29
                # The observed directional profile scales illustrative background
                # loads. This mapping does not represent surveyed road geometry.
                background = 0.48 if arterial else 0.12
                variation = (min(x, nx) * 13 + min(y, ny) * 7) % 5 * 0.05
                load = min(1.0, background + variation + 6 * profile[direction])
                outgoing.append(Road((nx, ny), free_flow * (1 + 0.35 * load), load))
            roads[x, y] = tuple(outgoing)
    return roads


def signal_plan(node, horizontal, all_signals=False, signal_plans=None):
    if signal_plans is not None and (node, horizontal) in signal_plans:
        return signal_plans[node, horizontal]
    x, y = node
    if y == 3 and 0 < x < WIDTH - 1:
        cycle, offset = 100, (x - 1) * 7
        start, green = (0, 34) if horizontal else (39, 56)
    elif all_signals or (x % 3 == 0 and y % 3 == 1):
        cycle, offset = 68, (x * 11 + y * 9) % 68
        start, green = (0, 29) if horizontal else (34, 29)
    else:
        return None
    return cycle, offset, start, green


def signal_wait(node, road, arrival, all_signals=False, *, approach=None, signal_plans=None):
    horizontal = road.destination[1] == node[1] if approach is None else approach
    plan = signal_plan(node, horizontal, all_signals, signal_plans)
    if plan is None:
        return 0.0
    cycle, offset, start, green = plan
    # Reserve the opening seconds of each green for a modeled standing queue.
    # The next eligible entry time is nondecreasing as arrival time increases.
    clearance = 0 if all_signals else 2 + 7 * road.load
    phase = (arrival - offset - start) % cycle
    if phase < clearance:
        return clearance - phase
    if phase >= green:
        return cycle - phase + clearance
    return 0.0


def route(roads, origin, destination, departure, with_signals=True, *, all_signals=False,
          signal_plans=None):
    """Earliest arrival on a network whose road traversal preserves order."""
    track_approach = all_signals and with_signals
    initial = (origin, None)
    best = {initial: departure}
    parents = {}
    sequence = iter(range(sys.maxsize))
    queue = [(departure, origin, next(sequence), initial)]
    while queue:
        arrival, node, _, state = heapq.heappop(queue)
        if arrival > best[state]:
            continue
        if node == destination:
            break
        for road in roads[node]:
            wait = (signal_wait(node, road, arrival, all_signals, approach=state[1],
                                signal_plans=signal_plans)
                    if with_signals and (node != origin or all_signals) else 0)
            candidate = arrival + wait + road.seconds
            approach = road.destination[1] == node[1] if track_approach else None
            following = (road.destination, approach)
            if candidate < best.get(following, float("inf")):
                best[following] = candidate
                parents[following] = state
                heapq.heappush(queue, (candidate, road.destination, next(sequence), following))
    path = deque([destination])
    while state != initial:
        state = parents[state]
        path.appendleft(state[0])
    return tuple(path)


def journey_legs(roads, path, departure, *, all_signals=False, signal_plans=None):
    arrival = departure
    for index, (node, following) in enumerate(zip(path, path[1:])):
        road = next(road for road in roads[node] if road.destination == following)
        approach = path[index - 1][1] == node[1] if all_signals and index else following[1] == node[1]
        wait = (signal_wait(node, road, arrival, all_signals, approach=approach,
                            signal_plans=signal_plans)
                if index or all_signals else 0.0)
        yield node, following, arrival, wait, road.seconds, approach
        arrival = arrival + wait + road.seconds


def evaluate(roads, path, departure, *, all_signals=False, signal_plans=None):
    driving = waiting = 0.0
    stops = []
    for node, _, _, wait, seconds, _ in journey_legs(
            roads, path, departure, all_signals=all_signals, signal_plans=signal_plans):
        if wait:
            stops.append((node, wait))
        waiting += wait
        driving += seconds
    return driving, waiting, stops


def _initialize_timing_optimizer(context):
    global _TIMING_OPTIMIZER_CONTEXT
    _TIMING_OPTIMIZER_CONTEXT = context


def _score_timing_candidate(candidate):
    hgreen, offset = candidate
    (roads, origin, destination, departures, node, cycle, clearance,
     horizontal_demand, vertical_demand, total_demand) = _TIMING_OPTIMIZER_CONTEXT
    vgreen = cycle - 2 * clearance - hgreen
    plans = {
        (node, True): (cycle, offset, 0, hgreen),
        (node, False): (cycle, offset, hgreen + clearance, vgreen),
    }
    dummy = Road(node, 0.0, 0.0)
    sample_count = cycle * 2
    h_wait = sum(signal_wait(node, dummy, i / 2 + 0.25, True,
                             approach=True, signal_plans=plans)
                 for i in range(sample_count)) / sample_count
    v_wait = sum(signal_wait(node, dummy, i / 2 + 0.25, True,
                             approach=False, signal_plans=plans)
                 for i in range(sample_count)) / sample_count
    delay = (horizontal_demand * h_wait + vertical_demand * v_wait) / total_demand
    totals = []
    for trip_departure in departures:
        path = route(roads, origin, destination, trip_departure,
                     all_signals=True, signal_plans=plans)
        driving, waiting, _ = evaluate(roads, path, trip_departure,
                                       all_signals=True, signal_plans=plans)
        totals.append(driving + waiting)
    return hgreen, vgreen, offset, delay, sum(totals) / len(totals)


def optimize_signal_timing(roads, origin, destination, departure, node, profile, *, workers=1):
    """Find a demand-weighted green split and route-favorable phase offset.

    The observed directional counts weight the two modeled approaches. Cycle
    length and a five-second inter-phase clearance stay fixed; each movement
    receives at least 15 seconds of green. Arrivals are sampled uniformly over
    a cycle, and route ETAs are checked at three departure times.
    """
    current_h = signal_plan(node, True, all_signals=True)
    current_v = signal_plan(node, False, all_signals=True)
    cycle = current_h[0]
    clearance = 5
    min_green = 15
    horizontal_demand = profile["LEFT"] + profile["RIGHT"]
    vertical_demand = profile["UP"] + profile["DOWN"]
    total_demand = horizontal_demand + vertical_demand
    if total_demand <= 0:
        horizontal_demand = vertical_demand = 1.0
        total_demand = 2.0

    departures = (departure, departure + 300, departure + 600)
    if workers < 1:
        raise ValueError("Optimizer worker count must be at least one.")
    context = (roads, origin, destination, departures, node, cycle, clearance,
               horizontal_demand, vertical_demand, total_demand)
    _initialize_timing_optimizer(context)

    current_score = _score_timing_candidate((current_h[3], current_h[1]))
    current_delay, current_trip = current_score[3], current_score[4]
    max_hgreen = cycle - 2 * clearance - min_green
    green_candidates = list(range(min_green, max_hgreen + 1, 5))
    if max_hgreen not in green_candidates:
        green_candidates.append(max_hgreen)
    candidates = [(hgreen, offset) for hgreen in green_candidates
                  for offset in range(0, cycle, 5)]
    start_time = perf_counter()
    if workers == 1:
        results = [_score_timing_candidate(candidate) for candidate in candidates]
    else:
        with ProcessPoolExecutor(max_workers=workers, initializer=_initialize_timing_optimizer,
                                 initargs=(context,)) as pool:
            results = list(pool.map(_score_timing_candidate, candidates))
    search_seconds = perf_counter() - start_time
    hgreen, vgreen, offset, delay, trip = min(
        results,
        key=lambda result: (round(result[3], 8), round(result[4], 8),
                            abs(result[2] - current_h[1])),
    )
    return {
        "node": node, "cycle": cycle, "clearance": clearance,
        "current": {"offset": current_h[1], "horizontal_green": current_h[3],
                    "vertical_green": current_v[3], "weighted_delay": current_delay,
                    "trip_average": current_trip},
        "optimized": {"offset": offset, "horizontal_green": hgreen,
                       "vertical_green": vgreen, "weighted_delay": delay,
                       "trip_average": trip},
        "horizontal_demand": horizontal_demand,
        "vertical_demand": vertical_demand,
        "search_seconds": search_seconds,
        "candidate_count": len(candidates),
        "workers": workers,
        "plans": {
            (node, True): (cycle, offset, 0, hgreen),
            (node, False): (cycle, offset, hgreen + clearance, vgreen),
        },
    }


def solve_batch(task):
    roads, origin, destination, departures, all_signals = task
    results = []
    for departure in departures:
        path = route(roads, origin, destination, departure, all_signals=all_signals)
        driving, waiting, _ = evaluate(roads, path, departure, all_signals=all_signals)
        results.append((path, round(driving + waiting, 6)))
    return results


def benchmark(roads, origin, destination, departure, samples, workers, *, all_signals=False):
    if not 1 <= workers <= samples:
        raise ValueError("Worker count must be between one and the number of queries.")
    departures = range(departure, departure + samples)
    batch_size = max(1, (samples + workers * 4 - 1) // (workers * 4))
    tasks = [(roads, origin, destination, departures[i:i + batch_size], all_signals)
             for i in range(0, samples, batch_size)]
    start = perf_counter()
    serial = [result for task in tasks for result in solve_batch(task)]
    serial_seconds = perf_counter() - start
    start = perf_counter()
    with ProcessPoolExecutor(max_workers=workers) as pool:
        parallel = [result for chunk in pool.map(solve_batch, tasks) for result in chunk]
    parallel_seconds = perf_counter() - start
    if serial != parallel:
        raise RuntimeError("Sequential and parallel route results differed.")
    digest = hashlib.sha256(repr(serial).encode()).hexdigest()[:12]
    return serial_seconds, parallel_seconds, digest


def run_cli():
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--samples", type=int, default=8192, help="Number of departure queries")
    parser.add_argument("--workers", type=int, default=WORKERS, help="Parallel process count")
    args = parser.parse_args()
    roads = build_network(load_profiles()[DEFAULT_WINDOW])
    for label, with_signals in (("Baseline", False), ("Signal-aware", True)):
        path = route(roads, ORIGIN, DESTINATION, 0, with_signals)
        driving, waiting, _ = evaluate(roads, path, 0)
        print(f"{label}: {driving + waiting:.1f} s estimated, {waiting:.1f} s signal delay, {path}")
    serial, parallel, digest = benchmark(roads, ORIGIN, DESTINATION, 0, args.samples, args.workers)
    print(f"{args.samples:,} queries / {args.workers} workers")
    print(f"Sequential {serial:.3f} s | parallel {parallel:.3f} s | {serial / parallel:.2f}x")
    print(f"All routes and ETAs match. Result ID: {digest}")


if __name__ == "__main__":
    if len(sys.argv) == 1:
        # Use one canonical module name so Windows workers can import their tasks.
        from trafficpulse_app import run

        run()
    else:
        run_cli()

