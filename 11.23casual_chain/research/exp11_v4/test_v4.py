import sys,json,hashlib
from pathlib import Path
D=Path(__file__).resolve().parent;ROOT=D.parents[1];sys.path[:0]=[str(ROOT/'algo'),str(ROOT/'eval'),str(ROOT)]
from evaluator import score,metrics,check
from causal_chain8.schema.rules import RulesContext
from causal_chain8.config import load_profile
from copy import deepcopy
ctx=RulesContext.from_profile(load_profile('production'))

def sample():
 ev=[{'event_id':'s','t_ms':1,'type':'shot'},{'event_id':'g','t_ms':2,'type':'goal'}];r={'anchor':[2,'goal'],'tier':'T0','variants':[{'category':'outcome','keys':[[1,'shot'],[2,'goal']]}]};p={'events':[dict(e,global_index=i) for i,e in enumerate(ev)],'t0_ms':1,'t1_ms':2,'chain_template_id':'outcome_other','chain_category':'outcome'};return ev,r,p

def test_exact():
 ev,r,p=sample();c,_=score([r],ev,[p],ctx);assert c['anchor_tp']==c['strict_tp']==1

def test_duplicate_not_rewarded():
 ev,r,p=sample();c,_=score([r],ev,[p,p],ctx);m=metrics(c);assert m['logic_complete']==50 and m['recall']==100 and c['duplicate_matched']==1

def test_wrong_category_anchor_still_detected():
 ev,r,p=sample();p['chain_category']='special';c,_=score([r],ev,[p],ctx);assert c['anchor_tp']==1 and c['strict_tp']==0

def test_single_goal_not_complete():
 ev,r,p=sample();p['events']=p['events'][1:];c,_=score([r],ev,[p],ctx);assert c['anchor_tp']==1 and c['strict_tp']==0 and c['issue_length_minimum']==1

def test_forged_atom_rejected():
 ev,r,p=sample();p['events'][0]['event_id']='fake';c,_=score([r],ev,[p],ctx);assert c['anchor_tp']==c['strict_tp']==0 and c['issue_source']==1

def test_outside_bounds_rejected():
 ev,r,p=sample();p['t0_ms']=2;c,_=score([r],ev,[p],ctx);assert c['anchor_tp']==0 and c['issue_bounds']==1

def test_missing_middle_not_exact():
 ev,r,p=sample();ev.insert(1,{'event_id':'a','t_ms':1,'type':'assist'});p['events'][1]['global_index']=2;r['variants'][0]['keys'].insert(1,[1,'assist']);c,_=score([r],ev,[p],ctx);assert c['anchor_tp']==1 and c['strict_tp']==0

def test_reference_count_and_hash():
 f=D.parent/'exp11_v2/frozen_reference.json';r=json.loads(f.read_text());v=json.loads((D/'baseline_v4.json').read_text());assert sum(len(x['pool']) for x in r['records'])==337 and v['reference_sha256']==hashlib.sha256(f.read_bytes()).hexdigest()

def test_no_regression_and_target():
 b=json.loads((D/'baseline_v4.json').read_text());v=json.loads((D/'trials_v4.json').read_text());mode='all_repair_prefix8s_t1';good=lambda rows:{(x['match'],tuple(d['anchor'])) for x in rows for d in x['diagnostics'] if d['exact'] and not d['issues'] and d['ref_found']};a=good(b['details']['A6-5']);n=good(v['rows'][mode]);assert len(a)==219 and len(n)==272 and a<=n;assert v['metrics'][mode]['logic_complete']>80 and v['metrics'][mode]['strict_recall']>80
