"""Clock-gate tests; full score-path and field regressions are separate."""
import pytest
from late_winner_discovery import clock_gate, CLOCK_SCHEMA

E={"video_id":"synthetic","input_tier":"HUMAN_ATOM_ENRICHED_DEV"}
B={"event_id":"g","score_before":"1:1","score_after":"2:1","action_t_sec":999.}
def witness(**kw):
    return {"schema":CLOCK_SCHEMA,"video_id":"synthetic",**B,
            "basis":"source_clock_at_action","source_ref":"source_frame",
            "elapsed_match_sec_interval":[4920,4980],**kw}

def test_missing_clock():
    assert clock_gate(None,E,B)=="missing_action_clock"

@pytest.mark.parametrize("field,value",[
    ("video_id","other"),("event_id","other"),("score_before","0:0"),
    ("score_after","3:1"),("action_t_sec",1000.)])
def test_binding_mismatch(field,value):
    assert clock_gate(witness(**{field:value}),E,B)=="clock_witness_binding_mismatch"

def test_late_clock():
    assert clock_gate(witness(),E,B) is None

def test_early_and_ambiguous():
    assert clock_gate(witness(elapsed_match_sec_interval=[4400,4500]),E,B)=="goal_before_late_threshold"
    assert clock_gate(witness(elapsed_match_sec_interval=[4700,4800]),E,B)=="clock_crosses_late_threshold"

def test_report_dev_only():
    w=witness(basis="independently_aligned_public_report_dev")
    assert clock_gate(w,E,B)=="external_clock_dev_only"
    assert clock_gate(w,E,B,allow_dev=True) is None
    assert clock_gate(w,{**E,"input_tier":"RAW_EVENTS_ONLY"},B,allow_dev=True)=="external_clock_dev_only"

@pytest.mark.parametrize("interval",[[4800,4700],[True,5000],[float("nan"),5000],[-1,5000]])
def test_invalid_clock(interval):
    assert clock_gate(witness(elapsed_match_sec_interval=interval),E,B)=="invalid_clock_interval"

def test_missing_provenance():
    assert clock_gate(witness(source_ref=""),E,B)=="missing_clock_provenance"
