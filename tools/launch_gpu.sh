#!/bin/bash
set -eo pipefail
ulimit -s unlimited
root=$PWD
work=$(mktemp -d /tmp/p15launch.XXXXXXXX)
mkdir results
archive(){ :; }
if [[ $OPENMX_GPU == 1 ]];then nvidia-smi -L;fi
source ./runtime.sh
sha256sum "$exe" input.dat >results/hashes
date +%s.%N >wall
"${launch[@]}" -np "$1" "$exe" input.dat -nt "$2" 2>&1 |tee log
date +%s.%N >>wall
if [[ "$work" == /tmp/p15launch.???????? ]];then
 gpuclose
 trap - EXIT
 python3 -c 'import sys,shutil;shutil.rmtree(sys.argv[1])' "$work"
fi
