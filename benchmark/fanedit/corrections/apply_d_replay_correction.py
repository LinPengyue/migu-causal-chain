"""Materialize the reviewed D-source correction over frozen FanEdit v1.1.

Data maintenance only. No prediction input, no event time inference.
Create a separate provisional dataset; preserve the frozen release.
"""
import argparse
import collections
import csv
import hashlib
import json
from pathlib import Path
import shutil


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def rows(path):
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]


def dump(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")


def jsonl(path, values):
    with path.open("w", encoding="utf-8") as f:
        for x in values:
            f.write(json.dumps(x, ensure_ascii=False, allow_nan=False)+"\n")


def apply(base, out, delta):
    assert not out.exists(), "new output directory required"
    checksums = {}
    for line in (base/"SHA256SUMS").read_text().splitlines():
        digest, name = line.split(None,1)
        checksums[name.strip()] = digest
    touched = ("atomic_events.jsonl","event_inputs.jsonl","causal_chains.jsonl",
               "story_chains.jsonl","matches.jsonl","videos.jsonl","manifest.json",
               "quarantine_events.jsonl","quarantine_causal.jsonl","quarantine_story.jsonl",
               "story_evidence_only_chains.jsonl","match_inventory.csv","validation.json")
    for name in touched:
        assert sha(base/name)==checksums[name], ("frozen input hash mismatch",name)
    m,v=delta["match_id"],delta["video_id"]
    bad_e={v+":E:"+x for x in delta["remove_source_event_ids"]}
    bad_c={v+":C:"+x for x in delta["remove_source_chain_ids"]}
    replacements={s["story_id"]:s for s in delta["story_replacements"]}
    holds=set(delta["hold_story_ids"])
    events0=rows(base/"atomic_events.jsonl")
    chains0=rows(base/"causal_chains.jsonl")
    stories0=rows(base/"story_chains.jsonl")
    inputs=rows(base/"event_inputs.jsonl")
    matches=rows(base/"matches.jsonl")
    videos=rows(base/"videos.jsonl")
    removed_e=[x for x in events0 if x["event_id"] in bad_e]
    removed_c=[x for x in chains0 if x["chain_id"] in bad_c]
    removed_s=[x for x in stories0 if x["story_id"] in holds]
    assert {x["event_id"] for x in removed_e}==bad_e
    assert {x["chain_id"] for x in removed_c}==bad_c
    assert {x["story_id"] for x in removed_s}==holds
    assert all(x["match_id"]==m and x["video_id"]==v for x in removed_e+removed_c)
    assert {x["story_id"] for x in stories0 if x["story_id"] in replacements}==set(replacements)
    changed={e["event_id"]:e for e in delta.get("event_replacements",[])}
    added={e["event_id"]:e for e in delta.get("event_additions",[])}
    original_idx={e["event_id"]:e for e in events0}
    assert len(changed)==len(delta.get("event_replacements",[]))
    assert len(added)==len(delta.get("event_additions",[]))
    assert set(changed)<=set(original_idx) and not set(added)&set(original_idx)
    assert not (set(changed)|set(added))&bad_e
    for eid,e in {**changed,**added}.items():
        assert e["match_id"]==m and e["video_id"]==v
        assert e["event_id"]==v+":E:"+e["source_event_id"]
        assert e["broadcast_context"]["broadcast_phase"]=="LIVE"
        assert e["broadcast_context"]["is_replay"] is False
        assert e["start_sec"]<=e["event_time_sec"]<=e["end_sec"]
        review=e["annotation_quality"]["human_review"]
        assert review["source"]=="user_original_match_video_review"
        if eid in changed:
            old=original_idx[eid]
            assert old["type"]==e["type"]=="Shot"
            assert (old["start_sec"],old["end_sec"],old["source_bz_id"])==(e["start_sec"],e["end_sec"],e["source_bz_id"])
            assert old["event_time_sec"]==review["previous_event_time_sec"]
            assert e["event_time_sec"]==review["confirmed_shot_sec"]
        else:
            shot=changed[v+":E:"+review["shot_event_id"]]
            assert e["type"]=="Goal" and e["event_time_sec"]==review["net_sec"]
            assert shot["event_time_sec"]==review["shot_sec"]<review["net_sec"]
            assert (e["start_sec"],e["end_sec"])==(shot["start_sec"],shot["end_sec"])
            assert review["score_basis"]=="human_confirmed_match_state_not_scoreboard_ocr"
            assert e["scores"]["score_recognition"]==review["score_after"]
    for original in stories0:
        if original["story_id"] in replacements:
            replacement=replacements[original["story_id"]]
            assert original["match_id"]==replacement["match_id"]==m
            for s in replacement["segments"]:
                if any({k:z for k,z in s.items() if k!="order"} ==
                       {k:z for k,z in old.items() if k!="order"} for old in original["segments"]):
                    continue
                goal=added.get(v+":E:"+s["source_id"])
                assert goal and s["source_type"]=="source_event", "unreviewed new story segment"
                review=goal["annotation_quality"]["human_review"]
                assert s["event_ids"]==[v+":E:"+review["shot_event_id"],goal["event_id"]]
                assert (s["start_sec"],s["end_sec"])==(goal["start_sec"],goal["end_sec"])
                assert (s["score_before"],s["score_after"])==(review["score_before"],review["score_after"])
            assert [s["order"] for s in replacement["segments"]]==list(range(1,len(replacement["segments"])+1))
            assert len({s["segment_id"] for s in replacement["segments"]})==len(replacement["segments"])
            assert all(a["end_sec"]<=b["start_sec"] for a,b in zip(replacement["segments"],replacement["segments"][1:]))
    events=[changed.get(x["event_id"],x) for x in events0 if x["event_id"] not in bad_e]
    events.extend(added.values())
    # Preserve every other match's original row order; replace only D's event block.
    d_rows=sorted([x for x in events if x["video_id"]==v],key=lambda x:(x["event_time_sec"],x["event_id"]))
    position=next(i for i,x in enumerate(events) if x["video_id"]==v)
    events=[x for x in events if x["video_id"]!=v]
    events[position:position]=d_rows
    chains=[x for x in chains0 if x["chain_id"] not in bad_c]
    stories=[replacements.get(x["story_id"],x) for x in stories0 if x["story_id"] not in holds]
    target=[x for x in inputs if x["video_id"]==v]
    assert len(target)==1 and target[0]["match_id"]==m
    assert {e["event_id"] for e in target[0]["events"]}>=bad_e
    fields=("event_id","type","type_zh","event_time_sec","start_sec","end_sec","attributes","scores","description")
    target[0]["events"]=[{k:e[k] for k in fields} for e in d_rows]
    qe=rows(base/"quarantine_events.jsonl")
    qc=rows(base/"quarantine_causal.jsonl")
    qs=rows(base/"quarantine_story.jsonl")
    qe.extend({"event_id":e["event_id"],"match_id":m,"video_id":v,
               "source_event_id":e["source_event_id"],"reasons":["reviewed_replay_mislabeled_live"]}
              for e in removed_e)
    qc.extend({"match_id":m,"chain_id":x["chain_id"],"source":x["source"],
               "reasons":["replay_or_unknown","not_live_by_metadata"],
               "audit_story_ids":[],"correction_reason":"reviewed_replay_mislabeled_live"}
              for x in removed_c)
    qs.extend({"story_id":x["story_id"],"match_id":m,
               "reasons":[{"reason":"replay_reference_and_missing_first_live_goals",
                           "review_status":"unresolved"}],"original":x}
              for x in removed_s)
    evidence_only=rows(base/"story_evidence_only_chains.jsonl")
    assert not any(x["story_id"] in holds|set(replacements) for x in evidence_only)
    ec=collections.Counter(x["match_id"] for x in chains)
    sc=collections.Counter(x["match_id"] for x in stories)
    for x in matches:
        if x["match_id"]==m:
            x["causal_chain_count"]=ec[m]
            x["story_chain_count"]=sc[m]
            x["development_exposure"]="known_development"
    idx={x["event_id"]:x for x in events}
    cidx={x["chain_id"]:x for x in chains}
    vidx={x["video_id"]:x for x in videos}
    assert len(idx)==len(events) and len(cidx)==len(chains)
    assert len({s["story_id"] for s in stories})==len(stories)
    assert all(x["causal_chain_count"]==ec[x["match_id"]]>0 and
               x["story_chain_count"]==sc[x["match_id"]]>0 for x in matches)
    for x in chains:
        assert all(i in idx and idx[i]["video_id"]==x["video_id"] for i in x["event_ids"])
        assert 0<=x["start_sec"]<x["end_sec"]<=vidx[x["video_id"]]["duration_sec"]
    for s in stories:
        for t in s["segments"]:
            assert all(i in idx and idx[i]["video_id"]==t["video_id"] for i in t["event_ids"])
            assert 0<=t["start_sec"]<t["end_sec"]<=vidx[t["video_id"]]["duration_sec"]
            assert not t.get("source_chain_eligible_for_short_task") or t["causal_chain_id"] in cidx
    assert {e["event_id"] for x in inputs for e in x["events"]}==set(idx)
    assert [x for x in events if x["match_id"]!=m]==[x for x in events0 if x["match_id"]!=m]
    assert [x for x in chains if x["match_id"]!=m]==[x for x in chains0 if x["match_id"]!=m]
    assert [x for x in stories if x["match_id"]!=m]==[x for x in stories0 if x["match_id"]!=m]
    out.mkdir(parents=True)
    for name,values in (("atomic_events.jsonl",events),("event_inputs.jsonl",inputs),
        ("causal_chains.jsonl",chains),("story_chains.jsonl",stories),("matches.jsonl",matches),
        ("quarantine_events.jsonl",qe),("quarantine_causal.jsonl",qc),("quarantine_story.jsonl",qs)):
        jsonl(out/name,values)
    for name in ("videos.jsonl","taxonomy.json","story_evidence_only_chains.jsonl","evaluate.py"):
        shutil.copyfile(base/name,out/name)
    # The frozen release's archive, selftest, examples and raw-chain recount
    # are not copied as if they describe this amended version.
    manifest=read(base/"manifest.json")
    manifest.update(status="PROVISIONAL_PARTIAL_SOURCE_CORRECTION_NOT_GOLD",
        parent_release=delta["base"],correction_match_id=m,
        correction_status=delta["review_status"],atomic_events=len(events),
        causal_chains=len(chains),story_chains=len(stories),
        story_segments=sum(len(x["segments"]) for x in stories),
        causal_category_counts=dict(collections.Counter(x["category"] for x in chains)),
        causal_subtype_counts=dict(collections.Counter(x["subtype"] for x in chains)),
        story_category_counts=dict(collections.Counter(x["category"] for x in stories)),
        story_subtype_counts=dict(collections.Counter(x["subtype"] for x in stories)),
        additional_story_holds=manifest["additional_story_holds"]+len(holds),
        known_development_matches=[x["match_id"] for x in matches if x["development_exposure"]=="known_development"],
        quarantine_causal_rows_all_94_sources=len(qc),
        quarantine_causal_reason_counts=dict(collections.Counter(r for x in qc for r in x["reasons"])),
        reference_errors=[])
    manifest["notes"].append("Frozen source archive hashes are parent provenance, not hashes of amended raw JSON. D has three new goals localized by human original-video review; exact replay links and independent frame-level verification remain pending.")
    dump(out/"manifest.json",manifest)
    validation={"reference_errors":[],"unique_event_ids":len(idx),"unique_chain_ids":len(cidx),
        "all_matches_have_both_tasks":True,"extra_story_issues":[],
        "time_unit":"seconds","video_verified":False,
        "correction_status":delta["review_status"],"removed_events":sorted(bad_e),
        "removed_chains":sorted(bad_c),"held_stories":sorted(holds),
        "revised_stories":sorted(replacements),"corrected_events":sorted(changed),
        "added_events":sorted(added),"other_matches_unchanged":True}
    dump(out/"validation.json",validation)
    dump(out/"source_correction.json",delta)
    with (out/"match_inventory.csv").open("w",encoding="utf-8-sig",newline="") as f:
        keys=["match_id","match_name","causal_chain_count","story_chain_count","development_exposure","evaluation_split"]
        w=csv.DictWriter(f,fieldnames=keys);w.writeheader()
        w.writerows({k:x[k] for k in keys} for x in matches)
    (out/"README.md").write_text(
        "# FanEdit v1.1 D-source replay correction (provisional)\n\n"
        "Derived from frozen v1.1 using source_correction.json. No inferred first-live PTS. "
        "ST-017 and ST-018 remove replay evidence and include three human-localized goal windows. "
        "Original event IDs and source clip boundaries are preserved; exact replay links remain pending. "
        "Original archive, recount, examples and selftest belong to the parent version and "
        "are not represented as amended-version results. Regenerate evaluation selftests "
        "before use. D is known development exposure.\n",encoding="utf-8")
    (out/"SHA256SUMS").write_text("".join(sha(p)+"  "+p.name+"\n"
        for p in sorted(out.iterdir()) if p.is_file()),encoding="utf-8")
    return validation


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--base",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--delta",type=Path,default=Path(__file__).with_name("D_replay_correction_v1.json"))
    a=p.parse_args()
    print(json.dumps(apply(a.base,a.out,read(a.delta)),ensure_ascii=False,indent=2))
