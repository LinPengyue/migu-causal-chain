import unittest
from copy import deepcopy
from resume_story_first_after_adapter import digest,validate_resume


class ResumeTests(unittest.TestCase):
    def fixture(self):
        old=[{"segment_id":"s1","media_in":10,"media_out":20,"story_anchor":True,
              "event_ids":["g"],"role":"attacking_threat","beat":"attacking_threat"},
             {"segment_id":"s2","media_in":40,"media_out":50,"story_anchor":True,
              "event_ids":["b"],"role":"attacking_threat","beat":"attacking_threat"}]
        new=deepcopy(old)
        new[0].update(role="threat_g_goal_action",beat="threat_g_goal_action",
            goal_anchor_t_sec=15,goal_event_id="g",tactical_role="attacking_threat",
            goal_identity_basis="live_goal_annotation_not_visual_verification")
        evidence={"atoms":{"g":{"type":"Goal","broadcast_phase":"LIVE","t":15}}}
        events=[{"event_id":"x","media_time":{"event_time_sec":30},
                 "video_context":{"broadcast_phase":"LIVE","is_replay":False}}]
        pool={"source_sha256":"source","initial_edl_sha256":digest(old),"proposals":[
            {"proposal_id":"p","scope":{"from_segment_id":"s1","to_segment_id":"s2",
                "source_interval_sec":[20,40]},"events":[{"event_id":"x",
                    "source_pts_sec":30,"known_replay_or_slowmo":False}]}]}
        return old,new,pool,evidence,events,"source"

    def test_role_only_allowed(self):
        args=self.fixture()
        before=deepcopy(args)
        validate_resume(*args)
        self.assertEqual(args,before)

    def test_media_and_source_mismatch_block(self):
        args=self.fixture()
        args[1][0]["media_out"]=21
        with self.assertRaises(ValueError):
            validate_resume(*args)
        args=self.fixture()
        args[2]["source_sha256"]="different"
        with self.assertRaises(ValueError):
            validate_resume(*args)

    def test_proposal_pts_replay_and_goal_binding_block(self):
        args=self.fixture()
        args[2]["proposals"][0]["events"][0]["source_pts_sec"]=31
        with self.assertRaises(ValueError):
            validate_resume(*args)
        args=self.fixture()
        args[4][0]["video_context"].update(broadcast_phase="REPLAY",is_replay=True)
        with self.assertRaises(ValueError):
            validate_resume(*args)
        args=self.fixture()
        args[1][0]["goal_anchor_t_sec"]=16
        with self.assertRaises(ValueError):
            validate_resume(*args)


if __name__=="__main__":
    unittest.main()
