"""R2 long alternating-threat discovery + isolated R3 anchor preview.

Use only strict, annotation-grounded attack episodes. Group shared media
within a run without filling gaps; preserve all goal-bearing beats and
at least one representative of every observed actor run. Optional beats
remain available as context, not certified causes or mandatory footage.
"""
from copy import deepcopy
from pathlib import Path
import argparse
from template_graph import check, read, write
from story_graph_compiler import compile_story
from story_materializer import windows_for, materialize


def _windows(evidence, ids):
    return [x["window"] for x in windows_for(evidence, ids)]


def _touch(a, b):
    return any(x <= v and y >= u for x,y in a for u,v in b)


def discover(result, evidence, candidate_id):
    check(result["template_id"] == "alternating_threats"
          and result.get("strict_threat_metric_eligible", True) is True
          and result["video_id"] == evidence["video_id"]
          and result["input_tier"] == evidence["input_tier"], "strict source candidate required")
    matches = [c for c in result["candidates"] if c["candidate_id"] == candidate_id]
    check(len(matches) == 1, "unique candidate required")
    c = matches[0]
    nodes = deepcopy(c["nodes"])
    check(len({n["node_id"] for n in nodes}) == len(nodes), "duplicate episode node")
    check(all(n["predicate"] == "attacking_threat" and n["actor_role"] == "attacking_team"
              and n["actor"] in {"team_1","team_2"} and n["event_ids"]
              and n["media_windows"] == _windows(evidence,n["event_ids"]) for n in nodes),
          "invalid strict episode evidence")
    nodes.sort(key=lambda n:(n["anchor_t"],n["node_id"]))
    # Shared cross-side footage cannot establish an ordered switch without
    # visual review. Keep original candidate intact instead of guessing.
    conflicts = [[a["node_id"],b["node_id"]] for i,a in enumerate(nodes) for b in nodes[i+1:]
                 if a["actor"] != b["actor"] and
                 (a["anchor_t"] == b["anchor_t"] or
                  any(x<v and y>u for x,y in a["media_windows"] for u,v in b["media_windows"]))]
    base = {"schema":"sportscausal_alternating_long_discovery_v1","video_id":evidence["video_id"],
            "input_tier":evidence["input_tier"],"source_candidate_id":candidate_id,
            "first_live_verified":False,"quality_verified":False,"release_authorized":False,
            "http_calls":0,"cross_actor_conflicts":conflicts}
    if conflicts:
        return {**base,"status":"BLOCKED_CROSS_ACTOR_MEDIA_AMBIGUITY","runs":[],"beats":[]}
    runs = []
    for n in nodes:
        if not runs or runs[-1]["actor"] != n["actor"]:
            runs.append({"run_index":len(runs)+1,"actor":n["actor"],"nodes":[]})
        runs[-1]["nodes"].append(n)
    check(len(runs) >= 3, "at least three actor runs required")
    beats = []
    for run in runs:
        groups = []
        for n in run["nodes"]:
            hits = [g for g in groups if _touch(g["media_windows"],n["media_windows"])]
            if hits:
                members = [q for g in hits for q in g["nodes"]] + [n]
                groups = [g for g in groups if g not in hits]
            else:
                members = [n]
            members.sort(key=lambda q:(q["anchor_t"],q["node_id"]))
            ids = sorted({eid for q in members for eid in q["event_ids"]},
                         key=lambda eid:(evidence["atoms"][eid]["t"],eid))
            groups.append({"nodes":members,"event_ids":ids,"media_windows":_windows(evidence,ids)})
        groups.sort(key=lambda g:(g["media_windows"][0][0],g["nodes"][0]["anchor_t"]))
        for g in groups:
            g["beat_id"]="beat:"+str(len(beats)+1)
            g["actor"]=run["actor"]
            g["run_index"]=run["run_index"]
            # Goal action is an independently annotated attack, not a
            # scoreboard-derived actor or a claim of distinct score changes.
            g["goal_action"]=any(role.get("attacking_team")==run["actor"] and
                                role.get("goal_kind")=="ordinary_goal_annotation" and
                                not role.get("role_conflict")
                                for n in g["nodes"] for role in n.get("goal_roles",[]))
            # Explicit save/clearance relation or keeper action evidence is
            # stronger than a bare on-target annotation; not a quality score.
            g["defensive_response"]=any(evidence["atoms"][eid]["type"] in
                         {"Save","Goal_line_clearance"} for eid in g["event_ids"]) or any(
                         p.get("basis")=="explicit_opponent_action_in_keeper_note"
                         for n in g["nodes"] for p in n.get("predicate_evidence",[]))
            g["selected"]=False
            g["selection_reason"]="leave_for_agent_review"
            beats.append(g)
        required = [g for g in groups if g["goal_action"]]
        if not required:
            required = [min(groups,key=lambda g:(not g["defensive_response"],
                        g["media_windows"][0][0],g["beat_id"]))]
        # Preserve the outer extent of the story so P1 can search the full
        # interval between its first and last anchors.
        if run["run_index"] == 1 and groups[0] not in required:
            required.append(groups[0])
        if run["run_index"] == len(runs) and groups[-1] not in required:
            required.append(groups[-1])
        for g in required:
            g["selected"]=True
            g["selection_reason"]="annotated_goal_action" if g["goal_action"] else (
                "run_representative_with_defensive_response" if g["defensive_response"]
                else "run_representative_or_outer_anchor")
        run["beat_ids"]=[g["beat_id"] for g in groups]
        run["selected_beat_ids"]=[g["beat_id"] for g in groups if g["selected"]]
        run["source_node_ids"]=[n["node_id"] for n in run.pop("nodes")]
    return {**base,"status":"ANCHOR_PREVIEW_READY","runs":runs,"beats":beats,
            "scope":"observed_actor_runs_not_continuous_possession_or_dominance"}


def compile_preview(result,evidence,tasks,candidate_id):
    d=discover(result,evidence,candidate_id)
    if d["status"]!="ANCHOR_PREVIEW_READY":
        return d,None
    index={t["task_id"]:t for t in tasks}
    check(len(index)==len(tasks) and all(t["video_id"]==evidence["video_id"] for t in tasks),
          "task source mismatch")
    original=next(c for c in result["candidates"] if c["candidate_id"]==candidate_id)
    selected=[g for g in d["beats"] if g["selected"]]
    nodes=[]
    for g in selected:
        # One semantic beat may contain several episode perspectives and
        # several disjoint physical windows; materializer never fills gaps.
        ns=g["nodes"]
        node=deepcopy(ns[0])
        node.update(node_id=g["beat_id"],event_ids=g["event_ids"],media_windows=g["media_windows"],
                    core_event_ids=sorted({eid for n in ns for eid in n["core_event_ids"]}),
                    goal_roles=[deepcopy(r) for n in ns for r in n.get("goal_roles",[])],
                    predicate_evidence=[deepcopy(p) for n in ns for p in n.get("predicate_evidence",[])],
                    observation_task_ids=sorted({t for n in ns for t in n.get("observation_task_ids",[])}),
                    source_episode_ids=[n["episode_id"] for n in ns],
                    run_index=g["run_index"],selection_reason=g["selection_reason"],
                    source_episode_nodes=deepcopy(ns))
        # Keep window and anchor time consistent with the merged beat.
        node["window"]=[g["media_windows"][0][0],g["media_windows"][-1][1]]
        nodes.append(node)
    edges=[{"from":a["node_id"],"to":b["node_id"],
            "relation":"temporal_attack_response_order","causal_verified":False}
           for a,b in zip(nodes,nodes[1:])]
    intervals=[]
    for a,b in zip(nodes,nodes[1:]):
        lo,hi=a["media_windows"][-1][1],b["media_windows"][0][0]
        candidates=[]
        if lo<hi:
            for g in d["beats"]:
                if not g["selected"] and all(lo<=x<y<=hi for x,y in g["media_windows"]):
                    candidates.extend(deepcopy(g["nodes"]))
        intervals.append({"from":a["node_id"],"to":b["node_id"],
                          "certain_interior":[lo,hi] if lo<hi else None,
                          "context_candidates":candidates})
    c={**deepcopy(original),"candidate_id":candidate_id+":long","nodes":nodes,"edges":edges,
       "interval_context":intervals,"source_full_candidate_id":candidate_id}
    graph=compile_story(result,c,"alternate",index)
    # Preserve any optional beat that crosses a gap boundary as an explicitly
    # unselected pool entry; never fabricate a clean interior window.
    known={n["node_id"] for n in graph["context_candidates"]}
    for g in d["beats"]:
        if not g["selected"]:
            for n in g["nodes"]:
                if n["node_id"] not in known:
                    graph["context_candidates"].append({**deepcopy(n),"context_role":"unselected_threat",
                                                        "from":None,"to":None})
    graph["draft_policy"]="actor_run_anchor_first_not_narrative_complete"
    graph["composition_policy"]="alternating_run_representatives"
    graph["source_full_candidate_id"]=candidate_id
    graph["agent_seed"]={"file":"initial_edl.json","status":"anchor_preview",
                         "first_live_verified":False,"release_authorized":False}
    graph["legacy_seed"]={"status":"not_applicable"}
    b=materialize(graph,evidence,index)
    b["legacy_seed"]=graph["legacy_seed"]
    b["selection_report"]={"source_candidate_id":candidate_id,
                           "selected_beat_ids":[g["beat_id"] for g in selected],
                           "unselected_beat_ids":[g["beat_id"] for g in d["beats"] if not g["selected"]],
                           "source_episode_count":len(original["nodes"]),"run_count":len(d["runs"]),
                           "beat_count":len(d["beats"]),"first_live_verified":False,
                           "causal_verified":False,"quality_verified":False}
    return d,b


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("result","evidence","tasks","candidate-id","out-dir"):
        p.add_argument("--"+k,required=True)
    a=p.parse_args()
    d,b=compile_preview(read(a.result),read(a.evidence),read(a.tasks)["tasks"],a.candidate_id)
    out=Path(a.out_dir)
    out.mkdir(parents=True,exist_ok=False)
    write(out/"long_discovery.json",d)
    if b:
        for name in ("story_graph","materials","initial_edl","context_pool","observation_tasks",
                     "story_diagnostics","selection_report"):
            write(out/(name+".json"),b[name])
        write(out/"legacy_seed_metadata.json",b["legacy_seed"])


if __name__=="__main__":
    main()
