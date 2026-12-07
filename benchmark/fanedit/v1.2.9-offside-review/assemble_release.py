#!/usr/bin/env python3
"""Exact human-reviewed goal-validity repair, separate from model input generation.

First audit associated gold labels. If a reference links the corrected atom,
require an explicit reviewed disposition before releasing the archive.
No new atom, timestamp, clip, or score observation is invented.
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
spec=importlib.util.spec_from_file_location("v128",ROOT.parent/"v1.2.8-player-review"/"assemble_release.py")
prev=importlib.util.module_from_spec(spec);spec.loader.exec_module(prev)
e=prev.e
PARENT="39eb8df7869ea9902b77e8e82f1b35b97e9008f2b05df33dee2b2ac4a6eb3d22"
VERSION="1.2.9-offside-review"
TARGET="FH-13B2AD5B"
VIDEO="FH-13B2AD5B-V1f1edb514be3"
EID=VIDEO+":E:event_000222"
PATCH="IRL_ARM_000222_human_correction.json"
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def walk(x):
    if isinstance(x,dict):
        for v in x.values():yield from walk(v)
    elif isinstance(x,list):
        for v in x:yield from walk(v)
    elif isinstance(x,str):yield x

def linked(row, ids):
    return row.get("match_id")==TARGET and bool(set(walk(row))&ids)

def audit(root):
    e.verify_checksums(root)
    patch=e.load(ROOT/PATCH)
    old,new=patch["before_atom"],patch["after_atom"]
    e.require(patch["parent_zip_sha256"]==PARENT and old["event_id"]==new["event_id"]==EID
              and old["match_id"]==TARGET and old["video_id"]==VIDEO
              and {k:v for k,v in new.items() if k!="description"}=={k:v for k,v in old.items() if k!="description"},
              "incorrect patch scope")
    atoms=e.readl(root/"atomic_events.jsonl");public=e.readl(root/"event_inputs.jsonl")
    stories=e.readl(root/"story_chains.jsonl");chains=e.readl(root/"causal_chains.jsonl")
    matches=e.readl(root/"matches.jsonl")
    e.require(len(atoms)==24626 and len(public)==105 and len(stories)==173 and len(chains)==674 and len(matches)==84
              and sum(len(x["segments"]) for x in stories)==1539,"parent cardinality")
    e.require([a for a in atoms if a["event_id"]==EID]==[old],"frozen source atom mismatch")
    ps=[x for x in public if x["video_id"]==VIDEO]
    e.require(len(ps)==1 and ps[0]["match_id"]==TARGET,"public identity mismatch")
    hits=[a for a in ps[0]["events"] if a["event_id"]==EID]
    e.require(len(hits)==1 and hits[0]["description"]==old["description"],"public old description mismatch")
    # Identify both fully qualified and source-native IDs, including indirect
    # story references through a linked short causal chain. Do not read this
    # inventory as part of the Story Agent input pipeline.
    ids={EID,old["source_event_id"],old["source_bz_id"]}
    cr=[x for x in chains if linked(x,ids)]
    chain_ids={x[k] for x in cr for k in ("chain_id","causal_chain_id","source_chain_id") if isinstance(x.get(k),str)}
    sr=[x for x in stories if linked(x,ids|chain_ids)]
    return {"schema":"fanedit_v129_dependency_audit_v1","match_id":TARGET,"video_id":VIDEO,
            "event_id":EID,"linked_causal_rows":cr,"linked_story_rows":sr,
            "all_target_causal_rows":[x for x in chains if x.get("match_id")==TARGET],
            "all_target_story_rows":[x for x in stories if x.get("match_id")==TARGET],
            "reference_review_only":True,"http_calls":0}

def revise(root):
    inv=audit(root)
    # Exact reviewed reference disposition only; all unexpected dependencies block.
    ref=e.load(ROOT/"ST166_dependent_reference_repair.json")
    old_story,new_story=ref["before_story"],ref["after_story"]
    e.require(ref["parent_zip_sha256"]==PARENT and not inv["linked_causal_rows"]
              and inv["linked_story_rows"]==[old_story]
              and old_story["story_id"]==new_story["story_id"]=="ST-166-13B2AD5B"
              and old_story["match_id"]==new_story["match_id"]==TARGET,
              "unexpected dependent references")
    expected=deepcopy(old_story)
    for k in ("story_title","story_summary","story_outcome"):expected[k]=new_story[k]
    segs=[s for s in expected["segments"] if s["segment_id"]=="seg_006"]
    e.require(len(segs)==1 and EID in segs[0]["event_ids"]
              and segs[0]["score_observed"]=="1:0","reference binding mismatch")
    changed=next(s for s in new_story["segments"] if s["segment_id"]=="seg_006")
    for k in ("description","narrative_function"):segs[0][k]=changed[k]
    e.require(expected==new_story and len(expected["segments"])==7
              and not new_story["first_live_verified"] and not new_story["is_benchmark_gold"],
              "reference scope drift")
    patch=e.load(ROOT/PATCH);old,new=patch["before_atom"],patch["after_atom"]
    hashes={p.relative_to(root).as_posix():sha(p) for p in root.rglob("*") if p.is_file()}
    public=e.readl(root/"event_inputs.jsonl")
    old_public=next(x for x in public if x["video_id"]==VIDEO)
    new_public=deepcopy(old_public)
    next(a for a in new_public["events"] if a["event_id"]==EID)["description"]=new["description"]
    matches=e.readl(root/"matches.jsonl")
    old_match=next(x for x in matches if x["match_id"]==TARGET)
    new_match=deepcopy(old_match);new_match["development_exposure"]="known_development"
    saved=e.TARGET
    try:
        e.TARGET=TARGET
        e.require(e.replace_rows(root/"atomic_events.jsonl","event_id",[old],[new])==1,"atom replacement")
        e.require(e.replace_rows(root/"event_inputs.jsonl","video_id",[old_public],[new_public])==1,"public replacement")
        e.require(e.replace_rows(root/"story_chains.jsonl","story_id",[old_story],[new_story])==1,"reference replacement")
        if new_match!=old_match:
            e.require(e.replace_rows(root/"matches.jsonl","match_id",[old_match],[new_match])==1,"match exposure replacement")
    finally:e.TARGET=saved
    ndev=sum(x["development_exposure"]=="known_development" for x in e.readl(root/"matches.jsonl"))
    e.require(ndev in (10,11),"unexpected development exposure change")
    reg=prev.v127.prev.regression(root,ndev)
    m=e.load(root/"manifest.json");counts={**m["counts"],"known_development_matches":ndev,
        "optional_exclude_known_dev_matches":84-ndev}
    scope=deepcopy(m.get("input_change_scope",{}))
    for k,v in (("matches",TARGET),("video_ids",VIDEO),("event_ids",EID)):
        scope[k]=list(dict.fromkeys(scope.get(k,[])+[v]))
    report={"schema":"fanedit_v129_offside_acceptance_v1","parent_zip_sha256":PARENT,
        "changed_atom_ids":[EID],"changed_public_event_ids":[EID],"changed_public_video_ids":[VIDEO],
        "changed_match_ids":[TARGET] if old_match!=new_match else [],
        "changed_story_ids":[old_story["story_id"]],"changed_causal_ids":[],"counts":counts,
        "reference_membership_unchanged":True,"terminal_window_limitation":ref["known_terminal_window_limitation"],
        "human_goal_validity_confirmed":True,"first_live_verified":False,"full_video_verified":False,
        "annotation_gold_verified":False,"eval_v2_status":"PASS","eval_v2_regression_cases":12,
        "http_calls":0,"all_pass":True}
    m.update(version=VERSION,status="V1_2_9_OFFSIDE_REVIEW_CANDIDATE",counts=counts,
             input_change_scope=scope,offside_review=report,formal_eval_eligible=False,full_video_verified=False,
             annotation_gold_verified=False,
             formal_eval_scope="One public input correction and one dependent reference semantic repair relative to v1.2.8; affected match is known development. Do not relabel stale predictions as new-input runs.",
             notes=list(m.get("notes",[]))+["IRL ARM 000222: human confirmed offside cancellation; source identity, timing, score observations and type preserved."])
    e.dump(root/"manifest.json",m);e.dump(root/"summary.json",m)
    val=e.load(root/"validation.json");val.update(version=VERSION,counts={**val["counts"],**counts},
        offside_review=report,formal_eval_eligible=False,full_video_verified=False,
        changed_public_event_ids=scope["event_ids"],eval_v2_status="PASS",eval_v2_regression_cases=12)
    e.dump(root/"validation.json",val)
    readme=root/"README.md"
    readme.write_text("# FanEdit v1.2.9 offside review candidate\n\nHuman-confirmed disallowed goal in IRL ARM; one corrected description, no new atoms or clip windows. Not full visual certification.\n\n"+readme.read_text(encoding="utf-8"),encoding="utf-8")
    with (root/"TEST_LOG.txt").open("a",encoding="utf-8") as f:f.write("\nV1.2.9: one goal-validity correction; frozen evaluator 12 checks PASS; HTTP=0.\n")
    allowed={"atomic_events.jsonl","event_inputs.jsonl","story_chains.jsonl","matches.jsonl","manifest.json","summary.json","validation.json","README.md","TEST_LOG.txt","SHA256SUMS"}
    for k,h in hashes.items():
        if k not in allowed:e.require(sha(root/k)==h,"immutable drift "+k)
    e.dump(root/"review"/PATCH,patch)
    e.dump(root/"review"/"ST166_dependent_reference_repair.json",ref)
    e.dump(root/"review"/"offside_dependency_audit.json",inv)
    e.dump(root/"review"/"offside_validation.json",report)
    e.dump(root/"review"/"eval_v2_v129_regression.json",reg)
    files=sorted(p for p in root.rglob("*") if p.is_file() and p.name!="SHA256SUMS")
    (root/"SHA256SUMS").write_text("".join(f"{sha(p)}  {p.relative_to(root).as_posix()}\n" for p in files),encoding="utf-8")
    e.verify_checksums(root)
    return report

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--parent-zip",required=True,type=Path)
    p.add_argument("--audit-out",type=Path,help="write dependency inventory only")
    p.add_argument("--out",type=Path)
    a=p.parse_args()
    e.require(bool(a.audit_out)!=bool(a.out),"choose audit or build")
    e.require(sha(a.parent_zip)==PARENT,"wrong parent ZIP")
    with tempfile.TemporaryDirectory() as d:
        root=Path(d)/"data"
        with zipfile.ZipFile(a.parent_zip) as z:
            e.require(z.testzip() is None and all(not Path(n).is_absolute() and ".." not in Path(n).parts for n in z.namelist()),"invalid ZIP")
            z.extractall(root)
        if a.audit_out:
            e.require(not a.audit_out.exists(),"audit output exists")
            a.audit_out.parent.mkdir(parents=True,exist_ok=True);e.dump(a.audit_out,audit(root));return
        out=a.out.resolve();e.require(not out.exists(),"output exists")
        report=revise(root);out.parent.mkdir(parents=True,exist_ok=True)
        tmp=out.with_suffix(".zip.tmp");e.require(not tmp.exists(),"temporary output exists")
        try:
            with zipfile.ZipFile(tmp,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
                for f in sorted(root.rglob("*")):
                    if f.is_file():
                        info=zipfile.ZipInfo(f.relative_to(root).as_posix(),(2026,12,7,0,0,0))
                        info.compress_type=zipfile.ZIP_DEFLATED;info.external_attr=0o100644<<16
                        z.writestr(info,f.read_bytes(),compresslevel=9)
            with zipfile.ZipFile(tmp) as z:e.require(z.testzip() is None,"output CRC")
            tmp.replace(out)
        finally:
            if tmp.exists():tmp.unlink()
    print(json.dumps(report,ensure_ascii=False,indent=2))
    print("Verified build:",out,"SHA256:",sha(out))

if __name__=="__main__":main()
