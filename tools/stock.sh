#!/usr/bin/env bash
set -eo pipefail
top=$PWD
mkdir results
trap 'cd "$top"; tar czf result.tgz results' EXIT
source /opt/intel/oneapi/setvars.sh --force >/dev/null
date -u
echo "Building upstream"
mpiicc --version|head
mpiifort --version|head
grep -m1 'model name' /proc/cpuinfo
sha256sum stock.tgz patch.tgz
cd "$(mktemp -d /tmp/p15stock.XXXXXXXX)"
tar -xzf "$top/stock.tgz"
tar -xzf "$top/patch.tgz" -C source
cd source
echo 'cobjects: $(filter $(patsubst %.c,%.o,$(wildcard *.c)),$(OBJS))' >>makefile
build() {
 make "$@" CC='mpiicc -O3 -fcommon -fp-model precise -qopenmp -I$(MKLROOT)/include -I$(MKLROOT)/include/fftw -I./elpa-2018.05.001' FC='mpiifort -O3 -fp-model precise -qopenmp -I./elpa-2018.05.001' MKLROOT="$MKLROOT" LIB='-L$(MKLROOT)/lib/intel64 -lmkl_scalapack_lp64 -lmkl_intel_lp64 -lmkl_intel_thread -lmkl_core -lmkl_blacs_intelmpi_lp64 -lifcore -lifport -lmpifort -liomp5 -lpthread -lm -ldl'
}
build -j22 cobjects > "$top/results/build.log" 2>&1 || tail -15 "$top/results/build.log"
build -j1 openmx >> "$top/results/build.log" 2>&1 || { tail -45 "$top/results/build.log"; exit 1; }
cp openmx "$top/upstream"
cd "$top"
sha256sum upstream
ldd upstream
date -u
