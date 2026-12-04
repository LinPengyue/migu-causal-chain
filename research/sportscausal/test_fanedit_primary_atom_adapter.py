"""Source conversion invariants, not cross-match visual certification."""
from copy import deepcopy
import pytest
from fanedit_primary_atom_adapter import convert,read_atoms,PUBLIC_TIER
from evidence_representation import build_evidence

def fixture():
    m={"match_id":"m","video_id":"v","teams":{"team_1":{"name":"A"},"team_2":{"name":"B"}},
       "score_side_mapping":{"left":"team_2","right":"team_1"},
       "score_mapping_provenance":"fixture","source_video_sha256":"0"*64,
       "source_identity_provenance":"fixture"}
    a={"match_id":"m","video_id":"v","event_id":"v:E:event_1","source_event_id":"event_1",
       "source_bz_id":"b1","type":"Goal","type_zh":"进球","start_sec":10,
       "end_sec":14,"event_time_sec":12.345,"attributes":{"BallController_team":["team_1"],
       "BallController_player":["team_1_player_9"]},"scores":{"score_recognition":"0:0"},
       "description":"1队9号球员射门得分","broadcast_context":{"broadcast_phase":"LIVE",
       "is_replay":False,"is_slow_motion":False,"replay_of_event_id":None},
       "is_model_target":True,"annotation_quality":{"annotator_confidence":1}}
    return [a],m

def test_exact_source_and_independent_tier():
    atoms,meta=fixture();old=deepcopy((atoms,meta))
    d,l,r=convert(atoms,meta,100,"v.mp4")
    assert (atoms,meta)==old and l["event_1"]["source_atom"]==atoms[0]
    assert l["event_1"]["fanedit_event_id"]=="v:E:event_1"
    row=d["events"][0]
    assert row["media_time"]=={"start_time_sec":10,"end_time_sec":14,"event_time_sec":12.345}
    assert row["attributes"]==atoms[0]["attributes"] and row["scores"]==atoms[0]["scores"]
    assert row["notes"]==atoms[0]["description"] and "enrichment" not in row
    assert r["public_input_tier"]==PUBLIC_TIER and r["n_injected"]==0
    assert not r["delivery_events_used"] and not r["dev_atoms_used"] and not r["reference_used"]
    e=build_evidence(d,{"v3_adapter":{},"causal_chains":[]},r,video_id="v",duration_sec=100)
    assert e["input_tier"]=="INDEPENDENT_ATOMIC_ANNOTATED" and set(e["atoms"])=={"event_1"}
    assert e["atoms"]["event_1"]["enrichment_provenance"] is None
    assert d["score_side_mapping"]==meta["score_side_mapping"]

def test_replay_excluded_and_link_preserved():
    atoms,m=fixture();b=deepcopy(atoms[0])
    b.update(event_id="v:E:event_2",source_event_id="event_2",source_bz_id="b2",
             start_sec=20,end_sec=24,event_time_sec=22)
    b["broadcast_context"].update(broadcast_phase="REPLAY",is_replay=True,
                                   replay_of_event_id="v:E:event_1")
    atoms.append(b)
    d,l,r=convert(atoms,m,100,"v.mp4")
    assert d["events"][1]["video_context"]["replay_of_event_id"]=="event_1"
    assert l["event_2"]["source_atom"]["broadcast_context"]["replay_of_event_id"]=="v:E:event_1"
    e=build_evidence(d,{"v3_adapter":{},"causal_chains":[]},r,video_id="v",duration_sec=100)
    assert e["excluded_events"]=={"event_2":"annotated_nonlive"} and r["n_known_nonlive"]==1

@pytest.mark.parametrize("change,error",[
    (lambda a,m:a[0].update(video_id="other"),"atom source identity mismatch"),
    (lambda a,m:a.append(deepcopy(a[0])),"duplicate/missing source identity"),
    (lambda a,m:a[0].update(end_sec=12.345),"invalid source atom window"),
    (lambda a,m:a[0].update(story_chain_id="gold"),"unsupported atom fields"),
    (lambda a,m:a[0]["broadcast_context"].update(replay_of_event_id="unknown"),"unresolved replay source identity"),
    (lambda a,m:m.update(events=[]),"explicit atom-only source metadata required"),
])
def test_reject_invalid_source(change,error):
    a,m=fixture();change(a,m)
    with pytest.raises(ValueError,match=error):convert(a,m,100,"v.mp4")
