from concurrent.futures import ProcessPoolExecutor
from itertools import combinations
from time import perf_counter

from .evaluate import CONFIG


def shortest_paths(origin, destination):
    """Enumerate all paths with the minimum number of grid links."""
    dx, dy = destination[0] - origin[0], destination[1] - origin[1]
    horizontal, vertical = abs(dx), abs(dy)
    for positions in combinations(range(horizontal + vertical), horizontal):
        moves = set(positions)
        x, y = origin
        path = [origin]
        for step in range(horizontal + vertical):
            if step in moves:
                x += 1 if dx > 0 else -1
            else:
                y += 1 if dy > 0 else -1
            path.append((x, y))
        yield path


def score_path(path, departure, rates, cycle, spacing):
    drive = wait = 0
    stops = []
    green = (cycle - 10) // 2
    for index, (node, following) in enumerate(zip(path, path[1:])):
        dx, dy = following[0] - node[0], following[1] - node[1]
        direction = (0 if dx > 0 else 1) if dx else (2 if dy > 0 else 3)
        if index:
            horizontal = path[index - 1][1] == node[1]
            start = 0 if horizontal else green + 5
            duration = green if horizontal else cycle - green - 10
            # Illustrative offsets stagger the phases across the grid.
            offset = (node[0] + node[1]) * 9
            phase = (departure + drive + wait - offset - start) % cycle
            if phase >= duration:
                delay = cycle - phase
                wait += delay
                stops.append((node, delay))
        # Same directional demand proxy on each corresponding grid link.
        drive += round(spacing / 2 * (1 + 3 * rates[direction]), 6)
    return dict(path=path, drive=drive, wait=wait, total=drive + wait, stops=stops)


def best_in_batch(task):
    paths, params = task
    return min((score_path(path, *params) for path in paths), key=route_key)


def route_key(route):
    return round(route['wait'], 6), round(route['total'], 6), route['path']


def compare_routes(origin, destination, departure, rates, workers):
    paths = list(shortest_paths(origin, destination))
    params = departure, rates, CONFIG['cycle'], CONFIG['spacing']
    baseline = score_path(paths[0], *params)
    workers = min(workers, len(paths))
    chunk = max(1, (len(paths) + 4 * workers - 1) // (4 * workers))
    tasks = [(paths[i:i + chunk], params) for i in range(0, len(paths), chunk)]
    start = perf_counter()
    if workers == 1:
        best = min(map(best_in_batch, tasks), key=route_key)
    else:
        with ProcessPoolExecutor(max_workers=workers) as pool:
            best = min(pool.map(best_in_batch, tasks), key=route_key)
    return dict(baseline=baseline, best=best, candidates=len(paths), workers=workers,
                elapsed=perf_counter() - start)
