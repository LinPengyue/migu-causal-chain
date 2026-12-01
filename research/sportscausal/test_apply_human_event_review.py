"""Source review overlays preserve input identity and reject unsupported edits."""
import unittest
from copy import deepcopy

from apply_human_event_review import apply, SCHEMA


def fixture():
    events={"events":[{"event_id":"a","event_type":"Goal","notes":"",
                       "media_time":{"event_time_sec":100,"start_time_sec":100,"end_time_sec":102},
                       "video_context":{"broadcast_phase":"LIVE","is_replay":False,"is_slow_motion":False},
                       "enrichment":{"provenance":"causal_atom_fill"}},
                      {"event_id":"b","event_type":"Goal","notes":"",
                       "media_time":{"event_time_sec":200,"start_time_sec":200,"end_time_sec":202},
                       "video_context":{"broadcast_phase":"LIVE","is_replay":False,"is_slow_motion":False}}]}
    records=[]
    for a, status, before, after, team in zip(events["events"],
        ["CANCELLED_OFFSIDE","VALID_GOAL"],["0:0","0:0"],["0:0","1:0"],[None,"team_1"]):
        t=a["media_time"]["event_time_sec"]
        records.append({"event_id":a["event_id"],"original_media_time":deepcopy(a["media_time"]),
                        "original_notes":"","source_action_t_sec":t,
                        "reviewed_observation_interval_sec":[t-10,t+10],
                        "human_no_replay_reported":True,"exact_edit_boundary_confirmed":False,
                        "automatic_first_live_verified":False,"human_disposition":status,
                        "score_before":before,"score_after":after,"score_beneficiary":team})
    return events,{"schema":SCHEMA,"source_events_git_blob":"blob","source_video_sha256":"video",
                   "input_tier":"HUMAN_ATOM_ENRICHED_DEV","release_authorized":False,"records":records}


def run(e,r):
    return apply(e,r,source_events_git_blob="blob",source_video_sha256="video")


class HumanEventReviewTests(unittest.TestCase):
    def test_correction_only(self):
        e,r=fixture()
        original=deepcopy(e)
        out,report=run(e,r)
        self.assertEqual(e,original)
        self.assertIn("越位在先，进球取消",out["events"][0]["notes"])
        self.assertEqual(out["events"][1],e["events"][1])
        self.assertEqual(len(report["changes"]),1)
        self.assertFalse(report["windows_changed"])
        self.assertFalse(report["automatic_first_live_verified"])
        out["events"][0]["notes"]=""
        self.assertEqual(out,e)

    def test_source_binding(self):
        for key in ("source_events_git_blob","source_video_sha256","input_tier"):
            e,r=fixture()
            r[key]="different"
            with self.assertRaises(ValueError):
                run(e,r)

    def test_wrong_action_time(self):
        e,r=fixture()
        r["records"][0]["source_action_t_sec"]+=1
        with self.assertRaises(ValueError):
            run(e,r)

    def test_no_boundary_or_verification_promotion(self):
        for key in ("exact_edit_boundary_confirmed","automatic_first_live_verified"):
            e,r=fixture()
            r["records"][0][key]=True
            with self.assertRaises(ValueError):
                run(e,r)

    def test_cancelled_goal_cannot_change_score(self):
        e,r=fixture()
        r["records"][0]["score_after"]="1:0"
        with self.assertRaises(ValueError):
            run(e,r)

    def test_replay_rejected(self):
        e,r=fixture()
        e["events"][0]["video_context"]["is_replay"]=True
        with self.assertRaises(ValueError):
            run(e,r)

    def test_duplicate_record_rejected(self):
        e,r=fixture()
        r["records"].append(r["records"][0])
        with self.assertRaises(ValueError):
            run(e,r)


if __name__=="__main__":
    unittest.main()
