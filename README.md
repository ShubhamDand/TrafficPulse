# TrafficPulse | Signal timing lab

## Pune trip planner

Open the home page to compare two driving routes. Choose landmarks or click A and B on the map. Drag either point to adjust it. Leaflet loads OpenStreetMap tiles online. Route computation uses the local config/pune.json.gz graph without a Google account. Rebuild the C++ executables with python scripts/build.py after installing requirements. Restart Flask after updating the graph.

Road data © OpenStreetMap contributors, ODbL, https://www.openstreetmap.org/copyright. Source: Geofabrik Western Zone 2026-12-17. To regenerate, save https://download.geofabrik.de/asia/india/western-zone/western-zone-latest.osm.pbf as results/west.osm.pbf and run python scripts/pune.py. The extract covers 18.45–18.62 N and 73.76–73.99 E. The derived graph is distributed under ODbL.

NetworkX calculates a driving-time baseline and proposes alternatives by penalizing used links. C++ OpenMP scores the distinct paths using OSM signal tags, 70-second modeled cycles and node IDs modulo 70 as assumed offsets. The selected Alankar window scales travel times by direction. The comparison is limited to these candidates and excludes turn restrictions. The parallel grid and signal lab retain the multiprocessing, genetic algorithm and cluster workflows described below.

The primary application is Flask at http://127.0.0.1:5050. The prior Streamlit, desktop and web demos are in legacy. The new engine uses straight corridors instead of the route planner. Open this root in VS Code with the Python debugger and select TrafficPulse dashboard (F5).

## Windows
Install Python 3.10+ and MSYS2 UCRT64 GCC with OpenMP on PATH. In PowerShell run

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe scripts/build.py
.\.venv\Scripts\python.exe -m dashboard.app
```

## Linux and HPC
Use GCC with OpenMP, Python 3.10+, and a site-supported MPI installation with development headers. Build on a compatible node. All ranks need access to the same project directory.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python scripts/build.py
python -m parallel.multiprocessing_runner --workers 1 --threads 4
python -m parallel.multiprocessing_runner --workers 4 --threads 1
python -m pip install mpi4py
sbatch scripts/cluster.sh
```

The SLURM script assumes srun supports the local MPI implementation. Adjust the launcher and account to the cluster. One manager distributes plans to four ranks. For local MPI use mpiexec -n 5 python -m parallel.mpi_runner. Use one worker and one thread for serial timing. Search duration includes evaluations and lazy pool startup but excludes replay export and external job launch.

## Experiment
Choose a historical interval or Synthetic, run optimization and select saved experiments by ID. Each results directory contains report.json and two frame files. The plot tracks the lowest score per generation. Read [model and limitations](docs/model.md).

Traffic counts adapted from Matange and Abraham, [Heterogeneous Traffic Count Dataset, Pune (Jan 2023), V1](https://doi.org/10.17632/xnf2k6n288.1), CC BY 4.0.
