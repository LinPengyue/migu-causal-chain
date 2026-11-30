"""Pre-story V3-R source review planning; no API and no invented action PTS.

Annotation LIVE is a proposal, not broadcast identity. Review original
continuous windows before ordering/selection. Sparse score observations
define retrieval ranges, never a goal clip or its occurrence time.
"""
from pathlib import Path
import argparse
from template_graph import check, read, write, number
from story_materializer import windows_for


def _span(lo,hi,duration):
    check(number(lo) and number(hi) and 0<=lo<hi<=duration,"invalid source review window")
    return [lo,hi]


def build_plan(evidence,result,score_doc):
    duration=evidence["duration_sec"]
    check(result["video_id"]==score_doc["video_id"]==evidence["video_id"]
          and result["input_tier"]==evidence["input_tier"],"source mismatch")
    check(result["template_id"]=="alternating_threats"
          and result.get("strict_threat_metric_eligible",True) is True,
          "strict threat candidates required")
    rows={}
    for c in result["candidates"]:
        for n in c["nodes"]:
            check(n["predicate"]=="attacking_threat" and n["actor_role"]=="attacking_team",
                  "nonattack candidate in strict source review")
            windows=windows_for(evidence,n["event_ids"])
            check([g["window"] for g in windows]==n["media_windows"],"candidate window mismatch")
            for g in windows:
                lo,hi=_span(*g["window"],duration)
                key=(lo,hi)
                row=rows.setdefault(key,{"window":[lo,hi],"event_ids":set(),"episode_ids":set(),
                    "actors":set(),"candidate_ids":set(),"annotated_goal_action":False})
                row["event_ids"].update(g["event_ids"])
                row["episode_ids"].add(n["episode_id"])
                row["actors"].add(n["actor"])
                row["candidate_ids"].add(c["candidate_id"])
                row["annotated_goal_action"] |= any(evidence["atoms"][eid]["type"]=="Goal"
                                                     for eid in g["event_ids"])
    review=[]
    for i,(key,row) in enumerate(sorted(rows.items()),1):
        lo,hi=key
        review.append({**row,**{k:sorted(row[k]) for k in ("event_ids","episode_ids","actors","candidate_ids")},
            "review_id":"window:"+str(i),"continuous_context":[max(0,lo-12),min(duration,hi+12)],
            "broadcast_identity":"UNKNOWN","action_identity":"UNKNOWN",
            "first_live_verified":False,"eligible_for_verified_seed":False})
    scores=[]
    path=score_doc["score_path"]
    mapping=score_doc["score_side_mapping"]
    check(set(mapping)=={"left","right"} and set(mapping.values())=={"team_1","team_2"},
          "invalid score mapping")
    for i,(a,b) in enumerate(zip(path,path[1:]),1):
        t=b["t_sec"]
        check(number(a["t_sec"]) and number(t) and 0<=a["t_sec"]<t<=duration,
              "invalid score chronology")
        prior=b.get("previous_score_observed_t_sec")
        if prior is None:
            prior=a["t_sec"]
        check(number(prior) and a["t_sec"]<=prior<=t,"invalid previous score observation")
        old=tuple(int(x) for x in a["score"].split(":"))
        new=tuple(int(x) for x in b["score"].split(":"))
        delta=tuple(y-x for x,y in zip(old,new))
        check(delta in {(1,0),(0,1)} and b["delta_side"]==("left" if delta==(1,0) else "right"),
              "invalid score increment")
        # Include a small pre-observation buffer: a prior score can remain
        # displayed briefly after a goal. Retain full observation gap; a
        # fixed last-180s crop can exclude the actual live action.
        lo=max(0,prior-30)
        hi=min(duration,t+15)
        _span(lo,hi,duration)
        nearby=[r["review_id"] for r in review if r["window"][0]<hi and r["window"][1]>lo]
        scores.append({"score_path_index":i,"score_before":a["score"],"score_after":b["score"],
              "score_beneficiary":mapping[b["delta_side"]],
              "previous_score_observed_t_sec":prior,"confirmation_t_sec":t,
              "retrieval_interval":[lo,hi],"related_review_ids":nearby,
              "action_time_sec":None,"first_live_verified":False,
              "status":"SEARCH_ONLY_NOT_MEDIA"})
    return {"schema":"sportscausal_v3r_source_review_plan_v1","video_id":evidence["video_id"],
        "input_tier":evidence["input_tier"],"window_reviews":review,"score_searches":scores,
        "status":"SOURCE_REVIEW_REQUIRED","verified_seed_ready":False,
        "http_calls":0,"first_live_verified":False,"release_authorized":False,
        "policy":"no annotation-only first-live certification; no replay reordering; locate original action before rebuilding story"}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("evidence","result","score-path","out"):
        p.add_argument("--"+k,required=True)
    a=p.parse_args()
    out=Path(a.out)
    check(not out.exists(),"refuse to overwrite review plan")
    write(out,build_plan(read(a.evidence),read(a.result),read(a.score_path)))


if __name__=="__main__":
    main()
