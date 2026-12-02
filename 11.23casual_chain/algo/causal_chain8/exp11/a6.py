"""Offline candidate fusion. No reference/evaluator imports; accepts only events and predictions."""
from copy import deepcopy
from causal_chain8.schema.skeletons import CHAIN4_SKELETONS as S
from causal_chain8.schema.rules import RulesContext
from causal_chain8.extract_chain import _role_for_event, _best_canonical_alignment
from causal_chain8.highlight_schema import ChainEvent
G={'goal','header_goal','own_goal'}; R={'red_card','second_yellow_red'}; SH={'shot','header_shot'}; SV={'keeper_save','goal_line_clearance'}; CR={'var','offside','disallowed_goal','controversy'}
RESTART={'corner','throw_in','free_kick','penalty'}
def ident(e):return (str(e['event_id']),int(e['t_ms']),e['type'])
def anchor(es):
 ts=[e['type'] for e in es];term=[i for i,t in enumerate(ts) if t in G|R]
 if term:return 'T0',term[-1]
 if set(ts)&SH and set(ts)&(SV|{'corner'}):return 'T1',max(i for i,t in enumerate(ts) if t in SH|SV|{'corner'})
 if 'free_kick' in ts and set(ts)&SH:return 'T1',max(i for i,t in enumerate(ts) if t in SH)
 return None

def build(ev,ii,ai,tier,tid,ctx,source,confidence=0.,margin=0.):
 if not ii or ai not in ii or tid not in S:return None
 ts=[ev[i]['type'] for i in ii];m=S[tid];check=ctx.check_transitions(tid,ts)
 if not check['allowed']:return None
 if not set(ts)&set(m['terminal_events']):return None
 if len(ii)>12 or ev[ii[-1]]['t_ms']-ev[ii[0]]['t_ms']>35000:return None
 if any(ev[j]['t_ms']-ev[i]['t_ms']>12000 for i,j in zip(ii,ii[1:])):return None
 if sum(t in G|R for t in ts)>1:return None
 # One actual observed terminal per new logical clip; no synthetic atoms.
 es=[ChainEvent(order=j,type=ev[i]['type'],t_ms=ev[i]['t_ms'],event_id=ev[i]['event_id'],role=_role_for_event(ev[i]['type'],j,len(ii)),global_index=i).to_dict() for j,i in enumerate(ii)]
 t=ev[ai]['t_ms'];typ=ev[ai]['type'];lo=es[0]['t_ms'];hi=es[-1]['t_ms'];pat,idx,sc=_best_canonical_alignment(ts,tid)
 return {'clip_id':'','chain_template_id':tid,'chain_label_zh':m['label_zh'],'chain_category':m['category'],'t0_ms':lo,'t1_ms':hi,'anchor_event':{'type':typ,'t_ms':t},'events':es,'context_events':[],'edges':[{'src':j,'dst':j+1,'rel':rel} for j in range(len(ii)-1) for rel in ('temporal_next','causal_leads_to')],'narrative_zh':m['label_zh']+'（'+' → '.join(ts)+'）','confidence':confidence,'margin':margin,'fast_path':True,'validation':{'selection':{'tier':tier,'event_type':typ,'event_i':ai,'t_ms':t,'t0_ms':lo,'t1_ms':hi,'reason':source},'canonical_pattern':' → '.join(pat),'align_score':sc,'transitions_ok':True,'illegal_pairs':[],'core_size':len(es),'align_size':len(idx),'aligned_in_core':idx,'exact_canonical':ts==pat,'exp11_v3':{'source':source,'confidence_semantics':'uncalibrated_rule_score'}}}

def classify(ts,ctx,preferred=None):
 # Anchor semantics, correction evidence has precedence over goal. Preserve explicit own-goal category.
 if 'own_goal' in ts: cats={'special'};force='own_goal_causal_chain'
 elif set(ts)&G and set(ts)&{'disallowed_goal','var','offside'}:cats={'correction','outcome'};force=None
 elif set(ts)&G:cats={'outcome','special'};force=None
 elif set(ts)&R:cats={'outcome'};force='red_card_decision_chain'
 else:cats={'danger','special'};force=None
 if force and ctx.check_transitions(force,ts)['allowed']:return force
 ranked=[(ctx.soft_match_score(t,ts)+(0.04 if t==preferred else 0),t) for t,m in S.items() if m['category'] in cats and set(ts)&set(m['terminal_events']) and ctx.check_transitions(t,ts)['allowed']]
 if not ranked:return None
 return max(ranked,key=lambda x:x[0])[1]

def strip_candidates(ev,strips,ctx,mode):
 ids={ident(e):i for i,e in enumerate(ev)};out=[]
 for s in strips:
  if s['margin']<.08:continue
  ii=[ids.get(ident(e)) for e in s['events']]
  if None in ii or ii!=sorted(set(ii)):continue
  a=anchor([ev[i] for i in ii])
  if a is None:continue
  tier,j=a;ai=ii[j];ts=[ev[i]['type'] for i in ii];tid=s['pred_chain_template_id']
  if mode=='rerank' or not ctx.check_transitions(tid,ts)['allowed'] or not set(ts)&set(S[tid]['terminal_events']):tid=classify(ts,ctx,tid)
  if tid:
   p=build(ev,ii,ai,tier,tid,ctx,'exp10_strip',s['prob_top1'],s['margin'])
   if p:out.append(p)
 return out

def local_candidates(ev,ctx):
 # For uncovered explicit terminal events, recover a local adjacent causal episode.
 out=[]
 for ai,e in enumerate(ev):
  typ=e['type']
  if typ not in G|R|SV:continue
  tier='T0' if typ in G|R else 'T1'
  lo=ai
  while lo>0 and ai-lo<9:
   t=ev[lo-1]['type'];dt=ev[lo]['t_ms']-ev[lo-1]['t_ms']
   if dt>5000 or ev[ai]['t_ms']-ev[lo-1]['t_ms']>25000 or t in G|R|{'match_start','full_time','substitution','disallowed_goal'}:break
   if t not in set().union(*(set(m['event_whitelist']) for m in S.values())):break
   if t in SV and typ in SV:break
   lo-=1
   if t in RESTART:break
  ii=list(range(lo,ai+1));ts=[ev[i]['type'] for i in ii]
  if tier=='T1' and not set(ts)&SH:continue
  if len(ii)<2:continue
  tid=classify(ts,ctx)
  if tid:
   p=build(ev,ii,ai,tier,tid,ctx,'terminal_local')
   if p:out.append(p)
 return out

def anchor_key(p):
 a=p['anchor_event'];return a['t_ms'],a['type']

def base_anchor(p):
 a=anchor(p['events']);q=deepcopy(p)
 if a:
  tier,j=a;e=q['events'][j];old=deepcopy(q['validation']['selection']);q['anchor_event']={'type':e['type'],'t_ms':e['t_ms']};q['validation']['selection'].update(tier=tier,event_type=e['type'],event_i=e['global_index'],t_ms=e['t_ms'],t0_ms=q['t0_ms'],t1_ms=q['t1_ms']);q['validation']['exp11_v3_previous_selection']=old
 return q

def select(ev,base,strips,profile,mode):
 ctx=RulesContext.from_profile(profile);bs=[base_anchor(p) for p in base];ss=strip_candidates(ev,strips,ctx,'rerank' if 'rerank' in mode else 'legacy');ls=local_candidates(ev,ctx) if 'local' in mode else []
 # Preserve existing high-quality candidate when in doubt. For T1 with independently predicted strip, prefer explicit coherent support.
 candidates={anchor_key(p):p for p in bs}
 for p in ss+ls:
  k=anchor_key(p);b=candidates.get(k);is_strip=p['validation']['exp11_v3']['source']=='exp10_strip'
  if b is None:candidates[k]=p;continue
  if not is_strip:continue
  if 'replace' not in mode:continue
  bkeys={ident(e) for e in b['events']};pkeys={ident(e) for e in p['events']};tier=p['validation']['selection']['tier']
  if tier=='T1' or not b['validation'].get('transitions_ok') or bkeys<=pkeys or ('rerank' in mode and b['chain_category']!=p['chain_category'] and p['chain_category']=='outcome'):
   candidates[k]=p
 # Remove nested same-episode T1 predictions before allocating slots. A T0 always wins.
 if 'dedupe' in mode:
  ordered=sorted(candidates.values(),key=lambda p:(p['validation']['selection']['tier']!='T0',-len(p['events']),anchor_key(p)))
  kept=[]
  for p in ordered:
   keys={ident(e) for e in p['events']};terminal=anchor_key(p)
   redundant=False
   if p['validation']['selection']['tier']=='T1':
    for q in kept:
     qkeys={ident(e) for e in q['events']}
     if keys<=qkeys and abs(terminal[0]-anchor_key(q)[0])<=5000:redundant=True;break
   if not redundant:kept.append(p)
  candidates={anchor_key(p):p for p in kept}
 # Separate anchor-level chains instead of merging all nearby clip windows; fixed six-highlight budget, all T0 mandatory.
 t0=[p for p in candidates.values() if p['validation']['selection']['tier']=='T0'];t1=[p for p in candidates.values() if p['validation']['selection']['tier']=='T1'];chosen=list(t0)
 # Remove duplicate T1 anchors of the same shot episode if its events are already in T0 chain.
 # Preserve only genuinely distinct episodes, not identical anchor identities.
 if 'diverse' in mode:
  from collections import Counter
  while t1 and len(chosen)<6:
   slots=Counter(anchor_key(p)[0]//900000 for p in chosen)
   p=min(t1,key=lambda p:(slots[anchor_key(p)[0]//900000],anchor_key(p)[0],anchor_key(p)[1]));chosen.append(p);t1.remove(p)
 elif 'supplement' in mode:
  chosen.extend(p for p in t1 if anchor_key(p) in {anchor_key(x) for x in bs});rest=[p for p in t1 if p not in chosen];rest.sort(key=lambda p:(-p['margin'],anchor_key(p)))
  chosen.extend(rest[:max(0,6-len(chosen))])
 else:chosen.extend(t1)
 chosen.sort(key=lambda p:(p['t0_ms'],anchor_key(p)));out=[]
 for i,p in enumerate(chosen):
  p=deepcopy(p);p['clip_id']=f'clip{i:02d}';out.append(p)
 return out
