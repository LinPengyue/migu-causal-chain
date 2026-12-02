"""H7.5: replay the frozen native Story-First binder; no model or video calls.

Full-proposal sweep is a binding diagnostic, not semantic acceptance.
The original selected subsets/relations are replayed separately.
Run with the same original algo directory used by H7.
"""
import argparse
from collections import Counter
from copy import deepcopy
from pathlib import Path
import sys
from template_graph import read, write, check
from stage_r3_critic_adapter import stage
from run_r3_original_agent import check_overlay

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--paid-dir",required=True,type=Path)
    p.add_argument("--original-algo",required=True)
    p.add_argument("--out-dir",required=True,type=Path)
    p.add_argument("--coverage-adapter",action="store_true")
    a=p.parse_args()
    paid=a.paid_dir.resolve()/"original_agent"
    pool=read(paid/"story_first"/"story_first_pool.json")["proposals"]
    edl=read(paid/"02_round_01"/"parent_working_edl.json")
    out=a.out_dir.resolve()
    out.mkdir(parents=True,exist_ok=False)
    algo=stage(a.original_algo,out/"overlay")
    check_overlay(algo,out/"overlay"/"overlay_manifest.json")
    sys.path.insert(0,str(algo))
    from story_video_agent_v3.story_first_revision import bind_story_first_trial
    def replay(selection):
        try:
            trial=bind_story_first_trial(deepcopy(selection),deepcopy(pool),deepcopy(edl),set())
            return {"status":"BOUND_FOR_SOURCE_REVIEW",
                    "trial_id":trial["trial_id"],
                    "windows":trial["windows"],
                    "new_window_count":sum(not w.get("existing_segment_id") for w in trial["windows"])}
        except ValueError as exc:
            return {"status":"NOT_BOUND","reason":str(exc)}
    rounds=[]
    for i in range(1,4):
        doc=read(paid/f"02_round_{i:02d}"/"llm_revision_planner.json")
        selection=doc["story_first_trial"]
        rounds.append({"round":i,"selection":selection,**replay(selection)})
    full=[]
    for prop in pool:
        selection={"selections":[{"proposal_id":prop["proposal_id"],
                    "event_ids":[x["event_id"] for x in prop["events"]],
                    "relation_ids":[x["relation_id"] for x in prop["relations"]]}],
                    "rationale":"Offline full-proposal binding diagnostic only"}
        full.append({"proposal_id":prop["proposal_id"],**replay(selection)})
    counts=Counter(x.get("reason","BOUND_FOR_SOURCE_REVIEW").split(":")[0] for x in full)
    check(len(full)==22,"unexpected H7 pool")
    check(all(x.get("reason")=="selected_story_adds_no_source_window" for x in rounds),
          "original failure not reproduced")
    report={"schema":"sportscausal_h7_native_binding_diagnostic_v1","http_calls":0,
            "actual_round_replays":rounds,"full_proposal_sweep":full,"counts":dict(counts),
            "claim_boundary":"Source binding only; no P2 first-live/narrative fit or video-quality claim; no proposal selected for paid continuation.",
            "release_authorized":False}
    write(out/"BINDING_REPORT.json",report)
    print(dict(counts))
    if a.coverage_adapter:
        from story_video_agent_v3.r3_critic_adapter import planner_proposal_view, check_fresh_selection
        frozen=read(a.paid_dir/"overlay"/"overlay_manifest.json")
        legacy=read(out/"overlay"/"overlay_manifest.json")
        check(legacy["staged_blobs"]==frozen["staged_blobs"],
              "default native overlay differs from H7")
        focused_algo=stage(a.original_algo,out/"coverage_overlay",focused_search=True)
        check_overlay(focused_algo,out/"coverage_overlay"/"overlay_manifest.json",focused_search=True)
        plan=read(a.paid_dir/"story_plan.json")
        before=deepcopy((plan,pool,edl))
        view,audit=planner_proposal_view(plan,pool,edl,[],bind_story_first_trial)
        check((plan,pool,edl)==before,"frozen input or raw proposal mutation")
        check(audit is not None and bool(view),"coverage bridge inactive or empty")
        offered={p["proposal_id"] for p in view}
        rejected={x["proposal_id"] for x in full if x.get("reason")=="selected_story_adds_no_source_window"}
        bound={x["proposal_id"] for x in full if x["status"]=="BOUND_FOR_SOURCE_REVIEW"}
        check(bool(bound) and bound<=offered,"lost native-bindable full proposal")
        check(not rejected & offered,"existing-only proposal still offered")
        original_selected={e["proposal_id"] for x in rounds for e in x["selection"]["selections"]}
        check(not original_selected & offered,"original failed selection remains offered")
        sig=audit["binding_signature"]
        selection=rounds[0]["selection"]
        feedback=[{"status":"PLAN_NOT_BOUND","selection":selection,"r3_binding_signature":sig}]
        try:
            check_fresh_selection(rounds[1]["selection"],feedback,sig)
        except ValueError as exc:
            check(str(exc)=="r3_same_failed_binding_without_new_evidence","wrong repeat rejection")
        else:
            # Revised relation wording may change; the archived exact failed
            # selection must still be blocked without new evidence.
            try:
                check_fresh_selection(selection,feedback,sig)
            except ValueError as exc:
                check(str(exc)=="r3_same_failed_binding_without_new_evidence","wrong repeat rejection")
            else:
                raise ValueError("repeat failure not blocked")
        check_fresh_selection(selection,feedback,"changed_input_signature")
        audit.update(status="PASS_SOURCE_COVERAGE_PREFLIGHT",default_overlay_matches_H7=True,
                     raw_plan_edl_pool_unchanged=True,original_failed_proposals_excluded=sorted(original_selected),
                     native_bound_full_proposals_retained=sorted(bound),
                     planner_proposal_ids=sorted(offered),repeat_failure_gate_pass=True,
                     joint_selection_requires_native_binding=True)
        write(out/"COVERAGE_REPORT.json",audit)
        write(out/"planner_proposal_view.json",view)
        print(audit["status"],"raw",len(pool),"offered",len(view))
if __name__=="__main__":
    main()
