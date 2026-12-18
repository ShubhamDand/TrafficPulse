import json, time, uuid
import numpy as np
from .evaluate import CONFIG as cfg, OUTPUT, windows, evaluate, simulate

def optimize(window, mapper=map, threads=1, mode='serial'):
    start = time.perf_counter()
    rates = cfg['synthetic'] if window=='Synthetic' else windows()[window]
    base = {k:cfg[k] for k in ('size','spacing','seconds','cycle','slowdown','max_speed')}
    base.update(threads=threads,rates=rates)
    cycle = cfg['cycle']
    rng = np.random.default_rng(cfg['ga_seed'])
    limits = [(15,cycle-25),(0,cycle-1),(0,cycle-1)]
    def gene(i):
        return int(rng.integers(limits[i][0],limits[i][1]+1))
    def plan(x):
        return dict(base,green=x[0],offset=x[1],progression=x[2])
    fixed = ((cycle-10)//2,0,0)
    size = cfg['population']
    population = [fixed]+[tuple(gene(i) for i in range(3)) for _ in range(size-1)]
    cache, history = {}, []
    def score(x):
        r = cache[x]
        return r['wait'] + cycle*(1-r['completion'])
    for generation in range(cfg['generations']):
        pending = list(dict.fromkeys(x for x in population if x not in cache))
        cache.update(zip(pending,mapper(evaluate,[plan(x) for x in pending])))
        population.sort(key=score)
        history.append(dict(generation=generation+1,fitness=score(population[0]),plans=len(cache)))
        elite = population[:max(2,size//3)]
        population = elite.copy()
        while len(population)<size:
            a,b = rng.choice(len(elite),2,replace=False)
            population.append(tuple(gene(i) if rng.random()<.24 else elite[rng.choice([a,b])][i]
                                    for i in range(3)))
    best = min(cache,key=score)
    run = uuid.uuid4().hex
    folder = OUTPUT/run
    folder.mkdir(parents=True)
    report = dict(id=run,window=window,mode=mode,seeds=cfg['seeds'],history=history,
                  elapsed=time.perf_counter()-start,baseline=cache[fixed],optimized=cache[best])
    for name in ('baseline','optimized'):
        p = dict(report[name]['plan'],seed=cfg['seeds'][0],replay=True)
        (folder/(name+'.json')).write_text(json.dumps(simulate(p)['frames'],separators=(',',':')))
    (folder/'report.json').write_text(json.dumps(report,indent=2))
    return report

