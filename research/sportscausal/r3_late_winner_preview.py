"""H2: late-winner anchor-first story construction over frozen H1 evidence.

Reuse existing physical evidence groups and source-window support. A close
score or chronological adjacency alone never establishes causal influence.
The clock witness controls discovery only; it is not a clipping boundary.
"""
import argparse
from copy import deepcopy
from pathlib import Path

from late_winner_discovery import discover
from r3_big_win_preview import _local_support, _context_groups, _ids, _ws, _overlap
from r2bc_patterns import validate_sources
from semantic_normalization import Roles, resolve
from score_state_patterns import _score
from goal_role_semantics import is_goal, cancelled_goal
from story_graph_compiler import compile_story
from story_materializer import materialize
from template_graph import check, read, write

POLICY = "late_winner_decisive_transition_closure"
FOCUSED_POLICY = "late_winner_focused_decisive_arc"

def _defender(e,a,subject):
    if (a.get("type")!="Defensive_action" or a.get("broadcast_phase")!="LIVE"
            or a.get("enrichment_provenance")):
        return False
    roles=Roles(e.get("teams"))
    d=resolve(roles.claims(a,["Defender"]))
    o=resolve(roles.claims(a,["Attacker"]))
    # Explicit role-bound opposing teams and positive action label only.
    return (d["team_status"]=="EXPLICIT" and d["team"]==subject
            and o["team_status"]=="EXPLICIT" and o["team"]!=subject
            and a.get("label") in {"Clearance","Interception","Tackle"}
            and not any(x in (a.get("notes") or "") for x in
                        ("未能","没能","失败","未果")))

def _groups(e,graph,bundle,subject,lo,hi,used):
    rows=_context_groups(e,graph,bundle,subject,lo,hi,used)
    # Field defensive actions are distinct from goalkeeper rescue. Preserve
    # the same physical annotation without manufacturing a possession link.
    for a in e["atoms"].values():
        if not _defender(e,a,subject):
            continue
        eid=a["event_id"]; w=a["window"]
        if eid in used or not lo<=w[0]<w[1]<=hi:
            continue
        if any(is_goal(x) and not cancelled_goal(x) and
               _overlap([w],[x["window"]]) for x in e["atoms"].values()):
            continue
        p={"event_ids":[eid],"media_windows":[w],"kind":"winner_field_defense",
           "actor":subject,"source_episode_ids":[]}
        hits=[g for g in rows if _overlap([w],g["media_windows"])]
        rows=[g for g in rows if g not in hits]
        ids=_ids(e,[eid]+[i for g in hits for i in g["event_ids"]])
        ws=_ws(e,ids)
        check(len(ws)==1,"defensive group must be physically contiguous")
        rows.append({"event_ids":ids,"media_windows":ws,
                     "kinds":sorted({"winner_field_defense"}|
                                    {k for g in hits for k in g["kinds"]}),
                     "perspectives":[p]+[x for g in hits for x in g["perspectives"]],
                     "anchor_t":max(e["atoms"][i]["t"] for i in ids),
                     "source_episode_ids":sorted({i for g in hits for i in g["source_episode_ids"]})})
    return sorted(rows,key=lambda g:(g["media_windows"][0],g["event_ids"]))

def _select(groups,post):
    """Represent separate functions; never count overlapping footage twice."""
    chosen={}
    categories=[
        ("winner_attack",("winner_strict_threat","winner_attempt_only",
                          "winner_restart_opportunity")),
        ("opponent_attack",("opponent_strict_threat","opponent_attempt_only")),
        ("defensive_response",("winner_defensive_response","winner_field_defense")),
        ("cancelled_attempt",("cancelled_attempt",))]
    for label,kinds in categories:
        # Post-goal winner attack is legitimate but not a required closure
        # representative: prioritize pressure and defensive response.
        if post and label=="winner_attack":
            continue
        if label=="defensive_response":
            xs=[g for g in groups if any(k in g["kinds"] for k in kinds)]
        else:
            xs=next((ys for k in kinds if (ys:=[g for g in groups if k in g["kinds"]])),[])
        if xs:
            g=xs[0] if post and label=="opponent_attack" else xs[-1]
            chosen.setdefault(g["group_id"],[]).append(label)
    return chosen

def _select_focused(groups,post):
    """Choose phase representatives, not one set of roles per score change.

    Prefer supported threats to attempts; keep observed keeper and field
    responses separately. No match-specific IDs or media-time thresholds.
    """
    chosen={}
    categories=[
        ("winner_attack",("winner_strict_threat","winner_attempt_only","winner_restart_opportunity")),
        ("opponent_attack",("opponent_strict_threat","opponent_attempt_only")),
        ("keeper_response",("winner_defensive_response",)),
        ("field_response",("winner_field_defense",)),
        ("cancelled_attempt",("cancelled_attempt",))]
    for label,kinds in categories:
        if post and label=="winner_attack":
            continue
        xs=next((ys for k in kinds if (ys:=[g for g in groups if k in g["kinds"]])),[])
        if xs:
            g=xs[0] if post and label=="opponent_attack" else xs[-1]
            chosen.setdefault(g["group_id"],[]).append(label)
    return chosen

def build(result,e,graph,bundle,score,*,allow_dev=False,focused=False):
    check(allow_dev or e["input_tier"] in {"RAW_EVENTS_ONLY","INDEPENDENT_ATOMIC_ANNOTATED"},
          "development input requires --allow-dev")
    check(result==discover(e,graph,bundle,score,result.get("clock_witness"),
                min_elapsed_sec=result["min_elapsed_sec"],allow_dev=allow_dev),
          "frozen late-winner discovery mismatch")
    base={"schema":"sportscausal_late_winner_long_v1","video_id":e["video_id"],
          "input_tier":e["input_tier"],"http_calls":0,"first_live_verified":False,
          "quality_verified":False,"release_authorized":False}
    def blocked(reason,**extra):
        return {**base,"status":"NOT_READY","reason":reason,**extra},None
    if result["status"]!="CANDIDATE_READY":
        return blocked(result["reason"],discovery_status=result["status"])
    by=validate_sources(e,graph,bundle,score)
    c=deepcopy(result["candidate"]); subject=result["winner"]
    decisive=result["decisive_path_index"]; terminal=deepcopy(result["terminal_evidence"])
    opening=c["nodes"][0]["action_time_interval"][0]
    upper=terminal["full_time_window"][1]
    score_nodes=[n for n in c["nodes"] if n["event_ids"]]
    support=[]; goal_ids=set()
    for n in score_nodes:
        roles=n.get("goal_roles",[])
        if len(roles)!=1 or roles[0].get("role_conflict") or not roles[0].get("score_binding"):
            return blocked("missing_or_conflicting_score_binding")
        b=roles[0]["score_binding"]; eid=b["event_id"]; a=e["atoms"][eid]
        check(eid in n["event_ids"] and eid not in goal_ids and is_goal(a)
              and not cancelled_goal(a) and a["t"]==b["action_t_sec"]
              and a["window"]==b["media_window"] and n["media_windows"]==_ws(e,n["event_ids"]),
              "invalid frozen score anchor")
        goal_ids.add(eid)
        n["event_ids"]=_local_support(e,by,n)
        n["media_windows"]=_ws(e,n["event_ids"])
        n["late_winner_score"]=True
        n["decisive_goal"]=n["score_path_index"]==decisive
        support.append({"goal_event_id":eid,"score_path_index":n["score_path_index"],
                        "event_ids":n["event_ids"],"media_windows":n["media_windows"],
                        "unselected_gaps":[[x[1],y[0]] for x,y in
                                           zip(n["media_windows"],n["media_windows"][1:])],
                        "goal_action_completeness_verified":False})
    full=terminal["full_time_event_id"]
    closure={"node_id":"late_winner:full_time","kind":"terminal_observation",
             "predicate":"match_full_time","actor":None,"score":terminal["terminal_score"],
             "event_ids":[full],"media_windows":_ws(e,[full]),
             "anchor_t":terminal["full_time_t_sec"],"terminal_evidence":terminal}
    all_anchors=score_nodes+[closure]
    # Full score path is validated for discovery, but need not be shown.
    # Retain the last level-state transition, decisive goal, and subsequent
    # score changes that explain the terminal result.
    scope_index=max(0,decisive-1) if focused else 0
    anchors=[n for n in score_nodes if n["score_path_index"]>=scope_index]+[closure]
    omitted=[deepcopy(n) for n in score_nodes if n["score_path_index"]<scope_index]
    scope_open=anchors[0]["media_windows"][0][0] if focused and scope_index else opening
    selected_support=[r for r in support if r["score_path_index"]>=scope_index]
    if any(a["media_windows"][-1][1]>b["media_windows"][0][0] for a,b in zip(all_anchors,all_anchors[1:])):
        return blocked("overlapping_score_support")
    used={i for n in all_anchors for i in n["event_ids"]}
    # Establish the preceding score state, then sample representative evidence
    # in each actual score interval, including the decisive-goal lead-up.
    bounds=[(opening,all_anchors[0]["media_windows"][0][0],c["nodes"][0],all_anchors[0])]
    bounds += [(a["media_windows"][-1][1],b["media_windows"][0][0],a,b)
               for a,b in zip(all_anchors,all_anchors[1:])]
    groups=[]; selected={}; added=[]
    for lo,hi,left,right in bounds:
        post=left.get("score_path_index",0)>=decisive
        stage=("after_decisive" if post else "decisive_leadup"
               if right.get("score_path_index")==decisive else "earlier_development")
        gs=_groups(e,graph,bundle,subject,lo,hi,used)
        for g in gs:
            g["group_id"]="late_winner:context:"+str(len(groups)+1)
            g["stage"]=stage
            g["score_interval"]=[left["node_id"],right["node_id"]]
            groups.append(g)
        if not focused:
            selected.update(_select(gs,post))
    if focused:
        before=[g for g in groups if g["stage"]=="decisive_leadup"]
        after=[g for g in groups if g["stage"]=="after_decisive"]
        selected.update(_select_focused(before,False))
        selected.update(_select_focused(after,True))
        # If the final level interval lacks independent development, one
        # earlier supported episode may establish stakes. It is background,
        # not a verified causal predecessor of the winner.
        if not any(g["group_id"] in selected for g in before):
            earlier=[g for g in groups if g["stage"]=="earlier_development"]
            fallback=_select_focused(earlier,False)
            candidates=[g for g in earlier if g["group_id"] in fallback]
            if candidates:
                best=max(candidates,key=lambda g:(
                    "winner_strict_threat" in g["kinds"],
                    "winner_attempt_only" in g["kinds"],
                    "winner_defensive_response" in g["kinds"],
                    g["anchor_t"]))
                selected[best["group_id"]]=["background_stakes"]
    for g in groups:
        stage=g["stage"]
        gid=g["group_id"]
        if gid not in selected:
            continue
        cancel=[i for i in g["event_ids"] if is_goal(e["atoms"][i]) and cancelled_goal(e["atoms"][i])]
        # Keep cancellation separate from actual scoring and unknown actors.
        priority=("cancelled_attempt","winner_defensive_response","winner_field_defense",
                  "winner_strict_threat","winner_attempt_only","opponent_strict_threat",
                  "opponent_attempt_only","winner_restart_opportunity")
        k=next(k for k in priority if k in g["kinds"])
        actor=None if cancel else next(p["actor"] for p in g["perspectives"] if p["kind"]==k)
        added.append({"node_id":gid,"kind":"late_winner_development",
                      "predicate":"late_winner_"+stage+"_"+k,"actor":actor,
                      "event_ids":g["event_ids"],"media_windows":g["media_windows"],
                      "anchor_t":g["anchor_t"],"stage":stage,"selection_reason":selected[gid],
                      "cancelled_goal_context_ids":cancel,
                      "source_episode_ids":g["source_episode_ids"],"causal_verified":False})
    # A goal at the final whistle can legitimately have no post-goal action.
    # Do not fabricate an episode. But require independent pre-goal evidence
    # for a long-form narrative, not simply a score montage.
    if not any(n["stage"]!="after_decisive" for n in added):
        return blocked("insufficient_independent_pre_decisive_evidence",context_groups=groups)
    media=sorted(anchors+added,key=lambda n:(n["media_windows"][0][0],n["node_id"]))
    check(all(a["media_windows"][-1][1]<=b["media_windows"][0][0]
              for a,b in zip(media,media[1:])),"overlapping late-winner anchors")
    nodes=([c["nodes"][0]] if not focused or scope_index==0 else [])+media
    used={i for n in media for i in n["event_ids"]}
    gaps=[{"from":a["node_id"],"to":b["node_id"],
           "certain_interior":[a["media_windows"][-1][1],b["media_windows"][0][0]],
           "context_candidates":[]} for a,b in zip(media,media[1:])]
    optional=[]
    for eid in _ids(e,[i for i,a in e["atoms"].items() if i not in used
                       and a["broadcast_phase"]=="LIVE" and opening<=a["t"]<=upper]):
        ws=_ws(e,[eid]); row={"event_ids":[eid],"media_windows":ws,"predicate":"source_event_context"}
        gap=next((g for g in gaps if g["certain_interior"][0]<=ws[0][0]<ws[-1][1]<=g["certain_interior"][1]),None)
        if gap:
            gap["context_candidates"].append(row)
        else:
            optional.append({**row,"context_role":"unselected_source_context","from":None,"to":None})
    tasks={x["task_id"]:deepcopy(x) for x in bundle["observation_tasks"]}
    tid="observe:late_winner:"+c["candidate_id"]
    check(tid not in tasks and len(tasks)==len(bundle["observation_tasks"]),"duplicate task")
    tasks[tid]={"task_id":tid,"video_id":e["video_id"],"candidate_id":c["candidate_id"]+":long",
                "task_type":"late_winner_verification","event_ids":_ids(e,used),
                "media_windows":[],"search_interval":[opening,upper],"resolved":False,
                "preview_only":True,"questions":[
                    "verify the source clock at the decisive action and final score",
                    "verify complete goal actions and first-live footage, especially point-action gaps",
                    "verify pressure and response roles; chronology alone is not a causal link"]}
    candidate={**c,"candidate_id":c["candidate_id"]+":long","nodes":nodes,
               "edges":[{"from":a["node_id"],"to":b["node_id"],
                         "relation":"observed_late_winner_story_order","causal_verified":False}
                        for a,b in zip(nodes,nodes[1:])],
               "interval_context":gaps,"post_last_anchor_context_candidates":[],
               "terminal_basis":terminal["basis"],"terminal_evidence":terminal,
               "decisive_path_index":decisive,"decisive_goal":deepcopy(result["decisive_goal"]),
               "clock_witness":deepcopy(result["clock_witness"]),
               "goal_support_reports":selected_support,"observation_task_ids":[tid]}
    if focused:
        candidate.update(full_score_path_provenance=deepcopy(score["score_path"]),
                         omitted_score_anchors=omitted,
                         scope_start_path_index=scope_index,
                         scope_start_score=c["nodes"][scope_index]["score"],
                         focus_start_media_sec=scope_open,
                         selection_policy=FOCUSED_POLICY)
    g=compile_story(result,candidate,"state_transition",tasks)
    g["context_candidates"].extend(optional)
    g["diagnostics"]=[d for d in g["diagnostics"] if d["kind"]!="terminal_score_not_final_whistle"]
    g["diagnostics"].append({"kind":"goal_action_completeness_unverified","goals":support})
    g.update(composition_policy=FOCUSED_POLICY if focused else POLICY,draft_policy="decisive_anchor_first_not_narrative_complete",
             agent_seed={"file":"initial_edl.json","status":"anchor_preview",
                         "first_live_verified":False,"release_authorized":False},
             legacy_seed={"status":"not_applicable"})
    out=materialize(g,e,tasks);out["legacy_seed"]=g["legacy_seed"]
    report={**base,"status":"ANCHOR_PREVIEW_READY","subjects":[subject],
            "decisive_goal":result["decisive_goal"],"terminal":terminal,
            "goal_support_reports":support,"context_groups":groups,"selected_groups":selected,
            "selected_event_ids":_ids(e,used),"stage_counts":{stage:sum(n["stage"]==stage for n in added)
                 for stage in ("earlier_development","decisive_leadup","after_decisive")},
            "n_segments":len(out["initial_edl"]),"duration_sec":out["story_diagnostics"]["duration_sec"],
            "goal_action_completeness_verified":False}
    if focused:
        report.update(selection_policy=FOCUSED_POLICY,
                      scope_start_path_index=scope_index,scope_start_score=c["nodes"][scope_index]["score"],
                      full_score_path_goal_ids=[r["goal_event_id"] for r in support],
                      selected_score_goal_ids=[r["goal_event_id"] for r in selected_support],
                      omitted_score_goal_ids=[r["goal_event_id"] for r in support if r not in selected_support],
                      goal_support_reports=selected_support)
    out["selection_report"]=report
    return report,out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("result","evidence","graph","episodes","score","out-dir"):
        p.add_argument("--"+k,required=True)
    p.add_argument("--allow-dev",action="store_true")
    p.add_argument("--focused",action="store_true",help="business-defined decisive arc, not full score montage")
    a=p.parse_args()
    report,pack=build(read(a.result),read(a.evidence),read(a.graph),read(a.episodes),
                      read(a.score),allow_dev=a.allow_dev,focused=a.focused)
    out=Path(a.out_dir);out.mkdir(parents=True,exist_ok=False)
    write(out/"selection_report.json",report)
    if pack:
        for k in ("story_graph","materials","initial_edl","context_pool","observation_tasks","story_diagnostics"):
            write(out/(k+".json"),pack[k])
        write(out/"legacy_seed_metadata.json",pack["legacy_seed"])

if __name__=="__main__":
    main()
