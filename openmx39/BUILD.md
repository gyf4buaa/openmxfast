# Preparing the OpenMX 3.9 CPU experiments

[Results](README.md) · [中文报告](README.zh-CN.md) · [Run table](runs.csv) · [Patch manifest](patches/series.json)

Start with `python3 openmx39/verify.py` from the repository root. This checks the published data without running OpenMX. The steps below prepare the experimental CPU code for a separate Linux build. They require your own compatible input. The private benchmark geometries are omitted.

## Provenance

Use the [original OpenMX 3.9 release](https://www.openmx-square.org/openmx3.9.tar.gz) from the [OpenMX project](https://www.openmx-square.org/download.html), without the 3.9.9 update. The SHA-256 of the downloaded archive used for the comparison was `27bb56bd4d1582d33ad32108fb239b546bdd1bdffd6f5b739b4423da1ab93ae2`.

The measurements used a restored local 3.9 tree. Of 439 source files, 437 matched the release byte for byte. The differences were build settings in `makefile` and a local `SCF2File.c` modification behind `HS.fileout`, which was off in the inputs. Both builds used explicit compiler and library settings. All four PAO/VPS files matched the release. This public series starts from the pristine release and leaves its `SCF2File.c` intact. The official makefile is edited only in disposable build copies.

The patch series was reapplied and the resulting files checked locally against the reconstructed experiment stages. The public build wrapper passed a Bash syntax check. No new Linux compilation or timed DFT run was performed for this publication. Minor changes in compiler, math library or rank placement can affect a converged solution. Recheck every candidate against a fresh reference.

## Select a stopping point in the patch series

Stages are cumulative. Stop at the stage in the table, even if later patches exist. The decimal `P15` environment variable selects code paths in the corresponding executable. Use the `stage` and `mask` columns in [runs.csv](runs.csv) together.

| Stage | Experiment | MPI ranks | P15 |
|---|---|---:|---:|
| stock | Restored reference counterpart, official source | as paired | 0 |
| E | 366, no SOC, primary A–B–B–A candidate | 64 | 61486 |
| G | 366, spinor SOC | 64 | 130622 |
| H | 366, screening off / layer / half / uniform | 64 | 28718 / 61486 / 2158638 / 192558 |
| J | 366, tuned scalar | 64 or 48 | 14741550 |
| J | 366, extended basis, original mixing | 64 | 12611629 |
| K | Extended basis, rejected geometry-based trial | 64 | 146862126 |
| P | 42 or 114, 4×4×1 | 32 or 64 | 45101 |

These are research implementations. Some paths explicitly guard the atom count, grid dimensions, geometry, solver and spin settings. Keep the guards enabled. An abort means that path cannot be assumed to support the input. The Band branch inherits legacy PZGEMM calls with real scalar addresses for complex parameters. Audit this interface and repeat the controls before porting it to a different toolchain. The custom affinity experiment `scale-Pin64` used a separate placement wrapper and is only reported for context.

## Make isolated builds

Use a fresh directory on Linux x86-64 with Git, Bash, GNU make, Python 3.8+ and AVX-512. The measured configuration used Intel oneAPI 2022 classic `mpiicc` and `mpiifort`, Intel MPI 2021.5, MKL LP64, ScaLAPACK and Intel BLACS. The following example starts at the repository root with a separately downloaded archive. It prepares only stock and stage E.

~~~bash
set -eo pipefail
pkg="$PWD/openmx39"
archive="$PWD/openmx3.9.tar.gz"
echo "27bb56bd4d1582d33ad32108fb239b546bdd1bdffd6f5b739b4423da1ab93ae2  $archive" | sha256sum -c -
builddir=$(mktemp -d)
cd "$builddir"
mkdir original A B
tar -xzf "$archive" -C original
src=$(find "$PWD/original" -type d -name source -print -quit)
test -f "$src/openmx.c"
python3 "$pkg/prepare.py" "$src" A/source stock
python3 "$pkg/prepare.py" "$src" B/source E
(cd A && bash "$pkg/build.sh" stock)
(cd B && bash "$pkg/build.sh" opt)
~~~

[prepare.py](prepare.py) checks the affected input files, patch hashes and output file hashes after each step. Use a new destination for every build. [build.sh](build.sh) expects the Intel setup script under `/opt/intel/oneapi`. Run it with Bash. It builds in the new copy and writes a build log beside it.

## Run a paired test

The primary node exposed 48 physical cores with SMT, 96 logical CPUs and about 384 GiB of RAM. Allocate a single exclusive node. Allow at least 20 GB of local scratch per trial and 4 GiB of free shared mapping space on `/dev/shm` or `/tmp` with `posix_fallocate` support. The 48-rank tests used the default unpinned policy. Rank count alone does not guarantee one rank per physical core.

Set `INPUT` to the absolute path of a compatible `calc.dat` with an absolute `DATA.PATH`. Keep `scf.restart off`, `HS.fileout off` and a fresh, separate output directory per launch. The original inputs used `scf.criterion 1.0e-7`, PBE, 300 Ry, 300 K, RMM-DIISK, Ir7.0 and Te7.0 with PBE19. Do not change any physical or convergence parameter between runs.

~~~bash
# Continue in the build directory with INPUT already set.
set -eo pipefail
source /opt/intel/oneapi/setvars.sh --force >/dev/null
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
export I_MPI_FABRICS=shm I_MPI_PIN=0
ulimit -s unlimited
test -f "$INPUT"
for trial in A1 B1 B2 A2; do
    mkdir "$trial"
    cp "$INPUT" "$trial/calc.dat"
    if [[ $trial == A* ]]; then
        exe="$PWD/A/stock"
        export P15=0
    else
        exe="$PWD/B/opt"
        export P15=61486
    fi
    (
        cd "$trial"
        date +%s.%N >wall
        mpirun -np 64 "$exe" calc.dat 2>&1 | tee log
        date +%s.%N >>wall
        grep -q 'normally finished' log
    )
done
~~~

Subtract the two timestamps for each run. Check that the SCF ended at the first step satisfying both criteria, compare all atoms in the same order, and inspect energy and force differences for every pairing as in the [report](README.md). Compare the means of accepted full runs. A successful process exit by itself is insufficient.

## License and attribution

OpenMX was developed by Taisuke Ozaki and the OpenMX contributors. The diffs include context from their source. The P15 changes and scripts here are distributed under the [GNU General Public License v3](../tools/COPYING). Upstream copyright notices and license terms continue to apply. Obtain the source and atomic data from the OpenMX project. No Intel libraries or compiled executables are bundled.
