import unittest
from copy import deepcopy
from test_layered_phase_discovery import make, interrupted_rows, A, B, T, S, G
from layered_phase_discovery import discover
from r3_layered_phase_preview import compile_preview
from r3_legacy_agent_adapter import adapt
from test_r3_long_relation_preview import native_events


def fixture():
    e,b=make(interrupted_rows())
    e["chains"]={}
    for a in e["atoms"].values():
        a.update(notes="",attributes={})
    e["atoms"]["a0goal"]["type"]="Goal"
    e["atoms"]["a0goal"]["notes"]="1队球员射门进球"
    next(x for x in b["episodes"] if x["event_ids"]==["a0goal"])["goal_roles"]=[
        {"goal_kind":"ordinary_goal_annotation","attacking_team":A,"role_conflict":False}]
    goal=e["atoms"]["outcome"]
    goal["notes"]="1队球员自摆乌龙"
    goal["attributes"]={"Goal_Type":["Own_Goal"]}
    outcome=next(x for x in b["episodes"] if x["event_ids"]==["outcome"])
    outcome["goal_roles"]=[{"goal_kind":"own_goal_explicit","goal_executor":None,
        "attacking_team":None,"score_beneficiary":B,"role_conflict":False,
        "score_binding":{"event_id":"outcome","path_index":1,"score_before":"1:0",
                         "score_after":"1:1","score_beneficiary":B,
                         "action_t_sec":35,"media_window":goal["window"]}}]
    e["atoms"]["setup"]={"event_id":"setup","type":"Pass","notes":"2队球员传中",
                          "attributes":{},"t":34.5,"window":goal["window"],
                          "broadcast_phase":"LIVE"}
    e["atoms"]["cancelled"]={"event_id":"cancelled","type":"Goal","notes":"进球无效",
                            "attributes":{},"t":50.5,"window":[49,51],
                            "broadcast_phase":"LIVE"}
    return e,b


def build(e,b):
    d=discover(e,b)
    return compile_preview(d,e,b,d["candidates"][0]["candidate_id"])


class PhasePreviewTests(unittest.TestCase):
    def test_anchor_selection_context_and_adapter(self):
        e,b=fixture(); old=deepcopy((e,b)); p=build(e,b)
        rows=p["initial_edl"]
        self.assertEqual([x["event_ids"] for x in rows],
            [["a0","a0goal"],["a2"],["setup","outcome"],["b0"],["b2"]])
        self.assertEqual(p["selection_report"]["counter_event_ids"],["counter","cancelled"])
        g=p["story_graph"]
        switch=next(n for n in g["nodes"] if n["node_id"]=="phase_switch")
        self.assertEqual(switch["search_interval"],[31,39])
        self.assertFalse(switch["material_ids"])
        transition=next(n for n in g["nodes"] if n["kind"]=="phase_transition_score")
        self.assertIsNone(transition["actor"])
        self.assertEqual(transition["score_beneficiary"],B)
        self.assertFalse(transition["attacking_actor_inferred"])
        self.assertEqual({eid for c in p["context_pool"] for eid in c["event_ids"]},
                         {"a1","counter","cancelled","b1"})
        self.assertTrue(all(not c["selected"] for c in p["context_pool"]))
        self.assertTrue(all(not n["causal_verified"] for n in g["edges"]))
        a=adapt(g,rows,None,p["observation_tasks"],p["context_pool"],e,native_events(e))
        self.assertEqual([r["role"] for r in a["edl"]],["phase_a0goal_goal_action",
            "attacking_threat","phase_outcome_goal_action","attacking_threat","attacking_attempt"])
        self.assertEqual([r["goal_event_id"] for r in a["edl"] if "goal_event_id" in r],
                         ["a0goal","outcome"])
        self.assertEqual(a["edl"][2]["tactical_role"],"scoring_outcome")
        ctx=a["plan"]["a_story_template_context"]
        self.assertEqual(ctx["goal_targets"],[])
        self.assertEqual(ctx["counter_event_ids"],["counter","cancelled"])
        self.assertEqual(len(ctx["goal_actions"]),2)
        self.assertEqual(len(a["anchor_bindings"]),5)
        self.assertTrue(all(not r["first_live_verified"] for r in rows))
        self.assertEqual((e,b),old)

    def test_no_score_transition_no_fake_material(self):
        e,b=fixture()
        b["episodes"]=[x for x in b["episodes"] if x["predicate"]!=G]
        p=build(e,b)
        self.assertEqual(p["selection_report"]["transition_goal_ids"],[])
        self.assertEqual(len(p["initial_edl"]),4)
        self.assertTrue(any(n["node_id"]=="phase_switch" for n in p["story_graph"]["nodes"]))

    def test_discovery_tampering_fails(self):
        e,b=fixture(); d=discover(e,b)
        d["candidates"][0]["switch_search_interval"]=[1,2]
        with self.assertRaises(ValueError):
            compile_preview(d,e,b,d["candidates"][0]["candidate_id"])

    def test_cancelled_not_promoted_as_transition_goal(self):
        e,b=fixture(); e["atoms"]["outcome"]["notes"]="进球无效"
        p=build(e,b)
        self.assertEqual(p["selection_report"]["transition_goal_ids"],[])
        self.assertFalse(any("outcome" in r["event_ids"] for r in p["initial_edl"]))

    def test_no_actor_inference_from_score_beneficiary(self):
        e,b=fixture()
        p=build(e,b)
        n=next(n for n in p["story_graph"]["nodes"] if n.get("kind")=="phase_transition_score")
        self.assertIsNone(n["actor"])
        self.assertIsNone(n["goal_executor"])
        self.assertFalse(n["attacking_actor_inferred"])

    def test_invalid_goal_identity_fails_adapter(self):
        e,b=fixture(); p=build(e,b); g=p["story_graph"]
        n=next(n for n in g["nodes"] if n.get("kind")=="phase_transition_score")
        n["phase_goal_event_ids"]=["setup"]
        with self.assertRaises(ValueError):
            adapt(g,p["initial_edl"],None,p["observation_tasks"],p["context_pool"],e,native_events(e))


if __name__=="__main__":
    unittest.main()
