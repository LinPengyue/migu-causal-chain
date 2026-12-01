"""Isolated R3 long lead-preservation preview over a frozen score candidate.

A lead signature is not a defensive story. Localized score changes, independent
pressure/response episodes, and a source-annotated full-time closure are separate
evidence. No match-specific rules, no reference stories, no visual certification.
"""
import argparse
import re
from copy import deepcopy
from pathlib import Path

from template_graph import check, read, write, number
from r2bc_patterns import validate_sources
from state_story_patterns import state_candidates
from score_state_patterns import SCORE
from goal_role_semantics import is_goal, cancelled_goal
from layered_phase_discovery import physical_beats
from semantic_normalization import Roles, resolve
from story_graph_compiler import compile_story
from story_materializer import materialize, windows_for


POLICY = "lead_pressure_response_closure"
MAX_TERMINAL_SCORE_GAP_SEC = 180.0


def _native(a):
    return a.get("broadcast_phase")=="LIVE" and not a.get("enrichment_provenance")


def _ids(e, ids):
    return sorted(set(ids), key=lambda i:(e["atoms"][i]["t"],i))


def _ws(e, ids):
    return [x["window"] for x in windows_for(e,ids)]


def _overlap(a,b):
    return any(x<v and y>u for x,y in a for u,v in b)


def _score_value(a):
    s=(a.get("scores") or {}).get("score_recognition")
    m=SCORE.fullmatch(s) if isinstance(s,str) else None
    return (int(m[1]),int(m[2])) if m else None


def _terminal(e, c, score, *, max_gap):
    """Only native LIVE Full_time is a material closure, never media EOF."""
    full=[a for a in e["atoms"].values() if _native(a) and a.get("type")=="Full_time"]
    if len(full)!=1:
        return None, "missing_or_nonunique_full_time_annotation"
    f=full[0]
    _ws(e,[f["event_id"]])
    last=c["nodes"][-1]
    if last.get("score_path_index")!=len(score["score_path"])-1:
        return None,"candidate_does_not_reach_last_score_state"
    if f["t"]<=last["confirmation_t_sec"] or f["window"][0]<last["media_windows"][-1][1]:
        return None,"full_time_before_last_confirmed_state"
    witnesses=[a for a in e["atoms"].values() if _native(a)
               and last["confirmation_t_sec"]<=a["t"]<=f["t"]
               and _score_value(a) is not None]
    if not witnesses:
        return None,"no_terminal_score_witness"
    t=max(a["t"] for a in witnesses)
    latest=[a for a in witnesses if a["t"]==t]
    m=SCORE.fullmatch(last["score"])
    if any(_score_value(a)!=(int(m[1]),int(m[2])) for a in latest):
        return None,"terminal_score_conflicts_with_path"
    if f["t"]-t>max_gap:
        return None,"terminal_score_witness_too_old"
    ids={r["score_binding"]["event_id"] for n in c["nodes"]
         for r in n.get("goal_roles",[]) if r.get("score_binding")}
    opening=c["nodes"][0]["action_time_interval"][0]
    # Do not silently treat an unbound native valid goal as no score change.
    unresolved=[a["event_id"] for a in e["atoms"].values()
                if _native(a) and is_goal(a) and not cancelled_goal(a)
                and opening<=a["t"] and a["event_id"] not in ids]
    if unresolved:
        return None,"unbound_live_goal_in_story_scope"
    return {"full_time_event_id":f["event_id"],"full_time_t_sec":f["t"],
            "full_time_window":f["window"],"terminal_score":last["score"],
            "score_witness_event_ids":_ids(e,[a["event_id"] for a in latest]),
            "score_witness_t_sec":t,"score_witness_gap_sec":f["t"]-t,
            "max_score_witness_gap_sec":max_gap,
            "basis":"last_live_score_metadata_plus_native_full_time_annotation",
            "final_score_visually_verified":False,"full_time_visually_verified":False},None


def _duel_claim(e, a):
    # Narrow positive actor phrase, not a generic mention of the winning team.
    roles=Roles(e.get("teams"))
    pat=re.compile(r"(?P<side>"+roles.side+
                   r")\s*(?:(?P<num>\d{1,2})号)?(?:球员|队员)?\s*争顶成功")
    claims=roles.note_claims(a,pat,execution=True)
    if not claims:
        return None
    r=resolve(claims+roles.claims(a,["Related_Player","BallController_team","BallController_player"]))
    return r["team"] if r["team_status"]=="EXPLICIT" else None


def _pressure_groups(e,graph,bundle,c,terminal):
    """Group only actual overlapping physical evidence; no arbitrary gaps."""
    lead=c["subjects"][0]
    opponent="team_1" if lead=="team_2" else "team_2"
    score_nodes=[n for n in c["nodes"] if n["event_ids"]]
    first,last=next(n for n in score_nodes if n["state_sign"]==1),terminal["full_time_window"][0]
    start=first["media_windows"][-1][1]
    score_ws=[w for n in score_nodes for w in n["media_windows"]]
    rows=[]
    def add(ids,kind,actor,refs,anchor):
        ids=_ids(e,ids); ws=_ws(e,ids)
        if not ws or ws[0][0]<start or ws[-1][1]>last or _overlap(ws,score_ws):
            return
        rows.append({"event_ids":ids,"media_windows":ws,"kind":kind,
                     "actor":actor,"source_episode_ids":refs,"anchor_t":anchor})
    for b in physical_beats(e,bundle):
        if b["actor"]==opponent and not b.get("order_ambiguous"):
            add(b["event_ids"],"opponent_"+b["grade"],opponent,
                [p["episode_id"] for p in b["source_episodes"]],b["anchor_t"])
    for p in bundle["episodes"]:
        if p["predicate"]=="goalkeeper_rescue" and p["actor"]==lead and p["actor_role"]=="goalkeeper_team":
            check(p["media_windows"]==_ws(e,p["event_ids"]),"invalid rescue window")
            add(p["event_ids"],"leader_goalkeeper_rescue",lead,[p["episode_id"]],p["anchor_t"])
    # Role-bound restart plus native same-window aerial contest. This is an
    # observed contest, NOT proof of a clearance, recovery or causal link.
    native_duels=[a for a in e["atoms"].values() if _native(a)
                  and a.get("type")=="Win_an_aerial_duel" and _duel_claim(e,a)==lead]
    for a in graph["atoms"]:
        r=a.get("predicates",{}).get("set_piece_execution") or {}
        src=e["atoms"][a["event_id"]]
        if not (_native(src) and src.get("type") in {"Corner_kick","Free_kick"}
                and r.get("actor")==opponent):
            continue
        for d in native_duels:
            if src["window"]==d["window"] and src["t"]<d["t"]:
                add([src["event_id"],d["event_id"]],"opponent_restart_leader_aerial_contest",
                    lead,[],d["t"])
    groups=[]
    for row in sorted(rows,key=lambda r:(r["media_windows"][0][0],r["anchor_t"],r["kind"])):
        hits=[g for g in groups if any(_overlap(row["media_windows"],p["media_windows"])
                                       or set(row["event_ids"])&set(p["event_ids"]) for p in g)]
        groups=[g for g in groups if g not in hits]
        groups.append([p for g in hits for p in g]+[row])
    out=[]
    for g in groups:
        ids=_ids(e,[i for p in g for i in p["event_ids"]])
        ws=_ws(e,ids)
        # Only one contiguous group is a representative anchor; a disjoint
        # physical envelope stays diagnostic rather than being filled.
        if len(ws)!=1:
            continue
        kinds=sorted({p["kind"] for p in g})
        out.append({"event_ids":ids,"media_windows":ws,"kinds":kinds,
                    "perspectives":deepcopy(g),"anchor_t":max(p["anchor_t"] for p in g),
                    "source_episode_ids":sorted({i for p in g for i in p["source_episode_ids"]})})
    out.sort(key=lambda g:g["media_windows"][0])
    for i,g in enumerate(out,1):
        g["group_id"]="lead_pressure:"+str(i)
    return out


def _representatives(groups):
    # At most first/last positive defensive responses, first/last opponent
    # shots and last paired restart contest. Dedup physical groups.
    selected={}
    for label,eligible,indices in (
        ("defensive_response",lambda x:"leader_goalkeeper_rescue" in x["kinds"],(0,-1)),
        ("opponent_attack",lambda x:any(k in x["kinds"] for k in
              ("opponent_strict_threat","opponent_attempt_only")),(0,-1)),
        ("late_restart_contest",lambda x:"opponent_restart_leader_aerial_contest" in x["kinds"],(-1,))):
        xs=[g for g in groups if eligible(g)]
        if xs:
            for i in indices:
                selected.setdefault(xs[i]["group_id"],set()).add(label+("_first" if i==0 else "_last"))
    return {k:sorted(v) for k,v in selected.items()}


def build(result,evidence,graph,bundle,score,candidate_id,*,max_terminal_score_gap_sec=MAX_TERMINAL_SCORE_GAP_SEC):
    validate_sources(evidence,graph,bundle,score)
    check(result["video_id"]==evidence["video_id"] and result["input_tier"]==evidence["input_tier"]
          and result["template"]["template_id"]=="lead_preservation","lead candidate source mismatch")
    check(number(max_terminal_score_gap_sec) and 0<max_terminal_score_gap_sec<=300,"invalid score witness gap")
    check(result["candidates"]==state_candidates(result["template"],score,bundle),"frozen state candidate mismatch")
    matches=[c for c in result["candidates"] if c["candidate_id"]==candidate_id]
    check(len(matches)==1,"unique lead candidate required")
    c=deepcopy(matches[0])
    base={"schema":"sportscausal_lead_preservation_long_v1","candidate_id":candidate_id,
          "video_id":evidence["video_id"],"input_tier":evidence["input_tier"],
          "subjects":c["subjects"],"http_calls":0,"first_live_verified":False,
          "quality_verified":False,"release_authorized":False}
    def blocked(reason,**kw):
        return {**base,"status":"NOT_READY","reason":reason,**kw},None
    if c.get("unlocalized_state_indices"):
        return blocked("unlocalized_required_score_action")
    score_nodes=[n for n in c["nodes"] if n["event_ids"]]
    if not score_nodes or any(len(n.get("goal_roles",[]))!=1 or
          not n["goal_roles"][0].get("score_binding") for n in score_nodes):
        return blocked("missing_required_score_binding")
    if any(n["goal_roles"][0].get("role_conflict") for n in score_nodes):
        return blocked("score_execution_role_conflict")
    terminal,reason=_terminal(evidence,c,score,max_gap=max_terminal_score_gap_sec)
    if terminal is None:
        return blocked(reason)
    groups=_pressure_groups(evidence,graph,bundle,c,terminal)
    defense=any("leader_goalkeeper_rescue" in x["kinds"] or
                "opponent_restart_leader_aerial_contest" in x["kinds"] for x in groups)
    pressure=any(any(k.startswith("opponent_") for k in x["kinds"]) for x in groups)
    if not defense or not pressure:
        return blocked("insufficient_pressure_response_evidence",terminal=terminal,pressure_groups=groups)
    selection=_representatives(groups)
    nodes=deepcopy(c["nodes"])
    for n in nodes:
        if n["event_ids"]:
            b=n["goal_roles"][0]["score_binding"]
            eid=b["event_id"]; atom=evidence["atoms"][eid]
            check(is_goal(atom) and not cancelled_goal(atom) and atom["t"]==b["action_t_sec"]
                  and atom["window"]==b["media_window"] and eid in n["event_ids"],
                  "invalid score anchor binding")
            check(n["media_windows"]==_ws(evidence,n["event_ids"]),"invalid score anchor window")
            # Restore native co-window action context across input tiers;
            # this is not a new role or a verified causal link.
            support=[a["event_id"] for a in evidence["atoms"].values()
                     if _native(a) and a["window"]==atom["window"]
                     and a.get("type") in {"Shot","Pass","Assist","Dribble_past"} and a.get("notes")]
            n["event_ids"]=_ids(evidence,n["event_ids"]+support)
            n["media_windows"]=_ws(evidence,n["event_ids"])
    lead=c["subjects"][0]; opponent="team_1" if lead=="team_2" else "team_2"
    for g in groups:
        if g["group_id"] not in selection:
            continue
        kinds=g["kinds"]
        if "leader_goalkeeper_rescue" in kinds:
            role,actor="lead_defensive_response",lead
        elif "opponent_restart_leader_aerial_contest" in kinds:
            role,actor="lead_restart_contest",lead
        else:
            role,actor="opponent_scoring_threat" if "opponent_strict_threat" in kinds else "opponent_attacking_attempt",opponent
        # A cancelled Goal in the same physical window is context, never a
        # required score target. Preserve its status if present.
        cancelled=[a["event_id"] for a in evidence["atoms"].values() if _native(a)
                   and is_goal(a) and cancelled_goal(a) and a["window"] in g["media_windows"]]
        ids=_ids(evidence,g["event_ids"]+cancelled)
        nodes.append({"node_id":g["group_id"],"kind":"lead_pressure_response",
                      "actor":actor,"actor_role":"observed_response_team" if actor==lead else "attacking_team",
                      "predicate":role,"event_ids":ids,"media_windows":_ws(evidence,ids),
                      "anchor_t":g["anchor_t"],"source_episode_ids":g["source_episode_ids"],
                      "evidence_perspectives":g["perspectives"],"cancelled_goal_context_ids":cancelled,
                      "selection_reason":selection[g["group_id"]],"causal_verified":False})
    f=terminal["full_time_event_id"]
    nodes.append({"node_id":"lead:full_time","kind":"terminal_observation","actor":None,
                  "actor_role":"match_terminal_annotation","predicate":"match_full_time",
                  "score":terminal["terminal_score"],"event_ids":[f],
                  "media_windows":_ws(evidence,[f]),"anchor_t":terminal["full_time_t_sec"],
                  "terminal_evidence":deepcopy(terminal),"causal_verified":False})
    nodes.sort(key=lambda n:(n["media_windows"][0][0] if n["media_windows"] else
                             n["action_time_interval"][0],n["node_id"]))
    media=[n for n in nodes if n["media_windows"]]
    check(all(a["media_windows"][-1][1]<=b["media_windows"][0][0]
              for a,b in zip(media,media[1:])),"overlapping selected lead anchors")
    edges=[{"from":a["node_id"],"to":b["node_id"],"relation":"observed_lead_story_order",
            "causal_verified":False} for a,b in zip(nodes,nodes[1:])]
    used={i for n in nodes for i in n["event_ids"]}
    gaps=[{"from":a["node_id"],"to":b["node_id"],
           "certain_interior":[a["media_windows"][-1][1],b["media_windows"][0][0]],
           "context_candidates":[]} for a,b in zip(media,media[1:])]
    optional=[]
    lower=media[0]["media_windows"][0][0]; upper=terminal["full_time_window"][1]
    for eid in _ids(evidence,[i for i,a in evidence["atoms"].items()
                             if i not in used and a["broadcast_phase"]=="LIVE" and lower<=a["t"]<=upper]):
        ws=_ws(evidence,[eid])
        row={"node_id":"lead_context:"+eid,"event_ids":[eid],"media_windows":ws,
             "predicate":"source_event_context","causal_verified":False}
        gap=next((x for x in gaps if x["certain_interior"][0]<=ws[0][0]<ws[-1][1]<=x["certain_interior"][1]),None)
        if gap:
            gap["context_candidates"].append(row)
        else:
            optional.append({**row,"context_role":"unselected_source_context","from":None,"to":None})
    task_id="observe:lead_long:"+candidate_id
    tasks={t["task_id"]:deepcopy(t) for t in bundle["observation_tasks"]}
    check(len(tasks)==len(bundle["observation_tasks"]) and task_id not in tasks,"duplicate task")
    tasks[task_id]={"task_id":task_id,"candidate_id":candidate_id+":long",
                    "video_id":evidence["video_id"],"task_type":"lead_preservation_verification",
                    "search_interval":[lower,upper],"event_ids":_ids(evidence,used),"media_windows":[],
                    "questions":["verify actual score changes, pressure and defensive responses",
                                 "verify terminal whistle and score witness independently",
                                 "do not infer continuous dominance or causality from temporal order",
                                 "confirm first live footage"],
                    "resolved":False,"preview_only":True}
    cc={**c,"candidate_id":candidate_id+":long","nodes":nodes,"edges":edges,
        "interval_context":gaps,"post_last_anchor_context_candidates":[],
        "terminal_basis":terminal["basis"],"terminal_evidence":terminal,
        "pressure_groups":groups,"observation_task_ids":[task_id]}
    g=compile_story(result,cc,"state_transition",tasks)
    g["context_candidates"].extend(optional)
    # The compiler's legacy warning refers to score-only candidates. Keep
    # the limitation explicit without misdescribing the new terminal anchor.
    g["diagnostics"]=[x for x in g["diagnostics"] if x["kind"] not in
                      {"terminal_score_not_final_whistle","lead_signature_requires_post_lead_defensive_evidence"}]
    g["diagnostics"].append({"kind":"annotated_full_time_not_visually_verified",
                             "basis":terminal["basis"]})
    g.update(composition_policy=POLICY,draft_policy="lead_anchor_first_not_narrative_complete",
             agent_seed={"file":"initial_edl.json","status":"anchor_preview",
                         "first_live_verified":False,"release_authorized":False},
             legacy_seed={"status":"not_applicable"})
    out=materialize(g,evidence,tasks)
    out["legacy_seed"]=g["legacy_seed"]
    report={**base,"status":"ANCHOR_PREVIEW_READY","terminal":terminal,
            "pressure_groups":groups,"selected_groups":selection,
            "selected_event_ids":_ids(evidence,used),
            "unselected_context_count":len(optional)+sum(len(x["context_candidates"]) for x in gaps),
            "n_segments":len(out["initial_edl"]),
            "duration_sec":out["story_diagnostics"]["duration_sec"]}
    out["selection_report"]=report
    return report,out


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("result","evidence","graph","episodes","score","candidate-id","out-dir"):
        p.add_argument("--"+k,required=True)
    a=p.parse_args()
    report,b=build(read(a.result),read(a.evidence),read(a.graph),read(a.episodes),read(a.score),a.candidate_id)
    out=Path(a.out_dir); out.mkdir(parents=True,exist_ok=False)
    write(out/"selection_report.json",report)
    if b:
        for name in ("story_graph","materials","initial_edl","context_pool","observation_tasks",
                     "story_diagnostics"):
            write(out/(name+".json"),b[name])
        write(out/"legacy_seed_metadata.json",b["legacy_seed"])


if __name__=="__main__":
    main()
