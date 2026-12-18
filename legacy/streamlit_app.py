"""Streamlit showcase for the TrafficPulse signal-aware routing prototype."""

from __future__ import annotations

import json
import os
from datetime import datetime, time as clock_time
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

from trafficpulse import (
    DEFAULT_WINDOW,
    HEIGHT,
    WIDTH,
    benchmark,
    build_network,
    evaluate,
    load_profiles,
    optimize_signal_timing,
    route,
    journey_legs,
    signal_plan,
)


st.set_page_config(page_title="TrafficPulse · City routing", page_icon="◉", layout="wide")

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Space+Grotesk:wght@500;600;700&display=swap');
:root{--ink:#eaf2f5;--muted:#92a7ad;--panel:#111e23;--line:#263940;--mint:#87edb1;--cyan:#58d5ef;--amber:#e6b96b}
html,body,[class*="css"]{font-family:'DM Sans',sans-serif}
.stApp{background:radial-gradient(ellipse at 30% -20%,#183239 0,transparent 46%),#091216;color:var(--ink)}
[data-testid="stHeader"]{background:transparent}.block-container{padding:1.3rem 2rem 2rem;max-width:1600px}
.brand{font:700 1.7rem 'Space Grotesk';letter-spacing:-.06em;color:#eaf2f5}.brand em{color:var(--mint);font-style:normal}
.eyebrow{font-size:.72rem;text-transform:uppercase;letter-spacing:.13em;color:var(--muted);font-weight:700}
.subtle{color:var(--muted);font-size:.88rem}
.panel{background:linear-gradient(145deg,#132329,#0f1a1f);border:1px solid #263a40;border-radius:18px;padding:18px 20px}
.metric{font:600 1.65rem 'Space Grotesk';letter-spacing:-.04em}.metric-label{color:var(--muted);font-size:.76rem}
.pill{display:inline-block;border:1px solid #355047;background:#152b22;color:var(--mint);border-radius:99px;padding:5px 10px;font-size:.75rem}
.stButton>button{border-radius:10px;border:1px solid #36504e;background:#173229;color:#c5f6d7;font-weight:650}
.stButton>button:hover{border-color:var(--mint);color:#fff;background:#204338}
div[data-baseweb="select"]>div{background:#101d22;border-color:#2b4147;border-radius:10px}
[data-testid="stSidebar"]{background:#0d181c;border-right:1px solid #23363c}
[data-testid="stSidebar"] .block-container{padding:1.5rem 1rem}
hr{border-color:#263940}
[data-testid="stElementContainer"]:has(iframe[title="st.iframe"]){container-type:inline-size}
iframe[title="st.iframe"]{height:calc(28.125cqw + 135px)}
@container (max-width: 650px){
  iframe[title="st.iframe"]{height:calc(112.5cqw + 220px)}
}
</style>
""", unsafe_allow_html=True)


def node_label(node: tuple[int, int]) -> str:
    return f"{chr(65 + node[1])}{node[0] + 1}"


def node_from_label(label: str) -> tuple[int, int]:
    return int(label[1:]) - 1, ord(label[0]) - 65


def clock_seconds(label: str) -> int:
    value = datetime.strptime(label, "%H:%M:%S").time()
    return value.hour * 3600 + value.minute * 60 + value.second


def display_time(seconds: float) -> str:
    value = int(seconds + .5) % 86400
    return f"{value // 3600:02d}:{value // 60 % 60:02d}:{value % 60:02d}"


def format_duration(seconds: float) -> str:
    seconds = max(0, round(seconds))
    return f"{seconds // 60}m {seconds % 60:02d}s" if seconds >= 60 else f"{seconds}s"


def make_map(baseline, smart, roads, departure, playback_rate, signal_plans=None):
    trips = []
    for panel, path, color in (
        ("normal", baseline, "#ffc375"),
        ("smart", smart, "#62dcf7"),
    ):
        legs = []
        for node, following, arrival, wait, drive, horizontal in journey_legs(
            roads, path, departure, all_signals=True, signal_plans=signal_plans
        ):
            legs.append({
                "from": node,
                "to": following,
                "node": node_label(node),
                "axis": "h" if horizontal else "v",
                "green": arrival - departure + wait,
                "end": arrival - departure + wait + drive,
            })
        trips.append({
            "id": panel, "path": path, "color": color, "legs": legs,
            "total": legs[-1]["end"] if legs else 0,
        })

    data = {
        "departure": departure,
        "rate": playback_rate,
        "trips": trips,
        "nodes": [
            {
                "xy": node, "label": node_label(node),
                "h": signal_plan(node, True, all_signals=True, signal_plans=signal_plans),
                "v": signal_plan(node, False, all_signals=True, signal_plans=signal_plans),
            }
            for node in roads
        ],
        "roads": [
            (node, road.destination, road.load)
            for node, outgoing in roads.items()
            for road in outgoing if node < road.destination
        ],
    }
    template = Path(__file__).with_name("streamlit_replay.html").read_text(encoding="utf-8-sig")
    return template.replace("__SIMULATION__", json.dumps(data, separators=(",", ":")))


@st.cache_data
def profiles_cached():
    return load_profiles()


profiles = profiles_cached()
labels = [node_label((x, y)) for y in range(HEIGHT) for x in range(WIDTH)]

with st.sidebar:
    st.markdown('<div class="brand"><em>◉</em> TrafficPulse</div>', unsafe_allow_html=True)
    st.markdown('<div class="subtle">Signal aware routing lab</div>', unsafe_allow_html=True)
    st.markdown("---")
    st.markdown('<div class="eyebrow">Trip planner</div>', unsafe_allow_html=True)
    origin_label = st.selectbox("Starting junction", labels, index=labels.index("C1"))
    destination_label = st.selectbox("Destination", labels, index=labels.index("E8"))
    window = st.selectbox("Pune demand window", list(profiles), index=list(profiles).index(DEFAULT_WINDOW))
    depart_clock = st.time_input("Depart at", value=clock_time(9, 15), step=60)
    playback = st.select_slider("Animation speed", options=["1×", "2×", "4×", "8×"], value="4×")
    st.caption("Alankar Chowk · Camera a2 · 11 Jan 2023")
    st.markdown("---")
    st.markdown('<span class="pill">● &nbsp;SIMULATION ACTIVE</span>', unsafe_allow_html=True)
    st.caption("Historical vehicle counts drive modeled road load.")

origin, destination = node_from_label(origin_label), node_from_label(destination_label)
departure = clock_seconds(depart_clock.strftime("%H:%M:%S"))
roads = build_network(profiles[window])
optimizer_context = (origin_label, destination_label, window, departure)
optimizer_result = st.session_state.get("signal_optimizer_result")
active_signal_plans = (
    optimizer_result["plans"]
    if optimizer_result and optimizer_result.get("context") == optimizer_context
    else None
)
baseline = route(roads, origin, destination, departure, with_signals=False,
                 all_signals=True, signal_plans=active_signal_plans)
smart = route(roads, origin, destination, departure, all_signals=True,
              signal_plans=active_signal_plans)
base_drive, base_wait, base_stops = evaluate(
    roads, baseline, departure, all_signals=True, signal_plans=active_signal_plans
)
smart_drive, smart_wait, smart_stops = evaluate(
    roads, smart, departure, all_signals=True, signal_plans=active_signal_plans
)
base_total, smart_total = base_drive + base_wait, smart_drive + smart_wait
saved = base_total - smart_total

st.markdown('<div class="brand">TrafficPulse <em>routing studio</em></div>', unsafe_allow_html=True)
st.caption(f"{origin_label} → {destination_label} · Departure {display_time(departure)} · "
           f"Pune demand {window} · Playback {playback}")
if origin == destination:
    st.info("Choose two different junctions to compare routes.")
else:
    components.html(
        make_map(baseline, smart, roads, departure, float(playback.rstrip("×")),
                 active_signal_plans),
        height=475,
        scrolling=False,
    )

    st.subheader("Trip analysis")
    if abs(saved) < .05:
        outcome, difference = "Estimated difference", "Tie"
    else:
        outcome = "Estimated time saved" if saved > 0 else "Estimated extra time"
        difference = f"{abs(saved):.1f} s ({abs(saved / base_total):.1%})"
    cards = st.columns(3)
    cards[0].metric("Normal route", format_duration(base_total))
    cards[1].metric("TrafficPulse route", format_duration(smart_total))
    cards[2].metric(outcome, difference)

    def delta(value, unit="s"):
        return f"{value:+.1f} {unit}" if abs(value) >= .05 else f"0 {unit}"

    st.table({
        "Metric": ["Driving time", "Signal wait", "Stops at signals", "Modeled distance", "Arrival time"],
        "Normal route": [f"{base_drive:.1f} s", f"{base_wait:.1f} s", str(len(base_stops)),
                         f"{(len(baseline) - 1) * .2:.1f} km", display_time(departure + base_total)],
        "TrafficPulse": [f"{smart_drive:.1f} s", f"{smart_wait:.1f} s", str(len(smart_stops)),
                         f"{(len(smart) - 1) * .2:.1f} km", display_time(departure + smart_total)],
        "TrafficPulse difference": [delta(smart_drive - base_drive), delta(smart_wait - base_wait),
            f"{len(smart_stops) - len(base_stops):+d}", delta((len(smart) - len(baseline)) * .2, "km"),
            delta(smart_total - base_total)],
    })
    st.caption("Both cars start at the same time and obey the same modeled signals. "
               "The normal route is chosen by driving time. TrafficPulse also considers signal waits.")
    columns = st.columns(2)
    for column, title, path, stops in (
        (columns[0], "Normal route", baseline, base_stops),
        (columns[1], "TrafficPulse route", smart, smart_stops),
    ):
        with column:
            st.markdown(f"**{title} junctions**")
            st.write(" → ".join(map(node_label, path)))
            stop_details = ", ".join(f"{node_label(node)} ({wait:.1f} s)" for node, wait in stops)
            st.caption(f"Signal waits · {stop_details or 'None'}")

with st.expander("HPC benchmark · compare route-search throughput"):
    st.write("Run independent departure-time queries sequentially and across CPU processes. Both modes verify identical route and ETA results.")
    samples = st.select_slider("Route queries", options=[512, 1024, 2048, 4096, 8192], value=2048)
    workers = st.slider("Processes", 1, min(8, samples), min(4, __import__("os").cpu_count() or 1))
    if st.button("Run parallel benchmark", type="primary"):
        with st.spinner(f"Calculating {samples:,} routes…"):
            serial, parallel, digest = benchmark(
                roads, origin, destination, departure, samples, workers, all_signals=True
            )
        b1, b2, b3 = st.columns(3)
        b1.metric("Sequential", f"{serial:.3f} s")
        b2.metric("Parallel", f"{parallel:.3f} s")
        b3.metric("Speedup", f"{serial / parallel:.2f}×" if parallel else "—")
        st.success(f"All route and ETA results match · run {digest}")

with st.expander("Signal Timing Optimizer · data-informed simulated plan"):
    st.write(
        "Searches green splits and phase offsets for one junction using the selected "
        "Pune demand window. It keeps the modeled cycle and 5-second inter-phase "
        "clearance fixed, enforces at least 15 seconds of green per direction, and "
        "checks the selected trip at three departure times."
    )
    st.caption(
        "The real camera counts weight horizontal and vertical demand across this "
        "synthetic grid. They are a demand proxy, not counts measured at this junction."
    )
    if origin != destination and len(smart) > 1:
        optimizer_nodes = list(dict.fromkeys(smart[:-1]))
        if (optimizer_result and optimizer_result.get("context") == optimizer_context
                and optimizer_result["node"] not in optimizer_nodes):
            optimizer_nodes.append(optimizer_result["node"])
        optimizer_labels = [node_label(node) for node in optimizer_nodes]
        preferred_node = (
            optimizer_result["node"]
            if optimizer_result and optimizer_result.get("context") == optimizer_context
            else optimizer_nodes[min(1, len(optimizer_nodes) - 1)]
        )
        selected_default = node_label(preferred_node)
        selected_label = st.selectbox(
            "Junction on the TrafficPulse route", optimizer_labels,
            index=optimizer_labels.index(selected_default), key="optimizer_junction",
        )
        selected_node = node_from_label(selected_label)
        search_mode = st.radio("Candidate evaluation", ["Sequential", "Parallel processes"],
                               horizontal=True, key="optimizer_search_mode")
        optimizer_workers = 1
        if search_mode == "Parallel processes":
            optimizer_workers = st.slider(
                "Optimizer processes", 2, min(8, max(2, os.cpu_count() or 2)),
                min(4, max(2, os.cpu_count() or 2)),
                key="optimizer_process_count",
            )
        if st.button("Optimize signal timing", type="primary"):
            with st.spinner(f"Evaluating timing plans at {selected_label}…"):
                result = optimize_signal_timing(
                    roads, origin, destination, departure, selected_node, profiles[window],
                    workers=optimizer_workers,
                )
            result["context"] = optimizer_context
            st.session_state["signal_optimizer_result"] = result
            st.rerun()

        if optimizer_result and optimizer_result.get("context") == optimizer_context:
            result = optimizer_result
            current, optimized = result["current"], result["optimized"]
            if result["node"] == selected_node:
                st.markdown(f"**Plan for {selected_label} · {result['cycle']} s cycle**")
                compare = st.columns(2)
                compare[0].metric("Current weighted approach delay",
                                  f"{current['weighted_delay']:.1f} s")
                compare[1].metric("Optimized weighted approach delay",
                                  f"{optimized['weighted_delay']:.1f} s",
                                  f"{current['weighted_delay'] - optimized['weighted_delay']:+.1f} s")
                compare2 = st.columns(2)
                compare2[0].metric("Current trip average · 3 departures",
                                   format_duration(current["trip_average"]))
                compare2[1].metric("Optimized trip average · 3 departures",
                                   format_duration(optimized["trip_average"]),
                                   f"{current['trip_average'] - optimized['trip_average']:+.1f} s")
                st.write(
                    f"**Current:** horizontal {current['horizontal_green']} s, vertical "
                    f"{current['vertical_green']} s, offset {current['offset']} s.  "
                    f"**Optimized:** horizontal {optimized['horizontal_green']} s, "
                    f"vertical {optimized['vertical_green']} s, offset {optimized['offset']} s."
                )
                st.caption(
                    f"Demand proxy for this window: horizontal "
                    f"{result['horizontal_demand']:.3f} vehicles/s, vertical "
                    f"{result['vertical_demand']:.3f} vehicles/s. The optimized plan "
                    "is applied to the map and both route estimates above."
                )
                st.caption(
                    f"Evaluated {result['candidate_count']} timing plans in "
                    f"{result['search_seconds']:.2f} s using {result['workers']} "
                    f"process{'es' if result['workers'] != 1 else ''}."
                )
                if st.button("Restore modeled signal timing", key="reset_optimizer"):
                    st.session_state.pop("signal_optimizer_result", None)
                    st.rerun()
    else:
        st.info("Choose two different junctions to optimize a signal plan.")

st.caption("Prototype estimates use a synthetic road grid and signal plans scaled by historical Pune counts. They are research simulations, not live navigation advice.")
