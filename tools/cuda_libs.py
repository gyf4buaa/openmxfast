"""Unpack only CUDA 12.5 Linux runtime DSOs. Verify versioned wheel digests."""
from pathlib import Path
import sys, urllib.request,os,hashlib,concurrent.futures as cf,zipfile,json,re,shutil,time
packages={'cublas':'12.5.3.2','cusolver':'11.6.3.83','cusparse':'12.5.1.3','cuda-runtime':'12.5.82','nvjitlink':'12.5.82'}
def wheels(name):
 v=packages[name]
 url='https://pypi.org/pypi/nvidia-'+name+'-cu12/'+v+'/json'
 data=json.load(urllib.request.urlopen(url,timeout=20))
 matches=[q for q in data['urls'] if q['filename'].endswith('x86_64.whl') and 'manylinux' in q['filename']]
 m=matches[0]
 return (name,[m['url'],m['digests']['sha256'],m['size']])
def digest(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for x in iter(lambda:f.read(1024**2),b''):h.update(x)
 return h.hexdigest()
def unpack_one(kv):
 name,(url,sha,n)=kv
 p=Path(name+'.whl')
 remote=[url.replace('https://files.pythonhosted.org/packages/','https://mirrors.aliyun.com/pypi/packages/'),url,url.replace('https://files.pythonhosted.org/packages/','https://mirrors.tuna.tsinghua.edu.cn/pypi/web/packages/')]
 t=time.time()
 if n>50000000:
  try:
   import chunks
   chunks.fetch(remote[0],n,p,sha,12582912,5)
  except Exception as e:print(name,'ranges',type(e).__name__,flush=True)
 for j,link in enumerate(remote):
  try:
   if not p.exists() or p.stat().st_size!=n or digest(p)!=sha:
    with urllib.request.urlopen(link,timeout=40) as u,p.open('wb') as f:shutil.copyfileobj(u,f,1024*1024)
    if p.stat().st_size!=n or digest(p)!=sha:raise ValueError('digest')
   break
  except Exception as e:
   print(name,j,type(e).__name__,flush=True)
   if j==len(remote)-1:raise
 with zipfile.ZipFile(p) as z:
  for f in z.namelist():
   if re.fullmatch(r'lib(cusolver|cublas|cublasLt|cusparse|cudart|nvJitLink)\.so\.\d+',Path(f).name):
    path=Path('math')/Path(f).name
    with z.open(f) as r, path.open('wb') as w:shutil.copyfileobj(r,w,1024**2)
    print(path.name,round(time.time()-t,2),digest(path),flush=True)
if __name__=='__main__':
 with cf.ThreadPoolExecutor(5) as pool:
  if '--resolve' in sys.argv:
   out=dict(pool.map(wheels,packages))
   Path('wheels.json').write_text(json.dumps(out,indent=2))
   print([(k,v[2]) for k,v in out.items()])
  else:
   Path('math').mkdir(exist_ok=True)
   list(pool.map(unpack_one,json.loads(Path('wheels.json').read_text()).items()))
   assert len(list(Path('math').glob("*.so.*")))==6
