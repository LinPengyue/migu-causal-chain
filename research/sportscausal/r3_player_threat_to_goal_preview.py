"""M2 player-led anchor preview on frozen M1 discovery.
Keep focal identity separate from team score/context. No reference or API.
"""
import argparse
from copy import deepcopy
import hashlib
from pathlib import Path
from player_threat_to_goal_discovery import discover,TID
from episode_relation_evidence import chain_edges
from r3_layered_phase_preview import _ids,_windows
from story_graph_compiler import compile_story
from story_materializer import materialize
from template_graph import check,read,write

POLICY="player_identity_bound_threat_then_goal"
SUPPORT={"Shot","Pass","Assist","Dribble_past","Save","Defensive_action",
         "Goal_line_clearance","Win_an_aerial_duel"}

def _support(e,by,edges,ids):
    """Only adjacent predicted members in exactly the same atomic window.
    Shared footage is context, not a claim about the focal player.
    """
    used=set(ids);result=set()
    for x in ids:
        a=e["atoms"][x]
        for y in by:
            if y in used:continue
            b=e["atoms"][y]
            if (b["type"] in SUPPORT and b["broadcast_phase"]=="LIVE"
                and not b.get("enrichment_provenance") and b.get("notes")
                and a["window"]==b["window"]
                and ((x,y) in edges or (y,x) in edges)):
                result.add(y)
    return _ids(e,result)

def build(result,e,graph,bundle,score,candidate_id,*,allow_dev=False):
    fresh=discover(e,graph,bundle,score,allow_dev=allow_dev)
    check({k:v for k,v in result.items() if k!="input_sha256"}==fresh,
          "frozen player discovery mismatch")
    matches=[x for x in fresh["candidates"] if x["candidate_id"]==candidate_id]
    check(len(matches)==1,"unique player candidate required")
    c=deepcopy(matches[0]);p=c["player"];team=p["team"];lo,hi=c["observed_interval"]
    by={a["event_id"]:a for a in graph["atoms"]}
    ci=chain_edges(e,by);nodes=[]
    for b in c["player_attack_beats"]:
        check(b["player"]==p and b["shot_event_ids"],"attack player mismatch")
        support=_support(e,by,ci,b["event_ids"])
        ids=_ids(e,b["event_ids"]+support)
        check(_windows(e,ids)==b["media_windows"],"attack support extends footage")
        nodes.append({"node_id":b["beat_id"],"kind":"player_attack",
            "predicate":"player_independent_threat" if b["grade"]=="strict_threat" else "player_independent_attempt",
            "actor":team,"actor_role":"attacking_team","focal_player":deepcopy(p),
            "player_action_event_ids":deepcopy(b["shot_event_ids"]),
            "identity_claims":deepcopy(b["identity_claims"]),
            "evidence_grade":b["grade"],"event_ids":ids,"media_windows":_windows(e,ids),
            "anchor_t":e["atoms"][b["shot_event_ids"][0]]["t"],
            "co_window_context_ids":support,
            "selection_reason":"independently_bound_focal_player_attack",
            "causal_verified":False})
    for g in c["scoring_goals"]:
        eid=g["event_id"];b=g["score_binding"];a=e["atoms"][eid]
        check(g["player"]==p and b["event_id"]==eid and
              b["score_beneficiary"]==team and b["media_window"]==a["window"],
              "focal goal identity mismatch")
        support=_support(e,by,ci,[eid])
        ids=_ids(e,[eid]+support)
        check(_windows(e,ids)==g["media_windows"],"goal support extends footage")
        nodes.append({"node_id":"player_goal:"+eid,"kind":"player_goal",
            "predicate":"player_scoring_outcome","actor":team,"actor_role":"goal_executor_team",
            "focal_player":deepcopy(p),"player_action_event_ids":[eid],
            "goal_event_id":eid,"goal_roles":[deepcopy(by[eid]["goal_roles"])],
            "score":b["score_after"],"score_beneficiary":team,"score_path_index":b["path_index"],
            "event_ids":ids,"media_windows":_windows(e,ids),"anchor_t":a["t"],
            "co_window_context_ids":support,"selection_reason":"independently_bound_focal_player_goal",
            "causal_verified":False})
    nodes.sort(key=lambda n:(n["media_windows"][0][0],n["anchor_t"],n["node_id"]))
    check(nodes and nodes[0]["kind"]=="player_attack" and nodes[-1]["kind"]=="player_goal",
          "missing player threat-to-goal arc")
    check(all(a["media_windows"][-1][1]<b["media_windows"][0][0]
              for a,b in zip(nodes,nodes[1:])),"nonindependent player anchor footage")
    selected={eid for n in nodes for eid in n["event_ids"]}
    focal_goals={g["event_id"] for g in c["scoring_goals"]}
    score_context=[deepcopy(b) for b in c["intervening_score_bindings"] if b["event_id"] not in focal_goals]
    context_scores={b["event_id"]:b for b in score_context}
    gaps=[{"from":a["node_id"],"to":b["node_id"],
           "certain_interior":[a["media_windows"][-1][1],b["media_windows"][0][0]],"context_candidates":[]}
          for a,b in zip(nodes,nodes[1:])]
    optional=[]
    for eid in _ids(e,[x for x in c["unselected_context_event_ids"] if x not in selected]):
        a=e["atoms"][eid];ws=_windows(e,[eid])
        row={"node_id":"player_context:"+eid,"event_ids":[eid],"media_windows":ws,
             "predicate":"other_score_context" if eid in context_scores else "source_event_context",
             "actor":None,"actor_role":"unassigned_context",
             "causal_verified":False}
        if eid in context_scores:
            row["score_binding"]=deepcopy(context_scores[eid])
        gap=next((g for g in gaps if g["certain_interior"][0]<=ws[0][0]<ws[-1][1]<=g["certain_interior"][1]),None)
        if gap:gap["context_candidates"].append(row)
        else:optional.append({**row,"context_role":"unselected_source_context","from":None,"to":None})
    tasks={t["task_id"]:deepcopy(t) for t in bundle["observation_tasks"]}
    sid=candidate_id+":long";tid="observe:player:"+candidate_id
    check(tid not in tasks and len(tasks)==len(bundle["observation_tasks"]),"duplicate task")
    tasks[tid]={"task_id":tid,"candidate_id":sid,"video_id":e["video_id"],
        "task_type":"player_story_verification","event_ids":_ids(e,selected),
        "search_interval":[lo,hi],"media_windows":[],"resolved":False,"preview_only":True,
        "questions":["verify the same focal player's identity at each core action",
                     "verify complete first-live action and distinct earlier attacks",
                     "find role-supported useful buildup or setbacks, without attributing teammate actions to the player",
                     "check score context and narrative relevance, not continuous possession or direct causation"]}
    candidate={**c,"candidate_id":sid,"nodes":nodes,
        "edges":[{"from":a["node_id"],"to":b["node_id"],
                  "relation":"same_player_observed_development_order","causal_verified":False}
                 for a,b in zip(nodes,nodes[1:])],
        "interval_context":gaps,"post_last_anchor_context_candidates":[],
        "other_score_context":score_context,"observation_task_ids":[tid]}
    template={"template_id":TID,"category":"人物故事链","subtype":"同一球员先参与威胁后得分",
        "narrative_goal":["呈现同一球员独立威胁、攻势发展及后续有效进球；区分队友和对手的行为及比分背景，不虚构直接因果或连续控球"]}
    base={"video_id":e["video_id"],"input_tier":e["input_tier"],"template":template}
    g=compile_story(base,candidate,"player_threat_then_goal",tasks)
    g["context_candidates"].extend(optional)
    g.update(composition_policy=POLICY,draft_policy="player_anchor_first_not_narrative_complete",
             focal_player=deepcopy(p),agent_seed={"file":"initial_edl.json","status":"anchor_preview",
             "first_live_verified":False,"release_authorized":False},legacy_seed={"status":"not_applicable"})
    out=materialize(g,e,tasks);out["legacy_seed"]=g["legacy_seed"]
    check(not out["story_diagnostics"]["missing_required_nodes"],"missing focal anchor")
    out["selection_report"]={"candidate_id":candidate_id,"player":p,"observed_interval":[lo,hi],
        "selected_shot_ids":_ids(e,[x for n in nodes if n["kind"]=="player_attack" for x in n["player_action_event_ids"]]),
        "selected_goal_ids":_ids(e,list(focal_goals)),
        "other_score_context":score_context,"n_context_events":len(c["unselected_context_event_ids"]),
        "n_segments":len(out["initial_edl"]),"duration_sec":out["story_diagnostics"]["duration_sec"],
        "reference_used":False,"http_calls":0,"first_live_verified":False,"release_authorized":False}
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("result","evidence","graph","episodes","score","out-dir"):
        p.add_argument("--"+k,required=True,type=Path)
    p.add_argument("--candidate-id",required=True);p.add_argument("--allow-dev",action="store_true")
    a=p.parse_args();d=read(a.result);paths=(a.evidence,a.graph,a.episodes,a.score)
    for path in paths:
        expected=[v for k,v in d["input_sha256"].items() if Path(k).name==path.name]
        check(len(expected)==1 and hashlib.sha256(path.read_bytes()).hexdigest()==expected[0],
              "M1 input hash mismatch "+str(path))
    out=build(d,*(read(x) for x in paths),a.candidate_id,allow_dev=a.allow_dev)
    a.out_dir.mkdir(parents=True,exist_ok=False)
    for k in ("story_graph","materials","initial_edl","context_pool","observation_tasks","story_diagnostics","selection_report"):
        write(a.out_dir/(k+".json"),out[k])
    write(a.out_dir/"legacy_seed_metadata.json",out["legacy_seed"])

if __name__=="__main__":main()
