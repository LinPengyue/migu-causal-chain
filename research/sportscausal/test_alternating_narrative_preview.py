import unittest
from copy import deepcopy
from pathlib import Path

from test_v3r_general import atom
from test_r3_story_pipeline import fixture
from test_r2a4_roles import graph
from test_r3_long_relation_preview import native_events
from r2a4_patterns import project_roles
from episode_patterns import match_episodes
from alternating_narrative_preview import compile_preview, discover
from r3_legacy_agent_adapter import adapt
from template_graph import read


def shot(i,t,side,window=None):
    return atom(i,t,f"{side}队球员射门","Shot",
                {"Shot_Result":["Shot_On_Target"]},window=window)


def inputs(e):
    g=graph(e)
    t=read(Path(__file__).parent/"patterns"/"alternating_threats.json")
    r=match_episodes(t,project_roles(g))
    return r,e,g["observation_tasks"]


def sample():
    return fixture(shot("a",10,1,[9,13]),shot("a2",12,1,[9,13]),
                   shot("b",40,2),shot("optional",50,2),
                   atom("g1",60,"2队9号头球破门","Goal"),
                   atom("g2",80,"2队7号射门进球","Goal"),
                   shot("c",120,1))


class AlternatingLongPreviewTests(unittest.TestCase):
    def test_same_window_aggregation_and_distinct_goals(self):
        args=inputs(sample())
        old=deepcopy(args)
        d,b=compile_preview(*args,"alternating_threats:1")
        self.assertEqual(d["status"],"ANCHOR_PREVIEW_READY")
        self.assertEqual([r["actor"] for r in d["runs"]],["team_1","team_2","team_1"])
        self.assertEqual(len(d["beats"]),6)
        self.assertEqual([s["event_ids"] for s in b["initial_edl"]],
                         [["a","a2"],["g1"],["g2"],["c"]])
        self.assertEqual({eid for x in b["context_pool"] for eid in x["event_ids"]},{"b","optional"})
        self.assertTrue(all(not x["selected"] for x in b["context_pool"]))
        self.assertTrue(all(not x["causal_verified"] for x in b["story_graph"]["edges"]))
        self.assertTrue(all(not x["first_live_verified"] for x in b["initial_edl"]))
        self.assertEqual(args,old)
        a=adapt(b["story_graph"],b["initial_edl"],None,b["observation_tasks"],
                b["context_pool"],args[1],native_events(args[1]))
        self.assertEqual(len(a["anchor_bindings"]),4)
        self.assertEqual(sum(x["story_anchor"] for x in a["edl"]),4)
        self.assertEqual([x["role"] for x in a["edl"]],
                         ["attacking_threat","threat_g1_goal_action",
                          "threat_g2_goal_action","attacking_threat"])
        self.assertEqual([x["goal_event_id"] for x in a["edl"] if "goal_event_id" in x],
                         ["g1","g2"])
        self.assertEqual([x["goal_anchor_t_sec"] for x in a["edl"] if "goal_event_id" in x],
                         [60,80])
        self.assertTrue(all(x["tactical_role"]=="attacking_threat"
                            for x in a["edl"] if "goal_event_id" in x))
        self.assertEqual([(x["media_in"],x["media_out"],x["event_ids"]) for x in a["edl"]],
                         [(x["media_in"],x["media_out"],x["event_ids"]) for x in b["initial_edl"]])
        self.assertEqual(a["plan"]["agent_story_context"]["goal_targets"],[])
        self.assertEqual(len(a["plan"]["agent_story_context"]["goal_actions"]),2)
        self.assertEqual(a["plan"]["a_story_template_context"]["goal_actions"],
                         a["plan"]["agent_story_context"]["goal_actions"])
        self.assertEqual([x["role"] for x in a["plan"]["beats"] if x["node_type"]=="anchor"],
                         [x["role"] for x in a["edl"]])
        self.assertTrue(all(not x["first_live_verified"] for x in a["edl"]))
        # Neither an absent score binding nor a conflicting tentative score
        # transition changes the known physical action identity.
        g=deepcopy(b["story_graph"])
        goal=next(n for n in g["nodes"] if "g2" in n["event_ids"])
        goal["goal_roles"][0]["score_binding"]={"event_id":"g2",
            "score_before":"0:0","score_after":"0:1","action_t_sec":80}
        x=adapt(g,b["initial_edl"],None,b["observation_tasks"],
                b["context_pool"],args[1],native_events(args[1]))
        self.assertEqual(x["plan"]["agent_story_context"]["goal_targets"],[])
        self.assertEqual(x["edl"],a["edl"])

    def test_prefer_response_without_goal_and_keep_outer_extent(self):
        e=fixture(shot("a",10,1),shot("a2",20,1),
                  shot("b",40,2),shot("s",60,2),
                  atom("k",61,"1队守门员扑住2队的射门球","Save"),
                  shot("c",100,1),shot("c2",120,1))
        d,b=compile_preview(*inputs(e),"alternating_threats:1")
        middle=[g for g in d["beats"] if g["run_index"]==2 and g["selected"]]
        self.assertEqual(len(middle),1)
        self.assertTrue(middle[0]["defensive_response"])
        self.assertIn("k",middle[0]["event_ids"])
        self.assertEqual(b["initial_edl"][0]["media_in"],9)
        self.assertEqual(b["initial_edl"][-1]["media_out"],121)

    def test_cross_actor_overlap_blocks_instead_of_guessing(self):
        e=fixture(shot("a",10,1,[8,13]),shot("b",12,2,[10,14]),shot("c",50,1))
        d,b=compile_preview(*inputs(e),"alternating_threats:1")
        self.assertEqual(d["status"],"BLOCKED_CROSS_ACTOR_MEDIA_AMBIGUITY")
        self.assertTrue(d["cross_actor_conflicts"])
        self.assertIsNone(b)

    def test_forged_window_nonlive_and_mixed_rejected(self):
        r,e,tasks=inputs(sample())
        bad=deepcopy(r)
        bad["candidates"][0]["nodes"][0]["media_windows"]=[[0,5]]
        with self.assertRaises(ValueError):
            discover(bad,e,"alternating_threats:1")
        bad=deepcopy(r)
        bad["strict_threat_metric_eligible"]=False
        with self.assertRaises(ValueError):
            discover(bad,e,"alternating_threats:1")
        e["atoms"]["a"]["broadcast_phase"]="REPLAY"
        with self.assertRaises(ValueError):
            discover(r,e,"alternating_threats:1")


if __name__=="__main__":
    unittest.main()
