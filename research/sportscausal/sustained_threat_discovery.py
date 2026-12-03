"""Single-side sustained threat discovery over frozen R2a.4 evidence.

A maximal observed same-team attack run is not continuous possession.
Require repeated independent physical episodes and at least two dangerous
threat beats. Opposing attempts, ambiguous overlap, explicit phase ends
and adverse/unresolved score outcomes break runs, rather than being hidden.
Score beneficiaries never supply attacking actors. No references or API.
"""
import argparse
from copy import deepcopy
import hashlib
from pathlib import Path
from layered_phase_discovery import physical_beats, _windows, _ordered_ids
from r2bc_patterns import validate_sources
from template_graph import check,read,write

SCHEMA="sportscausal_sustained_threat_discovery_v1"
SIDES={"team_1","team_2"}

def _boundary(a):
    if a.get("broadcast_phase")!="LIVE" or a.get("enrichment_provenance"):
        return False
    return a.get("type") in {"Half_time","Full_time"}

def discover(e,graph,bundle,score,*,allow_dev=False):
    validate_sources(e,graph,bundle,score)
    check(allow_dev or e["input_tier"] in {"RAW_EVENTS_ONLY","INDEPENDENT_ATOMIC_ANNOTATED"},
          "development input requires explicit opt-in")
    beats=physical_beats(e,bundle)
    # Preserve a source-grounded woodwork result not yet represented by
    # the shared R1 strict-threat vocabulary. Only upgrade a role-bound
    # attacking episode containing a Shot with explicit Hit_Frame result.
    # Never change the upstream episode bundle or historical templates.
    for b in beats:
        hits=[]
        if b["actor"] in SIDES and not b.get("order_ambiguous"):
            for ep in b["source_episodes"]:
                for eid in ep["event_ids"]:
                    a=e["atoms"][eid]
                    if a.get("type")=="Shot" and "Hit_Frame" in a.get("attributes",{}).get("Shot_Result",[]):
                        hits.append(eid)
        if hits:
            b["grade"]="strict_threat"
            b["local_woodwork_witness_ids"]=_ordered_ids(e,hits)
    boundaries=sorted([a for a in e["atoms"].values() if _boundary(a)],key=lambda a:a["t"])
    outcomes=[deepcopy(x) for x in bundle["episodes"] if x["predicate"]=="scoring_outcome"]
    for x in outcomes:
        check(x["media_windows"]==_windows(e,x["event_ids"]),"invalid score context source")
    # A score confirmation is not a clip. Keep localized outcomes as
    # context; use only an independently bound action time as a barrier.
    def intervening(a,b):
        lo,hi=a["span"][1],b["span"][0]
        phase=[x["event_id"] for x in boundaries if lo<=x["t"]<=hi]
        adverse=[x["episode_id"] for x in outcomes if x["actor"]!=a["actor"] and
                 lo<=x["anchor_t"]<=hi]
        return phase,adverse
    runs=[]; current=[]; barriers=[]
    for b in beats:
        if b["actor"] not in SIDES or b.get("order_ambiguous") or len(b["media_windows"])!=1:
            if current:runs.append(current)
            current=[]
            barriers.append({"beat_id":b["beat_id"],"reason":"ambiguous_or_disjoint_attack_material"})
            continue
        # A beat that overlaps a phase-end marker is not a clean attack.
        if any(b["span"][0]<x["window"][1] and x["window"][0]<b["span"][1] for x in boundaries):
            if current:runs.append(current)
            current=[];barriers.append({"beat_id":b["beat_id"],"reason":"phase_boundary_overlap"})
            continue
        if current:
            a=current[-1]
            phase,adverse=intervening(a,b)
            if a["actor"]!=b["actor"] or phase or adverse:
                barriers.append({"from":a["beat_id"],"to":b["beat_id"],"opposing_attempt":a["actor"]!=b["actor"],
                                 "phase_boundary_event_ids":phase,"adverse_score_episode_ids":adverse})
                runs.append(current);current=[]
        current.append(b)
    if current:runs.append(current)
    candidates=[]; diagnostics=[]
    for run in runs:
        lo,hi=run[0]["span"][0],run[-1]["span"][1];actor=run[0]["actor"]
        ids=_ordered_ids(e,[i for b in run for i in b["event_ids"]])
        strict=[b["beat_id"] for b in run if b["grade"]=="strict_threat"]
        used=set(ids)
        context=_ordered_ids(e,[i for i,a in e["atoms"].items() if i not in used and
                              a["broadcast_phase"]=="LIVE" and lo<=a["t"]<=hi])
        score_context=[deepcopy(x) for x in outcomes if lo<=x["anchor_t"]<=hi]
        # Do not silently absorb an adverse outcome into an attack beat,
        # even if episode membership/overlap prevented a gap barrier.
        adverse=[x["episode_id"] for x in score_context if x["actor"]!=actor]
        row={"subjects":[actor],"beat_ids":[b["beat_id"] for b in run],
             "strict_beat_ids":strict,"n_independent_beats":len(run),"n_strict_threat_beats":len(strict),
             "observed_interval":[lo,hi],"event_ids":ids,"unselected_context_event_ids":context,
             "localized_score_context":score_context,"adverse_score_context_ids":adverse,
             "phase_semantics":"observed_same_team_attack_sequence_not_continuous_possession",
             "causal_verified":False,"first_live_verified":False,"quality_verified":False,"release_authorized":False}
        if len(strict)>=2 and not adverse:
            row["candidate_id"]="sustained_threat:"+str(len(candidates)+1)
            candidates.append(row)
        else:
            row["reason"]="adverse_score_context" if adverse else "fewer_than_two_independent_strict_threats"
            diagnostics.append(row)
    return {"schema":SCHEMA,"template_id":"sustained_threat","category":"攻防战术故事链",
            "subtype":"一方连续威胁","video_id":e["video_id"],"input_tier":e["input_tier"],
            "status":("CANDIDATE_READY_DEV" if e["input_tier"] not in {"RAW_EVENTS_ONLY","INDEPENDENT_ATOMIC_ANNOTATED"}
                       else "CANDIDATE_READY") if candidates else "NO_SUPPORTED_THREAT_RUN",
            "physical_beats":beats,"candidates":candidates,"diagnostics":diagnostics,
            "barriers":barriers,"phase_boundary_event_ids":[x["event_id"] for x in boundaries],
            "reference_used":False,"http_calls":0,"first_live_verified":False,"quality_verified":False,
            "release_authorized":False}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("evidence","graph","episodes","score","out-dir"):
        p.add_argument("--"+k,required=True,type=Path)
    p.add_argument("--allow-dev",action="store_true")
    a=p.parse_args();paths=(a.evidence,a.graph,a.episodes,a.score)
    d=discover(*(read(x) for x in paths),allow_dev=a.allow_dev)
    d["input_sha256"]={str(x):hashlib.sha256(x.read_bytes()).hexdigest() for x in paths}
    a.out_dir.mkdir(parents=True,exist_ok=False)
    write(a.out_dir/"discovery.json",d)
    print(d["status"],[(x["candidate_id"],x["subjects"],x["n_independent_beats"],x["n_strict_threat_beats"]) for x in d["candidates"]])

if __name__=="__main__":main()
