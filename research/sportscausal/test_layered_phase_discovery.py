import unittest
from copy import deepcopy

from layered_phase_discovery import discover, physical_beats


def make(rows):
    atoms, episodes = {}, []
    for eid, t, actor, predicate, *rest in rows:
        w = rest[0] if rest else [t-1, t+1]
        phase = rest[1] if len(rest) > 1 else "LIVE"
        atoms[eid] = {"event_id": eid, "t": t, "window": w,
                      "type": "Goal" if predicate == "scoring_outcome" else "Shot",
                      "broadcast_phase": phase}
        episodes.append({"episode_id": "episode:"+eid, "event_ids": [eid],
                         "core_event_ids": [eid], "media_windows": [w],
                         "window": w, "anchor_t": t, "predicate": predicate,
                         "actor": actor,
                         "actor_role": "score_beneficiary" if predicate == "scoring_outcome"
                                       else "attacking_team",
                         "component_id": eid, "goal_roles": []})
    e = {"video_id": "synthetic", "input_tier": "RAW_EVENTS_ONLY",
         "duration_sec": 1000, "atoms": atoms}
    b = {"video_id": "synthetic", "input_tier": "RAW_EVENTS_ONLY", "episodes": episodes}
    return e,b


A = "team_1"
B = "team_2"
T = "attacking_threat"
S = "attacking_attempt"
G = "scoring_outcome"


def interrupted_rows():
    return [("a0",10,A,S,[9,13]), ("a0goal",12,A,T,[9,13]),
            ("a1",20,A,S), ("a2",30,A,T), ("outcome",35,B,G),
            ("b0",40,B,T), ("counter",50,A,S),
            ("b1",60,B,S), ("b2",70,B,S)]


class LayeredPhaseTests(unittest.TestCase):
    def test_layered_evidence_and_counterepisode_retained(self):
        e,b = make(interrupted_rows())
        old = deepcopy((e,b))
        d = discover(e,b)
        self.assertEqual(len(d["candidates"]),1)
        c = d["candidates"][0]
        self.assertEqual(c["subjects"],[A,B])
        self.assertEqual([p["n_independent_beats"] for p in c["phases"]],[3,3])
        self.assertEqual([p["n_strict_threat_beats"] for p in c["phases"]],[2,1])
        self.assertEqual(c["switch_search_interval"],[31,39])
        self.assertEqual(c["counter_evidence"][0]["event_ids"],["counter"])
        self.assertIn("counter",c["unselected_context_event_ids"])
        self.assertEqual(c["transition_event_ids"],["outcome"])
        self.assertEqual(c["transition_score_context"][0]["score_beneficiary"],B)
        self.assertFalse(c["transition_score_context"][0]["attacking_actor_inferred"])
        self.assertFalse(c["strict_threat_metric_eligible"])
        self.assertFalse(c["first_live_verified"])
        self.assertEqual(d["http_calls"],0)
        self.assertEqual((e,b),old)

    def test_same_physical_window_cannot_supply_two_beats(self):
        e,b = make([("a",10,A,T,[9,13]),("a2",12,A,S,[9,13]),
                    ("b",20,B,T),("b2",30,B,S)])
        d = discover(e,b)
        self.assertEqual(len(d["physical_beats"]),3)
        self.assertEqual(d["candidates"],[])

    def test_strict_counterthreat_not_absorbed(self):
        rows = [tuple([r[0],r[1],r[2],T]) if r[0]=="counter" else r
                for r in interrupted_rows()]
        d = discover(*make(rows))
        self.assertEqual(d["candidates"],[])
        self.assertEqual([r["actor"] for r in d["phase_runs"][0]],[A,B,A,B])

    def test_scoring_context_does_not_count_as_attack(self):
        d = discover(*make([("a",10,A,T),("a2",20,A,T),
                            ("goal",30,B,G),("b",40,B,T)]))
        self.assertEqual(d["candidates"],[])
        self.assertEqual(len(d["physical_beats"]),3)

    def test_score_context_blocks_absorbing_counter(self):
        d = discover(*make(interrupted_rows()+[("countergoal",50,A,G)]))
        self.assertEqual(d["candidates"],[])

    def test_attempt_only_phase_is_diagnostic(self):
        d = discover(*make([("a",10,A,T),("a2",20,A,S),
                            ("b",30,B,S),("b2",40,B,S)]))
        self.assertEqual(d["candidates"],[])
        self.assertEqual(len(d["attempt_only_diagnostics"]),1)

    def test_strict_two_phase_still_supported(self):
        d = discover(*make([("a",10,A,T),("a2",20,A,T),
                            ("b",30,B,T),("b2",40,B,T)]))
        self.assertEqual(len(d["candidates"]),1)
        self.assertTrue(d["candidates"][0]["strict_threat_metric_eligible"])

    def test_cross_actor_overlap_is_barrier(self):
        d = discover(*make([("a",10,A,T),("a2",20,A,T),
                            ("x",30,A,S,[29,33]),("y",32,B,T,[31,35]),
                            ("b",40,B,T),("b2",50,B,T)]))
        self.assertEqual(d["candidates"],[])
        self.assertEqual(len(d["ambiguous_beat_ids"]),1)

    def test_nonlive_or_forged_windows_fail_closed(self):
        e,b = make([("a",10,A,T,[9,11],"REPLAY")])
        with self.assertRaises(ValueError):
            physical_beats(e,b)
        e,b = make([("a",10,A,T)])
        b["episodes"][0]["media_windows"] = [[0,20]]
        with self.assertRaises(ValueError):
            physical_beats(e,b)

    def test_source_tier_mismatch_rejected(self):
        e,b = make([("a",10,A,T)])
        b["input_tier"] = "HUMAN_ATOM_ENRICHED_DEV"
        with self.assertRaises(ValueError):
            discover(e,b)


if __name__ == "__main__":
    unittest.main()
