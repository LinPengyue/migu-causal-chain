import unittest
from copy import deepcopy
from test_v3r_general import atom,evidence
from test_causal_episodes import chain
from test_r2a4_roles import graph
from test_r2bc_patterns import score,t
from relation_story_patterns import relation_candidates
from relation_narrative_discovery import discover


def fixture():
    e=evidence(
        atom("a",20,"1队球员发角球","Corner_kick"),
        atom("as",22,"1队球员射门","Shot"),atom("ak",23,"2队守门员扑救","Save"),
        atom("p",75,"1队球员传球","Pass"),
        atom("r1",80,"","Corner_kick"),atom("s1",82,"","Shot"),atom("g1",84,"","Goal"),
        atom("q",475,"2队球员控球","Ball_possession"),
        atom("r2",480,"","Corner_kick"),atom("s2",482,"","Shot"),atom("g2",484,"","Goal"),
        atom("after",520,"2队球员射门","Shot"))
    e["input_tier"]="HUMAN_ATOM_ENRICHED_DEV"
    for k in ("r1","r2"): e["atoms"][k]["enrichment_provenance"]="causal_atom_fill"
    chain(e,["a","as","ak"],subtype="quick_restart_set_piece_chain",cid="attempt")
    chain(e,["p","r1","s1","g1"],subtype="corner_coop_goal",cid="one")
    chain(e,["q","r2","s2","g2","after"],subtype="corner_coop_goal",cid="two")
    s=score((100,"1:0"),(500,"1:1"))
    return e,s


def local(e,s):
    g=graph(e,s); spec=t("set_piece_breakthrough")
    return g,{"video_id":e["video_id"],"input_tier":e["input_tier"],
              "template":spec,"candidates":relation_candidates(spec,g,e)}


class LongRelationTests(unittest.TestCase):
    def test_compose_consecutive_cores_preserve_roles_and_context_unselected(self):
        e,s=fixture(); g,r=local(e,s); before=deepcopy((e,g,r))
        self.assertEqual(len(r["candidates"]),2)
        out=discover(e,g,r); c=out["candidates"][0]
        self.assertEqual([x["core_id"] for x in c["cores"]],["set_piece_breakthrough:1","set_piece_breakthrough:2"])
        self.assertEqual(c["subjects"],["team_1","team_2"])
        self.assertTrue(all(x["actor_hypothesis"]["status"]=="CONDITIONAL_UNVERIFIED" for x in c["cores"]))
        attempt=next(x for x in c["context_pool"] if x["kind"]=="recurring_restart_attempt")
        self.assertEqual(attempt["event_ids"],["a","as","ak"])
        self.assertEqual(attempt["region"],"before_first_core")
        self.assertTrue(any(x["event_ids"]==["after"] and x["region"]=="after_last_core" for x in c["context_pool"]))
        self.assertTrue(all(not x["selected"] and not x["causal_verified"] for x in c["context_pool"]))
        self.assertFalse(c["release_authorized"])
        self.assertEqual((e,g,r),before)

    def test_single_core_not_long_story(self):
        e,s=fixture(); g,r=local(e,s); r["candidates"]=r["candidates"][:1]
        self.assertEqual(discover(e,g,r)["candidates"],[])

    def test_intervening_scoring_transition_breaks_composition(self):
        e,s=fixture()
        e["atoms"]["other"]=atom("other",280,"","Goal")
        s=score((100,"1:0"),(300,"2:0"),(500,"2:1"))
        g,r=local(e,s)
        self.assertEqual(len(r["candidates"]),2)
        self.assertEqual(discover(e,g,r)["candidates"],[])

    def test_ambiguous_local_alternative_is_not_arbitrarily_selected(self):
        e,s=fixture(); g,r=local(e,s)
        duplicate=deepcopy(r["candidates"][0]); duplicate["candidate_id"]="other"
        r["candidates"].append(duplicate)
        self.assertEqual(discover(e,g,r)["candidates"],[])

    def test_missing_attempt_member_not_bridged(self):
        e,s=fixture()
        chain(e,["a","missing","as","ak"],state="PARTIAL",available=["a","as","ak"],
              subtype="quick_restart_set_piece_chain",cid="attempt")
        g,r=local(e,s); c=discover(e,g,r)["candidates"][0]
        self.assertFalse(any(x["kind"]=="recurring_restart_attempt" for x in c["context_pool"]))

    def test_opponent_possession_blocks_attempt_path(self):
        e,s=fixture(); e["atoms"]["x"]=atom("x",21,"2队球员控球","Ball_possession")
        g,r=local(e,s); c=discover(e,g,r)["candidates"][0]
        self.assertFalse(any(x["kind"]=="recurring_restart_attempt" for x in c["context_pool"]))

    def test_no_source_mismatch(self):
        e,s=fixture(); g,r=local(e,s); g["atoms"][0]["t"]+=1
        with self.assertRaises(ValueError): discover(e,g,r)


if __name__=="__main__":
    unittest.main()
