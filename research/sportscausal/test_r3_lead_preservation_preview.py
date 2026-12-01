"""Source-level and adapter invariants for long lead-preservation previews."""
import unittest
from copy import deepcopy

from test_v3r_general import atom, evidence
from test_r2bc_patterns import score, t
from test_r2a4_roles import graph
from r2a4_patterns import project_roles
from r2bc_patterns import run
from r3_lead_preservation_preview import build
from r3_legacy_agent_adapter import adapt


def fixture(*, tie_before_lead=False):
    if tie_before_lead:
        goals=[atom("g1",100,"2队球员射门进球","Goal"),
               atom("g2",300,"1队球员射门进球","Goal"),
               atom("g3",500,"1队球员射门进球","Goal")]
        s=score((110,"0:1"),(310,"1:1"),(510,"2:1"))
    else:
        goals=[atom("g1",100,"1队球员射门进球","Goal"),
               atom("g2",300,"1队球员射门进球","Goal"),
               atom("g3",500,"1队球员自摆乌龙","Goal")]
        s=score((110,"1:0"),(310,"2:0"),(510,"2:1"))
    e=evidence(*goals,
        atom("save",620,"面对2队球员的射门，1队守门员扑救成功","Save"),
        atom("shot1",650,"2队球员射门","Shot"),
        atom("shot2",700,"2队球员射门打偏","Shot"),
        atom("counter",750,"1队球员射门","Shot"),
        atom("corner",850,"2队球员发角球","Corner_kick",window=[848,853]),
        atom("duel",851,"1队球员争顶成功","Win_an_aerial_duel",window=[848,853]),
        atom("witness",880,"2队球员控球","Ball_possession"),
        atom("full",900,"裁判哨声响起，全场比赛结束","Full_time"))
    e["duration_sec"]=1000
    e["atoms"]["witness"]["scores"]={"score_recognition":"2:1"}
    return e,s


def inputs(e,s):
    g=graph(e,s)
    b=project_roles(g)
    result=run(e,g,b,s,[t("lead_preservation")])["results"]["lead_preservation"]
    return result,g,b


def execute(e,s):
    r,g,b=inputs(e,s)
    assert len(r["candidates"])==1
    return build(r,e,g,b,s,r["candidates"][0]["candidate_id"])


def edl_ids(out):
    return [i for row in out["initial_edl"] for i in row["event_ids"]]


class LongLeadTests(unittest.TestCase):
    def test_long_story_and_adapter(self):
        e,s=fixture()
        before=deepcopy((e,s))
        r,out=execute(e,s)
        self.assertEqual(r["status"],"ANCHOR_PREVIEW_READY")
        self.assertEqual(r["terminal"]["terminal_score"],"2:1")
        self.assertEqual(r["terminal"]["score_witness_event_ids"],["witness"])
        self.assertEqual(r["terminal"]["score_witness_gap_sec"],20)
        ids=edl_ids(out)
        for eid in ("g1","g2","g3","save","shot2","corner","duel","full"):
            self.assertEqual(ids.count(eid),1,eid)
        self.assertEqual(out["initial_edl"][-1]["event_ids"],["full"])
        self.assertNotIn("counter",ids)
        self.assertTrue(any("counter" in x["event_ids"] for x in out["context_pool"]))
        self.assertTrue(all(x["causal_verified"] is False for x in out["story_graph"]["edges"]))
        self.assertFalse(out["story_graph"]["first_live_verified"])
        self.assertFalse(r["terminal"]["final_score_visually_verified"])
        native=[{"event_id":a["event_id"],"media_time":{"start_sec":a["window"][0],
                    "end_sec":a["window"][1]},"broadcast_phase":"LIVE"} for a in e["atoms"].values()]
        a=adapt(out["story_graph"],out["initial_edl"],None,out["observation_tasks"],
                out["context_pool"],e,native)
        ctx=a["plan"]["a_story_template_context"]
        self.assertEqual(len(ctx["goal_targets"]),3)
        self.assertEqual(ctx["terminal_evidence"]["full_time_event_id"],"full")
        self.assertEqual(a["edl"][-1]["role"],"match_full_time")
        roles=[x["role"] for x in a["edl"]]
        for role in ("go_ahead_goal_action","lead_extend_2_goal_action",
                     "opponent_reduce_lead_3_goal_action","lead_defensive_response","lead_restart_contest"):
            self.assertIn(role,roles)
        self.assertEqual([(x["media_in"],x["media_out"],x["event_ids"]) for x in a["edl"]],
                         [(x["media_in"],x["media_out"],x["event_ids"]) for x in out["initial_edl"]])
        self.assertEqual((e,s),before)

    def test_missing_or_replay_full_time_not_eof(self):
        for replay in (False,True):
            e,s=fixture()
            if replay:
                e["atoms"]["full"]["broadcast_phase"]="REPLAY"
            else:
                del e["atoms"]["full"]
            r,out=execute(e,s)
            self.assertIsNone(out)
            self.assertEqual(r["reason"],"missing_or_nonunique_full_time_annotation")

    def test_terminal_score_conflict(self):
        e,s=fixture()
        e["atoms"]["witness"]["scores"]["score_recognition"]="2:2"
        r,out=execute(e,s)
        self.assertIsNone(out)
        self.assertEqual(r["reason"],"terminal_score_conflicts_with_path")

    def test_stale_score_witness(self):
        e,s=fixture()
        e["atoms"]["witness"]["t"]=710
        e["atoms"]["witness"]["window"]=[709,711]
        r,out=execute(e,s)
        self.assertIsNone(out)
        self.assertEqual(r["reason"],"terminal_score_witness_too_old")

    def test_unbound_live_goal_blocks_but_cancelled_goal_does_not(self):
        e,s=fixture()
        e["atoms"]["extra"]=atom("extra",800,"2队球员进球","Goal")
        r,out=execute(e,s)
        self.assertIsNone(out)
        self.assertEqual(r["reason"],"unbound_live_goal_in_story_scope")
        e["atoms"]["extra"]["notes"]="2队球员进球无效"
        r,out=execute(e,s)
        self.assertEqual(r["status"],"ANCHOR_PREVIEW_READY")
        self.assertIsNotNone(out)

    def test_no_defense_evidence_not_ready(self):
        e,s=fixture()
        for eid in ("save","corner","duel"):
            del e["atoms"][eid]
        r,out=execute(e,s)
        self.assertIsNone(out)
        self.assertEqual(r["reason"],"insufficient_pressure_response_evidence")

    def test_aerial_conflict_never_promoted_to_defensive_contest(self):
        e,s=fixture()
        e["atoms"]["duel"]["attributes"]["Related_Player"]=["2队球员"]
        r,out=execute(e,s)
        self.assertEqual(r["status"],"ANCHOR_PREVIEW_READY")
        self.assertNotIn("duel",edl_ids(out))
        self.assertFalse(any("opponent_restart_leader_aerial_contest" in x["kinds"]
                             for x in r["pressure_groups"]))

    def test_prelead_pressure_not_selected(self):
        e,s=fixture(tie_before_lead=True)
        e["atoms"]["early"]=atom("early",400,"2队球员射门","Shot")
        r,out=execute(e,s)
        self.assertEqual(r["status"],"ANCHOR_PREVIEW_READY")
        self.assertNotIn("early",edl_ids(out))
        self.assertFalse(any("early" in x["event_ids"] for x in r["pressure_groups"]))

    def test_unlocalized_goal_blocks_preview(self):
        e,s=fixture()
        del e["atoms"]["g3"]
        r,out=execute(e,s)
        self.assertIsNone(out)
        self.assertEqual(r["reason"],"unlocalized_required_score_action")

    def test_frozen_candidate_tampering_fails_closed(self):
        e,s=fixture()
        r,g,b=inputs(e,s)
        r["candidates"][0]["nodes"][-1]["score"]="9:9"
        with self.assertRaises(ValueError):
            build(r,e,g,b,s,r["candidates"][0]["candidate_id"])


if __name__=="__main__":
    unittest.main()
