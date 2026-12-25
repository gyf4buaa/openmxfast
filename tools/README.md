# Build and test OpenMX 4 GPU

[Overview](../README.md) · [中文实测](../README.zh-CN.md) · [Paired data](../results/paired.csv)

This directory contains additions to [dc1394/openmx4.0_gpu at 5cc04fd81d23b0bf178a6eb6cf4b84c6d2c0e8e6](https://github.com/dc1394/openmx4.0_gpu/tree/5cc04fd81d23b0bf178a6eb6cf4b84c6d2c0e8e6). The upstream project provides the GPU kernels, eigensolvers, and device switches. This repository adds a host-side grid output change, a measurement harness, and checked configurations. The release includes scripts to obtain source and prepare public examples. The original IrTe₂ coordinates and full logs remain private.

**中文快速说明**　以下构建步骤限全新、可丢弃的 Linux 容器。构建脚本会安装系统软件包，下载 NVIDIA SDK，并写入容器的系统目录。不要在日常工作机或集群登录节点直接执行。已有上游源码的用户可只应用补丁。建议按 H₂O、GaAs、GEL 顺序测试。下文的同分支 CPU 对照与官方 CPU 基准使用不同的程序。请用独占 GPU 运行带有 `--mps` 的命令。

## Patch an existing upstream checkout

Use a clean source copy at the revision above. Apply the change once, then rebuild using the upstream instructions. From this repository's root, with the upstream tree next to it, run

```bash
patch_file="$PWD/tools/block_merge.patch"
git -C ../openmx4.0_gpu apply --check "$patch_file"
git -C ../openmx4.0_gpu apply --whitespace=nowarn "$patch_file"
```

The source contains mixed line endings. Preserve them in the checkout. The SHA-256 of the original `source/OutData.c` is `733cdc017a911148a050d5b071ce6a43ec6cad7dde2a3e9e66855eed80854194`. The patched file hashes to `059d3446dec3b480aa02a578bed0ecb527c9a46a0356fd3a7b178ccc04823308`. The automated build runs [patch_merge.py](patch_merge.py) instead and checks against the same diff.

Three byte-wise loops now use a 256 KiB host buffer. Fragment order, output formatting and the existing MPI barriers are preserved. With a patched executable, set `P15_MERGE` to `legacy` for the byte loop with timing, `block` for buffered copying, or `verify` for readback of the newly appended bytes. Readback is a separate correctness test. The selector in the launcher is `--merge`. Existing output data should never be used as the working directory for a new run.

## Build in an isolated container

Only run the installation recipe inside a **fresh disposable Ubuntu 22.04 x86-64 container** with root access, Python 3.10+, pip, Bash, a C compiler toolchain, internet access and at least 40 GB of free temporary space. Review [cuda_build.sh](cuda_build.sh) before use. It installs packages and NVHPC inside the container. The original build used NVHPC 24.7, CUDA 12.5, GCC 12, CMake 3.31.10, Open MPI 4.1.5, AVX2/FMA, and CUDA targets sm_70 and sm_80. Runtime tests used V100-SXM2 32 GB only.

Start with a clean copy of this directory. From the repository root run

```bash
cd tools
python3 sources.py cuda
python3 examples.py
P15_PATCH=1 SLIM=1 bash cuda_build.sh
tar -xzf cases.tgz
```

- [sources.py](sources.py) verifies the GPU source archive, Kokkos and GEMMul8. [examples.py](examples.py) reads the archive and reconstructs three examples from upstream using [the measured file hashes](examples.json). It writes a new cases.tgz. H₂O uses a single point in place of geometry optimization. GaAs retains SOC. GEL retains its original 2×6×2 sampling and 160 Ry cutoff.
- For an unmodified comparison, set `P15_PATCH=0` in a separate clean build directory. The ELPA build uses runtime MPI thread checks in place of the failing singleton build probe. The actual binaries ran on the cluster. The consolidated build script and public example packaging have not undergone a separate clean GPU rebuild together.
- The local runtime uses app.tgz and nvrt.tgz from the build. It downloads six shared libraries from versioned wheels, verified against [wheels.json](wheels.json), on each fresh run. Allow at least 5 GB of temporary space per run, plus native OpenMX output. Use a compatible Linux NVIDIA driver and check your runtime's terms before distributing any generated bundles.
- To build the **official OpenMX 4.0.1 CPU** executable, use another fresh directory inside an Intel oneAPI 2022 container with Intel MPI, MKL, mpiicc and mpiifort available. Run `python3 sources.py cpu` followed by `bash stock.sh`. The script produces `upstream`. Run it with Intel MPI and the corresponding official input from a directory containing the data link, e.g. `cd cases && OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 mpirun -np 4 ../upstream H2O.official -nt 1`. Isolate each run since all examples share the output prefix calc.

## Test small systems first

From tools after the GPU build, use separate new directories for every run. Prepare the examples with `tar -xzf cases.tgz` if needed. CUDA MPS is optional and should only be started on dedicated GPUs.

```bash
python3 run_openmx.py cases/H2O.official trial-water -n 1 -t 4 --merge verify
python3 run_openmx.py cases/GaAs.official trial-gaas -n 4 -t 3 --mps --profile

# One V100, four MPI ranks, three OpenMP threads each
python3 run_openmx.py cases/GEL.official trial-default -n 4 -t 3 --mps
python3 run_openmx.py cases/GEL.official trial-gpu -n 4 -t 3 --mps --band-offload
python3 compare_fresh.py trial-default trial-gpu
```

Use `--prepare-only` for an input check without launching MPI. For another material supply a fresh Band or Cluster single-point input and `--data /path/to/DFT_DATA19`. Both runs must point to the same unchanged PAO and VPS files. The launcher isolates precision-related settings, turns off FP32 and GEMMul8, disables restart, and records the input and MPI layout. Verify backend selection in the logs. `--device cpu` uses the GPU fork's CPU path. It differs from the official reference above.

[compare_fresh.py](compare_fresh.py) requires the same source input, effective settings apart from solver selection, and the same data directory. Specify System.Name, MD.Type Nomd, scf.criterion, scf.maxIter and sufficient stdout detail. It checks the SCF history, final total energy, atom order, positions and all force components. A comparison passes at absolute whole-cell energy difference ≤ 10⁻⁷ Ha and maximum force-component difference ≤ 10⁻⁸ Ha/bohr, with matching printed coordinates to within 0.00001 Å. The comparator is intended for the standard stopping rule exercised here. Missing evidence or unsupported log formats fail the check.

## Interpreting the measurements

| Case | GPU layout | Device settings |
|---|---|---|
| 42 atoms, collinear | 8 MPI × 4 threads | `--band-offload` |
| 114 atoms, collinear | 8 × 4 | default dispatch |
| 366 atoms, collinear | 16 × 3 | `--profile` |
| 366 atoms, SOC | 16 × 3 | `--profile --stage-grid` |

The headline comparisons used four V100s with MPS, an output patch and the official CPU build at 64 MPI × 1 thread. The GPU hosts had Xeon Platinum 8163 CPUs, while CPU-only nodes reported Granite Rapids. Both used cold starts, PBE19 datasets, Ir7.0-s3p2d2 and Te7.0-s3p2d2, 300 Ry, 300 K, RMM-DIISK, 200 maximum steps and a 10⁻⁷ Ha criterion. Sampling was 4×4×1 for 42 and 114 atoms and 1×1×1 for 366 atoms. Wall time spans MPI launch to exit, excluding software setup, queue time and archive transfers.

- `--band-offload` sets `OPENMX_BAND_GPU_SWITCH_NUM=1`. In [controls.csv](../results/controls.csv), compare baseline with bandgpu for the unpatched 42-atom test, or fastband with block for patched GEL. Both comparisons used one V100. Validate on the target machine before adopting this setting.
- `--stage-grid` sets `OPENMX_SETHAM_GPU_RESIDENT=0` and `OPENMX_CLUSTER_GS2_FALLBACK=on`. The completed SOC run distributed grid work while one card handled dense diagonalization. The separate `--device distributed` ELPA/COSMA trial was stopped after the first few steps. No final accuracy or speed result is claimed for that trial.
- For I/O compare the four miniSOC rows in execution order A/B/B/A (legacy/block/block/legacy). The three verify rows report separate readback checks. miniSOC was a constructed 12-atom test. GEL is the public V/O/H example.
- [paired.csv](../results/paired.csv) records per-stage maxima over MPI ranks. These times include waits and need not sum to wall time. pre_norm and post_norm are the penultimate and final printed NormRD. For these runs the final absolute change in electronic energy and the **previous** squared NormRD were checked against the input criterion and ten times that criterion, respectively. GPU busy percentages are approximately one-second samples, not throughput measurements.
- For separate diagnostics, build [solver_timer.c](solver_timer.c) with `cc -O2 -shared -fPIC solver_timer.c -ldl -o solver_timer.so` and add `-x LD_PRELOAD=/absolute/path/solver_timer.so` to an Open MPI invocation using the tested cuSOLVER DN 64-bit interface. CUDA events synchronize the stream. Do not mix these timings with uninstrumented results.

## Attribution

OpenMX is developed by Taisuke Ozaki and contributors. The [upstream GPU fork](https://github.com/dc1394/openmx4.0_gpu/tree/5cc04fd81d23b0bf178a6eb6cf4b84c6d2c0e8e6) identifies its derivative work as GPL-3.0-or-later. The output patch modifies its OutData.c in three places and inserts [the block-copy helper](block_merge.h). See [COPYING](COPYING) for the upstream license text. External projects, datasets, SDKs and libraries retain their own notices and terms.
