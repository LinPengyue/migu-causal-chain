import unittest
from copy import deepcopy

from test_v3r_general import atom, evidence
from test_causal_episodes import chain
from test_r2a4_roles import graph
from test_r2bc_patterns import t, score
from r2a4_patterns import project_roles
from r2bc_patterns import run
from single_core_narrative_discovery import discover, defense_role, phase_bounds
from episode_semantics import Roles


def inputs():
    e=evidence(atom("prior_goal",20,"","Goal"),
               atom("outside_before",10,"2队球员抢断成功","Defensive_action"),
               atom("setup",40,"2队球员拦截1队球员传球获得球权","Defensive_action",
                    {"Defender":["2队球员"]}),
               atom("conflict",50,"2队球员抢断成功","Defensive_action",{"Defender":["1队球员"]}),
               atom("foul",65,"","Foul_Being_fouled"),
               atom("r",80,"2队球员抢断成功","Defensive_action"),
               atom("a",83,"2队球员传球","Assist"),
               atom("g",87,"","Goal"),
               atom("response",120,"2队球员挡住1队球员的射门并解围","Defensive_action"),
               atom("opponent",130,"1队球员射门","Shot"),
               atom("next_goal",180,"","Goal"),
               atom("outside_after",200,"2队球员抢断成功","Defensive_action"))
    e["duration_sec"]=240
    chain(e,["foul","r","a","g"],subtype="turnover_counter_goal")
    s=score((30,"0:1"),(100,"0:2"),(190,"1:2"))
    g=graph(e,s)
    local=run(e,g,project_roles(g),s,[t("turnover_to_goal")])["results"]["turnover_to_goal"]
    return e,g,local


class SingleCoreTests(unittest.TestCase):
    def test_phase_context_is_unselected_and_source_bound(self):
        args=inputs(); old=deepcopy(args)
        d=discover(*args)
        self.assertEqual(len(d["candidates"]),1)
        c=d["candidates"][0]
        self.assertEqual(c["core"]["event_ids"],["r","a","g"])
        self.assertEqual(c["score_phase_bounds"]["before_start_sec"],21)
        self.assertEqual(c["score_phase_bounds"]["after_end_sec"],179)
        pool={x["event_ids"][0]:x for x in c["context_pool"]}
        self.assertEqual(set(pool),{"setup","foul","response","opponent"})
        self.assertEqual(pool["setup"]["role_claims"][0]["kind"],"observed_recovery")
        self.assertEqual(pool["foul"]["subject_relation"],"unresolved")
        self.assertEqual(pool["response"]["region"],"after_core")
        self.assertEqual(pool["opponent"]["subject_relation"],"opponent")
        self.assertTrue(all(not x["selected"] and not x["causal_verified"] for x in pool.values()))
        self.assertEqual(args,old)

    def test_defense_note_not_score_or_opponent_attribution(self):
        roles=Roles({})
        for note in ("2队球员被抢断","2队球员的传球被截获",
                     "2队球员拦截失败","2队球员试图抢断",
                     "2队球员拦截1队球员传球",""):
            self.assertIsNone(defense_role(atom("x",10,note,"Defensive_action"),roles))
        self.assertIsNone(defense_role(atom("x",10,"2队球员抢断成功","Defensive_action",
                                          {"Defender":["1队球员"]}),roles))
        self.assertEqual(defense_role(atom("x",10,"2队球员拦截1队球员传球获得球权",
                                           "Defensive_action"),roles)["actor"],"team_2")

    def test_unresolved_adjacent_goal_does_not_expand_across_it(self):
        e,g,local=inputs()
        c=discover(e,g,local)["candidates"][0]
        prev=g["goal_bindings"]["bindings"].pop(0)
        g["goal_bindings"]["unresolved"].append(prev)
        b=phase_bounds(c["core"],g,e["duration_sec"])
        self.assertIsNone(b["before_start_sec"])
        self.assertEqual(b["previous_boundary"],"unresolved")
        d=discover(e,g,local)["candidates"][0]
        self.assertTrue(all(x["region"]=="after_core" for x in d["context_pool"]))

    def test_no_local_core_means_no_story(self):
        e,g,local=inputs(); local["candidates"]=[]
        self.assertEqual(discover(e,g,local)["candidates"],[])

    def test_tampered_source_rejected(self):
        e,g,local=inputs()
        g["atoms"][0]["window"]=[0,1]
        with self.assertRaises(ValueError):
            discover(e,g,local)


if __name__=="__main__":
    unittest.main()
