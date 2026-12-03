"""Draw preservation: scoreless tied-state defensive-pressure discovery.

This first route covers 0:0 throughout, not every draw. It uses frozen
R2a.4 episodes and independent native opening/terminal score witnesses.
A draw alone, a single save, or more shots alone is insufficient.
No reference story, public result, video observation, or editing.
"""
import argparse
from copy import deepcopy
from pathlib import Path
from goal_role_semantics import is_goal, cancelled_goal
from score_state_patterns import _score
from r2bc_patterns import validate_sources
from layered_phase_discovery import physical_beats
from r3_lead_preservation_preview import _native, _score_value, _ws, _ids, _overlap
from template_graph import check, read, write, number

SCHEMA="sportscausal_draw_preservation_discovery_v1"
SIDES=("team_1","team_2")
MAX_WITNESS_GAP=180.

def _closure(e, *, allow_dev_terminal_note=False):
    live=sorted([a for a in e["atoms"].values() if _native(a)],
                key=lambda a:(a["t"],a["event_id"]))
    starts=[a for a in live if a["type"]=="Kick_off"
            and ("比赛开始" in (a.get("notes") or "") or "上半场开始" in (a.get("notes") or ""))]
    if len(starts)!=1:
        return None,"missing_or_nonunique_native_opening"
    opening=starts[0]
    full=[a for a in live if a["type"]=="Full_time"]
    basis="native_full_time"
    if len(full)!=1:
        if full:return None,"nonunique_native_full_time"
        # Narrow explicit note/type conflict. Never infer from EOF, final
        # score, event order alone, or a public match result.
        candidates=[a for a in live if a["type"]=="Kick_off"
                    and (a.get("notes") or "").strip().rstrip("。！")=="比赛结束"]
        if len(candidates)!=1 or candidates[0]!=live[-1]:
            return None,"missing_native_full_time"
        if not allow_dev_terminal_note:
            return None,"terminal_note_type_conflict_requires_dev_opt_in"
        full=candidates
        basis="dev_explicit_terminal_note_type_conflict"
    end=full[0]
    if end["t"]<=opening["t"] or opening["window"][1]>end["window"][0]:
        return None,"invalid_opening_terminal_order"
    if any(a["t"]>end["t"] and (is_goal(a) or _score_value(a) is not None) for a in live):
        return None,"live_match_evidence_after_terminal"
    witnesses=[a for a in live if opening["t"]<=a["t"]<=end["t"] and _score_value(a) is not None]
    if not witnesses:return None,"no_score_witness"
    if any(_score_value(a)!=(0,0) for a in witnesses):
        return None,"native_score_conflicts_with_scoreless_route"
    first,last=witnesses[0],witnesses[-1]
    if first["t"]-opening["t"]>MAX_WITNESS_GAP or end["t"]-last["t"]>MAX_WITNESS_GAP:
        return None,"opening_or_terminal_score_witness_too_old"
    return {"opening_event_id":opening["event_id"],"opening_window":opening["window"],
            "opening_t_sec":opening["t"],"full_time_event_id":end["event_id"],
            "full_time_window":end["window"],"full_time_t_sec":end["t"],
            "terminal_score":"0:0","terminal_basis":basis,
            "terminal_original_type":end["type"],"score_witness_event_ids":[first["event_id"],last["event_id"]],
            "n_native_score_witnesses":len(witnesses),"first_score_witness_t_sec":first["t"],
            "last_score_witness_t_sec":last["t"],"terminal_score_visually_verified":False,
            "full_time_visually_verified":False},None

def _groups(e,bundle,closure):
    lo=closure["opening_window"][1];hi=closure["full_time_window"][0]
    groups=[]
    rows=[]
    def add(ids,actor,kind,refs,anchor):
        ids=_ids(e,ids);ws=_ws(e,ids)
        if len(ws)!=1 or ws[0][0]<lo or ws[0][1]>hi:return
        rows.append({"event_ids":ids,"window":ws[0],"actor":actor,"kind":kind,
                     "episode_ids":refs,"anchor_t":anchor})
    for beat in physical_beats(e,bundle):
        if beat["actor"] in SIDES and not beat.get("order_ambiguous"):
            add(beat["event_ids"],beat["actor"],beat["grade"],
                [p["episode_id"] for p in beat["source_episodes"]],beat["anchor_t"])
    for ep in bundle["episodes"]:
        if ep["predicate"]=="goalkeeper_rescue" and ep["actor_role"]=="goalkeeper_team" and ep["actor"] in SIDES:
            check(ep["media_windows"]==_ws(e,ep["event_ids"]),"invalid rescue window")
            add(ep["event_ids"],ep["actor"],"defensive_rescue",[ep["episode_id"]],ep["anchor_t"])
    for row in sorted(rows,key=lambda x:(x["window"],x["anchor_t"],x["kind"])):
        hits=[g for g in groups if any(_overlap([p["window"]],[row["window"]])
              or set(p["event_ids"])&set(row["event_ids"]) for p in g)]
        groups=[g for g in groups if g not in hits]
        groups.append([p for g in hits for p in g]+[row])
    out=[]
    for g in groups:
        ids=_ids(e,[i for p in g for i in p["event_ids"]]);ws=_ws(e,ids)
        if len(ws)!=1:continue
        attackers=sorted({p["actor"] for p in g if p["kind"]!="defensive_rescue"})
        defenders=sorted({p["actor"] for p in g if p["kind"]=="defensive_rescue"})
        out.append({"event_ids":ids,"media_windows":ws,"attacking_teams":attackers,
                    "rescue_teams":defenders,"ambiguous":len(attackers)>1 or len(defenders)>1
                    or bool(set(attackers)&set(defenders)),
                    "strict_threat_teams":sorted({p["actor"] for p in g if p["kind"]=="strict_threat"}),
                    "perspectives":deepcopy(g),"source_episode_ids":sorted({i for p in g for i in p["episode_ids"]})})
    out.sort(key=lambda x:x["media_windows"][0])
    for i,g in enumerate(out,1):g["group_id"]="draw_pressure:"+str(i)
    return out

def discover(e,graph,bundle,score,*,allow_dev=False,allow_dev_terminal_note=False):
    validate_sources(e,graph,bundle,score)
    check(allow_dev or e["input_tier"] in {"RAW_EVENTS_ONLY","INDEPENDENT_ATOMIC_ANNOTATED"},
          "development input requires explicit opt-in")
    check(not allow_dev_terminal_note or allow_dev,"terminal-note conflict requires development opt-in")
    base={"schema":SCHEMA,"video_id":e["video_id"],"input_tier":e["input_tier"],
          "template_id":"draw_preservation","subtype":"苦守保平","http_calls":0,
          "first_live_verified":False,"causal_verified":False,"quality_verified":False,
          "release_authorized":False}
    def stop(status,reason,**extra):return {**base,"status":status,"reason":reason,**extra}
    path=score["score_path"]
    if not path or not path[0].get("opening") or _score(path[0])!=(0,0):
        return stop("NOT_READY","complete_opening_score_required")
    last=_score(path[-1])
    if last[0]!=last[1]:return stop("NO_CANDIDATE","terminal_score_not_tied")
    if len(path)!=1 or last!=(0,0):
        return stop("NOT_READY","nonzero_draw_route_requires_localized_score_actions")
    # Reject any unbound LIVE scoring action, including enriched goals.
    goals=[a["event_id"] for a in e["atoms"].values() if a.get("broadcast_phase")=="LIVE"
           and is_goal(a) and not cancelled_goal(a)]
    if goals:return stop("NOT_READY","live_goal_conflicts_with_scoreless_route",event_ids=goals)
    closure,reason=_closure(e,allow_dev_terminal_note=allow_dev_terminal_note)
    if closure is None:return stop("NOT_READY",reason)
    if not closure["opening_t_sec"]<=path[0]["t_sec"]<=closure["full_time_t_sec"]:
        return stop("NOT_READY","opening_score_outside_match")
    groups=_groups(e,bundle,closure)
    profiles=[]
    for side in SIDES:
        other=SIDES[1-SIDES.index(side)]
        valid=[g for g in groups if not g["ambiguous"]]
        threats=[g for g in valid if other in g["attacking_teams"]]
        own=[g for g in valid if side in g["attacking_teams"]]
        saves=[g for g in valid if side in g["rescue_teams"]]
        strict=[g for g in threats if other in g["strict_threat_teams"]]
        paired=[g for g in threats if side in g["rescue_teams"]]
        # Counts are independently annotated physical episodes, not possession,
        # total shots or proof of tactical dominance. Rescue-only events are
        # allowed as response evidence but do not invent an opponent shot.
        ok=len(threats)>=2 and len(threats)>len(own) and len(saves)>=2 and bool(strict) and bool(paired)
        profiles.append({"defending_team":side,"opponent_team":other,
                         "opponent_attempt_group_ids":[g["group_id"] for g in threats],
                         "own_attempt_group_ids":[g["group_id"] for g in own],
                         "defensive_response_group_ids":[g["group_id"] for g in saves],
                         "strict_threat_group_ids":[g["group_id"] for g in strict],
                         "paired_pressure_response_group_ids":[g["group_id"] for g in paired],
                         "eligible":ok})
    candidates=[x for x in profiles if x["eligible"]]
    detail={"terminal_evidence":closure,"groups":groups,"profiles":profiles,
            "reference_used":False,"observed_episode_asymmetry_not_possession":True}
    if len(candidates)!=1:
        return stop("NO_CANDIDATE","insufficient_or_ambiguous_defensive_pressure_evidence",**detail)
    return stop("CANDIDATE_READY_DEV" if closure["terminal_basis"].startswith("dev_")
                or e["input_tier"] not in {"RAW_EVENTS_ONLY","INDEPENDENT_ATOMIC_ANNOTATED"}
                else "CANDIDATE_READY",None,candidate=candidates[0],**detail)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("evidence","graph","episodes","score","out-dir"):
        p.add_argument("--"+k,required=True,type=Path)
    p.add_argument("--allow-dev",action="store_true")
    p.add_argument("--allow-dev-terminal-note",action="store_true")
    a=p.parse_args()
    paths=(a.evidence,a.graph,a.episodes,a.score)
    import hashlib
    result=discover(*(read(x) for x in paths),allow_dev=a.allow_dev,
                    allow_dev_terminal_note=a.allow_dev_terminal_note)
    result["input_sha256"]={str(x):hashlib.sha256(x.read_bytes()).hexdigest() for x in paths}
    a.out_dir.mkdir(parents=True,exist_ok=False)
    write(a.out_dir/"discovery.json",result)
    print(result["status"],result["reason"],result.get("candidate"))
    check(result["status"] in {"CANDIDATE_READY","CANDIDATE_READY_DEV"},"draw discovery gate blocked")

if __name__=="__main__":main()
