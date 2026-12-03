"""Zero-HTTP audit of the shared adapter on archived real proposal pools.

No generator/model/render calls. The historical native selections are
rebound on their actual parent EDL, not treated as new quality evidence.
"""
import argparse
from collections import Counter
from copy import deepcopy
from pathlib import Path
import sys
from template_graph import read, write, check
from stage_r3_critic_adapter import stage
from run_r3_original_agent import check_overlay
from r3_critic_adapter import planner_proposal_view, check_fresh_selection

def audit_pool(plan,pool,edl,binder,selection=None):
    original=deepcopy((plan,pool,edl))
    view,audit=planner_proposal_view(plan,pool,edl,[],binder)
    check(audit is not None,"coverage inactive on archived R3 plan")
    check((plan,pool,edl)==original,"raw inputs changed")
    offered={p["proposal_id"] for p in view}
    audit["planner_proposal_ids"]=sorted(offered)
    audit["known_replay_events"]=sum(bool(e.get("known_replay_or_slowmo")) for p in pool for e in p["events"])
    audit["unselectable_reason_counts"]=dict(Counter(e["reason"].split(":")[0] for r in audit["records"] for e in r["unselectable_events"]))
    for p,r in zip(pool,audit["records"]):
        if all(e.get("known_replay_or_slowmo") for e in p["events"]):
            check(p["proposal_id"] not in offered,"all-replay proposal offered")
        check(bool(r["new_window_events"])==(p["proposal_id"] in offered),"new-window feasibility inconsistent")
    if selection:
        def bind(proposals):
            try:
                t=binder(deepcopy(selection),deepcopy(proposals),deepcopy(edl),set())
                return {"status":"BOUND","trial_id":t["trial_id"],"windows":t["windows"]}
            except ValueError as exc:
                return {"status":"NOT_BOUND","reason":str(exc)}
        old=bind(pool);new=bind(view)
        audit["historical_selection"]={"before":old,"after":new,
            "scope":"rebound on archived persisted pool; not certification of historical pool identity"}
        if old["status"]=="BOUND":
            check(new==old,"historically bindable selection lost or altered")
        else:
            sig=audit["binding_signature"]
            feedback=[{"status":"PLAN_NOT_BOUND","selection":selection,"r3_binding_signature":sig}]
            try:check_fresh_selection(selection,feedback,sig)
            except ValueError as exc:check(str(exc)=="r3_same_failed_binding_without_new_evidence","unexpected repeat guard")
            else:raise ValueError("repeat guard did not reject identical failed selection")
            audit["same_failed_selection_guard"]="PASS"
    return audit

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--paid-dir",action="append",type=Path,default=[],
                   help="archived paid run containing story_plan.json and original_agent")
    p.add_argument("--resume-dir",action="append",type=Path,default=[],
                   help="archived D resume directory with story_plan, candidate_edl and prior_pool")
    p.add_argument("--original-algo",required=True,type=Path)
    p.add_argument("--out-dir",required=True,type=Path)
    a=p.parse_args();out=a.out_dir.resolve()
    check(bool(a.paid_dir or a.resume_dir),"no historical inputs")
    out.mkdir(parents=True,exist_ok=False)
    algo=stage(a.original_algo,out/"overlay",focused_search=True)
    check_overlay(algo,out/"overlay"/"overlay_manifest.json",focused_search=True)
    sys.path.insert(0,str(algo))
    from story_video_agent_v3.story_first_revision import bind_story_first_trial
    records=[]
    for folder in a.paid_dir:
        native=folder/"original_agent"
        def archived_input(name):
            for candidate in (folder/name,native/"00_baseline"/name,native/"01_initial_story"/name):
                if candidate.is_file():return read(candidate)
            raise ValueError("missing archived input: "+str(folder/name))
        plan=archived_input("story_plan.json")
        pool=read(native/"story_first"/"story_first_pool.json")["proposals"]
        reports=[]
        for rnd in sorted(native.glob("02_round_*")):
            parent=rnd/"parent_working_edl.json";planner=rnd/"llm_revision_planner.json"
            if not parent.is_file() or not planner.is_file():continue
            doc=read(planner);selection=doc.get("story_first_trial")
            # Later native rounds can replace replay proposals. If a selection
            # is not from the archived pool, report this instead of guessing.
            known={q["proposal_id"] for q in pool}
            if selection and not all(x["proposal_id"] in known for x in selection["selections"]):
                reports.append({"round":rnd.name,"status":"POOL_VERSION_UNAVAILABLE"});continue
            # A final persisted pool may differ from the exact earlier pool.
            # Only first-round selection is asserted when original input
            # pool history is unavailable; later rounds are feasibility-only.
            audit=audit_pool(plan,pool,read(parent),bind_story_first_trial,
                             selection if rnd.name=="02_round_01" else None)
            reports.append({"round":rnd.name,**audit})
        if not reports:
            reports=[{"round":"seed_only",**audit_pool(plan,pool,archived_input("candidate_edl.json"),bind_story_first_trial)}]
        records.append({"directory":str(folder),"template_id":plan["a_story_template_context"]["template_id"],"rounds":reports})
    for folder in a.resume_dir:
        plan=read(folder/"story_plan.json");pool=read(folder/"prior_pool.json")["proposals"]
        records.append({"directory":str(folder),"template_id":plan["a_story_template_context"]["template_id"],
                        "rounds":[{"round":"resume_seed",**audit_pool(plan,pool,read(folder/"candidate_edl.json"),bind_story_first_trial)}]})
    report={"schema":"r3_shared_coverage_history_audit_v1","status":"PASS_CHECKED_POOLS",
            "templates":sorted({x["template_id"] for x in records}),"runs":records,
            "http_calls":0,"render":False,"first_live_verified":False,"release_authorized":False}
    write(out/"COVERAGE_HISTORY_AUDIT.json",report)
    print(report["status"],report["templates"])

if __name__=="__main__":main()
