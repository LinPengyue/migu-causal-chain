import json,hashlib,zipfile
from pathlib import Path
D=Path(__file__).resolve().parent
R=json.loads((D/'results.json').read_text());A=json.loads((D/'audit.json').read_text());F=R['full'];B=R['metrics']['baseline'];N=R['metrics'][R['selected']]
def test_frozen():
 assert hashlib.sha256((D.parent/'exp11_v2/frozen_reference.json').read_bytes()).hexdigest()==R['reference_sha256']
 with zipfile.ZipFile('/mnt/data/Exp11_A8_A9_Offline_Research.zip') as z:
  for f in ('research/exp11_v2/frozen_reference.json','research/exp11_v4/evaluator.py','research/exp11_v5/results.json'):
   assert z.read(f)==(D.parents[1]/f).read_bytes()
 assert R['source_files_checked']==1213 and not R['source_mismatches']
def test_gain():
 assert N['strict_tp']==274 and B['strict_tp']==272 and N['loss']==0 and N['gain']==2
 assert N['pred']==B['pred']==335 and N['anchor_tp']==B['anchor_tp']==327
 assert N['logic_complete']>80 and N['strict_recall']>80

def test_full_regression():
 assert F['matches']==63 and F['lost_critical']==0 and F['a10_critical_atoms']==F['a9_critical_atoms']==202
 assert F['a10_clips']==F['a9_clips']==359
 assert F['a10_overlap_pairs']<=F['a9_overlap_pairs']
 assert F['a10_transition']<=F['a9_transition']

def test_edges_and_unique_anchor():
 for row in R['rows']+R['full_details']:
  seen=set()
  for p in row['clips']:
   a=p['anchor_event'];key=(a['t_ms'],a['type']);assert key not in seen;seen.add(key)
   assert all(0<=e['src']<e['dst']<len(p['events']) for e in p['edges'])

def test_audit_no_suppression():
 assert A['reference_unmatched']==N['gold']-N['strict_tp']
 assert A['replay_suppressed']==0 and A['replay_counts']['replay']==195
 assert A['replay_counts']['unique_candidate']==1

def test_no_reference_in_algorithm():
 text=(D/'algorithm.py').read_text()
 assert 'frozen_reference' not in text and 'from evaluator' not in text
