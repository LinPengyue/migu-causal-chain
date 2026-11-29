"""R3 isolated preview for single-core turning-point stories.

Select a small source-bound skeleton, leaving the discovery pool available
for the original Story Agent. No reference stories, new time windows,
causal certification, rendering or model calls.
"""
import argparse
import re
from copy import deepcopy
from pathlib import Path

from episode_semantics import Roles, opposite
from single_core_narrative_discovery import phase_bounds
from story_materializer import materialize, windows_for
from template_graph import check, read, write


def compile_preview(discovery, graph, evidence, tasks, candidate_id):
    check(discovery["schema"]=="sportscausal_single_core_discovery_v1"
          and graph["schema"]=="v3r_general_role_graph_v1", "wrong source schema")
    check(all(x["video_id"]==evidence["video_id"] and x["input_tier"]==evidence["input_tier"]
              for x in (discovery,graph)), "source mismatch")
    by={a["event_id"]:a for a in graph["atoms"]}
    check(len(by)==len(graph["atoms"]) and set(by)==set(evidence["atoms"]), "atom coverage mismatch")
    for eid,a in by.items():
        check(all(a.get(k)==evidence["atoms"][eid].get(k) for k in
                  ("type","t","window","broadcast_phase","notes","attributes"))
              and a["broadcast_phase"]=="LIVE", "source atom mismatch")
    hits=[c for c in discovery["candidates"] if c["candidate_id"]==candidate_id]
    check(len(hits)==1, "unique single-core candidate required")
    c=deepcopy(hits[0])
    check(c["status"]=="SINGLE_CORE_NARRATIVE_HYPOTHESIS_UNVERIFIED"
          and c["context_selection_status"]=="NOT_SELECTED", "expected unselected hypothesis")
    core=c["core"]; a,b=core["start_event_id"],core["outcome_event_id"]
    paths=core["path_alternatives"]
    check(bool(paths) and all(p["event_ids"][0]==a and p["event_ids"][-1]==b for p in paths),
          "invalid core path")
    common=set(paths[0]["event_ids"])
    for p in paths[1:]:
        common.intersection_update(p["event_ids"])
    ids=[eid for eid in paths[0]["event_ids"] if eid in common]
    check(len(ids)==len(set(ids)) and all(eid in by for eid in ids), "invalid core member")
    role=deepcopy(by[b]["goal_roles"]); binding=role["score_binding"]; actor=core["actor"]
    check(binding==core["score_binding"] and binding["event_id"]==b
          and binding["score_beneficiary"]==actor and c["subjects"]==[actor]
          and core["start_t"]==by[a]["t"] and core["outcome_t"]==by[b]["t"],
          "core identity mismatch")
    bounds=phase_bounds(core,graph,evidence["duration_sec"])
    check(bounds==c["score_phase_bounds"],"score phase boundary mismatch")
    task_index={t["task_id"]:t for t in tasks}
    refs=core["observation_task_ids"]
    check(len(task_index)==len(tasks) and all(t["video_id"]==evidence["video_id"] for t in tasks)
          and set(refs)<=set(task_index),"observation task mismatch")
    def windows(event_ids):
        return [x["window"] for x in windows_for(evidence,event_ids)]
    all_core=set(core["event_ids"])
    check(all_core=={eid for p in paths for eid in p["event_ids"]},"core provenance mismatch")
    full_w=windows(core["event_ids"]); left,right=full_w[0][0],full_w[-1][1]
    core_w=windows(ids)
    nodes=[{"node_id":"core:"+str(binding["path_index"]),"node_type":"anchor",
            "kind":"score_outcome","predicate":"scoring_outcome","actor":actor,
            "actor_role":"score_beneficiary","actor_hypothesis":deepcopy(core.get("actor_hypothesis")),
            "event_ids":ids,"media_windows":core_w,"anchor_t":by[b]["t"],
            "score":binding["score_after"],"score_path_index":binding["path_index"],
            "goal_roles":[role],"required":True,"material_ids":[],"long_relation_core":True,
            "observation_task_ids":refs,"source_core_id":core["core_id"]}]
    pool=c["context_pool"]
    check(len({u["context_id"] for u in pool})==len(pool),"duplicate context ID")
    for u in pool:
        eids=u["event_ids"]
        check(len(eids)==1 and eids[0] in by and not all_core.intersection(eids)
              and not u["selected"] and u["causal_verified"] is False,"invalid context membership")
        w=windows(eids)
        check(w==u["source_windows"] and u["action_interval"]==[by[eids[0]]["t"]]*2,
              "context time mismatch")
        lo,hi=w[0]
        check((u["region"]=="before_core" and bounds["before_start_sec"] is not None
               and bounds["before_start_sec"]<=lo<hi<=left)
              or (u["region"]=="after_core" and bounds["after_end_sec"] is not None
                  and right<=lo<hi<=bounds["after_end_sec"]),"context outside phase")
    def has(u, side, kinds):
        return any(x["actor"]==side and x["kind"] in kinds and x["actor_status"]=="ANNOTATION_BOUND"
                   for x in u["role_claims"])
    def overlap(w,z):
        return w[0]<z[1] and z[0]<w[1]
    def competing(u):
        # Distinguish explicitly contested footage from a clean recovery
        # anchor; contested units remain available for Story-First.
        return any(v is not u and has(v,opposite(actor),{"observed_recovery","observed_possession"})
                   and overlap(u["source_windows"][0],v["source_windows"][0]) for v in pool)
    before=[u for u in pool if u["region"]=="before_core" and
            has(u,actor,{"observed_recovery"}) and not competing(u)]
    before.sort(key=lambda u:(-u["action_interval"][1],u["context_id"]))
    roles=Roles(evidence.get("teams"))
    other=opposite(actor)
    aliases=[re.escape(k) for k,v in roles.aliases.items() if v==other]
    opp_shot=re.compile(r"(?:"+"|".join(sorted(aliases,key=len,reverse=True))+r")[^，。；！？,;.!?]{0,32}(?:射门|打门|抽射)")
    def response_rank(u):
        a=by[u["event_ids"][0]]
        # An explicitly described opposing shot is more informative than
        # generic attacker metadata; neither establishes causal continuity.
        if opp_shot.search(a.get("notes") or ""):
            return 0
        if any(x["team"]==other for x in roles.claims(a,["Attacker"])):
            return 1
        return 2
    after=[u for u in pool if u["region"]=="after_core" and
           has(u,actor,{"observed_defensive_response","goalkeeper_rescue"})]
    after.sort(key=lambda u:(response_rank(u),u["action_interval"][0],u["context_id"]))
    selected={}
    for options,predicate in ((before,"earlier_recovery_context"),(after,"defensive_follow_through")):
        if not options:
            continue
        u=options[0]; selected[u["context_id"]]=predicate
        nodes.append({"node_id":"seed:"+predicate,"node_type":"anchor",
                      "kind":"editorial_context_anchor","predicate":predicate,
                      "actor":actor,"actor_role":"annotation_bound_context",
                      "event_ids":u["event_ids"],"media_windows":windows(u["event_ids"]),
                      "anchor_t":u["action_interval"][1],"required":True,"material_ids":[],
                      "observation_task_ids":[],"context_source_id":u["context_id"],
                      "causal_verified":False})
    nodes.sort(key=lambda n:n["media_windows"][0][0])
    decisions=[]; context=[]
    for u in pool:
        sid=u["context_id"]; chosen=selected.get(sid)
        decisions.append({"context_id":sid,"selected":bool(chosen),"role":chosen,
                          "reason":"source_bound_editorial_anchor" if chosen else "leave_for_agent_review"})
        if chosen:
            continue
        w=windows(u["event_ids"])
        prior=next((n for n in reversed(nodes) if n["media_windows"][-1][1]<=w[0][0]),None)
        following=next((n for n in nodes if n["media_windows"][0][0]>=w[-1][1]),None)
        claims=u["role_claims"]
        context.append({**deepcopy(u),"episode_id":sid,"media_windows":w,
                        "predicate":claims[0]["kind"] if claims else "chain_context_only",
                        "actor":claims[0]["actor"] if claims and len({x["actor"] for x in claims})==1 else None,
                        "actor_role":"context_hypothesis",
                        "context_role":"inter_anchor" if prior and following else "peripheral_context",
                        "from":prior["node_id"] if prior else None,
                        "to":following["node_id"] if following else None})
    template=discovery["template"]
    g={"schema":"sportscausal_story_graph_v1","video_id":evidence["video_id"],
       "input_tier":evidence["input_tier"],"story_id":candidate_id,
       "template_id":template["template_id"],"category":template["category"],"subtype":template["subtype"],
       "narrative_goal":list(template["narrative_goal"])+[
           "Develop the turning point with role-bound prior competition and later defensive response; do not claim these separate passages are one continuous possession."],
       # Use the same existing adapter contract as multi-core relation
       # stories: one goal-containing representative, other clips protected.
       "operator":"long_relation_narrative","composition_policy":"single_core_expansion",
       "subjects":c["subjects"],"nodes":nodes,
       "edges":[{"from":x["node_id"],"to":y["node_id"],"edge_type":"editorial_turning_point_sequence",
                 "causal_verified":False} for x,y in zip(nodes,nodes[1:])],
       "context_candidates":context,"path_alternatives":deepcopy(paths),
       "direct_observation_task_ids":sorted(set(refs)),"source_candidate":c,
       "strict_threat_metric_eligible":False,
       "diagnostics":[{"kind":"single_core_anchor_preview_not_narrative_complete",
                       "selection_policy":"nearest_uncontested_recovery_and_first_explicit_pressure_response",
                       "context_selection":decisions}],
       "quality_verified":False,"first_live_verified":False,"release_authorized":False}
    bundle=materialize(g,evidence,task_index)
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
    doc=read(a.tasks)
    tasks=doc["tasks"] if "tasks" in doc else doc["observation_tasks"]
    b=compile_preview(read(a.discovery),read(a.graph),read(a.evidence),tasks,a.candidate_id)
    out=Path(a.out_dir); out.mkdir(parents=True,exist_ok=False)
    for k in ("story_graph","materials","initial_edl","context_pool","observation_tasks","story_diagnostics","selection_report"):
        write(out/(k+".json"),b[k])
    write(out/"legacy_seed_metadata.json",b["legacy_seed"])


if __name__=="__main__":
    main()
