"""Strict source-witness recovery, not a wider nearest-goal heuristic."""
import unittest
from copy import deepcopy

from test_v3r_general import atom, evidence
from semantic_normalization import normalize
from goal_role_semantics import bind_score_outcomes, cancelled_goal


def fixture():
    # Synthetic times, identities and score states (no match-specific rules).
    goal = atom("goal", 100, "2队球员射门进球", "Goal")
    goal["scores"] = {"score_recognition": "0:0"}
    carrier = atom("carrier", 350, "1队球员手抛界外球", "Throw_in")
    carrier["scores"] = {"score_recognition": "0:1"}
    e = evidence(goal, carrier)
    s = {"video_id": "v", "score_side_mapping": {"left": "team_1", "right": "team_2"},
         "score_path": [
             {"score": "0:0", "t_sec": 10, "opening": True, "delta_side": None},
             {"score": "0:1", "t_sec": 350, "opening": False, "delta_side": "right",
              "previous_score_observed_t_sec": 100, "carrier_event_id": "carrier"}]}
    return e, s


def run(e, s):
    return bind_score_outcomes(normalize(e), s)


class DelayedGoalTests(unittest.TestCase):
    def test_delayed_exact_witness(self):
        e, s = fixture()
        original = deepcopy((e, s))
        r = run(e, s)
        self.assertFalse(r["unresolved"])
        self.assertEqual(len(r["bindings"]), 1)
        b = r["bindings"][0]
        self.assertEqual(b["event_id"], "goal")
        self.assertEqual(b["action_t_sec"], 100)
        self.assertEqual(b["media_window"], [99, 101])
        self.assertEqual(b["confirmation_t_sec"], 350)
        self.assertEqual(b["localization_mode"], "witnessed_delayed_score_confirmation")
        self.assertFalse(b["first_live_verified"])
        self.assertEqual((e, s), original)

    def test_missing_or_inexact_previous_witness(self):
        for v in (None, 99, 101, 10):
            e, s = fixture()
            s["score_path"][1]["previous_score_observed_t_sec"] = v
            self.assertFalse(run(e, s)["bindings"])

    def test_missing_wrong_or_nonlive_carrier(self):
        for mode in ("missing", "wrong_score", "replay", "wrong_time"):
            e, s = fixture()
            if mode == "missing":
                del s["score_path"][1]["carrier_event_id"]
            elif mode == "wrong_score":
                e["atoms"]["carrier"]["scores"]["score_recognition"] = "0:0"
            elif mode == "replay":
                e["atoms"]["carrier"]["broadcast_phase"] = "REPLAY"
            else:
                e["atoms"]["carrier"]["t"] = 351
            self.assertFalse(run(e, s)["bindings"], mode)

    def test_wrong_previous_score(self):
        e, s = fixture()
        e["atoms"]["goal"]["scores"]["score_recognition"] = "1:0"
        self.assertFalse(run(e, s)["bindings"])

    def test_nonlive_or_enriched_goal(self):
        for mode in ("REPLAY", "enriched"):
            e, s = fixture()
            if mode == "REPLAY":
                e["atoms"]["goal"]["broadcast_phase"] = "REPLAY"
            else:
                e["atoms"]["goal"]["enrichment_provenance"] = {"source": "generated"}
            self.assertFalse(run(e, s)["bindings"])

    def test_unresolved_or_conflicting_execution(self):
        for note in ("", "1队球员射门进球"):
            e, s = fixture()
            e["atoms"]["goal"]["notes"] = note
            self.assertFalse(run(e, s)["bindings"])

    def test_multiple_valid_goals_not_cherry_picked(self):
        e, s = fixture()
        e["atoms"]["extra"] = atom("extra", 120, "1队球员射门进球", "Goal")
        self.assertFalse(run(e, s)["bindings"])

    def test_cancelled_goal_not_valid_competitor(self):
        e, s = fixture()
        e["atoms"]["cancel"] = atom("cancel", 120, "2队球员射门打进，但越位，进球取消", "Goal")
        normalized = normalize(e)
        c = next(a for a in normalized["atoms"] if a["event_id"] == "cancel")
        self.assertTrue(cancelled_goal(c))
        self.assertNotIn("goal_action", c["predicates"])
        self.assertEqual([b["event_id"] for b in run(e, s)["bindings"]], ["goal"])

    def test_cancelled_witness_is_not_a_goal(self):
        e, s = fixture()
        e["atoms"]["goal"]["notes"] = "2队球员射门打进，但越位，进球取消"
        self.assertFalse(run(e, s)["bindings"])

    def test_delay_over_cap_rejected(self):
        e, s = fixture()
        s["score_path"][1]["t_sec"] = 401
        e["atoms"]["carrier"]["t"] = 401
        e["atoms"]["carrier"]["window"] = [400, 402]
        self.assertFalse(run(e, s)["bindings"])

    def test_legacy_near_confirmation_path_unchanged(self):
        e, s = fixture()
        s["score_path"][1]["t_sec"] = 150
        e["atoms"]["carrier"]["t"] = 150
        e["atoms"]["carrier"]["window"] = [149, 151]
        b = run(e, s)["bindings"][0]
        self.assertEqual(b["basis"], "unique_live_goal_and_v3r_score_increment")
        self.assertNotIn("localization_mode", b)

    def test_explicit_own_goal_beneficiary_not_executor(self):
        e, s = fixture()
        e["atoms"]["goal"]["notes"] = "1队球员自摆乌龙"
        b = run(e, s)["bindings"][0]
        self.assertEqual(b["score_beneficiary"], "team_2")


if __name__ == "__main__":
    unittest.main()
