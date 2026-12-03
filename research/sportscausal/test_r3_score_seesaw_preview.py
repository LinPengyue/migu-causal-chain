"""I2 score seesaw preview/adapter invariants."""
from copy import deepcopy
import pytest
from test_r3_big_win_preview import fixture,adapter,ids
from test_r2a4_roles import graph
from r2a4_patterns import project_roles
from test_v3r_general import atom
from score_seesaw_discovery import discover
from r3_score_seesaw_preview import build,select_phase

D=("0:1","1:1","2:1","2:2","2:3")
def inputs(steps=D,modify=None):
    e,s=fixture(steps)
    if modify:modify(e,s)
    g=graph(e,s);b=project_roles(g);r=discover(e,g,b,s,allow_dev=True)
    return r,e,g,b,s

def run(steps=D,modify=None):
    args=inputs(steps,modify);before=deepcopy(args)
    r,out=build(*args,allow_dev=True)
    assert args==before
    return r,out,args[1]

@pytest.mark.parametrize("steps,actors",[
    (D,["team_2","team_1","team_2"]),
    (("1:0","1:1","1:2","2:2","3:2"),["team_1","team_2","team_1"]),
    (D+("3:3",),["team_2","team_1","team_2"]),
])
def test_score_path_both_subjects_and_unique_actions(steps,actors):
    r,out,e=run(steps)
    assert r["status"]=="ANCHOR_PREVIEW_READY",r
    assert [x["team"] for x in r["leader_runs"]]==actors
    assert r["subjects"]==["team_1","team_2"]
    assert out["initial_edl"][-1]["event_ids"]==["full"]
    a=adapter(e,out);ctx=a["plan"]["a_story_template_context"]
    expected=["g"+str(i) for i in range(1,len(steps)+1)]
    assert [x["event_id"] for x in ctx["goal_targets"]]==expected
    assert [x["goal_event_id"] for x in a["edl"] if x.get("goal_event_id")]==expected
    assert sum(x["role"].endswith("_goal_action") for x in a["edl"])==len(steps)
    assert all(x["tactical_role"]=="scoring_outcome" for x in a["edl"] if x.get("goal_event_id"))
    assert sum("_reverse_lead_" in x["role"] for x in a["edl"])==2
    assert all(ids(out).count(x)==1 for x in expected+["full"])
    assert a["plan"]["protagonist"]["side"] is None
    assert a["plan"]["agent_story_context"]["subjects"]==["team_1","team_2"]
    assert not a["release_authorized"]
    assert all(not x["causal_verified"] for x in out["story_graph"]["edges"])

def test_same_leader_restoration_not_reversal():
    r,out,e=run(("0:1","1:1","1:2","2:2","3:2","3:3","3:4"))
    assert r["status"]=="ANCHOR_PREVIEW_READY",r
    assert r["lead_reversal_count"]==2
    assert [x["function"] for x in r["goal_support_reports"]]==[
        "take_lead","equalize","restore_lead","equalize","reverse_lead","equalize","reverse_lead"]

def test_no_independent_development_blocks():
    r,out,_=run(modify=lambda e,s:e["atoms"].pop("attack"))
    assert out is None and r["reason"]=="insufficient_independent_pre_final_lead_development"

def test_goal_support_co_window_not_duplicate_goal():
    def modify(e,s):
        a=e["atoms"]["g3"]
        e["atoms"]["pass"]=atom("pass",a["t"]-.5,"1队传球","Pass",window=a["window"])
    r,out,e=run(modify=modify)
    a=adapter(e,out)
    assert ids(out).count("pass")==1
    row=next(x for x in a["edl"] if "pass" in x["event_ids"])
    assert row["goal_event_id"]=="g3"

def test_cancelled_goal_context_not_score_change():
    def modify(e,s):e["atoms"]["cancel"]=atom("cancel",210,"越位在先，进球取消","Goal")
    r,out,e=run(modify=modify)
    assert "cancel" in ids(out)
    assert "cancel" not in [x["event_id"] for x in adapter(e,out)["plan"]["agent_story_context"]["goal_targets"]]

def test_no_post_goal_response_is_not_fabricated():
    def modify(e,s):
        del e["atoms"]["response"];del e["atoms"]["opponent"]
    r,out,e=run(modify=modify)
    assert r["status"]=="ANCHOR_PREVIEW_READY"
    assert r["phase_counts"]["3"]==0

def test_dense_single_role_no_fixed_gap_quota():
    def modify(e,s):
        for i in range(15):
            eid="extra"+str(i)
            e["atoms"][eid]=atom(eid,170+i*6,"2队球员射门","Shot",{"Shot_Result":["Shot_On_Target"]})
    low,_,_=run();high,_,_=run(modify=modify)
    assert high["n_segments"]==low["n_segments"]

def test_frozen_discovery_tamper_rejected():
    r,e,g,b,s=inputs();r["lead_reversal_count"]=9
    with pytest.raises(ValueError,match="frozen seesaw"):build(r,e,g,b,s,allow_dev=True)
