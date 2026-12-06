"""Class-15 N3: explicit, exact historical-preview reuse.

This opt-in is development-only. A previous overall human acceptance is
not a first-live certification, and does not authorize release. No reference
story or previous predictions are used to discover a new story.
"""
import argparse
from copy import deepcopy
from pathlib import Path
from r3_adjudication_localization_preflight import build as preflight,_sha
from story_materializer import materialize,windows_for
from goal_role_semantics import is_goal,cancelled_goal
from template_graph import check,read,write

POLICY="adjudication_reviewed_window_turning_point"

def build(result,e,graph,bundle,score,candidate_id,source_sha256,
          acceptance,old_edl,old_render,old_provenance,*,allow_dev=False):
    p=preflight(result,e,graph,bundle,score,candidate_id,source_sha256,allow_dev=allow_dev)
    g=deepcopy(p["story_graph"]);c=g["source_candidate"];d=c["decision_setback"]
    req=p["localization_request"];w=req["source_search_window"]
    ids=set(req["required_event_ids"])
    review=acceptance["human_review"]
    check(review["status"]=="PASS_RESEARCH_PREVIEWS" and "v0" in review["versions"]
          and bool(review.get("user_statement")) and not acceptance.get("release_authorized"),
          "historical human acceptance required")
    check(old_provenance["source_sha256"]==source_sha256 and
          old_provenance["video_id"]==acceptance["video_id"] and
          old_provenance["story_id"]==acceptance["candidate_id"],
          "historical source/acceptance identity mismatch")
    check(old_render["ok"] and old_render["story_clean_sha256"]==acceptance["versions"]["v0"]["sha256"],
          "historical rendered preview hash mismatch")
    rr=[x for x in old_edl if [x["media_in"],x["media_out"]]==w and ids<=set(x["event_ids"])]
    check(len(rr)==1,"no exact historically accepted decision segment")
    r=rr[0]
    check(r["video_id"]==acceptance["video_id"] and r.get("include_in_cut") is True
          and r.get("shot_kind")=="live" and r.get("is_replay") is False,
          "historical decision row is not an accepted live candidate")
    rendered=[x for x in old_render["raw"]["clean"]["segments"] if x["segment_id"]==r["segment_id"]]
    check(len(rendered)==1 and rendered[0]["cut"] and not rendered[0]["placeholder"]
          and [rendered[0]["media_in"],rendered[0]["media_out"]]==w,
          "historical decision row not in accepted render")
    check(all(e["atoms"][x]["window"]==w for x in ids),"decision window identity changed")
    # Reuse only the exact reviewed physical interval, not the previous story
    # plan, prior reference, optional pursuit clips, or model decisions.
    # Include same-window source action context with native IDs.
    for x in d["co_window_event_ids"]:
        a=e["atoms"][x]
        if a["type"] in {"Corner_kick","Defensive_action","Pass","Free_kick","Assist","Shot","Save"}:
            check(a["window"]==w,"co-window evidence changed")
            ids.add(x)
    n=next(x for x in g["nodes"] if x["kind"]=="adjudication_setback")
    n.update(node_type="anchor",localization_status="historical_reviewed_window_reuse",
             event_ids=sorted(ids,key=lambda x:(e["atoms"][x]["t"],x)),media_windows=[w],
             cancelled_goal_context_ids=[d["cancelled_goal_event_id"]],
             decision_event_ids=deepcopy(d["decision_event_ids"]),
             score_increment=False,first_live_verified=False)
    # Keep the visual review task unresolved. Only the preview blocker is
    # lifted; no exact first-live boundary or refereeing correctness is claimed.
    reuse={"basis":"exact_historical_human_accepted_render_window",
           "historical_story_id":acceptance["candidate_id"],"historical_video_id":acceptance["video_id"],
           "historical_v0_sha256":old_render["story_clean_sha256"],"source_video_sha256":source_sha256,
           "historical_segment_id":r["segment_id"],"media_window":deepcopy(w),
           "human_review_status":review["status"],"first_live_verified":False,
           "research_preview_only":True,"release_authorized":False}
    n["historical_review_reuse"]=deepcopy(reuse)
    g["diagnostics"]=[x for x in g["diagnostics"] if not
                      (x.get("kind")=="missing_required_action" and x.get("node_id")==n["node_id"])]
    g["diagnostics"].append({"kind":"historical_review_window_reused_not_first_live_verified","node_id":n["node_id"]})
    # Attach only local same-window goal-action context. Do not copy a prior EDL.
    for q in g["nodes"]:
        if q["kind"] not in {"prior_score_context","effective_score_outcome"}:continue
        eid=q["goal_event_id"];aw=e["atoms"][eid]["window"]
        support=[x for x,a in e["atoms"].items() if a["window"]==aw and a["broadcast_phase"]=="LIVE"
                 and a["type"] in {"Shot","Save","Pass","Assist","Defensive_action","Win_an_aerial_duel","Dribble_past"}]
        q["event_ids"]=sorted(set([eid]+support),key=lambda x:(e["atoms"][x]["t"],x))
        check([z["window"] for z in windows_for(e,q["event_ids"])]==[aw],"goal context extends footage")
    # Keep source_candidate nodes consistent with the compiled graph.
    g["source_candidate"]["nodes"]=[{k:deepcopy(v) for k,v in q.items()
        if k not in {"material_ids","node_type","required","source_node_id"}} for q in g["nodes"]]
    g.update(composition_policy=POLICY,draft_policy="adjudication_anchor_first",
             historical_review_reuse=reuse,render_authorized=True,adapter_authorized=True,
             agent_seed={"file":"initial_edl.json","status":"anchor_preview","first_live_verified":False,
                         "release_authorized":False},legacy_seed={"status":"not_applicable"})
    tasks={t["task_id"]:deepcopy(t) for t in bundle["observation_tasks"]}
    tasks[p["observation_task"]["task_id"]]=p["observation_task"]
    out=materialize(g,e,tasks);out["legacy_seed"]=g["legacy_seed"]
    check(out["story_diagnostics"]["structurally_complete"],"missing required adjudication material")
    for row in out["initial_edl"]:
        rw=[row["media_in"],row["media_out"]]
        check(not any(a["broadcast_phase"]!="LIVE" and a["window"][0]<rw[1] and a["window"][1]>rw[0]
                      for a in e["atoms"].values()),"known nonlive overlap")
        if n["node_id"] in row["story_node_ids"]:
            check(rw==w,"reviewed decision material extended")
            row["historical_review_reuse"]=deepcopy(reuse)
    out["selection_report"]={"candidate_id":candidate_id,"status":"ANCHOR_PREVIEW_READY",
        "historical_review_reuse":reuse,"decision_event_ids":n["event_ids"],
        "valid_goal_ids":[q["goal_event_id"] for q in g["nodes"] if q.get("goal_event_id")],
        "n_segments":len(out["initial_edl"]),"duration_sec":out["story_diagnostics"]["duration_sec"],
        "http_calls":0,"reference_used":False,"first_live_verified":False,"release_authorized":False}
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("result","evidence","graph","episodes","score","source-mp4","acceptance","old-edl","old-render","old-provenance","out-dir"):
        p.add_argument("--"+k,required=True,type=Path)
    p.add_argument("--candidate-id",required=True)
    p.add_argument("--expected-source-sha256",required=True)
    p.add_argument("--allow-dev",action="store_true")
    a=p.parse_args();d=read(a.result)
    paths=(a.evidence,a.graph,a.episodes,a.score)
    for x in paths:
        expected=[v for k,v in d["input_sha256"].items() if Path(k).name==x.name]
        check(len(expected)==1 and _sha(x)==expected[0],"frozen input hash mismatch "+str(x))
    check(_sha(a.source_mp4)==a.expected_source_sha256,"source video hash mismatch")
    check(_sha(a.old_edl)==read(a.old_provenance)["edl_sha256"],"historical EDL hash mismatch")
    out=build(d,*(read(x) for x in paths),a.candidate_id,a.expected_source_sha256,
              *(read(x) for x in (a.acceptance,a.old_edl,a.old_render,a.old_provenance)),allow_dev=a.allow_dev)
    out["selection_report"]["input_sha256"]={str(x):_sha(x) for x in
        (a.result,*paths,a.acceptance,a.old_edl,a.old_render,a.old_provenance)}
    a.out_dir.mkdir(parents=True,exist_ok=False)
    for k in ("story_graph","materials","initial_edl","context_pool","observation_tasks","story_diagnostics","selection_report"):
        write(a.out_dir/(k+".json"),out[k])
    write(a.out_dir/"legacy_seed_metadata.json",out["legacy_seed"])

if __name__=="__main__":main()
