#!/usr/bin/env python3
"""H shootout source-grounded reference and one atomic description repair.

Apply to the exact v1.2.4-ACEF-review ZIP. Do not read predictions or Agent
EDLs. All untouched JSONL records remain byte-identical.
"""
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
spec=importlib.util.spec_from_file_location("acef_review",ROOT.parent/"v1.2.4-acef-review"/"assemble_release.py")
acef=importlib.util.module_from_spec(spec)
spec.loader.exec_module(acef)
e=acef.e
TARGET="FH-C3E25598"
VIDEO="FH-C3E25598-V96e7452a4908"
STORY="ST-194-C3E25598"
PARENT="b312d39076cb622925d1cd4905791e93748dd23a1624b2766c5203b1c6b346c5"
VERSION="1.2.5-acefh-review"

def live(a):
    c=a["broadcast_context"]
    return c["broadcast_phase"]=="LIVE" and not c["is_replay"] and not c["is_slow_motion"]

def regression(root,n_dev):
    path=root/"eval_v2"/"evaluate.py"
    e.require(e.git_blob_sha(path.read_bytes())==e.EVAL_BLOB,"evaluator drift")
    spec=importlib.util.spec_from_file_location("fanedit_frozen_eval_acefh",path)
    mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
    result={}
    for task in ("causal","story"):
        ref=mod.read(root/(task+"_chains.jsonl"))
        for exclude in (False,True):
            for name,pred in (("self",ref),("empty",[]),("duplicate",ref+ref)):
                r=mod.evaluate(root,task,pred,exclude_known_dev=exclude)
                e.require(r["matches"]==(84-n_dev if exclude else 84),"dev subset count")
                expected={"self":1.,"empty":0.,"duplicate":2/3}[name]
                for t in mod.THRESHOLDS:
                    v=r["by_threshold"][str(t)]
                    f=v["f1"] if task=="causal" else v["segment"]["f1"]
                    e.require(math.isclose(f,expected,abs_tol=1e-10),"F1 regression")
                    if task=="story":
                        e.require(math.isclose(v["story_recall"],0 if name=="empty" else 1,
                                               abs_tol=1e-10),"story recall regression")
                if task=="story":
                    e.require(math.isclose(r["miou"],{"self":1,"empty":0,"duplicate":.5}[name],abs_tol=1e-10),"mIoU regression")
                    e.require(math.isclose(r["event_f1"],expected,abs_tol=1e-10),"event F1 regression")
                result[f"{task}_{'exclude_known_dev' if exclude else 'all84'}_{name}"]=r
    e.require(len(result)==12,"regression count")
    return {"status":"PASS","cases":12,"evaluator_git_blob_sha":e.EVAL_BLOB,
            "results":result,"note":"Synthetic evaluator regression, not model performance."}

def repair(root):
    e.verify_checksums(root)
    p=e.load(ROOT/"H_annotation_repair.json")
    e.require(p["parent_archive_sha256"]==PARENT and (p["match_id"],p["video_id"],p["story_id"])==(TARGET,VIDEO,STORY),"patch provenance")
    atoms=e.readl(root/"atomic_events.jsonl");public=e.readl(root/"event_inputs.jsonl")
    stories=e.readl(root/"story_chains.jsonl");matches=e.readl(root/"matches.jsonl")
    e.require(len(atoms)==24626 and len(public)==105 and len(stories)==172 and len(matches)==84,"parent cardinality")
    e.require(sum(len(s["segments"]) for s in stories)==1524,"wrong parent story count")
    e.require(sum(m["development_exposure"]=="known_development" for m in matches)==8,"parent dev count")
    immutable=("causal_chains.jsonl","videos.jsonl","taxonomy.json","eval_v2/evaluate.py")
    hashes={k:e.sha256((root/k).read_bytes()) for k in immutable}
    by={a["source_event_id"]:a for a in atoms if a["video_id"]==VIDEO}
    e.require(len(by)==sum(a["video_id"]==VIDEO for a in atoms),"duplicate native atom identity")
    for f in p["supporting_native_atoms"]:
        a=by[f["source_id"]]
        e.require(a["match_id"]==TARGET and a["type"]==f["type"]
                  and a["source_bz_id"]==f["source_bz_id"]
                  and [a["start_sec"],a["end_sec"]]==f["window"]
                  and a["event_time_sec"]==f["time"]
                  and a["description"]==f["description"]
                  and a["scores"]["score_recognition"]==f["score_observed"]
                  and live(a),"frozen native source differs: "+f["source_id"])
    c=p["atom_correction"];old_atom=by[c["source_id"]];new_atom=deepcopy(old_atom)
    e.require(old_atom["description"]==c["before"] and old_atom["attributes"]["Related_Player"]==["1队球员"],"wrong goal actor evidence")
    new_atom["description"]=c["after"]
    eid=old_atom["event_id"]
    old_public=next(x for x in public if x["video_id"]==VIDEO)
    e.require(old_public["match_id"]==TARGET,"public match mismatch")
    new_public=deepcopy(old_public)
    hits=[x for x in new_public["events"] if x["event_id"]==eid]
    e.require(len(hits)==1 and hits[0]["description"]==c["before"],"public actor description mismatch")
    hits[0]["description"]=c["after"]
    old=next(x for x in stories if x["story_id"]==STORY)
    e.require(old["match_id"]==TARGET and old["subtype"]=="点球大战决胜"
              and [s["source_id"] for s in old["segments"]]==p["before_source_ids"],"wrong parent story")
    e.require(old["label_status"]=="provisional_source_grounded_story" and not old["is_benchmark_gold"] and not old["first_live_verified"],"unsafe label status")
    new=deepcopy(old);segs=new["segments"]
    nonlive=[a for a in by.values() if not live(a)]
    # Existing reference windows/chain IDs and event membership are preserved.
    # Only correct the description if the fifth-kick source explicitly misstates its taker.
    fifth=next(s for s in segs if s["source_id"]=="event_000435")
    fifth.update(description="日本球员点球罚进，克罗地亚守门员扑救未果。",
                 narrative_function="日本罚进本方第三次主罚，保持追赶悬念")
    new.update(story_title="日本与克罗地亚常规及加时僵持，点球大战决出胜负",
               story_summary="日本率先进球，克罗地亚扳平。双方继续攻防并进入加时，仍未打破1:1僵局。点球大战中日本前两次主罚未进，克罗地亚取得优势；日本随后罚进、克罗地亚未罚进，日本第四次主罚未进，克罗地亚以决胜主罚结束比赛。",
               story_outcome="比赛比分1:1，独立点球比分1:3，克罗地亚获胜")
    template=next(s for s in segs if s["source_id"]=="event_000072")
    e.require(template["source_type"]=="source_event" and template["video_id"]==VIDEO,"source segment schema mismatch")
    for d in p["additions"]:
        a=by[d["source_id"]];w=d["window"];members=[by[i] for i in d["event_ids"]]
        e.require(a in members and all(live(x) and [x["start_sec"],x["end_sec"]]==w for x in members),"unbound new reference")
        e.require(a["scores"]["score_recognition"]==d["score_observed"],"observed score mismatch")
        e.require(not any(max(x["start_sec"],w[0])<min(x["end_sec"],w[1]) for x in nonlive),"new reference overlaps annotated nonlive")
        s=deepcopy(template);s.update(source_id=d["source_id"],source_type="source_event",
            start_sec=w[0],end_sec=w[1],event_ids=[x["event_id"] for x in members],
            causal_chain_id=None,source_chain_eligible_for_short_task=None)
        for k in ("narrative_role","narrative_function","description","importance","score_observed"):s[k]=d[k]
        segs.append(s)
    segs.sort(key=lambda s:(s["start_sec"],s["end_sec"]))
    for i,s in enumerate(segs,1):
        e.require(s["start_sec"]<s["end_sec"] and (i==1 or segs[i-2]["end_sec"]<=s["start_sec"]),"reference window overlap")
        s.update(segment_id=f"seg_{i:03d}",order=i)
        if i==1:s.pop("relation_to_previous",None)
        else:s["relation_to_previous"]="later_narrative_development"
    preserved={s["source_id"]:s for s in segs}
    for s in old["segments"]:
        t=preserved[s["source_id"]]
        for k in ("start_sec","end_sec","event_ids","source_id","source_type","causal_chain_id"):
            e.require(s.get(k)==t.get(k),"old source binding drift")
    e.require(len(segs)==15 and math.isclose(sum(s["end_sec"]-s["start_sec"] for s in segs)-sum(s["end_sec"]-s["start_sec"] for s in old["segments"]),60.88,abs_tol=1e-6),"H reference duration/count")
    e.require(segs[-1]["source_id"]=="ann_0157","decision closure changed")
    # H has now been used for template development. Preserve all prior exposure
    # labels; mark H known_development if it was not already marked.
    old_match=next(x for x in matches if x["match_id"]==TARGET)
    new_match=deepcopy(old_match);new_match["development_exposure"]="known_development"
    saved=e.TARGET
    try:
        e.TARGET=TARGET
        e.require(e.replace_rows(root/"atomic_events.jsonl","event_id",[old_atom],[new_atom])==1,"atom replacement")
        e.require(e.replace_rows(root/"event_inputs.jsonl","video_id",[old_public],[new_public])==1,"public replacement")
        e.require(e.replace_rows(root/"story_chains.jsonl","story_id",[old],[new])==1,"story replacement")
        if old_match!=new_match:e.require(e.replace_rows(root/"matches.jsonl","match_id",[old_match],[new_match])==1,"exposure replacement")
    finally:e.TARGET=saved
    after=e.readl(root/"story_chains.jsonl");after_atoms=e.readl(root/"atomic_events.jsonl")
    after_public=e.readl(root/"event_inputs.jsonl");after_matches=e.readl(root/"matches.jsonl")
    changed=acef.cef.changed
    e.require(changed(stories,after,"story_id")=={STORY},"non-H story drift")
    e.require(changed(atoms,after_atoms,"event_id")=={eid},"non-H atom drift")
    e.require(changed(public,after_public,"video_id")=={VIDEO},"non-H public drift")
    e.require(changed(old_public["events"],new_public["events"],"event_id")=={eid},"non-target public atom drift")
    e.require(changed(matches,after_matches,"match_id")==({TARGET} if old_match!=new_match else set()),"non-H exposure drift")
    e.require(all(e.sha256((root/k).read_bytes())==v for k,v in hashes.items()),"immutable file drift")
    e.require(sum(len(s["segments"]) for s in after)==1529,"cumulative story segments")
    ndev=sum(m["development_exposure"]=="known_development" for m in after_matches)
    e.require(ndev in (8,9),"dev exposure count")
    r=regression(root,ndev)
    # Reference memberships/causal labels kept intact. List any other story
    # containing the corrected atom for independent review, never auto-rewrite.
    linked=[{"story_id":s["story_id"],"source_id":seg["source_id"],"description":seg["description"]}
            for s in after for seg in s["segments"] if eid in seg["event_ids"] and s["story_id"]!=STORY]
    counts={**e.load(root/"manifest.json")["counts"],"story_segments":1529,
            "known_development_matches":ndev,"optional_exclude_known_dev_matches":84-ndev}
    checks={"changed_story_ids":[STORY],"changed_atom_ids":[eid],"changed_public_video_ids":[VIDEO],
            "changed_public_event_ids":[eid],"changed_match_ids":[TARGET] if old_match!=new_match else [],
            "added_segments":5,"added_duration_sec":60.88,"added_known_nonlive_overlaps":0,
            "original_reference_bindings_preserved":True,"other_story_links_to_corrected_atom":linked,
            "immutable_files_sha256":hashes,"eval_v2_status":"PASS","eval_v2_regression_cases":12,
            "full_video_verified":False,"first_live_verified":False,"counts":counts}
    e.dump(root/"review"/"H_annotation_repair.json",{**p,"before_stories":[old],"after_stories":[new],
           "before_atom":old_atom,"after_atom":new_atom,"before_match":old_match,"after_match":new_match})
    e.dump(root/"review"/"H_repair_validation.json",checks)
    e.dump(root/"review"/"eval_v2_v125_acefh_review_regression.json",r)
    m=e.load(root/"manifest.json")
    scope=deepcopy(m.get("input_change_scope",{}))
    for k,v in (("matches",TARGET),("video_ids",VIDEO),("event_ids",eid)):
        scope[k]=list(dict.fromkeys(scope.get(k,[])+[v]))
    m.update(version=VERSION,status="V1_2_5_ACEFH_REVIEW_CANDIDATE",counts=counts,
             annotation_gold_verified=False,full_video_verified=False,formal_eval_eligible=False,
             input_change_scope=scope,h_shootout_reference_review=checks,
             formal_eval_scope="C and H public input corrections relative to v1.2; rerun changed matches only after common version approval. H alone changed relative to v1.2.4. Rescore unchanged inputs, not stale H predictions as new-input results.",
             notes=list(m.get("notes",[]))+["H ST-194: 10 to 15 segments; independent tied-game attacks and regulation/extra-time transition evidence added, original ten windows and bindings retained. One description-only atom/public event correction. No new visual certification."])
    e.dump(root/"manifest.json",m);e.dump(root/"summary.json",m)
    v=e.load(root/"validation.json");v.update(counts={**v["counts"],**counts},
        h_shootout_reference_review=checks,formal_eval_eligible=False,full_video_verified=False,
        changed_public_event_ids=scope["event_ids"],eval_v2_status="PASS",eval_v2_regression_cases=12)
    e.dump(root/"validation.json",v)
    old_readme=(root/"README.md").read_text(encoding="utf-8")
    (root/"README.md").write_text("# FanEdit Benchmark84 v1.2.5-ACEFH-review\n\nH ST-194: 10 to 15 segments; one corrected goal actor description in atomic/public input. 84 matches, 105 videos, 24,626 atoms, 674 short chains, 172 stories, 1,529 story segments. Original H reference windows and bindings preserved. Known development matches: "+str(ndev)+". Not first-live visually certified or formal gold.\n\n"+old_readme,encoding="utf-8")
    with (root/"TEST_LOG.txt").open("a",encoding="utf-8") as f:f.write("\nACEFH: source-grounded H reference repair and one description-only atom/public correction; 12 frozen evaluator regressions PASS; HTTP=0.\n")
    files=sorted(x for x in root.rglob("*") if x.is_file() and x.name!="SHA256SUMS")
    (root/"SHA256SUMS").write_text("".join(f"{e.sha256(x.read_bytes())}  {x.relative_to(root).as_posix()}\n" for x in files),encoding="utf-8")
    e.verify_checksums(root)
    print("H repair validation:",checks)

def main():
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument("--parent-zip",required=True,type=Path)
    a.add_argument("--out",type=Path,default=ROOT/"FanEdit_Benchmark84_v1.2.5-ACEFH-review.zip")
    args=a.parse_args();out=args.out.resolve()
    e.require(not out.exists(),"refuse overwrite")
    e.require(e.sha256(args.parent_zip.read_bytes())==PARENT,"not exact v1.2.4 ZIP")
    with tempfile.TemporaryDirectory() as d:
        root=Path(d)/"data"
        with zipfile.ZipFile(args.parent_zip) as z:
            e.require(z.testzip() is None,"parent CRC")
            e.require(all(not Path(n).is_absolute() and ".." not in Path(n).parts for n in z.namelist()),"unsafe ZIP path")
            z.extractall(root)
        repair(root)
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
