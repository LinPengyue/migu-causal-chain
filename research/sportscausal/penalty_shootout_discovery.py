"""J0/J1: independent shootout state and source annotation preflight.

The shootout is not an extension of the regular/extra-time scoreboard.
Do not use a reference story, public kick list, or EOF as source evidence.
Source audit never promotes an annotation candidate to a completed kick.
Rule engine accepts only adjudicated, ordered kicks (retakes are not two
completed attempts). Source-specific phase/actor/outcome normalization is a
subsequent gate. IFAB Law 10: alternating kicks, early clinch, sudden death.
"""
from copy import deepcopy
import argparse
import re
from pathlib import Path
from template_graph import check,number,read,write
from semantic_normalization import Roles,resolve
from story_materializer import windows_for

SIDES=("team_1","team_2")
OUTCOMES={"scored","saved","missed","forfeited"}
SHOOTOUT=re.compile(r"点球大战|点球决胜|互射点球|互罚点球|penalty[ _-]*shoot[ _-]*out|kicks from the penalty mark",re.I)
PENALTY=re.compile(r"点球|十二码|penalty|spot[ _-]*kick",re.I)
RETAKE=re.compile(r"重罚|重新主罚|重新罚|重新踢|retake|retaken",re.I)
END_MARKER=re.compile(r"加时赛(?:结束|终场)|全场(?:比赛)?结束|比赛结束|终场|full[ _-]*time|extra[ _-]*time",re.I)
CELEBRATION=re.compile(r"庆祝|欢呼|冲入场|celebrat",re.I)
SCORE=re.compile(r"\s*(\d+)\s*[:：]\s*(\d+)\s*")

def state_winner(goals,kicks,quota=5):
    """Winner after an adjudicated kick; no assumption about the first side."""
    a,b=SIDES
    if max(kicks.values())<=quota:
        for x,y in ((a,b),(b,a)):
            if goals[x]>goals[y]+quota-kicks[y]:
                return x
    if kicks[a]==kicks[b] and kicks[a]>=quota and goals[a]!=goals[b]:
        return a if goals[a]>goals[b] else b
    return None

def reconstruct(kicks,*,quota=5):
    """Deterministic rules over a source-bound adjudicated attempt ledger.

    This is not an event recognizer. Each completed attempt is one ordered
    source action with an explicit side and result. Incomplete ledgers block;
    no missing attempt is filled from alternation or the final scoreboard.
    """
    check(quota==5,"unsupported competition kick quota")
    goals=dict.fromkeys(SIDES,0);counts=dict.fromkeys(SIDES,0)
    rows=[];seen=set();winner=None;previous=None;last_t=-1.
    for i,k in enumerate(kicks,1):
        check(winner is None,"attempt after mathematical decision")
        check(k.get("side") in SIDES and k.get("outcome") in OUTCOMES,
              "unknown adjudicated kick side/outcome")
        check(k.get("adjudicated") is True,"unadjudicated or retake attempt")
        ids=k.get("event_ids")
        check(isinstance(ids,list) and bool(ids) and all(isinstance(x,str) and x for x in ids)
              and len(ids)==len(set(ids)) and not seen.intersection(ids),"duplicate/missing source attempt identity")
        t=k.get("action_t_sec")
        check(number(t) and t>last_t,"nonchronological kick ledger")
        side=k["side"]
        check(side!=previous,"nonalternating completed attempts")
        before=deepcopy(goals);counts[side]+=1
        goals[side]+=int(k["outcome"]=="scored")
        winner=state_winner(goals,counts,quota)
        rows.append({**deepcopy(k),"attempt_index":i,"team_attempt_index":counts[side],
                     "shootout_score_before":before,"shootout_score_after":deepcopy(goals),
                     "attempts_after":deepcopy(counts),"decisive":winner is not None,
                     "winner_if_decided":winner})
        seen.update(ids);previous=side;last_t=t
    return {"schema":"sportscausal_shootout_state_v1",
            "status":"DECIDED" if winner else "INCOMPLETE",
            "winner":winner,"shootout_score":goals,"attempt_counts":counts,
            "decisive_attempt_index":len(rows) if winner else None,
            "attempts":rows,"first_live_verified":False,"release_authorized":False}

def audit(evidence):
    """Inventory all native atoms; extract *candidate* penalty and phase rows.

    Never infer the phase from a late timestamp or a penalty keyword alone.
    Keep both ordinary-score annotations and possible shootout markers verbatim.
    A marker can be retrospective commentary, not a certified phase boundary.
    """
    check(evidence.get("schema")=="sportscausal_evidence_v2","expected Stage 1.2 evidence")
    check(evidence.get("input_tier") in {"RAW_EVENTS_ONLY","INDEPENDENT_ATOMIC_ANNOTATED","HUMAN_ATOM_ENRICHED_DEV"},
          "unsupported evidence input tier")
    check(number(evidence.get("duration_sec")) and evidence["duration_sec"]>0,"missing source duration")
    roles=Roles(evidence.get("teams"));rows=[];penalties=[];markers=[];score_rows=[];nonlive=[]
    for eid,a in sorted(evidence["atoms"].items(),key=lambda p:(p[1]["t"],p[0])):
        check(eid==a.get("event_id"),"atom identity mismatch")
        note=" ".join(str(a.get(k) or "") for k in ("type","type_zh","label","notes","description"))
        attrs=a.get("attributes") or {}
        text=note+" "+str(attrs)
        score=deepcopy(a.get("scores"))
        row={"event_id":eid,"t":a["t"],"window":deepcopy(a["window"]),
             "type":a.get("type"),"type_zh":a.get("type_zh"),"label":a.get("label"),
             "notes":a.get("notes"),"description":a.get("description"),
             "attributes":deepcopy(attrs),"scores":score,"broadcast_phase":a.get("broadcast_phase"),
             "enrichment_provenance":a.get("enrichment_provenance"),
             "shootout_text":bool(SHOOTOUT.search(text)),"penalty_text":bool(PENALTY.search(text)),
             "retake_text":bool(RETAKE.search(text)),
             "end_marker_text":bool(END_MARKER.search(text)) or a.get("type")=="Full_time",
             "celebration_text":bool(CELEBRATION.search(text))}
        if row["broadcast_phase"]=="LIVE":
            windows_for(evidence,[eid])
        else:
            nonlive.append(eid)
        if row["penalty_text"] or row["shootout_text"] or row["retake_text"]:
            row["attribute_actor_claims"]=resolve(roles.claims(a,["BallController_team","BallController_player","Related_Player"]))
            penalties.append(deepcopy(row))
        if row["shootout_text"] or row["end_marker_text"] or row["celebration_text"]:
            markers.append(deepcopy(row))
        if score and score.get("score_recognition") is not None:
            score_rows.append({"event_id":eid,"t":a["t"],"raw_score":score["score_recognition"],
                               "score_reason":score.get("score_recognition_reason"),
                               "score_domain":"UNRESOLVED","broadcast_phase":a.get("broadcast_phase")})
        rows.append(row)
    return {"schema":"sportscausal_shootout_source_audit_v1","status":"SOURCE_INVENTORY_READY",
            "video_id":evidence["video_id"],"input_tier":evidence["input_tier"],
            "teams":deepcopy(evidence.get("teams")),"n_atoms":len(rows),
            "penalty_candidates":penalties,"phase_marker_candidates":markers,
            "raw_score_observations":score_rows,"nonlive_event_ids":nonlive,"all_atoms":rows,
            "phase_boundary_verified":False,"attempt_ledger_verified":False,
            "first_live_verified":False,"quality_verified":False,"release_authorized":False,
            "http_calls":0}

def bind_completed_ledger(evidence,phase,attempts,*,allow_dev=False):
    """Source identity gate for an independently adjudicated attempt ledger.

    Phase and outcome provenance are explicit upstream inputs, not generated
    by this function. No reference stories or public kick results permitted.
    Do not call this automatic recognition or first-live verification.
    """
    check(allow_dev or evidence["input_tier"] in {"RAW_EVENTS_ONLY","INDEPENDENT_ATOMIC_ANNOTATED"},
          "development input requires explicit opt-in")
    check(phase.get("video_id")==evidence["video_id"],"phase source mismatch")
    check(phase.get("basis") in {"explicit_native_phase_annotation","independently_reviewed_source_video"},
          "unverified phase provenance")
    check(phase.get("is_benchmark_gold") is not True,"reference phase prohibited")
    if phase["basis"]=="independently_reviewed_source_video":
        check(allow_dev,"human video phase review is development-only")
    start,end=phase["start_sec"],phase["end_sec"]
    check(number(start) and number(end) and 0<=start<end<=evidence["duration_sec"],"invalid shootout phase")
    pre=evidence["atoms"][phase["pre_shootout_score_event_id"]]
    check(pre["broadcast_phase"]=="LIVE" and pre["t"]<start,"invalid pre-shootout score witness")
    raw=(pre.get("scores") or {}).get("score_recognition")
    m=SCORE.fullmatch(raw or "") if isinstance(raw,str) else None
    check(m and m[1]==m[2] and raw==phase["pre_shootout_score"],"missing independent tied match score")
    marker=evidence["atoms"][phase["phase_marker_event_id"]]
    check(marker["broadcast_phase"]=="LIVE" and marker["window"][0]<=start<=marker["window"][1],
          "shootout phase marker not bound to source")
    if phase["basis"]=="explicit_native_phase_annotation":
        check(SHOOTOUT.search(" ".join(str(marker.get(k) or "") for k in ("type","type_zh","label","notes","description"))),
              "missing explicit shootout marker")
    source_rows=[]
    for k in attempts:
        check(k.get("is_benchmark_gold") is not True,"reference attempt prohibited")
        check(k.get("basis") in {"explicit_native_adjudicated_attempt","independently_reviewed_source_video"},
              "unverified attempt provenance")
        if k["basis"]=="independently_reviewed_source_video":
            check(allow_dev,"human outcome review is development-only")
        check(k.get("action_event_id") in k.get("event_ids",[]),"missing action identity")
        a=evidence["atoms"][k["action_event_id"]]
        check(a["t"]==k["action_t_sec"],"action timestamp mismatch")
        check(start<=a["t"]<=end,"attempt outside shootout phase")
        windows=windows_for(evidence,k["event_ids"])
        check(all(start<=x["window"][0]<x["window"][1]<=end for x in windows),
              "attempt window crosses phase boundary")
        # An explicit ledger is an upstream normalization contract; retain
        # source claim text so future audits can validate semantic extraction.
        check(isinstance(k.get("source_claim"),str) and k["source_claim"].strip(),"missing adjudication claim")
        if k["basis"]=="explicit_native_adjudicated_attempt":
            check(any(k["source_claim"] in str(evidence["atoms"][i].get("notes") or "")
                      for i in k["event_ids"]),"native outcome claim not found")
        source_rows.append({**deepcopy(k),"media_windows":[x["window"] for x in windows]})
    result=reconstruct(source_rows)
    result.update(video_id=evidence["video_id"],input_tier=evidence["input_tier"],
                  match_score_before_shootout=raw,phase=deepcopy(phase),
                  ledger_basis="upstream_explicit_adjudication_not_automatic_recognition",
                  http_calls=0)
    return result

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--evidence",required=True)
    p.add_argument("--out-dir",required=True)
    a=p.parse_args()
    result=audit(read(a.evidence))
    out=Path(a.out_dir);out.mkdir(parents=True,exist_ok=False)
    write(out/"SOURCE_AUDIT.json",result)
    write(out/"SUMMARY.json",{**{k:v for k,v in result.items() if k not in
        {"all_atoms","penalty_candidates","phase_marker_candidates","raw_score_observations"}},
          "n_penalty_candidates":len(result["penalty_candidates"]),
          "n_phase_marker_candidates":len(result["phase_marker_candidates"]),
          "n_score_observations":len(result["raw_score_observations"]),
          "next_gate":"native_phase_and_attempt_normalization"})
    print(result["status"],result["n_atoms"],len(result["penalty_candidates"]))

if __name__=="__main__":main()
