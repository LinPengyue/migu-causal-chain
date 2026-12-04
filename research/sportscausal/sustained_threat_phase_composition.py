"""Experimental L7 discovery overlay; does not modify local discovery or R3.
Compose independently evidenced attack runs across an explicit phase boundary.
A weaker run may support a strong run, but never becomes a strict run itself.
No reference, inference, score-derived actor, or continuous-possession claim.
"""
from copy import deepcopy
import argparse
import json
from pathlib import Path

def compose(discovery, score):
    beats = {b["beat_id"]: b for b in discovery["physical_beats"]}
    runs = sorted(discovery["candidates"] + discovery["diagnostics"],
                  key=lambda r: r["observed_interval"])
    boundaries = set(discovery["phase_boundary_event_ids"])
    qualified = {tuple(r["beat_ids"]) for r in discovery["candidates"]}
    mapping = score.get("score_side_mapping", {})
    if score.get("video_id") != discovery["video_id"]:
        raise ValueError("score source identity mismatch")
    candidates, rejected = [], []
    def grade(run):
        ids = run["beat_ids"]
        if len(ids) != len(set(ids)):
            raise ValueError("duplicate beat")
        group = [beats[i] for i in ids]
        if any(b["actor"] != run["subjects"][0] or b.get("order_ambiguous")
               or len(b["media_windows"]) != 1 for b in group):
            raise ValueError("invalid local run")
        return len(group), sum(b["grade"] == "strict_threat" for b in group)
    def supported(r):
        n, strict = grade(r)
        return n >= 2 and strict >= 1 and not r.get("adverse_score_context_ids") and (
            tuple(r["beat_ids"]) in qualified or
            r.get("reason") == "fewer_than_two_independent_strict_threats")
    for i, left in enumerate(runs):
        if not supported(left):
            continue
        actor = left["subjects"][0]
        for j in range(i+1, len(runs)):
            right = runs[j]
            if right["subjects"] != [actor] or not supported(right):
                continue
            gap_runs = runs[i+1:j]
            l_end, r_start = left["observed_interval"][1], right["observed_interval"][0]
            label = {"left": left["beat_ids"], "right": right["beat_ids"]}
            def reject(reason):
                rejected.append({**label, "reason": reason})
            if l_end >= r_start:
                reject("overlapping_runs"); break
            if tuple(left["beat_ids"]) not in qualified and tuple(right["beat_ids"]) not in qualified:
                reject("no_independently_qualified_run"); break
            if any(r["subjects"] == [actor] or grade(r)[0] != 1 or
                   r.get("adverse_score_context_ids") for r in gap_runs) or len(gap_runs) > 1:
                reject("competing_or_unresolved_phase"); break
            chain = [left] + gap_runs + [right]
            links = []
            for a, b in zip(chain, chain[1:]):
                found = [v for v in discovery["barriers"] if v.get("from") == a["beat_ids"][-1]
                         and v.get("to") == b["beat_ids"][0]]
                if len(found) != 1:
                    break
                links.append(found[0])
            if len(links) != len(chain)-1 or any(v.get("adverse_score_episode_ids") for v in links):
                reject("missing_or_adverse_boundary_evidence"); break
            phase_ids = sorted({x for v in links for x in v.get("phase_boundary_event_ids", [])})
            if not phase_ids or not set(phase_ids) <= boundaries:
                reject("no_explicit_phase_boundary"); break
            # Unknown/disjoint physical beats between phases must not disappear.
            known = {bid for r in chain for bid in r["beat_ids"]}
            if any(b["beat_id"] not in known and
                   b["span"][0] < r_start and b["span"][1] > l_end
                   for b in beats.values()):
                reject("unaccounted_intervening_beat"); break
            if set(mapping.values()) != {"team_1", "team_2"} or set(mapping) != {"left", "right"}:
                reject("unverified_score_side_mapping"); break
            path = sorted(score.get("score_path", []), key=lambda x:x["t_sec"])
            start_score = [s for s in path if s["t_sec"] <= l_end]
            if not start_score:
                reject("missing_score_context"); break
            opponent = next(k for k,v in mapping.items() if v != actor)
            idx = 0 if opponent == "left" else 1
            # Confirmation observations are context, never clipping times or actor evidence.
            changes = [s for s in path if l_end < s["t_sec"] <= r_start]
            try:
                vals = [tuple(map(int, s["score"].split(":"))) for s in [start_score[-1]] + changes]
                valid = all(len(v)==2 and min(v)>=0 for v in vals)
                safe = valid and all(a[idx]==b[idx] and all(x<=y for x,y in zip(a,b))
                                     for a,b in zip(vals, vals[1:]))
            except (ValueError, KeyError, IndexError, AttributeError):
                safe = False
            if not safe:
                reject("adverse_or_uncertain_score_transition"); break
            candidates.append({
                "candidate_id": "sustained_multiphase:"+str(len(candidates)+1),
                "subjects": [actor], "phases": deepcopy([left,right]),
                "interruption_runs": deepcopy(gap_runs), "phase_boundary_event_ids": phase_ids,
                "observed_interval": [left["observed_interval"][0],right["observed_interval"][1]],
                "n_independent_beats": grade(left)[0]+grade(right)[0],
                "n_strict_threat_beats": grade(left)[1]+grade(right)[1],
                "relation": "same_actor_attack_resumption_across_observed_boundary",
                "continuous_possession": False, "causal_verified": False,
                "reference_used": False, "first_live_verified": False,
                "quality_verified": False, "release_authorized": False,
            })
            break
    return {"schema":"sustained_multiphase_discovery_v1",
            "video_id":discovery["video_id"],"input_tier":discovery["input_tier"],
            "status":"COMPOSITION_CANDIDATE_READY" if candidates else "NO_SUPPORTED_COMPOSITION",
            "candidates":candidates,"rejections":rejected,"http_calls":0,
            "reference_used":False,"release_authorized":False}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--discovery", type=Path, required=True)
    p.add_argument("--score", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    a=p.parse_args()
    result=compose(json.loads(a.discovery.read_text()),json.loads(a.score.read_text()))
    with a.out.open("x",encoding="utf-8") as f:
        json.dump(result,f,ensure_ascii=False,indent=2)
    print(result["status"],len(result["candidates"]))
if __name__=="__main__":
    main()
