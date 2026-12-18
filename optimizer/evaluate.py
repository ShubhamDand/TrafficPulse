import json, os, subprocess, tempfile
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CONFIG = json.loads((ROOT/'config/simulation.json').read_text())
OUTPUT = ROOT/'results'
EXE = ROOT/'build'/('pulse.exe' if os.name=='nt' else 'pulse')

def windows():
    df = pd.read_csv(ROOT/'config/pune_traffic_counts_cleaned_15min.csv')
    df = df.query("camera_id=='a2' and date=='2023-01-11' and quality_flags=='ok' and observed_seconds==900")
    table = df.pivot(index='interval_start',columns='camera_direction',values='total_vehicles')
    return {time:(row/900).tolist() for time,row in table[['RIGHT','LEFT','DOWN','UP']].dropna().iterrows()}

def simulate(plan):
    with tempfile.TemporaryDirectory() as folder:
        src, dst = Path(folder)/'plan.json', Path(folder)/'result.json'
        src.write_text(json.dumps(plan,allow_nan=False))
        proc = subprocess.run([str(EXE),str(src),str(dst)],capture_output=True,text=True,timeout=180)
        if proc.returncode:
            raise RuntimeError(proc.stderr or f'Simulator exited {proc.returncode}')
        data = json.loads(dst.read_text())
        if any(type(data[k]) != int or data[k]<0 for k in ('delay','completed','travel','stops','demand')) or data['completed']>data['demand']:
            raise ValueError('Invalid simulation metrics')
        if len(data['frames']) != (plan['seconds'] if plan['replay'] else 0):
            raise ValueError('Incomplete replay')
        return data

def evaluate(plan):
    rows = [simulate(dict(plan,seed=s,replay=False)) for s in CONFIG['seeds']]
    sums = {k:sum(r[k] for r in rows) for k in ('demand','completed','delay','stops','travel')}
    count = sums['demand']
    if not count:
        raise ValueError('No arrivals in this experiment')
    return dict(plan=plan,runs=rows,wait=sums['delay']/count,stops=sums['stops']/count,
                completion=sums['completed']/count,
                trip=sums['travel']/sums['completed'] if sums['completed'] else None)

