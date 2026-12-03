#!/usr/bin/env python3
"""Retire an unsupported story subtype without modifying reference content.

Exact v1.2.5 parent only. I-match development exposure is corrected because
it was used for actual method development, even though its tested subtype
is no longer in the official taxonomy. No prediction or Agent EDL is read.
"""
import argparse
from collections import Counter
from copy import deepcopy
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import zipfile

ROOT=Path(__file__).resolve().parent
sys.dont_write_bytecode=True
spec=importlib.util.spec_from_file_location("acefh",ROOT.parent/"v1.2.5-acefh-review"/"assemble_release.py")
prev=importlib.util.module_from_spec(spec)
spec.loader.exec_module(prev)
e=prev.e
PARENT="57873c6505a494b70c92ac891f7d1796cccbee42d3822f663c85ce2077da06c1"
VERSION="1.2.6-16class"
REMOVED="苦守保平"
TARGET="FH-835FE2ED"

def revise(root):
    e.verify_checksums(root)
    tax=e.load(root/"taxonomy.json")
    old_tax=deepcopy(tax)
    stories=e.readl(root/"story_chains.jsonl")
    matches=e.readl(root/"matches.jsonl")
    counts=Counter((s["category"],s["subtype"]) for s in stories)
    defined={(k,v) for k,vs in tax["story"].items() for v in vs}
    e.require(len(defined)==17 and defined-set(counts)=={("战局故事链",REMOVED)}
              and len(counts)==16,"expected exactly one unsupported story subtype")
    e.require(set(counts)<=defined,"unknown reference subtype")
    e.require(len(matches)==84 and len(stories)==172
              and sum(len(s["segments"]) for s in stories)==1529
              and len(e.readl(root/"atomic_events.jsonl"))==24626
              and len(e.readl(root/"event_inputs.jsonl"))==105
              and len(e.readl(root/"videos.jsonl"))==105
              and len(e.readl(root/"causal_chains.jsonl"))==674,"parent counts")
    # Freeze all parent files, allowing only explicit metadata, taxonomy,
    # checksum and release-document changes. All reference and public data
    # rows, including all I-match references, remain byte-identical.
    hashes={x.relative_to(root).as_posix():e.sha256(x.read_bytes())
            for x in root.rglob("*") if x.is_file()}
    tax["story"]["战局故事链"].remove(REMOVED)
    e.require({(k,v) for k,vs in tax["story"].items() for v in vs}==set(counts)
              and tax["causal"]==old_tax["causal"],"taxonomy change outside requested scope")
    e.dump(root/"taxonomy.json",tax)
    old=next(x for x in matches if x["match_id"]==TARGET)
    e.require(old["development_exposure"]=="unverified"
              and sum(x["development_exposure"]=="known_development" for x in matches)==9,
              "unexpected parent exposure state")
    new=deepcopy(old);new["development_exposure"]="known_development"
    saved=e.TARGET
    try:
        e.TARGET=TARGET
        e.require(e.replace_rows(root/"matches.jsonl","match_id",[old],[new])==1,"exposure replacement")
    finally:e.TARGET=saved
    after=e.readl(root/"matches.jsonl")
    e.require({x["match_id"]:x for x in after}=={x["match_id"]:(new if x["match_id"]==TARGET else x) for x in matches},
              "match content drift")
    ndev=sum(x["development_exposure"]=="known_development" for x in after)
    e.require(ndev==10,"dev count")
    # Keep a derived CSV exposure column synchronized, if one exists.
    csv_changed=False
    csv_path=root/"match_inventory.csv"
    if csv_path.exists():
        import csv,io
        raw=csv_path.read_text(encoding="utf-8")
        rows=list(csv.DictReader(io.StringIO(raw)))
        if rows and "match_id" in rows[0] and "development_exposure" in rows[0]:
            e.require(sum(x["match_id"]==TARGET for x in rows)==1,"inventory row missing")
            # Preserve unchanged record bytes, using CSV quoting only for
            # the target line (inventory is a one-record-per-line export).
            lines=raw.splitlines(keepends=True)
            header=list(csv.reader([lines[0]]))[0]
            n=0
            for i,line in enumerate(lines[1:],1):
                fields=list(csv.reader([line]))[0] if line.strip() else []
                if fields and fields[header.index("match_id")]==TARGET:
                    fields[header.index("development_exposure")]="known_development"
                    f=io.StringIO();csv.writer(f,lineterminator="\n").writerow(fields)
                    lines[i]=f.getvalue();n+=1
            e.require(n==1,"inventory exposure row")
            csv_path.write_text("".join(lines),encoding="utf-8");csv_changed=True
    reg=prev.regression(root,ndev)
    m=e.load(root/"manifest.json")
    newcounts={**m["counts"],"story_subtypes_defined":16,"story_subtypes_observed":16,
               "known_development_matches":ndev,"optional_exclude_known_dev_matches":84-ndev}
    # Keep historical repair sections untouched; new top-level metadata
    # takes precedence. Update alternate current-count fields if present.
    def update_metadata(doc):
        doc.update(version=VERSION,counts={**doc.get("counts",{}),**newcounts},
            story_defined_subtypes=16,story_subtype_counts={v:counts[(k,v)] for k,v in sorted(counts)},
            story_category_counts=dict(Counter(s["category"] for s in stories)),
            formal_eval_eligible=False,full_video_verified=False)
        if "story_subtypes_defined" in doc:doc["story_subtypes_defined"]=16
        if "story_subtypes_observed" in doc:doc["story_subtypes_observed"]=16
        if isinstance(doc.get("known_development_matches"),list):
            doc["known_development_matches"]=list(dict.fromkeys(doc["known_development_matches"]+[TARGET]))
        elif "known_development_matches" in doc:doc["known_development_matches"]=ndev
        return doc
    report={"schema":"fanedit_v126_16class_acceptance_v1","parent_zip_sha256":PARENT,
        "removed_story_subtype":REMOVED,"removed_reference_stories":0,
        "historical_quarantined_reference":"ST-037-BD7F78A9",
        "historical_excluded_match":"FH-BD7F78A9",
        "historical_exclusion_reason":"no_eligible_paired_causal_chains",
        "defined_story_subtypes_before":17,"defined_story_subtypes_after":16,
        "observed_story_subtypes":16,"story_counts_by_subtype":{v:counts[(k,v)] for k,v in sorted(counts)},
        "counts":newcounts,"changed_match_metadata_ids":[TARGET],
        "development_exposure_before":old["development_exposure"],"development_exposure_after":new["development_exposure"],
        "changed_public_event_ids":[],"changed_reference_story_ids":[],"changed_causal_ids":[],
        "eval_v2_status":"PASS","eval_v2_regression_cases":12,"http_calls":0,
        "full_video_verified":False,"annotation_gold_verified":False}
    m=update_metadata(m)
    m.update(status="V1_2_6_16CLASS_REVIEW_CANDIDATE",taxonomy_revision=report,
        formal_eval_scope="16 observed story subtypes; all 84 matches unchanged; 74-match optional known-development-excluded subset is not a certified held-out split. Public event inputs and references are byte-identical to v1.2.5. Reuse valid in-scope predictions only for retrospective comparison, and update taxonomy-conditioned prompts before new formal inference.",
        notes=list(m.get("notes",[]))+["Retired unsupported 苦守保平 from active story taxonomy; no evaluated story removed. Historical quarantine preserved. FH-835FE2ED marked known_development after draw-preservation development."])
    e.dump(root/"manifest.json",m);e.dump(root/"summary.json",m)
    v=update_metadata(e.load(root/"validation.json"))
    v.update(taxonomy_revision=report,eval_v2_status="PASS",eval_v2_regression_cases=12)
    e.dump(root/"validation.json",v)
    # All prior documents remain accessible as history, not active taxonomy.
    old_readme=(root/"README.md").read_text(encoding="utf-8")
    (root/"README.md").write_text(
        "# FanEdit Benchmark84 v1.2.6-16class\n\n"
        "Current task: 16 defined and observed story subtypes in four categories. "
        "84 matches, 105 sources, 24,626 atoms, 674 causal chains, 172 stories, 1,529 story segments. "
        "The unused 苦守保平 label is retired. No positive reference is removed or added. "
        "10 known development matches; optional 74-match subset, not a certified held-out split. "
        "Use current taxonomy.json for prompts and evaluation. Prior release documentation below is historical, "
        "and any older taxonomy/exposure/count statements are superseded by the current manifest.\n\n"
        "## Historical release documentation (not current task definition)\n\n"+old_readme,encoding="utf-8")
    with (root/"TEST_LOG.txt").open("a",encoding="utf-8") as f:
        f.write("\nV1.2.6: 17→16 defined story subtypes, 16 observed unchanged; I development exposure corrected; 12 frozen evaluator regressions PASS; HTTP=0.\n")
    allowed={"taxonomy.json","matches.jsonl","manifest.json","summary.json","validation.json",
             "README.md","TEST_LOG.txt","SHA256SUMS"}
    if csv_changed:allowed.add("match_inventory.csv")
    for name,h in hashes.items():
        if name not in allowed:
            e.require((root/name).is_file() and e.sha256((root/name).read_bytes())==h,
                      "immutable file drift: "+name)
    report["immutable_core_sha256"]={n:hashes[n] for n in
        ("atomic_events.jsonl","event_inputs.jsonl","story_chains.jsonl","causal_chains.jsonl","videos.jsonl","eval_v2/evaluate.py")}
    report["all_pass"]=True
    e.dump(root/"review"/"v126_taxonomy_acceptance.json",report)
    e.dump(root/"review"/"eval_v2_v126_regression.json",reg)
    files=sorted(x for x in root.rglob("*") if x.is_file() and x.name!="SHA256SUMS")
    (root/"SHA256SUMS").write_text("".join(f"{e.sha256(x.read_bytes())}  {x.relative_to(root).as_posix()}\n" for x in files),encoding="utf-8")
    e.verify_checksums(root)
    print(json.dumps(report,ensure_ascii=False,indent=2))

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--parent-zip",required=True,type=Path)
    p.add_argument("--out",type=Path,default=ROOT/"FanEdit_Benchmark84_v1.2.6-16class.zip")
    a=p.parse_args();out=a.out.resolve()
    e.require(not out.exists(),"refuse overwrite")
    e.require(e.sha256(a.parent_zip.read_bytes())==PARENT,"not exact v1.2.5 ZIP")
    with tempfile.TemporaryDirectory() as d:
        root=Path(d)/"data"
        with zipfile.ZipFile(a.parent_zip) as z:
            e.require(z.testzip() is None,"parent CRC")
            e.require(all(not Path(n).is_absolute() and ".." not in Path(n).parts for n in z.namelist()),"unsafe ZIP path")
            z.extractall(root)
        revise(root)
        out.parent.mkdir(parents=True,exist_ok=True);tmp=out.with_suffix(".zip.tmp")
        e.require(not tmp.exists(),"temporary output exists")
        try:
            with zipfile.ZipFile(tmp,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
                for f in sorted(root.rglob("*")):
                    if f.is_file():
                        info=zipfile.ZipInfo(f.relative_to(root).as_posix(),(2026,12,3,0,0,0))
                        info.compress_type=zipfile.ZIP_DEFLATED;info.external_attr=0o100644<<16
                        z.writestr(info,f.read_bytes(),compresslevel=9)
            with zipfile.ZipFile(tmp) as z:e.require(z.testzip() is None,"output CRC")
            tmp.replace(out)
        finally:
            if tmp.exists():tmp.unlink()
    print("Verified build:",out,"SHA256:",e.sha256(out.read_bytes()))
if __name__=="__main__":main()
