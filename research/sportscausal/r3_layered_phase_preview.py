"""Isolated R3 anchor preview for layered attack-phase hypotheses.

Recompute discovery on the same frozen sources before compiling. Preserve
strong attack evidence, phase boundaries and localized valid score changes.
Score outcome nodes have no attacking actor. Search regions are not clips.
"""
import argparse
from copy import deepcopy
from pathlib import Path
from template_graph import check, read, write
from layered_phase_discovery import discover
from story_graph_compiler import compile_story
from story_materializer import materialize, windows_for
from goal_role_semantics import is_goal, cancelled_goal


def _windows(e, ids):
    return [x["window"] for x in windows_for(e, ids)]


def _ids(e, ids):
    return sorted(set(ids), key=lambda x:(e["atoms"][x]["t"], x))


def _goal_ids(e, ids):
    return [i for i in ids if is_goal(e["atoms"][i]) and not cancelled_goal(e["atoms"][i])]


def _beat_node(e, beat, phase, why):
    episodes = beat["source_episodes"]
    ids = beat["event_ids"]
    roles = [deepcopy(r) for x in episodes for r in x.get("goal_roles", [])]
    goals = _goal_ids(e, ids)
    # A physical goal must have an independently role-bound ordinary goal
    # annotation, rather than a scoreboard attribution.
    if goals:
        check(len(goals)==1 and any(r.get("goal_kind")=="ordinary_goal_annotation"
              and r.get("attacking_team")==beat["actor"] and not r.get("role_conflict")
              for r in roles), "unresolved or multiple attack goals in one beat")
    return {"node_id":beat["beat_id"], "kind":"phase_episode",
            "phase_index":phase, "actor":beat["actor"], "actor_role":"attacking_team",
            "predicate":"attacking_threat" if beat["grade"]=="strict_threat" else "attacking_attempt",
            "event_ids":ids, "media_windows":beat["media_windows"],
            "anchor_t":e["atoms"][goals[0]]["t"] if goals else beat["anchor_t"],
            "goal_roles":roles, "phase_goal_event_ids":goals,
            "source_episode_ids":[x["episode_id"] for x in episodes],
            "selection_reason":why, "evidence_grade":beat["grade"],
            "causal_verified":False}


def compile_preview(discovery, evidence, bundle, candidate_id):
    check(discovery == discover(evidence,bundle), "discovery/source mismatch")
    matches = [c for c in discovery["candidates"] if c["candidate_id"]==candidate_id]
    check(len(matches)==1, "unique phase candidate required")
    c = deepcopy(matches[0])
    beats = {b["beat_id"]:b for b in discovery["physical_beats"]}
    nodes = []
    for i,p in enumerate(c["phases"],1):
        group = [beats[b] for b in p["beat_ids"]]
        for j,b in enumerate(group):
            reasons=[]
            if b["grade"]=="strict_threat":
                reasons.append("strict_threat")
            if j in (0,len(group)-1):
                reasons.append("phase_boundary")
            if _goal_ids(evidence,b["event_ids"]):
                reasons.append("valid_goal_action")
            if reasons:
                nodes.append(_beat_node(evidence,b,i,"+".join(reasons)))
    # A bound score change inside the transition is independently useful.
    # Never use its beneficiary to assign attack or execution.
    selected_score_ids=[]
    left,right=c["switch_search_interval"]
    for s in c["transition_score_context"]:
        roles = s["goal_roles"]
        binding_roles = [r for r in roles if r.get("score_binding") and
                         not r.get("role_conflict") and r.get("goal_kind")!="cancelled"]
        if len(binding_roles)!=1:
            continue
        r=binding_roles[0]; b=r["score_binding"]; eid=b.get("event_id")
        if eid not in s["event_ids"] or eid not in evidence["atoms"]:
            continue
        atom=evidence["atoms"][eid]; w=atom["window"]
        if not (is_goal(atom) and not cancelled_goal(atom) and atom["broadcast_phase"]=="LIVE"
                and left<=w[0]<w[1]<=right and atom["t"]==b["action_t_sec"]
                and b["media_window"]==w and b["score_beneficiary"]==s["score_beneficiary"]):
            continue
        # Native co-window setup is context, not a causal or actor claim.
        # This also normalizes differing RAW/HUMAN score episode membership.
        support=[x for x in c["transition_event_ids"] if x!=eid
                 and evidence["atoms"][x]["window"]==w
                 and evidence["atoms"][x]["type"] in {"Shot","Pass","Assist","Dribble_past"}
                 and not evidence["atoms"][x].get("enrichment_provenance")
                 and evidence["atoms"][x].get("notes")]
        ids=_ids(evidence,[eid]+support)
        check(eid not in selected_score_ids,"duplicate transition goal")
        selected_score_ids.append(eid)
        nodes.append({"node_id":"phase_score:"+eid,"kind":"phase_transition_score",
                      "predicate":"scoring_outcome","actor":None,
                      "actor_role":"unassigned_attack_actor",
                      "score_beneficiary":s["score_beneficiary"],
                      "goal_executor":r.get("goal_executor"),
                      "goal_roles":[deepcopy(r)],"phase_goal_event_ids":[eid],
                      "event_ids":ids,"media_windows":_windows(evidence,ids),
                      "anchor_t":atom["t"],"source_episode_ids":[s["episode_id"]],
                      "selection_reason":"localized_transition_score_context",
                      "attacking_actor_inferred":False,"causal_verified":False})
    nodes.sort(key=lambda n:(n["media_windows"][0][0],n["anchor_t"],n["node_id"]))
    check(all(a["media_windows"][-1][1]<=b["media_windows"][0][0]
              for a,b in zip(nodes,nodes[1:])),"selected anchor overlap")
    edges=[{"from":a["node_id"],"to":b["node_id"],
            "relation":"observed_narrative_order","causal_verified":False}
           for a,b in zip(nodes,nodes[1:])]
    selected={eid for n in nodes for eid in n["event_ids"]}
    counter={eid for b in c["counter_evidence"] for eid in b["event_ids"]}
    # Preserve a co-window cancelled goal as counterevidence as well as
    # its projected shot. It is never a valid goal action or score target.
    counter_windows=[w for b in c["counter_evidence"] for w in b["media_windows"]]
    counter.update(eid for eid in c["unselected_context_event_ids"]
                   if is_goal(evidence["atoms"][eid]) and cancelled_goal(evidence["atoms"][eid])
                   and any(x<=evidence["atoms"][eid]["window"][0]<
                           evidence["atoms"][eid]["window"][1]<=y for x,y in counter_windows))
    all_context={eid for eid in c["unselected_context_event_ids"] if eid not in selected}
    all_context.update(eid for p in c["phases"] for bid in p["beat_ids"]
                       for eid in beats[bid]["event_ids"] if eid not in selected)
    all_context.update(counter-selected)
    # Preserve full optional event inventory, including co-window events,
    # without filling media gaps or inventing a causal relation.
    intervals=[]
    for a,b in zip(nodes,nodes[1:]):
        lo,hi=a["media_windows"][-1][1],b["media_windows"][0][0]
        intervals.append({"from":a["node_id"],"to":b["node_id"],
                          "certain_interior":[lo,hi] if lo<hi else None,
                          "context_candidates":[]})
    unmatched=[]
    for eid in _ids(evidence,all_context):
        a=evidence["atoms"][eid]
        ws=_windows(evidence,[eid])
        row={"node_id":"phase_context:"+eid,"event_ids":[eid],"media_windows":ws,
             "predicate":"counter_attack_evidence" if eid in counter else "source_event_context",
             "causal_verified":False}
        gap=next((g for g in intervals if g["certain_interior"] and
                  g["certain_interior"][0]<=ws[0][0]<ws[-1][1]<=g["certain_interior"][1]),None)
        if gap:
            gap["context_candidates"].append(row)
        else:
            unmatched.append({**row,"context_role":"unselected_source_context","from":None,"to":None})
    sid=candidate_id+":long"
    task_id="observe:layered_phase:"+candidate_id
    task={"task_id":task_id,"video_id":evidence["video_id"],"candidate_id":sid,
          "task_type":"phase_switch_verification","search_interval":[left,right],
          "media_windows":[],"event_ids":_ids(evidence,selected),
          "questions":["verify the localized transition and its actual roles",
                       "test the observed phase hypothesis against counterevidence",
                       "verify first live source footage"],
          "preview_only":True,"resolved":False}
    tasks={t["task_id"]:deepcopy(t) for t in bundle.get("observation_tasks",[])}
    check(len(tasks)==len(bundle.get("observation_tasks",[])) and task_id not in tasks,
          "duplicate task id")
    check(all(t["video_id"]==evidence["video_id"] for t in tasks.values()),"task source mismatch")
    tasks[task_id]=task
    result={"video_id":evidence["video_id"],"input_tier":evidence["input_tier"],
            "template_id":"threat_phase_change","category":"攻防故事链","subtype":"攻势换手",
            "narrative_goal":["发现有证据支持的前后攻势变化及中间转折情节"],
            "strict_threat_metric_eligible":c["strict_threat_metric_eligible"]}
    candidate={**c,"candidate_id":sid,"nodes":nodes,"edges":edges,
               "counter_context_event_ids":_ids(evidence,counter),
               "interval_context":intervals,"observation_task_ids":[task_id]}
    g=compile_story(result,candidate,"phase_change",tasks)
    g["context_candidates"].extend(unmatched)
    g.update(composition_policy="layered_phase_anchors",
             draft_policy="phase_anchor_first_not_narrative_complete",
             agent_seed={"file":"initial_edl.json","status":"anchor_preview",
                         "first_live_verified":False,"release_authorized":False},
             legacy_seed={"status":"not_applicable"})
    out=materialize(g,evidence,tasks)
    out["legacy_seed"]=g["legacy_seed"]
    out["selection_report"]={"candidate_id":candidate_id,
        "selected_phase_beats":[n["node_id"] for n in nodes if n.get("phase_index")],
        "transition_goal_ids":selected_score_ids,
        "unselected_context_count":len(all_context),
        "counter_event_ids":_ids(evidence,counter),
        "first_live_verified":False,"quality_verified":False}
    return out


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("discovery","evidence","episodes","candidate-id","out-dir"):
        p.add_argument("--"+k,required=True)
    a=p.parse_args()
    b=compile_preview(read(a.discovery),read(a.evidence),read(a.episodes),a.candidate_id)
    out=Path(a.out_dir); out.mkdir(parents=True,exist_ok=False)
    for name in ("story_graph","materials","initial_edl","context_pool","observation_tasks",
                 "story_diagnostics","selection_report"):
        write(out/(name+".json"),b[name])
    write(out/"legacy_seed_metadata.json",b["legacy_seed"])


if __name__=="__main__":
    main()
