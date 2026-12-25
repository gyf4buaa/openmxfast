import os, sys,re,subprocess
from pathlib import Path
sdk=Path(sys.argv[1]); mpi=Path(sys.argv[2]).parent.resolve()
paths=set()
def add(p):
 p=Path(os.path.normpath(p))
 while p.is_symlink():
  paths.add(str(p).lstrip('/'))
  p=Path(os.path.normpath(p.parent/os.readlink(p)))
 if p.is_file():paths.add(str(p).lstrip('/'))
def deps(p):
 t=subprocess.run(['ldd',str(p)],capture_output=True,text=True).stdout
 for v in re.findall(r'=> (/\S+)',t):
  if v.startswith(str(sdk)):add(Path(v))
  elif any(s in Path(v).name for s in ['libnuma','libibverbs','libnl-','libevent','libhwloc','libxml2','libpciaccess','libgfortran','libquadmath','libatomic','libucp','libucs','libicu','libfabric','libpsm','libpmix','libmunge','liblzma','libzstd','libstdc++']):
   add(Path(v))
deps('app/openmx')
for p in (mpi/'bin').rglob('*'):
 if p.name in ['mpirun','orterun','orted','mpiexec','ompi_info']:add(p);deps(p.resolve())
for folder in ['lib','lib64','etc','share']:
 for p in (mpi/folder).rglob('*'):
  if not p.is_dir() and p.suffix not in ['.a','.la','.mod','.h','.f90']:add(p)
for p in (sdk/'compilers/lib').glob('*.so*'):
 if any(k in p.name for k in ['acc','pg','omp','nv','fortran']):add(p)
for x in sorted(paths):print(x)
