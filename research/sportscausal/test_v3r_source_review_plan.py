import unittest
from copy import deepcopy

from test_alternating_narrative_preview import inputs, shot
from test_r3_story_pipeline import fixture
from test_v3r_general import atom
from v3r_source_review_plan import build_plan


def sample():
    e=fixture(shot("s1",10,1,[9,13]),shot("s2",12,1,[9,13]),
              atom("g",100,"2队球员射门进球","Goal"),
              shot("s3",800,1))
    r,e,_=inputs(e)
    s={"video_id":e["video_id"],"score_side_mapping":{"left":"team_1","right":"team_2"},
       "score_path":[{"score":"0:0","t_sec":0},
                     {"score":"0:1","t_sec":600,"delta_side":"right",
                      "previous_score_observed_t_sec":100}]}
    return e,r,s


class SourceReviewPlanTests(unittest.TestCase):
    def test_shared_media_review_and_full_sparse_score_gap(self):
        args=sample()
        old=deepcopy(args)
        p=build_plan(*args)
        self.assertEqual(len(p["window_reviews"]),3)
        self.assertEqual(p["window_reviews"][0]["event_ids"],["s1","s2"])
        self.assertTrue(p["window_reviews"][1]["annotated_goal_action"])
        search=p["score_searches"][0]
        self.assertEqual(search["retrieval_interval"],[70,615])
        self.assertEqual(search["score_beneficiary"],"team_2")
        self.assertIsNone(search["action_time_sec"])
        self.assertFalse(p["verified_seed_ready"])
        self.assertTrue(all(r["broadcast_identity"]=="UNKNOWN" for r in p["window_reviews"]))
        self.assertEqual(args,old)

    def test_wrong_source_or_forged_window_or_mixed_rejected(self):
        e,r,s=sample()
        bad=deepcopy(s);bad["video_id"]="other"
        with self.assertRaises(ValueError): build_plan(e,r,bad)
        bad=deepcopy(r);bad["candidates"][0]["nodes"][0]["media_windows"]=[[0,3]]
        with self.assertRaises(ValueError): build_plan(e,bad,s)
        bad=deepcopy(r);bad["strict_threat_metric_eligible"]=False
        with self.assertRaises(ValueError): build_plan(e,bad,s)

    def test_replay_never_becomes_source_review_candidate(self):
        e,r,s=sample()
        e["atoms"]["s1"]["broadcast_phase"]="REPLAY"
        with self.assertRaises(ValueError): build_plan(e,r,s)


if __name__=="__main__":
    unittest.main()
