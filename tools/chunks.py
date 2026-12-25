from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import urllib.request,sys,hashlib,time,os
def fetch(url,n,path,digest='',block=8388608,nw=8):
 path=Path(path)
 scratch=path.parent/(path.name+'.parts')
 scratch.mkdir(exist_ok=True,parents=True)
 def part(offset):
  out=scratch/str(offset)
  end=min(n,offset+block)-1
  if out.exists() and out.stat().st_size==end-offset+1:return out
  for trial in range(5):
   try:
    req=urllib.request.Request(url,headers={'Range':'bytes=%d-%d'%(offset,end),'User-Agent':'curl/8.13'})
    with urllib.request.urlopen(req,timeout=50) as r:
     if r.status!=206 or r.headers['Content-Range']!=f'bytes {offset}-{end}/{n}':raise ValueError(r.status,r.headers.get("Content-Range"))
     data=r.read(end-offset+2)
     if len(data)!=end-offset+1:raise IOError("short read")
     out.write_bytes(data)
     return out
   except Exception as e:
    if trial==4:raise
    if offset==0: print('retry',type(e).__name__,str(e)[:130],flush=True)
    time.sleep(1+trial)
 t=time.time();h=hashlib.sha256()
 with ThreadPoolExecutor(nw) as ex, (path.parent/(path.name+'.partial')).open('wb') as f:
  for k,p in enumerate(ex.map(part,range(0,n,block))):
   b=p.read_bytes();f.write(b);h.update(b)
   if k%20==0:print('received',f.tell(),round(time.time()-t,2),flush=True)
 if digest and h.hexdigest()!=digest:raise ValueError('Bad digest')
 print('sha256',h.hexdigest(),flush=True)
 os.replace(path.parent/(path.name+'.partial'),path)
if __name__=='__main__':
 if sys.argv[1]=='sdk':
  fetch('https://developer.download.nvidia.com/hpc-sdk/ubuntu/amd64/nvhpc-24-7_24.7-0_amd64.deb',3631442908,'nv.deb','48b0f069baf0a18a4f98eecd272c059081518255ef3ff0e320591eb7163b879c',16777216,8)
 else:fetch('https://www.openmx-square.org/openmx4.0.tar.gz',190940754,'up.tgz','',2097152,8)
