"""Big-win discovery and long anchor preview from frozen source evidence.

Final score margin is a template parameter, not evidence of continuous
dominance. Reuse the existing state matcher for the entire score path.
Human-enriched atoms remain development input; human chain labels and
review observation windows are never used as editing boundaries.
"""
import argparse
from copy import deepcopy
from pathlib import Path

from template_graph import check, read, write
from r2bc_patterns import template, validate_sources
from score_state_patterns import _score
from state_story_patterns import state_candidates
from goal_role_semantics import is_goal, cancelled_goal
from layered_phase_discovery import physical_beats
from r3_lead_preservation_preview import _terminal
from story_graph_compiler import compile_story
from story_materializer import materialize, windows_for

POLICY = "big_win_full_score_development"
SUPPORT = {"Pass", "Assist", "Shot", "Dribble_past", "Defensive_action",
           "Win_an_aerial_duel", "Corner_kick", "Free_kick", "Save"}
MAX_LOCAL_ACTION_GAP_SEC = 5.0
MAX_LOCAL_ACTION_SPAN_SEC = 30.0


def _ids(e, ids):
    return sorted(set(ids), key=lambda i: (e["atoms"][i]["t"], i))


def _ws(e, ids):
    return [x["window"] for x in windows_for(e, ids)]


def _overlap(a, b):
    return any(x < v and u < y for x, y in a for u, v in b)


def discover(e, graph, bundle, score, *, min_margin=3):
    validate_sources(e, graph, bundle, score)
    check(type(min_margin) is int and min_margin >= 2, "invalid final margin threshold")
    path = score["score_path"]
    result = {"schema": "sportscausal_story_anchors_v2", "video_id": e["video_id"],
              "input_tier": e["input_tier"], "operator": "state_transition",
              "template": None, "candidates": [], "minimum_final_margin": min_margin,
              "quality_verified": False, "first_live_verified": False,
              "release_authorized": False}
    if not path or _score(path[0]) != (0, 0):
        return {**result, "reason": "complete_opening_score_required"}
    final = _score(path[-1])
    if abs(final[0]-final[1]) < min_margin:
        return {**result, "reason": "final_margin_below_threshold"}
    side = 0 if final[0] > final[1] else 1
    subject = score["score_side_mapping"][("left", "right")[side]]
    signs = []
    for row in path:
        s = _score(row)
        d = s[side]-s[1-side]
        sign = (d > 0)-(d < 0)
        if not signs or signs[-1] != sign:
            signs.append(sign)
    t = template("big_win", "战局故事链", "大比分完胜",
                 "从开场到终场呈现获胜方建立、扩大或恢复比分优势的真实过程",
                 {"operator":"state_transition", "signs":signs,
                  "terminal_sign":1, "selection":"all"})
    candidates = [c for c in state_candidates(t, score, bundle)
                  if c["subjects"] == [subject] and
                  [n["score_path_index"] for n in c["nodes"]] == list(range(len(path)))]
    check(len(candidates) == 1, "full score path candidate mismatch")
    return {**result, "template":t, "candidates":candidates,
            "final_margin":abs(final[0]-final[1]), "winner":subject}


def _local_support(e, by, n):
    """Source-window support only; do not infer ownership of an action.

    Co-window native actions and nearby preceding enriched action atoms may
    be useful for a draft, not a proven possession chain. Stop at unrelated
    event types, another goal, or a large gap. Preserve physical gaps.
    """
    b = n["goal_roles"][0]["score_binding"]
    a = e["atoms"][b["event_id"]]
    ids = set(n["event_ids"])
    for x in e["atoms"].values():
        if (x["broadcast_phase"] == "LIVE" and x["type"] in SUPPORT
                and x["window"] == a["window"] and x["t"] <= a["t"]):
            ids.add(x["event_id"])
    if a.get("enrichment_provenance"):
        # A derived point action has weak temporal support. Search locally
        # over the atom inventory, never human chain membership or subtype.
        preceding = sorted((x for x in e["atoms"].values() if x["t"] < a["t"]),
                           key=lambda x:(x["t"],x["event_id"]), reverse=True)
        left = min(e["atoms"][i]["window"][0] for i in ids)
        for x in preceding:
            if a["t"]-x["t"] > MAX_LOCAL_ACTION_SPAN_SEC:
                break
            if x["event_id"] in ids:
                continue
            if (x["broadcast_phase"] != "LIVE" or x["type"] not in SUPPORT
                    or x.get("enrichment_provenance") != a.get("enrichment_provenance")
                    or left-x["window"][1] > MAX_LOCAL_ACTION_GAP_SEC):
                break
            # A candidate path must not cross an observed contrary attack.
            roles = by[x["event_id"]]
            attack = roles.get("attacking_team") or {}
            if (attack.get("team_status") == "EXPLICIT"
                    and attack.get("team") != b["score_beneficiary"]):
                break
            ids.add(x["event_id"])
            left = min(left,x["window"][0])
    return _ids(e, ids)


def _context_groups(e, graph, bundle, subject, lo, hi, used):
    """Represent physical attack, defensive response and cancelled attempts.

    Restart execution alone is a weak attacking opportunity, not a shot
    or a verified threat. Choose it only if no stronger attack is available.
    """
    rows = []
    def add(ids, kind, actor, refs=()):
        ids = _ids(e,ids)
        ws = _ws(e,ids)
        if (not ws or len(ws)!=1 or ws[0][0]<lo or ws[0][1]>hi
                or set(ids)&used or any(is_goal(e["atoms"][i])
                    and not cancelled_goal(e["atoms"][i]) for i in ids)):
            return
        if kind!="cancelled_attempt" and any(cancelled_goal(e["atoms"][i]) for i in ids):
            return
        rows.append({"event_ids":ids,"media_windows":ws,"kind":kind,"actor":actor,
                     "source_episode_ids":list(refs)})
    for b in physical_beats(e,bundle):
        if b["actor"] and not b.get("order_ambiguous"):
            add(b["event_ids"],("winner_" if b["actor"]==subject else "opponent_")+b["grade"],
                b["actor"],[p["episode_id"] for p in b["source_episodes"]])
    for ep in bundle["episodes"]:
        if ep["predicate"]=="goalkeeper_rescue" and ep["actor"]==subject:
            add(ep["event_ids"],"winner_defensive_response",subject,[ep["episode_id"]])
    for a in graph["atoms"]:
        src=e["atoms"][a["event_id"]]
        if (src.get("type") in {"Corner_kick","Free_kick"}
                and not src.get("enrichment_provenance")
                and (a.get("predicates",{}).get("set_piece_execution") or {}).get("actor")==subject):
            add([a["event_id"]],"winner_restart_opportunity",subject)
        if is_goal(src) and cancelled_goal(src):
            roles=a.get("goal_roles") or {}
            if roles.get("goal_kind")!="cancelled" or roles.get("score_binding") is not None:
                continue
            # Cancellation may be source-observed even when the actor is
            # unknown. Do not assume which team scored the invalid goal.
            ids=[a["event_id"]]+[x["event_id"] for x in e["atoms"].values()
                if x["event_id"]!=a["event_id"] and x["type"] in SUPPORT
                and x["window"]==src["window"] and x["t"]<=src["t"]]
            add(ids,"cancelled_attempt",None)
    groups=[]
    for r in sorted(rows,key=lambda x:(x["media_windows"][0],x["kind"],x["event_ids"])):
        hits=[g for g in groups if any(_overlap(r["media_windows"],p["media_windows"])
              or set(r["event_ids"])&set(p["event_ids"]) for p in g)]
        groups=[g for g in groups if g not in hits]
        groups.append([p for g in hits for p in g]+[r])
    out=[]
    for g in groups:
        ids=_ids(e,[i for p in g for i in p["event_ids"]])
        ws=_ws(e,ids)
        if len(ws)!=1:
            continue
        out.append({"event_ids":ids,"media_windows":ws,
                    "kinds":sorted({p["kind"] for p in g}),"perspectives":g,
                    "anchor_t":max(e["atoms"][i]["t"] for i in ids),
                    "source_episode_ids":sorted({i for p in g for i in p["source_episode_ids"]})})
    return sorted(out,key=lambda g:(g["media_windows"][0],g["event_ids"]))


def _select(groups):
    """At most one representative per evidence function per score interval."""
    chosen={}
    preferences=[
        ("winner_attack",("winner_strict_threat","winner_attempt_only","winner_restart_opportunity")),
        ("opponent_attack",("opponent_strict_threat","opponent_attempt_only")),
        ("winner_defense",("winner_defensive_response",)),
        ("cancelled_attempt",("cancelled_attempt",))]
    for label,kinds in preferences:
        for kind in kinds:
            options=[g for g in groups if kind in g["kinds"]]
            if options:
                # Last observed representative toward the next score anchor.
                g=options[-1]
                chosen.setdefault(g["group_id"],[]).append(label)
                break
    return chosen


def build(result,e,graph,bundle,score,candidate_id):
    by=validate_sources(e,graph,bundle,score)
    check(result==discover(e,graph,bundle,score,min_margin=result["minimum_final_margin"]),
          "frozen big-win candidate mismatch")
    cc=[c for c in result["candidates"] if c["candidate_id"]==candidate_id]
    check(len(cc)==1,"unique big-win candidate required")
    c=deepcopy(cc[0])
    subject=c["subjects"][0]
    base={"schema":"sportscausal_big_win_long_v1","video_id":e["video_id"],
          "input_tier":e["input_tier"],"candidate_id":candidate_id,
          "subjects":c["subjects"],"minimum_final_margin":result["minimum_final_margin"],
          "final_margin":result["final_margin"],"http_calls":0,
          "first_live_verified":False,"quality_verified":False,"release_authorized":False}
    def blocked(reason,**extra):
        return {**base,"status":"NOT_READY","reason":reason,**extra},None
    if c["unlocalized_state_indices"]:
        return blocked("unlocalized_required_score_action")
    score_nodes=[n for n in c["nodes"] if n["event_ids"]]
    if len(score_nodes)!=len(score["score_path"])-1:
        return blocked("incomplete_score_path")
    if any(len(n.get("goal_roles",[]))!=1 or
           not n["goal_roles"][0].get("score_binding") or
           n["goal_roles"][0].get("role_conflict") for n in score_nodes):
        return blocked("missing_or_conflicting_score_binding")
    terminal,reason=_terminal(e,c,score,max_gap=180.)
    if terminal is None:
        return blocked(reason)
    valid_ids=set()
    support_reports=[]
    for n in score_nodes:
        b=n["goal_roles"][0]["score_binding"]
        eid=b["event_id"]
        a=e["atoms"][eid]
        check(eid in n["event_ids"] and is_goal(a) and not cancelled_goal(a)
              and a["t"]==b["action_t_sec"] and a["window"]==b["media_window"]
              and n["media_windows"]==_ws(e,n["event_ids"]) and eid not in valid_ids,
              "invalid score anchor")
        valid_ids.add(eid)
        n["event_ids"]=_local_support(e,by,n)
        n["media_windows"]=_ws(e,n["event_ids"])
        n["big_win_score"]=True
        support_reports.append({"goal_event_id":eid,"score_path_index":n["score_path_index"],
            "event_ids":n["event_ids"],"media_windows":n["media_windows"],
            "unselected_gaps":[[x[1],y[0]] for x,y in zip(n["media_windows"],n["media_windows"][1:])],
            "goal_window_sec":a["window"][1]-a["window"][0],
            "enriched_point_action":bool(a.get("enrichment_provenance")),
            "goal_action_completeness_verified":False})
    opening=c["nodes"][0]["action_time_interval"][0]
    # Unlike the old lead-only terminal gate, also account for enriched
    # valid-looking goals. An unbound Goal is not silently dropped.
    unknown=[a["event_id"] for a in e["atoms"].values()
             if a["broadcast_phase"]=="LIVE" and a["t"]>=opening and is_goal(a)
             and not cancelled_goal(a) and a["event_id"] not in valid_ids]
    if unknown:
        return blocked("unbound_live_goal_in_story_scope",event_ids=unknown)
    full=terminal["full_time_event_id"]
    final_node={"node_id":"big_win:full_time","kind":"terminal_observation",
                "actor":None,"actor_role":"match_terminal_annotation",
                "predicate":"match_full_time","score":terminal["terminal_score"],
                "event_ids":[full],"media_windows":_ws(e,[full]),
                "anchor_t":terminal["full_time_t_sec"],"terminal_evidence":terminal}
    anchors=score_nodes+[final_node]
    if any(a["media_windows"][-1][1]>b["media_windows"][0][0]
           for a,b in zip(anchors,anchors[1:])):
        return blocked("overlapping_score_support")
    used={i for n in anchors for i in n["event_ids"]}
    groups,selection,added=[],{},[]
    bounds=[(opening,anchors[0]["media_windows"][0][0],c["nodes"][0]["node_id"],anchors[0]["node_id"])]
    bounds += [(a["media_windows"][-1][1],b["media_windows"][0][0],a["node_id"],b["node_id"])
               for a,b in zip(anchors,anchors[1:])]
    for lo,hi,left,right in bounds:
        gs=_context_groups(e,graph,bundle,subject,lo,hi,used)
        for g in gs:
            g["group_id"]="big_win:context:"+str(len(groups)+1)
            g["score_interval"]=[left,right]
            groups.append(g)
        sel=_select(gs)
        selection.update(sel)
        for g in gs:
            gid=g["group_id"]
            if gid not in sel:
                continue
            kinds=g["kinds"]
            cancelled=_ids(e,[i for i in g["event_ids"] if is_goal(e["atoms"][i])
                               and cancelled_goal(e["atoms"][i])])
            if cancelled:
                predicate="big_win_cancelled_attempt"
                actor=None
            else:
                # Prefer explicit defensive response over an overlapping
                # opponent attack; retain both source perspectives.
                priority=("winner_defensive_response","winner_strict_threat",
                          "winner_attempt_only","opponent_strict_threat",
                          "opponent_attempt_only","winner_restart_opportunity")
                kind=next(k for k in priority if k in kinds)
                predicate="big_win_"+kind
                actor=next(p["actor"] for p in g["perspectives"] if p["kind"]==kind)
            added.append({"node_id":gid,"kind":"big_win_development","actor":actor,
                          "predicate":predicate,"event_ids":g["event_ids"],
                          "media_windows":g["media_windows"],"anchor_t":g["anchor_t"],
                          "cancelled_goal_context_ids":cancelled,
                          "source_episode_ids":g["source_episode_ids"],
                          "selection_reason":sel[gid],"causal_verified":False})
    if not any(any(k!="cancelled_attempt" for k in g["kinds"])
               for g in groups if g["group_id"] in selection):
        return blocked("insufficient_independent_match_development",context_groups=groups)
    nodes=[c["nodes"][0]]+sorted(anchors+added,key=lambda n:(n["media_windows"][0][0],n["node_id"]))
    media=nodes[1:]
    check(all(a["media_windows"][-1][1]<=b["media_windows"][0][0]
              for a,b in zip(media,media[1:])),"overlapping selected anchors")
    used={i for n in media for i in n["event_ids"]}
    gaps=[{"from":a["node_id"],"to":b["node_id"],
           "certain_interior":[a["media_windows"][-1][1],b["media_windows"][0][0]],
           "context_candidates":[]} for a,b in zip(media,media[1:])]
    optional=[]
    upper=terminal["full_time_window"][1]
    for eid in _ids(e,[i for i,a in e["atoms"].items() if i not in used
                       and a["broadcast_phase"]=="LIVE" and opening<=a["t"]<=upper]):
        ws=_ws(e,[eid])
        row={"event_ids":[eid],"media_windows":ws,"predicate":"source_event_context"}
        gap=next((g for g in gaps if g["certain_interior"][0]<=ws[0][0]
                  <ws[-1][1]<=g["certain_interior"][1]),None)
        if gap:
            gap["context_candidates"].append(row)
        else:
            optional.append({**row,"context_role":"unselected_source_context","from":None,"to":None})
    tasks={t["task_id"]:deepcopy(t) for t in bundle["observation_tasks"]}
    tid="observe:big_win:"+candidate_id
    check(tid not in tasks and len(tasks)==len(bundle["observation_tasks"]),"duplicate task")
    tasks[tid]={"task_id":tid,"video_id":e["video_id"],"candidate_id":candidate_id+":long",
                "task_type":"big_win_verification","event_ids":_ids(e,used),
                "media_windows":[],"search_interval":[opening,upper],"resolved":False,
                "preview_only":True,"questions":[
                    "verify complete goal actions and first-live footage; inspect gaps between point-action windows",
                    "verify cancelled attempts and terminal score independently",
                    "do not infer continuous dominance, a goal executor or causality from score alone"]}
    candidate={**c,"candidate_id":candidate_id+":long","nodes":nodes,
               "edges":[{"from":a["node_id"],"to":b["node_id"],
                         "relation":"observed_big_win_story_order","causal_verified":False}
                        for a,b in zip(nodes,nodes[1:])],
               "interval_context":gaps,"post_last_anchor_context_candidates":[],
               "terminal_basis":terminal["basis"],"terminal_evidence":terminal,
               "minimum_final_margin":result["minimum_final_margin"],"final_margin":result["final_margin"],
               "goal_support_reports":support_reports,"observation_task_ids":[tid]}
    g=compile_story(result,candidate,"state_transition",tasks)
    g["context_candidates"].extend(optional)
    g["diagnostics"]=[d for d in g["diagnostics"] if d["kind"]!="terminal_score_not_final_whistle"]
    g["diagnostics"].append({"kind":"goal_action_completeness_unverified","goals":support_reports})
    g.update(composition_policy=POLICY,draft_policy="full_score_anchor_first_not_narrative_complete",
             agent_seed={"file":"initial_edl.json","status":"anchor_preview",
                         "first_live_verified":False,"release_authorized":False},
             legacy_seed={"status":"not_applicable"})
    out=materialize(g,e,tasks)
    out["legacy_seed"]=g["legacy_seed"]
    report={**base,"status":"ANCHOR_PREVIEW_READY","terminal":terminal,
            "goal_support_reports":support_reports,"context_groups":groups,
            "selected_groups":selection,"selected_event_ids":_ids(e,used),
            "n_segments":len(out["initial_edl"]),
            "duration_sec":out["story_diagnostics"]["duration_sec"],
            "goal_action_completeness_verified":False}
    out["selection_report"]=report
    return report,out


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("evidence","graph","episodes","score","out-dir"):
        p.add_argument("--"+k,required=True)
    p.add_argument("--min-margin",type=int,default=3)
    p.add_argument("--allow-dev",action="store_true")
    a=p.parse_args()
    e,g,b,s=map(read,(a.evidence,a.graph,a.episodes,a.score))
    check(a.allow_dev or e["input_tier"] in {"RAW_EVENTS_ONLY","INDEPENDENT_ATOMIC_ANNOTATED"},
          "development input requires --allow-dev")
    result=discover(e,g,b,s,min_margin=a.min_margin)
    out=Path(a.out_dir)
    out.mkdir(parents=True,exist_ok=False)
    write(out/"big_win.json",result)
    if not result["candidates"]:
        write(out/"selection_report.json",{"status":"NO_CANDIDATE","reason":result["reason"],
                                         "http_calls":0,"release_authorized":False})
        return
    report,pack=build(result,e,g,b,s,result["candidates"][0]["candidate_id"])
    write(out/"selection_report.json",report)
    if pack:
        for key in ("story_graph","materials","initial_edl","context_pool","observation_tasks","story_diagnostics"):
            write(out/(key+".json"),pack[key])
        write(out/"legacy_seed_metadata.json",pack["legacy_seed"])


if __name__=="__main__":
    main()
