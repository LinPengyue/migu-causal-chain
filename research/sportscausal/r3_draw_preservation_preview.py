"""K2: anchor-first scoreless draw preservation, using frozen K1 discovery.

Independent pressure, positive defensive response, own attack context and
terminal closure are kept distinct. A selected window is never a verified
causal link, match-clock phase, or proof of first-live footage.
"""
import argparse
from copy import deepcopy
import hashlib
from pathlib import Path
from draw_preservation_discovery import discover
from r3_lead_preservation_preview import _ids, _ws, _native
from story_graph_compiler import compile_story
from story_materializer import materialize
from template_graph import check,read,write

POLICY="draw_preservation_pressure_response_closure"

def select_groups(groups,c):
    """Role coverage rather than a clip quota or match-specific time bins."""
    selected={}
    by={g["group_id"]:g for g in groups}
    def eligible(ids):return [by[i] for i in ids]
    def mark(g,reason):selected.setdefault(g["group_id"],[]).append(reason)
    def endpoints(gs,reason):
        if gs:
            mark(gs[0],reason+"_first")
            if len(gs)>1:mark(gs[-1],reason+"_last")
    paired=eligible(c["paired_pressure_response_group_ids"])
    responses=eligible(c["defensive_response_group_ids"])
    pressure=eligible(c["opponent_attempt_group_ids"])
    strict=eligible(c["strict_threat_group_ids"])
    endpoints(paired,"paired_pressure_response")
    endpoints([g for g in responses if g not in paired],"independent_defensive_response")
    endpoints(strict,"strict_opponent_threat")
    endpoints([g for g in pressure if g not in paired],"opponent_attempt")
    own=eligible(c["own_attempt_group_ids"])
    if own:
        # Do not suppress contradictory evidence of the defender's own
        # attacking actions. Prefer actual danger, then later context.
        g=max(own,key=lambda g:(c["defending_team"] in g["strict_threat_teams"],
            g["media_windows"][-1][1],g["group_id"]))
        mark(g,"defender_own_attack_context")
    return selected

def build(result,e,graph,bundle,score,*,allow_dev=False):
    dev=result.get("terminal_evidence",{}).get("terminal_basis","").startswith("dev_")
    check(not dev or allow_dev,"terminal conflict requires explicit development opt-in")
    fresh=discover(e,graph,bundle,score,allow_dev=allow_dev,allow_dev_terminal_note=dev)
    check({k:v for k,v in result.items() if k!="input_sha256"}==fresh,"frozen draw discovery mismatch")
    base={"schema":"sportscausal_draw_preservation_long_v1","video_id":e["video_id"],
          "input_tier":e["input_tier"],"http_calls":0,"first_live_verified":False,
          "quality_verified":False,"causal_verified":False,"release_authorized":False}
    if fresh["status"] not in {"CANDIDATE_READY","CANDIDATE_READY_DEV"}:
        return {**base,"status":"NOT_READY","reason":fresh["reason"]},None
    closure=deepcopy(fresh["terminal_evidence"]);c=fresh["candidate"]
    subject=c["defending_team"];opponent=c["opponent_team"]
    groups=fresh["groups"];selected=select_groups(groups,c)
    nodes=[]
    def node(nid,ids,role,actor,kind,**extra):
        ids=_ids(e,ids);ws=_ws(e,ids)
        check(len(ws)==1,"draw anchor requires one physical window")
        nodes.append({"node_id":nid,"kind":kind,"predicate":role,"actor":actor,
            "actor_role":"match_boundary" if actor is None else "observed_team",
            "event_ids":ids,"media_windows":ws,"anchor_t":max(e["atoms"][i]["t"] for i in ids),
            "causal_verified":False,**extra})
    node("draw:opening",[closure["opening_event_id"]],"draw_opening_kickoff",None,
         "opening_observation",score="0:0")
    for g in groups:
        if g["group_id"] not in selected:continue
        check(not g["ambiguous"],"ambiguous selected draw evidence")
        if subject in g["rescue_teams"]:
            role="draw_paired_pressure_response" if opponent in g["attacking_teams"] else "draw_defensive_response"
            actor=subject
        elif opponent in g["attacking_teams"]:
            role="draw_opponent_threat" if opponent in g["strict_threat_teams"] else "draw_opponent_attempt"
            actor=opponent
        else:
            check(subject in g["attacking_teams"],"unbound draw group actor")
            role,actor="draw_own_attack_context",subject
        node(g["group_id"],g["event_ids"],role,actor,"draw_pressure_response",
             source_episode_ids=g["source_episode_ids"],evidence_perspectives=g["perspectives"],
             selection_reason=selected[g["group_id"]])
    node("draw:terminal",[closure["full_time_event_id"]],
         "draw_terminal_note_conflict" if dev else "draw_full_time",None,"terminal_observation",
         score=closure["terminal_score"],terminal_evidence=closure)
    nodes.sort(key=lambda n:n["media_windows"][0])
    check(nodes[0]["node_id"]=="draw:opening" and nodes[-1]["node_id"]=="draw:terminal","draw boundary order")
    check(all(a["media_windows"][-1][1]<=b["media_windows"][0][0]
              for a,b in zip(nodes,nodes[1:])),"overlapping draw anchors")
    used={i for n in nodes for i in n["event_ids"]}
    lo,hi=closure["opening_window"][0],closure["full_time_window"][1]
    gaps=[{"from":a["node_id"],"to":b["node_id"],
           "certain_interior":[a["media_windows"][-1][1],b["media_windows"][0][0]],"context_candidates":[]}
          for a,b in zip(nodes,nodes[1:])]
    optional=[]
    for eid in _ids(e,[i for i,a in e["atoms"].items() if i not in used and
                        a["broadcast_phase"]=="LIVE" and lo<=a["t"]<=hi]):
        ws=_ws(e,[eid]);row={"node_id":"draw_context:"+eid,"event_ids":[eid],
            "media_windows":ws,"predicate":"source_event_context","causal_verified":False}
        gap=next((g for g in gaps if g["certain_interior"][0]<=ws[0][0]<ws[-1][1]<=g["certain_interior"][1]),None)
        if gap:gap["context_candidates"].append(row)
        else:optional.append({**row,"context_role":"unselected_source_context","from":None,"to":None})
    cid="draw_preservation:"+subject+":long";tid="observe:"+cid
    tasks={t["task_id"]:deepcopy(t) for t in bundle["observation_tasks"]}
    check(tid not in tasks,"duplicate draw task")
    tasks[tid]={"task_id":tid,"candidate_id":cid,"video_id":e["video_id"],
        "task_type":"draw_preservation_verification","event_ids":_ids(e,used),
        "search_interval":[lo,hi],"media_windows":[],"resolved":False,"preview_only":True,
        "questions":["verify actual opponent attempts and defensive responses; do not invent a shot for rescue-only annotation",
        "verify opening and terminal whistle and score independently, including terminal note/type conflict",
        "verify first-live source windows; episode asymmetry is not continuous dominance or verified causality"]}
    candidate={"candidate_id":cid,"subjects":[subject],"nodes":nodes,
        "edges":[{"from":a["node_id"],"to":b["node_id"],"relation":"observed_draw_story_order",
                  "causal_verified":False} for a,b in zip(nodes,nodes[1:])],
        "interval_context":gaps,"post_last_anchor_context_candidates":[],
        "terminal_evidence":closure,"terminal_basis":closure["terminal_basis"],
        "defending_team":subject,"opponent_team":opponent,"pressure_profile":deepcopy(c),
        "observation_task_ids":[tid]}
    template={"template_id":"draw_preservation","category":"战局故事链","subtype":"苦守保平",
        "narrative_goal":["呈现平局背景下的对手反复攻势、本方真实防守回应和终场保平，保留本方进攻事实，不将射门次数当作控球优势"]}
    g=compile_story({**base,"template":template},candidate,"draw_pressure_response",tasks)
    g["context_candidates"].extend(optional)
    g["diagnostics"].append({"kind":"terminal_annotation_unverified","basis":closure["terminal_basis"],
        "original_type":closure["terminal_original_type"]})
    g.update(composition_policy=POLICY,draft_policy="draw_anchor_first_not_narrative_complete",
        development_terminal_note=dev,
        agent_seed={"file":"initial_edl.json","status":"anchor_preview","first_live_verified":False,
                    "release_authorized":False},legacy_seed={"status":"not_applicable"})
    out=materialize(g,e,tasks);out["legacy_seed"]=g["legacy_seed"]
    check(not out["story_diagnostics"]["missing_required_nodes"],"missing draw anchor")
    report={**base,"status":"ANCHOR_PREVIEW_READY_DEV" if fresh["status"].endswith("_DEV") else "ANCHOR_PREVIEW_READY",
        "subjects":[subject],"terminal":closure,"selected_groups":selected,"selected_event_ids":_ids(e,used),
        "pressure_profile":deepcopy(c),"n_segments":len(out["initial_edl"]),
        "duration_sec":out["story_diagnostics"]["duration_sec"],"reference_used":False}
    out["selection_report"]=report
    return report,out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("result","evidence","graph","episodes","score","out-dir"):
        p.add_argument("--"+k,required=True,type=Path)
    p.add_argument("--allow-dev",action="store_true")
    a=p.parse_args();d=read(a.result)
    paths=(a.evidence,a.graph,a.episodes,a.score)
    for path in paths:
        expected=[v for k,v in d["input_sha256"].items() if Path(k).name==path.name]
        check(len(expected)==1 and hashlib.sha256(path.read_bytes()).hexdigest()==expected[0],
              "K1 input hash mismatch: "+str(path))
    report,out=build(d,*(read(x) for x in paths),allow_dev=a.allow_dev)
    a.out_dir.mkdir(parents=True,exist_ok=False)
    write(a.out_dir/"selection_report.json",report)
    if out:
        for k in ("story_graph","materials","initial_edl","context_pool","observation_tasks","story_diagnostics"):
            write(a.out_dir/(k+".json"),out[k])
        write(a.out_dir/"legacy_seed_metadata.json",out["legacy_seed"])
    check(out is not None,"draw R3 blocked: "+str(report.get("reason")))

if __name__=="__main__":main()
