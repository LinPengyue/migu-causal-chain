"""N3 exact window reuse and native semantics, without release claims."""
from copy import deepcopy
import pytest
from test_r3_adjudication_localization_preflight import inputs
from test_r3_big_win_preview import adapter
from r3_adjudication_localization_preflight import build as pending
from r3_adjudication_reviewed_preview import build

def setup():
    a=inputs();d,e,g,b,s=a;sid=d["candidates"][0]["candidate_id"]
    acceptance={"human_review":{"status":"PASS_RESEARCH_PREVIEWS","versions":["v0"],"user_statement":"OK"},
                "candidate_id":"old:1","video_id":"old-source","versions":{"v0":{"sha256":"b"*64}},
                "release_authorized":False}
    edl=[{"segment_id":"old:seg","video_id":"old-source","media_in":198,"media_out":210,
          "event_ids":["decision","shot","cancel"],"include_in_cut":True,"shot_kind":"live","is_replay":False}]
    render={"ok":True,"story_clean_sha256":"b"*64,"raw":{"clean":{"segments":[
        {"segment_id":"old:seg","media_in":198,"media_out":210,"cut":True,"placeholder":False}]}}}
    provenance={"source_sha256":"a"*64,"video_id":"old-source","story_id":"old:1"}
    return (*a,sid,"a"*64,acceptance,edl,render,provenance)

def test_exact_reuse_and_native_goal_targets():
    a=setup();before=deepcopy(a);out=build(*a)
    assert a==before
    assert out["selection_report"]["status"]=="ANCHOR_PREVIEW_READY"
    assert len(out["initial_edl"])==3
    assert out["initial_edl"][1]["media_in"]==198 and out["initial_edl"][1]["media_out"]==210
    assert not out["initial_edl"][1]["first_live_verified"]
    assert not out["story_graph"]["release_authorized"]
    assert any(not t["resolved"] for t in out["observation_tasks"] if t["task_type"]=="adjudication_first_live_localization")
    p=adapter(a[1],out)
    ctx=p["plan"]["a_story_template_context"]
    assert ctx["template_id"]=="adjudication_turning_point"
    assert [x["event_id"] for x in ctx["goal_targets"]]==["opening","goal"]
    assert ctx["cancelled_attempts"][0]["event_ids"]==["cancel"]
    assert ctx["adjudication_score_development"]==["1:0","1:0","1:1"]
    assert p["edl"][1]["role"]=="adjudication_cancelled_attempt"
    assert not p["edl"][1].get("goal_event_id")
    assert [r["goal_event_id"] for r in p["edl"] if r.get("goal_event_id")]==["opening","goal"]

@pytest.mark.parametrize("index,key,value,match",[
    (7,"release_authorized",True,"historical human acceptance"),
    (9,"story_clean_sha256","c"*64,"rendered preview hash"),
    (10,"source_sha256","c"*64,"source/acceptance identity")])
def test_bad_history_rejected(index,key,value,match):
    a=setup();a[index][key]=value
    with pytest.raises(ValueError,match=match):build(*a)

def test_shifted_historical_window_rejected():
    a=setup();a[8][0]["media_in"]=199
    with pytest.raises(ValueError,match="no exact historically accepted decision segment"):build(*a)

def test_unresolved_preflight_cannot_adapt():
    a=setup();p=pending(*a[:7])
    from r3_legacy_agent_adapter import adapt
    with pytest.raises(ValueError,match="adjudication localization/reuse gate closed"):
        adapt(p["story_graph"],[],None,[],[],a[1],[])

def test_tampered_decision_row_rejected():
    a=setup();out=build(*a)
    out["initial_edl"][1]["media_in"]+=0.1
    with pytest.raises(ValueError,match="adjudication reviewed material mismatch"):adapter(a[1],out)
