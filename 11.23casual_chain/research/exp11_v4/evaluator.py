"""V4: all eligible manual-anchor groups, no six-clip quota. Gold Events proxy only.
Separate anchor detection from exact sequence/category + legacy transition validation.
"""
from collections import Counter
from causal_chain8.schema.rules import RulesContext

def key(e): return int(e['t_ms']),str(e['type'])
def anchor(es):
 ts=[e['type'] for e in es];g={'goal','header_goal','own_goal','red_card','second_yellow_red'};sh={'shot','header_shot'};sv={'keeper_save','goal_line_clearance'}
 idx=[i for i,t in enumerate(ts) if t in g]
 if idx:return key(es[idx[-1]])
 if set(ts)&sh and set(ts)&(sv|{'corner'}):return key(es[max(i for i,t in enumerate(ts) if t in sh|sv|{'corner'})])
 if 'free_kick' in ts and set(ts)&sh:return key(es[max(i for i,t in enumerate(ts) if t in sh)])
 return None

def check(p,events,ctx):
 es=p['events'];ks=[key(e) for e in es];ii=[e.get('global_index') for e in es];tid=p['chain_template_id'];m=ctx.skeletons.get(tid);issues=[]
 if not es or not all(isinstance(i,int) and 0<=i<len(events) for i in ii) or ii!=sorted(set(ii)) or any(key(e)!=key(events[i]) or e['event_id']!=events[i]['event_id'] for e,i in zip(es,ii)):issues.append('source')
 if not all(p['t0_ms']<=t<=p['t1_ms'] for t,_ in ks):issues.append('bounds')
 if len(es)<2:issues.append('length_minimum')
 if not m or p['chain_category']!=m['category']:issues.append('category_schema')
 if not m or not ctx.check_transitions(tid,[e['type'] for e in es])['allowed']:issues.append('transition')
 return issues

def score(pool,events,preds,ctx):
 refs={tuple(r['anchor']):r for r in pool};assert len(refs)==len(pool)
 groups={};rows=[];c=Counter(gold=len(pool),pred=len(preds),t0_gold=sum(r['tier']=='T0' for r in pool))
 for i,p in enumerate(preds):
  ks=[key(e) for e in p['events']];a=anchor(p['events']);issues=check(p,events,ctx);r=refs.get(a);exact=False;cat=False
  if r:
   cat=any(p['chain_category']==v['category'] for v in r['variants']);exact=any(p['chain_category']==v['category'] and ks==[tuple(k) for k in v['keys']] for v in r['variants'])
   if not ('source' in issues or 'bounds' in issues):groups.setdefault(a,[]).append((exact and not issues,exact,cat,-i))
  c['schema_valid']+=not issues
  for issue in issues:c['issue_'+issue]+=1
  rows.append({'i':i,'anchor':a,'ref_found':bool(r),'exact':exact,'issues':issues})
 for a,opts in groups.items():
  good,exact,cat,neg_i=max(opts);c['anchor_tp']+=1;c['strict_tp']+=good;c['sequence_category_tp']+=exact;c['category_tp']+=cat;c['duplicate_matched']+=len(opts)-1
  if refs[a]['tier']=='T0':c['t0_anchor_tp']+=1;c['t0_strict_tp']+=good
 c['unmatched_predictions']=len(preds)-c['anchor_tp'];return c,rows

def metrics(c):
 d=dict(c);g,p,a,s=[c[k] for k in ('gold','pred','anchor_tp','strict_tp')];pct=lambda n,d:100*n/d if d else None
 d.update(logic_complete=pct(s,p),matched_logic_complete=pct(s,a),precision=pct(a,p),recall=pct(a,g),f1=pct(2*a,g+p),strict_recall=pct(s,g),schema_valid_rate=pct(c['schema_valid'],p),t0_coverage=pct(c['t0_anchor_tp'],c['t0_gold']),t0_strict_recall=pct(c['t0_strict_tp'],c['t0_gold']),duplicate_rate_lower_bound=pct(c['duplicate_matched'],p));return d
