"""J0: pure shootout rules and source audit, no API."""
from copy import deepcopy
import pytest
from penalty_shootout_discovery import reconstruct,audit,bind_completed_ledger
from test_v3r_general import atom,evidence

def ledger(outcomes,first="team_1"):
    sides=[first,"team_2" if first=="team_1" else "team_1"]
    return [{"side":sides[i%2],"outcome":o,"action_t_sec":100+10*i,
             "event_ids":["k"+str(i)],"adjudicated":True} for i,o in enumerate(outcomes)]

@pytest.mark.parametrize("first",["team_1","team_2"])
def test_early_clinch(first):
    r=reconstruct(ledger(["saved","scored","saved","scored","missed","scored"],first))
    assert r["status"]=="DECIDED"
    assert r["winner"]!=first and r["decisive_attempt_index"]==6
    assert r["attempt_counts"]=={"team_1":3,"team_2":3}
    assert sum(k["decisive"] for k in r["attempts"])==1

def test_sudden_death_waits_for_equal_attempts():
    r=reconstruct(ledger(["scored"]*10+["scored"]))
    assert r["status"]=="INCOMPLETE"
    r=reconstruct(ledger(["scored"]*10+["scored","saved"]))
    assert r["winner"]=="team_1" and r["decisive_attempt_index"]==12

def test_decisive_miss_without_winning_goal():
    r=reconstruct(ledger(["scored","scored","scored","saved","scored","missed","missed","missed"]))
    assert r["winner"]=="team_1" and r["attempts"][-1]["outcome"]=="missed"

def test_incomplete_not_a_result():
    r=reconstruct(ledger(["scored","missed"]))
    assert r["winner"] is None and not r["release_authorized"]

@pytest.mark.parametrize("case",["duplicate","nonalternate","retake","unknown","after_decision","time"])
def test_invalid_ledger_blocks(case):
    k=ledger(["scored","missed","scored","missed","scored","missed"])
    if case=="duplicate":k[1]["event_ids"]=k[0]["event_ids"]
    if case=="nonalternate":k[1]["side"]=k[0]["side"]
    if case=="retake":k[1]["adjudicated"]=False
    if case=="unknown":k[1]["outcome"]="unresolved"
    if case=="after_decision":k+=ledger(["scored"])
    if case=="time":k[1]["action_t_sec"]=100
    with pytest.raises(ValueError):reconstruct(k)

def source():
    e=evidence(atom("pre",40,"1队球员进球","Goal"),
        atom("ordinary",50,"2队球员点球打进","Goal"),
        atom("marker",90,"点球大战开始","Other",window=[89,91]),
        atom("k0",100,"1队球员点球打进","Goal"),
        atom("k1",110,"2队球员点球被扑","Save"),
        atom("replay",115,"点球回放","Goal",phase="REPLAY"))
    e["duration_sec"]=200
    e["atoms"]["pre"]["scores"]={"score_recognition":"1:1"}
    return e

def test_audit_keeps_ordinary_penalty_distinct_and_raw_score_unresolved():
    e=source();before=deepcopy(e);r=audit(e)
    assert e==before
    assert {x["event_id"] for x in r["penalty_candidates"]}=={"ordinary","marker","k0","k1","replay"}
    assert not r["phase_boundary_verified"] and not r["attempt_ledger_verified"]
    assert r["raw_score_observations"][0]["score_domain"]=="UNRESOLVED"

def test_bound_attempt_source_and_separate_score():
    e=source()
    phase={"video_id":"v","basis":"explicit_native_phase_annotation","start_sec":90,
           "end_sec":150,"pre_shootout_score_event_id":"pre","pre_shootout_score":"1:1",
           "phase_marker_event_id":"marker"}
    k=ledger(["scored","saved"])
    for x in k:
        eid=x["event_ids"][0]
        x.update(action_event_id=eid,basis="explicit_native_adjudicated_attempt",source_claim=e["atoms"][eid]["notes"])
    r=bind_completed_ledger(e,phase,k)
    assert r["match_score_before_shootout"]=="1:1"
    assert r["shootout_score"]=={"team_1":1,"team_2":0}
    assert r["status"]=="INCOMPLETE"
    k[1].update(action_event_id="replay",event_ids=["replay"],action_t_sec=115,source_claim="点球回放")
    with pytest.raises(ValueError):bind_completed_ledger(e,phase,k)
