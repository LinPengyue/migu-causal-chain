import sys,json,hashlib,collections,zipfile,re
from pathlib import Path
D=Path(__file__).resolve().parent;ROOT=D.parents[1];sys.path[:0]=[str(ROOT/'algo'),str(ROOT/'eval'),str(ROOT)]
from algorithm import select,a6
from evaluator import check,key
from causal_chain8.config import load_profile
from causal_chain8.schema.rules import RulesContext
from causal_chain6.config import load_profile as load_strip
from eval_offline_highlight import _strip_clips
import eval_common as ec
MODE='all_repair_prefix8s_t1';p=load_profile('production');p['llm']['enabled']=False;p6=load_strip(str(ROOT/'research/exp10/offline.json'));p6['llm']['enabled']=False;ctx=RulesContext.from_profile(p)
prior={x['match']:x for x in json.loads((D.parent/'exp11_v3/validation.json').read_text())['full_details']};cache={x['match']:x for x in json.loads((D.parent/'exp11/cache.json').read_text())};F=collections.Counter();details=[]
critical={'goal','header_goal','own_goal','red_card','second_yellow_red'}
def stats(ev,ps):
 c=collections.Counter(clips=len(ps));keys=set();crit=set()
 for x in ps:
  k=a6.anchor_key(x);assert k not in keys;keys.add(k);iss=check(x,ev,ctx);assert not set(iss)&{'source','bounds','category_schema'},iss
  for z in iss:c[z]+=1
  if x['validation'].get('exp11_v3'):assert not iss,iss
  assert all(0<=e['src']<e['dst']<len(x['events']) for e in x['edges']);crit.update(key(e) for e in x['events'] if e['type'] in critical)
 for i,x in enumerate(ps):
  for y in ps[i+1:]:
   if x['t1_ms']>y['t0_ms'] and y['t1_ms']>x['t0_ms']:
    c['overlap_pairs']+=1
    if {a6.ident(e) for e in x['events']}&{a6.ident(e) for e in y['events']}:c['shared_event_pairs']+=1
 c['critical_atoms']=len(crit);return c,crit
for m in ec.load_index()['matches']:
 mid=m['safe_id'];ev=ec.load_timeline_events(ROOT/m['dir']);z=cache.get(mid);old=prior[mid]
 if z and z['events']==ev:ss=z['strips'];F['strip_cache_used']+=1
 else:ss=_strip_clips(ev,match_id=mid,profile=p6) if ev else [];F['strip_recomputed']+=1
 ns=select(ev,old['baseline'],ss,p,MODE);cs,cr=stats(ev,ns);os,oc=stats(ev,old['new']);F.update(cs);F['matches']+=1;F['lost_a6_critical_atoms']+=len(oc-cr);F['a6_critical_atoms']+=len(oc);details.append({'match':mid,'a6':dict(os),'a7':dict(cs),'lost_critical_atoms':sorted(oc-cr),'clips':ns})
 print('full',F['matches'],flush=True)
diff=[];nfiles=0
with zipfile.ZipFile('/mnt/data/11.23casual_chain_exp10_integration.zip') as z:
 for zi in z.infolist():
  rel=Path(zi.filename)
  if zi.is_dir() or len(rel.parts)<3 or rel.parts[1] not in {'algo','api','eval','scripts','datasets','datasets_fanedit','data','research'}:continue
  path=ROOT.joinpath(*rel.parts[1:]);nfiles+=1
  if not path.exists():path=ROOT.joinpath(*(re.sub(r'[^\x00-\x7f]',lambda m:'#U%04x'%ord(m[0]),part) for part in rel.parts[1:]))
  if not path.exists() or hashlib.sha256(path.read_bytes()).digest()!=hashlib.sha256(z.read(zi)).digest():diff.append(str(rel))
assert not diff
refp=D.parent/'exp11_v2/frozen_reference.json';sha=hashlib.sha256(refp.read_bytes()).hexdigest()
with zipfile.ZipFile('/mnt/data/Exp11_A6_集锦逻辑完整率优化.zip') as z:assert z.read('research/exp11_v2/frozen_reference.json')==refp.read_bytes()
report={'mode':MODE,'full':dict(F),'full_details':details,'source_files_checked':nfiles,'source_mismatches':diff,'reference_sha256':sha,'full_accuracy':None,'api_calls':0};(D/'validation.json').write_text(json.dumps(report,ensure_ascii=False));print(dict(F),'source',nfiles,flush=True)
