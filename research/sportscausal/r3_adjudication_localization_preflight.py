"""N2 semantic graph and localization request, not a renderable preview.

A LIVE annotation for a long adjudication window is not proof that all
frames are first live. Keep the required setback node unresolved until
source-video localization. Never fabricate a crop around action timestamps.
"""
import argparse
from copy import deepcopy
import hashlib
from pathlib import Path
from adjudication_turning_point_discovery import discover,TID
from story_graph_compiler import compile_story
from story_materializer import windows_for
from template_graph import check,read,write

POLICY="adjudication_localization_required"

def _sha(path):
    h=hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""):
            h.update(chunk)
    return h.hexdigest()

def build(result,e,graph,bundle,score,candidate_id,source_sha256,*,allow_dev=False):
    check(isinstance(source_sha256,str) and len(source_sha256)==64 and
          all(x in "0123456789abcdef" for x in source_sha256),"source video SHA256 required")
    fresh=discover(e,graph,bundle,score,allow_dev=allow_dev)
    check({k:v for k,v in result.items() if k!="input_sha256"}==fresh,
          "frozen adjudication discovery mismatch")
    cs=[c for c in fresh["candidates"] if c["candidate_id"]==candidate_id]
    check(len(cs)==1,"unique adjudication candidate required")
    c=deepcopy(cs[0]);d=c["decision_setback"];b=c["effective_goal"]
    actor=d["actor"];w=d["media_window"];eid=b["event_id"]
    atoms=e["atoms"];roles={a["event_id"]:a for a in graph["atoms"]}
    witness_ids=set([d["cancelled_goal_event_id"],d["shot_event_id"]]+d["decision_event_ids"])
    check(len(witness_ids)>=3 and all(atoms[x]["window"]==w for x in witness_ids),
          "decision witness identity mismatch")
    check(roles[d["cancelled_goal_event_id"]]["goal_roles"]["goal_kind"]=="cancelled"
          and roles[d["cancelled_goal_event_id"]]["goal_roles"]["score_binding"] is None,
          "cancelled action must never become effective score")
    ordered=lambda ids:sorted(set(ids),key=lambda x:(atoms[x]["t"],x))
    task_id="observe:adjudication:"+candidate_id
    request={"schema":"sportscausal_adjudication_localization_request_v1",
        "video_id":e["video_id"],"source_video_sha256":source_sha256,
        "candidate_id":candidate_id,"actor":actor,"task_id":task_id,
        "required_event_ids":ordered(witness_ids),
        "source_search_window":deepcopy(w),
        "annotated_action_timestamps":{x:atoms[x]["t"] for x in ordered(witness_ids)},
        "co_window_events":[{"event_id":x,"type":atoms[x]["type"],"t":atoms[x]["t"],
                             "notes":atoms[x].get("notes") or ""}
                            for x in ordered(d["co_window_event_ids"])],
        "score_before":c["score_before_decision"],"score_after":c["score_after_decision"],
        "required_review":["identify the original live attack, shot and ball entering goal",
                           "identify the actual decision and its visible or audible evidence",
                           "locate the complete first-live material and any necessary separate decision clip",
                           "identify and exclude replay, slow motion and unrelated broadcast inserts",
                           "record source-media boundaries and evidence; do not use a fixed crop around annotation timestamps"],
        "status":"LOCALIZATION_REQUIRED","localized_media_windows":[],
        "first_live_verified":False,"release_authorized":False}
    task={"task_id":task_id,"video_id":e["video_id"],"candidate_id":candidate_id,
          "task_type":"adjudication_first_live_localization",
          "event_ids":ordered(witness_ids),"search_interval":deepcopy(w),"media_windows":[],
          "resolved":False,"preview_only":True,"questions":request["required_review"]}
    tasks={t["task_id"]:deepcopy(t) for t in bundle["observation_tasks"]}
    check(task_id not in tasks and len(tasks)==len(bundle["observation_tasks"]),"duplicate task")
    tasks[task_id]=task
    nodes=[]
    def score_node(binding,kind):
        x=binding["event_id"];a=atoms[x];r=roles[x]["goal_roles"]
        check(r["score_binding"]==binding and r["goal_kind"]!="cancelled","invalid score anchor")
        return {"node_id":kind+":"+x,"kind":kind,"predicate":"scoring_outcome",
            "actor":binding["score_beneficiary"],"actor_role":"score_beneficiary",
            "event_ids":[x],"media_windows":[z["window"] for z in windows_for(e,[x])],
            "anchor_t":a["t"],"score":binding["score_after"],
            "goal_event_id":x,"goal_roles":[deepcopy(r)],
            "score_path_index":binding["path_index"],"causal_verified":False}
    if c["prior_score_context"]:
        nodes.append(score_node(c["prior_score_context"],"prior_score_context"))
    nodes.append({"node_id":"decision:"+d["cancelled_goal_event_id"],
        "kind":"adjudication_setback","predicate":"disallowed_goal",
        "actor":actor,"actor_role":"affected_attacking_team","event_ids":[],
        "media_windows":[],"localization_status":"missing_action",
        "semantic_witness_event_ids":ordered(witness_ids),
        "search_interval":deepcopy(w),"anchor_t":d["action_t_sec"],
        "score_before":c["score_before_decision"],"score_after":c["score_after_decision"],
        "score_increment":False,"observation_task_ids":[task_id],"causal_verified":False})
    nodes.append(score_node(b,"effective_score_outcome"))
    decision_id=next(n["node_id"] for n in nodes if n["kind"]=="adjudication_setback")
    phase=set(c["phase_boundary_event_ids"]);ctx=[]
    for x in ordered(c["unselected_context_event_ids"]):
        a=atoms[x];aw=a["window"]
        # Co-window cancellation material belongs only to the review request,
        # never to a back door in the optional context pool.
        if aw[0]<w[1] or aw[1]>b["media_window"][0]:continue
        if any(y["broadcast_phase"]!="LIVE" and y["window"][0]<aw[1] and y["window"][1]>aw[0]
               for y in atoms.values()):continue
        ctx.append({"episode_id":"adjudication_context:"+x,
            "predicate":"phase_boundary" if x in phase else "source_event_context",
            "actor":None,"actor_role":"unassigned_context","event_ids":[x],
            "media_windows":[z["window"] for z in windows_for(e,[x])],"causal_verified":False})
    candidate={**c,"nodes":nodes,"edges":[{"from":a["node_id"],"to":z["node_id"],
        "relation":"observed_narrative_order_not_direct_causation","causal_verified":False}
        for a,z in zip(nodes,nodes[1:])],
        "interval_context":[{"from":decision_id,"to":nodes[-1]["node_id"],
           "certain_interior":[w[1],b["media_window"][0]],"context_candidates":ctx}],
        "observation_task_ids":[task_id]}
    template={"template_id":TID,"category":"关键转折故事链","subtype":"判罚争议与战局转折",
        "narrative_goal":["表现明确判罚造成的进攻受挫及之后实际比分变化；不推断裁判误判或直接跨回合因果"]}
    g=compile_story({"video_id":e["video_id"],"input_tier":e["input_tier"],"template":template},
                    candidate,"adjudication_turning_point",tasks)
    g.update(composition_policy=POLICY,render_authorized=False,
             adapter_authorized=False,first_live_verified=False,release_authorized=False)
    return {"schema":"sportscausal_adjudication_N2_preflight_v1","status":"LOCALIZATION_REQUIRED",
            "story_graph":g,"localization_request":request,"observation_task":task,
            "http_calls":0,"reference_used":False,"render_authorized":False,
            "adapter_authorized":False,"first_live_verified":False,"release_authorized":False}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("result","evidence","graph","episodes","score","source-mp4","out-dir"):
        p.add_argument("--"+k,required=True,type=Path)
    p.add_argument("--candidate-id",required=True)
    p.add_argument("--expected-source-sha256",required=True)
    p.add_argument("--allow-dev",action="store_true")
    a=p.parse_args();d=read(a.result)
    paths=(a.evidence,a.graph,a.episodes,a.score)
    for path in paths:
        expected=[v for k,v in d["input_sha256"].items() if Path(k).name==path.name]
        check(len(expected)==1 and _sha(path)==expected[0],"frozen input hash mismatch "+str(path))
    check(_sha(a.source_mp4)==a.expected_source_sha256,"source MP4 hash mismatch")
    out=build(d,*(read(x) for x in paths),a.candidate_id,a.expected_source_sha256,allow_dev=a.allow_dev)
    a.out_dir.mkdir(parents=True,exist_ok=False)
    write(a.out_dir/"N2_PREFLIGHT.json",out)
    write(a.out_dir/"LOCALIZATION_REQUEST.json",out["localization_request"])
    write(a.out_dir/"story_graph_pending_localization.json",out["story_graph"])
    print(out["status"])

if __name__=="__main__":main()
