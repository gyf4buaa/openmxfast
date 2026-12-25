# Source from bench.sh before running the fork in its isolated job.
set -eo pipefail
tar xzf "$root/app.tgz" -C "$work"
mkdir "$work/rt"
if [[ -f "$root/nvrt.tgz" ]];then tar xzf "$root/nvrt.tgz" -C "$work/rt";fi
rt="$work/rt"
nv="$rt/opt/nvidia/hpc_sdk/Linux_x86_64/24.7"
mpi=$nv/comm_libs/12.5/openmpi4/openmpi-4.1.5
test -x "$mpi/bin/mpirun"
if [[ -e "$root/wheels.json" ]];then
 (cd "$work";cp "$root/wheels.json" .;python3 -u "$root/cuda_libs.py")
fi
export OPAL_PREFIX="$mpi"
export PATH="$mpi/bin:$nv/cuda/12.5/bin:$PATH"
export LD_LIBRARY_PATH="$work/app/lib:$mpi/lib:$mpi/lib64:$nv/compilers/lib:$nv/cuda/12.5/targets/x86_64-linux/lib:$nv/math_libs/12.5/targets/x86_64-linux/lib:$rt/usr/lib/x86_64-linux-gnu:$rt/lib/x86_64-linux-gnu:$LD_LIBRARY_PATH"
export OMPI_ALLOW_RUN_AS_ROOT=1 OMPI_ALLOW_RUN_AS_ROOT_CONFIRM=1
export LD_LIBRARY_PATH="$work/math:$LD_LIBRARY_PATH"
export OMPI_MCA_pml=ob1 OMPI_MCA_btl=self,vader,tcp OMPI_MCA_coll='^hcoll' OMPI_MCA_mpi_warn_on_fork=0
export OPENMX_CUSOLVER_EMULATION=0 OPENMX_GEMMUL8_DISABLE=1 OPENMX_GEMMUL8_A100_FORWARD_MIN_N=0 OPENMX_GEMMUL8_FORWARD=fp64
export OPENMX_EIGEN_REFINE=0 OPENMX_GRID_PRECISION=fp64 OPENMX_ORBS_EVAL_PRECISION=fp64
export OPENMX_MAGMA_FP32=0 OPENMX_GS2_FP32_PROBE=0 OPENMX_GRID_FP32=0
export CUDA_CACHE_PATH="$work/.nv-cache" CUDA_MODULE_LOADING=LAZY
exe="$work/app/openmx"
launch=(mpirun --allow-run-as-root --oversubscribe --bind-to none)
chmod +x "$exe"
ldd "$exe" |tee "$root/results/deps"
if grep -q 'not found' "$root/results/deps";then echo "Incomplete runtime";exit 1;fi
echo "$mpi"
mpirun --version
mps=0
gpuclose(){
 set +e
 if [[ -n $smi_pid ]];then kill "$smi_pid" 2>/dev/null;wait "$smi_pid" 2>/dev/null;fi
 if [[ $mps == 1 ]];then echo quit | timeout 15s nvidia-cuda-mps-control;fi
 archive
 echo "archive ready $(date -u)"
}
trap gpuclose EXIT
if command -v nvidia-smi >/dev/null && nvidia-smi >"$root/results/smi.txt" 2>&1;then
 head -12 "$root/results/smi.txt"
 nvidia-smi --query-gpu=timestamp,index,utilization.gpu,utilization.memory,memory.used,memory.total,power.draw,clocks.sm --format=csv,nounits -l 1 >"$root/results/samples.csv" 2>&1 &
 smi_pid=$!
 if [[ ${PRIVATE_MPS:-1} == 1 ]] && command -v nvidia-cuda-mps-control >/dev/null;then
  export CUDA_MPS_PIPE_DIRECTORY="$work/mps" CUDA_MPS_LOG_DIRECTORY="$work/mpslogs"
  mkdir -p "$CUDA_MPS_PIPE_DIRECTORY" "$CUDA_MPS_LOG_DIRECTORY"
  if nvidia-cuda-mps-control -d;then mps=1; fi
 fi
 echo "private MPS started=$mps"
fi
