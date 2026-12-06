"""M1: player-bound earlier threat and subsequent valid goal discovery.

Conservative shot-led seed. Independent threat footage, never a shot in a
goal window. Player identity is (team, shirt number) within one verified
source. No reference stories, roster guess, API, or direct causal claim.
"""
import argparse
from copy import deepcopy
import hashlib
from pathlib import Path
import re
from episode_semantics import normalize_for_episodes, SHOT_DANGER
from goal_role_semantics import bind_score_outcomes, is_goal, cancelled_goal
from semantic_normalization import resolve, values
from layered_phase_discovery import physical_beats, _overlap, _windows, _ordered_ids
from r2bc_patterns import validate_sources
from template_graph import check, read, write

TID="player_threat_to_goal"
SIDES={"team_1","team_2"}
# The goal must also be independently bound to an effective scoreboard step.
# These local guards are deliberately not edits to shared goal normalization.
INVALID=re.compile(r"进球.{0,12}(?:犯规在先|但犯规|越位|取消|无效)|"
                   r"(?:犯规|越位)在先|乌龙|own[_ -]?goal",re.I)
END=re.compile(r"全场(?:比赛)?结束|终场哨|全场终场|full[_ -]?time",re.I)
HALF=re.compile(r"上半场|下半场开始|加时赛上半场|half[_ -]?time",re.I)

def _player(role):
    if (role.get("team_status")=="EXPLICIT" and role.get("team") in SIDES
            and role.get("player_status")=="EXPLICIT" and role.get("player_number") is not None):
        return role["team"],str(role["player_number"])
    return None

def _goal_identity(row,raw,normalized,bindings):
    role=row.get("goal_roles") or {}
    binding=bindings.get(row["event_id"])
    if not binding or role.get("score_binding")!=binding:
        return None,"missing_effective_score_binding"
    if (cancelled_goal(raw) or INVALID.search(raw.get("notes") or "")
            or role.get("role_conflict") or role.get("goal_kind")!="ordinary_goal_annotation"):
        return None,"invalid_or_conflicting_goal_role"
    # The shared goal role deliberately trusts action language, not generic
    # ball-controller attributes. Require an explicit numbered action claim
    # AND no independent player/team conflict in normalized execution.
    named=resolve([c for c in role.get("execution_claims",[])
                   if c.get("source")=="notes.role_action"])
    identity=_player(named)
    execution=normalized.get("execution_actor") or {}
    if not identity or _player(execution)!=identity:
        return None,"missing_or_conflicting_player_execution"
    if not (identity[0]==role.get("goal_executor")==role.get("attacking_team")
            ==binding.get("score_beneficiary")):
        return None,"execution_score_side_disagreement"
    return identity,None

def discover(e,graph,bundle,score,*,allow_dev=False):
    by=validate_sources(e,graph,bundle,score)
    check(allow_dev or e["input_tier"] in {"RAW_EVENTS_ONLY","INDEPENDENT_ATOMIC_ANNOTATED"},
          "development input requires explicit opt-in")
    fresh=normalize_for_episodes(e)
    check(bind_score_outcomes(fresh,score)==graph["goal_bindings"],"score binding source mismatch")
    normalized={a["event_id"]:a for a in fresh["atoms"]}
    binding={b["event_id"]:b for b in graph["goal_bindings"]["bindings"]}
    ordered=sorted(e["atoms"].values(),key=lambda a:(a["t"],a["event_id"]))
    terminals=[a for a in ordered if a["broadcast_phase"]=="LIVE" and a["type"]=="Full_time"
               and END.search(a.get("notes") or "") and not HALF.search(a.get("notes") or "")]
    terminal=min((a["window"][0] for a in terminals),default=e["duration_sec"])
    goal_windows=[a["window"] for a in ordered if a["broadcast_phase"]=="LIVE" and is_goal(a)]
    goal_rows=[];rejected=[]
    for a in ordered:
        if not is_goal(a) or a["broadcast_phase"]!="LIVE":continue
        eid=a["event_id"]
        identity,reason=_goal_identity(by[eid],a,normalized[eid],binding)
        if a["window"][1]>terminal:reason="after_explicit_match_end"
        if reason:
            rejected.append({"event_id":eid,"kind":"goal","reason":reason});continue
        goal_rows.append({"event_id":eid,"player":{"team":identity[0],"number":identity[1]},
                          "action_t":a["t"],"media_windows":_windows(e,[eid]),
                          "score_binding":deepcopy(binding[eid]),
                          "execution_claims":deepcopy(by[eid]["goal_roles"]["execution_claims"]),
                          "first_live_verified":False})
    beats=physical_beats(e,bundle)
    attempts=[]
    for b in beats:
        if b["actor"] not in SIDES or b.get("order_ambiguous") or len(b["media_windows"])!=1:
            continue
        if b["span"][1]>terminal or _overlap(b["media_windows"],goal_windows):
            # All goal annotations, including unbound/cancelled, prevent
            # double counting the goal island as an earlier independent shot.
            continue
        players={}
        for eid in b["event_ids"]:
            a=e["atoms"][eid]
            if a["type"]!="Shot":continue
            role=normalized[eid].get("shooter") or {}
            identity=_player(role)
            if not identity or identity[0]!=b["actor"]:
                rejected.append({"event_id":eid,"kind":"shot","reason":"unresolved_or_conflicting_shooter"})
                continue
            if (normalized[eid].get("predicates",{}).get("attacking_attempt",{}).get("actor")!=identity[0]):
                continue
            # Do not borrow a teammate's strict-threat grade.
            strict=bool(set(values(a,"Shot_Result")) & (SHOT_DANGER|{"Hit_Frame"}))
            players.setdefault(identity,[]).append((eid,strict,deepcopy(role["claims"])))
        # A physical beat with independently identified different shooters
        # cannot establish a unique player-led seed; retain ambiguity.
        if len(players)>1:
            rejected.append({"beat_id":b["beat_id"],"kind":"shot","reason":"multiple_player_shooters_same_material"})
            continue
        if not players:continue
        (team,num),items=next(iter(players.items()))
        attempts.append({"beat_id":b["beat_id"],"player":{"team":team,"number":num},
            "shot_event_ids":_ordered_ids(e,[x[0] for x in items]),
            "strict_shot_ids":_ordered_ids(e,[x[0] for x in items if x[1]]),
            "identity_claims":[{"event_id":x[0],"claims":x[2]} for x in items],
            "event_ids":deepcopy(b["event_ids"]),"media_windows":deepcopy(b["media_windows"]),
            "span":deepcopy(b["span"]),"grade":"strict_threat" if any(x[1] for x in items) else "attempt_only",
            "first_live_verified":False})
    candidates=[]
    identities=sorted({(g["player"]["team"],g["player"]["number"]) for g in goal_rows})
    for team,num in identities:
        player={"team":team,"number":num}
        aa=[a for a in attempts if a["player"]==player]
        gg=[g for g in goal_rows if g["player"]==player]
        # A valid storyline begins with an independent strict threat and
        # contains only later effective goals by the same player. Earlier
        # goals are not silently reclassified as non-scoring threats.
        eligible=[a for a in aa if a["grade"]=="strict_threat"
                  and any(a["span"][1]<=g["media_windows"][0][0] for g in gg)]
        if not eligible:continue
        start=eligible[0]
        goals=[g for g in gg if start["span"][1]<=g["media_windows"][0][0]]
        lo=start["span"][0];hi=goals[-1]["media_windows"][-1][1]
        # Overlapping distinct goals are ambiguous physical anchors.
        if any(a["media_windows"][-1][1]>b["media_windows"][0][0] for a,b in zip(goals,goals[1:])):
            rejected.append({"player":player,"reason":"overlapping_distinct_goal_windows"});continue
        prior=[a for a in aa if a["span"][0]>=lo and a["span"][1]<=hi
               and any(a["span"][1]<=g["media_windows"][0][0] for g in goals)]
        used={eid for a in prior for eid in a["event_ids"]}|{g["event_id"] for g in goals}
        context=_ordered_ids(e,[a["event_id"] for a in ordered if a["broadcast_phase"]=="LIVE"
                             and lo<=a["window"][0]<a["window"][1]<=hi and a["event_id"] not in used])
        candidates.append({"candidate_id":TID+":"+str(len(candidates)+1),
            "subjects":[team],"player":player,"observed_interval":[lo,hi],
            "earlier_threat":deepcopy(start),"player_attack_beats":deepcopy(prior),
            "scoring_goals":deepcopy(goals),"unselected_context_event_ids":context,
            "intervening_score_bindings":[deepcopy(b) for b in binding.values()
                                         if lo<=b["action_t_sec"]<=hi],
            "relation":"same_player_observed_threat_then_goal_not_direct_causation",
            "causal_verified":False,"first_live_verified":False,"quality_verified":False,
            "release_authorized":False})
    return {"schema":"sportscausal_player_threat_to_goal_discovery_v1","template_id":TID,
            "subtype":"同一球员先参与威胁后得分","video_id":e["video_id"],"input_tier":e["input_tier"],
            "status":("CANDIDATE_READY_DEV" if e["input_tier"] not in {"RAW_EVENTS_ONLY","INDEPENDENT_ATOMIC_ANNOTATED"}
                      else "CANDIDATE_READY") if candidates else "NO_SUPPORTED_PLAYER_STORY",
            "scope":"shot_led_strict_threat_seed; other participation remains contextual until role/path validated",
            "player_attack_beats":attempts,"bound_player_goals":goal_rows,"candidates":candidates,
            "rejections":rejected,"explicit_terminal_event_ids":[a["event_id"] for a in terminals],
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
    print(d["status"],[(c["candidate_id"],c["player"],len(c["scoring_goals"])) for c in d["candidates"]])

if __name__=="__main__":main()
