"""Long equalization anchors from score transitions and independent pursuit evidence.

No match-specific times, reference chains, new recognition, or inferred clips.
A cancelled goal may explain a setback, never a successful score transition.
"""
import argparse
from copy import deepcopy
from pathlib import Path

from goal_role_semantics import is_goal, cancelled_goal
from layered_phase_discovery import physical_beats
from r2bc_patterns import validate_sources
from score_state_patterns import _score
from state_story_patterns import state_candidates
from story_graph_compiler import compile_story
from story_materializer import materialize, windows_for
from template_graph import check, read, write

POLICY = "equalization_pursuit_anchors"
SUPPORT_TYPES = {"Shot", "Pass", "Assist", "Save", "Defensive_action",
                 "Dribble_past", "Corner_kick", "Free_kick", "Win_an_aerial_duel",
                 "Foul_Being_fouled", "Referees_decision", "VAR_decision"}


def _ids(e, ids):
    return sorted(set(ids), key=lambda i: (e["atoms"][i]["t"], i))


def _ws(e, ids):
    return [x["window"] for x in windows_for(e, ids)]


def _native(a):
    return a.get("broadcast_phase") == "LIVE" and not a.get("enrichment_provenance")


def _overlap(a, b):
    return any(x < v and u < y for x, y in a for u, v in b)


def _prior_support(e, a):
    # Same native annotated footage, not a claim of action continuity.
    return [x["event_id"] for x in e["atoms"].values()
            if _native(x) and x["window"] == a["window"] and x["t"] <= a["t"]
            and x["type"] in SUPPORT_TYPES and x.get("notes")]


def _groups(e, by, bundle, subject, lo, hi, used):
    rows = []
    def add(ids, kind, anchor, episode_ids=(), cancelled_ids=()):
        ids = _ids(e, ids)
        ws = _ws(e, ids)
        if (len(ws) != 1 or ws[0][0] < lo or ws[0][1] > hi
                or set(ids) & used):
            return
        if any(is_goal(e["atoms"][i]) and not cancelled_goal(e["atoms"][i]) for i in ids):
            return
        rows.append({"event_ids": ids, "media_windows": ws, "kind": kind,
                     "anchor_t": anchor, "source_episode_ids": list(episode_ids),
                     "cancelled_goal_ids": list(cancelled_ids)})

    for b in physical_beats(e, bundle):
        if (b["actor"] == subject and not b.get("order_ambiguous")
                and not any(cancelled_goal(e["atoms"][i]) for i in b["event_ids"])):
            add(b["event_ids"], b["grade"], b["anchor_t"],
                [x["episode_id"] for x in b["source_episodes"]])
    for a in e["atoms"].values():
        if not (_native(a) and is_goal(a) and cancelled_goal(a)
                and lo <= a["window"][0] < a["window"][1] <= hi):
            continue
        role = by[a["event_id"]].get("goal_roles") or {}
        if role.get("goal_kind") != "cancelled" or role.get("score_binding") is not None:
            continue
        # The cancelled goal deliberately has no executor/beneficiary in R2.
        # Establish pursuit-side attribution from a positive, independently
        # role-bound Shot in the same cancelled-action annotation window.
        shots = [x for x in e["atoms"].values()
                 if _native(x) and x["type"] == "Shot" and x["window"] == a["window"]
                 and x["t"] <= a["t"] and cancelled_goal(x)]
        if not shots:
            continue
        def actor(x):
            r = by[x["event_id"]].get("shooter") or {}
            return r.get("team") if r.get("team_status") == "EXPLICIT" else None
        if any(actor(x) != subject for x in shots):
            continue
        ids = [a["event_id"]] + [x["event_id"] for x in shots] + _prior_support(e, a)
        add(ids, "cancelled_attempt", a["t"], cancelled_ids=[a["event_id"]])
    # Merge only true overlapping source windows. Never bridge an elapsed
    # interval into a new clip; an attack/save pair is a single physical beat.
    groups = []
    for row in sorted(rows, key=lambda r: (r["media_windows"][0], r["anchor_t"], r["kind"])):
        hits = [g for g in groups if any(_overlap(row["media_windows"], p["media_windows"])
                or set(row["event_ids"]) & set(p["event_ids"]) for p in g)]
        groups = [g for g in groups if g not in hits]
        groups.append([p for g in hits for p in g] + [row])
    out = []
    for g in groups:
        ids = _ids(e, [i for p in g for i in p["event_ids"]])
        ws = _ws(e, ids)
        if len(ws) != 1:
            continue
        cancelled = _ids(e, [i for p in g for i in p["cancelled_goal_ids"]])
        out.append({"event_ids": ids, "media_windows": ws,
                    "kinds": sorted({p["kind"] for p in g}),
                    "anchor_t": max(p["anchor_t"] for p in g),
                    "cancelled_goal_ids": cancelled,
                    "source_episode_ids": sorted({i for p in g for i in p["source_episode_ids"]}),
                    "perspectives": g})
    return sorted(out, key=lambda g: (g["media_windows"][0], g["event_ids"]))


def _select(groups):
    chosen = {}
    ordinary = [g for g in groups if not g["cancelled_goal_ids"]]
    strict = [g for g in ordinary if "strict_threat" in g["kinds"]]
    cancelled = [g for g in groups if g["cancelled_goal_ids"]]
    for label, items in (("pursuit_threat" if strict else "pursuit_attempt",
                          strict or ordinary), ("cancelled_setback", cancelled)):
        if items:
            for suffix, g in (("first", items[0]), ("last", items[-1])):
                chosen.setdefault(g["group_id"], []).append(label+"_"+suffix)
    return chosen


def build(result, evidence, graph, bundle, score, candidate_id):
    by = validate_sources(evidence, graph, bundle, score)
    check(result["video_id"] == evidence["video_id"]
          and result["input_tier"] == evidence["input_tier"]
          and result["template"]["template_id"] == "equalization", "equalization source mismatch")
    check(result["candidates"] == state_candidates(result["template"], score, bundle),
          "frozen equalization candidate mismatch")
    matches = [c for c in result["candidates"] if c["candidate_id"] == candidate_id]
    check(len(matches) == 1, "unique equalization candidate required")
    c = deepcopy(matches[0])
    subject = c["subjects"][0]
    base = {"schema": "sportscausal_equalization_long_v1", "video_id": evidence["video_id"],
            "input_tier": evidence["input_tier"], "candidate_id": candidate_id,
            "subjects": c["subjects"], "http_calls": 0, "first_live_verified": False,
            "quality_verified": False, "release_authorized": False}
    def blocked(reason, **extra):
        return {**base, "status": "NOT_READY", "reason": reason, **extra}, None
    if c.get("unlocalized_state_indices"):
        return blocked("unlocalized_required_score_action")
    nodes = deepcopy(c["nodes"])
    check(len(nodes) >= 2 and all(n["state_sign"] == -1 for n in nodes[:-1])
          and nodes[-1]["state_sign"] == 0, "invalid pursuit score signature")
    score_ids = set()
    for n in nodes:
        roles = n.get("goal_roles", [])
        if len(roles) != 1 or not roles[0].get("score_binding") or roles[0].get("role_conflict"):
            return blocked("missing_or_conflicting_score_binding")
        b = roles[0]["score_binding"]
        eid = b["event_id"]
        a = evidence["atoms"][eid]
        check(eid in n["event_ids"] and is_goal(a) and not cancelled_goal(a)
              and a["t"] == b["action_t_sec"] and a["window"] == b["media_window"]
              and n["media_windows"] == _ws(evidence, n["event_ids"]),
              "invalid bound goal window")
        check(eid not in score_ids, "reused valid goal")
        score_ids.add(eid)
        n["event_ids"] = _ids(evidence, n["event_ids"] + _prior_support(evidence, a))
        n["media_windows"] = _ws(evidence, n["event_ids"])
        if len(n["media_windows"]) != 1 or n["media_windows"][0] != a["window"]:
            return blocked("nonlocal_score_anchor")
        n["catchup_long_score"] = True
    lower, upper = nodes[0]["media_windows"][0][0], nodes[-1]["media_windows"][0][1]
    if any(is_goal(a) and not cancelled_goal(a) and lower <= a["t"] <= upper
           and a["event_id"] not in score_ids for a in evidence["atoms"].values()):
        return blocked("unbound_valid_goal_in_pursuit_scope")
    used = {i for n in nodes for i in n["event_ids"]}
    groups, selection, added = [], {}, []
    for left, right in zip(nodes, nodes[1:]):
        lo, hi = left["media_windows"][-1][1], right["media_windows"][0][0]
        check(lo <= hi, "overlapping score anchors")
        gs = _groups(evidence, by, bundle, subject, lo, hi, used)
        for g in gs:
            g["group_id"] = "pursuit:" + str(len(groups)+1)
            g["score_gap"] = [left["node_id"], right["node_id"]]
            groups.append(g)
        sel = _select(gs)
        selection.update(sel)
        for g in gs:
            gid = g["group_id"]
            if gid not in sel:
                continue
            predicate = ("pursuit_cancelled_attempt" if g["cancelled_goal_ids"] else
                         "pursuit_scoring_threat" if "strict_threat" in g["kinds"] else
                         "pursuit_attacking_attempt")
            added.append({"node_id": gid, "kind": "equalization_pursuit",
                          "actor": subject, "actor_role": "attacking_team",
                          "predicate": predicate, "event_ids": g["event_ids"],
                          "media_windows": g["media_windows"], "anchor_t": g["anchor_t"],
                          "cancelled_goal_context_ids": g["cancelled_goal_ids"],
                          "source_episode_ids": g["source_episode_ids"],
                          "selection_reason": sel[gid], "causal_verified": False})
    if not added:
        return blocked("insufficient_independent_pursuit_evidence", pursuit_groups=groups)
    nodes += added
    nodes.sort(key=lambda n: (n["media_windows"][0][0], n["node_id"]))
    check(all(a["media_windows"][-1][1] <= b["media_windows"][0][0]
              for a, b in zip(nodes, nodes[1:])), "overlapping pursuit anchors")
    used = {i for n in nodes for i in n["event_ids"]}
    gaps = [{"from": a["node_id"], "to": b["node_id"],
             "certain_interior": [a["media_windows"][-1][1], b["media_windows"][0][0]],
             "context_candidates": []} for a, b in zip(nodes, nodes[1:])]
    optional = []
    for eid in _ids(evidence, [i for i, a in evidence["atoms"].items()
                               if i not in used and lower <= a["t"] <= upper]):
        ws = _ws(evidence, [eid])
        row = {"event_ids": [eid], "media_windows": ws, "predicate": "source_event_context"}
        gap = next((x for x in gaps if x["certain_interior"][0] <= ws[0][0]
                    < ws[-1][1] <= x["certain_interior"][1]), None)
        if gap:
            gap["context_candidates"].append(row)
        else:
            optional.append({**row, "context_role": "unselected_source_context",
                             "from": None, "to": None})
    tasks = {x["task_id"]: deepcopy(x) for x in bundle["observation_tasks"]}
    tid = "observe:equalization_long:" + candidate_id
    check(tid not in tasks and len(tasks) == len(bundle["observation_tasks"]), "duplicate task")
    cancelled = _ids(evidence, [i for n in added for i in n["cancelled_goal_context_ids"]])
    # Long native annotation windows are not proof that every frame is live.
    # Preserve source boundaries and require visual review, never auto-trim.
    review = [{"node_id": n["node_id"], "window": n["media_windows"][0],
               "duration_sec": n["media_windows"][0][1]-n["media_windows"][0][0],
               "reason": "inspect complete cancelled attempt and replay boundaries"}
              for n in added if n["cancelled_goal_context_ids"]]
    tasks[tid] = {"task_id": tid, "video_id": evidence["video_id"],
                  "candidate_id": candidate_id+":long", "task_type": "equalization_verification",
                  "event_ids": _ids(evidence, used), "media_windows": [],
                  "search_interval": [lower, upper], "resolved": False, "preview_only": True,
                  "questions": ["verify actual scoring actions and pursuit-side attack",
                                "verify cancellation separately from successful scoring",
                                "inspect annotated windows for first-live footage and excess material",
                                "do not infer causal influence from chronological order"]}
    cc = {**c, "candidate_id": candidate_id+":long", "nodes": nodes,
          "edges": [{"from": a["node_id"], "to": b["node_id"],
                     "relation": "observed_equalization_story_order", "causal_verified": False}
                    for a, b in zip(nodes, nodes[1:])],
          "interval_context": gaps, "post_last_anchor_context_candidates": [],
          "terminal_basis": "localized_equalizer_not_full_time",
          "pursuit_groups": groups, "cancelled_goal_context_ids": cancelled,
          "observation_task_ids": [tid]}
    g = compile_story(result, cc, "state_transition", tasks)
    g["context_candidates"].extend(optional)
    g["diagnostics"].append({"kind": "equalizer_is_story_endpoint_not_match_outcome"})
    g["diagnostics"].extend({"kind": "cancelled_attempt_visual_review_required", **r} for r in review)
    g.update(composition_policy=POLICY, draft_policy="pursuit_anchor_first_not_narrative_complete",
             agent_seed={"file": "initial_edl.json", "status": "anchor_preview",
                         "first_live_verified": False, "release_authorized": False},
             legacy_seed={"status": "not_applicable"})
    out = materialize(g, evidence, tasks)
    out["legacy_seed"] = g["legacy_seed"]
    report = {**base, "status": "ANCHOR_PREVIEW_READY", "pursuit_groups": groups,
              "selected_groups": selection, "selected_event_ids": _ids(evidence, used),
              "cancelled_goal_context_ids": cancelled, "visual_review_required": review,
              "n_segments": len(out["initial_edl"]),
              "duration_sec": out["story_diagnostics"]["duration_sec"]}
    out["selection_report"] = report
    return report, out


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for k in ("result", "evidence", "graph", "episodes", "score", "candidate-id", "out-dir"):
        p.add_argument("--"+k, required=True)
    a = p.parse_args()
    report, b = build(read(a.result), read(a.evidence), read(a.graph), read(a.episodes),
                      read(a.score), a.candidate_id)
    out = Path(a.out_dir)
    out.mkdir(parents=True, exist_ok=False)
    write(out/"selection_report.json", report)
    if b:
        for name in ("story_graph", "materials", "initial_edl", "context_pool",
                     "observation_tasks", "story_diagnostics"):
            write(out/(name+".json"), b[name])
        write(out/"legacy_seed_metadata.json", b["legacy_seed"])


if __name__ == "__main__":
    main()
