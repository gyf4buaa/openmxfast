# openmxfast

[中文报告](README.zh-CN.md) · [Benchmark data](benchmarks.csv) · [Check the arithmetic](check.py)

A 366-atom IrTe₂ calculation with spin–orbit coupling (SOC) took **39.32 minutes on four V100s**, down from 154.27 minutes with the official CPU build. Both runs converged in 72 self-consistent field (SCF) iterations.

The GPU implementation comes from [dc1394/openmx4.0_gpu](https://github.com/dc1394/openmx4.0_gpu). This benchmark explores solver selection, grid file merging and GPU utilization. Hardware and MPI layouts differed between builds, so the **3.92×** end-to-end speedup includes all of those differences.

## Wall time including forces and file output

| IrTe₂ atoms | SOC | CPU, 64 MPI ranks (s) | 4 × V100 (s) | Speedup | SCF steps on both |
|---:|:---:|---:|---:|---:|---:|
|42|off|124.37|46.62|2.67×|61|
|114|off|322.68|124.09|2.60×|39|
|366|off|837.34|362.51|2.31×|58|
|366|on|9256.07|2359.28|3.92×|72|

Each pair used matching basis sets, pseudopotentials, 300 Ry cutoff, k-point sampling and convergence settings. Mixed precision was disabled. Most large configurations ran once.

For the 366-atom SOC case, the maximum absolute difference across all 1,098 force components was **1.33 × 10⁻¹⁰ Ha/bohr**. Absolute differences in total cell energy and total spin moment were 1.31 × 10⁻¹⁰ Ha and 2.60 × 10⁻⁸ μB.

## Where time went in the SOC run

| Selected stage | CPU (s) | GPU build (s) |
|---|---:|---:|
| Hamiltonian construction | 1291 | 286 |
| Electronic solve | 7081 | 1519 |
| Density construction | 616 | 72 |
| SCF mixing | 92 | 247 |
| Forces | 77 | 82 |

The electronic solve saved 5,562 seconds. Mixing took 155 seconds longer. Average GPU busy fractions were 69.9%, 11.4%, 12.8% and 12.6%. A distributed ELPA + COSMA trial took 34.62 s for the second eigensolve versus 16.73 s on the single-GPU solver path. The trial stopped early, leaving full-run scaling open.

## Two separate experiments

- **Solver dispatch.** The 42-atom matrix had dimension 798, just below the tested GPU fork's threshold of 800. On one V100 with the MPI layout fixed, forcing GPU diagonalization reduced total time from 438.72 to 84.53 s (5.19× against the fork default).
- **Grid output.** Replacing byte-wise merging with 256 KiB blocks cut copy time from 5.925 to 0.097 s in a 12-atom SOC test. The full run sped up by 1.19×. About 146 MB of output across three cases matched byte for byte.

## Check the results

Run `python3 check.py` with Python 3.8+ to compare iteration counts and recompute time savings from the CSV. No external packages are required.

This first publication contains measurements transcribed from the experiment summary. The exact tested revision, patch, build environment, input structures and raw logs are absent. The script checks the published numbers only. Repeating the DFT calculations requires those additional artifacts.
