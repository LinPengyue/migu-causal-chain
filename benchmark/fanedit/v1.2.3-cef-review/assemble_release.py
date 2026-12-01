#!/usr/bin/env python3
"""Build cumulative C/E/F review from exact frozen v1.2.
Only C changes the public event input: a human-confirmed offside cancellation.
All unaffected JSONL rows remain byte-identical; causal labels and evaluator
remain immutable. Historical E/F reference-only reviews are applied first.
"""
import argparse
from copy import deepcopy
import importlib.util
import math
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
EF_DIR = ROOT.parent / "v1.2.2-ef-review"
TARGET = "FH-35DA83FD"
VERSION = "1.2.3-cef-review"
sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location("ef_review", EF_DIR/"assemble_release.py")
ef = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ef)
e = ef.e
C_STORIES = {"ST-041-35DA83FD","ST-042-35DA83FD","ST-043-35DA83FD","ST-044-35DA83FD"}


def regress(root):
    path = root / "eval_v2" / "evaluate.py"
    e.require(e.git_blob_sha(path.read_bytes())==e.EVAL_BLOB,"frozen evaluator drift")
    spec=importlib.util.spec_from_file_location("fanedit_frozen_eval_cef",path)
    mod=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    results={}
    for task in ("causal","story"):
        ref=mod.read(root/(task+"_chains.jsonl"))
        for exclude in (False,True):
            for name,pred in (("self",ref),("empty",[]),("duplicate",ref+ref)):
                r=mod.evaluate(root,task,pred,exclude_known_dev=exclude)
                e.require(r["matches"]==(76 if exclude else 84),"wrong development subset")
                expected={"self":1.,"empty":0.,"duplicate":2/3}[name]
                for t in mod.THRESHOLDS:
                    v=r["by_threshold"][str(t)]
                    f1=v["f1"] if task=="causal" else v["segment"]["f1"]
                    e.require(math.isclose(f1,expected,abs_tol=1e-10),"F1 regression")
                    if task=="story":
                        e.require(math.isclose(v["story_recall"],0 if name=="empty" else 1,
                                               abs_tol=1e-10),"recall regression")
                if task=="story":
                    e.require(math.isclose(r["miou"],{"self":1,"empty":0,"duplicate":.5}[name],
                                           abs_tol=1e-10),"mIoU regression")
                    e.require(math.isclose(r["event_f1"],expected,abs_tol=1e-10),"event F1 regression")
                key=f'{task}_{"exclude8" if exclude else "all84"}_{name}'
                results[key]=r
                print(key,"PASS")
    e.require(len(results)==12,"missing regression")
    return {"status":"PASS","cases":12,"evaluator_git_blob_sha":e.EVAL_BLOB,
            "results":results,"note":"Synthetic evaluator regression, not model performance."}


def changed(before,after,key):
    e.require(len(before)==len(after),"row count drift")
    e.require([x[key] for x in before]==[x[key] for x in after],"record identity drift")
    return {x[key] for x,y in zip(before,after) if x!=y}


def repair(root):
    e.verify_checksums(root)
    frozen_stories=e.readl(root/"story_chains.jsonl")
    frozen_matches=e.readl(root/"matches.jsonl")
    frozen_atoms=e.readl(root/"atomic_events.jsonl")
    frozen_public=e.readl(root/"event_inputs.jsonl")
    immutable=("causal_chains.jsonl","videos.jsonl","taxonomy.json","eval_v2/evaluate.py")
    hashes={name:e.sha256((root/name).read_bytes()) for name in immutable}
    ef.repair(root)
    e.verify_checksums(root)
    before_stories=e.readl(root/"story_chains.jsonl")
    before_matches=e.readl(root/"matches.jsonl")
    e.require(sum(len(s["segments"]) for s in before_stories)==1517,"wrong EF parent")
    e.require(e.readl(root/"atomic_events.jsonl")==frozen_atoms and
              e.readl(root/"event_inputs.jsonl")==frozen_public,"EF input drift")
    p=e.load(ROOT/"C_annotation_repair.json")
    e.require(p["parent_archive_sha256"]==e.PARENT_SHA and p["match_id"]==TARGET,
              "C provenance mismatch")
    old,new=p["before_atom"],p["after_atom"]
    eid=old["event_id"]
    e.require(old["type"]==new["type"]=="Goal" and old["match_id"]==TARGET and
              old["scores"]["score_recognition"]=="1:1" and new["scores"]["score_recognition"]=="0:1"
              and "越位" in new["description"] and "进球取消" in new["description"],
              "invalid cancellation correction")
    expected=deepcopy(old)
    expected["description"]=new["description"]
    expected["attributes"]["Score_Recognition"]=["0:1"]
    expected["scores"]["score_recognition"]="0:1"
    expected["scores"]["score_recognition_reason"]=new["scores"]["score_recognition_reason"]
    e.require(new==expected,"unsupported atomic field change")
    public=[r for r in frozen_public if r["video_id"]==p["video_id"]]
    e.require(len(public)==1 and public[0]["match_id"]==TARGET,"public video identity mismatch")
    prior=public[0]
    post=deepcopy(prior)
    indices=[i for i,x in enumerate(post["events"]) if x["event_id"]==eid]
    e.require(len(indices)==1,"public event identity mismatch")
    i=indices[0]
    e.require(post["events"][i]==p["before_public_event"],"public event before mismatch")
    expected_public=deepcopy(post["events"][i])
    for k in ("description","attributes","scores"):
        expected_public[k]=deepcopy(new[k])
    e.require(expected_public==p["after_public_event"],"public event after mismatch")
    post["events"][i]=expected_public
    saved=e.TARGET
    try:
        e.TARGET=TARGET
        e.require(e.replace_rows(root/"atomic_events.jsonl","event_id",[old],[new])==1,"atom replacement")
        e.require(e.replace_rows(root/"event_inputs.jsonl","video_id",[prior],[post])==1,"public replacement")
        checks=e.source_checks(root,p)
        e.require(checks["e_atoms"]==409,"wrong C atom inventory")
        checks["c_atoms"]=checks.pop("e_atoms")
        e.require(e.replace_rows(root/"story_chains.jsonl","story_id",
                                 p["before_stories"],p["after_stories"])==4,"story replacement")
        e.require(e.replace_rows(root/"matches.jsonl","match_id",
                  [p["before_match"]],[p["after_match"]])==1,"match replacement")
    finally:
        e.TARGET=saved
    atoms=e.readl(root/"atomic_events.jsonl")
    public=e.readl(root/"event_inputs.jsonl")
    stories=e.readl(root/"story_chains.jsonl")
    matches=e.readl(root/"matches.jsonl")
    e.require(len(atoms)==24626 and len(public)==105 and len(stories)==172 and len(matches)==84,
              "dataset cardinality drift")
    e.require(changed(frozen_atoms,atoms,"event_id")=={eid},"non-target atom drift")
    e.require(changed(frozen_public,public,"video_id")=={p["video_id"]},"non-target public video drift")
    e.require(changed(prior["events"],post["events"],"event_id")=={eid},"non-target public event drift")
    e.require(changed(before_stories,stories,"story_id")==C_STORIES,"C story drift")
    e.require(changed(frozen_stories,stories,"story_id")==C_STORIES|ef.E_STORIES|ef.F_STORIES,
              "cumulative story drift")
    e.require(changed(before_matches,matches,"match_id")=={TARGET},"C match drift")
    e.require(changed(frozen_matches,matches,"match_id")=={TARGET,ef.F,"FH-32D51E0B"},
              "cumulative exposure drift")
    e.require(all(e.sha256((root/k).read_bytes())==v for k,v in hashes.items()),"immutable label/evaluator drift")
    e.require(sum(len(s["segments"]) for s in stories)==1522 and
              sum(m["development_exposure"]=="known_development" for m in matches)==8,"count mismatch")
    for s in stories:
        for seg in s["segments"]:
            if eid in seg["event_ids"]:
                e.require(seg["score_observed"]=="0:1" and "越位" in seg["description"],
                          "contradictory cancellation story")
    r=regress(root)
    e.dump(root/"review"/"C_annotation_repair.json",p)
    e.dump(root/"review"/"eval_v2_v123_cef_review_regression.json",r)
    m=e.load(root/"manifest.json")
    counts={**m["counts"],"story_segments":1522,"known_development_matches":8,
            "optional_exclude_known_dev_matches":76}
    # Earlier score-patch counts describe historical parent ledgers; the
    # single new human correction is recorded separately, not double counted.
    checks.update({"counts":counts,"changed_story_ids_relative_to_v12":sorted(C_STORIES|ef.E_STORIES|ef.F_STORIES),
                   "changed_atom_ids":[eid],"changed_public_video_ids":[p["video_id"]],
                   "changed_public_event_ids":[eid],"immutable_files_sha256":hashes,
                   "c_human_score_corrections":1,"eval_v2_regression_cases":12,
                   "eval_v2_status":"PASS","full_video_verified":False})
    e.dump(root/"review"/"C_repair_validation.json",checks)
    m.update(version=VERSION,status="V1_2_3_CEF_REVIEW_CANDIDATE",counts=counts,
             annotation_gold_verified=False,full_video_verified=False,
             eval_v2_regression="PASS_12_CASES_EXACT_FROZEN_BLOB",eval_v2_regression_cases=12,
             local_reference_validity_check=checks,formal_eval_eligible=False,
             input_change_scope={"matches":[TARGET],"video_ids":[p["video_id"]],"event_ids":[eid]},
             formal_eval_scope="Post-development C/E/F review. C has a corrected public input; rerun methods on C for new-input comparisons. Reuse other predictions only if per-method inputs/configuration are identical. Old predictions on C can be rescored only as old-input retrospective diagnostics. The optional 76-match subset is not certified held-out.",
             notes=list(m.get("notes",[]))+["Parent notes and score patch counters describe historical versions.",
                   "C: one confirmed offside score/description correction in atoms and public input; four story records repaired. Complete original goal windows and all causal labels retained.",
                   "VRR protocol inherited unchanged. Recompute VRR and cost/time from actual requests on the chosen input version."])
    e.dump(root/"manifest.json",m)
    e.dump(root/"summary.json",m)
    v=e.load(root/"validation.json")
    v.pop("non_EF_record_values_unchanged",None)
    v.update(counts={**v["counts"],"story_segments":1522,"known_development_matches":8},
             non_CEF_record_values_unchanged=True,c_human_score_corrections=1,
             changed_public_event_ids=[eid],eval_v2_status="PASS",eval_v2_regression_cases=12,
             formal_eval_eligible=False,full_video_verified=False)
    e.dump(root/"validation.json",v)
    old_readme=(root/"README.md").read_text(encoding="utf-8")
    (root/"README.md").write_text(
        "# FanEdit Benchmark84 v1.2.3-CEF-review\n\n"
        "Cumulative C/E/F review candidate. 84 matches, 105 videos, 24,626 atoms, "
        "674 causal chains, 172 stories, 1,522 story segments. Eight known development matches; optional 76-match subset. "
        "C's one offside event correction changes public input; all other public event rows and all causal labels stay unchanged. "
        "Use the frozen original version for existing experiments; for the revised input, regenerate C predictions only after common version approval. "
        "VRR inherited; 12 cumulative frozen evaluator regressions passed. Not gold or full-video certified.\n\n"
        "## Historical parent documentation\n\n"+old_readme,encoding="utf-8")
    with (root/"TEST_LOG.txt").open("a",encoding="utf-8") as f:
        f.write("\nCEF review: one corrected C atom and one public event; eight cumulative story rows changed; all other records preserved; 12 cumulative regressions PASS; HTTP=0.\n")
    paths=sorted(p for p in root.rglob("*") if p.is_file() and p.name!="SHA256SUMS")
    (root/"SHA256SUMS").write_text("".join(f"{e.sha256(p.read_bytes())}  {p.relative_to(root).as_posix()}\n"
                              for p in paths),encoding="utf-8")
    e.verify_checksums(root)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--parent-zip",type=Path)
    p.add_argument("--out",type=Path,default=ROOT/"FanEdit_Benchmark84_v1.2.3-CEF-review.zip")
    a=p.parse_args()
    out=a.out.resolve()
    e.require(not out.exists(),"refuse overwrite")
    with tempfile.TemporaryDirectory() as d:
        root=Path(d)/"data"
        parent=Path(d)/"parent.zip"
        parent.write_bytes(e.parent_bytes(a.parent_zip))
        with zipfile.ZipFile(parent) as z:
            e.require(z.testzip() is None,"parent CRC")
            e.require(all(not Path(n).is_absolute() and ".." not in Path(n).parts
                          for n in z.namelist()),"unsafe path")
            z.extractall(root)
        repair(root)
        out.parent.mkdir(parents=True,exist_ok=True)
        tmp=out.with_suffix(out.suffix+".tmp")
        e.require(not tmp.exists(),"temporary output exists")
        try:
            with zipfile.ZipFile(tmp,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
                for path in sorted(root.rglob("*")):
                    if path.is_file():
                        info=zipfile.ZipInfo(path.relative_to(root).as_posix(),(2026,12,1,0,0,0))
                        info.compress_type=zipfile.ZIP_DEFLATED
                        info.external_attr=0o100644<<16
                        z.writestr(info,path.read_bytes(),compresslevel=9)
            with zipfile.ZipFile(tmp) as z:
                e.require(z.testzip() is None,"output CRC")
            tmp.replace(out)
        finally:
            if tmp.exists():
                tmp.unlink()
    print("Verified build:",out,"SHA256:",e.sha256(out.read_bytes()))


if __name__=="__main__":
    main()
