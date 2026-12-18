# Model and exchange format

config/simulation.json supplies defaults. Pandas selects complete 900-second observations from Alankar Chowk camera a2, 11 January 2023. Counts divided by 900 become independent Bernoulli arrival probabilities at every corresponding inbound lane. They are reused across the grid, so total arrivals are synthetic. Synthetic mode supplies probabilities directly.

Run build/pulse plan.json result.json. A complete example plan follows.

```json
{"size":10,"spacing":20,"seconds":360,"max_speed":3,"slowdown":0.15,"cycle":70,"rates":[0.18,0.14,0.08,0.09],"threads":1,"seed":17,"green":30,"offset":0,"progression":0,"replay":true}
```

Rates follow right, left, down, up. Each group has size lanes. Each one-second tick uses a Nagel–Schreckenberg variant with 7.5 m cells. Accelerate, cap by the old leader position and the next closed stop line, apply random slowdown, then commit via a second buffer. OpenMP partitions lanes with private random streams and synchronizes before recording. Crossings are boundaries with exclusive directional phases. Opposing vehicles use separate lanes. No turns, junction occupancy duration or spillback between corridors are simulated.

At zero-based column x and row y the cycle begins at offset + progression × (x+y) modulo cycle. Horizontal green lasts green seconds, vertical green lasts cycle − green − 10. Each transition has three yellow and two all-red seconds. Both block new entries.

Result JSON has integer demand, completed, delay (stopped vehicle-seconds including pending arrivals), stops (moving to stationary), travel (completed vehicle-seconds after admission) and frames (per tick arrays of [lane, lane-local ID, cell, speed], empty without replay).

NumPy evolves horizontal green, offset and progression using elite retention, uniform crossover and 24% mutation per gene. The fixed equal split is included. Minimize stopped seconds per requested vehicle plus one cycle times the unfinished fraction, pooled across common seeds. The finite horizon counts late arrivals as unfinished. Mean completed trip times may compare different vehicles. Replays show only the first seed. The search is heuristic, may tie the baseline and needs independent validation on unseen seeds.

The grid and signals are illustrative. No live feeds, real signal control, emergency priority, pedestrians, weather or incidents. Runtime depends on hardware, process launch, JSON I/O and synchronization. No guaranteed speedup or real-world travel benefit.
