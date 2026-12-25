#!/usr/bin/env python3
"""Prepare a fresh OpenMX 4 GPU run with unchanged SCF physics.
Usage: python3 run_openmx.py input.dat new_dir --data DFT_DATA19 -n 4 -t 3
"""
import argparse,hashlib,json,os,re,shutil,subprocess,sys,tarfile
from pathlib import Path
home=Path(__file__).resolve().parent
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('input',type=Path);p.add_argument('out',type=Path)
p.add_argument('-n',type=int,required=True);p.add_argument('-t',type=int,required=True)
p.add_argument('--data',type=Path,help='PAO/VPS data root. Defaults to the path in the input, relative to that .dat file.')
p.add_argument('--device',choices=('gpu','distributed','cpu'),default='gpu')
p.add_argument('--merge',choices=('block','legacy','verify'),default='block',
               help='Output merge mode. Requires the block_merge patch.')
p.add_argument('--band-offload',action='store_true',help='Enable collinear Band GPU solves below 800. Benchmark first.')
p.add_argument('--stage-grid',action='store_true',help='Stage grid tables and allow distributed GPU capacity fallback. Tested on periodic Gamma SOC.')
p.add_argument('--profile',action='store_true',help='Enable phase logs without the optional LD_PRELOAD timer.')
p.add_argument('--mps',action='store_true',help='Private CUDA MPS on a dedicated compute instance.')
p.add_argument('--prepare-only',action='store_true')
a=p.parse_args()
if min(a.n,a.t)<1:p.error('positive MPI and thread counts required')
if a.out.exists():p.error('output path must be new')
src=a.input.read_bytes();s=src.decode('utf-8')
def values(k):
 return re.findall(r'(?im)^[ \t]*'+re.escape(k)+r'[ \t]+([^#\n\r]+)',s)
def single(k,default=''):
 vals=values(k)
 if len(vals)>1:p.error('duplicate '+k)
 return vals[0].strip() if vals else default
if single('scf.restart','off').lower() not in ('off','0','no','false'):p.error('This launcher is for fresh runs only. Use the native executable for restarts.')
if single('scf.eigenvaluesolver','cluster').lower() not in ('cluster','band'):
 p.error('Only band and cluster are validated by this wrapper. Other solver types are available through the executable.')
if a.device=='distributed' and single('scf.eigenvaluesolver','cluster').lower()=='band' and single('scf.kgrid').split()!=['1','1','1']:
 p.error('gpusolver2 is for Cluster or single Gamma periodic calculations.')
if a.band_offload and a.device!='gpu':p.error('--band-offload requires --device gpu')
if a.stage_grid and a.device!='gpu':p.error('--stage-grid requires --device gpu')
if a.mps and a.device=='cpu':p.error('MPS requires a GPU run')
data=a.data or a.input.resolve().parent/single('DATA.PATH','./data')
if not all((data/f).is_dir() for f in ('PAO','VPS')):p.error('point --data to the directory containing PAO and VPS')
if not re.fullmatch(r'[A-Za-z0-9_.+-]+',single('System.Name','calc')):p.error('Use a simple System.Name without directories')
# Preserve the legacy spelling in upstream examples when already set to ./.
legacy_dir=single('System.CurrrentDirectory')=='./' and not single('System.CurrentDirectory')
for k in ['System.CurrrentDirectory','scf.eigen.lib','scf.fp32.enable','scf.gemmul8.enable']:
 if legacy_dir and k=='System.CurrrentDirectory':continue
 single(k)
 s=re.sub(r'(?im)^[ \t]*'+re.escape(k)+r'[ \t]+[^\r\n]*(?:\r?\n|$)','',s)
for k,v in [('System.CurrentDirectory','./'),('DATA.PATH','./data')]:
 if legacy_dir and k=='System.CurrentDirectory':continue
 if single(k):s=re.sub(r'(?im)^[ \t]*'+re.escape(k)+r'[ \t]+[^\r\n]*',k+' '+v,s)
 else:s=s.rstrip()+'\n'+k+' '+v+'\n'
s=s.rstrip()+'\n'
if not values('scf.restart'):s+='scf.restart off\n'
s+='scf.eigen.lib '+('gpusolver2' if a.device=='distributed' else 'gpusolver')+'\nscf.fp32.enable off\nscf.gemmul8.enable off\n'
a.out.mkdir(parents=True)
dest=a.out.resolve()
if a.prepare_only and os.name=='nt':
 (dest/'DATA_ROOT.txt').write_text(str(data.resolve())+'\n',encoding='utf8')
else:
 (dest/'data').symlink_to(data.resolve(),target_is_directory=True)
(dest/'input.dat').write_bytes(s.encode())
settings=dict(mpi=a.n,threads=a.t,device=a.device,merge=a.merge,band_offload=a.band_offload,stage_grid=a.stage_grid,profile=a.profile,mps=a.mps,
 original_sha256=hashlib.sha256(src).hexdigest(),input_sha256=hashlib.sha256(s.encode()).hexdigest())
(dest/'run.json').write_text(json.dumps(settings,indent=2))
if a.prepare_only:sys.exit()
if sys.platform!='linux':p.error('Linux x86_64 required')
for f in ['app.tgz','nvrt.tgz','cuda_libs.py','chunks.py','wheels.json','runtime.sh']:
 if not (home/f).is_file():p.error('missing '+f)
 (dest/f).symlink_to(home/f)
# Isolate overrides so precision or solver choices do not leak in from another run.
env={k:v for k,v in os.environ.items() if not k.startswith(('OPENMX_','P15_','GEMMUL8_'))}
env.update(PRIVATE_MPS=str(int(a.mps)),OMP_DYNAMIC='FALSE',OMP_NUM_THREADS=str(a.t),OPENBLAS_NUM_THREADS=str(a.t),MKL_NUM_THREADS=str(a.t),
 OPENMX_GPU=str(int(a.device!='cpu')),P15_MERGE=a.merge)
if a.band_offload:env.update(OPENMX_BAND_GPU_SWITCH_NUM='1')
if a.stage_grid:env.update(OPENMX_SETHAM_GPU_RESIDENT='0',OPENMX_CLUSTER_GS2_FALLBACK='on')
if a.profile:env.update(OPENMX_CLUSTER_PROFILE='1',OPENMX_BAND_PROFILE='1',OPENMX_GS2_PROFILE='1')
code=subprocess.call(['bash',str(home/'launch_gpu.sh'),str(a.n),str(a.t)],cwd=dest,env=env)
if code:sys.exit(code)
found=[False,False]
checked=0
with (dest/'log').open('rb') as f:
 for b in f:
  if a.merge=='verify' and b'P15_MERGE mode=verify' in b:
   m=re.search(rb'bytes=(\d+) .*checked=1\b',b)
   if not m:sys.exit('Missing merge verification status')
   checked+=int(m[1])
  if b'The SCF was not fully achieved' in b or b'SCF unconverged' in b:sys.exit('SCF convergence failure')
  if b'The SCF was achieved' in b or b'SCF converged after' in b:found[0]=True
  if b'normally finished' in b:found[1]=True
if not all(found):sys.exit('Missing a convergence or termination marker. Inspect log before accepting the run.')
if a.merge=='verify' and not checked:sys.exit('No verified output fragments. Check file output and patch.')
if checked:print('Verified output bytes:',checked)
print('Run finished. Inspect log, *.out and results/samples.csv in',dest)
