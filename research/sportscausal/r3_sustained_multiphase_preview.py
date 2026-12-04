"""L7.2 isolated multiphase sustained-threat R3 preview.
Recompute discovery and composition from frozen sources. Retain phase-local
anchors, opposing interruption and actual phase boundary, not continuous possession.
No benchmark references or API.
"""
import argparse
from copy import deepcopy
import hashlib
from pathlib import Path
from sustained_threat_discovery import discover
from sustained_threat_phase_composition import compose
from r3_layered_phase_preview import _beat_node,_ids,_windows,_goal_ids
from goal_role_semantics import is_goal,cancelled_goal
from story_graph_compiler import compile_story
from story_materializer import materialize
from template_graph import check,read,write

POLICY="sustained_threat_multiphase_development"

def _shared_outcome_anchor(nodes, phase_index, actor, outcome_ids, ws):
    """Exact co-window + shared source membership only; no proximity binding."""
    overlap=[n for n in nodes if any(x<v and y>u for x,y in ws
                                    for u,v in n["media_windows"])]
    if len(overlap)!=1:
        return None
    n=overlap[0]
    if (len(ws)==1 and n["media_windows"]==ws
            and n["kind"]=="sustained_attack_episode"
            and n.get("phase_index")==phase_index and n.get("actor")==actor
            and not n.get("phase_goal_event_ids")
            and set(n["event_ids"]).intersection(outcome_ids)):
        return n["node_id"]
    return None

def build(result,composition,e,graph,bundle,score,candidate_id,*,allow_dev=False):
    fresh=discover(e,graph,bundle,score,allow_dev=allow_dev)
    check({k:v for k,v in result.items() if k!="input_sha256"}==fresh,"frozen sustained threat discovery mismatch")
    composed=compose(fresh,score)
    check(composition==composed,"frozen multiphase composition mismatch")
    matches=[c for c in composed["candidates"] if c["candidate_id"]==candidate_id]
    check(len(matches)==1,"unique multiphase candidate required")
    c=deepcopy(matches[0]);actor=c["subjects"][0];lo,hi=c["observed_interval"]
    beats={b["beat_id"]:b for b in fresh["physical_beats"]}
    nodes=[];picked={}
    for phase_index,p in enumerate(c["phases"],1):
        group=[beats[i] for i in p["beat_ids"]]
        first_strict=next(i for i,b in enumerate(group) if b["grade"]=="strict_threat")
        selected={group[0]["beat_id"]:["phase_opening"]}
        if first_strict>1:
            selected.setdefault(group[first_strict-1]["beat_id"],[]).append("development_before_first_strict_threat")
        for b in group:
            if b["grade"]=="strict_threat":
                selected.setdefault(b["beat_id"],[]).append("independent_strict_threat")
            if _goal_ids(e,b["event_ids"]):
                selected.setdefault(b["beat_id"],[]).append("localized_goal_action")
        selected.setdefault(group[-1]["beat_id"],[]).append("phase_closing_attempt")
        picked.update(selected)
        for b in group:
            if b["beat_id"] not in selected:continue
            n=_beat_node(e,b,phase_index,"+".join(selected[b["beat_id"]]))
            n["kind"]="sustained_attack_episode"
            n["evidence_grade"]=b["grade"]
            # Actual co-window response evidence enriches the physical shot,
            # without inventing an actor or a causal relation.
            support=[a["event_id"] for a in e["atoms"].values() if
                     a["broadcast_phase"]=="LIVE" and not a.get("enrichment_provenance") and
                     a.get("type") in {"Save","Goal_line_clearance","Defensive_action"} and
                     a.get("notes") and a["window"] in b["media_windows"]]
            n["event_ids"]=_ids(e,n["event_ids"]+support)
            n["media_windows"]=_windows(e,n["event_ids"])
            n["co_window_defensive_context_ids"]=_ids(e,support)
            nodes.append(n)
    for p in c["interruption_runs"]:
        for bid in p["beat_ids"]:
            b=beats[bid]
            n=_beat_node(e,b,None,"observed_opponent_interruption")
            n["kind"]="sustained_opponent_interruption"
            n["predicate"]="opponent_threat_interruption" if b["grade"]=="strict_threat" else "opponent_attempt_interruption"
            check(n["actor"]!=actor and not n["phase_goal_event_ids"],"invalid opponent interruption")
            nodes.append(n)
    gap_lo=c["phases"][0]["observed_interval"][1]
    gap_hi=c["phases"][1]["observed_interval"][0]
    for eid in c["phase_boundary_event_ids"]:
        a=e["atoms"][eid];w=a["window"]
        check(a["type"] in {"Half_time","Full_time"} and not a.get("enrichment_provenance")
              and a["broadcast_phase"]=="LIVE" and gap_lo<=w[0]<w[1]<=gap_hi,
              "invalid source phase boundary window")
        nodes.append({"node_id":"sustained_boundary:"+eid,"kind":"sustained_phase_boundary",
            "predicate":"observed_phase_boundary","actor":None,"actor_role":"none",
            "event_ids":[eid],"media_windows":_windows(e,[eid]),"anchor_t":a["t"],
            "phase_goal_event_ids":[],"selection_reason":"explicit_phase_boundary",
            "causal_verified":False})
    selected_score=[];unselected_outcome=[];shared_outcomes=[]
    phase_outcomes=[(i,p,s) for i,p in enumerate(c["phases"],1) for s in p["localized_score_context"]]
    for phase_index,p,s in phase_outcomes:
        phase_lo,phase_hi=p["observed_interval"]
        roles=[r for r in s.get("goal_roles",[]) if r.get("score_binding") and
               not r.get("role_conflict") and r.get("goal_kind")!="cancelled"]
        if len(roles)!=1:
            unselected_outcome.append({"episode_id":s["episode_id"],"reason":"ambiguous_score_action"})
            continue
        role=roles[0];bind=role["score_binding"];eid=bind["event_id"]
        a=e["atoms"][eid]
        check(eid in s["event_ids"] and is_goal(a) and not cancelled_goal(a)
              and a["broadcast_phase"]=="LIVE" and a["t"]==bind["action_t_sec"]
              and a["window"]==bind["media_window"] and bind["score_beneficiary"]==actor,
              "invalid localized score action")
        if any(eid in n["phase_goal_event_ids"] for n in nodes):
            selected_score.append(eid);continue
        ws=_windows(e,s["event_ids"])
        overlaps=any(x<v and y>u for x,y in ws for n in nodes for u,v in n["media_windows"])
        shared=_shared_outcome_anchor(nodes,phase_index,actor,s["event_ids"],ws) if overlaps else None
        if len(ws)!=1 or not phase_lo<=ws[0][0]<ws[0][1]<=phase_hi or (overlaps and not shared):
            unselected_outcome.append({"episode_id":s["episode_id"],"reason":"outcome_window_overlap_or_outside_scope",
                                       "goal_event_id":eid})
            continue
        # Outcome identity is bound; executor and shooter can remain null.
        nodes.append({"node_id":"sustained_score:"+eid,"kind":"sustained_score_outcome",
            "predicate":"scoring_outcome","phase_index":phase_index,"actor":None,"actor_role":"unassigned_attack_actor",
            "event_ids":_ids(e,s["event_ids"]),"media_windows":ws,"anchor_t":a["t"],
            "score_beneficiary":bind["score_beneficiary"],"score":bind["score_after"],
            "goal_executor":role.get("goal_executor"),"goal_roles":[deepcopy(role)],
            "phase_goal_event_ids":[eid],"source_episode_ids":[s["episode_id"]],
            "selection_reason":"localized_score_result_context","attacking_actor_inferred":False,
            "causal_verified":False})
        if shared:
            nodes[-1]["shared_attack_anchor_id"]=shared
            nodes[-1]["selection_reason"]="localized_score_result_shared_physical_material"
            shared_outcomes.append({"goal_event_id":eid,"attack_anchor_id":shared,
                                    "media_window":deepcopy(ws[0])})
        selected_score.append(eid)
    nodes.sort(key=lambda n:(n["media_windows"][0][0],bool(n.get("shared_attack_anchor_id")),n["anchor_t"],n["node_id"]))
    check(all(a["media_windows"][-1][1]<=b["media_windows"][0][0]
              or (b.get("shared_attack_anchor_id")==a["node_id"]
                  and b["media_windows"]==a["media_windows"])
              for a,b in zip(nodes,nodes[1:])),
          "overlapping sustained threat anchors")
    used={i for n in nodes for i in n["event_ids"]}
    gaps=[{"from":a["node_id"],"to":b["node_id"],
           "certain_interior":[a["media_windows"][-1][1],b["media_windows"][0][0]],"context_candidates":[]}
          for a,b in zip(nodes,nodes[1:]) if a["media_windows"][-1][1]<=b["media_windows"][0][0]]
    optional=[]
    # All source-bound optional events remain accessible to P1.
    for eid in _ids(e,[i for i,a in e["atoms"].items() if i not in used and
                        a["broadcast_phase"]=="LIVE" and lo<=a["t"]<=hi]):
        ws=_windows(e,[eid])
        row={"node_id":"sustained_context:"+eid,"event_ids":[eid],"media_windows":ws,
             "predicate":"source_event_context","causal_verified":False}
        gap=next((g for g in gaps if g["certain_interior"][0]<=ws[0][0]<ws[-1][1]<=g["certain_interior"][1]),None)
        if gap:gap["context_candidates"].append(row)
        else:optional.append({**row,"context_role":"unselected_source_context","from":None,"to":None})
    unresolved=[]
    for q in graph["goal_bindings"].get("unresolved",[]):
        if lo<=q["confirmation_t_sec"]<=hi:
            unresolved.append(deepcopy(q))
    tasks={t["task_id"]:deepcopy(t) for t in bundle["observation_tasks"]}
    cid=candidate_id+":long";tid="observe:"+cid
    check(tid not in tasks,"duplicate sustained task")
    tasks[tid]={"task_id":tid,"candidate_id":cid,"video_id":e["video_id"],
        "task_type":"sustained_threat_verification","event_ids":_ids(e,used),
        "search_interval":[lo,hi],"media_windows":[],"resolved":False,"preview_only":True,
        "questions":["verify each independent attack and associated defensive response",
                     "verify localized score outcomes and actual executor; do not infer actor from score",
                     "search for meaningful tactical development, not uninterrupted possession or gap filling",
                     "verify complete first-live action windows"]}
    pending={q["path_index"] for q in unresolved}
    refs=[tid]+[t["task_id"] for t in tasks.values() if t.get("task_type")=="missing_goal_localization"
                and t.get("score_path_index") in pending]
    def relation(a,b):
        if b.get("shared_attack_anchor_id")==a["node_id"]:return "co_window_attack_and_bound_score_outcome"
        if b["kind"]=="sustained_opponent_interruption":return "observed_opponent_interrupts_attack_sequence"
        if b["kind"]=="sustained_phase_boundary":return "observed_phase_ends"
        if a["kind"] in {"sustained_phase_boundary","sustained_opponent_interruption"}:
            return "same_actor_attack_resumption_after_interruption"
        if a.get("phase_index")!=b.get("phase_index"):return "observed_cross_phase_order"
        return "observed_attack_development_order"
    candidate={**c,"candidate_id":cid,"nodes":nodes,
        "edges":[{"from":a["node_id"],"to":b["node_id"],"relation":relation(a,b),
                  "causal_verified":False} for a,b in zip(nodes,nodes[1:])],
        "interval_context":gaps,"post_last_anchor_context_candidates":[],
        "unlocalized_score_context":unresolved,"unselected_localized_score_context":unselected_outcome,
        "observation_task_ids":refs}
    template={"template_id":"sustained_threat","category":"攻防战术故事链","subtype":"一方连续威胁",
        "narrative_goal":["呈现同一球队多个独立攻势阶段的前序发展、明确威胁、真实对手中断、阶段边界、攻势恢复和有证据支持的结果，不虚构连续控球或直接因果"]}
    base={"schema":"sportscausal_sustained_multiphase_long_v1","video_id":e["video_id"],"input_tier":e["input_tier"],
          "http_calls":0,"first_live_verified":False,"causal_verified":False,"quality_verified":False,"release_authorized":False}
    g=compile_story({**base,"template":template},candidate,"sustained_attack_run",tasks)
    g["context_candidates"].extend(optional)
    g["diagnostics"].append({"kind":"observed_multiphase_attack_not_continuous_possession",
         "unlocalized_score_context":unresolved,"unselected_localized_score_context":unselected_outcome})
    g.update(composition_policy=POLICY,draft_policy="attack_anchor_first_not_narrative_complete",
        agent_seed={"file":"initial_edl.json","status":"anchor_preview","first_live_verified":False,
                    "release_authorized":False},legacy_seed={"status":"not_applicable"})
    out=materialize(g,e,tasks);out["legacy_seed"]=g["legacy_seed"]
    check(not out["story_diagnostics"]["missing_required_nodes"],"missing sustained anchor")
    report={**base,"status":"ANCHOR_PREVIEW_READY_DEV" if fresh["status"].endswith("_DEV") else "ANCHOR_PREVIEW_READY",
        "subjects":[actor],"observed_interval":[lo,hi],"selected_beats":picked,
        "phase_boundary_event_ids":c["phase_boundary_event_ids"],"interruption_runs":c["interruption_runs"],
        "phase_count":len(c["phases"]),"outside_scope_unlocalized_score_context":[deepcopy(q) for q in graph["goal_bindings"].get("unresolved",[]) if q["confirmation_t_sec"]<lo],
        "selected_score_goal_ids":selected_score,"shared_score_outcome_anchors":shared_outcomes,"unlocalized_score_context":unresolved,
        "unselected_localized_score_context":unselected_outcome,"selected_event_ids":_ids(e,used),
        "n_segments":len(out["initial_edl"]),"duration_sec":out["story_diagnostics"]["duration_sec"],
        "reference_used":False}
    out["selection_report"]=report
    return report,out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("result","composition","evidence","graph","episodes","score","out-dir"):
        p.add_argument("--"+k,required=True,type=Path)
    p.add_argument("--candidate-id",required=True);p.add_argument("--allow-dev",action="store_true")
    a=p.parse_args();d=read(a.result);paths=(a.evidence,a.graph,a.episodes,a.score)
    for path in paths:
        expected=[v for k,v in d["input_sha256"].items() if Path(k).name==path.name]
        check(len(expected)==1 and hashlib.sha256(path.read_bytes()).hexdigest()==expected[0],
              "L1 input hash mismatch: "+str(path))
    report,out=build(d,read(a.composition),*(read(x) for x in paths),a.candidate_id,allow_dev=a.allow_dev)
    a.out_dir.mkdir(parents=True,exist_ok=False)
    write(a.out_dir/"selection_report.json",report)
    for k in ("story_graph","materials","initial_edl","context_pool","observation_tasks","story_diagnostics"):
        write(a.out_dir/(k+".json"),out[k])
    write(a.out_dir/"legacy_seed_metadata.json",out["legacy_seed"])

if __name__=="__main__":main()
