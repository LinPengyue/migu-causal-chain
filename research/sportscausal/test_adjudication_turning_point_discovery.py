"""N1: adjudication, score and physical identity guards."""
from copy import deepcopy
import pytest
from test_v3r_general import atom
from test_sustained_threat_discovery import fixture
from test_r2a4_roles import graph
from r2a4_patterns import project_roles
from adjudication_turning_point_discovery import discover

def cancelled(side=2,score="1:0"):
    note=f"{side}队球员射门打进，但越位，进球取消"
    w=[198,210]
    return [
        atom("decision",200,note,"Foul_Being_fouled",{"Foul_Type":["Offside"],"Time_Score_Recognition":[score]},window=w),
        atom("shot",201,note,"Shot",{"Shot_Result":["Hit_Frame"],"Score_Recognition":[score]},window=w),
        atom("cancel",202,note,"Goal",{"Score_Recognition":[score]},window=w)]

def run(side=2,change=None,*,omit=(),extra=(),next_side=None,tier=None,allow_dev=False):
    other=3-side
    state="1:0" if side==2 else "0:1"
    nxt=side if next_side is None else next_side
    final="1:1" if nxt==side else ("2:0" if other==1 else "0:2")
    aa=[a for a in cancelled(side,state) if a["event_id"] not in omit]
    if change:change(aa)
    e,s=fixture(atom("opening",100,f"{other}队8号进球","Goal"),
                *aa,*extra,atom("goal",400,f"{nxt}队9号进球","Goal"))
    if tier:e["input_tier"]=tier
    for t,value,k in ((110,state,other),(410,final,nxt)):
        s["score_path"].append({"t_sec":t,"score":value,"delta_side":"left" if k==1 else "right",
                                "opening":False,"carrier_event_id":None})
    g=graph(e,s);b=project_roles(g);before=deepcopy((e,g,b,s))
    d=discover(e,g,b,s,allow_dev=allow_dev)
    assert before==(e,g,b,s) and not d["reference_used"] and d["http_calls"]==0
    assert not d["first_live_verified"] and not d["release_authorized"]
    return d

@pytest.mark.parametrize("side",[1,2])
def test_cancelled_then_valid_equalizer(side):
    d=run(side,extra=[atom("half",300,"下半场比赛开始","Kick_off")])
    assert len(d["candidates"])==1
    c=d["candidates"][0]
    assert c["subjects"]==[f"team_{side}"] and c["score_function"]=="equalize"
    assert c["decision_setback"]["score_increment"] is False
    assert c["score_before_decision"]==c["score_after_decision"]
    assert c["score_after_effective_goal"]=="1:1"
    assert c["phase_boundary_event_ids"]==["half"]
    assert c["effective_goal"]["event_id"]=="goal"
    assert c["prior_score_context"]["event_id"]=="opening"
    assert not c["causal_verified"] and c["requires_localization_review"]

@pytest.mark.parametrize("missing",["decision","shot","cancel"])
def test_requires_actual_decision_shot_and_cancelled_goal(missing):
    assert not run(omit=(missing,))["candidates"]

def test_wrong_next_scoring_team():
    assert not run(next_side=1)["candidates"]

def test_replay_overlap_blocks_decision():
    assert not run(extra=[atom("r",205,"回放","Shot",phase="REPLAY")])["candidates"]

def test_unknown_shooter():
    def change(aa):
        next(a for a in aa if a["event_id"]=="shot")["notes"]="射门打进，越位，进球取消"
    assert not run(change=change)["candidates"]

def test_wrong_cancelled_score_observation():
    def change(aa):
        next(a for a in aa if a["event_id"]=="cancel")["attributes"]["Score_Recognition"]=["0:0"]
    assert not run(change=change)["candidates"]

def test_normal_foul_no_seed():
    def change(aa):
        a=next(a for a in aa if a["event_id"]=="decision")
        a["notes"]="2队球员犯规"
    assert not run(change=change)["candidates"]

def test_post_terminal_outcome_blocked():
    assert not run(extra=[atom("end",300,"全场比赛结束","Full_time")])["candidates"]

def test_development_opt_in():
    with pytest.raises(ValueError,match="development input"):
        run(tier="HUMAN_ATOM_ENRICHED_DEV")
    assert run(tier="HUMAN_ATOM_ENRICHED_DEV",allow_dev=True)["status"]=="CANDIDATE_READY_DEV"
