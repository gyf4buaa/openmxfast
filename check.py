"""Recompute speedups from published wall times with Python 3."""
import csv
from pathlib import Path

with Path(__file__).with_name("benchmarks.csv").open(encoding="utf-8", newline="") as data:
    for row in csv.DictReader(data):
        case = f"{row['material']} {row['atoms']} atoms SOC={row['soc']}"
        cpu = float(row["cpu_64mpi_s"])
        gpu = float(row["gpu_4v100_s"])
        if not (cpu > 0 and gpu > 0):
            raise ValueError(f"Invalid timing for {case}")
        if int(row["cpu_scf_steps"]) != int(row["gpu_scf_steps"]):
            raise ValueError(f"SCF count mismatch for {case}")
        print(f"{case}: {cpu/gpu:.2f}x, {(cpu-gpu)/60:.2f} min saved")
