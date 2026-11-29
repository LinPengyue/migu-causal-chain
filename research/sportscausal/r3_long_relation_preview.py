"""R3: compile an isolated long-relation hypothesis into a native R3 preview.

Core goal units are required. Select at most one role-bound recurring attempt
before the first core and one role-bound attacking follow-through after the
last core, as initial editorial anchors. Other evidence stays in the pool.
Do not invent windows, claim causality, read references or invoke an API.
"""
import argparse
from copy import deepcopy
from pathlib import Path

from story_materializer import materialize, windows_for
from template_graph import check, read, write


def compile_preview(discovery, graph, evidence, tasks, candidate_id):
    check(discovery["schema"]=="sportscausal_long_relation_discovery_v1"
          and graph["schema"]=="v3r_general_role_graph_v1","wrong source schema")
    check(all(x["video_id"]==evidence["video_id"] and x["input_tier"]==evidence["input_tier"]
              for x in (discovery,graph)),"source mismatch")
    by={a["event_id"]:a for a in graph["atoms"]}
    check(len(by)==len(graph["atoms"]) and set(by)==set(evidence["atoms"]),"atom coverage mismatch")
    for eid,a in by.items():
        raw=evidence["atoms"][eid]
        check(all(a.get(k)==raw.get(k) for k in ("type","t","window","broadcast_phase","notes","attributes")),
              "source atom mismatch")
    hits=[c for c in discovery["candidates"] if c["candidate_id"]==candidate_id]
    check(len(hits)==1,"unique long candidate required")
    c=deepcopy(hits[0]); cores=c["cores"]
    check(c["status"]=="LONG_NARRATIVE_HYPOTHESIS_UNVERIFIED" and len(cores)>=2
          and c["context_selection_status"]=="NOT_SELECTED","expected frozen unselected hypothesis")
    task_index={t["task_id"]:t for t in tasks}
    check(len(task_index)==len(tasks) and all(t["video_id"]==evidence["video_id"] for t in tasks),
          "observation task source mismatch")
    nodes=[]; used=set(); paths=[]; direct=set(); decisions=[]
    def windows(ids):
        return [g["window"] for g in windows_for(evidence,ids)]
    for core in cores:
        alts=core["path_alternatives"]
        check(bool(alts),"missing local path")
        a,b=core["start_event_id"],core["outcome_event_id"]
        check(all(p["event_ids"][0]==a and p["event_ids"][-1]==b for p in alts),"local path endpoint mismatch")
        common=set(alts[0]["event_ids"])
        for p in alts[1:]: common.intersection_update(p["event_ids"])
        ids=[x for x in alts[0]["event_ids"] if x in common]
        check(not used.intersection(ids),"overlapping core membership")
        used.update(ids)
        role=deepcopy(by[b]["goal_roles"]); binding=role["score_binding"]
        check(binding==core["score_binding"] and binding["event_id"]==b,"score binding mismatch")
        check(core["actor"]==binding["score_beneficiary"] and by[a]["t"]==core["start_t"]
              and by[b]["t"]==core["outcome_t"],"core identity mismatch")
        i=binding["path_index"]; refs=core["observation_task_ids"]
        check(set(refs)<=set(task_index),"missing core observation task")
        direct.update(refs)
        nodes.append({"node_id":"core:"+str(i),"node_type":"anchor","kind":"score_outcome",
            "predicate":"scoring_outcome","actor":binding["score_beneficiary"],"actor_role":"score_beneficiary",
            "actor_hypothesis":deepcopy(core.get("actor_hypothesis")),"event_ids":ids,
            "media_windows":windows(ids),"anchor_t":by[b]["t"],"score":binding["score_after"],
            "score_path_index":i,"goal_roles":[role],"required":True,"material_ids":[],
            "long_relation_core":True,"observation_task_ids":refs,"source_core_id":core["core_id"]})
        paths.extend(deepcopy(alts))
    check(all(x["score_path_index"]+1==y["score_path_index"] and
              x["goal_roles"][0]["score_binding"]["score_after"]==y["goal_roles"][0]["score_binding"]["score_before"]
              and x["media_windows"][-1][1]<y["media_windows"][0][0]
              for x,y in zip(nodes,nodes[1:])),"long score/chronology mismatch")
    first,last=nodes[0],nodes[-1]
    pool=c["context_pool"]
    check(len({u["context_id"] for u in pool})==len(pool),"duplicate context IDs")
    # Validate every retrieved event, not just the selected material.
    for u in pool:
        ids=u["event_ids"]
        check(bool(ids) and len(ids)==len(set(ids)) and not u["selected"],"invalid context unit")
        check(u["source_windows"]==[evidence["atoms"][x]["window"] for x in ids],"context source window mismatch")
        windows(ids)
    def eligible(u):
        return not used.intersection(u["event_ids"])
    def setup(u):
        return (u["kind"]=="recurring_restart_attempt" and u["region"]=="before_first_core"
                and u.get("actor_status")=="ANNOTATION_BOUND" and u.get("actor")==first["actor"]
                and windows(u["event_ids"])[-1][1]+2<first["media_windows"][0][0] and eligible(u))
    def follow(u):
        return (u["region"]=="after_last_core" and u.get("associated_core_id")==cores[-1]["core_id"]
                and any(r["actor"]==last["actor"] and r["predicate"]=="attacking_attempt"
                        and r["event_id"] in u["event_ids"] for r in u.get("role_claims",[]))
                and last["media_windows"][-1][1]+2<windows(u["event_ids"])[0][0] and eligible(u))
    # Prefer the nearest supported setup and the first supported follow-through.
    # Never choose an unresolved restart by borrowing the subsequent goal team.
    before=sorted((u for u in pool if setup(u)),key=lambda u:(-u["action_interval"][1],u["context_id"]))
    after=sorted((u for u in pool if follow(u)),key=lambda u:(u["action_interval"][0],u["context_id"]))
    selected={}
    for candidates,role,actor in ((before,"tactical_attempt",first["actor"]),
                                   (after,"attacking_follow_through",last["actor"])):
        if not candidates: continue
        u=candidates[0]; ids=u["event_ids"]
        if not eligible(u): continue
        selected[u["context_id"]]=role; used.update(ids)
        nodes.append({"node_id":"seed:"+role,"node_type":"anchor","kind":"editorial_context_anchor",
            "predicate":role,"actor":actor,"actor_role":"annotation_bound_context",
            "event_ids":ids,"media_windows":windows(ids),"anchor_t":u["action_interval"][1],
            "required":True,"material_ids":[],"observation_task_ids":[],
            "context_source_id":u["context_id"],"causal_verified":False})
    nodes.sort(key=lambda n:n["media_windows"][0][0])
    context=[]
    for u in pool:
        sid=u["context_id"]; selected_role=selected.get(sid)
        decisions.append({"context_id":sid,"selected":bool(selected_role),
            "role":selected_role,"reason":"source_bound_theme_anchor" if selected_role else "leave_for_agent_review"})
        if selected_role: continue
        w=windows(u["event_ids"])
        left=next((n for n in reversed(nodes) if n["media_windows"][-1][1]<=w[0][0]),None)
        right=next((n for n in nodes if n["media_windows"][0][0]>=w[-1][1]),None)
        context.append({**deepcopy(u),"media_windows":w,"episode_id":sid,
            "predicate":u["kind"],"actor_role":"context_hypothesis",
            "context_role":"inter_anchor" if left and right else "peripheral_context",
            "from":left["node_id"] if left else None,"to":right["node_id"] if right else None})
    template=discovery["template"]
    g={"schema":"sportscausal_story_graph_v1","video_id":evidence["video_id"],"input_tier":evidence["input_tier"],
        "story_id":candidate_id,"template_id":template["template_id"],"category":template["category"],
        "subtype":template["subtype"],"narrative_goal":list(template["narrative_goal"])+[
          "Develop the shared tactical motif across distinct score transitions; contextual attacks are not proof of continuous possession or direct causation."],
        "operator":"long_relation_narrative","subjects":c["subjects"],"nodes":nodes,
        "edges":[{"from":a["node_id"],"to":b["node_id"],"edge_type":"editorial_motif_sequence",
                  "causal_verified":False} for a,b in zip(nodes,nodes[1:])],
        "context_candidates":context,"path_alternatives":paths,"direct_observation_task_ids":sorted(direct),
        "source_candidate":c,"strict_threat_metric_eligible":False,
        "diagnostics":[{"kind":"long_relation_preview_not_narrative_complete",
            "selection_policy":"nearest_annotated_attempt_and_first_supported_follow_through",
            "context_selection":decisions}],
        "quality_verified":False,"first_live_verified":False,"release_authorized":False}
    bundle=materialize(g,evidence,task_index)
    # A goal unit may occupy several disjoint source clips. Preserve all
    # clips but only its actual goal-containing row may carry goal_action.
    # Adapter uses anchor binding to identify that representative.
    bundle["story_graph"]["agent_seed"]={"file":"initial_edl.json","status":"anchor_preview",
        "first_live_verified":False,"release_authorized":False}
    bundle["legacy_seed"]={"status":"not_applicable"}
    bundle["story_graph"]["legacy_seed"]=deepcopy(bundle["legacy_seed"])
    bundle["selection_report"]={"candidate_id":candidate_id,"selected_context":selected,
        "decisions":decisions,"quality_verified":False,"http_calls":0}
    return bundle


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("discovery","graph","evidence","tasks","candidate-id","out-dir"):
        p.add_argument("--"+k,required=True)
    a=p.parse_args()
    task_doc=read(a.tasks)
    tasks=task_doc["tasks"] if "tasks" in task_doc else task_doc["observation_tasks"]
    b=compile_preview(read(a.discovery),read(a.graph),read(a.evidence),tasks,a.candidate_id)
    out=Path(a.out_dir); out.mkdir(parents=True,exist_ok=False)
    for k in ("story_graph","materials","initial_edl","context_pool","observation_tasks","story_diagnostics","selection_report"):
        write(out/(k+".json"),b[k])
    write(out/"legacy_seed_metadata.json",b["legacy_seed"])


if __name__=="__main__":
    main()
