import sys,json,hashlib,time
from pathlib import Path
from collections import Counter
R=Path(__file__).resolve().parents[2];sys.path[:0]=[str(R),str(R/'algo'),str(R/'eval'),str(R/'scripts'),str(R/'research/exp11_v4')]
from api.highlight_build import build_exp11_highlight_clips_from_events,build_highlight_clips_from_events
from causal_chain8.exp11.pipeline import fuse,offline_strips,merge_material_spans
from causal_chain8.config import load_profile
from causal_chain8.schema.rules import RulesContext
from evaluator import score,metrics,check
from build_datasets import full_events_to_timeline
import eval_common as ec
p=load_profile('production');p['llm']['enabled']=False;ctx=RulesContext.from_profile(p)
D=R/'research';refp=D/'exp11_v2/frozen_reference.json';ref=json.loads(refp.read_text());prev=json.loads((D/'exp11_v6/results.json').read_text());assert hashlib.sha256(refp.read_bytes()).hexdigest()==prev['reference_sha256']
out=R/'reports/exp11_final';mode=sys.argv[1];start,end=map(int,sys.argv[2:4]);rows=[];C=Counter();U=Counter();t=time.monotonic()
if mode=='controlled':
 for x,y in zip(ref['records'][start:end],prev['rows'][start:end]):
  assert x['match']==y['match'];ps,st=build_exp11_highlight_clips_from_events(x['events'],match_id=x['match'],profile=p);ns=[c.to_dict() for c in ps];c,d=score(x['pool'],x['events'],ns,ctx);C.update(c)
  # Compare complete event identity, category, template, anchor, bounds, not serialized rounding.
  semantic=lambda ps:[(x['chain_template_id'],x['chain_category'],x['anchor_event'],x['t0_ms'],x['t1_ms'],x['events'],x['edges']) for x in ps]
  rows.append({'match':x['match'],'counts':dict(c),'parity':semantic(ns)==semantic(y['clips']),'clips':ns})
else:
 raw={}
 for f in (R/'data').glob('*/*.json'):
  if not f.name.endswith('_causal.json'):
   d=json.loads(f.read_text());raw[d['match_id']]=d
 old={x['match']:x for x in prev['full_details']};crit={'goal','header_goal','own_goal','red_card','second_yellow_red'}
 for m in ec.load_index()['matches'][start:end]:
  mid=m['safe_id'];ev=ec.load_timeline_events(R/m['dir']);r=raw[m['match_id']];orig=full_events_to_timeline(r);assert [(e['event_id'],e['type'],e['t_ms']) for e in orig]==[(e['event_id'],e['type'],e['t_ms']) for e in ev];byid={e['event_id']:e for e in r['events']};phase=[byid[e['event_id']]['video_context']['broadcast_phase'] for e in ev]
  base,_=build_highlight_clips_from_events(ev,match_id=mid,profile=p,drop_t2=True);base=[x.to_dict() for x in base];ss=offline_strips(ev,mid);ns=fuse(ev,base,ss,p,phase);us=fuse(ev,base,ss,p,None)
  def stat(ps):
   c=Counter(clips=len(ps),matches=1);ids=set()
   for x in ps:
    c.update(check(x,ev,ctx));ids.update((e['event_id'],e['type'],e['t_ms']) for e in x['events'] if e['type'] in crit)
   c['critical_atoms']=len(ids);c['render_spans']=len(merge_material_spans(ps));c['overlap_pairs']=sum(a['t0_ms']<b['t1_ms'] and b['t0_ms']<a['t1_ms'] for i,a in enumerate(ps) for b in ps[i+1:]);return c,ids
  a,ids=stat(ns);b,uid=stat(us);oc,oi=stat(old[mid]['clips']);a['lost_critical']=len(oi-ids);b['lost_critical']=len(oi-uid);a['exact_parity']=int(ns==old[mid]['clips']);C.update(a);U.update(b);rows.append({'match':mid,'known':dict(a),'unknown':dict(b),'known_clips':ns,'unknown_clips':us})
print(mode,start,end,dict(C),dict(U),'elapsed',time.monotonic()-t,flush=True)
(out/f'{mode}_{start}_{end}.json').write_text(json.dumps({'counts':dict(C),'unknown':dict(U),'rows':rows,'elapsed_s':time.monotonic()-t,'reference_sha256':prev['reference_sha256']},ensure_ascii=False))
