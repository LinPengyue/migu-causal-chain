"""Isolated R2 long phase discovery over frozen R2a.4 attack episodes.

Strict threats and attempts are distinct evidence grades. Physical overlap
is deduplicated; a single intervening attempt may be retained as an explicit
counterepisode, not erased. No score-derived attacking actor, no FanEdit
reference, no possession/dominance or first-live certification.
"""
import argparse
from copy import deepcopy
from pathlib import Path
from template_graph import check, read, write
from story_materializer import windows_for

PREDICATES = {"attacking_threat", "attacking_attempt"}
SIDES = {"team_1", "team_2"}


def _overlap(a, b):
    return any(x < v and y > u for x, y in a for u, v in b)


def _windows(evidence, ids):
    return [x["window"] for x in windows_for(evidence, ids)]


def _ordered_ids(evidence, ids):
    return sorted(set(ids), key=lambda eid: (evidence["atoms"][eid]["t"], eid))


def physical_beats(evidence, bundle):
    check(bundle["video_id"] == evidence["video_id"] and
          bundle["input_tier"] == evidence["input_tier"], "source mismatch")
    eps = sorted([deepcopy(e) for e in bundle["episodes"]
                  if e["predicate"] in PREDICATES and
                  e["actor_role"] == "attacking_team" and e["actor"] in SIDES],
                 key=lambda e: (e["anchor_t"], e["episode_id"]))
    check(len({e["episode_id"] for e in eps}) == len(eps), "duplicate episode id")
    groups = []
    for ep in eps:
        check(bool(ep["event_ids"]) and
              ep["media_windows"] == _windows(evidence, ep["event_ids"]),
              "invalid attack source")
        # Transitive grouping by actual shared footage or source component.
        # Cross-side overlap is represented as an ambiguity barrier.
        hits = [g for g in groups if any(
            _overlap(e["media_windows"], ep["media_windows"]) or
            bool(set(e["event_ids"]) & set(ep["event_ids"])) or
            (e.get("component_id") and e.get("component_id") == ep.get("component_id"))
            for e in g)]
        members = [e for g in hits for e in g] + [ep]
        groups = [g for g in groups if g not in hits]
        groups.append(members)
    beats = []
    for group in groups:
        group.sort(key=lambda e: (e["anchor_t"], e["episode_id"]))
        ids = _ordered_ids(evidence, [eid for e in group for eid in e["event_ids"]])
        ws = _windows(evidence, ids)
        actors = sorted({e["actor"] for e in group})
        strict = any(e["predicate"] == "attacking_threat" for e in group)
        beats.append({"actor": actors[0] if len(actors) == 1 else None,
                      "actors": actors, "event_ids": ids, "media_windows": ws,
                      "span": [ws[0][0], ws[-1][1]],
                      "anchor_t": group[0]["anchor_t"],
                      "grade": "strict_threat" if strict else "attempt_only",
                      "source_episodes": group,
                      "first_live_verified": False})
    beats.sort(key=lambda b: (b["span"][0], b["anchor_t"], b["event_ids"]))
    for i, b in enumerate(beats, 1):
        b["beat_id"] = "phase_beat:" + str(i)
    # Disjoint multi-window episode envelopes may interleave. Do not order
    # opposite sides across these uncertain envelopes.
    for i, a in enumerate(beats):
        for b in beats[i+1:]:
            if b["span"][0] >= a["span"][1]:
                break
            if a["actor"] != b["actor"]:
                a["order_ambiguous"] = b["order_ambiguous"] = True
    return beats


def _runs(beats):
    blocks, runs = [], []
    for b in beats:
        if b["actor"] is None or b.get("order_ambiguous"):
            if runs:
                blocks.append(runs)
            runs = []
            continue
        if not runs or runs[-1]["actor"] != b["actor"]:
            runs.append({"actor": b["actor"], "beats": [], "counter_beats": []})
        runs[-1]["beats"].append(b)
    if runs:
        blocks.append(runs)
    return blocks


def _has_strict(run):
    return any(b["grade"] == "strict_threat" for b in run["beats"])


def _score_overlaps(beat, outcomes):
    return any(_overlap(beat["media_windows"], e["media_windows"])
               for e in outcomes)


def _bridge_isolated_attempts(runs, outcomes):
    # Single nonrecursive pass. An observed strict threat or scoring action
    # is never treated as an isolated weak interruption. Require three
    # independent same-side beats across the two flanks, not merely 1+1.
    out, i = [], 0
    while i < len(runs):
        if i + 2 < len(runs):
            a, b, c = runs[i:i+3]
            if (a["actor"] == c["actor"] != b["actor"] and
                len(b["beats"]) == 1 and not _has_strict(b) and
                len(a["beats"]) + len(c["beats"]) >= 3 and
                (_has_strict(a) or _has_strict(c)) and
                not _score_overlaps(b["beats"][0], outcomes)):
                out.append({"actor": a["actor"], "beats": a["beats"] + c["beats"],
                            "counter_beats": b["beats"]})
                i += 3
                continue
        out.append(runs[i])
        i += 1
    return out


def _phase(run):
    beats = run["beats"]
    return {"actor": run["actor"], "beat_ids": [b["beat_id"] for b in beats],
            "n_independent_beats": len(beats),
            "n_strict_threat_beats": sum(b["grade"] == "strict_threat" for b in beats),
            "n_attempt_only_beats": sum(b["grade"] == "attempt_only" for b in beats),
            "observed_interval": [beats[0]["span"][0], beats[-1]["span"][1]],
            "counter_beat_ids": [b["beat_id"] for b in run["counter_beats"]]}


def discover(evidence, bundle):
    beats = physical_beats(evidence, bundle)
    outcomes = [deepcopy(e) for e in bundle["episodes"] if
                e["predicate"] == "scoring_outcome"]
    for e in outcomes:
        check(e["media_windows"] == _windows(evidence, e["event_ids"]),
              "invalid score context source")
    blocks = _runs(beats)
    grouped = [_bridge_isolated_attempts(runs, outcomes) for runs in blocks]
    candidates, weak = [], []
    for runs in grouped:
        for a, b in zip(runs, runs[1:]):
            if a["actor"] == b["actor"] or min(len(a["beats"]), len(b["beats"])) < 2:
                continue
            left, right = a["beats"][-1]["span"][1], b["beats"][0]["span"][0]
            if left > right:
                continue
            lo, hi = a["beats"][0]["span"][0], b["beats"][-1]["span"][1]
            used = {eid for r in (a, b) for beat in r["beats"] for eid in beat["event_ids"]}
            context = [eid for eid, atom in evidence["atoms"].items()
                       if atom["broadcast_phase"] == "LIVE" and lo <= atom["t"] <= hi
                       and eid not in used]
            score_context = [{"episode_id": e["episode_id"],
                              "event_ids": e["event_ids"],
                              "score_beneficiary": e["actor"],
                              "anchor_t": e["anchor_t"],
                              "media_windows": e["media_windows"],
                              "goal_roles": e.get("goal_roles", []),
                              "attacking_actor_inferred": False}
                             for e in outcomes if left <= e["anchor_t"] <= right]
            eligible = _has_strict(a) and _has_strict(b)
            candidate = {"subjects": [a["actor"], b["actor"]],
                         "phases": [_phase(a), _phase(b)],
                         "switch_search_interval": [left, right],
                         "story_span": [lo, hi],
                         "transition_score_context": score_context,
                         "transition_event_ids": _ordered_ids(evidence, [
                             eid for eid in context if left <= evidence["atoms"][eid]["t"] <= right]),
                         "unselected_context_event_ids": _ordered_ids(evidence, context),
                         "counter_evidence": [deepcopy(q) for r in (a, b)
                                              for q in r["counter_beats"]],
                         "evidence_policy": "at_least_two_physical_beats_and_one_strict_per_phase",
                         "strict_threat_metric_eligible": all(
                             q["grade"] == "strict_threat" for r in (a, b) for q in r["beats"])
                             and not a["counter_beats"] and not b["counter_beats"],
                         "phase_semantics": "observed_attack_evidence_shift_not_dominance",
                         "causal_verified": False, "first_live_verified": False,
                         "quality_verified": False, "release_authorized": False}
            target = candidates if eligible else weak
            candidate["candidate_id"] = ("threat_phase_change:layered:" if eligible
                                         else "attempt_shift:diagnostic:") + str(len(target)+1)
            target.append(candidate)
    return {"schema": "sportscausal_layered_phase_discovery_v1",
            "video_id": evidence["video_id"], "input_tier": evidence["input_tier"],
            "status": "PHASE_HYPOTHESES_READY" if candidates else "NO_SUPPORTED_PHASE_HYPOTHESIS",
            "physical_beats": beats, "raw_runs": [[_phase(r) for r in x] for x in blocks],
            "phase_runs": [[_phase(r) for r in x] for x in grouped],
            "candidates": candidates, "attempt_only_diagnostics": weak,
            "ambiguous_beat_ids": [b["beat_id"] for b in beats
                                   if b["actor"] is None or b.get("order_ambiguous")],
            "http_calls": 0, "first_live_verified": False,
            "quality_verified": False, "release_authorized": False}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--evidence", required=True)
    p.add_argument("--episodes", required=True)
    p.add_argument("--out", required=True)
    a = p.parse_args()
    out = Path(a.out)
    check(not out.exists(), "refuse to overwrite output")
    out.parent.mkdir(parents=True, exist_ok=True)
    write(out, discover(read(a.evidence), read(a.episodes)))


if __name__ == "__main__":
    main()
