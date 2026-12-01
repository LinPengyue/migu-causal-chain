"""Big-win discovery invariants, including wins after an initial deficit."""
import unittest
from copy import deepcopy

from test_v3r_general import atom, evidence
from test_r2bc_patterns import score
from test_r2a4_roles import graph
from r2a4_patterns import project_roles
from r3_big_win_preview import discover, build
from r3_legacy_agent_adapter import adapt


def fixture(steps=("1:0","2:0","3:0"), *, reverse=False):
    times=[100+200*i for i in range(len(steps))]
    prev=(0,0)
    goals=[]
    for i,(t,s) in enumerate(zip(times,steps),1):
        a,b=map(int,s.split(":"))
        side=1 if a>prev[0] else 2
        goals.append(atom("g"+str(i),t,f"{side}队球员射门进球","Goal"))
        prev=(a,b)
    end=times[-1]+120
    winner=1 if prev[0]>prev[1] else 2
    other=3-winner
    e=evidence(*goals,
        atom("attack",160,f"{winner}队球员射门","Shot",{"Shot_Result":["Shot_On_Target"]}),
        atom("response",times[-1]+40,f"{winner}队守门员扑救成功","Save"),
        atom("opponent",times[-1]+60,f"{other}队球员射门打偏","Shot"),
        atom("witness",end-10,"球员控球","Ball_possession"),
        atom("full",end,"主裁判吹响了比赛结束的哨音","Full_time"))
    e["duration_sec"]=end+30
    e["atoms"]["witness"]["scores"]={"score_recognition":steps[-1]}
    s=score(*[(t+10,v) for t,v in zip(times,steps)])
    return e,s


def inputs(e,s,margin=3):
    g=graph(e,s)
    b=project_roles(g)
    return discover(e,g,b,s,min_margin=margin),g,b


def execute(e,s):
    r,g,b=inputs(e,s)
    assert len(r["candidates"])==1
    return build(r,e,g,b,s,r["candidates"][0]["candidate_id"])


def ids(out):
    return [i for r in out["initial_edl"] for i in r["event_ids"]]


def adapter(e,out):
    native=[{"event_id":a["event_id"],"broadcast_phase":a["broadcast_phase"],
             "media_time":{"start_sec":a["window"][0],"end_sec":a["window"][1]}}
            for a in e["atoms"].values()]
    return adapt(out["story_graph"],out["initial_edl"],None,out["observation_tasks"],
                 out["context_pool"],e,native)


class BigWinTests(unittest.TestCase):
    def test_complete_score_path_and_terminal(self):
        e,s=fixture()
        frozen=deepcopy((e,s))
        r,out=execute(e,s)
        self.assertEqual(r["status"],"ANCHOR_PREVIEW_READY")
        self.assertEqual(r["final_margin"],3)
        self.assertEqual(r["terminal"]["terminal_score"],"3:0")
        self.assertEqual(out["initial_edl"][-1]["event_ids"],["full"])
        for i in ("g1","g2","g3","attack","response","opponent","full"):
            self.assertEqual(ids(out).count(i),1,i)
        a=adapter(e,out)
        ctx=a["plan"]["a_story_template_context"]
        self.assertEqual([x["event_id"] for x in ctx["goal_targets"]],["g1","g2","g3"])
        self.assertEqual([x["role"] for x in a["edl"] if x["role"].endswith("_goal_action")],
                         ["winner_take_lead_1_goal_action","winner_extend_lead_2_goal_action",
                          "winner_extend_lead_3_goal_action"])
        self.assertEqual(ctx["terminal_evidence"]["full_time_event_id"],"full")
        self.assertEqual(ctx["final_margin"],3)
        self.assertTrue(all(not x["causal_verified"] for x in out["story_graph"]["edges"]))
        self.assertFalse(out["story_graph"]["first_live_verified"])
        self.assertEqual((e,s),frozen)

    def test_final_margin_not_goal_count(self):
        e,s=fixture(("1:0","2:0","2:1","3:1"))
        r,_,_=inputs(e,s)
        self.assertFalse(r["candidates"])
        self.assertEqual(r["reason"],"final_margin_below_threshold")
        self.assertEqual(len(inputs(e,s,margin=2)[0]["candidates"]),1)

    def test_comeback_big_win_keeps_opponent_goal(self):
        e,s=fixture(("0:1","1:1","2:1","3:1","4:1"))
        r,out=execute(e,s)
        self.assertEqual(r["status"],"ANCHOR_PREVIEW_READY")
        self.assertEqual(r["subjects"],["team_1"])
        ctx=adapter(e,out)["plan"]["a_story_template_context"]
        self.assertEqual([x["event_id"] for x in ctx["goal_targets"]],
                         ["g1","g2","g3","g4","g5"])

    def test_right_side_winner_and_reduced_lead(self):
        e,s=fixture(("0:1","0:2","1:2","1:3","1:4"))
        r,out=execute(e,s)
        self.assertEqual(r["status"],"ANCHOR_PREVIEW_READY")
        self.assertEqual(r["subjects"],["team_2"])
        self.assertIn("opponent_reduce_lead_3_goal_action",
                      [x["role"] for x in adapter(e,out)["edl"]])

    def test_cancelled_not_score_target_or_assumed_actor(self):
        e,s=fixture()
        e["atoms"]["cancel"]=atom("cancel",210,"越位在先，进球取消","Goal")
        r,out=execute(e,s)
        self.assertEqual(r["status"],"ANCHOR_PREVIEW_READY")
        self.assertIn("cancel",ids(out))
        ctx=adapter(e,out)["plan"]["a_story_template_context"]
        self.assertNotIn("cancel",[x["event_id"] for x in ctx["goal_targets"]])
        self.assertEqual(ctx["cancelled_attempts"][0]["event_ids"],["cancel"])
        self.assertIsNone(ctx["cancelled_attempts"][0]["actor"])

    def test_unbound_enriched_goal_blocks(self):
        e,s=fixture()
        e["input_tier"]="HUMAN_ATOM_ENRICHED_DEV"
        t=e["atoms"]["full"]["t"]+5
        e["atoms"]["unknown"]=atom("unknown",t,"","Goal")
        e["atoms"]["unknown"]["enrichment_provenance"]="causal_atom_fill"
        r,out=execute(e,s)
        self.assertIsNone(out)
        self.assertEqual(r["reason"],"unbound_live_goal_in_story_scope")

    def test_missing_score_and_terminal_block(self):
        for key,reason in (("g2","unlocalized_required_score_action"),
                           ("full","missing_or_nonunique_full_time_annotation")):
            e,s=fixture()
            del e["atoms"][key]
            r,out=execute(e,s)
            self.assertIsNone(out)
            self.assertEqual(r["reason"],reason)

    def test_terminal_conflict(self):
        e,s=fixture()
        e["atoms"]["witness"]["scores"]={"score_recognition":"3:1"}
        r,out=execute(e,s)
        self.assertIsNone(out)
        self.assertEqual(r["reason"],"terminal_score_conflicts_with_path")

    def test_no_extra_evidence_not_ready(self):
        e,s=fixture()
        for key in ("attack","response","opponent"):
            del e["atoms"][key]
        r,out=execute(e,s)
        self.assertIsNone(out)
        self.assertEqual(r["reason"],"insufficient_independent_match_development")

    def test_disjoint_enriched_local_support_not_second_goal(self):
        e,s=fixture()
        e["input_tier"]="HUMAN_ATOM_ENRICHED_DEV"
        e["atoms"]["g2"]["notes"]=""
        e["atoms"]["g2"]["enrichment_provenance"]="causal_atom_fill"
        e["atoms"]["support"]=atom("support",294,"","Assist",window=[293,295])
        e["atoms"]["support"]["enrichment_provenance"]="causal_atom_fill"
        r,out=execute(e,s)
        self.assertEqual(r["status"],"ANCHOR_PREVIEW_READY")
        support=r["goal_support_reports"][1]
        self.assertEqual(support["event_ids"],["support","g2"])
        self.assertEqual(support["unselected_gaps"],[[295,299]])
        a=adapter(e,out)
        self.assertEqual([x["role"] for x in a["edl"] if "support" in x["event_ids"]],
                         ["big_win_goal_build_up_context"])
        self.assertEqual(len([x for x in a["edl"] if x["role"]=="winner_extend_lead_2_goal_action"]),1)
        self.assertFalse(r["goal_action_completeness_verified"])

    def test_tampered_candidate_rejected(self):
        e,s=fixture()
        r,g,b=inputs(e,s)
        r["candidates"][0]["nodes"][-1]["score"]="9:0"
        with self.assertRaises(ValueError):
            build(r,e,g,b,s,r["candidates"][0]["candidate_id"])


if __name__=="__main__":
    unittest.main()
