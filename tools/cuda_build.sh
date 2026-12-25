#!/usr/bin/env bash
set -Ee -o pipefail
export DEBIAN_FRONTEND=noninteractive
top=$PWD
mkdir results
scratch=$(mktemp -d /tmp/g4.XXXXXXXX)
finish(){
 rc=$?
 set +e
 cd "$scratch"
 tail -45 compile.log 2>/dev/null
 for f in build/CMakeCache.txt compile.log configure.log install.log sdk.log; do [[ ! -f "$f" ]] || cp "$f" "$top/results/"; done
 if [ -d build ]; then
   find build -type f \( -name config.log -o -name '*-out.log' -o -name 'CMakeError.log' -o -name '*-err.log' \) -size -8M -print0 | tar czf "$top/results/sublogs.tgz" --null -T -
 fi
 cd "$top"
 echo "$rc" > results/rc
 tar czf result.tgz results
 echo "finish $rc $(date -u)"
}
trap finish EXIT
date -u
df -h /tmp /
id -u
grep -m1 'model name' /proc/cpuinfo
cd "$scratch"
python3 "$top/chunks.py" sdk >sdk.log 2>&1 &
sdk_pid=$!
mkdir src src/work kok gem
tar xf "$top/cases.tgz"
ln -s ../cases/data src/DFT_DATA19
mkdir -p src/work/{input_example,large_example,large2_example,large3_example}
tar xzf "$top/fork.tgz" -C src
if [ "${P15_PATCH:-0}" = 1 ]; then python3 "$top/patch_merge.py" src --apply; fi
tar xzf "$top/kok.tgz" --strip-components=1 -C kok
tar xzf "$top/gem.tgz" --strip-components=1 -C gem
echo "deb https://mirrors.aliyun.com/ubuntu jammy main universe" > "$scratch/jammy.list"
echo "deb https://mirrors.aliyun.com/ubuntu jammy-updates main universe" >> "$scratch/jammy.list"
aptx(){ apt-get -o Acquire::Retries=3 -o Acquire::https::Timeout=20 -o Dir::Etc::sourcelist="$scratch/jammy.list" -o Dir::Etc::sourceparts=- "$@"; }
( aptx update && aptx install -y --no-install-recommends gcc-12 g++-12 autoconf automake libtool m4 unzip patch pkg-config zlib1g-dev libnuma1 libatomic1 libgfortran5 libibverbs1 libnl-route-3-200 libnl-3-200 libevent-dev libxml2 ) >install.log 2>&1 || { tail -25 install.log; exit 1; }
python3 -m pip install --disable-pip-version-check --timeout 30 --retries 2 -q cmake==3.31.10 --target "$scratch/cmk" -i https://mirrors.aliyun.com/pypi/simple/ || python3 -m pip install -q cmake==3.31.10 --target "$scratch/cmk" -i https://pypi.org/simple
cm=$scratch/cmk/cmake/data/bin/cmake
"$cm" --version
echo "Host ready $(date -u)"
wait "$sdk_pid" || { cat sdk.log; exit 2; }
python3 -c 'from pathlib import Path; root=Path("nv.deb.parts"); [x.unlink() for x in root.iterdir() if x.name.isdigit() and x.is_file()]'
tail -3 sdk.log
echo "Unpack NVHPC $(date -u)"
dpkg -i nv.deb >dpkg.log 2>&1 || { tail -30 dpkg.log; exit 3; }
python3 -c 'from pathlib import Path; Path("nv.deb").unlink()'
df -h .
tail -5 dpkg.log
nv=/opt/nvidia/hpc_sdk/Linux_x86_64/24.7
mpi=$(find "$nv/comm_libs" -path '*/openmpi4/openmpi-*/bin/mpicc' |head -1)
if [ -z "$mpi" ];then mpi=$(find "$nv/comm_libs" -name mpicc|grep '/openmpi'|head -1);fi
if [ -z "$mpi" ];then mpi="$nv/comm_libs/mpi/bin/mpicc";fi
mpi=$(dirname "$mpi")
export NVHPC_ROOT=$nv NVHPC_CUDA_VERSION=12.5 NVHPC_CUDA_HOME=$nv/cuda/12.5 NVHPC_MPI_BIN=$mpi
export PATH=$mpi:$nv/compilers/bin:$nv/cuda/12.5/bin:$PATH
export OMPI_ALLOW_RUN_AS_ROOT=1 OMPI_ALLOW_RUN_AS_ROOT_CONFIRM=1
export OPAL_PREFIX=$(dirname "$mpi")
export OMPI_MCA_opal_warn_on_missing_libcuda=0
sed -i 's/--enable-nvidia-gpu-kernels/--enable-runtime-threading-support-checks --enable-allow-thread-limiting --without-threading-support-check-during-build --enable-nvidia-gpu-kernels/g' src/source/third_party/build_gpusolver2_stack.sh
export NVCOMPILER_COMM_LIBS_HOME=$nv/comm_libs/12.5
export OMPI_CC=nvc OMPI_FC=nvfortran OMPI_CXX=nvc++
echo "Compilers $(date -u)"
nvc --version
nvcc --version
mpicc --showme
find "$nv" \( -name 'libscalapack_lp64*' -o -name 'libblas_lp64.a' -o -name mpicc \)| head -22
scal=$(find "$nv/comm_libs" -name libscalapack_lp64.a|grep 'openmpi4'|head -1)
if [ -z "$scal" ];then scal=$(find "$nv" -name libscalapack_lp64.a |head -1); fi
scal=$(dirname "$scal")
export LD_LIBRARY_PATH=$nv/compilers/lib:$mpi/../lib:$nv/math_libs/12.5/targets/x86_64-linux/lib:$nv/cuda/12.5/targets/x86_64-linux/lib:$LD_LIBRARY_PATH
echo "Configuring $mpi $scal"
args=(-DOPENMX_GPU_BACKEND=CUDA '-DOPENMX_CUDA_ARCHITECTURES=70;80' -DOPENMX_BUILD_JOBS=14 -DOPENMX_COPY_TO_WORK=ON -DOPENMX_NVHPC_NOVECT=ON -DOPENMX_FORCE_HNL_HOST_OPENMP=ON -DOPENMX_FFTW_X86_SIMD=ON -DFFTW3_CC=/usr/bin/gcc-12 -DFFTW3_CFLAGS=-O3 -DOPENMX_CPU_FLAGS=-tp=haswell -DGPUSOLVER2_ELPA_KERNELS=avx2 -DGPUSOLVER2_HOST_CC=/usr/bin/gcc-12 -DGPUSOLVER2_HOST_CXX=/usr/bin/g++-12 -DNVCC_HOST=/usr/bin/g++-12 -DCMAKE_C_COMPILER=/usr/bin/gcc-12 -DCMAKE_CXX_COMPILER=/usr/bin/g++-12 -DCMAKE_CUDA_HOST_COMPILER=/usr/bin/g++-12 -DNVPL_SCALAPACK_LIB="$scal/libscalapack_lp64.a" -DGPUSOLVER2_SCALAPACK_SO="$scal/libscalapack_lp64.so" -DFETCHCONTENT_SOURCE_DIR_KOKKOS="$scratch/kok" -DGEMMUL8_DIR="$scratch/gem" -DBUILD_TESTING=OFF -DWITH_MAGMA=0)
args+=("-DFFTW3_CFLAGS=-O3 -mavx2 -mfma" -DOPENMX_BUILD_JOBS=8)
"$cm" -S src -B build "${args[@]}" 2>&1|tee configure.log
echo "Build $(date -u)"
"$cm" --build build --target openmx --parallel 10 >compile.log 2>&1 &
pid=$!
while kill -0 "$pid" 2>/dev/null; do sleep 15; echo "Build $(date -u)"; tail -3 compile.log; grep -E 'error:|Error [0-9]|NV[C][+-]*-S-' compile.log | head -6 || :; done
wait "$pid"
echo "Link $(date -u)"
sha256sum build/openmx
ldd build/openmx |tee "$top/results/deps"
ls -lh src/work
mkdir app
cp -a src/work/. app/
cp build/openmx app/openmx
tar czf "$top/app.tgz" app
echo "Packing runtime"
python3 "$top/bundle.py" "$nv" "$mpi" > list.txt
if [ "${SLIM:-1}" = 1 ]; then
 grep -Ev '/lib(cusolver|cublas|cublasLt|cusparse|cudart|nvJitLink)\.so' list.txt >host.lst
 cp host.lst list.txt
fi
tar -C / -czf "$top/nvrt.tgz" -T "$scratch/list.txt"
du -h "$top/"*.tgz
