#!/usr/bin/env python3
"""Build cumulative E+F source-grounded review from exact frozen FanEdit v1.2.

E's existing repair is applied and tested first; F modifies only its two story
rows and exposure metadata. Neither the reference inputs nor evaluator changes.
"""
import argparse
import importlib.util
import math
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
E_DIR = ROOT.parent / "v1.2.1-e-review"
VERSION = "1.2.2-ef-review"
F = "FH-1263FB6D"
F_STORIES = {"ST-114-1263FB6D", "ST-115-1263FB6D"}
E_STORIES = {"ST-053-32D51E0B", "ST-054-32D51E0B"}
sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location("e_review", E_DIR / "assemble_release.py")
e = importlib.util.module_from_spec(spec)
spec.loader.exec_module(e)


def regress(root):
    path = root / "eval_v2" / "evaluate.py"
    e.require(e.git_blob_sha(path.read_bytes()) == e.EVAL_BLOB, "frozen evaluator drift")
    spec = importlib.util.spec_from_file_location("fanedit_frozen_eval_ef", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    results = {}
    for task in ("causal", "story"):
        ref = mod.read(root / (task + "_chains.jsonl"))
        for exclude in (False, True):
            for name, pred in (("self", ref), ("empty", []), ("duplicate", ref + ref)):
                r = mod.evaluate(root, task, pred, exclude_known_dev=exclude)
                e.require(r["matches"] == (77 if exclude else 84), "wrong subset")
                expected = {"self": 1., "empty": 0., "duplicate": 2/3}[name]
                for t in mod.THRESHOLDS:
                    v = r["by_threshold"][str(t)]
                    f1 = v["f1"] if task == "causal" else v["segment"]["f1"]
                    e.require(math.isclose(f1, expected, abs_tol=1e-10), "F1 regression")
                    if task == "story":
                        e.require(math.isclose(v["story_recall"], 0 if name=="empty" else 1,
                                               abs_tol=1e-10), "recall regression")
                if task == "story":
                    e.require(math.isclose(r["miou"], {"self":1,"empty":0,"duplicate":.5}[name],
                                           abs_tol=1e-10), "mIoU regression")
                    e.require(math.isclose(r["event_f1"], expected, abs_tol=1e-10),
                              "Event F1 regression")
                key = f'{task}_{"exclude7" if exclude else "all84"}_{name}'
                results[key] = r
                print(key, "PASS")
    e.require(len(results) == 12, "missing regression")
    return {"status":"PASS","cases":len(results),"evaluator_git_blob_sha":e.EVAL_BLOB,
            "results":results,"note":"Synthetic evaluator regression, not model performance."}


def repair(root):
    e.verify_checksums(root)
    immutable = ("atomic_events.jsonl", "event_inputs.jsonl", "causal_chains.jsonl",
                 "videos.jsonl", "taxonomy.json", "eval_v2/evaluate.py")
    hashes = {name:e.sha256((root/name).read_bytes()) for name in immutable}
    base_stories = e.readl(root/"story_chains.jsonl")
    base_matches = e.readl(root/"matches.jsonl")
    ep = e.load(E_DIR/"E_annotation_repair.json")
    fp = e.load(ROOT/"F_annotation_repair.json")
    e.require(fp["parent_archive_sha256"]==e.PARENT_SHA and fp["match_id"]==F,
              "F provenance mismatch")
    # Reuse the unchanged E-specific builder. No overwrite of the E-only branch.
    e.repair(root, ep)
    e.verify_checksums(root)
    after_e = e.readl(root/"story_chains.jsonl")
    e.require(sum(len(s["segments"]) for s in after_e)==1516, "wrong E parent")
    # Scope existing source checks to F. Restore module constant afterwards.
    target = e.TARGET
    try:
        e.TARGET = F
        checks = e.source_checks(root, fp)
        e.require(checks["e_atoms"]==356, "wrong F atom inventory")
        checks["f_atoms"] = checks.pop("e_atoms")
        e.require(e.replace_rows(root/"story_chains.jsonl", "story_id",
                  fp["before_stories"], fp["after_stories"])==2, "F story replacement")
        e.require(e.replace_rows(root/"matches.jsonl", "match_id",
                  [fp["before_match"]],[fp["after_match"]])==1, "F match replacement")
    finally:
        e.TARGET = target
    stories = e.readl(root/"story_chains.jsonl")
    matches = e.readl(root/"matches.jsonl")
    e.require(len(stories)==len(base_stories)==172 and len(matches)==len(base_matches)==84,
              "dataset cardinality drift")
    changed_f = {a["story_id"] for a,b in zip(stories,after_e) if a!=b}
    changed_all = {a["story_id"] for a,b in zip(stories,base_stories) if a!=b}
    changed_matches = {a["match_id"] for a,b in zip(matches,base_matches) if a!=b}
    e.require(changed_f==F_STORIES and changed_all==F_STORIES|E_STORIES,
              "unexpected story changes")
    e.require(changed_matches=={F,ep["match_id"]}, "unexpected match changes")
    e.require(all(e.sha256((root/k).read_bytes())==v for k,v in hashes.items()),"input drift")
    nseg = sum(len(s["segments"]) for s in stories)
    ndev = sum(m["development_exposure"]=="known_development" for m in matches)
    e.require(nseg==1517 and ndev==7, "final count mismatch")
    # Ensure cancellation remains an unsuccessful attempt; no new score label
    # or generated EDL boundary is introduced by the F patch.
    for s in fp["after_stories"]:
        e.require(s["segments"][-1]["source_id"]=="event_000247",
                  "story endpoint is not the equalizer")
        e.require(all(x["end_sec"]<=3772.74 for x in s["segments"]),
                  "post-equalizer reference footage")
    r = regress(root)
    e.dump(root/"review"/"F_annotation_repair.json", fp)
    e.dump(root/"review"/"eval_v2_v122_ef_review_regression.json", r)
    m = e.load(root/"manifest.json")
    counts = {**m["counts"], "story_segments":nseg,"known_development_matches":ndev,
              "optional_exclude_known_dev_matches":77}
    checks.update({"changed_story_ids_relative_to_v12":sorted(changed_all),
                   "changed_match_ids_relative_to_v12":sorted(changed_matches),
                   "non_EF_record_values_unchanged":True,"immutable_files_sha256":hashes,
                   "eval_v2_regression_cases":12,"eval_v2_status":"PASS","counts":counts,
                   "full_video_verified":False})
    e.dump(root/"review"/"F_repair_validation.json",checks)
    m.update(version=VERSION,status="V1_2_2_EF_REVIEW_CANDIDATE",counts=counts,
             eval_v2_regression="PASS_12_CASES_EXACT_FROZEN_BLOB",
             eval_v2_regression_cases=12,local_reference_validity_check=checks,
             annotation_gold_verified=False,full_video_verified=False,
             formal_eval_eligible=False,
             formal_eval_scope="Post-development E/F annotation review. Existing baseline runs remain tied to frozen v1.2. Use one approved common reference for all methods. Excluding seven known development matches is not a certified held-out split.",
             notes=list(m.get("notes",[]))+[
                 "Earlier notes describe parent versions only.",
                 "F: ST-114 5 to 7 segments, ST-115 5 to 4. Removed overlong/out-of-scope terminal footage; added source-annotated pursuit episodes and clarified cancellation.",
                 "E and F marked known_development. F source-event windows unchanged. No new gold or first-live claims."])
    e.dump(root/"manifest.json",m)
    e.dump(root/"summary.json",m)
    v=e.load(root/"validation.json")
    v.pop("non_E_record_values_unchanged",None)
    v.update(counts={**v["counts"],"story_segments":nseg,"known_development_matches":ndev},
             non_EF_record_values_unchanged=True,eval_v2_status="PASS",
             eval_v2_regression_cases=12,formal_eval_eligible=False,full_video_verified=False)
    e.dump(root/"validation.json",v)
    old=(root/"README.md").read_text(encoding="utf-8")
    (root/"README.md").write_text(
        "# FanEdit Benchmark84 v1.2.2-EF-review\n\n"
        "Cumulative E+F annotation review candidate; 84 matches, 105 videos, "
        "24,626 atoms, 674 short causal chains, 172 stories, 1,517 story segments. "
        "Seven known development matches; optional 77-match subset. "
        "Frozen v1.2 remains the baseline reference until a common revised reference is approved. "
        "Twelve cumulative frozen evaluator regressions passed; no first-live or gold certification.\n\n"
        "## Historical E-only and parent release documentation\n\n"+old,encoding="utf-8")
    # Preserve valid response rate protocol addition separately, without changing
    # the matching evaluator or selecting/retrying predictions.
    (root/"review"/"response_metrics.py").write_bytes((E_DIR/"response_metrics.py").read_bytes())
    (root/"review"/"evaluation_protocol_vrr.md").write_text(
        (E_DIR/"README.md").read_text(encoding="utf-8").split(
             "## Evaluation protocol addendum: valid response rate",1)[1], encoding="utf-8")
    with (root/"TEST_LOG.txt").open("a",encoding="utf-8") as f:
        f.write("\nEF review: parent and immutable input digests verified; 4 story rows "
                "and 2 match exposure rows differ from v1.2; 12 cumulative regressions PASS; HTTP=0.\n")
    paths=sorted(p for p in root.rglob("*") if p.is_file() and p.name!="SHA256SUMS")
    (root/"SHA256SUMS").write_text("".join(
        f"{e.sha256(p.read_bytes())}  {p.relative_to(root).as_posix()}\n" for p in paths),encoding="utf-8")
    e.verify_checksums(root)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--parent-zip",type=Path)
    p.add_argument("--out",type=Path,default=ROOT/"FanEdit_Benchmark84_v1.2.2-EF-review.zip")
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
