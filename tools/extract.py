"""Comparison checks shared with the offline benchmark reducer."""
import math, re
from decimal import Decimal as D

def check(b,s):
 if not b:raise ValueError(s)
def one(rx,s):
 m=re.search(rx,s,re.I|re.M)
 if m is None:raise ValueError('Missing '+rx)
 return m[1]

def compare(ref,cand):
 (a,x),(b,y)=ref,cand
 check(x['labels']==y['labels'],'atom labels')
 dm=max(abs(t-u) for t,u in zip(x['xyz'],y['xyz']))
 err=[abs(t-u) for t,u in zip(x['forces'],y['forces'])]
 de=abs(x['E']-y['E'])
 i=err.index(max(err))
 return dict(case=b['case'],ref=a['job']+'/'+a['tag'],candidate=b['job']+'/'+b['tag'],ref_s=a['wall_s'],candidate_s=b['wall_s'],speed=a['wall_s']/b['wall_s'],ref_steps=a['steps'],candidate_steps=b['steps'],dE_Ha=str(de),max_abs_dF_HaBohr=str(max(err)),rms_dF=math.sqrt(sum(float(z)**2 for z in err)/len(err)),max_atom=i//3+1,axis='xyz'[i%3],max_printed_dR_A=str(dm),EF_pass=(dm<=D('0.00001000001') and de<=D('1e-7') and max(err)<=D('1e-8')))
