from mpi4py import MPI
from mpi4py.futures import MPICommExecutor
from optimizer.genetic_algorithm import optimize, cfg
import os

if __name__=='__main__':
    with MPICommExecutor(MPI.COMM_WORLD,root=0) as pool:
        if pool is not None:
            print(optimize(cfg['window'],pool.map,int(os.getenv('OMP_NUM_THREADS','1')),
                           f'MPI {MPI.COMM_WORLD.size} ranks')['id'])
