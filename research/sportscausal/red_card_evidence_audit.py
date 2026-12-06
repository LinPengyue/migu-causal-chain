"""O0/O1 red-card evidence audit (no story selection or reference access).

An explicit dismissal is a manpower-state transition, not evidence of
dominance or causal impact. Keep unresolved recipients and overlapping
material as blockers. Audit the actual pre/post action and score evidence
before choosing a story composition.
"""
import argparse
from copy import deepcopy
import hashlib
from pathlib import Path
import re
from semantic_normalization import Roles,values
from layered_phase_discovery import physical_beats
from r2bc_patterns import validate_sources
from episode_semantics import normalize_for_episodes
from goal_role_semantics import bind_score_outcomes
from template_graph import check,read,write

TID="red_card_restructuring"
SIDES={"team_1","team_2"}
RED=re.compile(r"红牌|两黄变一红|两黄一红|第二张黄牌.{0,12}罚下|red[ _-]?card|second[ _-]?yellow",re.I)
NEG=re.compile(r"取消|撤销|改判|没有红牌|未出示红牌|不是红牌|红牌争议|可能|疑似|要求红牌|cancel|rescinded|overturn",re.I)
END=re.compile(r"全场(?:比赛)?结束|终场哨|full[_ -]?time|^\\s*比赛结束[。！!]?\\s*$",re.I)
HALF=re.compile(r"[上下]半场|half[_ -]?time",re.I)
RED_TYPES={"redcard","secondyellow","secondyellowcard","yellowredcard","红牌","两黄一红","两黄变一红"}
YELLOW_TYPES={"yellowcard","黄牌"}

def _overlap(a,b):
    return a[0]<b[1] and b[0]<a[1]

def _card_types(a):
    return {re.sub(r"[ _-]","",str(x)).lower() for x in values(a,"Card_Type")}

def _red_signal(a):
    return bool(_card_types(a)&RED_TYPES or RED.search(a.get("notes") or ""))

def recipient(a,teams):
    """Only role-local explicit recipient phrases; no generic team mention."""
    note=a.get("notes") or "";roles=Roles(teams)
    side=roles.side
    who=r"(?P<side>"+side+r")\s*(?:(?P<num>\d{1,2})号)?(?:球员|队员)?"
    red=RED.pattern
    # Avoid attributing the other team's foul/victim to the dismissed player.
    # A short bounded same-clause grammatical span, never arbitrary adjacency.
    patterns=[r"(?:裁判|主裁判)?\s*(?:向|给|对)\s*"+who+r"\s*(?:直接)?(?:出示|亮出|掏出|判罚)?\s*(?:"+red+r")",
              who+r"\s*(?:犯规|铲球犯规)?\s*(?:被裁判)?(?:被|吃到|领到|收到|获得|吃|领|得到|拿到)?\s*(?:直接)?(?:"+red+r")",
              who+r"\s*(?:被|因两黄)\s*(?:罚下|罚出场)"]
    claims=[]
    for p in patterns:
        for m in re.finditer(p,note,re.I):
            claim={"team":roles.aliases[m["side"]],"player_number":m["num"],"text":m.group()}
            if claim not in claims:claims.append(claim)
    # Explicit recipient-specific fields only. Ordinary Related_Player,
    # Active_Player or BallController may be someone else in the incident.
    for c in roles.claims(a,["Card_Recipient","Dismissed_Player","Carded_Player"]):
        claims.append({"team":c["team"],"player_number":c["player"],"text":c["text"]})
    sides={c["team"] for c in claims};nums={c["player_number"] for c in claims if c["player_number"]}
    return {"team":next(iter(sides)) if len(sides)==1 else None,
            "player_number":next(iter(nums)) if len(sides)==1 and len(nums)==1 else None,
            "status":"EXPLICIT" if len(sides)==1 and len(nums)<=1 else "CONFLICT" if claims else "UNRESOLVED",
            "claims":claims}

def inventory(e):
    atoms=e["atoms"];rows=[];rejections=[]
    nonlive=[a["window"] for a in atoms.values() if a["broadcast_phase"]!="LIVE"]
    for a in sorted(atoms.values(),key=lambda a:(a["t"],a["event_id"])):
        if not _red_signal(a):continue
        row={"event_id":a["event_id"],"type":a["type"],"t":a["t"],"window":deepcopy(a["window"]),
             "broadcast_phase":a["broadcast_phase"],"notes":a.get("notes") or "",
             "card_type":sorted(_card_types(a)),"recipient":recipient(a,e.get("teams"))}
        reason=None
        if a["broadcast_phase"]!="LIVE":reason="nonlive_red_mention"
        elif a["type"] not in {"Receive_a_card","Referees_decision"}:reason="not_card_decision_atom"
        elif a.get("enrichment_provenance"):reason="enriched_dismissal_not_independent"
        elif NEG.search(row["notes"]):reason="reversal_or_uncertain_dismissal"
        elif _card_types(a)&YELLOW_TYPES and not _card_types(a)&RED_TYPES:reason="yellow_attribute_conflicts_with_red_mention"
        elif row["recipient"]["status"]!="EXPLICIT":reason="recipient_unresolved_or_conflicting"
        elif any(_overlap(a["window"],w) for w in nonlive):reason="known_nonlive_overlap"
        if reason:rejections.append({**row,"reason":reason})
        else:rows.append(row)
    # Co-window duplicate witnesses may describe one dismissal. Merge only
    # if the same named player, or one exact shared window with compatible
    # identity. Unknown independent red cards are not automatically merged.
    groups=[]
    for r in rows:
        hits=[g for g in groups if any(_overlap(r["window"],x["window"]) for x in g)]
        if not hits:groups.append([r]);continue
        members=[x for g in hits for x in g]+[r]
        groups=[g for g in groups if g not in hits];groups.append(members)
    dismissals=[]
    for g in groups:
        sides={x["recipient"]["team"] for x in g}
        nums={x["recipient"]["player_number"] for x in g if x["recipient"]["player_number"]}
        windows={tuple(x["window"]) for x in g}
        if len(sides)!=1 or len(nums)>1 or (len(g)>1 and len(windows)>1 and not all(x["recipient"]["player_number"] for x in g)):
            rejections.extend({**r,"reason":"overlapping_ambiguous_dismissals"} for r in g);continue
        if len(g)>1 and not nums:
            rejections.extend({**r,"reason":"duplicate_or_multiple_unidentified_dismissals"} for r in g);continue
        lo=min(r["window"][0] for r in g);hi=max(r["window"][1] for r in g)
        side=next(iter(sides))
        dismissals.append({"event_ids":[r["event_id"] for r in g],"dismissed_team":side,
            "dismissed_player_number":next(iter(nums)) if nums else None,
            "opposing_team":next(iter(SIDES-{side})),"window":[lo,hi],
            "action_t_sec":min(r["t"] for r in g),"witnesses":g,
            "annotated_manpower_delta":{side:-1,next(iter(SIDES-{side})):0},
            "absolute_player_counts":None,"first_live_verified":False})
    return sorted(dismissals,key=lambda x:x["action_t_sec"]),rejections

def audit(e,graph,bundle,score,*,allow_dev=False):
    validate_sources(e,graph,bundle,score)
    check(allow_dev or e["input_tier"] in {"RAW_EVENTS_ONLY","INDEPENDENT_ATOMIC_ANNOTATED"},
          "development input requires explicit opt-in")
    check(bind_score_outcomes(normalize_for_episodes(e),score)==graph["goal_bindings"],
          "score binding source mismatch")
    ds,reject=inventory(e);atoms=e["atoms"]
    terminal=min([a["t"] for a in atoms.values() if a["broadcast_phase"]=="LIVE" and a["type"]=="Full_time"
                  and END.search(a.get("notes") or "") and not HALF.search(a.get("notes") or "")] or [e["duration_sec"]])
    beats=physical_beats(e,bundle)
    nonlive=[a["window"] for a in atoms.values() if a["broadcast_phase"]!="LIVE"]
    clean=[b for b in beats if b["actor"] in SIDES and not b.get("order_ambiguous")
           and len(b["media_windows"])==1 and not any(_overlap(b["span"],w) for w in nonlive)]
    # Only the shared role-bound goalkeeper responses count as defensive
    # evidence at this stage; generic defensive atoms remain review context.
    rescues=[ep for ep in bundle["episodes"] if ep["predicate"]=="goalkeeper_rescue"
             and ep["actor_role"]=="goalkeeper_team" and ep["actor"] in SIDES
             and ep["media_windows"] and not any(_overlap(w,v) for w in ep["media_windows"] for v in nonlive)]
    bindings=graph["goal_bindings"]["bindings"];unresolved=graph["goal_bindings"]["unresolved"]
    bound_ids={b["event_id"] for b in bindings}
    unbound_goals=[{"event_id":a["event_id"],"t":a["t"],"window":deepcopy(a["window"]),
        "goal_roles":deepcopy(a["goal_roles"])} for a in graph["atoms"]
        if a["broadcast_phase"]=="LIVE" and (a.get("goal_roles") or {}).get("goal_kind")=="ordinary_goal_annotation"
        and a["event_id"] not in bound_ids]
    # A keeper rescue can establish pre-dismissal match context without
    # implying a particular opponent shooter, territorial control, or shot.
    # Keep set-piece executions as weaker context, never strict threats.
    restarts=[{"event_id":a["event_id"],"actor":a["execution_actor"]["team"],
               "window":deepcopy(a["window"]),"type":a["type"]} for a in graph["atoms"]
              if a["broadcast_phase"]=="LIVE" and a["type"] in {"Corner_kick","Free_kick"}
              and a["execution_actor"]["team"] in SIDES
              and not any(_overlap(a["window"],w) for w in nonlive)]
    rows=[]
    for i,d in enumerate(ds):
        lo,hi=d["window"]
        start=ds[i-1]["window"][1] if i else 0
        end=min(terminal,ds[i+1]["window"][0]) if i+1<len(ds) else terminal
        unbound_ids={x["event_id"] for x in unbound_goals}
        eligible=[b for b in clean if not set(b["event_ids"]) & unbound_ids]
        before=[b for b in eligible if start<=b["span"][0] and b["span"][1]<=lo]
        after=[b for b in eligible if hi<=b["span"][0] and b["span"][1]<=end]
        pre_rescues=[deepcopy(ep) for ep in rescues if all(start<=w[0]<w[1]<=lo for w in ep["media_windows"])]
        post_rescues=[deepcopy(ep) for ep in rescues if all(hi<=w[0]<w[1]<=end for w in ep["media_windows"])]
        phase_unbound=[x for x in unbound_goals if start<=x["t"]<=end]
        pre_score=[b for b in bindings if b["action_t_sec"]<lo]
        post_score=[b for b in bindings if hi<=b["action_t_sec"]<=end]
        inside=[b for b in bindings if lo<=b["action_t_sec"]<hi]
        # A dismissal inventory is not a validated 11-v-10 state. A prior
        # unresolved dismissal or another red card can change the differential.
        blockers=[]
        if hi>terminal or hi>=end:blockers.append("no_post_dismissal_interval")
        if unresolved or inside:blockers.append("score_localization_uncertain")
        if phase_unbound:blockers.append("unbound_goal_annotation_requires_review")
        if not before and not pre_rescues:blockers.append("missing_pre_action_evidence")
        if not after and not post_rescues:blockers.append("missing_post_action_evidence")
        if any(x["broadcast_phase"]=="LIVE" and x["reason"] not in {"nonlive_red_mention","not_card_decision_atom"}
               for x in reject):blockers.append("unresolved_live_red_card_inventory")
        rows.append({"dismissal":d,"pre_interval":[start,lo],"post_interval":[hi,end],
            "pre_score":None if unresolved or inside else (pre_score[-1]["score_after"] if pre_score else score["score_path"][0]["score"]),
            "pre_score_bindings":deepcopy(pre_score),"post_score_bindings":deepcopy(post_score),
            "pre_attack_beats":deepcopy(before),"post_attack_beats":deepcopy(after),
            "pre_keeper_responses":pre_rescues,"post_keeper_responses":post_rescues,
            "pre_restart_context":[x for x in restarts if start<=x["window"][0]<x["window"][1]<=lo],
            "post_restart_context":[x for x in restarts if hi<=x["window"][0]<x["window"][1]<=end],
            "unbound_goal_annotations":deepcopy(phase_unbound),
            "pre_context_basis":"attack_or_role_bound_keeper_rescue_not_dominance",
            "post_defensive_context_event_ids":[a["event_id"] for a in sorted(atoms.values(),key=lambda x:(x["t"],x["event_id"]))
                if a["broadcast_phase"]=="LIVE" and a["type"] in {"Defensive_action","Save","Goal_line_clearance"}
                and hi<=a["window"][0]<a["window"][1]<=end and not any(_overlap(a["window"],w) for w in nonlive)],
            "pre_attack_counts":{s:sum(b["actor"]==s for b in before) for s in sorted(SIDES)},
            "post_attack_counts":{s:sum(b["actor"]==s for b in after) for s in sorted(SIDES)},
            "blockers":blockers,"status":"EVIDENCE_READY_FOR_STORY_DESIGN" if not blockers else "EVIDENCE_INCOMPLETE",
            "tactical_change_verified":False,"causal_verified":False})
    return {"schema":"sportscausal_red_card_evidence_audit_v1","template_id":TID,
        "category":"关键转折故事链","subtype":"红牌冲击与攻守重构","video_id":e["video_id"],"input_tier":e["input_tier"],
        "status":"EVIDENCE_READY_FOR_STORY_DESIGN" if any(not r["blockers"] for r in rows) else "EVIDENCE_INCOMPLETE",
        "dismissals":ds,"rejected_red_mentions":reject,"phase_evidence":rows,
        "unresolved_score_bindings":deepcopy(unresolved),"unbound_goal_annotations":unbound_goals,"terminal_t_sec":terminal,
        "reference_used":False,"http_calls":0,"first_live_verified":False,"release_authorized":False}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("evidence","graph","episodes","score","out-dir"):p.add_argument("--"+k,required=True,type=Path)
    p.add_argument("--allow-dev",action="store_true")
    a=p.parse_args();paths=(a.evidence,a.graph,a.episodes,a.score)
    out=audit(*(read(x) for x in paths),allow_dev=a.allow_dev)
    out["input_sha256"]={str(x.resolve()):hashlib.sha256(x.read_bytes()).hexdigest() for x in paths}
    a.out_dir.mkdir(parents=True,exist_ok=False)
    write(a.out_dir/"red_card_evidence_audit.json",out)
    print(out["status"],len(out["dismissals"]),len(out["rejected_red_mentions"]))

if __name__=="__main__":main()
