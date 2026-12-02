"""A10: offline episode boundary correction, no reference or evaluator access.
Uses real adjacent events and original template constraints; no forced output count.
"""
from importlib.util import spec_from_file_location,module_from_spec
from pathlib import Path
D=Path(__file__).resolve().parent
spec=spec_from_file_location('a7',D.parent/'exp11_v4/algorithm.py');a7=module_from_spec(spec);spec.loader.exec_module(a7)
a6=a7.a6
G=a6.G;R=a6.R;SH=a6.SH;SV=a6.SV
CR={'var','offside','disallowed_goal','controversy'}
BUILD={'pass','assist','cross','dribble_past','aerial_won','successful_tackle','interception','possession_lost'}

def revise(ev,p,ctx,mode,phase=None):
 es=p['events'];a=a6.anchor(es)
 if not a or len(es)<2:return p
 tier,j=a;ii=[e['global_index'] for e in es];ai=ii[j];tid=p['chain_template_id'];orig=ii[:];oldcat=p['chain_category']
 def same(i):return phase is None or phase[i]==phase[ai]
 def make(ids,template=tid):
  if not ids or any(not same(i) for i in ids):return None
  ts=[ev[i]['type'] for i in ids]
  if not a7.supported(template,ts,ctx):return None
  aa=a6.anchor([ev[i] for i in ids]);
  if aa is None or ids[aa[1]]!=ai:return None
  if {i for i in orig if ev[i]['type'] in G|R}-{i for i in ids}:return None
  q=a6.build(ev,ids,ai,tier,template,ctx,'a10_episode_boundary',p['confidence'],p['margin'])
  if q:
   q['clip_id']=p['clip_id'];q['validation']['a10']={'old_template':tid,'old_indices':orig,'mode':mode}
  return q
 if 'trim' in mode and ev[ai]['type'] in G and j<len(ii)-1:
  after=[ev[i]['type'] for i in ii[j+1:]]
  # A subsequent shot or new build-up after a goal is a different episode, unless correction evidence exists.
  if not set(after)&CR and (set(after)&SH or (len(after)>=2 and set(after)<=BUILD)):
   q=make(ii[:j+1]);
   if q:return q
 if 'restart' in mode and ev[ii[0]]['type'] not in a6.RESTART:
  k=ii[0]-1;limit=12000 if '12s' in mode else 8000
  if k>=0 and same(k) and ev[k]['type'] in a6.RESTART and ev[ii[0]]['t_ms']-ev[k]['t_ms']<=limit and ev[k]['type'] not in {ev[i]['type'] for i in ii} and not any(ev[i]['type'] in a6.RESTART for i in ii):
   q=make([k]+ii)
   if q:return q
   # Restart-specific classification only if same broad category, observed terminal and legal transition.
   ts=[ev[i]['type'] for i in [k]+ii];choices=[t for t,m in ctx.skeletons.items() if m['category']==oldcat and a7.supported(t,ts,ctx)]
   for t in sorted(choices,key=lambda t:ctx.soft_match_score(t,ts),reverse=True):
    q=make([k]+ii,t)
    if q:return q
 if 'outcome' in mode and ev[ai]['type'] in G and oldcat=='outcome' and ev[ii[0]]['type'] not in a6.RESTART:
  k=ii[0]-1;new=ii[:]
  while k>=0 and same(k) and len(new)<10 and ev[k]['type'] in BUILD and ev[new[0]]['t_ms']-ev[k]['t_ms']<= (12000 if '12s' in mode else 5000) and ev[ai]['t_ms']-ev[k]['t_ms']<=25000:
   if not ctx.check_transitions(tid,[ev[k]['type']]+[ev[i]['type'] for i in new])['allowed']:break
   new.insert(0,k);k-=1
  if new!=ii:
   q=make(new)
   if q:return q
 if 'suffix' in mode and tier=='T1' and ev[ai]['type'] in SV and ii[-1]==ai:
  # Explicit defensive outcome following a save; never append arbitrary passes or a later attack.
  k=ai+1
  if k<len(ev) and same(k) and ev[k]['type'] in {'throw_in','foul','successful_tackle'} and ev[k]['t_ms']-ev[ai]['t_ms']<=5000:
   q=make(ii+[k])
   if q:return q
 return p
