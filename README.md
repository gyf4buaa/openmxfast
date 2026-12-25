# openmxfast · AI-assisted DFT optimization in OpenMX

[中文报告 · AI 如何优化 DFT](README.zh-CN.md) · [Cost breakdown](results/costs.csv) · [Run timeline](results/campaign.csv) · [Reproduce the tests](tools/README.md) · [Source patch](tools/block_merge.patch)

## Round 1 · SCF preconditioning and CPU kernels in OpenMX 3.9

[Research report](openmx39/) · [Six source patches](openmx39/patches/) · [37 CPU runs](openmx39/runs.csv) · [SCF traces](openmx39/convergence.csv) · [Verify the results](openmx39/verify.py)

For 366-atom IrTe₂ without SOC, **the full calculation ran 3.01× faster on the same node at 64 MPI ranks**. Four cold starts in A–B–B–A order cut mean wall time from **821.95 to 273.07 seconds** and SCF iterations from 65 to 31. All four cross-comparisons passed the energy and force checks.

Changing the rank count as well gave **4.37×** across jobs. With SOC, the measured speedup was **4.59×** against a historical CPU run. The report includes two larger-basis trials that met the SCF stopping conditions but failed the accuracy checks.

Incremental cloud compute came to **CNY 99.56** across both rounds, [46.49 in round 1](openmx39/costs.csv) and [53.07 in round 2](results/costs.csv). This excludes model usage, labor and local compute. The versions and baselines differ, so the speedups cannot be multiplied.

## Round 2 · GPU performance and solver selection in OpenMX 4.0

**What can an AI coding agent get done while one density functional theory (DFT) calculation runs?**

A 366-atom IrTe₂ reference with spin–orbit coupling (SOC) took **154.27 minutes** on 64 CPU ranks. During that run, Codex ran **46 other calculations** on overlapping resources. It tested an output patch, identified a slow eigensolver choice, checked that finding on a second material and finished the same 366-atom SOC calculation on four V100s with **31 minutes to spare**.

The new cloud compute bill was **CNY 53.07** for the campaign, including failed attempts. The four-GPU run took **39.32 minutes** and the CPU and GPU runs both converged in 72 self-consistent field (SCF) iterations. The largest force difference across 1,098 components was **1.33 × 10⁻¹⁰ Ha/bohr**.

![Timeline of 47 OpenMX calculations. The GPU SOC run started 83.8 minutes after the CPU reference and finished at minute 123.1.](results/timeline.svg)

The bars show actual start offsets. The staircase counts completed runs, including repeats and CPU controls. Analysis and cross-checks continued after the reference exited.

## What did the AI agent change?

The researcher supplied the systems, selected [dc1394/openmx4.0_gpu at 5cc04fd](https://github.com/dc1394/openmx4.0_gpu/tree/5cc04fd81d23b0bf178a6eb6cf4b84c6d2c0e8e6), set accuracy and spending limits, and asked to screen small cases first. Codex built the programs, profiled the SCF loop, wrote a C patch, scheduled controls and checked numerical agreement. The GPU kernels and solvers come from the upstream project. All calculations used the original Kohn–Sham model. AI operated the experiments, with no learned surrogate or ML prediction inside SCF.

| DFT algorithm optimization question | Experiment | Measured result |
|---|---|---|
| Which device should diagonalize the Hamiltonian? | Same V100 and MPI layout, only the fork's solver threshold changed | **5.19×** end to end for 42 atoms, **5.80–5.86×** on a second material |
| Does output matter for small systems? | Agent-written [256 KiB merge patch](tools/block_merge.patch), interleaved A/B/B/A on 12 atoms with SOC | **1.19×** end to end, **61×** for copying alone |
| How fast is a full SOC job? | Official OpenMX 4.0.1 on 64 CPU ranks vs a tuned four-V100 configuration | **3.92×** end to end, with hardware, software and MPI layout all changing |

The first test uses an existing switch, the second changes code and the third compares complete systems. This is a case study of AI-assisted electronic structure software optimization. We did not test a new DFT functional or measure how long a human team would take.

## What did it cost?

| Bohrium charges | CNY |
|---|---:|
| 17 finished jobs | 44.22 |
| 4 failed jobs and 3 stopped jobs | 7.00 |
| Build sandbox | 1.85 |
| **Total incremental cloud compute** | **53.07** |

The SOC pair cost CNY 11.01 on CPU and CNY 13.85 on GPU. The extra CNY 2.84 bought 114.95 minutes of wall time. Charges include other experiments, setup, and retries. Model usage, human time, local resources, prior research and upstream development are excluded. The 154-minute interval measures parallel execution. It does not measure total development time.

[Audit the timing and cost data](results/README.md) with `python3 results/campaign.py`. The campaign had 47 completed runs in 24 submitted jobs. Some jobs ran several inputs. The 11 official references enabled 36 comparisons across eight cases, including repeated measurements. All 36 met the reported energy and force tolerances.

## Wall time including forces and file output

| IrTe₂ atoms | SOC | CPU, 64 MPI ranks (s) | 4 × V100 (s) | Speedup | SCF steps on both |
|---:|:---:|---:|---:|---:|---:|
|42|off|124.37|46.62|2.67×|61|
|114|off|322.68|124.09|2.60×|39|
|366|off|837.34|362.51|2.31×|58|
|366|on|9256.07|2359.28|3.92×|72|

Each pair used matching basis sets, pseudopotentials, 300 Ry cutoff, k-point sampling and convergence settings. Mixed precision was disabled. Most large configurations ran once.

For the 366-atom SOC case, absolute differences in total cell energy and total spin moment were 1.31 × 10⁻¹⁰ Ha and 2.60 × 10⁻⁸ μB.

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
- **Grid output.** Replacing byte-wise merging with 256 KiB blocks cut copy time from 5.925 to 0.097 s in a 12-atom SOC test. The full run sped up by 1.19×. Readback verified 145,853,463 bytes of appended grid fragments across three cases.

## Check the results

Run `python3 check.py` with Python 3.8+ to compare iteration counts and recompute time savings from the CSV. No external packages are required.

Run `python3 results/verify.py` to cross-check the rounded table against [paired measurements](results/paired.csv), check the reported energy and force differences, and recompute the [single-card controls](results/controls.csv). The [four-card sampling summary](results/soc_gpu.csv) reports GPU busy fractions during the SOC run. These checks use reduced data. The original IrTe₂ structures, raw calculation logs, and vendor binaries are outside this repository.

## Reproduce the small tests

The [build guide](tools/README.md) includes the pinned source, the [grid merge patch](tools/block_merge.patch), an optional cuSOLVER timer, and a launcher for fresh single points. Start with H₂O to check the installation, GaAs for SOC, and GEL for a second material with the dispatch issue. The preparation script reconstructs the public examples and verifies the measured input hashes. On one V100, GEL took 202.12 s at the fork default and 34.87 / 34.49 s with GPU diagonalization enabled. Test both paths before overriding the threshold on new hardware.


