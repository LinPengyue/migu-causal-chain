import unittest
from copy import deepcopy

from test_relation_narrative_discovery import fixture
from test_r2a4_roles import graph
from test_r2bc_patterns import t
from r2a4_patterns import project_roles
from r2bc_patterns import run
from relation_narrative_discovery import discover
from r3_long_relation_preview import compile_preview
from r3_legacy_agent_adapter import adapt


def inputs(e,s):
    e["duration_sec"]=600
    g=graph(e,s)
    pack=run(e,g,project_roles(g),s,[t("set_piece_breakthrough")])
    d=discover(e,g,pack["results"]["set_piece_breakthrough"])
    return d,g,e,pack["observation_tasks"]


def native_events(e):
    return [{"event_id":eid,"media_time":{"event_time_sec":a["t"],
             "start_time_sec":a["window"][0],"end_time_sec":a["window"][1]},
             "video_context":{"broadcast_phase":"LIVE"}} for eid,a in e["atoms"].items()]


def build(args):
    return compile_preview(*args,args[0]["candidates"][0]["candidate_id"])


class LongPreviewTests(unittest.TestCase):
    def test_source_bound_four_semantic_anchors_and_two_distinct_goals(self):
        e,s=fixture(); args=inputs(e,s); old=deepcopy(args)
        b=build(args); g=b["story_graph"]
        self.assertEqual([n["predicate"] for n in g["nodes"] if n["required"]],
                         ["tactical_attempt","scoring_outcome","scoring_outcome","attacking_follow_through"])
        self.assertEqual(len(b["initial_edl"]),4)
        self.assertEqual(len(b["selection_report"]["selected_context"]),2)
        self.assertTrue(all(not c["selected"] for c in b["context_pool"]))
        a=adapt(g,b["initial_edl"],None,b["observation_tasks"],b["context_pool"],e,native_events(e))
        self.assertEqual([x["role"] for x in a["edl"]],
                         ["tactical_attempt","relation_1_goal_action","relation_2_goal_action","attacking_follow_through"])
        self.assertEqual(len(a["anchor_bindings"]),4)
        ctx=a["plan"]["a_story_template_context"]
        self.assertEqual(len(ctx["unverified_actor_hypotheses"]),2)
        self.assertEqual(len(ctx["goal_targets"]),2)
        self.assertTrue(all(x["first_live_verified"] is False for x in a["edl"]))
        self.assertEqual(args,old)

    def test_disjoint_core_clips_do_not_duplicate_goal_role(self):
        e,s=fixture()
        e["atoms"]["r1"]["window"]=[79.5,80.5]
        b=build(inputs(e,s)); g=b["story_graph"]
        a=adapt(g,b["initial_edl"],None,b["observation_tasks"],b["context_pool"],e,native_events(e))
        roles=[x["role"] for x in a["edl"]]
        self.assertEqual(roles.count("relation_1_goal_action"),1)
        self.assertIn("relation_core_context",roles)
        self.assertEqual(len(a["anchor_bindings"]),4)

    def test_unknown_setup_stays_in_context(self):
        e,s=fixture()
        e["atoms"]["a"]["notes"]=""
        b=build(inputs(e,s))
        self.assertNotIn("tactical_attempt",b["selection_report"]["selected_context"].values())
        self.assertTrue(any(n.get("long_relation_core") for n in b["story_graph"]["nodes"]))

    def test_missing_task_or_tampered_source_window_fails_closed(self):
        e,s=fixture(); d,g,e,tasks=inputs(e,s)
        with self.assertRaises(ValueError): build((d,g,e,[]))
        altered=deepcopy(d)
        altered["candidates"][0]["context_pool"][0]["source_windows"][0]=[0,1]
        with self.assertRaises(ValueError): build((altered,g,e,tasks))


if __name__=="__main__":
    unittest.main()
