import sys,json,hashlib
from pathlib import Path
from collections import Counter
from importlib.util import spec_from_file_location,module_from_spec
D=Path(__file__).resolve().parent;ROOT=D.parents[1];sys.path[:0]=[str(ROOT/'algo'),str(ROOT/'eval'),str(ROOT)]
from causal_chain8.config import load_profile
from causal_chain8.schema.rules import RulesContext
from evaluator import score,metrics

def load(name,path):
 spec=spec_from_file_location(name,path);m=module_from_spec(spec);spec.loader.exec_module(m);return m
v3=load('v3',D.parent/'exp11_v3/algorithm.py')
p=load_profile('production');p['llm']['enabled']=False;ctx=RulesContext.from_profile(p)
refp=D.parent/'exp11_v2/frozen_reference.json';sha=hashlib.sha256(refp.read_bytes()).hexdigest();r=json.loads(refp.read_text());b=json.loads((D.parent/'exp11_v2/baseline_v2.json').read_text());a=json.loads((D.parent/'exp11_v2/trials_v2.json').read_text());v=json.loads((D.parent/'exp11_v3/results.json').read_text());st=json.loads((D.parent/'exp11_v3/strip_cache.json').read_text());assert b['ref_sha256']==a['ref_sha256']==v['ref_sha256']==sha
MODE='replace_rerank_local_dedupe_diverse';old={'B0':b['rows'],'A5-3':a['rows']['guard_strip_expand_safe'],'A6-5':v['rows'][MODE]};out={};details={}
for name,rr in old.items():
 c=Counter();rows=[]
 for x,y in zip(r['records'],rr):
  assert x['match']==y['match'];cc,diag=score(x['pool'],x['events'],y['clips'],ctx);c.update(cc);rows.append({'match':x['match'],'counts':dict(cc),'diagnostics':diag})
 out[name]=metrics(c);details[name]=rows;print(name,out[name],flush=True)
(D/'baseline_v4.json').write_text(json.dumps({'reference_sha256':sha,'metrics':out,'details':details,'api_calls':0},ensure_ascii=False,indent=2))
alg=load('a7',D/'algorithm.py');newout={};newrows={}
for mode in ['all','all_repair','all_repair_evidence','all_repair_prefix5s','all_repair_prefix8s','all_repair_prefix8s_t1']:
 c=Counter();rows=[]
 for x,y,z in zip(r['records'],old['A5-3'],st):
  assert x['match']==y['match']==z['match'];pred=alg.select(x['events'],y['clips'],z['strips'],p,mode);cc,diag=score(x['pool'],x['events'],pred,ctx);c.update(cc);rows.append({'match':x['match'],'clips':pred,'counts':dict(cc),'diagnostics':diag})
 newout[mode]=metrics(c);newrows[mode]=rows;print(mode,newout[mode],flush=True)
(D/'trials_v4.json').write_text(json.dumps({'reference_sha256':sha,'metrics':newout,'rows':newrows,'api_calls':0},ensure_ascii=False))
