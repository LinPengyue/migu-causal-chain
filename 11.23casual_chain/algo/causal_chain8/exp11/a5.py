"""Offline-only research adapter. Gold-free; input events + Exp10 strip candidates.
Keep the original highlighter selection. Guard category using terminal evidence; optionally
extend existing core backwards only inside an identity-linked supporting strip. No API changes.
"""
from copy import deepcopy
from causal_chain8.schema.skeletons import CHAIN4_SKELETONS
from causal_chain8.extract_chain import _role_for_event
from causal_chain8.schema.rules import RulesContext
from causal_chain8.highlight_schema import ChainEvent

GOALS={'goal','header_goal'}; HARD=GOALS|{'own_goal','disallowed_goal','red_card','second_yellow_red','match_start','full_time','offside','var','penalty','foul','substitution'}
BUILD={'pass','assist','cross','dribble_past','dribble_breakthrough','successful_tackle','interception','aerial_won','possession_lost','corner','throw_in','free_kick'}
SHOT={'shot','header_shot'}

def ident(e):return (str(e['event_id']),int(e['t_ms']),e['type'])
def choose_template(events,b,strips):
 core=b['events'];types=[e['type'] for e in core];a=b['anchor_event']['type'];tid=b['chain_template_id'];cat=b['chain_category'];candidate=None
 # Do not infer deflection or own goal without corresponding explicit type. Do not override corrections.
 if a in GOALS and any(t in GOALS for t in types) and not set(types)&{'var','disallowed_goal','offside','own_goal'} and tid in {'throw_in_build_up_chain','quick_restart_set_piece_chain'}:
  candidate='outcome_other'
 elif a in SHOT|{'keeper_save','goal_line_clearance'} and not set(types)&(GOALS|{'own_goal','disallowed_goal','var','red_card','second_yellow_red'}) and cat=='outcome':
  if any(t in SHOT and 'keeper_save' in types[i+1:] for i,t in enumerate(types)):candidate='shot_save_chain'
  elif any(t in SHOT and 'goal_line_clearance' in types[i+1:] for i,t in enumerate(types)):candidate='goal_line_extreme_save_chain'
 # For other categories preserve legacy; the lack of evidence is not grounds for guessing a new label.
 return candidate or tid

def supporting_strip(events,b,strips,tid):
 core=b['events'];a=b['validation']['selection']['event_i'];anchor=ident(events[a]);first=core[0]['global_index'];last=core[-1]['global_index'];end=ident(events[last]);options=[]
 for s in strips:
  if not (s['i0']<=a<=s['i1'] and s['i0']<=first<=last<=s['i1']):continue
  if s['pred_chain_template_id'] not in CHAIN4_SKELETONS:continue
  if CHAIN4_SKELETONS[s['pred_chain_template_id']]['category']!=CHAIN4_SKELETONS[tid]['category']:continue
  if s['margin']<0.08:continue
  ids={ident(e) for e in s['events']};
  if anchor not in ids or end not in ids or not all(ident(e) in ids for e in core):continue
  options.append(s)
 return max(options,key=lambda s:(s['pred_chain_template_id']==tid,s['margin'],-(s['i1']-s['i0'])),default=None)

def refine(events,base,strips,profile,mode):
 b=deepcopy(base);core=b['events'];
 if not core:return b
 tid=choose_template(events,b,strips);oldtid=b['chain_template_id'];meta=CHAIN4_SKELETONS[tid];new_indices=[e['global_index'] for e in core]
 support=supporting_strip(events,b,strips,tid) if mode in ('guard_strip_expand','guard_strip_expand_safe') else None
 if support and core[-1]['type'] in GOALS|{'keeper_save','goal_line_clearance','shot','header_shot','corner'}:
  # Adjacent buildup only, <=5s inter-event gap, <=25s from terminal, no crossing terminal or restart.
  # Do not add unrelated arbitrary strip events. Maintain <=10 core events; fixed global constraints.
  i=new_indices[0]-1;limit=min(10,max(8,meta['max_len']))
  while i>=support['i0'] and len(new_indices)<limit:
   e=events[i];n=events[new_indices[0]]
   if e['type'] not in BUILD or e['type'] in HARD or n['t_ms']-e['t_ms']>5000 or events[new_indices[-1]]['t_ms']-e['t_ms']>25000:break
   if e['type'] in {'corner','throw_in','free_kick'} and any(events[k]['type'] in {'corner','throw_in','free_kick'} for k in new_indices):break
   new_indices.insert(0,i);i-=1
   if e['type'] in {'corner','throw_in','free_kick'}:break
 if tid==oldtid and new_indices==[e['global_index'] for e in core]:return base
 # Keep the original anchor/selected moment. Rebuild graph only from observed events.
 b['chain_template_id']=tid;b['chain_category']=meta['category'];b['chain_label_zh']=meta['label_zh'];b['events']=[ChainEvent(order=j,type=events[i]['type'],t_ms=events[i]['t_ms'],event_id=events[i]['event_id'],role=_role_for_event(events[i]['type'],j,len(new_indices)),global_index=i).to_dict() for j,i in enumerate(new_indices)]
 b['edges']=[{'src':j,'dst':j+1,'rel':rel} for j in range(len(new_indices)-1) for rel in ('temporal_next','causal_leads_to')]
 b['t0_ms']=min(b['t0_ms'],b['events'][0]['t_ms']);b['t1_ms']=max(b['t1_ms'],b['events'][-1]['t_ms']);core_set=set(new_indices)
 b['context_events']=[e for e in b['context_events'] if e['global_index'] not in core_set]
 b['narrative_zh']=meta['label_zh']+'（'+' → '.join(e['type'] for e in b['events'])+'）'
 # Legacy alignment/transition diagnostics are stale after changes: recompute rather than reuse.
 from causal_chain8.extract_chain import _best_canonical_alignment
 types=[e['type'] for e in b['events']];pat,idx,sc=_best_canonical_alignment(types,tid);ctx=RulesContext.from_profile(profile);check=ctx.check_transitions(tid,types)
 b['validation'].update(canonical_pattern=' → '.join(pat),align_score=sc,core_expanded=True,core_size=len(types),align_size=len(idx),exact_canonical=types==pat,transitions_ok=check['allowed'],illegal_pairs=check['illegal_pairs'],aligned_in_core=idx)
 if mode=='guard_strip_expand_safe' and base['validation'].get('transitions_ok') and not check['allowed']:
  return base
 # Explicitly store prior and new evidence; confidence/margin only legacy score, not calibrated new output.
 b['validation']['exp11']={'mode':mode,'legacy_template':oldtid,'support_strip':support['proposal_id'] if support else None,'added_event_ids':[events[i]['event_id'] for i in new_indices if i not in {e['global_index'] for e in core}],'confidence_semantics':'legacy_score_not_recalibrated'}
 return b
