"""Check two fresh, single-point runs from run_openmx.py using the same input and data root."""
import argparse,hashlib,json,math,re
from decimal import Decimal as D
from pathlib import Path
from extract import check,one,compare

def load_run(directory,side):
    cfg=json.loads((directory/'run.json').read_text())
    raw=(directory/'input.dat').read_bytes()
    check(hashlib.sha256(raw).hexdigest()==cfg['input_sha256'],'input was edited')
    dat=raw.decode('utf8')
    def field(k):
        return one(r'^\s*'+re.escape(k)+r'\s+([^#\s]+)',dat)
    check(field('scf.fp32.enable')==field('scf.gemmul8.enable')=='off','FP64 settings')
    check(field('MD.Type').lower()=='nomd','MD.Type must be Nomd')
    check(field('scf.restart').lower() in ('off','0','no','false'),'restart')
    name=field('System.Name')
    check(re.fullmatch('[A-Za-z0-9_+.-]+',name),'System.Name')
    n=int(field('Atoms.Number'))
    crit=float(field('scf.criterion'))
    maxit=int(field('scf.maxIter'))
    check(crit>0 and math.isfinite(crit) and n>0,'criterion or atom count')
    t=[D(i) for i in (directory/'wall').read_text().split()]
    check(len(t)==2 and t[1]>t[0],'missing or invalid wall clock')
    complete=converged=fp64=False
    steps=[];delta=[];norm=[];energies=[]
    def numbers(prefix,s):
        return re.findall(prefix+r'\s*=\s*([-+.\dEe]+)',s)
    with (directory/'log').open(encoding='utf8',errors='replace') as f:
        for line in f:
            check(not re.search(r'not fully achieved|SCF unconverged|\b(?:NaN|Inf|Infinity)\b',line,re.I),'invalid run')
            complete |= 'normally finished' in line
            converged |= 'The SCF was achieved' in line
            fp64 |= 'scf.fp32.enable=off' in line
            if 'SCF=' in line:
                steps.extend(map(int,re.findall(r'\*+\s+MD=\s*1\s+SCF=\s*(\d+)',line)))
            if 'dUele' in line:delta.extend(map(float,numbers('dUele',line)))
            if 'NormRD' in line:norm.extend(map(float,numbers('NormRD',line)))
            if 'Utot' in line:energies.extend(map(D,numbers(r'^\s*Utot',line)))
    check(complete and converged and fp64,'missing exit, SCF or precision marker')
    check(1<len(steps)==len(delta)==len(norm)<=maxit and steps==list(range(1,len(steps)+1)),'incomplete SCF history')
    check(all(map(math.isfinite,norm+delta)) and abs(delta[-1])<crit and norm[-2]**2<10*crit,'SCF stopping rule')
    out=(directory/(name+'.out')).read_text(encoding='utf8',errors='replace')
    E=D(one(r'^\s*Utot\.\s+([-+.\dEe]+)',out))
    check(E.is_finite() and energies and abs(E-energies[-1])<D('2e-10'),'energy cross-check')
    lines=out.rsplit('<coordinates.forces',1)[-1].strip().splitlines()
    check(int(lines[0])==n and len(lines)>n,'missing forces')
    labels=[];xyz=[];forces=[]
    for i in range(n):
        v=lines[1+i].split()
        check(len(v)>=8 and int(v[0])==i+1,'atom order')
        labels.append(v[1]);xyz.extend(map(D,v[2:5]));forces.extend(map(D,v[-3:]))
    check(all(x.is_finite() for x in xyz+forces),'invalid force or geometry')
    record=dict(job=side,tag=cfg['device'],case=name,steps=len(steps),wall_s=float(t[1]-t[0]),
                energy_Ha=str(E),last_dUele_Ha=delta[-1],last_NormRD=norm[-1],
                ranks=cfg['mpi'],threads=cfg['threads'])
    identity=(cfg['original_sha256'],(directory/'data').resolve(strict=True),
              re.sub(r'(?im)^scf\.eigen\.lib (gpusolver2|gpusolver)$','',dat))
    return identity,(record,dict(E=E,labels=labels,xyz=xyz,forces=forces))

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('reference',type=Path);p.add_argument('candidate',type=Path)
    a=p.parse_args()
    check(a.reference.resolve()!=a.candidate.resolve(),'choose two distinct runs')
    x,r=load_run(a.reference,'ref');y,s=load_run(a.candidate,'test')
    check(x==y,'mismatch in original input, effective input or data path')
    result=compare(r,s)
    print(json.dumps(dict(reference=r[0],candidate=s[0],comparison=result),indent=2))
    if not result['EF_pass']:raise SystemExit(1)
if __name__=='__main__':main()
