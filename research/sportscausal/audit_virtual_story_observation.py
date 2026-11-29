"""Zero-HTTP observation-backend experiment, not a no-render Agent.

Reuse the native V0 observer and its ACTUAL sample requests. Map the same
story-clock requests to source PTS and use the original FrameStore. This
tests an observation primitive only; no verifier, quality or release claim.
"""
import argparse
import hashlib
import math
import sys
import time
from pathlib import Path

from template_graph import check, read, write
from r3_legacy_agent_adapter import sha
from run_r3_original_agent import frozen_input, check_overlay


def map_request(timeline, story_sec, mapper):
    check(isinstance(story_sec,(int,float)) and math.isfinite(story_sec),
          "invalid story request")
    mapped=mapper(timeline,float(story_sec))
    if not mapped or mapped.get("is_placeholder") or mapped.get("media_sec") is None:
        return {"status":"UNSUPPORTED_STORY_POSITION","story_sec":story_sec}
    s=mapped["segment"]
    t=float(mapped["media_sec"])
    if not float(s["media_in"])<=t<float(s["media_out"]):
        return {"status":"OUTSIDE_HALF_OPEN_SOURCE_WINDOW","story_sec":story_sec,
                "segment_id":mapped["segment_id"],"source_request_sec":t}
    return {"status":"MAPPED","story_sec":story_sec,"segment_id":mapped["segment_id"],
            "source_request_sec":t,"source_window":[s["media_in"],s["media_out"]],
            "distance_to_cut_seam_sec":round(min(story_sec-s["story_in"],
                  s["story_out"]-story_sec),6)}


def compare_images(a,b):
    # Thumbnail differences are diagnostics, not first-live or identity proof.
    from PIL import Image, ImageChops, ImageStat
    with Image.open(a) as x, Image.open(b) as y:
        dims=[list(x.size),list(y.size)]
        x=x.convert("RGB").resize((256,144))
        y=y.convert("RGB").resize((256,144))
        diff=ImageChops.difference(x,y)
        return {"original_dimensions":dims,
                "normalized_rgb_mae":round(sum(ImageStat.Stat(diff).mean)/3,5),
                "exact_jpeg_sha256_match":sha(a)==sha(b)}


def run(a):
    wall=time.perf_counter()
    prepared=Path(a.prepared_dir).resolve()
    plan,rows,report,evidence,events=frozen_input(a.pack,a.evidence,a.events)
    provenance=read(prepared/"input_provenance.json")
    for k,v in {"story_id":report["story_id"],"video_id":evidence["video_id"],
                "evidence_sha256":sha(a.evidence),"events_sha256":sha(a.events),
                "plan_sha256":sha(Path(a.pack)/"story_plan.json"),
                "edl_sha256":sha(Path(a.pack)/"candidate_edl.json"),
                "source_sha256":sha(a.source),"match_json_sha256":sha(a.match_json)}.items():
        check(provenance[k]==v,"prepared provenance mismatch: "+k)
    manifest=read(prepared/"render_manifest.json")
    cut=Path(manifest["story_clean"]).resolve()
    check(manifest.get("renderer")=="phase5_delivery.render_dual_delivery"
          and sha(cut)==manifest["story_clean_sha256"]
          and manifest["alignment"]["aligned"],"standard rendered V0 required")
    algo=prepared/"overlay"/"algo"
    check_overlay(algo,prepared/"overlay"/"overlay_manifest.json")
    canonical=Path(a.original_algo).resolve()
    files=["story_video_agent/frames.py","story_video_agent/media.py",
           "story_video_agent_v3/story_observe.py","story_video_agent_v3/story_timeline.py",
           "story_video_agent_v3/global_story_critic.py",
           "story_video_agent_v3/story_evidence_search.py",
           "story_video_agent_v3/story_inferred_narrative_graph.py"]
    hashes={}
    for f in files:
        check(sha(algo/f)==sha(canonical/f),"observation module mismatch: "+f)
        hashes[f]=sha(algo/f)
    sys.path.insert(0,str(algo))
    from story_video_agent.frames import FrameStore,FrameBudget,FrameBudgetExhausted
    from story_video_agent.media import probe_video
    from story_video_agent_v3.story_observe import observe_layers
    from story_video_agent_v3.story_timeline import build_story_timeline,story_time_to_media
    from story_video_agent_v3.global_story_critic import structural_diagnosis
    from story_video_agent_v3.story_evidence_search import load_match_events
    from story_video_agent_v3.story_inferred_narrative_graph import (
        build_inferred_narrative_graph,rebase_narrative_graph,graph_observation_targets)
    from story_video_agent_v3.r3_critic_adapter import scope_diagnosis
    from story_video_agent_v3.fresh_e2e_cli import validate_render_rows
    source=Path(a.source).resolve()
    out=Path(a.out_dir).resolve(); out.mkdir(parents=True,exist_ok=False)
    rows=validate_render_rows(rows)
    check(rows==read(prepared/"candidate_edl.json"),"prepared rows mismatch")
    tl=build_story_timeline(rows)
    check(not tl["placeholder_segment_count"],"placeholder rendering is not modeled")
    ev=load_match_events(match_json=Path(a.match_json),events_json=Path(a.events))
    diag=scope_diagnosis(structural_diagnosis(edl=rows,story_plan=plan,
                    initial_story_mp4=cut,source_video=source,raw_events=ev),plan,rows)
    graph=rebase_narrative_graph(build_inferred_narrative_graph(edl=rows,
                   story_plan=plan,source_sha256=provenance["source_sha256"]),None)
    issues=graph_observation_targets(graph,max_targets=2)+list(diag.get("issues") or [])
    write(out/"diagnosis_inputs.json",{"issues":issues,"timeline":tl})
    start=time.perf_counter()
    native=observe_layers(story_mp4=cut,source_mp4=source,edl=rows,
              work_dir=out/"native_observe",diagnosis_issues=issues,skip_vlm=True)
    native_wall=time.perf_counter()-start
    layers=native["layers"]
    media=probe_video(source)
    comparisons=[]; timing={}
    # Original observe_layers defaults: global max(12+2,16), paragraph max(6*4,24).
    # Each layer gets its own native FrameStore and budget.
    for name,groups,cap in (("global",[layers["global"]],16),("paragraph",layers["paragraph"],24)):
        store=FrameStore(media,out_dir=out/("source_"+name),budget=FrameBudget(max_frames=cap))
        extract_wall=0.0; compare_wall=0.0
        for group in groups:
            for fr in group.get("frames",[]):
                # FrameStore clamps near video ends. Use actual native request,
                # not the nominal story_sec label and not decoder PTS as a new sampler.
                mapped=map_request(tl,fr["requested_media_sec"],story_time_to_media)
                row={"layer":name,"native_frame":fr,"mapping":mapped,
                     "nominal_story_sec":fr.get("story_sec"),
                     "native_clamp_delta_sec":round(fr["requested_media_sec"]-fr.get("story_sec",fr["requested_media_sec"]),6),
                     "nominal_segment_changed":fr.get("segment_id")!=mapped.get("segment_id")}
                comparisons.append(row)
                if mapped["status"]!="MAPPED": continue
                t=mapped["source_request_sec"]
                t0=time.perf_counter()
                try:
                    rec=store.extract_at(t,gap_id=fr["gap_id"],tool=fr["tool"])
                except FrameBudgetExhausted as exc:
                    row["error"]=str(exc); continue
                finally:
                    extract_wall+=time.perf_counter()-t0
                row["source_frame"]=rec.to_dict()
                lo,hi=mapped["source_window"]
                pts=rec.actual_media_sec
                row["source_pts_in_window"]=None if pts is None else lo<=pts<hi
                row["source_request_preserved"]=abs(rec.requested_media_sec-t)<0.001
                row["source_pts_minus_request_sec"]=None if pts is None else round(pts-t,6)
                t0=time.perf_counter()
                row["image_comparison"]=compare_images(fr["path"],rec.path)
                compare_wall+=time.perf_counter()-t0
        store.write_manifest(out/("source_"+name+"_manifest.json"))
        timing[name]={"source_extract_wall_sec":round(extract_wall,6),
                      "image_compare_wall_sec":round(compare_wall,6),
                      "native_frame_budget":cap,"source_budget_used":store.budget.used,
                      "source_frame_requests":len(store.manifest),
                      "source_cache_hits":sum(bool(x["cached"]) for x in store.manifest)}
    write(out/"FRAME_COMPARISONS.json",comparisons)
    local_frames=sum(len(g.get("frames",[])) for g in layers["local"])
    write(out/"RUNTIME_PROFILE.json",{
        "schema":"sportscausal_virtual_observation_audit_v1",
        "story_id":report["story_id"],"source_sha256":provenance["source_sha256"],
        "standard_v0_sha256":manifest["story_clean_sha256"],"module_sha256":hashes,
        "native_observe_all_layers_wall_sec":round(native_wall,6),
        "standard_v0_render_manifest_sec":manifest["elapsed_sec"],
        "source_virtual_global_paragraph":timing,"native_local_frames":local_frames,
        "native_global_paragraph_frames":len(comparisons),
        "mapped_source_frames":sum("source_frame" in x for x in comparisons),
        "unavailable_source_pts":sum(x.get("source_frame") is not None and x.get("source_pts_in_window") is None for x in comparisons),
        "source_pts_outside_window":sum(x.get("source_pts_in_window") is False for x in comparisons),
        "nominal_segment_changed":sum(x["nominal_segment_changed"] for x in comparisons),
        "wall_sec_including_hashing_and_diagnostics":round(time.perf_counter()-wall,6),
        "scope":"V0 observation primitive only; source remap time excludes native local observation, no full Agent or V3-R time",
        "http_calls":0,"api_cost_usd":0,"rendered_new_video":False,
        "equivalence_established":False,"quality_verified":False,
        "first_live_verified":False,"release_authorized":False})


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("pack","evidence","events","match-json","source","prepared-dir","original-algo","out-dir"):
        p.add_argument("--"+k,required=True)
    run(p.parse_args())


if __name__=="__main__":
    main()
