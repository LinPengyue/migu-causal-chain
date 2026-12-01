#!/usr/bin/env python3
"""Build the E-reviewed benchmark from the exact frozen v1.2 ZIP.

Only two reference stories and E's development-exposure metadata are edited.
Historical v1.2 evidence and evaluator bytes remain unchanged. The new archive
is emitted only after source checks and the 12 frozen-evaluator regressions.
"""
import argparse
import hashlib
import importlib.util
import json
import math
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PARENT_SHA = "bb597e5edb3805c53ee61604bc38eeba014796751964f642621e8429774d5de7"
EVAL_BLOB = "2313cc9a8b98181788880fd58e14a7c5cf1bf9b8"
TARGET = "FH-32D51E0B"
VERSION = "1.2.1-e-review"
PART_SHAS = [
    "f8a46a147216bd89e86cab5ccb685f0349a3519d",
    "897a4ab6f43f8810c0daff33b180e85a28bdbe12",
    "94a1fdb1669ceac16c737e9958885460d4be4f97",
    "9ba66364efcd5af2ef23630d8113f625ecb3832f",
    "d0a93721a9d5e6173d94ff5e1e9798c1c0c9a8b9",
    "4539a1ba6d69858d78a60686f26256ca398346be",
    "16041c98671175b4553d74a87af6e4161918f6b0",
    "29138974c6f5a5fede393907ae5d8dfb8311a87e",
]


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def git_blob_sha(data):
    return hashlib.sha1(("blob %d\0" % len(data)).encode() + data).hexdigest()


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def dump(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8")


def readl(path):
    return [json.loads(x) for x in path.read_bytes().splitlines() if x.strip()]


def verify_checksums(root):
    rows = (root / "SHA256SUMS").read_text(encoding="utf-8").splitlines()
    listed = set()
    for row in rows:
        digest, path = row.split("  ", 1)
        require(path not in listed and not Path(path).is_absolute()
                and ".." not in Path(path).parts, "invalid checksum path")
        listed.add(path)
        require(sha256((root / path).read_bytes()) == digest,
                "checksum mismatch: " + path)
    require(listed == {p.relative_to(root).as_posix()
                       for p in root.rglob("*") if p.is_file()
                       and p.name != "SHA256SUMS"}, "checksum coverage mismatch")


def parent_bytes(parent_zip):
    if parent_zip:
        data = parent_zip.read_bytes()
    else:
        parts = []
        for i, expected in enumerate(PART_SHAS):
            raw = (ROOT.parent / "v1.2" / "parts" / ("part-%02d.bin" % i)).read_bytes()
            require(git_blob_sha(raw) == expected, "parent part mismatch: " + str(i))
            parts.append(raw)
        data = b"".join(parts)
    require(len(data) == 3436756 and sha256(data) == PARENT_SHA,
            "not the exact frozen v1.2 archive")
    return data


def replace_rows(path, id_key, before, after):
    """Preserve the exact bytes of every non-target JSONL record."""
    original = path.read_bytes().splitlines(keepends=True)
    old = {r[id_key]: r for r in before}
    new = {r[id_key]: r for r in after}
    require(set(old) == set(new), "replacement IDs changed")
    seen = set()
    output = []
    for raw in original:
        if not raw.strip():
            output.append(raw)
            continue
        obj = json.loads(raw)
        ident = obj[id_key]
        if ident not in old:
            output.append(raw)
            continue
        require(ident not in seen and obj == old[ident], "parent row mismatch: " + ident)
        require(obj["match_id"] == TARGET and new[ident]["match_id"] == TARGET,
                "attempt to alter another match")
        seen.add(ident)
        output.append((json.dumps(new[ident], ensure_ascii=False, separators=(",", ":"))
                       + "\n").encode("utf-8"))
    require(seen == set(old), "target rows missing")
    path.write_bytes(b"".join(output))
    return len(seen)


def source_checks(root, patch):
    events = readl(root / "atomic_events.jsonl")
    by = {a["event_id"]: a for a in events}
    require(len(events) == len(by) == 24626, "atomic count or identity mismatch")
    for atom in patch["supporting_atoms"]:
        require(by.get(atom["event_id"]) == atom, "supporting atom changed")
    nonlive = [a for a in events if a["match_id"] == TARGET and
               (a.get("broadcast_context", {}).get("broadcast_phase") != "LIVE"
                or a.get("broadcast_context", {}).get("is_replay")
                or a.get("broadcast_context", {}).get("is_slow_motion"))]
    for story in patch["after_stories"]:
        require(story["match_id"] == TARGET
                and story["label_status"] == "provisional_source_grounded_story"
                and story["first_live_verified"] is False
                and story["is_benchmark_gold"] is False, "unsafe annotation status")
        segs = story["segments"]
        require(len({s["segment_id"] for s in segs}) == len(segs), "duplicate segment ID")
        for i, s in enumerate(segs, 1):
            require(s["order"] == i and s["start_sec"] < s["end_sec"],
                    "invalid chronology")
            if i > 1:
                require(segs[i-2]["end_sec"] <= s["start_sec"], "overlapping physical segments")
            require(bool(s["event_ids"]) and len(set(s["event_ids"])) == len(s["event_ids"]),
                    "invalid event list")
            for eid in s["event_ids"]:
                a = by[eid]
                phase = a["broadcast_context"]
                require(a["match_id"] == TARGET and a["video_id"] == s["video_id"]
                        and phase["broadcast_phase"] == "LIVE"
                        and not phase["is_replay"] and not phase["is_slow_motion"]
                        and a["start_sec"] == s["start_sec"] and a["end_sec"] == s["end_sec"],
                        "unbound/non-live or non-native material: " + eid)
            # Retain the distinction between no known overlap and first-live proof.
            require(not any(a["video_id"] == s["video_id"]
                            and max(a["start_sec"], s["start_sec"]) <
                                min(a["end_sec"], s["end_sec"]) for a in nonlive),
                    "known non-live source overlap: " + s["segment_id"])
    return {"atomic_events": len(events), "e_atoms": sum(a["match_id"] == TARGET for a in events),
            "active_nonlive_overlap": 0, "all_repaired_segments_exact_native_windows": True,
            "first_live_visually_verified": False}


def regress(root):
    path = root / "eval_v2" / "evaluate.py"
    require(git_blob_sha(path.read_bytes()) == EVAL_BLOB, "frozen evaluator drift")
    spec = importlib.util.spec_from_file_location("fanedit_frozen_eval", path)
    mod = importlib.util.module_from_spec(spec)
    sys.dont_write_bytecode = True
    spec.loader.exec_module(mod)
    results = {}
    for task in ("causal", "story"):
        ref = mod.read(root / (task + "_chains.jsonl"))
        for exclude in (False, True):
            for name, preds in (("self", ref), ("empty", []), ("duplicate", ref + ref)):
                x = mod.evaluate(root, task, preds, exclude_known_dev=exclude)
                require(x["matches"] == (78 if exclude else 84), "development subset mismatch")
                expected = {"self": 1.0, "empty": 0.0, "duplicate": 2/3}[name]
                for t in mod.THRESHOLDS:
                    y = x["by_threshold"][str(t)]
                    score = y["f1"] if task == "causal" else y["segment"]["f1"]
                    require(math.isclose(score, expected, abs_tol=1e-10), "regression F1 mismatch")
                    if task == "story":
                        require(math.isclose(y["story_recall"], 0 if name == "empty" else 1,
                                             abs_tol=1e-10), "story recall mismatch")
                if task == "story":
                    require(math.isclose(x["miou"], {"self": 1, "empty": 0, "duplicate": .5}[name],
                                         abs_tol=1e-10), "mIoU mismatch")
                    require(math.isclose(x["event_f1"], expected, abs_tol=1e-10), "event F1 mismatch")
                key = f'{task}_{"exclude6" if exclude else "all84"}_{name}'
                results[key] = x
                print(key, "PASS")
    require(len(results) == 12, "regression coverage")
    return {"status": "PASS", "evaluator_git_blob_sha": EVAL_BLOB,
            "cases": len(results), "results": results,
            "note": "Synthetic regression, not model performance. E is a known development match."}


def repair(root, patch):
    verify_checksums(root)
    require(patch["parent_archive_sha256"] == PARENT_SHA and patch["match_id"] == TARGET,
            "patch provenance mismatch")
    before_manifest = load(root / "manifest.json")
    checks = source_checks(root, patch)
    # Snapshot untouched public inputs and labels; no access to agent predictions.
    unchanged_names = ("atomic_events.jsonl", "event_inputs.jsonl", "causal_chains.jsonl",
                       "videos.jsonl", "taxonomy.json", "eval_v2/evaluate.py")
    unchanged = {name: sha256((root / name).read_bytes()) for name in unchanged_names}
    before_stories = readl(root / "story_chains.jsonl")
    before_matches = readl(root / "matches.jsonl")
    require(replace_rows(root / "story_chains.jsonl", "story_id",
                         patch["before_stories"], patch["after_stories"]) == 2,
            "unexpected story changes")
    require(replace_rows(root / "matches.jsonl", "match_id",
                         [patch["before_match"]], [patch["after_match"]]) == 1,
            "unexpected match changes")
    stories = readl(root / "story_chains.jsonl")
    matches = readl(root / "matches.jsonl")
    causal = readl(root / "causal_chains.jsonl")
    videos = readl(root / "videos.jsonl")
    require(len(stories) == len(before_stories) == 172 and len(matches) == len(before_matches) == 84
            and len(causal) == 674 and len(videos) == 105, "dataset counts changed")
    changed_stories = [a["story_id"] for a, b in zip(stories, before_stories) if a != b]
    require(set(changed_stories) == {"ST-053-32D51E0B", "ST-054-32D51E0B"},
            "non-target story drift")
    require([a["match_id"] for a, b in zip(matches, before_matches) if a != b] == [TARGET],
            "non-E match drift")
    nseg = sum(len(s["segments"]) for s in stories)
    ndev = sum(m["development_exposure"] == "known_development" for m in matches)
    require(nseg == 1516 and ndev == 6, "repair counts mismatch")
    require(all(sha256((root / name).read_bytes()) == digest for name, digest in unchanged.items()),
            "immutable input drift")
    # All 84 matches and the strict source-bound reference schema are checked
    # by the real frozen evaluator through self/empty/duplicate regressions.
    regression = regress(root)
    dump(root / "review" / "eval_v2_v121_e_review_regression.json", regression)
    dump(root / "review" / "E_annotation_repair.json", patch)
    dump(root / "review" / "v1_2_parent_manifest.json", before_manifest)
    counts = {**before_manifest["counts"], "story_segments": nseg,
              "known_development_matches": ndev, "optional_exclude_known_dev_matches": 84-ndev}
    checks.update({"changed_story_ids": changed_stories, "changed_match_ids": [TARGET],
                   "non_E_record_values_unchanged": True, "immutable_files_sha256": unchanged,
                   "eval_v2_regression_cases": 12, "eval_v2_status": "PASS",
                   "counts": counts, "full_video_verified": False})
    dump(root / "review" / "E_repair_validation.json", checks)
    manifest = dict(before_manifest)
    manifest.update(version=VERSION, status="V1_2_1_E_REVIEW_CANDIDATE",
                    parent_v1_2_archive_sha256=PARENT_SHA, counts=counts,
                    annotation_gold_verified=False, full_video_verified=False,
                    eval_v2_regression="PASS_12_CASES_EXACT_FROZEN_BLOB",
                    eval_v2_regression_cases=12,
                    local_reference_validity_check=checks,
                    formal_eval_eligible=False,
                    formal_eval_scope="Post-development annotation review candidate. Use the original frozen version for existing reported comparisons; approve a common revision before rerunning all methods. Excluding six known development matches is not a certified held-out split.",
                    notes=list(before_manifest.get("notes", [])) + [
                        "Historical v1.2 notes above describe the parent only.",
                        "E: ST-053 5 to 10 segments; ST-054 10 to 12. Only native source event windows and original event IDs used; no new atom or short-chain label.",
                        "E was reviewed after Agent development. Source annotations, not generated EDLs, supply the replacement segments. E is marked known_development; 78-match optional subset.",
                        "New full-archive frozen evaluator regression passed. This is not model performance or full visual verification."])
    dump(root / "manifest.json", manifest)
    dump(root / "summary.json", manifest)
    validation = load(root / "validation.json")
    validation.pop("non_D_record_values_unchanged", None)
    validation.update(counts={**validation["counts"], "story_segments": nseg,
                              "known_development_matches": ndev},
                      non_E_record_values_unchanged=True, eval_v2_regression_cases=12,
                      eval_v2_status="PASS", formal_eval_eligible=False,
                      full_video_verified=False)
    dump(root / "validation.json", validation)
    old_readme = (root / "README.md").read_text(encoding="utf-8")
    (root / "README.md").write_text(
        "# FanEdit Benchmark84 v1.2.1-E-review\n\n"
        "E-only post-development annotation review candidate. 84 matches, 105 videos, "
        "24,626 atoms, 674 causal chains, 172 stories, 1,516 story segments. "
        "ST-053 and ST-054 repaired; E is now known_development (six total). "
        "Original v1.2 remains frozen. The optional development-excluded subset contains 78 "
        "matches and is not certified held-out. Use a single approved reference version for "
        "all methods. The frozen evaluator passed 12 synthetic regression cases. "
        "No first-live or gold certification.\n\n## Historical parent README\n\n"
        + old_readme, encoding="utf-8")
    with (root / "TEST_LOG.txt").open("a", encoding="utf-8") as f:
        f.write("\nE review: exact parent checksum verified; two story rows and one match "
                "exposure row changed; 12 frozen evaluator regressions PASS; HTTP=0.\n")
    paths = sorted(p for p in root.rglob("*") if p.is_file() and p.name != "SHA256SUMS")
    (root / "SHA256SUMS").write_text("".join(
        f"{sha256(p.read_bytes())}  {p.relative_to(root).as_posix()}\n" for p in paths),
        encoding="utf-8")
    verify_checksums(root)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--parent-zip", type=Path)
    parser.add_argument("--out", type=Path, default=ROOT / "FanEdit_Benchmark84_v1.2.1-E-review.zip")
    args = parser.parse_args()
    out = args.out.resolve()
    require(not out.exists(), "refuse to overwrite output")
    patch = load(ROOT / "E_annotation_repair.json")
    with tempfile.TemporaryDirectory() as d:
        tmp = Path(d)
        parent = tmp / "parent.zip"
        parent.write_bytes(parent_bytes(args.parent_zip))
        root = tmp / "data"
        with zipfile.ZipFile(parent) as z:
            require(z.testzip() is None, "invalid parent archive CRC")
            require(all(not Path(n).is_absolute() and ".." not in Path(n).parts
                        for n in z.namelist()), "invalid parent archive path")
            z.extractall(root)
        repair(root, patch)
        out.parent.mkdir(parents=True, exist_ok=True)
        temp_out = out.with_suffix(out.suffix + ".tmp")
        try:
            with zipfile.ZipFile(temp_out, "w", compression=zipfile.ZIP_DEFLATED,
                                 compresslevel=9) as z:
                for p in sorted(root.rglob("*")):
                    if p.is_file():
                        info = zipfile.ZipInfo(p.relative_to(root).as_posix(), (2026,12,1,0,0,0))
                        info.compress_type = zipfile.ZIP_DEFLATED
                        info.external_attr = 0o100644 << 16
                        z.writestr(info, p.read_bytes(), compresslevel=9)
            with zipfile.ZipFile(temp_out) as z:
                require(z.testzip() is None, "output archive CRC failed")
            temp_out.replace(out)
        finally:
            if temp_out.exists():
                temp_out.unlink()
    print("Verified build:", out, "SHA256:", sha256(out.read_bytes()))


if __name__ == "__main__":
    main()
