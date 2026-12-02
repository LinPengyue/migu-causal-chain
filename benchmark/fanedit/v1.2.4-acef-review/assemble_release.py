#!/usr/bin/env python3
"""Cumulative A/C/E/F reference review. No model outputs or API calls."""
import argparse
from copy import deepcopy
import importlib.util
import math
from pathlib import Path
import sys
import tempfile
import zipfile

ROOT=Path(__file__).resolve().parent
sys.dont_write_bytecode=True
spec=importlib.util.spec_from_file_location("cef_review",ROOT.parent/"v1.2.3-cef-review"/"assemble_release.py")
cef=importlib.util.module_from_spec(spec)
spec.loader.exec_module(cef)
e=cef.e
TARGET="FH-E57877ED"
STORY="ST-080-E57877ED"
VIDEO="FH-E57877ED-Ve7cf822b12da"
VERSION="1.2.4-acef-review"

def repair(root):
    cef.repair(root)
    e.verify_checksums(root)
    p=e.load(ROOT/"A_annotation_repair.json")
    e.require(p["parent_archive_sha256"]==e.PARENT_SHA and p["match_id"]==TARGET and p["video_id"]==VIDEO and p["story_id"]==STORY,"wrong patch provenance")
    stories=e.readl(root/"story_chains.jsonl")
    matches=e.readl(root/"matches.jsonl")
    e.require(len(stories)==172 and sum(len(s["segments"]) for s in stories)==1522,"CEF parent count")
    a=[x for x in matches if x["match_id"]==TARGET]
    e.require(len(a)==1 and a[0]["development_exposure"]=="known_development","A development exposure mismatch")
    e.require(sum(m["development_exposure"]=="known_development" for m in matches)==8,"exposure count")
    immutable=("atomic_events.jsonl","event_inputs.jsonl","causal_chains.jsonl","matches.jsonl","videos.jsonl","taxonomy.json","eval_v2/evaluate.py")
    hashes={k:e.sha256((root/k).read_bytes()) for k in immutable}
    events=e.readl(root/"atomic_events.jsonl")
    by={a["event_id"]:a for a in events}
    def atom(sid):
        a=by[VIDEO+":E:"+sid]
        e.require(a["match_id"]==TARGET and a["video_id"]==VIDEO and a["source_event_id"]==sid,"source identity mismatch")
        return a
    old=next(x for x in stories if x["story_id"]==STORY)
    e.require(old["match_id"]==TARGET and old["subtype"]=="末段制胜" and len(old["segments"])==7,"wrong parent story")
    e.require([s["source_id"] for s in old["segments"]]==p["before_source_ids"] and
              [[s["start_sec"],s["end_sec"]] for s in old["segments"]]==p["before_windows"],"parent window mismatch")
    for w in p["score_witnesses"]:
        a=atom(w["source_id"])
        e.require(a["event_time_sec"]==w["time"] and a["scores"]["score_recognition"]==w["score"] and
                  a["broadcast_context"]["broadcast_phase"]=="LIVE","score witness mismatch")
    new=deepcopy(old)
    new["story_title"]="阿联酋扳平后攻防拉锯，18号末段破门并守住胜局"
    new["story_summary"]="阿联酋16号头球扳平，随后本方射门被扑、门将化解阿曼快攻；双方继续争夺球权。阿联酋18号末段接球破门，阿曼反扑未果，阿联酋2:1结束比赛。"
    new["story_outcome"]="末段打破1:1僵局并以2:1取胜"
    segs=deepcopy(old["segments"])
    for d in p["enrich"]:
        s=next(x for x in segs if x["source_id"]==d["source_id"])
        s["event_ids"]=[atom(i)["event_id"] for i in d["event_ids"]]
        for k in ("narrative_role","narrative_function","description"):
            if k in d:s[k]=d[k]
    for d in p["additions"]:
        primary=atom(d["source_id"])
        e.require([primary["start_sec"],primary["end_sec"]]==d["window"] and
                  primary["scores"]["score_recognition"]==d["score_observed"],"new source window or score mismatch")
        s=deepcopy(old["segments"][0])
        s.update(source_id=d["source_id"],start_sec=d["window"][0],end_sec=d["window"][1],
                 event_ids=[atom(i)["event_id"] for i in d["event_ids"]])
        for k in ("narrative_role","narrative_function","description","importance","score_observed"):
            s[k]=d[k]
        segs.append(s)
    segs.sort(key=lambda s:s["start_sec"])
    for i,s in enumerate(segs,1):
        s.update(segment_id=f"seg_{i:03d}",order=i)
        if i==1:s.pop("relation_to_previous",None)
        else:s["relation_to_previous"]="later_narrative_development"
    new["segments"]=segs
    e.require(len(segs)==9 and math.isclose(sum(s["end_sec"]-s["start_sec"] for s in segs),117.60,abs_tol=1e-6),"A segment count/duration mismatch")
    patch={**p,"before_stories":[old],"after_stories":[new],
           "supporting_atoms":[by[i] for i in sorted({i for s in segs for i in s["event_ids"]})]}
    saved=e.TARGET
    try:
        e.TARGET=TARGET
        checks=e.source_checks(root,patch)
        e.require(checks["e_atoms"]==663,"A source inventory mismatch")
        checks["a_atoms"]=checks.pop("e_atoms")
        e.require(e.replace_rows(root/"story_chains.jsonl","story_id",[old],[new])==1,"A replacement")
    finally:e.TARGET=saved
    after=e.readl(root/"story_chains.jsonl")
    e.require(cef.changed(stories,after,"story_id")=={STORY},"non-A story drift")
    e.require(sum(len(s["segments"]) for s in after)==1524,"cumulative segment count")
    e.require(all(e.sha256((root/k).read_bytes())==v for k,v in hashes.items()),"immutable source/input/evaluator drift")
    r=cef.regress(root)
    e.dump(root/"review"/"A_late_winner_annotation_repair.json",patch)
    e.dump(root/"review"/"eval_v2_v124_acef_review_regression.json",r)
    checks.update(changed_story_ids=[STORY],immutable_files_sha256=hashes,eval_v2_status="PASS",eval_v2_regression_cases=12,full_video_verified=False)
    e.dump(root/"review"/"A_late_winner_repair_validation.json",checks)
    m=e.load(root/"manifest.json")
    counts={**m["counts"],"story_segments":1524}
    m.update(version=VERSION,status="V1_2_4_ACEF_REVIEW_CANDIDATE",counts=counts,
             formal_eval_eligible=False,annotation_gold_verified=False,full_video_verified=False,
             a_late_winner_reference_review=checks,
             notes=list(m.get("notes",[]))+["A ST-080: 7 to 9 segments, independent source-annotated equalizer and winner attack added; original seven windows preserved, same-window event membership enriched. A reference-only correction, no public input changes beyond inherited C."])
    e.dump(root/"manifest.json",m);e.dump(root/"summary.json",m)
    v=e.load(root/"validation.json")
    v.update(counts={**v["counts"],"story_segments":1524},a_late_winner_reference_review=checks,formal_eval_eligible=False,full_video_verified=False)
    e.dump(root/"validation.json",v)
    prior=(root/"README.md").read_text(encoding="utf-8")
    (root/"README.md").write_text("# FanEdit Benchmark84 v1.2.4-ACEF-review\n\nA reference-only Late Winner correction: 84 matches, 105 videos, 24,626 atoms, 674 causal chains, 172 stories, 1,524 story segments. Eight known development matches; optional 76-match subset. Inherited C-only public input correction; no new public input changes. Not gold or full-video certified.\n\n"+prior,encoding="utf-8")
    with (root/"TEST_LOG.txt").open("a",encoding="utf-8") as f:f.write("\nACEF: A ST-080 reference-only revision; exact native windows; immutable inputs; 12 evaluator regressions PASS; HTTP=0.\n")
    paths=sorted(p for p in root.rglob("*") if p.is_file() and p.name!="SHA256SUMS")
    (root/"SHA256SUMS").write_text("".join(f"{e.sha256(p.read_bytes())}  {p.relative_to(root).as_posix()}\n" for p in paths),encoding="utf-8")
    e.verify_checksums(root)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--parent-zip",type=Path)
    p.add_argument("--out",type=Path,default=ROOT/"FanEdit_Benchmark84_v1.2.4-ACEF-review.zip")
    a=p.parse_args();out=a.out.resolve()
    e.require(not out.exists(),"refuse overwrite")
    with tempfile.TemporaryDirectory() as d:
        root=Path(d)/"data";parent=Path(d)/"parent.zip"
        parent.write_bytes(e.parent_bytes(a.parent_zip))
        with zipfile.ZipFile(parent) as z:
            e.require(z.testzip() is None,"parent CRC")
            e.require(all(not Path(n).is_absolute() and ".." not in Path(n).parts for n in z.namelist()),"unsafe path")
            z.extractall(root)
        repair(root)
        out.parent.mkdir(parents=True,exist_ok=True);tmp=out.with_suffix(out.suffix+".tmp")
        e.require(not tmp.exists(),"temporary output exists")
        try:
            with zipfile.ZipFile(tmp,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
                for f in sorted(root.rglob("*")):
                    if f.is_file():
                        info=zipfile.ZipInfo(f.relative_to(root).as_posix(),(2026,12,2,0,0,0))
                        info.compress_type=zipfile.ZIP_DEFLATED;info.external_attr=0o100644<<16
                        z.writestr(info,f.read_bytes(),compresslevel=9)
            with zipfile.ZipFile(tmp) as z:e.require(z.testzip() is None,"output CRC")
            tmp.replace(out)
        finally:
            if tmp.exists():tmp.unlink()
    print("Verified build:",out,"SHA256:",e.sha256(out.read_bytes()))

if __name__=="__main__":main()
