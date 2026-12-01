"""Apply explicit human event-semantic corrections in a derived development copy.

Never import human chain membership, fabricate clip boundaries, or mark a
source as automatically first-live verified. Review intervals are evidence
for observation, not executable editing windows.
"""
import argparse
import hashlib
import json
from copy import deepcopy
from pathlib import Path
from template_graph import check, number

SCHEMA = "sportscausal_human_source_event_review_v1"


def sha_bytes(data):
    return hashlib.sha256(data).hexdigest()


def git_blob(data):
    return hashlib.sha1(("blob %d\0" % len(data)).encode()+data).hexdigest()


def apply(doc, review, *, source_events_git_blob, source_video_sha256):
    check(review.get("schema")==SCHEMA, "unknown source-review schema")
    check(review.get("input_tier")=="HUMAN_ATOM_ENRICHED_DEV", "review tier mismatch")
    check(review.get("source_events_git_blob")==source_events_git_blob,
          "review bound to different source event file")
    check(review.get("source_video_sha256")==source_video_sha256,
          "review bound to different video")
    check(review.get("release_authorized") is False, "unsafe review status")
    out=deepcopy(doc)
    by={a["event_id"]:a for a in out["events"]}
    check(len(by)==len(out["events"]), "duplicate event IDs")
    seen=set()
    changes=[]
    for r in review["records"]:
        eid=r["event_id"]
        check(eid not in seen and eid in by, "duplicate/missing reviewed event")
        seen.add(eid)
        a=by[eid]
        check(a.get("event_type")=="Goal" and a.get("media_time")==r["original_media_time"]
              and a.get("notes")==r["original_notes"], "reviewed event drift")
        m=a["media_time"]
        w=r["reviewed_observation_interval_sec"]
        check(isinstance(w,list) and len(w)==2 and all(number(x) for x in w)
              and 0<=w[0]<w[1] and w[0]<=m["event_time_sec"]<=w[1]
              and m["event_time_sec"]==r["source_action_t_sec"], "invalid observation binding")
        check(r.get("human_no_replay_reported") is True
              and r.get("automatic_first_live_verified") is False
              and r.get("exact_edit_boundary_confirmed") is False,
              "review does not authorize boundary or automatic verification")
        check(a.get("video_context",{}).get("broadcast_phase")=="LIVE"
              and not a.get("video_context",{}).get("is_replay")
              and not a.get("video_context",{}).get("is_slow_motion"),
              "non-live event requires separate source correction")
        status=r["human_disposition"]
        check(status in {"VALID_GOAL","CANCELLED_OFFSIDE"}, "unsupported human disposition")
        if status=="VALID_GOAL":
            # Beneficiary from score path is not evidence of the executor.
            check(r["score_before"]!=r["score_after"], "valid goal without score change")
            continue
        check(r["score_before"]==r["score_after"] and r.get("score_beneficiary") is None,
              "cancelled goal cannot increment score")
        note=(a.get("notes") or "").strip()
        corrected=(note+"；" if note else "")+"越位在先，进球取消（人工源视频核验）"
        a["notes"]=corrected
        changes.append({"event_id":eid,"field":"notes","before":note,"after":corrected})
    check(len(doc["events"])==len(out["events"]), "event cardinality drift")
    return out, {"status":"HUMAN_REVIEW_OVERLAY_APPLIED","changes":changes,
                 "n_reviewed":len(seen),"input_tier":"HUMAN_ATOM_ENRICHED_DEV",
                 "source_events_git_blob":source_events_git_blob,
                 "source_video_sha256":source_video_sha256,
                 "windows_changed":False,"automatic_first_live_verified":False,
                 "release_authorized":False,"http_calls":0}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--events",type=Path,required=True)
    p.add_argument("--review",type=Path,required=True)
    p.add_argument("--source-video-sha256",required=True)
    p.add_argument("--out-dir",type=Path,required=True)
    a=p.parse_args()
    raw=a.events.read_bytes()
    review=json.loads(a.review.read_text(encoding="utf-8"))
    out,report=apply(json.loads(raw),review,source_events_git_blob=git_blob(raw),
                     source_video_sha256=a.source_video_sha256)
    a.out_dir.mkdir(parents=True,exist_ok=False)
    def dump(name,value):
        path=a.out_dir/name
        path.write_text(json.dumps(value,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
        return path
    path=dump("events_reviewed.json",out)
    report.update(source_events_sha256=sha_bytes(raw),
                  reviewed_events_sha256=sha_bytes(path.read_bytes()),
                  review_sha256=sha_bytes(a.review.read_bytes()))
    dump("review_overlay_report.json",report)


if __name__=="__main__":
    main()
