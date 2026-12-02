"""A9 structural repair, inference-only checks."""
from . import a6, a7
supported=a7.supported
critical=a6.G|a6.R
def key(e): return int(e['t_ms']),str(e['type'])
def check(p,events,ctx):
 es=p['events'];ks=[key(e) for e in es];ii=[e.get('global_index') for e in es];tid=p['chain_template_id'];m=ctx.skeletons.get(tid);issues=[]
 if not es or not all(isinstance(i,int) and 0<=i<len(events) for i in ii) or ii!=sorted(set(ii)) or any(key(e)!=key(events[i]) or e['event_id']!=events[i]['event_id'] for e,i in zip(es,ii)):issues.append('source')
 if not all(p['t0_ms']<=t<=p['t1_ms'] for t,_ in ks):issues.append('bounds')
 if len(es)<2:issues.append('length_minimum')
 if not m or p['chain_category']!=m['category']:issues.append('category_schema')
 if not m or not ctx.check_transitions(tid,[e['type'] for e in es])['allowed']:issues.append('transition')
 return issues

def repair(ev,x,ctx,allowed=None):
 # Only repair invalid/singleton chains. Keep their real anchor, restrict to contiguous source context,
 # stop at previous terminal/restart. No gold access. Preserve distinct critical atoms separately.
 if not check(x,ev,ctx):return x
 es=x['events'];a=a6.anchor(es)
 if not a:return x
 tier,j=a;ai=es[j]['global_index'];
 if allowed is not None and ai not in allowed:return x
 oldids={e['global_index'] for e in es}; candidates=[]
 lo=ai
 while lo>0 and ai-lo<9:
  i=lo-1;t=ev[i]['type'];dt=ev[lo]['t_ms']-ev[i]['t_ms']
  if (allowed is not None and i not in allowed) or dt>8000 or ev[ai]['t_ms']-ev[i]['t_ms']>35000 or t in critical|{'match_start','full_time','substitution','disallowed_goal'}:break
  lo=i
  if t in a6.RESTART:break
 for start in range(lo,ai):
  ii=list(range(start,ai+1));ts=[ev[i]['type'] for i in ii]
  # Require explicit shot/assist for ordinary goals; no invented missing shot.
  if ev[ai]['type'] in a6.G and not set(ts)&(a6.SH|{'assist','penalty'}):continue
  if tier=='T1' and not set(ts)&a6.SH:continue
  for tid,m in ctx.skeletons.items():
   if not supported(tid,ts,ctx):continue
   if tier=='T0' and ev[ai]['type'] in a6.G and m['category'] not in {'outcome','special'}:continue
   if tier=='T1' and m['category'] not in {'danger','special'}:continue
   if ts[-1] not in m['terminal_events']:continue
   q=a6.build(ev,ii,ai,tier,tid,ctx,'a9_contiguous_repair')
   if q and not check(q,ev,ctx):
    # preserve evidence in original chain, then favor canonical match, minimal changes
    rank=(len(oldids&set(ii))/len(oldids),ctx.soft_match_score(tid,ts),-len(set(ii)-oldids))
    candidates.append((rank,q))
 if not candidates:return x
 q=max(candidates,key=lambda z:z[0])[1]
 if {a6.ident(e) for e in es if e['type'] in critical} - {a6.ident(e) for e in q['events'] if e['type'] in critical}:return x
 q['clip_id']=x['clip_id'];return q

