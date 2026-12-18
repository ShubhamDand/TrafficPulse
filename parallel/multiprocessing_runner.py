from concurrent.futures import ProcessPoolExecutor
from optimizer.genetic_algorithm import optimize, cfg

def run(window, workers=1, threads=1):
    if workers==1:
        return optimize(window,threads=threads,mode='OpenMP' if threads>1 else 'Serial')
    with ProcessPoolExecutor(max_workers=workers) as pool:
        return optimize(window,pool.map,threads,f'{workers} processes')

if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('--workers',type=int,default=4)
    parser.add_argument('--threads',type=int,default=1)
    parser.add_argument('--window',default=cfg['window'])
    print(run(**vars(parser.parse_args()))['id'])
