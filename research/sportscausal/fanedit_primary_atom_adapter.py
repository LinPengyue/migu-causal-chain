"""Primary FanEdit atom-only input adapter; isolated from delivery and DEV.
Use public atom JSONL plus explicit verified source metadata, not story references.
Preserve native source IDs with a bijective FanEdit identity ledger.
No enrichment, reference chains, model calls or video rendering.
"""
import argparse
from collections import Counter
from copy import deepcopy
import json
from pathlib import Path
from template_graph import check, identifier, number, event_window, read, write
from run_fresh_v3r_general import (sha256, probe_video, load_upstream,
    validate_native, score_mapping, make_score_doc, DELIVERY, ROOT, git)
from evidence_representation import build_evidence
from episode_semantics import normalize_for_episodes
import r2a4_patterns
from sustained_threat_discovery import discover
from sustained_threat_phase_composition import compose

PUBLIC_TIER="FANEDIT_V1_2_ATOMIC_INPUT"
REQUIRED={"event_id","match_id","video_id","type","start_sec","end_sec",
          "event_time_sec","attributes","scores","description","broadcast_context",
          "source_event_id","source_bz_id"}
OPTIONAL={"type_zh","is_model_target","annotation_quality"}
META={"match_id","video_id","teams","score_side_mapping","score_mapping_provenance",
      "source_video_sha256","source_identity_provenance"}

def convert(atoms,meta,duration,video_name):
    check(isinstance(meta,dict) and set(meta)==META,"explicit atom-only source metadata required")
    check(all(identifier(meta[k]) for k in ("match_id","video_id","score_mapping_provenance",
          "source_identity_provenance")),"missing source identity provenance")
    check(isinstance(atoms,list) and atoms,"nonempty atomic input required")
    check(number(duration) and duration>0,"invalid source duration")
    mapping,_=score_mapping({"score_side_mapping":meta["score_side_mapping"]})
    ids={}; seen=set()
    for a in atoms:
        check(isinstance(a,dict) and REQUIRED<=set(a)<=REQUIRED|OPTIONAL,
              "unsupported atom fields or non-atomic input")
        check(a["match_id"]==meta["match_id"] and a["video_id"]==meta["video_id"],
              "atom source identity mismatch")
        eid,fe=a["source_event_id"],a["event_id"]
        check(identifier(eid) and identifier(fe) and eid not in seen and fe not in ids,
              "duplicate/missing source identity")
        check(fe==meta["video_id"]+":E:"+eid,"FanEdit identity convention mismatch")
        ids[fe]=eid;seen.add(eid)
    rows=[];ledger={}
    for a in atoms:
        eid=a["source_event_id"];fe=a["event_id"]
        lo,t,hi=a["start_sec"],a["event_time_sec"],a["end_sec"]
        check(all(number(x) for x in (lo,t,hi)) and 0<=lo<=t<hi<=duration,
              "invalid source atom window "+fe)
        vc=deepcopy(a["broadcast_context"])
        check(isinstance(vc,dict) and {"broadcast_phase","is_replay","is_slow_motion","replay_of_event_id"}<=set(vc)
              and identifier(vc["broadcast_phase"])
              and type(vc["is_replay"]) is bool and type(vc["is_slow_motion"]) is bool,
              "incomplete broadcast metadata")
        check(vc["broadcast_phase"] in {"LIVE","REPLAY","SLOW_MOTION","SLOWMO"},
              "unsupported broadcast phase; inspect source")
        if vc["replay_of_event_id"] is not None:
            target=vc["replay_of_event_id"]
            check(target in ids,"unresolved replay source identity")
            vc["replay_of_event_id"]=ids[target]
        check(identifier(a["type"]) and isinstance(a["attributes"],dict)
              and isinstance(a["scores"],dict) and isinstance(a["description"],str),
              "invalid atomic attributes")
        row={"event_id":eid,"event_type":a["type"],"event_type_zh":a.get("type_zh"),
             "event_type_id":"soccer_"+a["type"].lower(),"comment_label":a["type"],
             "bz_id":a["source_bz_id"],"media_time":{"event_time_sec":t,
             "start_time_sec":lo,"end_time_sec":hi},"attributes":deepcopy(a["attributes"]),
             "scores":deepcopy(a["scores"]),"notes":a["description"],"video_context":vc}
        for k in ("is_model_target","annotation_quality"):
            if k in a:row[k]=deepcopy(a[k])
        check(event_window(row,duration)==([lo,hi],t,"annotated_media_window"),
              "native conversion changed source window")
        rows.append(row)
        ledger[eid]={"fanedit_event_id":fe,"source_bz_id":a["source_bz_id"],
                     "source_atom":deepcopy(a)}
    rows.sort(key=lambda a:(a["media_time"]["event_time_sec"],a["event_id"]))
    doc={"schema_version":"1.0","match_id":meta["match_id"],"teams":deepcopy(meta["teams"]),
         "score_side_mapping":mapping,"video":{"file_name":video_name,"duration_sec":duration},
         "events":rows}
    validate_native(doc)
    report={"schema":"fanedit_primary_atom_adapter_v1","public_input_tier":PUBLIC_TIER,
        "input_mode":"INDEPENDENT_ATOMIC_ANNOTATED","source_independent_atoms":True,
        "independent_atomic_annotations_used":True,"eligible_for_raw_only_evaluation":False,
        "source_causal_atoms_only":False,"n_raw_events":len(rows),"n_injected":0,
        "phase_counts":dict(Counter(a["video_context"]["broadcast_phase"] for a in rows)),
        "n_known_nonlive":sum(a["video_context"]["broadcast_phase"]!="LIVE"
             or a["video_context"]["is_replay"] or a["video_context"]["is_slow_motion"] for a in rows),
        "source_metadata":deepcopy(meta),"derived_fields":["event_type_id","comment_label"],
        "derived_field_note":"Native compatibility convention; original label not present in public atoms.",
        "reference_used":False,"delivery_events_used":False,"dev_atoms_used":False,
        "first_live_verified":False,"release_authorized":False,"http_calls":0}
    return doc,ledger,report

def read_atoms(path,meta):
    rows=[json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]
    check(all(isinstance(a,dict) and REQUIRED<=set(a)<=REQUIRED|OPTIONAL for a in rows),
          "expected public atomic_events JSONL only")
    return [a for a in rows if a["video_id"]==meta["video_id"]]

def run(args):
    meta=read(args.metadata)
    check(set(meta)==META,"metadata must contain only allowed fields")
    video=Path(args.source_mp4).resolve(strict=True)
    check(sha256(video)==meta["source_video_sha256"],"source video hash mismatch")
    duration,media=probe_video(video)
    atoms=read_atoms(args.atoms,meta)
    doc,ledger,report=convert(atoms,meta,duration,video.name)
    out=Path(args.out_dir);out.mkdir(parents=True,exist_ok=False)
    events=out/"match_native.json"
    write(events,doc);write(out/"identity_ledger.json",ledger)
    report.update({"source_atoms_sha256":sha256(args.atoms),"metadata_sha256":sha256(args.metadata),
                   "converted_events_sha256":sha256(events),"git_head":git("rev-parse","HEAD"),
                   "status":"CONVERTED"})
    write(out/"input_provenance.json",report);write(out/"ffprobe.json",media)
    if args.convert_only:return
    try:
        closed,_,scores=load_upstream()
        stripdir=out/"02_strip831";stripdir.mkdir()
        strip=closed._run_strip(events,match_id=meta["video_id"],algo_root=DELIVERY,out_dir=stripdir)
        check(strip.get("use_llm") is False and strip.get("profile")=="production","rule-only strip required")
        adapt=out/"03_v1_adapt";adapt.mkdir()
        predicted=closed._adapt_v1(strip=strip,enriched_events=events,match_id=meta["video_id"],
            video_name=video.name,out_path=adapt/"predicted_causal.json",strip_path=stripdir/"strip_A_original.json",
            recovery_out_path=adapt/"goal_recovery.json")
        check(predicted.get("v3_adapter",{}).get("human_causal_structure_used") is False,
              "unexpected reference chain usage")
        e=build_evidence(doc,predicted,report,video_id=meta["video_id"],duration_sec=duration)
        check(e["input_tier"]=="INDEPENDENT_ATOMIC_ANNOTATED","incorrect primary atom input tier")
        score=make_score_doc(doc,meta["video_id"],doc["score_side_mapping"],
                             meta["score_mapping_provenance"],scores.build_score_path)
        score["source"]="11.20 score_path on converted FanEdit atoms only"
        write(out/"evidence.json",e);write(out/"score_path.json",score)
        semantics=normalize_for_episodes(e);write(out/"normalized_semantics.json",semantics)
        a4=out/"06_r2a4"  # r2a4_patterns.run owns directory creation
        templates=[read(ROOT/"patterns"/(tid+".json")) for tid in ("keeper_rescue","alternating_threats")]
        r2a4_patterns.run(e,semantics,score,templates,a4)
        graph,bundle=read(a4/"relation_graph.json"),read(a4/"causal_episodes.json")
        d=discover(e,graph,bundle,score);c=compose(d,score)
        # Native R3 CLI verifies exactly these frozen source files.
        paths=(out/"evidence.json",a4/"relation_graph.json",
               a4/"causal_episodes.json",out/"score_path.json")
        d["input_sha256"]={str(p.resolve()):sha256(p) for p in paths}
        write(out/"discovery.json",d);write(out/"composition.json",c)
        report.update(status="COMPLETE",n_evidence_atoms=len(e["atoms"]),
                      n_excluded_events=len(e["excluded_events"]),n_predicted_chains=len(e["chains"]),
                      discovery_status=d["status"],composition_status=c["status"])
    except Exception as exc:
        report.update(status="FAILED",error=type(exc).__name__+": "+str(exc))
        raise
    finally:
        write(out/"input_provenance.json",report)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("atoms","metadata","source-mp4","out-dir"):
        p.add_argument("--"+name,required=True,type=Path)
    p.add_argument("--convert-only",action="store_true")
    run(p.parse_args())

if __name__=="__main__":main()
