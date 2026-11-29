"""R2 long-range relation-motif discovery, isolated research preflight.

Input: frozen evidence, R2a.4 graph and local R2bc predictions only.
Output: candidate narrative compositions and unselected contextual evidence.
No benchmark references, model calls, EDL generation or causal certification.
"""
import argparse
from collections import defaultdict
from copy import deepcopy
from pathlib import Path

from episode_relation_evidence import chain_edges, possession_actor
from episode_semantics import Roles
from relation_story_patterns import _start, _validate
from template_graph import check, read, write

SIDES={"team_1","team_2"}
ATTACK={"Shot","Save","Goal_line_clearance"}
STOP={"Foul_Being_fouled","Referees_decision","Full_time","Half_time","Offside",
      "Substitution","Corner_kick","Free_kick","Penalty","Throw_in","Kick_off","Goal"}


def _core(c, by, evidence, predicate):
    start,end=c["nodes"]
    check(start["predicate"]==predicate and end["predicate"]=="scoring_outcome",
          "expected local relation endpoints")
    check(len(start["event_ids"])==len(end["event_ids"])==1,"ambiguous local endpoints")
    a,b=start["event_ids"][0],end["event_ids"][0]
    roles=end["goal_roles"]
    check(len(roles)==1 and roles[0]==by[b].get("goal_roles"),"goal role binding mismatch")
    role=roles[0]; score=role.get("score_binding")
    check(score and score["event_id"]==b and score["action_t_sec"]==by[b]["t"]
          and score["score_beneficiary"]==end["actor"],"missing independent score binding")
    paths=c["path_alternatives"]
    check(paths and all(p["event_ids"][0]==a and p["event_ids"][-1]==b for p in paths),
          "path endpoint mismatch")
    all_ids={x for p in paths for x in p["event_ids"]}
    check(all(x in by and by[x]["broadcast_phase"]=="LIVE" for x in all_ids),
          "local path contains unavailable/nonlive atoms")
    support=sorted({cid for p in paths for cid in p["path_chain_ids"]})
    check(all(cid in evidence["chains"] for cid in support),"missing chain support")
    return {"core_id":c["candidate_id"],"motif":predicate,"start_type":by[a]["type"],
            "actor":start["actor"],"actor_role":start["actor_role"],
            "actor_hypothesis":deepcopy(start.get("actor_hypothesis")),
            "start_event_id":a,"outcome_event_id":b,"start_t":by[a]["t"],"outcome_t":by[b]["t"],
            "score_binding":deepcopy(score),"event_ids":sorted(all_ids,key=lambda x:(by[x]["t"],x)),
            "path_alternatives":deepcopy(paths),"support_chain_ids":support,
            "observation_task_ids":deepcopy(c["observation_task_ids"]),
            "causal_verified":False,"first_live_verified":False}


def _compose(cores):
    # Never choose an arbitrary alternative for a score transition. Break
    # at missing/ambiguous outcomes, nonconsecutive score transitions or
    # a changed motif. Same or opposing teams can execute the recurring tactic.
    groups=defaultdict(list)
    for c in cores:
        groups[c["score_binding"]["path_index"]].append(c)
    runs=[]; run=[]
    for i,items in sorted(groups.items()):
        if len(items)!=1:
            if len(run)>1: runs.append(run)
            run=[]
            continue
        c=items[0]; prev=run[-1] if run else None
        if prev and not (i==prev["score_binding"]["path_index"]+1
                and prev["score_binding"]["score_after"]==c["score_binding"]["score_before"]
                and prev["outcome_t"]<c["start_t"]
                and prev["start_type"]==c["start_type"]
                and not set(prev["event_ids"]) & set(c["event_ids"])):
            if len(run)>1: runs.append(run)
            run=[]
        run.append(c)
    if len(run)>1: runs.append(run)
    return runs


def _unit(by, ids, kind, chain_ids, **extra):
    ids=sorted(set(ids),key=lambda x:(by[x]["t"],x))
    return {"event_ids":ids,"kind":kind,"chain_ids":sorted(set(chain_ids)),
            "source_windows":[by[x]["window"] for x in ids],
            "action_interval":[by[ids[0]]["t"],by[ids[-1]]["t"]],
            "selected":False,"causal_verified":False,"first_live_verified":False,**extra}


def _context(cores, by, evidence, pattern):
    roles=Roles(evidence.get("teams"))
    order=sorted(by.values(),key=lambda a:(a["t"],a["event_id"]))
    position={a["event_id"]:i for i,a in enumerate(order)}
    used={x for c in cores for x in c["event_ids"]}
    ci=chain_edges(evidence,by)
    units=[]
    # Search all-match recurring attempts, not only a fixed window around
    # a goal. Require a contiguous predicted-member path within the local
    # bounds; an unlabelled restart/shot/save remains unassigned.
    motif_types={c["start_type"] for c in cores}
    for restart in order:
        if restart["type"] not in motif_types or restart["event_id"] in used:
            continue
        start=restart["event_id"]
        actor=_start(restart,pattern["start_predicate"],roles)
        for shot in order[position[start]+1:]:
            if shot["t"]-restart["t"]>pattern["max_span_sec"]: break
            if shot["type"]!="Shot" or shot["event_id"] in used: continue
            # A candidate is context, not a verified tactical possession.
            # Trace a single chain's actual adjacent members, including
            # possible pass/control events, and reject missing members.
            target=shot["event_id"]
            for cid,c in evidence["chains"].items():
                if c.get("state") not in {"FULL","PARTIAL"}: continue
                ids=c.get("event_ids") or (c.get("available_event_ids",[]) if c["state"]=="FULL" else [])
                if start not in ids or target not in ids: continue
                a,b=ids.index(start),ids.index(target)
                if a>=b: continue
                path=ids[a:b+1]
                if any(x not in by or x in used for x in path): continue
                if any(not 0<by[y]["t"]-by[x]["t"]<=pattern["max_edge_gap_sec"]
                       or not any(z["chain_id"]==cid for z in ci.get((x,y),[]))
                       for x,y in zip(path,path[1:])): continue
                between=order[position[start]+1:position[target]]
                if any(x["type"] in STOP or x["broadcast_phase"]!="LIVE" for x in between): continue
                if actor and any((p:=possession_actor(x,roles,evidence["atoms"][x["event_id"]]))
                                 and p!=actor for x in between): continue
                shot_actor=(shot.get("predicates",{}).get("attacking_attempt") or {}).get("actor")
                if actor and shot_actor and actor!=shot_actor: continue
                # A following save is optional only if directly supported.
                if b+1<len(ids):
                    z=ids[b+1]
                    if z in by and z not in used and by[z]["type"] in {"Save","Goal_line_clearance"} and (
                        0<by[z]["t"]-shot["t"]<=pattern["max_edge_gap_sec"]
                        and any(q["chain_id"]==cid for q in ci.get((target,z),[]))
                        and not any(x["type"] in STOP or x["broadcast_phase"]!="LIVE"
                                    for x in order[position[target]+1:position[z]])):
                        path=path+[z]
                units.append(_unit(by,path,"recurring_restart_attempt",[cid],
                    actor=actor,actor_status="ANNOTATION_BOUND" if actor else "UNRESOLVED",
                    tactical_continuity_verified=False))
    # Retrieve the source members of each local support chain, but do not
    # assume the entire chain is one possession. Group only identical
    # source windows (not a hull across missing or replay material).
    for core in cores:
        groups=defaultdict(list)
        for cid in core["support_chain_ids"]:
            for eid in evidence["chains"][cid]["available_event_ids"]:
                if eid in used or eid not in by: continue
                a=by[eid]
                if a["type"] in {"Goal","Full_time","Half_time","Referees_decision"}: continue
                if a["broadcast_phase"]!="LIVE": continue
                groups[tuple(a["window"])].append((eid,cid))
        for _,items in groups.items():
            ids={x for x,_ in items}
            claims=[]
            for x in ids:
                a=by[x]
                claims.extend({"event_id":x,"predicate":k,"actor":v.get("actor")}
                    for k,v in a.get("predicates",{}).items() if v.get("actor") in SIDES)
                actor=possession_actor(a,roles,evidence["atoms"][x])
                if actor: claims.append({"event_id":x,"predicate":"observed_possession_annotation","actor":actor})
            units.append(_unit(by,ids,"support_chain_context",[cid for _,cid in items],
                associated_core_id=core["core_id"],role_claims=sorted(claims,key=lambda x:(x["event_id"],x["predicate"])),
                relation_to_core="co_membership_only_not_continuous_possession"))
    # Collapse repeated attempts supported by overlapping predicted chains.
    unique={}
    for u in units:
        key=(u["kind"],tuple(u["event_ids"]),u.get("associated_core_id"))
        if key in unique:
            unique[key]["chain_ids"]=sorted(set(unique[key]["chain_ids"])|set(u["chain_ids"]))
        else: unique[key]=u
    result=sorted(unique.values(),key=lambda u:(u["action_interval"],u["kind"],u["event_ids"]))
    for i,u in enumerate(result,1):
        lo,hi=u["action_interval"]
        if hi<cores[0]["start_t"]: region="before_first_core"
        elif lo>cores[-1]["outcome_t"]: region="after_last_core"
        else: region="between_or_near_cores"
        u.update(context_id="context:"+str(i),region=region)
    return result


def discover(evidence,graph,local_result):
    check(all(x["video_id"]==evidence["video_id"] and x["input_tier"]==evidence["input_tier"]
              for x in (graph,local_result)),"source mismatch")
    check(graph["schema"]=="v3r_general_role_graph_v1","expected R2a.4 graph")
    p=_validate(local_result["template"]["pattern"])
    check(p["start_predicate"]=="set_piece_execution",
          "first research implementation restricted to restart relation motif")
    by={a["event_id"]:a for a in graph["atoms"]}
    check(len(by)==len(graph["atoms"]) and set(by)==set(evidence["atoms"]),"atom coverage mismatch")
    for eid,a in by.items():
        raw=evidence["atoms"][eid]
        check(all(a.get(k)==raw.get(k) for k in ("type","t","window","broadcast_phase","notes","attributes")),
              "source atom mismatch")
        check(a["broadcast_phase"]=="LIVE","unexpected nonlive evidence atom")
    cores=[_core(c,by,evidence,p["start_predicate"]) for c in local_result["candidates"]]
    candidates=[]
    for i,run in enumerate(_compose(cores),1):
        candidates.append({"candidate_id":local_result["template"]["template_id"]+":long:"+str(i),
            "status":"LONG_NARRATIVE_HYPOTHESIS_UNVERIFIED",
            "composition_basis":"recurring_restart_type_and_consecutive_bound_score_transitions",
            "cores":deepcopy(run),"subjects":sorted({c["actor"] for c in run}),
            "relations":[{"from":a["core_id"],"to":b["core_id"],
                "relation":"recurring_tactical_motif_in_score_sequence","causal_verified":False}
                for a,b in zip(run,run[1:])],
            "context_pool":_context(run,by,evidence,p),
            "context_selection_status":"NOT_SELECTED",
            "quality_verified":False,"first_live_verified":False,"release_authorized":False})
    return {"schema":"sportscausal_long_relation_discovery_v1","video_id":evidence["video_id"],
            "input_tier":evidence["input_tier"],"template":deepcopy(local_result["template"]),
            "local_core_count":len(cores),"candidates":candidates,"http_calls":0,
            "quality_verified":False,"first_live_verified":False,"release_authorized":False}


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
