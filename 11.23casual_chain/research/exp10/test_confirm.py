import sys,pathlib,unittest
from unittest.mock import patch
base=pathlib.Path(__file__).resolve().parents[2];sys.path.insert(0,str(base/'algo'))
from causal_chain6.online_strip_engine import OnlineStripEngine
from causal_chain2.timeline_highlights import ScoredSegment

def ev(t,typ):return {'t_ms':t,'type':typ,'event_id':f'{t}:{typ}'}
def engine(on=True,hybrid=False):
 return OnlineStripEngine(profile={'strip':{'adaptive_confirm_v1':{'anchor_wait_ms':{'*':8000},'cache_selection':True} if on else {},'keeper_save_anchor_v1':True},'llm':{'enabled':hybrid}},pre_ms=60000,post_ms=15000,use_sliding_recall=False)
class Tests(unittest.TestCase):
 def test_deadline(self):
  for on,deadline in [(True,10000),(False,17000)]:
   e=engine(on);e.feed(ev(1000,'pass'));e.feed(ev(2000,'goal'));self.assertEqual(e.next_deadline_ms(),deadline)
 def test_hybrid_fallback(self):
  e=engine(True,True);e.feed(ev(1000,'pass'));e.feed(ev(2000,'goal'));self.assertEqual(e.next_deadline_ms(),17000);self.assertEqual(e._cfg10(),{})
 def test_no_early_or_future(self):
  e=engine();e.feed(ev(1000,'pass'));e.feed(ev(2000,'goal'));e.advance_time(9999);self.assertFalse(e.anchor_scored);e.advance_time(10000);self.assertEqual(len(e.anchor_scored),1);self.assertEqual(e.anchor_scored[0].t1_ms,2000);e.feed(ev(11000,'pass'));self.assertEqual(e.anchor_scored[0].t1_ms,2000)
 def test_event_within_wait_included(self):
  e=engine();e.feed(ev(1000,'pass'));e.feed(ev(2000,'goal'));e.feed(ev(9000,'pass'));e.advance_time(10000);self.assertEqual(e.anchor_scored[0].t1_ms,9000)
 def test_cache_invalidation(self):
  e=engine();e._current_clips();e._current_clips();self.assertEqual(e._exp10_stats['selection_calls'],1);self.assertEqual(e._exp10_stats['selection_cache_hits'],1);e.feed(ev(1000,'pass'));e.feed(ev(2000,'goal'));e.advance_time(10000);self.assertEqual(e._exp10_stats['selection_calls'],2)
 def test_reset(self):
  e=engine();e._current_clips();e.reset();self.assertIsNone(e._selection_cache_key);self.assertFalse(e._exp10_stats);e._current_clips();self.assertEqual(e._exp10_stats['selection_calls'],1)
 def test_output_isolation(self):
  e=engine();e.feed(ev(1000,'pass'));e.feed(ev(2000,'goal'));a=e.advance_time(10000);self.assertTrue(a);a[0]['event_types'].clear();b=e._current_clips();self.assertTrue(b[0]['event_types'])
 def test_bisect_equivalence(self):
  a,b=engine(True),engine(False);a.profile['strip']['adaptive_confirm_v1']['anchor_wait_ms']={}
  seq=[ev(1000,'pass'),ev(1000,'pass'),ev(2000,'goal'),ev(9000,'pass'),ev(17000,'keeper_save'),ev(25000,'pass')]
  for x in seq:self.assertEqual(a.feed(x),b.feed(x))
  self.assertEqual(a.advance_time(40000),b.advance_time(40000));self.assertEqual(a.flush(),b.flush())
if __name__=='__main__':unittest.main(verbosity=2)
