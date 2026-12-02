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
if __name__=="__main__":
    main()
