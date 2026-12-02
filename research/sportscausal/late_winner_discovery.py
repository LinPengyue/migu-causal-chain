"""Late-winner candidate gate. Match clock and source media time are distinct.

A clock witness is input evidence, never a reference story or an inferred
percentage of broadcast duration. Public reports are development-only.
No rendering, model calls, or first-live certification in this module.
"""
from math import isfinite
from score_state_patterns import _score
from goal_role_semantics import is_goal, cancelled_goal
from r2bc_patterns import validate_sources
from r3_lead_preservation_preview import _terminal
from state_story_patterns import state_candidates
from r2bc_patterns import template

CLOCK_SCHEMA = "sportscausal_goal_clock_witness_v1"
MIN_LATE_ELAPSED_SEC = 79 * 60  # reported 80th minute begins after 79:00

def clock_gate(w, evidence, binding, *, min_elapsed_sec=MIN_LATE_ELAPSED_SEC,
               allow_dev=False):
    if not isinstance(w, dict):
        return "missing_action_clock"
    if (w.get("schema") != CLOCK_SCHEMA or w.get("video_id") != evidence["video_id"]
            or w.get("event_id") != binding["event_id"]
            or w.get("score_before") != binding["score_before"]
            or w.get("score_after") != binding["score_after"]
            or w.get("action_t_sec") != binding["action_t_sec"]):
        return "clock_witness_binding_mismatch"
    basis = w.get("basis")
    if basis not in {"source_clock_at_action", "independently_aligned_public_report_dev"}:
        return "unsupported_clock_basis"
    if basis == "independently_aligned_public_report_dev" and (
            not allow_dev or evidence["input_tier"] != "HUMAN_ATOM_ENRICHED_DEV"):
        return "external_clock_dev_only"
    if not isinstance(w.get("source_ref"), str) or not w["source_ref"].strip():
        return "missing_clock_provenance"
    interval = w.get("elapsed_match_sec_interval")
    if (not isinstance(interval, list) or len(interval) != 2
            or any(type(x) not in (int,float) or not isfinite(x) for x in interval)
            or not 0 <= interval[0] <= interval[1]):
        return "invalid_clock_interval"
    if interval[1] < min_elapsed_sec:
        return "goal_before_late_threshold"
    if interval[0] < min_elapsed_sec:
        return "clock_crosses_late_threshold"
    return None

def discover(e, graph, bundle, score, witness=None, *,
             min_elapsed_sec=MIN_LATE_ELAPSED_SEC, allow_dev=False):
    validate_sources(e, graph, bundle, score)
    if (type(min_elapsed_sec) not in (float,int) or not isfinite(min_elapsed_sec)
            or not 45*60 <= min_elapsed_sec <= 90*60):
        raise ValueError("invalid late elapsed threshold")
    base = {"schema":"sportscausal_late_winner_discovery_v1",
            "video_id":e["video_id"],"input_tier":e["input_tier"],
            "min_elapsed_sec":min_elapsed_sec,"http_calls":0,
            "first_live_verified":False,"quality_verified":False,
            "release_authorized":False}
    def stop(status, reason, **extra):
        return {**base,"status":status,"reason":reason,**extra}
    path=score["score_path"]
    if not path or _score(path[0]) != (0,0):
        return stop("NOT_READY","complete_opening_score_required")
    final=_score(path[-1])
    if final[0]==final[1]:
        return stop("NO_CANDIDATE","draw_at_full_time")
    side=0 if final[0]>final[1] else 1
    subject=score["score_side_mapping"][("left","right")[side]]
    margins=[_score(r)[side]-_score(r)[1-side] for r in path]
    # The last transition from non-leading to leading must survive every
    # subsequent score transition. A later insurance goal is not the winner.
    i=max(k for k in range(1,len(path)) if margins[k-1]<=0<margins[k])
    signs=[]
    for m in margins:
        s=(m>0)-(m<0)
        if not signs or signs[-1]!=s:
            signs.append(s)
    t=template("late_winner","战局故事链","末段制胜",
               "呈现制胜前的比赛状态、末段决定性进球与最终胜局",
               {"operator":"state_transition","signs":signs,
                "terminal_sign":1,"selection":"all"})
    cs=[c for c in state_candidates(t,score,bundle)
        if c["subjects"]==[subject] and
        [n["score_path_index"] for n in c["nodes"]]==list(range(len(path)))]
    if len(cs)!=1:
        return stop("NOT_READY","full_score_path_candidate_mismatch")
    c=cs[0]
    if c["unlocalized_state_indices"]:
        return stop("NOT_READY","unlocalized_required_score_action",
                    candidate=c)
    n=c["nodes"][i]
    roles=n.get("goal_roles",[])
    if len(roles)!=1 or roles[0].get("role_conflict") or not roles[0].get("score_binding"):
        return stop("NOT_READY","missing_or_conflicting_decisive_goal")
    b=roles[0]["score_binding"]
    a=e["atoms"][b["event_id"]]
    if (not is_goal(a) or cancelled_goal(a) or a["broadcast_phase"]!="LIVE"
            or a["t"]!=b["action_t_sec"] or a["window"]!=b["media_window"]
            or b["score_beneficiary"]!=subject):
        return stop("NOT_READY","invalid_decisive_goal")
    terminal,reason=_terminal(e,c,score,max_gap=180.)
    if terminal is None:
        return stop("NOT_READY",reason)
    bound={r["score_binding"]["event_id"] for n in c["nodes"]
           for r in n.get("goal_roles",[]) if r.get("score_binding")}
    unknown=[x["event_id"] for x in e["atoms"].values()
             if x["broadcast_phase"]=="LIVE" and is_goal(x)
             and not cancelled_goal(x) and x["t"]>=path[0]["t_sec"]
             and x["event_id"] not in bound]
    if unknown:
        return stop("NOT_READY","unbound_live_goal_in_story_scope",event_ids=unknown)
    reason=clock_gate(witness,e,b,min_elapsed_sec=min_elapsed_sec,allow_dev=allow_dev)
    info={"winner":subject,"decisive_path_index":i,"decisive_goal":b,
          "terminal_evidence":terminal,"template":t,"candidate":c,
          "clock_witness":witness}
    if reason:
        return stop("NO_CANDIDATE" if reason=="goal_before_late_threshold" else
                    "NOT_READY",reason,**info)
    return stop("CANDIDATE_READY",None,**info)

def main():
    import argparse
    from pathlib import Path
    from template_graph import read, write
    p=argparse.ArgumentParser(description=__doc__)
    for key in ("evidence","graph","episodes","score","out-dir"):
        p.add_argument("--"+key,required=True)
    p.add_argument("--clock-witness")
    p.add_argument("--min-elapsed-sec",type=float,default=MIN_LATE_ELAPSED_SEC)
    p.add_argument("--allow-dev",action="store_true")
    a=p.parse_args()
    result=discover(read(a.evidence),read(a.graph),read(a.episodes),read(a.score),
                    read(a.clock_witness) if a.clock_witness else None,
                    min_elapsed_sec=a.min_elapsed_sec,allow_dev=a.allow_dev)
    out=Path(a.out_dir);out.mkdir(parents=True,exist_ok=False)
    write(out/"discovery.json",result)

if __name__=="__main__":
    main()
