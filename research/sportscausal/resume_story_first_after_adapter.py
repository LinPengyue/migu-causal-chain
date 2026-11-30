"""Research-only continuation after a failed initial Planner.

Reuse the exact V0 and real P1 hypotheses from a failed run. The new adapter
may change goal-role metadata only. Use the original Story-First selector,
P2, P3 and outer continuation; no replacement generator or verifier.
Never authorize formal delivery or count this as a fresh end-to-end run.
"""
import argparse
import hashlib
import json
import sys
import time
from pathlib import Path
from template_graph import check, read, write, known_nonlive
from r3_legacy_agent_adapter import sha
from run_r3_original_agent import frozen_input, check_overlay
from stage_r3_critic_adapter import stage

ROLE_FIELDS={"role","beat","goal_anchor_t_sec","goal_event_id",
             "tactical_role","goal_identity_basis"}


def digest(obj):
    return hashlib.sha256(json.dumps(obj,sort_keys=True,ensure_ascii=False).encode()).hexdigest()


def validate_resume(old_rows, rows, pool, evidence, events, source_sha):
    check(len(old_rows)==len(rows)>0,"seed count changed")
    check(pool["source_sha256"]==source_sha and
          pool["initial_edl_sha256"]==digest(old_rows),"prior pool source/EDL mismatch")
    for a,b in zip(old_rows,rows):
        check({k:v for k,v in a.items() if k not in ROLE_FIELDS}==
              {k:v for k,v in b.items() if k not in ROLE_FIELDS},"non-role seed change")
        if a==b:
            continue
        eid=b.get("goal_event_id")
        atom=evidence["atoms"].get(eid,{})
        check(a["role"]=="attacking_threat" and
              b["role"]==b["beat"]=="threat_"+str(eid)+"_goal_action"
              and b["tactical_role"]=="attacking_threat"
              and b["goal_identity_basis"]=="live_goal_annotation_not_visual_verification"
              and eid in b["event_ids"] and atom.get("type") in ("Goal","Own_goal","Header_goal")
              and atom.get("broadcast_phase")=="LIVE"
              and b["media_in"]<=b["goal_anchor_t_sec"]==atom["t"]<=b["media_out"],
              "invalid role-only goal repair")
    check(any(r.get("goal_event_id") for r in rows),"no repaired goal role")
    by={e["event_id"]:e for e in events}
    check(len(by)==len(events),"duplicate source event")
    anchors=[r for r in old_rows if r.get("story_anchor")]
    scopes={(a["segment_id"],b["segment_id"]):
            [a["media_out"],b["media_in"]] for a,b in zip(anchors,anchors[1:])}
    ids=set()
    for p in pool["proposals"]:
        pid=p["proposal_id"]
        check(pid not in ids,"duplicate prior proposal")
        ids.add(pid)
        s=p["scope"]; key=(s["from_segment_id"],s["to_segment_id"])
        check(key in scopes and scopes[key]==s["source_interval_sec"],"changed P1 interval")
        lo,hi=scopes[key]
        for e in p["events"]:
            raw=by.get(e["event_id"])
            check(raw is not None,"prior proposal references unknown event")
            t=e["source_pts_sec"]
            check(lo<=t<=hi and t==raw["media_time"]["event_time_sec"],
                  "prior proposal PTS mismatch")
            check(not known_nonlive(raw) or e["known_replay_or_slowmo"] is True,
                  "prior replay classification weakened")
    check(bool(ids),"empty prior proposal pool")


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("pack","evidence","events","source","source-manifest","prior-run",
              "original-algo","out-dir"):
        p.add_argument("--"+k,required=True,type=Path)
    p.add_argument("--enable-real-api",action="store_true")
    p.add_argument("--approve-budget",action="store_true")
    p.add_argument("--max-calls",type=int,default=15)
    p.add_argument("--max-cost-usd",type=float,default=.083225)
    p.add_argument("--outer-rounds",type=int,choices=(1,2,3),default=3)
    a=p.parse_args()
    check(not a.enable_real_api or a.approve_budget,"explicit budget approval required")
    prior=a.prior_run.resolve()
    old_report=read(prior/"report.json")
    old_prov=read(prior/"input_provenance.json")
    check(old_report["status"]=="ORIGINAL_AGENT_RETURNED" and
          old_report["native_delivery"]["metrics"]["candidate_rendered"]==0,
          "prior run is not an unrendered continuation")
    loop=read(prior/"original_agent"/"phase8_loop_state.json")
    failed=read(prior/"original_agent"/"02_round_01"/"llm_revision_planner.json")
    check(loop["stop_reason"]=="STOP_NO_ACTION" and not failed["ok"]
          and str(failed.get("error","")).startswith("parse:"),"prior stop is not planner parse failure")
    check(not (prior/"original_agent"/"story_first_outer").exists() and
          not (prior/"original_agent"/"02_round_01"/"story_first_trial.json").exists(),
          "prior Story-First trial already exists")
    check(1<=a.max_calls<=24-int(old_report["http_calls"]) and
          0<a.max_cost_usd<=.10-float(old_report["est_cost_usd"])+1e-9,
          "continuation exceeds combined original budget")
    plan,rows,report,evidence,events=frozen_input(a.pack,a.evidence,a.events)
    check(plan["template_id"]=="alternating_threats","unsupported adapter continuation")
    manifest=read(a.source_manifest)
    source=a.source.resolve()
    source_sha=sha(source)
    check(manifest["video_id"]==evidence["video_id"] and manifest["sha256"]==source_sha
          and old_prov["source_sha256"]==source_sha
          and old_prov["evidence_sha256"]==sha(a.evidence)
          and old_prov["events_sha256"]==sha(a.events),"source/evidence/events changed")
    check(old_prov["plan_sha256"]==sha(prior/"story_plan.json") and
          old_prov["edl_sha256"]==sha(prior/"candidate_edl.json"),"prior pack changed")
    old_rows=read(prior/"original_agent"/"01_initial_story"/"candidate_edl.json")
    pool_path=prior/"original_agent"/"story_first"/"story_first_pool.json"
    pool=read(pool_path)
    out=a.out_dir.resolve()
    check(not out.exists(),"fresh continuation directory required")
    out.mkdir(parents=True)
    algo=stage(a.original_algo,out/"overlay")
    check_overlay(algo,out/"overlay"/"overlay_manifest.json")
    sys.path.insert(0,str(algo))
    from story_video_agent_v3.fresh_e2e_cli import validate_render_rows
    from story_video_agent_v3.story_video_verifier import timeline_mp4_aligned
    from story_video_agent_v3.story_e2e_agent import _render_edl
    from story_video_agent_v3.story_first_outer import _select,continue_story_first,OUTER_CALL_RESERVE
    from story_video_agent_v3.story_first_revision import bind_story_first_trial,review_story_first_trial,replace_replay_proposals
    from story_video_agent_v3.story_first_p3 import run_p3_revision,MAX_P3_ROUNDS
    from story_video_agent_v3.story_first_search import story_first_calls_left
    from story_video_agent_v3.story_paid_eval import build_capped_provider,provider_usage
    from story_video_agent_v3.first_live_window_evidence import load_evidence_store
    from story_video_agent_v3.self_revise_agent import apply_candidate_revision
    from story_video_agent_v3.story_edl_safety import check_source_pts_monotonic
    rows=validate_render_rows(rows)
    validate_resume(old_rows,rows,pool,evidence,events,source_sha)
    rendered=read(prior/"render_manifest.json")
    mp4=Path(rendered["story_clean"])
    check(sha(mp4)==rendered["story_clean_sha256"],"prior V0 MP4 hash mismatch")
    check(timeline_mp4_aligned(edl=rows,mp4=mp4)["aligned"],"role-only V0 not aligned")
    provenance={"schema":"story_first_research_continuation_v1",
        "source_sha256":source_sha,"prior_pool_sha256":sha(pool_path),
        "prior_edl_digest":digest(old_rows),"corrected_edl_digest":digest(rows),
        "prior_mp4_sha256":sha(mp4),"new_pack_edl_sha256":sha(a.pack/"candidate_edl.json"),
        "new_pack_plan_sha256":sha(a.pack/"story_plan.json"),
        "prior_http_calls":old_report["http_calls"],"prior_est_cost_usd":old_report["est_cost_usd"],
        "reused_proposal_count":len(pool["proposals"]),"reused_prior_p1_as_hypotheses":True,
        "prior_proposal_role_context_unchanged":True,"fresh_end_to_end":False,
        "first_live_verified":False,"release_authorized":False,"preview_only":True}
    write(out/"input_provenance.json",provenance)
    write(out/"candidate_edl.json",rows)
    write(out/"story_plan.json",plan)
    write(out/"prior_pool.json",pool)
    if not a.enable_real_api:
        write(out/"report.json",{**provenance,"status":"CONTINUATION_PREPARED_ZERO_HTTP","http_calls":0})
        return
    api=build_capped_provider(max_calls=a.max_calls,max_cost_usd=a.max_cost_usd)
    status=api.status()
    check(status.get("planner_ready") and status.get("vision_ready"),"real API unavailable")
    t0=time.time()
    def render(edl,directory):
        return _render_edl(plan=plan,video=source,edl=edl,out_dir=directory).get("story_clean")
    store=load_evidence_store(None)
    teams=read(a.events).get("teams")
    history={"instruction":"Prior P1 hypotheses were generated before goal-role metadata repair. "
        "Use corrected accepted-cut roles; hypotheses remain unverified. No source window changed.",
        "prior_planner_failure":failed["error"]}
    tried=set()
    result={**provenance,"status":"UNRESOLVED","requested_outer_rounds":a.outer_rounds}
    try:
        review=None
        for attempt in range(2):
            folder=out/("initial_p2" if attempt==0 else "initial_p2_replay_replan")
            folder.mkdir()
            if story_first_calls_left(api)<2:
                result["status"]="BUDGET_STOP"
                break
            selection=_select(api,story_plan=plan,current_edl=rows,
                proposals=pool["proposals"],history=history,out=folder)
            if selection is None:
                result["status"]="NO_SELECTION"
                break
            trial=bind_story_first_trial(selection,pool["proposals"],rows,tried)
            tried.add(trial["trial_id"])
            review=review_story_first_trial(trial,api=api,source_mp4=source,
                source_sha=source_sha,out_dir=folder/"p2",first_live_store=store,
                source_events=events,teams=teams)
            write(folder/"p2_review.json",{"trial":trial,"review":review})
            result["status"]=review["status"]
            changes=replace_replay_proposals(pool,trial,review,events)
            if changes:
                write(out/"revised_pool.json",pool)
                history["source_review_feedback"]=review["feedback"]
            if not changes or review["status"]=="READY_FOR_TRIAL":
                break
        if review and review["status"]=="READY_FOR_TRIAL" and review["intents"]:
            intents=[{**i,"story_first_preview_only":True} for i in review["intents"]]
            trial_edl,applied=apply_candidate_revision(rows,intents,observations=[])
            write(out/"apply_report.json",applied)
            check(not applied["rejected"] and applied["evidence_bound_count"]==len(intents)
                  and check_source_pts_monotonic(trial_edl)["ok"],"trial EDL checks failed")
            write(out/"trial_edl.json",trial_edl)
            trial_mp4=render(trial_edl,out/"trial_render")
            check(trial_mp4 and Path(trial_mp4).is_file(),"trial render failed")
            p3_dir=out/"p3"
            p3=run_p3_revision(baseline_edl=rows,baseline_mp4=mp4,
                trial_edl=trial_edl,trial_mp4=Path(trial_mp4),review=review,
                proposals=pool["proposals"],story_plan=plan,out_dir=p3_dir,api=api,render=render,
                max_local_trims=MAX_P3_ROUNDS,
                reserve_calls=OUTER_CALL_RESERVE*(a.outer_rounds-1))
            result["p3"]=p3
            result["status"]=p3["stop_reason"]
            if p3.get("preview_accepted") is True:
                outer=continue_story_first(baseline_edl=rows,baseline_mp4=mp4,
                    first_p3_dir=p3_dir,first_p3=p3,first_review=review,story_plan=plan,
                    source_mp4=source,source_sha=source_sha,events=events,teams=teams,
                    first_live_store=store,api=api,render=render,out_dir=out/"story_first_outer",
                    max_outer_rounds=a.outer_rounds,data_tier="HUMAN_ATOM_ENRICHED_DEV",
                    replay_replacements=[change for row in pool.get("replay_revision_history",[])
                                         for change in row["changes"]])
                result["status"]="NATIVE_OUTER_RETURNED"
                result["outer"]=outer
    except (ValueError,OSError,RuntimeError) as exc:
        result.update(status="CONTINUATION_NOT_APPLIED",error=str(exc))
    finally:
        usage=provider_usage(api)
        result.update(api_usage=usage,http_calls=usage.get("http_attempts"),
            est_cost_usd=usage.get("est_cost_usd_real"),elapsed_sec=round(time.time()-t0,3))
        write(out/"report.json",result)


if __name__=="__main__":
    main()
