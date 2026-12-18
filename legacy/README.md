# TrafficPulse

TrafficPulse demonstrates how signal phase and departure time can change which route has the lowest estimated trip time. It also measures how quickly multiple CPU processes can answer a batch of independent route queries.

## Run the prototype

### Streamlit frontend

Create a project virtual environment, install the Streamlit dependency, and launch the animated routing dashboard:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-streamlit.txt
.\.venv\Scripts\python.exe -m streamlit run streamlit_app.py
```

Streamlit opens the local app at `http://localhost:8501`. The animated map, route comparison, and multiprocessing benchmark use the existing TrafficPulse routing model and cleaned Pune traffic counts.

Open [the browser demo](web/dist/index.html) to watch the city simulation. Switch between **2D map** and **3D view** at any point during a trip. Use **Replay trip** to trace the black target vehicle from the selected departure time, and **Follow vehicle on map** to keep it in view. The route comparison shows both trip estimates. The controls let you pause, change speed, zoom, and toggle traffic colors. The target uses the same road and signal model as the desktop prototype. Background vehicles illustrate directional demand with staggered releases and visible queues. Run the desktop or terminal version below for the multiprocessing benchmark.

Use Python 3.10 or newer with Tkinter for the desktop app. Keep the cleaned CSV beside the Python files. The prototype uses the Python standard library.

```powershell
python .\trafficpulse.py
```

The default trip is **D1 → D9**. The amber route is selected by the baseline using traffic-adjusted road times. The blue route is selected using the same road times plus the wait at each modeled signal. Both routes are then evaluated with the same signal model, so their estimated trip times are comparable. The small amber squares mark modeled signals. Change the origin, destination, demand window, or departure offset to explore the result.

Use **Run parallel benchmark** to compare sequential and parallel calculation times for 8,192 queries. The app checks that both modes return identical routes and times. You can reproduce the default comparison in the terminal without Tkinter:

```powershell
python .\trafficpulse.py --samples 8192 --workers 4
```

The benchmark sweeps independent departure offsets on a fixed network and demand profile. Parallel runtime includes worker startup and result collection. It therefore depends on worker count, CPU availability, and workload size.

## Signal timing optimizer

Open **Signal Timing Optimizer** in the Streamlit app and choose a junction on the current TrafficPulse route. The optimizer searches green splits in five-second increments and phase offsets in five-second increments. It holds the model's existing cycle length fixed, reserves five seconds between phases, and enforces at least 15 seconds of green for each direction. It scores splits by the average approach delay for arrivals spread over a cycle, weighted by the selected window's measured horizontal and vertical vehicle counts. It then uses the selected trip at three departure times to choose a phase offset and break ties. Candidate plans can be evaluated sequentially or across CPU processes; measured search time includes process startup, so parallel mode may be slower for this small grid. The resulting plan is applied to the animated map and trip estimates; **Restore modeled signal timing** clears it.

The camera counts are observed at Alankar Chowk, not at every simulated junction. TrafficPulse uses them as a directional demand proxy for the synthetic grid. The optimizer is an experiment on that model: it does not infer Pune's actual signal settings or provide timings for deployment. The delay objective uses uniform arrivals rather than a calibrated queue or saturation-flow model.

## Data and model

- Demand profiles come from complete 15-minute bins for camera `a2` at Alankar Chowk on January 11, 2023. The prototype converts counts to directional vehicles per second and uses them to scale illustrative road loads. The selected demand profile stays fixed throughout a trip or benchmark.
- The grid, road travel times, signal cycles, and queue clearance rules are synthetic assumptions. The map colors show modeled load. Signal timing is calculated at the estimated arrival time at each junction. The model groups departures by horizontal or vertical movement and uses fixed default plans; the optimizer can replace one junction's plan for a what-if comparison.
- The prototype uses time-dependent Dijkstra to find the earliest arrival. Each modeled link has constant travel time and waits for the next eligible signal opening when needed. Later arrivals cannot pass earlier arrivals on the same link under this model.
- Trip savings measure the routing policy in simulation. CPU speedup measures the calculation of identical routes. Real trip savings and comparison with a commercial routing service require measured signal plans, a real road network, and travel times for matched trips.

Traffic counts adapted from Matange and Abraham (2026), [Heterogeneous Traffic Count Dataset, Pune (Jan 2023), V1](https://doi.org/10.17632/xnf2k6n288.1), CC BY 4.0.
