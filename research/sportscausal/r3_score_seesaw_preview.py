"""I2: symmetric score-seesaw story over frozen I1 source evidence.

Use the full verified score-binding path, actual attack/rescue annotations
and native terminal evidence. Select independent development by leader-run
phase, not by a fixed number of clips per score interval. All causal edges
are hypotheses; source time gaps are never silently materialized.
"""
from copy import deepcopy
import argparse
from pathlib import Path
from score_seesaw_discovery import discover
from score_state_patterns import _score
from r2bc_patterns import validate_sources
from r3_big_win_preview import _local_support,_ids,_ws,_overlap
from goal_role_semantics import is_goal,cancelled_goal
from story_graph_compiler import compile_story
from story_materializer import materialize
from template_graph import check,read,write

POLICY="score_seesaw_symmetric_leader_runs"
TEAMS=("team_1","team_2")

def goal_function(binding,previous_leader):
    before=_score({"score":binding["score_before"]})
    after=_score({"score":binding["score_after"]})
    actor=binding["score_beneficiary"]
    delta=tuple(y-x for x,y in zip(before,after))
    check(delta in {(1,0),(0,1)} and actor in TEAMS,"invalid score transition")
    i=delta.index(1)
    pre,post=before[i]-before[1-i],after[i]-after[1-i]
    if post==0:return "equalize"
    if pre==0:
        return "take_lead" if previous_leader is None else (
            "reverse_lead" if previous_leader!=actor else "restore_lead")
    return "extend_lead" if post>0 else "reduce_deficit"

def groups(e,bundle,lo,hi,used,anchor_windows):
    rows=[]
    def add(ids,predicate,actor,refs):
        ids=_ids(e,ids)
        if not ids or set(ids)&used:return
        if any(e["atoms"][i]["broadcast_phase"]!="LIVE" for i in ids):return
        if any(is_goal(e["atoms"][i]) and not cancelled_goal(e["atoms"][i]) for i in ids):return
        ws=_ws(e,ids)
        if len(ws)!=1 or ws[0][0]<lo or ws[0][1]>hi or _overlap(ws,anchor_windows):return
        rows.append({"event_ids":ids,"media_windows":ws,"predicate":predicate,
                     "actor":actor,"source_episode_ids":refs})
    for ep in bundle["episodes"]:
        if ep["predicate"] in {"attacking_threat","attacking_attempt","goalkeeper_rescue"} and ep["actor"] in TEAMS:
            add(ep["event_ids"],ep["predicate"],ep["actor"],[ep["episode_id"]])
    for a in e["atoms"].values():
        if a["broadcast_phase"]=="LIVE" and is_goal(a) and cancelled_goal(a):
            add([a["event_id"]],"cancelled_attempt",None,[])
    clusters=[]
    for r in sorted(rows,key=lambda x:(x["media_windows"][0],x["predicate"],x["event_ids"])):
        hits=[g for g in clusters if any(_overlap(r["media_windows"],p["media_windows"])
                                       or set(r["event_ids"])&set(p["event_ids"]) for p in g)]
        clusters=[g for g in clusters if g not in hits]
        clusters.append([p for g in hits for p in g]+[r])
    out=[]
    for g in clusters:
        ids=_ids(e,[i for p in g for i in p["event_ids"]]);ws=_ws(e,ids)
        if len(ws)!=1:continue
        roles=sorted({(p["predicate"],p["actor"] or "") for p in g})
        out.append({"event_ids":ids,"media_windows":ws,
                    "perspectives":g,"functions":[list(x) for x in roles],
                    "anchor_t":max(e["atoms"][i]["t"] for i in ids),
                    "source_episode_ids":sorted({i for p in g for i in p["source_episode_ids"]})})
    return sorted(out,key=lambda x:(x["media_windows"][0],x["event_ids"]))

def select_phase(gs):
    """Choose meaningful role coverage across a leader run, not each goal gap.

    Prefer strict threats to attempts, and shared attack/rescue footage.
    Never infer an actor from score beneficiary, choose a restart for filler,
    or force an empty role to exist. Each material group is selected once.
    """
    picked={}
    def choose(options,label):
        if not options:return
        x=max(options,key=lambda g:(len({tuple(f) for f in g["functions"]}),
                                    g["anchor_t"],g["group_id"]))
        picked.setdefault(x["group_id"],[]).append(label)
    for actor in TEAMS:
        for kind in ("attacking_threat","attacking_attempt"):
            options=[g for g in gs if [kind,actor] in g["functions"]]
            if options:
                choose(options,actor+"_attack")
                break
    for actor in TEAMS:
        options=[g for g in gs if ["goalkeeper_rescue",actor] in g["functions"]]
        covered=[g for g in options if g["group_id"] in picked]
        choose(covered or options,actor+"_rescue")
    choose([g for g in gs if ["cancelled_attempt",""] in g["functions"]],"cancelled_attempt")
    return picked

def build(result,e,graph,bundle,score,*,allow_dev=False):
    check(result==discover(e,graph,bundle,score,allow_dev=allow_dev,
                           min_reversals=result["min_reversals"]),"frozen seesaw discovery mismatch")
    base={"schema":"sportscausal_score_seesaw_long_v1","video_id":e["video_id"],
          "input_tier":e["input_tier"],"http_calls":0,"first_live_verified":False,
          "quality_verified":False,"release_authorized":False}
    def blocked(reason,**extra):return {**base,"status":"NOT_READY","reason":reason,**extra},None
    if result["status"]!="CANDIDATE_READY":return blocked(result["reason"])
    by=validate_sources(e,graph,bundle,score)
    c=deepcopy(result["candidate"]);terminal=deepcopy(result["terminal_evidence"])
    opening=c["nodes"][0]["action_time_interval"][0]
    score_nodes=c["nodes"][1:];support=[];previous_leader=None
    for n in score_nodes:
        b=n["goal_roles"][0]["score_binding"];eid=b["event_id"]
        check(n["media_windows"]==_ws(e,n["event_ids"]) and eid in n["event_ids"],
              "invalid frozen score anchor")
        n["event_ids"]=_local_support(e,by,n);n["media_windows"]=_ws(e,n["event_ids"])
        fn=goal_function(b,previous_leader)
        n.update(seesaw_score=True,seesaw_goal_function=fn,
                 canonical_state_subject=n["actor"],actor=b["score_beneficiary"],
                 actor_role="score_beneficiary")
        if fn in {"take_lead","reverse_lead","restore_lead","extend_lead"}:
            previous_leader=b["score_beneficiary"]
        support.append({"goal_event_id":eid,"score_path_index":n["score_path_index"],
                        "function":fn,"score_beneficiary":b["score_beneficiary"],
                        "event_ids":n["event_ids"],"media_windows":n["media_windows"],
                        "unselected_gaps":[[x[1],y[0]] for x,y in zip(n["media_windows"],n["media_windows"][1:])],
                        "goal_action_completeness_verified":False})
    closure={"node_id":"score_seesaw:full_time","kind":"terminal_observation",
             "predicate":"match_full_time","actor":None,"score":terminal["terminal_score"],
             "event_ids":[terminal["full_time_event_id"]],
             "media_windows":_ws(e,[terminal["full_time_event_id"]]),
             "anchor_t":terminal["full_time_t_sec"],"terminal_evidence":terminal}
    anchors=score_nodes+[closure]
    if any(a["media_windows"][-1][1]>b["media_windows"][0][0] for a,b in zip(anchors,anchors[1:])):
        return blocked("overlapping_score_support")
    used={i for n in anchors for i in n["event_ids"]}
    check(sum(len(n["event_ids"]) for n in anchors)==len(used),"duplicate anchor event")
    aws=[w for n in anchors for w in n["media_windows"]]
    bounds=[(opening,anchors[0]["media_windows"][0][0],c["nodes"][0],anchors[0])]
    bounds += [(a["media_windows"][-1][1],b["media_windows"][0][0],a,b) for a,b in zip(anchors,anchors[1:])]
    runs=result["leader_runs"];allgroups=[];selected={};added=[]
    for lo,hi,left,right in bounds:
        idx=left.get("score_path_index",0)
        phase=sum(r["path_index"]<=idx for r in runs)
        for g in groups(e,bundle,lo,hi,used,aws):
            g.update(group_id="score_seesaw:context:"+str(len(allgroups)+1),
                     leader_run_phase=phase,score_interval=[left["node_id"],right["node_id"]])
            allgroups.append(g)
    for phase in range(len(runs)+1):
        selected.update(select_phase([g for g in allgroups if g["leader_run_phase"]==phase]))
    for g in allgroups:
        if g["group_id"] not in selected:continue
        cancel=[i for i in g["event_ids"] if is_goal(e["atoms"][i]) and cancelled_goal(e["atoms"][i])]
        actors={a for k,a in g["functions"] if a}
        added.append({"node_id":g["group_id"],"kind":"seesaw_development",
            "predicate":"seesaw_cancelled_attempt" if cancel else "seesaw_attack_response" if len(actors)>1
                        else "seesaw_"+next(iter(selected[g["group_id"]])).split("_",2)[-1],
            "actor":next(iter(actors)) if len(actors)==1 and not cancel else None,
            "event_ids":g["event_ids"],"media_windows":g["media_windows"],"anchor_t":g["anchor_t"],
            "leader_run_phase":g["leader_run_phase"],"selection_reason":selected[g["group_id"]],
            "perspectives":g["perspectives"],"source_episode_ids":g["source_episode_ids"],
            "cancelled_goal_context_ids":cancel,"causal_verified":False})
    if not any(n["leader_run_phase"]<len(runs) for n in added):
        return blocked("insufficient_independent_pre_final_lead_development",context_groups=allgroups)
    media=sorted(anchors+added,key=lambda n:(n["media_windows"][0][0],n["node_id"]))
    check(all(a["media_windows"][-1][1]<=b["media_windows"][0][0] for a,b in zip(media,media[1:])),
          "overlapping seesaw material")
    nodes=[c["nodes"][0]]+media
    used={i for n in media for i in n["event_ids"]}
    gaps=[{"from":a["node_id"],"to":b["node_id"],
           "certain_interior":[a["media_windows"][-1][1],b["media_windows"][0][0]],
           "context_candidates":[]} for a,b in zip(media,media[1:])]
    optional=[]
    for eid in _ids(e,[i for i,a in e["atoms"].items() if i not in used
                       and a["broadcast_phase"]=="LIVE" and opening<=a["t"]<=terminal["full_time_window"][1]]):
        ws=_ws(e,[eid]);row={"event_ids":[eid],"media_windows":ws,"predicate":"source_event_context"}
        gap=next((g for g in gaps if g["certain_interior"][0]<=ws[0][0]<ws[-1][1]<=g["certain_interior"][1]),None)
        if gap:gap["context_candidates"].append(row)
        else:optional.append({**row,"context_role":"unselected_source_context","from":None,"to":None})
    tasks={t["task_id"]:deepcopy(t) for t in bundle["observation_tasks"]}
    tid="observe:score_seesaw:"+c["candidate_id"]
    check(tid not in tasks,"duplicate task")
    tasks[tid]={"task_id":tid,"video_id":e["video_id"],"candidate_id":c["candidate_id"]+":long",
        "task_type":"score_seesaw_verification","event_ids":_ids(e,used),"media_windows":[],
        "search_interval":[opening,terminal["full_time_window"][1]],"resolved":False,"preview_only":True,
        "questions":["verify each complete first-live goal action and actual score transition",
                     "verify both teams' attacking and defensive episodes without assuming dominance",
                     "verify final score and full-time closure; chronological order is not causality"]}
    candidate={**c,"candidate_id":c["candidate_id"]+":long","subjects":list(TEAMS),"nodes":nodes,
        "edges":[{"from":a["node_id"],"to":b["node_id"],"relation":"observed_score_seesaw_story_order",
                  "causal_verified":False} for a,b in zip(nodes,nodes[1:])],
        "interval_context":gaps,"post_last_anchor_context_candidates":[],
        "terminal_basis":terminal["basis"],"terminal_evidence":terminal,
        "leader_runs":deepcopy(runs),"lead_reversal_count":result["lead_reversal_count"],
        "canonical_state_subject":result["canonical_state_subject"],
        "goal_support_reports":support,"observation_task_ids":[tid]}
    g=compile_story(result,candidate,"state_transition",tasks)
    g["context_candidates"].extend(optional)
    g["diagnostics"]=[d for d in g["diagnostics"] if d["kind"]!="terminal_score_not_final_whistle"]
    g["diagnostics"].append({"kind":"goal_action_completeness_unverified","goals":support})
    g.update(composition_policy=POLICY,draft_policy="symmetric_score_anchor_first_not_narrative_complete",
             agent_seed={"file":"initial_edl.json","status":"anchor_preview","first_live_verified":False,
                         "release_authorized":False},legacy_seed={"status":"not_applicable"})
    out=materialize(g,e,tasks);out["legacy_seed"]=g["legacy_seed"]
    report={**base,"status":"ANCHOR_PREVIEW_READY","subjects":list(TEAMS),
        "leader_runs":runs,"lead_reversal_count":result["lead_reversal_count"],"terminal":terminal,
        "goal_support_reports":support,"context_groups":allgroups,"selected_groups":selected,
        "phase_counts":{str(i):sum(n["leader_run_phase"]==i for n in added) for i in range(len(runs)+1)},
        "selected_event_ids":_ids(e,used),"n_segments":len(out["initial_edl"]),
        "duration_sec":out["story_diagnostics"]["duration_sec"],"goal_action_completeness_verified":False}
    out["selection_report"]=report
    return report,out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("result","evidence","graph","episodes","score","out-dir"):p.add_argument("--"+k,required=True)
    p.add_argument("--allow-dev",action="store_true")
    a=p.parse_args()
    r,pack=build(read(a.result),read(a.evidence),read(a.graph),read(a.episodes),read(a.score),allow_dev=a.allow_dev)
    out=Path(a.out_dir);out.mkdir(parents=True,exist_ok=False)
    write(out/"selection_report.json",r)
    if pack:
        for k in ("story_graph","materials","initial_edl","context_pool","observation_tasks","story_diagnostics"):
            write(out/(k+".json"),pack[k])
        write(out/"legacy_seed_metadata.json",pack["legacy_seed"])
    check(pack is not None,"score seesaw R3 blocked: "+str(r.get("reason")))

if __name__=="__main__":main()
