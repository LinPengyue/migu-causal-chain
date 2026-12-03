"""J2: native same-window kick normalization and conservative phase hypothesis.

No public result, reference chain, match ID, absolute media-time threshold,
or assumed kick count. An extra-time kickoff plus a tied terminal suffix of
alternating adjudication claims is an annotation-level phase hypothesis,
NOT independent observation of the phase boundary or completed kicks.
The stricter explicit-phase bind_completed_ledger remains unchanged.
"""
import argparse
import hashlib
import re
from copy import deepcopy
from pathlib import Path
from penalty_shootout_discovery import reconstruct,SCORE,RETAKE
from semantic_normalization import Roles,resolve
from template_graph import check,read,write
from story_materializer import windows_for

POLICY="terminal_penalty_sequence_after_extra_time_dev_v1"
TYPES={"Penalty_","Penalty"}
ET=re.compile(r"(?:加时(?:赛)?(?:上半场|下半场)?(?:比赛)?(?:开始|开球)|extra[ _-]*time.*(?:kick[ _-]*off|start))",re.I)
# Exact positive action/outcome claims only. Unsupported phrases block.
OUTCOME=r"(?P<outcome>射进|打进|罚进|踢进|命中|被扑(?:出|住|救)?|罚失|打偏|射偏|踢偏|打飞|射飞)"
OUTCOME_MAP={"射进":"scored","打进":"scored","罚进":"scored","踢进":"scored","命中":"scored",
             "被扑":"saved","被扑出":"saved","被扑住":"saved","被扑救":"saved",
             "罚失":"missed","打偏":"missed","射偏":"missed","踢偏":"missed","打飞":"missed","射飞":"missed"}

def _note(a):
    return str(a.get("notes") or "").strip()

def _score(a):
    return (a.get("scores") or {}).get("score_recognition")

def _claims(a,roles):
    p=re.compile(r"(?P<side>"+roles.side+r")\s*(?:\d{1,2}号)?(?:球员|队员)?\s*(?:主罚|罚)?点球"+OUTCOME+r"[。.!！]?$")
    m=p.fullmatch(_note(a))
    return (roles.aliases[m["side"]],OUTCOME_MAP[m["outcome"]]) if m else None

def _actor_attr(a,roles):
    return resolve(roles.claims(a,["Related_Player","BallController_team","BallController_player"]))

def _keeper(a,roles):
    p=re.compile(r"(?P<side>"+roles.side+r")\s*(?:\d{1,2}号)?(?:守门员|门将)\s*扑救(?P<result>成功|失误|失败)[。.!！]?$")
    m=p.fullmatch(_note(a))
    return (roles.aliases[m["side"]],m["result"]=="成功") if m else None

def normalize_group(e,penalty,group,roles):
    check(penalty["type"] in TYPES and penalty["broadcast_phase"]=="LIVE","invalid penalty anchor")
    check(all(a["broadcast_phase"]=="LIVE" and a["window"]==penalty["window"] for a in group),
          "not one native live action window")
    check(not any(RETAKE.search(_note(a)) for a in group),"retake unresolved")
    check(all(a["type"] in TYPES|{"Shot","Goal","Save"} for a in group),"non-kick atom in group")
    check(sum(a["type"] in TYPES for a in group)==1,"multiple penalties in one window")
    shots=[a for a in group if a["type"]=="Shot"]
    goals=[a for a in group if a["type"]=="Goal"]
    saves=[a for a in group if a["type"]=="Save"]
    check(len(shots)==1 and len(goals)<=1 and len(saves)<=1,"ambiguous action members")
    shot=shots[0]
    claim=_claims(penalty,roles)
    check(claim is not None and _claims(shot,roles)==claim,"penalty_shot_claim_missing_or_conflicting")
    side,outcome=claim
    attr=_actor_attr(penalty,roles)
    check(attr["team_status"]!="CONFLICT" and attr["team"] in {None,side},"penalty actor attribute conflict")
    check(penalty["t"]<=shot["t"] and all(a["t"]>=shot["t"] for a in goals+saves),"inconsistent kick action order")
    other="team_2" if side=="team_1" else "team_1"
    keeper=_keeper(saves[0],roles) if saves else None
    if saves:
        check(keeper is not None and keeper[0]==other,"unresolved or conflicting keeper actor")
        check(keeper[1]==(outcome=="saved"),"keeper result contradicts kick claim")
    check(outcome=="scored" or not goals,"unscored kick has goal annotation")
    check(outcome!="scored" or len(goals)==1,"scored kick lacks goal annotation")
    conflicts=[]
    if goals:
        goal=goals[0];gclaim=_claims(goal,roles);gattr=_actor_attr(goal,roles)
        check(gattr["team_status"]!="CONFLICT" and gattr["team"] in {None,side},"goal actor attribute conflict")
        if gclaim!=claim:
            # Narrow rule: permit an explicitly isolated goal-description
            # actor typo only with agreeing penalty and shot, explicit goal
            # actor attribute and opposing unsuccessful keeper. Do not edit
            # the raw note or infer from alternation/final result.
            check(gclaim==(other,"scored") and outcome=="scored" and
                  gattr["team"]==side and attr["team"]==side and keeper==(other,False),
                  "goal result or actor conflict unresolved")
            conflicts.append({"event_id":goal["event_id"],"field":"notes","raw":_note(goal),
                "normalized_side":side,"basis":"penalty_shot_and_goal_attribute_with_opposing_keeper",
                "support_event_ids":[penalty["event_id"],shot["event_id"],saves[0]["event_id"]],
                "source_repair_required":True,"visually_verified":False})
    ids=[a["event_id"] for a in sorted(group,key=lambda a:(a["t"],a["event_id"]))]
    ws=windows_for(e,ids)
    check(len(ws)==1,"kick window not physically contiguous")
    return {"side":side,"outcome":outcome,"adjudicated":True,
            "basis":"corroborated_native_same_window_annotation_hypothesis",
            "penalty_event_id":penalty["event_id"],"action_event_id":shot["event_id"],
            "action_t_sec":shot["t"],"event_ids":ids,"media_windows":[x["window"] for x in ws],
            "goal_event_id":goals[0]["event_id"] if goals else None,
            "save_event_id":saves[0]["event_id"] if saves else None,
            "save_annotation_missing":outcome=="saved" and not saves,
            "source_claims":{a["event_id"]:_note(a) for a in group},
            "annotation_conflicts":conflicts,"raw_score_domain":"UNRESOLVED_MATCH_DISPLAY",
            "adjudication_visually_verified":False}

def discover_terminal_sequence(e,score,*,allow_dev=False):
    check(allow_dev,"structurally inferred shootout phase is development-only")
    check(e["schema"]=="sportscausal_evidence_v2","invalid evidence schema")
    check(e["video_id"]==score["video_id"],"score source mismatch")
    base={"schema":"sportscausal_shootout_native_discovery_v1","video_id":e["video_id"],
          "input_tier":e["input_tier"],"policy":POLICY,"http_calls":0,
          "phase_boundary_verified":False,"attempt_ledger_verified":False,
          "first_live_verified":False,"quality_verified":False,"release_authorized":False}
    def stop(reason,**kw):return {**base,"status":"NOT_READY","reason":reason,**kw}
    rows=sorted((a for a in e["atoms"].values() if a["broadcast_phase"]=="LIVE"),key=lambda a:(a["t"],a["event_id"]))
    et=[a for a in rows if a["type"]=="Kick_off" and ET.search(_note(a))]
    if not et:return stop("missing_explicit_extra_time_start")
    et=et[-1]
    full=[a for a in rows if a["type"]=="Full_time" and a["t"]<et["t"]]
    if not full:return stop("missing_pre_extra_time_full_time")
    kicks=[a for a in rows if a["type"] in TYPES and a["t"]>et["t"]]
    if not kicks:return stop("no_penalty_suffix")
    # Use a terminal suffix, not all penalties after kickoff. Every live
    # atom from the first kick window onward must belong to a kick group.
    # An ordinary in-play penalty followed by open play cannot pass.
    lower=kicks[0]["window"][0];upper=kicks[-1]["window"][1]
    if et["window"][1]>=lower:return stop("phase_order_conflict")
    tail=[a for a in rows if a["window"][1]>lower]
    allowed=TYPES|{"Shot","Goal","Save"}
    if any(a["type"] not in allowed or a["window"][0]<lower or a["window"][1]>upper for a in tail):
        return stop("non_penalty_terminal_suffix")
    pre=[a for a in rows if a["window"][1]<=lower and a["t"]>et["t"]]
    if not pre:return stop("missing_extra_time_source_events")
    # Last actual match-score observation, not inferred from penalty scores.
    observations=[a for a in pre if isinstance(_score(a),str) and SCORE.fullmatch(_score(a))]
    if not observations:return stop("missing_pre_shootout_score")
    witness=observations[-1];raw=_score(witness);m=SCORE.fullmatch(raw)
    if m[1]!=m[2] or not score["score_path"] or score["score_path"][-1]["score"]!=raw:
        return stop("pre_shootout_score_not_tied_or_conflicting")
    if score["score_path"][-1]["t_sec"]>witness["t"]:
        return stop("score_confirmation_after_tied_witness")
    # Match score metadata, if present in the suffix, must not contradict
    # the frozen tied display. Separate explicit PK displays need a new
    # domain-specific adapter rather than silently assuming their meaning.
    if any(_score(a) not in {None,raw} for a in tail):return stop("mixed_score_domain_requires_normalization")
    roles=Roles(e.get("teams"));attempts=[];used=set();last_end=lower
    try:
        for p in kicks:
            w=p["window"]
            check(w[0]>=last_end,"overlapping kick windows")
            group=[a for a in tail if a["window"]==w]
            k=normalize_group(e,p,group,roles)
            check(not used.intersection(k["event_ids"]),"duplicate kick member")
            used.update(k["event_ids"]);attempts.append(k);last_end=w[1]
        check(used=={a["event_id"] for a in tail},"unbound terminal kick atom")
        state=reconstruct(attempts)
    except (ValueError,KeyError,TypeError) as exc:
        return stop(str(exc),normalized_attempts=attempts)
    if state["status"]!="DECIDED":return stop("incomplete_penalty_sequence",state=state)
    return {**base,"status":"CANDIDATE_READY_DEV","reason":None,
            "match_score_before_shootout":raw,"match_score_witness_event_id":witness["event_id"],
            "extra_time_start_event_id":et["event_id"],"regulation_full_time_event_id":full[-1]["event_id"],
            "last_pre_penalty_live_event_id":pre[-1]["event_id"],
            "phase_evidence":{"basis":"terminal_alternating_native_kick_suffix_after_extra_time_with_tied_score",
                 "observed_kick_window_extent":[lower,upper],
                 "unknown_phase_start_bracket":[pre[-1]["window"][1],lower],
                 "exact_phase_start_sec":None,"exact_phase_end_sec":None,
                 "score_display_preserved":True},
            "state":state,"annotation_conflicts":[x for k in attempts for x in k["annotation_conflicts"]],
            "missing_save_annotation_attempt_indices":[i+1 for i,k in enumerate(attempts) if k["save_annotation_missing"]],
            "closure":{"basis":"mathematically_decisive_annotated_attempt",
                "event_id":attempts[-1]["action_event_id"],"media_windows":attempts[-1]["media_windows"],
                "post_decision_celebration_verified":False,"post_decision_closure_annotation":None},
            "independent_visual_review_required":True}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--evidence",required=True,type=Path)
    p.add_argument("--score",required=True,type=Path)
    p.add_argument("--out-dir",required=True,type=Path)
    p.add_argument("--allow-dev",action="store_true")
    a=p.parse_args()
    r=discover_terminal_sequence(read(a.evidence),read(a.score),allow_dev=a.allow_dev)
    r["input_sha256"]={str(x):hashlib.sha256(x.read_bytes()).hexdigest() for x in (a.evidence,a.score)}
    a.out_dir.mkdir(parents=True,exist_ok=False)
    write(a.out_dir/"DISCOVERY.json",r)
    print(r["status"],r["reason"])
    check(r["status"]=="CANDIDATE_READY_DEV","native shootout discovery blocked")

if __name__=="__main__":main()
