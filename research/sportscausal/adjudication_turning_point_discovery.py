"""N1: adjudicated scoring setback followed by an observed score change.

Initial class-15 family: explicit disallowed goal with independent shot/team
and decision evidence, then the affected team's next bound valid goal.
Ordinary fouls/no-calls, red cards, and unbound score guesses are not seeds.
Do not equate cancellation with a proven incorrect or controversial ruling.
"""
import argparse
from copy import deepcopy
import hashlib
from pathlib import Path
import re
from episode_semantics import normalize_for_episodes
from goal_role_semantics import bind_score_outcomes,is_goal,cancelled_goal
from r2bc_patterns import validate_sources
from score_state_patterns import _score
from semantic_normalization import values
from template_graph import check,read,write

TID="adjudication_turning_point"
SIDES={"team_1","team_2"}
END=re.compile(r"全场(?:比赛)?结束|终场哨|full[_ -]?time",re.I)
HALF=re.compile(r"[上下]半场|half[_ -]?time",re.I)
REASON=re.compile(r"越位|犯规|手球|offside|foul|handball|VAR",re.I)
SCORE=re.compile(r"^(\d+):(\d+)$")

def _ids(rows):
    return [a["event_id"] for a in sorted(rows,key=lambda a:(a["t"],a["event_id"]))]

def _overlap(a,b):
    return a[0]<b[1] and b[0]<a[1]

def _observed_score(atom):
    """Resolve board observation without changing shared normalization.

    Prefer already-normalized score_observation; otherwise accept native
    scores.score_recognition or attribute Score_Recognition tokens.
    """
    obs=atom.get("score_observation")
    if isinstance(obs,(list,tuple)) and len(obs)==2:
        return [int(obs[0]),int(obs[1])]
    score=(atom.get("scores") or {}).get("score_recognition")
    toks=[score] if isinstance(score,str) else []
    toks+=[str(x) for x in values(atom,"Score_Recognition")]
    toks+=[str(x) for x in values(atom,"Time_Score_Recognition")]
    for tok in toks:
        m=SCORE.fullmatch(tok or "")
        if m:return [int(m.group(1)),int(m.group(2))]
    return None

def discover(e,graph,bundle,score,*,allow_dev=False):
    by=validate_sources(e,graph,bundle,score)
    check(allow_dev or e["input_tier"] in {"RAW_EVENTS_ONLY","INDEPENDENT_ATOMIC_ANNOTATED"},
          "development input requires explicit opt-in")
    fresh=normalize_for_episodes(e)
    check(bind_score_outcomes(fresh,score)==graph["goal_bindings"],"score binding source mismatch")
    live=sorted([a for a in e["atoms"].values() if a["broadcast_phase"]=="LIVE"],
                key=lambda a:(a["t"],a["event_id"]))
    nonlive=[a for a in e["atoms"].values() if a["broadcast_phase"]!="LIVE"]
    bindings=sorted(graph["goal_bindings"]["bindings"],key=lambda b:b["path_index"])
    unresolved=graph["goal_bindings"]["unresolved"]
    bound={b["event_id"] for b in bindings}
    terminal=min([a["t"] for a in live if a["type"]=="Full_time"
                  and END.search(a.get("notes") or "") and not HALF.search(a.get("notes") or "")]
                 or [e["duration_sec"]])
    rows=[];rejections=[];candidates=[]
    for a in live:
        if not is_goal(a) or not cancelled_goal(a):continue
        eid=a["event_id"];w=a["window"]
        def reject(reason):
            rejections.append({"event_id":eid,"reason":reason})
        role=by[eid].get("goal_roles") or {}
        if eid in bound or role.get("goal_kind")!="cancelled" or role.get("score_binding"):
            reject("cancelled_goal_score_or_role_conflict");continue
        if w[1]>terminal or any(_overlap(w,x["window"]) for x in nonlive):
            reject("unsafe_or_post_terminal_window");continue
        co=[x for x in live if x["window"]==w]
        if len([x for x in live if is_goal(x) and _overlap(w,x["window"])])!=1:
            reject("ambiguous_goal_material");continue
        shots=[x for x in co if x["type"]=="Shot" and cancelled_goal(x)]
        if len(shots)!=1:
            reject("missing_unique_cancelled_shot_witness");continue
        shot=shots[0];shooter=by[shot["event_id"]].get("shooter") or {}
        team=shooter.get("team")
        if shooter.get("team_status")!="EXPLICIT" or team not in SIDES:
            reject("missing_independent_attack_actor");continue
        decisions=[x for x in co if x["type"] in {"Foul_Being_fouled","Referees_decision"}
                   and cancelled_goal(x) and
                   (REASON.search(x.get("notes") or "") or set(values(x,"Foul_Type"))&{"Offside","Handball"})]
        if not decisions:
            reject("missing_explicit_adjudication_witness");continue
        row={"cancelled_goal_event_id":eid,"shot_event_id":shot["event_id"],
             "decision_event_ids":_ids(decisions),"actor":team,"media_window":deepcopy(w),
             "action_t_sec":a["t"],"score_increment":False,
             "decision_kind":"disallowed_goal",
             "observed_score":_observed_score(by[eid]),
             "co_window_event_ids":_ids(co),"first_live_verified":False,
             "controversy_or_error_verified":False}
        rows.append(row)
        # Fail closed if score chronology is not fully localized. The next
        # score action, not the next confirmation timestamp, is the boundary.
        if unresolved:
            reject("unresolved_match_score_localization");continue
        before=[b for b in bindings if b["action_t_sec"]<w[0]]
        after=[b for b in bindings if b["action_t_sec"]>=w[1]]
        if any(w[0]<=b["action_t_sec"]<w[1] for b in bindings):
            reject("effective_goal_inside_cancelled_material");continue
        if not after:
            reject("no_later_valid_score_change");continue
        b=after[0];z=e["atoms"][b["event_id"]];zr=by[b["event_id"]].get("goal_roles") or {}
        state=before[-1]["score_after"] if before else score["score_path"][0]["score"]
        observed=list(_score({"score":state}))
        if (row["observed_score"]!=observed or _observed_score(by[shot["event_id"]])!=observed
            or b["score_before"]!=state):
            reject("cancelled_action_score_state_unresolved");continue
        if (b["score_beneficiary"]!=team or zr.get("goal_executor")!=team
            or zr.get("attacking_team")!=team or zr.get("role_conflict")
            or zr.get("goal_kind")!="ordinary_goal_annotation" or zr.get("score_binding")!=b):
            reject("next_score_not_independently_bound_affected_team");continue
        if z["window"][0]<w[1] or z["window"][1]>terminal or any(_overlap(z["window"],x["window"]) for x in nonlive):
            reject("unsafe_or_overlapping_outcome_window");continue
        # Do not duplicate a long arc when another cancellation intervenes.
        if any(is_goal(x) and cancelled_goal(x) and w[1]<=x["t"]<z["window"][0] for x in live):
            reject("later_cancelled_goal_before_outcome");continue
        lo=w[0];hi=z["window"][1]
        context=[x for x in live if lo<=x["window"][0]<x["window"][1]<=hi
                 and x["event_id"] not in {eid,shot["event_id"],z["event_id"],*row["decision_event_ids"]}]
        phase=[x for x in context if x["type"] in {"Kick_off","Full_time","Players_enter_the_pitch"}
               and HALF.search(x.get("notes") or "")]
        side=0 if score["score_side_mapping"]["left"]==team else 1
        start=_score({"score":state});end=_score({"score":b["score_after"]})
        pre=start[side]-start[1-side];post=end[side]-end[1-side]
        candidates.append({"candidate_id":TID+":"+str(len(candidates)+1),"subjects":[team],
            "decision_setback":deepcopy(row),"effective_goal":deepcopy(b),
            "prior_score_context":deepcopy(before[-1]) if before else None,
            "observed_interval":[lo,hi],"score_before_decision":state,"score_after_decision":state,
            "score_after_effective_goal":b["score_after"],
            "score_function":"equalize" if pre<0 and post==0 else "reduce_deficit" if post<0
                else "take_lead" if pre==0 else "extend_lead",
            "phase_boundary_event_ids":_ids(phase),"unselected_context_event_ids":_ids(context),
            "relation":"observed_adjudication_setback_then_effective_score_not_causal",
            "requires_localization_review":True,"causal_verified":False,
            "first_live_verified":False,"quality_verified":False,"release_authorized":False})
    return {"schema":"sportscausal_adjudication_turning_point_discovery_v1","template_id":TID,
        "subtype":"判罚争议与战局转折","video_id":e["video_id"],"input_tier":e["input_tier"],
        "status":("CANDIDATE_READY" if e["input_tier"] in {"RAW_EVENTS_ONLY","INDEPENDENT_ATOMIC_ANNOTATED"}
                  else "CANDIDATE_READY_DEV") if candidates else "NO_SUPPORTED_ADJUDICATION_STORY",
        "scope":"disallowed_goal_then_next_same_team_valid_score; other adjudication families not yet supported",
        "decision_setbacks":rows,"candidates":candidates,"rejections":rejections,
        "reference_used":False,"http_calls":0,"first_live_verified":False,
        "quality_verified":False,"release_authorized":False}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("evidence","graph","episodes","score","out-dir"):
        p.add_argument("--"+k,required=True,type=Path)
    p.add_argument("--allow-dev",action="store_true")
    a=p.parse_args();paths=(a.evidence,a.graph,a.episodes,a.score)
    d=discover(*(read(x) for x in paths),allow_dev=a.allow_dev)
    d["input_sha256"]={str(x.resolve()):hashlib.sha256(x.read_bytes()).hexdigest() for x in paths}
    a.out_dir.mkdir(parents=True,exist_ok=False)
    write(a.out_dir/"discovery.json",d)
    print(d["status"],[(c["candidate_id"],c["subjects"],c["score_function"]) for c in d["candidates"]])

if __name__=="__main__":main()
