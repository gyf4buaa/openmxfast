#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Run once in a fresh build directory that contains ./source from prepare.py.
set -eo pipefail
[[ $# == 1 && ( "$1" == stock || "$1" == opt ) ]] || exit 2
test -f source/openmx.c
test ! -e "$1"
test ! -e build.log
if [[ "$1" == opt ]]; then test -f source/kernels.c; else test ! -e source/kernels.c; fi
source /opt/intel/oneapi/setvars.sh --force >/dev/null
cd source
build() {
 make "$@" CC='mpiicc -O2 -qopenmp -I$(MKLROOT)/include/fftw -I./elpa-2018.05.001' FC='mpiifort -O2 -qopenmp -I./elpa-2018.05.001' MKLROOT="$MKLROOT" LIB='-L$(MKLROOT)/lib/intel64 -lmkl_scalapack_lp64 -lmkl_intel_lp64 -lmkl_intel_thread -lmkl_core -lmkl_blacs_intelmpi_lp64 -lifcore -lifport -lmpifort -liomp5 -lpthread -lm -ldl'
}
if [ "$1" != stock ]; then
 grep -q '^OBJS    = openmx.o' makefile
 sed -i 's/^OBJS    = openmx.o/OBJS    = stats.o kernels.o openmx.o/' makefile
 mpiicc -O2 -qopenmp -I"$MKLROOT"/include/fftw -I./elpa-2018.05.001 -c stats.c
 mpiicc -O3 -xCORE-AVX512 -qopt-zmm-usage=high -fp-model precise -no-fma -qopenmp -I"$MKLROOT"/include/fftw -I./elpa-2018.05.001 -c kernels.c
fi
echo 'cobjects: $(filter $(patsubst %.c,%.o,$(wildcard *.c)),$(OBJS))' >> makefile
build -j16 cobjects > ../build.log 2>&1 || { tail -20 ../build.log; exit 1; }
build -j1 openmx >> ../build.log 2>&1 || { tail -40 ../build.log; exit 1; }
cp openmx ../"$1"
cd ..
ldd ./"$1"
sha256sum "$1"
