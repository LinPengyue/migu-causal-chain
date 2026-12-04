"""Reference-independent event identity ledger for evaluation only.
Strict native IDs use exact source bz_id + event attributes. Enriched atom
candidates are never certified by time/type alone. No EDL or reference mutation.
"""
import argparse
import json
from collections import Counter, defaultdict
from decimal import Decimal
from pathlib import Path

def audit(fanedit, delivery, enriched):
    atoms=fanedit["atoms"]
    if len({a["video_id"] for a in atoms}) != 1:
        raise ValueError("single video identity required")
    by_bz=defaultdict(list)
    for b in atoms:
        if b.get("source_bz_id"):by_bz[b["source_bz_id"]].append(b)
    raw=delivery["events"]
    raw_counts=Counter(a.get("bz_id") for a in raw if a.get("bz_id"))
    strict,unresolved={},{}
    for a in raw:
        eid=a["event_id"];bz=a.get("bz_id");pool=by_bz.get(bz,[])
        m=[b for b in pool if b["type"]==a["event_type"]
           and b["start_sec"]==a["start_sec"] and b["end_sec"]==a["end_sec"]
           and b["event_time_sec"]==a["event_time_sec"] and b["description"]==a["notes"]
           and all(b["broadcast_context"][k]==a[k] for k in ("broadcast_phase","is_replay","is_slow_motion"))]
        if bz and raw_counts[bz]==1 and len(pool)==len(m)==1:
            strict[eid]=m[0]["event_id"]
        else:unresolved[eid]={"reason":"identity_conflict" if pool else "no_shared_bz_id",
                              "candidate_ids":[b["event_id"] for b in pool]}
    provisional={}
    for a in enriched["events"]:
        if not a.get("enrichment"):continue
        t=Decimal(str(a["media_time"]["event_time_sec"]))
        pool=[b["event_id"] for b in atoms if b["type"]==a["event_type"]
              and abs(Decimal(str(b["event_time_sec"]))-t)<=Decimal("0.005")
              and Decimal(str(b["start_sec"]))<=t<=Decimal(str(b["end_sec"]))
              and all(b["broadcast_context"][k]==a["video_context"][k]
                      for k in ("broadcast_phase","is_replay","is_slow_motion"))]
        provisional[a["event_id"]]={"candidate_ids":pool,"status":"UNVERIFIED",
             "source_event_ids":a["enrichment"].get("source_event_ids",[])}
    return {"schema":"fanedit_cross_version_identity_audit_v1","video_id":fanedit["video_id"],
            "strict_native":strict,"unresolved_native":unresolved,
            "provisional_enriched":provisional,"http_calls":0,
            "source_identity_precondition":"caller verifies video identity and input provenance"}

def diagnostic(edl, ledger, reference_ids):
    ids={i for s in edl if s.get("include_in_cut",True) for i in s.get("event_ids",[])}
    strict={ledger["strict_native"][i] for i in ids if i in ledger["strict_native"]}
    unknown=sorted(ids-set(ledger["strict_native"]))
    cand={v["candidate_ids"][0] for i in unknown
          if len((v:=ledger["provisional_enriched"].get(i,{})).get("candidate_ids",[]))==1}
    refs=set(reference_ids);den=len(ids)+len(refs)
    return {"native_ids":len(ids),"strict_mapped":len(strict),"strict_tp":len(strict&refs),
       "unresolved_ids":unknown,"candidate_additional_tp":len((cand-strict)&refs),
       "strict_credit_f1":2*len(strict&refs)/den if den else None,
       "candidate_credit_f1":2*len((strict|cand)&refs)/den if den else None,
       "event_f1":2*len(strict&refs)/den if den and not unknown else None,
       "status":"STRICT_MAPPED" if not unknown else "UNVERIFIED"}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("fanedit","delivery","enriched","out"):
        p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args()
    result=audit(*(json.loads(x.read_text()) for x in (a.fanedit,a.delivery,a.enriched)))
    with a.out.open("x",encoding="utf-8") as f:json.dump(result,f,ensure_ascii=False,indent=2)
if __name__=="__main__":
    main()
