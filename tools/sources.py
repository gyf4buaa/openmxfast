"""Fetch the source archives and reproduce the two source projections. Run inside a fresh build directory."""
from pathlib import Path
import copy,sys,hashlib,tarfile,shutil,urllib.request
H='https://codeload.github.com/'
src={
 'gpu':(H+'dc1394/openmx4.0_gpu/tar.gz/5cc04fd81d23b0bf178a6eb6cf4b84c6d2c0e8e6','41a0913c4a5cc127056b93eca68d3dcd24e1938548dffa40b6aef94fbfe6668f'),
 'kok':(H+'kokkos/kokkos/tar.gz/refs/tags/5.2.2','491fe02cb127559dd3c996f6693686f1eab00a53fd5c184e18e663896884175e'),
 'gem':(H+'RIKEN-RCCS/GEMMul8/tar.gz/d8d390125964c7f1c60d5f1e0e5d9656e5614852','52e9aceb8111f9f54836b7888480e8418cc94a8a51ccaad941f5e6d11e928dce'),
 'up':('https://www.openmx-square.org/openmx4.0.tar.gz','8d5338faf70885f276352bbd2826cdfed2ffd08f33eca58752666d79a7d0c3bf'),
 'patch':('https://www.openmx-square.org/bugfixed/26May08/patch4.0.1.tar.gz','c5312eeee13e17e0123beeb4eb2379bcf7c7cafa1815b1dcf6846452f9620bef')}
def fetch(k):
 url,expected=src[k];p=Path(k+'.tgz')
 if not p.exists():
  print(url,flush=True)
  with urllib.request.urlopen(url,timeout=180) as f,p.with_suffix('.part').open('wb') as w:
   shutil.copyfileobj(f,w,1024**2)
  p.with_suffix('.part').replace(p)
 h=hashlib.sha256()
 with p.open('rb') as r:
  for b in iter(lambda:r.read(1024**2),b''):h.update(b)
 if h.hexdigest()!=expected:raise ValueError('Different archive, check upstream release: '+k+' '+h.hexdigest())
 print(k,expected)
def pack(archive,target,prefixes):
 with tarfile.open(archive,'r:gz') as src,tarfile.open(target,'w:gz',compresslevel=2) as out:
  for m in src:
   if '/' not in m.name:continue
   n=m.name.split('/',1)[1]
   if n.split('/',1)[0] not in prefixes or '..' in n.split('/'):continue
   new=copy.copy(m);new.name=n
   if m.isfile():out.addfile(new,src.extractfile(m))
   elif m.isdir() or m.issym():out.addfile(new)
if __name__=='__main__':
 if 'cuda' in sys.argv:
  for k in ['gpu','kok','gem']:fetch(k)
  pack('gpu.tgz','fork.tgz',{'cmake','tools','source','core','modules','CMakeLists.txt','LICENSE','LICENSES','tests','Makefile'})
 if 'cpu' in sys.argv:
  for k in ['up','patch']:fetch(k)
  pack('up.tgz','stock.tgz',{'source'})
