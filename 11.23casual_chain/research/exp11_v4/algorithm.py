"""A7 offline-only. No evaluator/reference imports, no fixed clip count.
Retain source atoms, repair invalid legacy templates only when evidence supports it.
"""
from copy import deepcopy
from importlib.util import spec_from_file_location,module_from_spec
from pathlib import Path
from causal_chain8.schema.rules import RulesContext
D=Path(__file__).resolve().parent
spec=spec_from_file_location('a6',D.parent/'exp11_v3/algorithm.py');a6=module_from_spec(spec);spec.loader.exec_module(a6)
G=a6.G; R=a6.R; SH=a6.SH; SV=a6.SV

def supported(tid,ts,ctx):
 m=ctx.skeletons[tid];s=set(ts)
 if not ctx.check_transitions(tid,ts)['allowed'] or not s&set(m['terminal_events']) or not s&set(m['key_events']):return False
 if not 2<=len(ts)<=12:return False
 # Explicit evidence for specific mechanisms; don't infer ricochet or goalkeeper spill from a generic goal/save.
 if tid=='rebound_follow_up_goal' and not (s&SV and s&G):return False
 if tid=='deflection_goal_chain':return False
 if tid=='keeper_spill_danger_chain' and not (ts.count('keeper_save')>=2 or sum(t in SH for t in ts)>=2):return False
 if tid=='corner_cross_goal' and not {'corner','cross'}<=s:return False
 if tid=='goal_line_extreme_save_chain' and 'goal_line_clearance' not in s:return False
 if tid=='penalty_scored_chain' and 'penalty' not in s:return False
 if tid=='shot_post_bar_chain' and sum(t in SH for t in ts)<2:return False
 if tid=='var_overturn_chain' and 'var' not in s:return False
 if tid=='goal_disallowed_chain' and 'disallowed_goal' not in s:return False
 if tid=='shot_save_chain' and not (s&SH and 'keeper_save' in s):return False
 return True

def relabel(ev,p,ctx):
 es=p['events'];ts=[e['type'] for e in es];tid=p['chain_template_id'];old=p['chain_category'];a=a6.anchor(es)
 if a is None or len(es)<2 or ctx.check_transitions(tid,ts)['allowed']:return deepcopy(p)
 # Preserve category unless explicit goal or save evidence contradicts it; avoid special fallback without specific evidence.
 s=set(ts);cats={old}
 if s&G and not s&{'var','disallowed_goal','offside','own_goal'}:cats={'outcome'}
 if s&SV and not s&(G|R|{'disallowed_goal','var'}):cats={'danger'}
 candidates=[t for t,m in ctx.skeletons.items() if m['category'] in cats and supported(t,ts,ctx)]
 if not candidates:return deepcopy(p)
 best=max(candidates,key=lambda t:ctx.soft_match_score(t,ts));ii=[e['global_index'] for e in es];tier,j=a
 q=a6.build(ev,ii,ii[j],tier,best,ctx,'a7_relabel',p['confidence'],p['margin'])
 if q:
  q['clip_id']=p['clip_id'];q['validation']['a7_previous_template']=tid;return q
 return deepcopy(p)

def extend_prefix(ev,p,ctx,limit):
 # Local continuity only. Stop at a restart or unrelated terminal. Do not use labels.
 es=p['events'];tid=p['chain_template_id'];ts=[e['type'] for e in es];a=a6.anchor(es)
 if not a or len(es)<2 or not ctx.check_transitions(tid,ts)['allowed']:return p
 if ts[0] not in {'pass','shot','header_shot','goal_line_clearance','keeper_save','dribble_past','assist','aerial_won','successful_tackle'}:return p
 ii=[e['global_index'] for e in es];ai=ii[a[1]];i=ii[0]-1
 while i>=0 and len(ii)<10:
  typ=ev[i]['type'];gap=ev[ii[0]]['t_ms']-ev[i]['t_ms']
  if typ not in {'pass','assist','dribble_past','aerial_won','successful_tackle','cross','corner','throw_in','free_kick'} or gap>limit or ev[ii[-1]]['t_ms']-ev[i]['t_ms']>35000:break
  if not ctx.check_transitions(tid,[typ]+[ev[j]['type'] for j in ii])['allowed']:break
  ii.insert(0,i);i-=1
  if typ in {'corner','throw_in','free_kick'}:break
 if len(ii)==len(es):return p
 q=a6.build(ev,ii,ai,a[0],tid,ctx,'a7_prefix_continuity',p['confidence'],p['margin'])
 if q:q['clip_id']=p['clip_id'];return q
 return p

def select(ev,base,strips,profile,mode):
 ctx=RulesContext.from_profile(profile)
 # No target number, quota or time bins. Candidate count decided by evidence + nested suppression.
 ps=a6.select(ev,base,strips,profile,'replace_rerank_local_dedupe_all')
 if 'repair' in mode:ps=[relabel(ev,p,ctx) for p in ps]
 if 'prefix' in mode:ps=[extend_prefix(ev,p,ctx,8000 if '8s' in mode else 5000) if 't1' not in mode or p['validation']['selection']['tier']=='T1' else p for p in ps]
 if 'evidence' in mode:
  # T1 requires explicit outcome evidence and coherent chain; don't discard T0 even if incomplete.
  # retain a legacy T1 if unresolved, to avoid hiding quality problems; only remove low-evidence shot-only proposals.
  ps=[p for p in ps if p['validation']['selection']['tier']=='T0' or ({e['type'] for e in p['events']}&SV) or (sum(e['type'] in SH for e in p['events'])>=2) or ('corner' in {e['type'] for e in p['events']} and any(e['type'] in SH for e in p['events']))]
 for i,p in enumerate(ps):p['clip_id']=f'clip{i:02d}'
 return ps
