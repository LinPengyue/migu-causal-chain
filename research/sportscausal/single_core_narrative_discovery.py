"""R2 single-core narrative discovery for a pivotal turnover-to-goal.

Reuse local relation hypotheses; search both adjacent score phases for
role-bound context. Context is editorial evidence, never a continuous
possession claim. No reference labels, clip selection, API or rendering.
"""
import argparse
import re
from copy import deepcopy
from pathlib import Path

from episode_semantics import Roles, FAILED
from semantic_normalization import resolve
from episode_relation_evidence import possession_actor
from relation_narrative_discovery import _core
from story_materializer import windows_for
from template_graph import check, read, write


def defense_role(a, roles):
    """Require an explicit action and a consistent defending team.

    Do not borrow the scoring side, or use Defender alone to infer success.
    """
    if a["type"] != "Defensive_action":
        return None
    note = a.get("notes") or ""
    if not isinstance(note, str) or FAILED.search(note):
        return None
    # Anchor to the acting subject before the first action verb. An
    # opponent named as the object of an interception is not the actor.
    subject = re.match(r"^\s*(?P<side>"+roles.side+r")", note)
    if not subject:
        return None
    tail = note[subject.end():]
    action = re.search(r"抢断|截获|断下|抢下|夺回球权|拦截|封堵|挡住|解围", tail)
    if not action or re.search(r"被|的|试图|尝试", tail[:action.start()]):
        return None
    if roles.team_re.search(tail[:action.start()]):
        return None
    team = roles.aliases[subject["side"]]
    claims = roles.claims(a, ["Defender"])
    if any(c["team"] != team for c in claims):
        return None
    if action.group() in {"抢断","截获","断下","抢下","夺回球权"} or (
            action.group()=="拦截" and re.search(r"获得球权|夺回球权|截获球权|拦截成功", tail)):
        kind = "observed_recovery"
    elif re.search(r"封堵|挡住|解围", tail):
        kind = "observed_defensive_response"
    else:
        return None
    return {"actor": team, "kind": kind, "basis": "explicit_defensive_action_note",
            "actor_status": "ANNOTATION_BOUND"}


def phase_bounds(core, graph, duration):
    """Use actual neighboring bound goal actions, not scoreboard PTS as footage."""
    binding = core["score_binding"]
    i = binding["path_index"]
    doc = graph["goal_bindings"]
    known = {b["path_index"]: b for b in doc["bindings"]}
    unresolved = {b["path_index"] for b in doc["unresolved"]}
    check(known.get(i) == binding and not (set(known)&unresolved), "score phase binding mismatch")
    indices = set(known)|unresolved
    previous = known.get(i-1)
    following = known.get(i+1)
    lo = 0 if i==1 else previous["media_window"][1] if previous else None
    hi = duration if i==max(indices) else following["media_window"][0] if following else None
    return {"before_start_sec": lo, "after_end_sec": hi,
            "previous_boundary": "source_start" if i==1 else "bound_goal" if previous else "unresolved",
            "next_boundary": "source_end" if i==max(indices) else "bound_goal" if following else "unresolved"}


def discover(evidence, graph, local_result):
    check(graph["schema"]=="v3r_general_role_graph_v1", "expected role graph")
    check(all(x["video_id"]==evidence["video_id"] and x["input_tier"]==evidence["input_tier"]
              for x in (graph,local_result)), "source mismatch")
    template = local_result["template"]
    check(template["template_id"]=="turnover_to_goal"
          and template["pattern"]["start_predicate"]=="turnover_recovery", "unsupported single-core motif")
    by = {a["event_id"]:a for a in graph["atoms"]}
    check(len(by)==len(graph["atoms"]) and set(by)==set(evidence["atoms"]), "atom coverage mismatch")
    for eid,a in by.items():
        raw=evidence["atoms"][eid]
        check(all(a.get(k)==raw.get(k) for k in ("type","t","window","broadcast_phase","notes","attributes"))
              and a["broadcast_phase"]=="LIVE", "source atom mismatch")
    roles=Roles(evidence.get("teams"))
    order=sorted(by.values(), key=lambda a:(a["t"],a["event_id"]))
    candidates=[]
    for local in local_result["candidates"]:
        core=_core(local,by,evidence,"turnover_recovery")
        bounds=phase_bounds(core,graph,evidence["duration_sec"])
        used=set(core["event_ids"])
        core_windows=windows_for(evidence,used)
        left=core_windows[0]["window"][0]
        right=core_windows[-1]["window"][1]
        actor=core["actor"]
        chain_context={}
        for cid in core["support_chain_ids"]:
            for eid in evidence["chains"][cid]["available_event_ids"]:
                if eid not in used and eid in by:
                    chain_context.setdefault(eid,[]).append(cid)
        pool=[]
        for a in order:
            eid=a["event_id"]
            if eid in used or a["type"] in {"Goal","Full_time","Half_time"}:
                continue
            lo,hi=a["window"]
            if bounds["before_start_sec"] is not None and bounds["before_start_sec"]<=lo<hi<=left:
                region="before_core"
            elif bounds["after_end_sec"] is not None and right<=lo<hi<=bounds["after_end_sec"]:
                region="after_core"
            else:
                continue
            roles_found=[]
            defense=defense_role(a,roles)
            if defense:
                roles_found.append(defense)
            for predicate in ("attacking_attempt","attacking_threat","attacking_delivery","goalkeeper_rescue"):
                side=(a.get("predicates",{}).get(predicate) or {}).get("actor")
                if side in {"team_1","team_2"}:
                    roles_found.append({"actor":side,"kind":predicate,"basis":"normalized_annotation",
                                        "actor_status":"ANNOTATION_BOUND"})
            poss=possession_actor(a,roles,evidence["atoms"][eid])
            if poss:
                roles_found.append({"actor":poss,"kind":"observed_possession","basis":"role_bound_annotation",
                                    "actor_status":"ANNOTATION_BOUND"})
            support=sorted(set(chain_context.get(eid,[])))
            if not roles_found and not support:
                continue
            windows_for(evidence,[eid])
            pool.append({"context_id":"context:"+str(len(pool)+1),"event_ids":[eid],
                         "source_windows":[a["window"]],"action_interval":[a["t"],a["t"]],
                         "region":region,"role_claims":roles_found,"core_support_chain_ids":support,
                         "subject_relation":"same_team" if any(x["actor"]==actor for x in roles_found)
                                            else "opponent" if roles_found else "unresolved",
                         "relation_to_core":"editorial_context_hypothesis_not_direct_causation",
                         "selected":False,"causal_verified":False,"first_live_verified":False})
        candidates.append({"candidate_id":local["candidate_id"]+":expanded",
                           "status":"SINGLE_CORE_NARRATIVE_HYPOTHESIS_UNVERIFIED",
                           "composition_basis":"pivotal_relation_with_adjacent_score_phase_context",
                           "core":core,"subjects":[actor],"score_phase_bounds":bounds,
                           "context_pool":pool,"context_selection_status":"NOT_SELECTED",
                           "quality_verified":False,"first_live_verified":False,"release_authorized":False})
    return {"schema":"sportscausal_single_core_discovery_v1","video_id":evidence["video_id"],
            "input_tier":evidence["input_tier"],"template":deepcopy(template),
            "local_core_count":len(local_result["candidates"]),"candidates":candidates,
            "http_calls":0,"quality_verified":False,"first_live_verified":False,"release_authorized":False}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("evidence","graph","local-result","out"):
        p.add_argument("--"+k,required=True)
    a=p.parse_args()
    out=Path(a.out)
    check(not out.exists(),"refusing overwrite")
    write(out,discover(read(a.evidence),read(a.graph),read(a.local_result)))


if __name__=="__main__":
    main()
