"""J3: match tie -> extra time -> independent shootout decision preview.

Use the frozen native normalization and ordinary R2a.4 score bindings.
The final tied arc is the prelude, not a full match highlight. Every adjudicated
kick is required, including misses/saves and a decisive non-scoring attempt.
No inferred phase boundary, confirmation timestamp or celebration is footage.
"""
import argparse
import hashlib
from copy import deepcopy
from pathlib import Path
from penalty_shootout_normalization import discover_terminal_sequence
from r2bc_patterns import validate_sources
from state_story_patterns import _outcomes
from r3_big_win_preview import _ids, _ws, _overlap, _local_support
from r3_score_seesaw_preview import groups
from score_state_patterns import _score
from story_graph_compiler import compile_story
from story_materializer import materialize
from template_graph import check, read, write

POLICY="shootout_independent_score_final_tied_arc"
TEAMS=("team_1","team_2")

def _node(e,nid,kind,predicate,ids,**extra):
    ids=_ids(e,ids)
    return {"node_id":nid,"kind":kind,"predicate":predicate,
            "event_ids":ids,"media_windows":_ws(e,ids),**extra}

def _best_group(gs):
    # Prefer a genuine joint attacking/defensive episode, then a strict
    # threat/rescue, not a fixed clip count per score or kick interval.
    if not gs:return None
    return max(gs,key=lambda g:(
        len({a for k,a in g["functions"] if a}),
        sum(k in {"attacking_threat","goalkeeper_rescue"} for k,a in g["functions"]),
        len(g["functions"]),g["anchor_t"],tuple(g["event_ids"])))

def build(discovery,e,graph,bundle,score,*,allow_dev=False):
    fresh=discover_terminal_sequence(e,score,allow_dev=allow_dev)
    check({k:v for k,v in discovery.items() if k!="input_sha256"}==fresh,
          "frozen shootout discovery mismatch")
    base={"schema":"sportscausal_shootout_long_v1","video_id":e["video_id"],
          "input_tier":e["input_tier"],"http_calls":0,"phase_boundary_verified":False,
          "attempt_ledger_verified":False,"first_live_verified":False,
          "quality_verified":False,"release_authorized":False}
    def blocked(reason,**extra):return {**base,"status":"NOT_READY","reason":reason,**extra},None
    if fresh["status"]!="CANDIDATE_READY_DEV":return blocked(fresh["reason"])
    by=validate_sources(e,graph,bundle,score)
    path=score["score_path"];out=_outcomes(bundle)
    if not path or _score(path[0])!=(0,0):return blocked("missing_opening_match_score")
    if set(out)!=set(range(1,len(path))) or bundle["goal_bindings"]["unresolved"]:
        return blocked("unlocalized_match_score_transition")
    final=_score(path[-1])
    if final[0]!=final[1] or path[-1]["score"]!=fresh["match_score_before_shootout"]:
        return blocked("match_score_not_tied")
    et=e["atoms"][fresh["extra_time_start_event_id"]]
    ft=e["atoms"][fresh["regulation_full_time_event_id"]]
    state=fresh["state"];attempts=state["attempts"]
    first=attempts[0]["media_windows"][0][0]
    last=attempts[-1]["media_windows"][-1][1]
    kickids={i for a in attempts for i in a["event_ids"]}
    # Revalidate all ordinary score transitions, even those kept only as
    # provenance. Never bind a shootout Goal to the regulation score path.
    bound={}
    for i,(ep,b) in sorted(out.items()):
        if (b["score_before"]!=path[i-1]["score"] or b["score_after"]!=path[i]["score"]
            or b["confirmation_t_sec"]!=path[i]["t_sec"]
            or b["score_beneficiary"]!=score["score_side_mapping"][path[i]["delta_side"]]
            or b["event_id"] in kickids or b["event_id"] not in ep["event_ids"]
            or _overlap(ep["media_windows"],[[first,last]])
            or ep["media_windows"][-1][1]>first):
            return blocked("match_goal_binding_domain_conflict",path_index=i)
        bound[i]=(ep,b)
    # Earlier complete score cycles remain evidence, not required clips.
    start_index=max((i for i in range(len(path)-1) if _score(path[i])[0]==_score(path[i])[1]),default=0)
    scope_start=(bound[start_index][0]["media_windows"][-1][1] if start_index else path[0]["t_sec"])
    nodes=[];goal_nodes=[]
    for i in range(start_index+1,len(path)):
        ep,b=bound[i]
        n=_node(e,"shootout:match_score:"+str(i),"shootout_match_score",
                "match_score_transition",ep["event_ids"],
                actor=b["score_beneficiary"],actor_role="score_beneficiary",
                score_domain="match",score=b["score_after"],score_path_index=i,
                goal_roles=deepcopy(ep["goal_roles"]),anchor_t=b["action_t_sec"],
                match_goal_function="equalize" if _score(path[i])[0]==_score(path[i])[1] else "score_change")
        n["event_ids"]=_local_support(e,by,n);n["media_windows"]=_ws(e,n["event_ids"])
        if n["media_windows"][-1][1]>first or set(n["event_ids"])&kickids:
            return blocked("match_goal_support_overlaps_shootout")
        goal_nodes.append(n)
    nodes.extend(goal_nodes)
    for a,kind in ((ft,"regulation_end"),(et,"extra_time_start")):
        # Only include markers inside the focused narrative, never as the
        # shootout closure. If the final tie forms in extra time, the marker
        # can precede the selected score arc and remain provenance only.
        if a["window"][0]>=scope_start:
            nodes.append(_node(e,"shootout:"+kind,kind,kind,[a["event_id"]],
                               actor=None,anchor_t=a["t"],score_domain="match"))
    for a in attempts:
        n=_node(e,"shootout:attempt:"+str(a["attempt_index"]),"shootout_attempt",
                "decisive_shootout_attempt" if a["decisive"] else "shootout_attempt",
                a["event_ids"],actor=a["side"],actor_role="penalty_taker_team",
                anchor_t=a["action_t_sec"],score_domain="shootout",
                attempt=deepcopy(a),decisive=a["decisive"])
        check(n["media_windows"]==a["media_windows"] and a["action_event_id"] in n["event_ids"],
              "kick source mismatch")
        nodes.append(n)
    nodes.sort(key=lambda n:(n["media_windows"][0][0],n["node_id"]))
    if any(a["media_windows"][-1][1]>b["media_windows"][0][0] for a,b in zip(nodes,nodes[1:])):
        return blocked("overlapping_required_material")
    used={i for n in nodes for i in n["event_ids"]}
    check(sum(len(n["event_ids"]) for n in nodes)==len(used),"duplicate required event")
    aws=[w for n in nodes for w in n["media_windows"]]
    # Three coarse match stages, not one forced episode per goal or penalty.
    # Each phase may be empty. Prefer independently supported attack/rescue.
    tie_end=goal_nodes[-1]["media_windows"][-1][1] if goal_nodes else scope_start
    phases=[("tie_formation",scope_start,tie_end),
            ("tied_regulation",max(tie_end,scope_start),ft["window"][0]),
            ("extra_time",max(et["window"][1],scope_start,tie_end),first)]
    allgroups=[];chosen=[]
    for phase,lo,hi in phases:
        if lo>=hi:continue
        # Score nodes and markers can bisect a phase: each eligible group
        # must lie completely outside their material, never bridge a gap.
        gs=[g for g in groups(e,bundle,lo,hi,used,aws)
            if any(k in {"attacking_threat","attacking_attempt","goalkeeper_rescue"} for k,a in g["functions"])]
        for g in gs:
            g.update(group_id="shootout:development:"+str(len(allgroups)+1),match_phase=phase)
            allgroups.append(g)
        g=_best_group(gs)
        if g:
            actors={a for k,a in g["functions"] if a}
            n=_node(e,g["group_id"],"shootout_match_development","match_attack_response",
                    g["event_ids"],actor=next(iter(actors)) if len(actors)==1 else None,
                    anchor_t=g["anchor_t"],score_domain="match",match_phase=phase,
                    perspectives=g["perspectives"],source_episode_ids=g["source_episode_ids"],
                    causal_verified=False)
            chosen.append(n);used.update(n["event_ids"]);aws.extend(n["media_windows"])
    if not goal_nodes and not chosen:return blocked("scoreless_prelude_missing_independent_development")
    nodes=sorted(nodes+chosen,key=lambda n:(n["media_windows"][0][0],n["node_id"]))
    check(all(a["media_windows"][-1][1]<=b["media_windows"][0][0] for a,b in zip(nodes,nodes[1:])),
          "overlapping shootout material")
    check(nodes[-1]["kind"]=="shootout_attempt" and nodes[-1]["decisive"],"decision must close seed")
    gaps=[{"from":a["node_id"],"to":b["node_id"],
           "certain_interior":[a["media_windows"][-1][1],b["media_windows"][0][0]],
           "context_candidates":[]} for a,b in zip(nodes,nodes[1:])]
    optional=[]
    for eid in _ids(e,[i for i,a in e["atoms"].items() if i not in used
                  and a["broadcast_phase"]=="LIVE" and scope_start<=a["t"]<first]):
        ws=_ws(e,[eid])
        if ws[-1][1]>first:continue
        row={"event_ids":[eid],"media_windows":ws,"predicate":"match_source_context"}
        gap=next((g for g in gaps if g["certain_interior"][0]<=ws[0][0]<ws[-1][1]<=g["certain_interior"][1]),None)
        if gap:gap["context_candidates"].append(row)
        else:optional.append({**row,"context_role":"unselected_source_context","from":None,"to":None})
    tasks={t["task_id"]:deepcopy(t) for t in bundle["observation_tasks"]}
    tid="observe:penalty_shootout:cross_phase"
    check(tid not in tasks,"duplicate shootout task")
    cid="penalty_shootout:long:"+e["video_id"]
    tasks[tid]={"task_id":tid,"video_id":e["video_id"],"candidate_id":cid,
        "task_type":"shootout_cross_phase_verification","event_ids":_ids(e,used),
        "media_windows":[],"search_interval":[scope_start,last],"resolved":False,
        "preview_only":True,"questions":[
        "verify actual tied match result and extra-time to shootout boundary",
        "verify every first-live kick, taker, adjudication and complete action",
        "verify the independent tally and the decisive attempt, including possible decisive miss",
        "seek independently supported closure only; no inferred celebration or replay"]}
    candidate={"candidate_id":cid,"subjects":list(TEAMS),"nodes":nodes,
        "edges":[{"from":a["node_id"],"to":b["node_id"],
                  "relation":"observed_match_to_shootout_order","causal_verified":False}
                 for a,b in zip(nodes,nodes[1:])],
        "interval_context":gaps,"post_last_anchor_context_candidates":[],
        "observation_task_ids":[tid],"match_score_path":deepcopy(path),
        "scope_start_path_index":start_index,"match_score":fresh["match_score_before_shootout"],
        "phase_evidence":deepcopy(fresh["phase_evidence"]),
        "shootout_state":deepcopy(state),"closure":deepcopy(fresh["closure"]),
        "annotation_conflicts":deepcopy(fresh["annotation_conflicts"]),
        "match_markers":{"regulation_end":ft["event_id"],"extra_time_start":et["event_id"],
                         "last_pre_penalty_live":fresh["last_pre_penalty_live_event_id"],
                         "match_score_witness":fresh["match_score_witness_event_id"]}}
    template={"template_id":"penalty_shootout","category":"战局故事链","subtype":"点球大战决胜",
              "narrative_goal":"呈现比赛平局的形成、加时未决、双方交替主罚的独立比分与真实决胜过程"}
    g=compile_story({**base,"template":template},candidate,"shootout_state_transition",tasks)
    g["context_candidates"].extend(optional)
    g["diagnostics"].append({"kind":"shootout_phase_and_ledger_unverified",
                             "exact_phase_boundary":None,"closure":fresh["closure"]["basis"]})
    g.update(composition_policy=POLICY,draft_policy="final_tied_arc_then_complete_adjudicated_kicks",
             agent_seed={"file":"initial_edl.json","status":"anchor_preview","first_live_verified":False,
                         "release_authorized":False},legacy_seed={"status":"not_applicable"})
    pack=materialize(g,e,tasks);pack["legacy_seed"]=g["legacy_seed"]
    check(not pack["story_diagnostics"]["missing_required_nodes"],"missing required shootout node")
    report={**base,"status":"ANCHOR_PREVIEW_READY_DEV","subjects":list(TEAMS),
        "match_score":candidate["match_score"],"shootout_score":state["shootout_score"],
        "winner":state["winner"],"decisive_attempt_index":state["decisive_attempt_index"],
        "attempt_count":len(attempts),"scope_start_path_index":start_index,
        "selected_match_goal_ids":[n["goal_roles"][0]["score_binding"]["event_id"] for n in goal_nodes],
        "match_markers":candidate["match_markers"],"context_groups":allgroups,
        "selected_development":[n["node_id"] for n in chosen],
        "closure":candidate["closure"],"selected_event_ids":_ids(e,used),
        "n_segments":len(pack["initial_edl"]),"duration_sec":pack["story_diagnostics"]["duration_sec"]}
    pack["selection_report"]=report
    return report,pack

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("result","evidence","graph","episodes","score","out-dir"):
        p.add_argument("--"+k,required=True,type=Path)
    p.add_argument("--allow-dev",action="store_true")
    a=p.parse_args();d=read(a.result)
    # J2 CLI persisted byte fingerprints: compare by filename, not cwd.
    hashes=d.get("input_sha256",{})
    for path in (a.evidence,a.score):
        expected=[v for k,v in hashes.items() if Path(k).name==path.name]
        check(len(expected)==1 and hashlib.sha256(path.read_bytes()).hexdigest()==expected[0],
              "J2 input hash mismatch: "+str(path))
    report,pack=build(d,read(a.evidence),read(a.graph),read(a.episodes),read(a.score),allow_dev=a.allow_dev)
    a.out_dir.mkdir(parents=True,exist_ok=False)
    write(a.out_dir/"selection_report.json",report)
    if pack:
        for k in ("story_graph","materials","initial_edl","context_pool","observation_tasks","story_diagnostics"):
            write(a.out_dir/(k+".json"),pack[k])
        write(a.out_dir/"legacy_seed_metadata.json",pack["legacy_seed"])
    check(pack is not None,"shootout R3 blocked: "+str(report.get("reason")))

if __name__=="__main__":main()
