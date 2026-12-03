"""L2: one-side threat development with distinct outcome context.

Select independent strict threats and representative attempts, preserve
source-bound defensive responses and localized score actions. Missing
score actions are observation opportunities, never fabricated media.
No reference story or score-derived attacking actor.
"""
import argparse
from copy import deepcopy
import hashlib
from pathlib import Path
from sustained_threat_discovery import discover
from r3_layered_phase_preview import _beat_node,_ids,_windows,_goal_ids
from goal_role_semantics import is_goal,cancelled_goal
from story_graph_compiler import compile_story
from story_materializer import materialize
from template_graph import check,read,write

POLICY="sustained_threat_role_bound_development"

def build(result,e,graph,bundle,score,candidate_id,*,allow_dev=False):
    fresh=discover(e,graph,bundle,score,allow_dev=allow_dev)
    check({k:v for k,v in result.items() if k!="input_sha256"}==fresh,"frozen sustained threat discovery mismatch")
    matches=[c for c in fresh["candidates"] if c["candidate_id"]==candidate_id]
    check(len(matches)==1,"unique sustained threat candidate required")
    c=deepcopy(matches[0]);actor=c["subjects"][0];lo,hi=c["observed_interval"]
    beats={b["beat_id"]:b for b in fresh["physical_beats"]}
    group=[beats[i] for i in c["beat_ids"]]
    first_strict=next(i for i,b in enumerate(group) if b["grade"]=="strict_threat")
    picked={group[0]["beat_id"]:["opening_attempt_or_threat"]}
    if first_strict>1:
        picked.setdefault(group[first_strict-1]["beat_id"],[]).append("development_before_first_strict_threat")
    for b in group:
        if b["grade"]=="strict_threat":
            picked.setdefault(b["beat_id"],[]).append("independent_strict_threat")
        if _goal_ids(e,b["event_ids"]):
            picked.setdefault(b["beat_id"],[]).append("localized_goal_action")
    picked.setdefault(group[-1]["beat_id"],[]).append("last_observed_attack")
    nodes=[]
    for b in group:
        if b["beat_id"] not in picked:continue
        n=_beat_node(e,b,1,"+".join(picked[b["beat_id"]]))
        n["kind"]="sustained_attack_episode"
        n.pop("phase_index",None)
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
    selected_score=[];unselected_outcome=[]
    for s in c["localized_score_context"]:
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
        if len(ws)!=1 or not lo<=ws[0][0]<ws[0][1]<=hi or any(
                x<v and y>u for x,y in ws for n in nodes for u,v in n["media_windows"]):
            unselected_outcome.append({"episode_id":s["episode_id"],"reason":"outcome_window_overlap_or_outside_scope",
                                       "goal_event_id":eid})
            continue
        # Outcome identity is bound; executor and shooter can remain null.
        nodes.append({"node_id":"sustained_score:"+eid,"kind":"sustained_score_outcome",
            "predicate":"scoring_outcome","actor":None,"actor_role":"unassigned_attack_actor",
            "event_ids":_ids(e,s["event_ids"]),"media_windows":ws,"anchor_t":a["t"],
            "score_beneficiary":bind["score_beneficiary"],"score":bind["score_after"],
            "goal_executor":role.get("goal_executor"),"goal_roles":[deepcopy(role)],
            "phase_goal_event_ids":[eid],"source_episode_ids":[s["episode_id"]],
            "selection_reason":"localized_score_result_context","attacking_actor_inferred":False,
            "causal_verified":False})
        selected_score.append(eid)
    nodes.sort(key=lambda n:(n["media_windows"][0][0],n["anchor_t"],n["node_id"]))
    check(all(a["media_windows"][-1][1]<=b["media_windows"][0][0] for a,b in zip(nodes,nodes[1:])),
          "overlapping sustained threat anchors")
    used={i for n in nodes for i in n["event_ids"]}
    gaps=[{"from":a["node_id"],"to":b["node_id"],
           "certain_interior":[a["media_windows"][-1][1],b["media_windows"][0][0]],"context_candidates":[]}
          for a,b in zip(nodes,nodes[1:])]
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
    candidate={**c,"candidate_id":cid,"nodes":nodes,
        "edges":[{"from":a["node_id"],"to":b["node_id"],"relation":"observed_attack_development_order",
                  "causal_verified":False} for a,b in zip(nodes,nodes[1:])],
        "interval_context":gaps,"post_last_anchor_context_candidates":[],
        "unlocalized_score_context":unresolved,"unselected_localized_score_context":unselected_outcome,
        "observation_task_ids":refs}
    template={"template_id":"sustained_threat","category":"攻防战术故事链","subtype":"一方连续威胁",
        "narrative_goal":["呈现同一球队多次独立进攻的前序发展、明确威胁、对方防守回应及有证据支持的进攻结果，不虚构连续控球或未定位的进球"]}
    base={"schema":"sportscausal_sustained_threat_long_v1","video_id":e["video_id"],"input_tier":e["input_tier"],
          "http_calls":0,"first_live_verified":False,"causal_verified":False,"quality_verified":False,"release_authorized":False}
    g=compile_story({**base,"template":template},candidate,"sustained_attack_run",tasks)
    g["context_candidates"].extend(optional)
    g["diagnostics"].append({"kind":"observed_attack_run_not_continuous_possession",
         "unlocalized_score_context":unresolved,"unselected_localized_score_context":unselected_outcome})
    g.update(composition_policy=POLICY,draft_policy="attack_anchor_first_not_narrative_complete",
        agent_seed={"file":"initial_edl.json","status":"anchor_preview","first_live_verified":False,
                    "release_authorized":False},legacy_seed={"status":"not_applicable"})
    out=materialize(g,e,tasks);out["legacy_seed"]=g["legacy_seed"]
    check(not out["story_diagnostics"]["missing_required_nodes"],"missing sustained anchor")
    report={**base,"status":"ANCHOR_PREVIEW_READY_DEV" if fresh["status"].endswith("_DEV") else "ANCHOR_PREVIEW_READY",
        "subjects":[actor],"observed_interval":[lo,hi],"selected_beats":picked,
        "selected_score_goal_ids":selected_score,"unlocalized_score_context":unresolved,
        "unselected_localized_score_context":unselected_outcome,"selected_event_ids":_ids(e,used),
        "n_segments":len(out["initial_edl"]),"duration_sec":out["story_diagnostics"]["duration_sec"],
        "reference_used":False}
    out["selection_report"]=report
    return report,out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("result","evidence","graph","episodes","score","out-dir"):
        p.add_argument("--"+k,required=True,type=Path)
    p.add_argument("--candidate-id",required=True);p.add_argument("--allow-dev",action="store_true")
    a=p.parse_args();d=read(a.result);paths=(a.evidence,a.graph,a.episodes,a.score)
    for path in paths:
        expected=[v for k,v in d["input_sha256"].items() if Path(k).name==path.name]
        check(len(expected)==1 and hashlib.sha256(path.read_bytes()).hexdigest()==expected[0],
              "L1 input hash mismatch: "+str(path))
    report,out=build(d,*(read(x) for x in paths),a.candidate_id,allow_dev=a.allow_dev)
    a.out_dir.mkdir(parents=True,exist_ok=False)
    write(a.out_dir/"selection_report.json",report)
    for k in ("story_graph","materials","initial_edl","context_pool","observation_tasks","story_diagnostics"):
        write(a.out_dir/(k+".json"),out[k])
    write(a.out_dir/"legacy_seed_metadata.json",out["legacy_seed"])

if __name__=="__main__":main()
