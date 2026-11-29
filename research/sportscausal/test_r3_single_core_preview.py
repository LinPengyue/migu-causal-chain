import unittest
from copy import deepcopy

from test_single_core_narrative_discovery import inputs
from test_r3_long_relation_preview import native_events
from single_core_narrative_discovery import discover
from r3_single_core_preview import compile_preview
from r3_legacy_agent_adapter import adapt
from r2a4_patterns import project_roles
from r2bc_patterns import run
from test_r2bc_patterns import t, score


def fixture():
    e,g,local=inputs()
    bc=run(e,g,project_roles(g),score((30,"0:1"),(400,"0:2"),(790,"1:2")),[t("turnover_to_goal")])
    d=discover(e,g,local)
    return d,g,e,bc["observation_tasks"],d["candidates"][0]["candidate_id"]


class SingleCorePreviewTests(unittest.TestCase):
    def test_three_anchors_and_only_one_goal_role(self):
        args=fixture(); before=deepcopy(args)
        b=compile_preview(*args)
        self.assertEqual([n["predicate"] for n in b["story_graph"]["nodes"] if n["required"]],
                         ["earlier_recovery_context","scoring_outcome","defensive_follow_through"])
        self.assertEqual({eid for r in b["initial_edl"] for eid in r["event_ids"]},
                         {"setup","r","a","g","response"})
        self.assertEqual(len(b["initial_edl"]),5)
        a=adapt(b["story_graph"],b["initial_edl"],None,b["observation_tasks"],b["context_pool"],
                args[2],native_events(args[2]))
        self.assertEqual([r["role"] for r in a["edl"]],
                         ["earlier_recovery_context","relation_core_context","relation_core_context",
                          "relation_2_goal_action","defensive_follow_through"])
        self.assertEqual(len(a["anchor_bindings"]),3)
        self.assertEqual(len(a["plan"]["a_story_template_context"]["goal_targets"]),1)
        self.assertTrue(all(not r["first_live_verified"] for r in a["edl"]))
        self.assertEqual(args,before)

    def test_no_context_does_not_invent_anchors(self):
        args=fixture(); args[0]["candidates"][0]["context_pool"]=[]
        b=compile_preview(*args)
        self.assertEqual(len([n for n in b["story_graph"]["nodes"] if n["required"]]),1)
        self.assertEqual(len(b["initial_edl"]),3)
        self.assertFalse(b["selection_report"]["selected_context"])
        self.assertFalse(b["story_graph"]["release_authorized"])

    def test_invalid_time_or_missing_tasks_fails_closed(self):
        d,g,e,tasks,sid=fixture()
        altered=deepcopy(d)
        altered["candidates"][0]["context_pool"][0]["source_windows"]=[[0,1]]
        with self.assertRaises(ValueError):
            compile_preview(altered,g,e,tasks,sid)
        with self.assertRaises(ValueError):
            compile_preview(d,g,e,[],sid)


if __name__=="__main__":
    unittest.main()
