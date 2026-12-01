"""Tests for source-bound pursuit anchors, distinct from score-only seeds."""
import unittest
from copy import deepcopy

from test_v3r_general import atom, evidence
from test_r2bc_patterns import score, t
from test_r2a4_roles import graph
from r2a4_patterns import project_roles
from r2bc_patterns import run
from r3_equalization_long_preview import build
from r3_legacy_agent_adapter import adapt


def fixture(*, multi=False):
    goals = [atom("open", 100, "1队球员射门进球", "Goal")]
    if multi:
        goals += [atom("extend", 400, "1队球员射门进球", "Goal"),
                  atom("reduce", 700, "2队球员射门进球", "Goal"),
                  atom("tie", 1000, "2队球员射门进球", "Goal")]
        s = score((110, "1:0"), (410, "2:0"), (710, "2:1"), (1010, "2:2"))
    else:
        goals += [atom("tie", 500, "2队球员射门进球", "Goal")]
        s = score((110, "1:0"), (510, "1:1"))
    end = goals[-1]
    w = end["window"]
    e = evidence(*goals,
        atom("shot", 200, "2队球员射门被扑救", "Shot",
             {"Shot_Result": ["Shot_On_Target"]}, window=[198, 205]),
        atom("save", 201, "1队守门员扑救成功", "Save", window=[198, 205]),
        atom("cancel_shot", 300, "2队球员射门打进，但越位，进球取消", "Shot",
             window=[290, 310]),
        atom("cancel_goal", 301, "2队球员射门打进，但越位，进球取消", "Goal",
             window=[290, 310]),
        atom("tie_shot", end["t"]-.5, "2队球员补射打进", "Shot", window=w),
        atom("late", 1150, "2队球员射门", "Shot"))
    e["duration_sec"] = 1200
    return e, s


def inputs(e, s):
    g = graph(e, s)
    b = project_roles(g)
    r = run(e, g, b, s, [t("equalization")])["results"]["equalization"]
    assert len(r["candidates"]) == 1
    return r, g, b


def execute(e, s):
    r, g, b = inputs(e, s)
    return build(r, e, g, b, s, r["candidates"][0]["candidate_id"])


def ids(out):
    return [i for r in out["initial_edl"] for i in r["event_ids"]]


def adapter(e, out):
    native = [{"event_id": a["event_id"], "broadcast_phase": a["broadcast_phase"],
               "media_time": {"start_sec": a["window"][0], "end_sec": a["window"][1]}}
              for a in e["atoms"].values()]
    return adapt(out["story_graph"], out["initial_edl"], None,
                 out["observation_tasks"], out["context_pool"], e, native)


class EqualizationLongTests(unittest.TestCase):
    def test_pursuit_and_cancelled_setback_are_distinct_anchors(self):
        e, s = fixture()
        frozen = deepcopy((e, s))
        r, out = execute(e, s)
        self.assertEqual(r["status"], "ANCHOR_PREVIEW_READY")
        self.assertEqual(len(out["initial_edl"]), 4)
        self.assertEqual(r["cancelled_goal_context_ids"], ["cancel_goal"])
        for i in ("open", "shot", "save", "cancel_shot", "cancel_goal", "tie_shot", "tie"):
            self.assertEqual(ids(out).count(i), 1, i)
        self.assertNotIn("late", ids(out))
        self.assertTrue(all(x["causal_verified"] is False for x in out["story_graph"]["edges"]))
        self.assertFalse(out["story_graph"]["first_live_verified"])
        self.assertEqual((e, s), frozen)

    def test_adapter_cancelled_attempt_is_not_score_target(self):
        e, s = fixture()
        _, out = execute(e, s)
        a = adapter(e, out)
        ctx = a["plan"]["a_story_template_context"]
        self.assertEqual([x["event_id"] for x in ctx["goal_targets"]], ["open", "tie"])
        self.assertEqual(ctx["cancelled_attempts"][0]["event_ids"], ["cancel_goal"])
        self.assertIs(ctx["cancelled_attempts"][0]["score_increment"], False)
        self.assertEqual([x["role"] for x in a["edl"]],
                         ["opponent_opening_goal_action", "pursuit_scoring_threat",
                          "pursuit_cancelled_attempt", "equalizer_goal_action"])
        self.assertEqual([(x["media_in"], x["media_out"], x["event_ids"]) for x in a["edl"]],
                         [(x["media_in"], x["media_out"], x["event_ids"]) for x in out["initial_edl"]])

    def test_no_cancelled_goal_is_required_for_equalization(self):
        e, s = fixture()
        del e["atoms"]["cancel_shot"], e["atoms"]["cancel_goal"]
        r, out = execute(e, s)
        self.assertEqual(r["status"], "ANCHOR_PREVIEW_READY")
        self.assertFalse(r["cancelled_goal_context_ids"])
        self.assertEqual(len(out["initial_edl"]), 3)

    def test_cancelled_goal_only_can_be_pursuit_evidence(self):
        e, s = fixture()
        del e["atoms"]["shot"], e["atoms"]["save"]
        r, out = execute(e, s)
        self.assertEqual(r["status"], "ANCHOR_PREVIEW_READY")
        self.assertEqual(len(out["initial_edl"]), 3)
        self.assertEqual(r["cancelled_goal_context_ids"], ["cancel_goal"])

    def test_cancelled_attempt_requires_matching_shooter(self):
        e, s = fixture()
        e["atoms"]["cancel_shot"]["notes"] = "1队球员射门打进，但越位，进球取消"
        r, out = execute(e, s)
        self.assertEqual(r["status"], "ANCHOR_PREVIEW_READY")
        self.assertNotIn("cancel_goal", ids(out))
        self.assertFalse(r["cancelled_goal_context_ids"])

    def test_cancelled_goal_without_shot_not_promoted(self):
        e, s = fixture()
        del e["atoms"]["cancel_shot"]
        r, out = execute(e, s)
        self.assertEqual(r["status"], "ANCHOR_PREVIEW_READY")
        self.assertNotIn("cancel_goal", ids(out))

    def test_no_independent_pursuit_blocks_long_seed(self):
        e, s = fixture()
        for key in ("shot", "save", "cancel_shot", "cancel_goal"):
            del e["atoms"][key]
        r, out = execute(e, s)
        self.assertIsNone(out)
        self.assertEqual(r["reason"], "insufficient_independent_pursuit_evidence")

    def test_missing_required_goal_blocks(self):
        e, s = fixture()
        del e["atoms"]["tie"]
        r, out = execute(e, s)
        self.assertIsNone(out)
        self.assertEqual(r["reason"], "unlocalized_required_score_action")

    def test_multi_goal_deficit_preserves_each_score_role(self):
        e, s = fixture(multi=True)
        r, out = execute(e, s)
        self.assertEqual(r["status"], "ANCHOR_PREVIEW_READY")
        a = adapter(e, out)
        roles = [x["role"] for x in a["edl"]]
        for role in ("opponent_opening_goal_action", "opponent_extend_2_goal_action",
                     "chase_reduce_3_goal_action", "equalizer_goal_action"):
            self.assertEqual(roles.count(role), 1)
        self.assertEqual([x["event_id"] for x in a["plan"]["a_story_template_context"]["goal_targets"]],
                         ["open", "extend", "reduce", "tie"])

    def test_frozen_candidate_tampering_rejected(self):
        e, s = fixture()
        r, g, b = inputs(e, s)
        cid = r["candidates"][0]["candidate_id"]
        r["candidates"][0]["nodes"][0]["score"] = "9:0"
        with self.assertRaises(ValueError):
            build(r, e, g, b, s, cid)


if __name__ == "__main__":
    unittest.main()
