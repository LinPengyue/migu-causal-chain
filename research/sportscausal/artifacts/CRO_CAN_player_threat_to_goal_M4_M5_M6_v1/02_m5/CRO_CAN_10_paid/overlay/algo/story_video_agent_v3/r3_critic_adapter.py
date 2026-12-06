"""R4/R5.2: scoped inputs for the ORIGINAL Critic/Planner.

Only opt-in R3 plans carry agent_story_context. No alternate loop, no
Verifier changes, no new recovery/observation algorithm. The existing
scoreboard detector and native search still decide the action search prior.
"""
from copy import deepcopy

SCHEMA="r3_agent_story_context_v1"
_COMEBACK_ONLY={"thin_post_climax_tail","development_after_climax",
                "turn_before_opening","sparse_pre_turn_bridge"}

def story_context(plan):
    c=(plan or {}).get("agent_story_context")
    if isinstance(c,dict) and c.get("schema")==SCHEMA:
        return c
    return None

def score_pair(before,after):
    def parse(x):
        if isinstance(x,str):
            x=x.split(":")
        if not isinstance(x,(list,tuple)) or len(x)!=2:
            return None
        try:
            v=tuple(int(i) for i in x)
        except (TypeError,ValueError):
            return None
        return v if all(i>=0 for i in v) else None
    b,a=parse(before),parse(after)
    return (b,a) if b is not None and a is not None else None

def scope_diagnosis(diagnosis,plan,edl):
    """Restrict whole-match goal hypotheses to this story's actual goals.

    Preserve all native integrity, replay, duplication and generic
    transition issues. Required graph nodes are initial hypotheses, not
    video confirmation. Do not invent a goal recovery result.
    """
    c=story_context(plan)
    if c is None:
        return diagnosis
    d=deepcopy(diagnosis)
    targets={score_pair(t["score_before"],t["score_after"]):t for t in c["goal_targets"]}
    targets.pop(None,None)
    active={r["segment_id"]:r for r in edl if r.get("include_in_cut",True) and r.get("media_in") is not None}
    required_ids=sorted({sid for n in c["required_nodes"] for sid in n["segment_ids"] if sid in active})
    # Active rows' membership is authoritative when new edits retain it.
    required_ids=sorted(set(required_ids)|{sid for sid,r in active.items() if r.get("required_story_node_ids")})
    issues=[]; excluded=[]; seen=set()
    for issue in d.get("issues",[]):
        iid=issue.get("issue_id")
        if issue.get("category")=="goal_coverage":
            pair=score_pair(issue.get("score_before"),issue.get("score_after"))
            if pair not in targets:
                excluded.append({"issue_id":iid,"reason":"score_transition_outside_story_goal"})
                continue
            target=targets[pair]
            issue["r3_goal_target"]=deepcopy(target)
            seen.add(pair)
        if c["template_id"]!="comeback" and iid in _COMEBACK_ONLY:
            excluded.append({"issue_id":iid,"reason":"comeback_specific_heuristic"})
            continue
        # A valid one-anchor draft with known missing action is not a request
        # to rerun historical V3-R. Existing goal search handles the omission.
        if iid=="insufficient_media_segments" and active and any(
                n["type"]=="missing" for n in c["required_nodes"]):
            excluded.append({"issue_id":iid,"reason":"known_partial_r3_story_not_rebuild_request"})
            continue
        issues.append(issue)
    d["issues"]=issues
    d["r3_story_context"]=deepcopy(c)
    d["protected_story_segment_ids"]=required_ids
    d["r3_scope_audit"]={"excluded_legacy_issues":excluded,
        "goal_targets":deepcopy(c["goal_targets"]),
        "missing_goal_tasks_without_native_issue":[deepcopy(t) for pair,t in targets.items()
            if t.get("task_id") and pair not in seen],
        "original_goal_recovery_algorithm_unchanged":True}
    return d

def planner_view(diagnosis):
    """Reuse legacy protection contract in Critic/Planner only.

    Original diagnosis still has its actual goal IDs. Do not change shared
    story_timeline.protected_goal_segment_ids or Verifier code.
    """
    if "r3_story_context" not in diagnosis:
        return diagnosis
    return {**diagnosis,"protected_goal_segment_ids":list(dict.fromkeys(
        list(diagnosis.get("protected_goal_segment_ids") or [])+
        list(diagnosis.get("protected_story_segment_ids") or [])))}

def protect_planner_intents(revision,diagnosis,protect_filter):
    """Apply the original protection policy after a real LLM overlay too.

    No additional decision threshold: preserve the existing overturn
    evidence exception and allow all original non-anchor additions.
    """
    if "r3_story_context" not in diagnosis:
        return revision
    before=list(revision.get("revision_intents") or [])
    # Only extend protection to additional graph-required material.
    # Original goal policy is unchanged for legacy and actual goal rows.
    new_ids=set(diagnosis.get("protected_story_segment_ids") or [])-set(
        diagnosis.get("protected_goal_segment_ids") or [])
    after=protect_filter(before,sorted(new_ids))
    if after==before:
        return revision
    out={**revision,"revision_intents":after}
    out["r3_required_anchor_protection"]={"protected_segment_ids":sorted(new_ids),
        "blocked_intent_ids":[r.get("intent_id") for a,r in zip(before,after) if a!=r]}
    if str(out.get("decision")).upper()=="REVISE" and not any(
            i.get("action") not in {"keep","mark_unresolved","unresolved"} for i in after):
        # Same legacy keep-only normalization; not a new quality verdict.
        out["decision"]="UNRESOLVED"
    return out


# Shared R3 coverage bridge. No source review or model decision here.
import hashlib
import json

COVERAGE_POLICY="focused_story_first_source_coverage_v1"

def coverage_search_enabled(plan):
    """All R3 template contexts, including future templates; no whitelist."""
    c=(plan or {}).get("a_story_template_context")
    return isinstance(c,dict) and isinstance(c.get("template_id"),str) and bool(c["template_id"].strip())

def focused_search_enabled(plan):
    """Compatibility alias for callers of the original focused adapter."""
    return coverage_search_enabled(plan)

def binding_signature(rows,proposals):
    return hashlib.sha256(json.dumps([rows,proposals],sort_keys=True,
                                     ensure_ascii=False).encode()).hexdigest()

def _selection_key(selection):
    return json.dumps([
        sorted((str(x["proposal_id"]),sorted(x["event_ids"]),sorted(x.get("relation_ids",[])))
               for x in selection["selections"]),
        sorted((x["source_event_id"],x["target_event_id"],x["relation_type"])
               for x in selection.get("revised_relations",[]))
    ],sort_keys=True,ensure_ascii=False)

def check_fresh_selection(selection,feedback,sig):
    try:
        key=_selection_key(selection)
    except (KeyError,TypeError,ValueError):
        return  # native binder validates malformed selections
    for f in feedback:
        if f.get("status")=="PLAN_NOT_BOUND" and f.get("r3_binding_signature")==sig:
            try:
                same=_selection_key(f["selection"])==key
            except (KeyError,TypeError,ValueError):
                same=False
            if same:
                raise ValueError("r3_same_failed_binding_without_new_evidence")

def source_partition(edl,scope):
    lo,hi=scope["source_interval_sec"]
    occupied=[]
    for r in edl:
        if not r.get("include_in_cut",True) or r.get("media_in") is None or r.get("media_out") is None:
            continue
        a,b=max(lo,float(r["media_in"])),min(hi,float(r["media_out"]))
        if a<b:
            occupied.append({"segment_id":r["segment_id"],"source_window":[a,b],
                             "story_node_ids":list(r.get("story_node_ids",[])),
                             "semantic_anchor":r.get("story_anchor") is True})
    occupied.sort(key=lambda x:x["source_window"])
    gaps=[]; cursor=lo
    for r in occupied:
        a,b=r["source_window"]
        if a>cursor:gaps.append([cursor,a])
        cursor=max(cursor,b)
    if cursor<hi:gaps.append([cursor,hi])
    return occupied,gaps

def planner_proposal_view(plan,proposals,edl,feedback,binder):
    """Keep proposals with at least one native-bindable new event.

    Singleton checks establish feasibility only, not joint binding, first-live,
    narrative value or a chosen edit. Preserve generator order and full
    relational context, including invalid events marked unselectable.
    """
    if not coverage_search_enabled(plan):
        return proposals,None
    sig=binding_signature(edl,proposals)
    view=[]; records=[]
    active=[r for r in edl if r.get("include_in_cut",True)
            and r.get("media_in") is not None and r.get("media_out") is not None]
    for p in proposals:
        existing=[]; new=[]; invalid=[]
        occupied,gaps=source_partition(edl,p["scope"])
        for e in p["events"]:
            eid=e["event_id"]; t=e["source_pts_sec"]
            if e.get("known_replay_or_slowmo"):
                invalid.append({"event_id":eid,"reason":"annotated_replay_or_slowmo"})
                continue
            row=next((r for r in active if float(r["media_in"])<=t<float(r["media_out"])),None)
            if row is not None:
                if row.get("is_replay") or row.get("is_slow_motion"):
                    invalid.append({"event_id":eid,"reason":"existing_replay_or_slowmo"})
                else:
                    existing.append({"event_id":eid,"segment_id":row["segment_id"]})
                continue
            selection={"selections":[{"proposal_id":p["proposal_id"],"event_ids":[eid],
                                      "relation_ids":[]}],"rationale":"offline source-binding feasibility"}
            try:
                trial=binder(selection,[p],edl,set())
                windows=[{"start":w["source_pts_start"],"end":w["source_pts_end"],
                          "event_ids":w["event_ids"]} for w in trial["windows"]
                         if not w.get("existing_segment_id")]
                if not windows:raise ValueError("no_new_source_window")
                new.append({"event_id":eid,"candidate_windows":windows})
            except ValueError as exc:
                invalid.append({"event_id":eid,"reason":str(exc)})
        rec={"proposal_id":p["proposal_id"],"existing_context_events":existing,
             "new_window_events":new,"unselectable_events":invalid,
             "occupied_segments":occupied,"uncovered_source_gaps":gaps,
             "status":"AVAILABLE_FOR_MODEL_SELECTION" if new else "NO_BINDABLE_NEW_EVENT"}
        records.append(rec)
        if new:
            q=deepcopy(p)
            q["r3_source_coverage"]={k:v for k,v in rec.items() if k not in {"proposal_id","status"}}
            q["r3_source_coverage"]["policy"]=COVERAGE_POLICY
            view.append(q)
    audit={"schema":COVERAGE_POLICY,"binding_signature":sig,"raw_count":len(proposals),
           "planner_count":len(view),"records":records,
           "prior_same_input_binding_failures":[deepcopy(f) for f in feedback
                if f.get("status")=="PLAN_NOT_BOUND" and f.get("r3_binding_signature")==sig],
           "http_calls":0,"first_live_verified":False,"release_authorized":False}
    return view,audit
