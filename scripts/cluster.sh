#!/bin/bash
#SBATCH --job-name=trafficpulse
#SBATCH --ntasks=5
#SBATCH --cpus-per-task=2
#SBATCH --time=00:15:00
set -eu
cd "$SLURM_SUBMIT_DIR"
source .venv/bin/activate
export OMP_NUM_THREADS=$SLURM_CPUS_PER_TASK
export OPENBLAS_NUM_THREADS=1
srun python -m parallel.mpi_runner
