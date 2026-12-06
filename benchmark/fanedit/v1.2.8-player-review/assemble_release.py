#!/usr/bin/env python3
"""Append exactly one provisional player story to frozen FanEdit v1.2.7.

No predictions, no new inference, no public-input edits. The user confirmed
the character arc; reference selection is post-development, not blind gold.
"""
import argparse
from copy import deepcopy
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import zipfile

ROOT=Path(__file__).resolve().parent
sys.dont_write_bytecode=True
spec=importlib.util.spec_from_file_location("v127",ROOT.parent/"v1.2.7-st066-review"/"assemble_release.py")
v127=importlib.util.module_from_spec(spec);spec.loader.exec_module(v127)
e=v127.e
PARENT="01a03035167cc88f0fcb7b3fc8eea5669ff9c54e74781836946919f4b8060c69"
VERSION="1.2.8-player-review"
TARGET="FH-5DA0F989"
VIDEO="FH-5DA0F989-V07b51a9276b3"
OLD="ST-047-5DA0F989"
NEW="ST-047B-5DA0F989"
PATCH="CRO_CAN_player10_annotation_addition.json"
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def revise(root):
    e.verify_checksums(root)
    patch=e.load(ROOT/PATCH);new=deepcopy(patch["story"])
    e.require(patch["parent_archive_sha256"]==PARENT and new["story_id"]==NEW and
              new["match_id"]==TARGET and not new["first_live_verified"] and
              not new["is_benchmark_gold"],"patch identity or status")
    hashes={p.relative_to(root).as_posix():sha(p) for p in root.rglob("*") if p.is_file()}
    atoms=e.readl(root/"atomic_events.jsonl");stories=e.readl(root/"story_chains.jsonl");matches=e.readl(root/"matches.jsonl")
    e.require(len(atoms)==24626 and len(stories)==172 and len(matches)==84 and
              sum(len(s["segments"]) for s in stories)==1533 and len(e.readl(root/"videos.jsonl"))==105 and
              len(e.readl(root/"event_inputs.jsonl"))==105 and len(e.readl(root/"causal_chains.jsonl"))==674,"parent counts")
    e.require(next(m for m in matches if m["match_id"]==TARGET)["development_exposure"]=="known_development",
              "target must be known development; do not silently change split")
    old=next(s for s in stories if s["story_id"]==OLD)
    e.require(old["match_id"]==TARGET and old["category"]==new["category"] and old["subtype"]==new["subtype"],
              "existing reference mismatch")
    e.require(NEW not in {s["story_id"] for s in stories},"new story ID collision")
    # Use original reference metadata for exactly the same source video.
    template=next(s for s in old["segments"] if s["video_id"]==VIDEO and s["source_type"]=="source_event")
    for k in ("source_archive","source_json_path","source_video_name"):
        e.require(k in template,"missing source metadata "+k)
    new["video_name"]=old["video_name"]
    by={a["event_id"]:a for a in atoms}
    expected={a["event_id"]:a for a in patch["supporting_atoms"]}
    e.require(len(by)==len(atoms) and len(expected)==8,"atom identity cardinality")
    for eid,w in expected.items():
        a=by[eid]
        e.require(a==w and a["match_id"]==TARGET and a["video_id"]==VIDEO and v127.prev.live(a),
                  "frozen native atom mismatch "+eid)
    nonlive=[a for a in atoms if a["video_id"]==VIDEO and not v127.prev.live(a)]
    used=set()
    for i,s in enumerate(new["segments"],1):
        w=(s["start_sec"],s["end_sec"])
        e.require(s["order"]==i and s["video_id"]==VIDEO and w[0]<w[1] and
                  (i==1 or new["segments"][i-2]["end_sec"]<=w[0]),"segment chronology")
        e.require(s["event_ids"] and not used.intersection(s["event_ids"]),"duplicate or missing atom")
        for eid in s["event_ids"]:
            e.require(eid in expected and (by[eid]["start_sec"],by[eid]["end_sec"])==w,"source window mismatch")
        prim=[by[eid] for eid in s["event_ids"] if by[eid]["source_event_id"]==s["source_id"]]
        e.require(len(prim)==1 and prim[0]["scores"]["score_recognition"]==s["score_observed"],"primary source mismatch")
        e.require(not any(a["start_sec"]<w[1] and a["end_sec"]>w[0] for a in nonlive),"known nonlive overlap")
        s.update({k:deepcopy(template[k]) for k in ("source_archive","source_json_path","source_video_name")})
        used.update(s["event_ids"])
    e.require(used==set(expected) and len(new["segments"])==6,"reference witness coverage")
    p=root/"story_chains.jsonl";before=p.read_bytes()
    line=(json.dumps(new,ensure_ascii=False,separators=(",",":"))+"\n").encode("utf-8")
    p.write_bytes(before+(b"" if before.endswith(b"\n") else b"\n")+line)
    after=e.readl(p)
    e.require(after==stories+[new] and p.read_bytes().startswith(before),"old reference drift")
    e.require(len(after)==173 and sum(len(s["segments"]) for s in after)==1539,"new reference counts")
    ndev=sum(m["development_exposure"]=="known_development" for m in matches)
    e.require(ndev==10,"development count")
    reg=v127.prev.regression(root,ndev)
    m=e.load(root/"manifest.json")
    counts={**m["counts"],"story_chains":173,"story_segments":1539}
    report={"schema":"fanedit_v128_player_acceptance_v1","parent_zip_sha256":PARENT,
        "added_story_ids":[NEW],"changed_existing_story_ids":[],"changed_atom_ids":[],
        "changed_public_event_ids":[],"changed_match_ids":[],"changed_causal_ids":[],
        "counts":counts,"new_segments":6,"source_witnesses":8,
        "new_duration_sec":sum(s["end_sec"]-s["start_sec"] for s in new["segments"]),
        "known_nonlive_overlaps_in_retained_atom_inventory":0,
        "user_confirmed_character_story":True,"full_video_verified":False,
        "first_live_verified":False,"annotation_gold_verified":False,
        "post_development_reference_addition":True,"http_calls":0,
        "eval_v2_status":"PASS","eval_v2_regression_cases":12,
        "immutable_core_sha256":{k:hashes[k] for k in ("atomic_events.jsonl","event_inputs.jsonl",
            "causal_chains.jsonl","matches.jsonl","videos.jsonl","taxonomy.json","eval_v2/evaluate.py")}}
    m.update(version=VERSION,status="V1_2_8_PLAYER_REVIEW_CANDIDATE",counts=counts,
        player_reference_review=report,formal_eval_eligible=False,full_video_verified=False,
        formal_eval_scope="Post-development character-reference addition; rescore frozen predictions separately. Not a blind or held-out annotation.",
        notes=list(m.get("notes",[]))+["Added Croatia #10 story, ST-047B, based on native annotations and user-confirmed story validity. All preexisting reference rows unchanged."])
    e.dump(root/"manifest.json",m);e.dump(root/"summary.json",m)
    val=e.load(root/"validation.json");val.update(version=VERSION,counts={**val["counts"],**counts},
        player_reference_review=report,formal_eval_eligible=False,full_video_verified=False)
    e.dump(root/"validation.json",val)
    old_readme=(root/"README.md").read_text(encoding="utf-8")
    (root/"README.md").write_text("# FanEdit v1.2.8 player review candidate\n\n84 matches / 105 sources / 24,626 atoms / 674 causal chains / 173 stories / 1,539 segments / 16 story subtypes. Only one new character story added. Existing reference rows and public inputs unchanged. Post-development annotation; not blind gold.\n\n"+old_readme,encoding="utf-8")
    with (root/"TEST_LOG.txt").open("a",encoding="utf-8") as f:f.write("\nV1.2.8: one provisional player reference added; frozen evaluator 12 checks PASS; HTTP=0.\n")
    allowed={"story_chains.jsonl","manifest.json","summary.json","validation.json","README.md","TEST_LOG.txt","SHA256SUMS"}
    for k,h in hashes.items():
        if k not in allowed:e.require(sha(root/k)==h,"immutable file drift "+k)
    report["all_pass"]=True
    e.dump(root/"review"/PATCH,patch)
    e.dump(root/"review"/(NEW+".json"),new)
    e.dump(root/"review"/"player_addition_validation.json",report)
    e.dump(root/"review"/"eval_v2_v128_regression.json",reg)
    files=sorted(p for p in root.rglob("*") if p.is_file() and p.name!="SHA256SUMS")
    (root/"SHA256SUMS").write_text("".join(f"{sha(p)}  {p.relative_to(root).as_posix()}\n" for p in files),encoding="utf-8")
    e.verify_checksums(root)
    return report

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--parent-zip",required=True,type=Path)
    p.add_argument("--out",type=Path,default=ROOT/"FanEdit_Benchmark84_v1.2.8-player-review.zip")
    a=p.parse_args();out=a.out.resolve()
    e.require(not out.exists() and sha(a.parent_zip)==PARENT,"wrong parent ZIP or output exists")
    with tempfile.TemporaryDirectory() as d:
        root=Path(d)/"data"
        with zipfile.ZipFile(a.parent_zip) as z:
            e.require(z.testzip() is None and all(not Path(n).is_absolute() and ".." not in Path(n).parts for n in z.namelist()),"invalid ZIP")
            z.extractall(root)
        report=revise(root);out.parent.mkdir(parents=True,exist_ok=True);tmp=out.with_suffix(".zip.tmp")
        e.require(not tmp.exists(),"temporary output exists")
        try:
            with zipfile.ZipFile(tmp,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
                for f in sorted(root.rglob("*")):
                    if f.is_file():
                        info=zipfile.ZipInfo(f.relative_to(root).as_posix(),(2026,12,6,0,0,0))
                        info.compress_type=zipfile.ZIP_DEFLATED;info.external_attr=0o100644<<16
                        z.writestr(info,f.read_bytes(),compresslevel=9)
            with zipfile.ZipFile(tmp) as z:e.require(z.testzip() is None,"output CRC")
            tmp.replace(out)
        finally:
            if tmp.exists():tmp.unlink()
    print(json.dumps(report,ensure_ascii=False,indent=2))
    print("Verified build:",out,"SHA256:",sha(out))
if __name__=="__main__":main()
