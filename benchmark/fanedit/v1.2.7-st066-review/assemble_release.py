#!/usr/bin/env python3
"""ST-066-only source-grounded reference repair. No prediction or EDL read."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import zipfile

ROOT=Path(__file__).resolve().parent
sys.dont_write_bytecode=True
spec=importlib.util.spec_from_file_location("acefh",ROOT.parent/"v1.2.5-acefh-review"/"assemble_release.py")
prev=importlib.util.module_from_spec(spec);spec.loader.exec_module(prev)
e=prev.e
PARENT="3943b638c706d15554b7632e1629b9c9c5da6566993036faccccac475e4c91ba"
VERSION="1.2.7-st066-review"
TARGET="FH-34B9C8A4"
STORY="ST-066-34B9C8A4"
VIDEO="FH-34B9C8A4-Vdb63a4c31513"
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def revise(root):
    e.verify_checksums(root)
    patch=e.load(ROOT/"ST066_annotation_repair.json")
    old,new=patch["before_story"],patch["after_story"]
    e.require(patch["parent_archive_sha256"]==PARENT and old["story_id"]==new["story_id"]==STORY
              and old["match_id"]==new["match_id"]==TARGET and old["subtype"]==new["subtype"]=="一方连续威胁"
              and not new["first_live_verified"] and not new["is_benchmark_gold"],"patch identity/status")
    hashes={p.relative_to(root).as_posix():sha(p) for p in root.rglob("*") if p.is_file()}
    atoms=e.readl(root/"atomic_events.jsonl");stories=e.readl(root/"story_chains.jsonl");matches=e.readl(root/"matches.jsonl")
    e.require(len(atoms)==24626 and len(stories)==172 and len(matches)==84 and
              sum(len(s["segments"]) for s in stories)==1529 and len(e.readl(root/"videos.jsonl"))==105 and
              len(e.readl(root/"event_inputs.jsonl"))==105 and len(e.readl(root/"causal_chains.jsonl"))==674,"parent counts")
    e.require(next(m for m in matches if m["match_id"]==TARGET)["development_exposure"]=="known_development","development exposure")
    by={a["event_id"]:a for a in atoms}
    e.require(len(by)==len(atoms),"duplicate atom IDs")
    expected={x["event_id"]:x for x in patch["supporting_atoms"]}
    for eid,w in expected.items():
        a=by[eid]
        e.require(a["match_id"]==TARGET and a["video_id"]==VIDEO and prev.live(a)
                  and all(a[k]==w[k] for k in ("event_id","source_event_id","source_bz_id","type","start_sec","end_sec",
                                                "event_time_sec","description","broadcast_context"))
                  and a["scores"]["score_recognition"]==w["score_observed"],"native source differs: "+eid)
    used=set()
    nonlive=[a for a in atoms if a["video_id"]==VIDEO and not prev.live(a)]
    for i,s in enumerate(new["segments"],1):
        w=(s["start_sec"],s["end_sec"])
        e.require(s["order"]==i and s["video_id"]==VIDEO and w[0]<w[1] and
                  (i==1 or new["segments"][i-2]["end_sec"]<=w[0]),"segment chronology")
        e.require(s["event_ids"] and not used.intersection(s["event_ids"]),"duplicate/missing event")
        for eid in s["event_ids"]:
            e.require(eid in expected and (by[eid]["start_sec"],by[eid]["end_sec"])==w,"unbound source window")
        e.require(any(by[eid]["source_event_id"]==s["source_id"] for eid in s["event_ids"]),"primary source membership")
        e.require(not any(a["start_sec"]<w[1] and a["end_sec"]>w[0] for a in nonlive),"known nonlive overlap")
        used.update(s["event_ids"])
    e.require(used==set(expected),"source witness coverage")
    e.require(len(new["segments"])==16 and len(old["segments"])==12,"repair count")
    saved=e.TARGET
    try:
        e.TARGET=TARGET
        e.require(e.replace_rows(root/"story_chains.jsonl","story_id",[old],[new])==1,"replace exactly one story")
    finally:e.TARGET=saved
    after=e.readl(root/"story_chains.jsonl")
    e.require({s["story_id"]:s for s in after}=={s["story_id"]:(new if s["story_id"]==STORY else s) for s in stories},"non-target story drift")
    e.require(sum(len(s["segments"]) for s in after)==1533,"new segment count")
    ndev=sum(m["development_exposure"]=="known_development" for m in matches)
    e.require(ndev==10,"development count")
    reg=prev.regression(root,ndev)
    m=e.load(root/"manifest.json")
    counts={**m["counts"],"story_segments":1533}
    report={"schema":"fanedit_v127_st066_acceptance_v1","parent_zip_sha256":PARENT,"changed_story_ids":[STORY],
        "changed_atom_ids":[],"changed_public_event_ids":[],"changed_match_ids":[],"changed_causal_ids":[],
        "old_segments":12,"new_segments":16,"removed_segments":patch["removed_segments"],
        "added_source_ids":patch["added_source_ids"],"counts":counts,
        "old_duration_sec":sum(s["end_sec"]-s["start_sec"] for s in old["segments"]),
        "new_duration_sec":sum(s["end_sec"]-s["start_sec"] for s in new["segments"]),
        "source_witnesses":len(used),"known_nonlive_overlaps_in_retained_atom_inventory":0,
        "known_delivery_nonlive_overlap_count":patch["known_delivery_nonlive_overlap_count"],
        "eval_v2_status":"PASS","eval_v2_regression_cases":12,"full_video_verified":False,
        "first_live_verified":False,"annotation_gold_verified":False,"http_calls":0,
        "immutable_core_sha256":{k:hashes[k] for k in ("atomic_events.jsonl","event_inputs.jsonl","causal_chains.jsonl",
         "matches.jsonl","videos.jsonl","taxonomy.json","eval_v2/evaluate.py")}}
    m.update(version=VERSION,status="V1_2_7_ST066_REVIEW_CANDIDATE",counts=counts,
             st066_reference_review=report,formal_eval_eligible=False,full_video_verified=False,
             formal_eval_scope="ST-066 reference-only post-development review; public inputs unchanged. Rescore frozen predictions separately from prior release; no new inference required. Event-ID cross-version mapping requires separate audit. 74-match optional subset is not certified held-out.",
             notes=list(m.get("notes",[]))+["ST-066: 12 to 16 segments; two-phase French attack narrative, with actual counterthreat/half-time boundary, native attack-response evidence and corrected ending. No visual certification."])
    e.dump(root/"manifest.json",m);e.dump(root/"summary.json",m)
    val=e.load(root/"validation.json");val.update(version=VERSION,counts={**val["counts"],**counts},
        st066_reference_review=report,formal_eval_eligible=False,full_video_verified=False)
    e.dump(root/"validation.json",val)
    old_readme=(root/"README.md").read_text(encoding="utf-8")
    (root/"README.md").write_text("# FanEdit v1.2.7 ST-066 review candidate\n\n84 matches / 105 video sources / 24,626 atoms / 674 causal chains / 172 stories / 1,533 segments / 16 story subtypes. Only ST-066 is revised. Public input, atom, short-chain, taxonomy, match and video bytes unchanged. All changes are source-annotation-grounded, not independently video verified. See review/ST066_annotation_repair.json. Prior documents below are historical.\n\n"+old_readme,encoding="utf-8")
    with (root/"TEST_LOG.txt").open("a",encoding="utf-8") as f:f.write("\nV1.2.7 ST-066-only reference repair; frozen evaluator 12 checks PASS; HTTP=0; visual review pending.\n")
    allowed={"story_chains.jsonl","manifest.json","summary.json","validation.json","README.md","TEST_LOG.txt","SHA256SUMS"}
    for k,h in hashes.items():
        if k not in allowed:e.require(sha(root/k)==h,"immutable file drift: "+k)
    report["all_pass"]=True
    e.dump(root/"review"/"ST066_annotation_repair.json",patch)
    e.dump(root/"review"/"ST066_repair_validation.json",report)
    e.dump(root/"review"/"eval_v2_v127_regression.json",reg)
    files=sorted(p for p in root.rglob("*") if p.is_file() and p.name!="SHA256SUMS")
    (root/"SHA256SUMS").write_text("".join(f"{sha(p)}  {p.relative_to(root).as_posix()}\n" for p in files),encoding="utf-8")
    e.verify_checksums(root)
    print(json.dumps(report,ensure_ascii=False,indent=2))
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--parent-zip",required=True,type=Path)
    p.add_argument("--out",type=Path,default=ROOT/"FanEdit_Benchmark84_v1.2.7-ST066-review.zip")
    a=p.parse_args();out=a.out.resolve()
    e.require(not out.exists() and sha(a.parent_zip)==PARENT,"wrong parent ZIP or output exists")
    with tempfile.TemporaryDirectory() as d:
        root=Path(d)/"data"
        with zipfile.ZipFile(a.parent_zip) as z:
            e.require(z.testzip() is None and all(not Path(n).is_absolute() and ".." not in Path(n).parts for n in z.namelist()),"invalid archive")
            z.extractall(root)
        revise(root);out.parent.mkdir(parents=True,exist_ok=True);tmp=out.with_suffix(".zip.tmp")
        e.require(not tmp.exists(),"temporary output exists")
        try:
            with zipfile.ZipFile(tmp,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
                for f in sorted(root.rglob("*")):
                    if f.is_file():
                        info=zipfile.ZipInfo(f.relative_to(root).as_posix(),(2026,12,4,0,0,0))
                        info.compress_type=zipfile.ZIP_DEFLATED;info.external_attr=0o100644<<16
                        z.writestr(info,f.read_bytes(),compresslevel=9)
            with zipfile.ZipFile(tmp) as z:e.require(z.testzip() is None,"output CRC")
            tmp.replace(out)
        finally:
            if tmp.exists():tmp.unlink()
    print("Verified build:",out,"SHA256:",sha(out))
if __name__=="__main__":main()
