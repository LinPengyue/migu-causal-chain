"""Independent scoreless draw pressure/closure tests, no real match fixtures."""
from copy import deepcopy
import pytest
from test_v3r_general import atom,evidence
from test_r2a4_roles import graph
from r2a4_patterns import project_roles
from draw_preservation_discovery import discover

def fixture(reverse=False):
    d,o=(2,1) if reverse else (1,2)
    e=evidence(atom("start",10,"比赛开始","Kick_off"),
        atom("s1",30,f"{o}队球员射门射正","Shot",{"Shot_Result":["Shot_On_Target"]},[28,35]),
        atom("r1",31,f"{d}队守门员扑救成功","Save",window=[28,35]),
        atom("own",50,f"{d}队球员射门打偏","Shot",{"Shot_Result":["Shot_Wide"]}),
        atom("s2",80,f"{o}队球员射门打偏","Shot",{"Shot_Result":["Shot_Wide"]}),
        atom("r2",100,f"{d}队守门员门线救险成功","Goal_line_clearance"),
        atom("last",130,"球员控球","Pass"),atom("full",140,"比赛结束","Full_time"))
    e["duration_sec"]=160
    for x in e["atoms"].values():x["scores"]={"score_recognition":"0:0"}
    s={"video_id":"v","score_side_mapping":{"left":"team_1","right":"team_2"},
       "score_path":[{"opening":True,"score":"0:0","t_sec":10,"carrier_event_id":"start","delta_side":None}]}
    return e,s

def run(e,s,**kw):
    g=graph(e,s);b=project_roles(g);before=deepcopy((e,s,g,b))
    r=discover(e,g,b,s,**kw)
    assert before==(e,s,g,b) and not r["release_authorized"]
    return r

@pytest.mark.parametrize("reverse",[False,True])
def test_repeated_pressure_and_rescue(reverse):
    r=run(*fixture(reverse))
    assert r["status"]=="CANDIDATE_READY",r
    assert r["candidate"]["defending_team"]==("team_2" if reverse else "team_1")
    assert len(r["candidate"]["defensive_response_group_ids"])>=2

def test_draw_not_sufficient():
    e,s=fixture();e["atoms"].pop("r2")
    assert run(e,s)["status"]=="NO_CANDIDATE"

def test_replay_not_new_rescue():
    e,s=fixture();e["atoms"]["r2"]["broadcast_phase"]="REPLAY"
    assert run(e,s)["status"]=="NO_CANDIDATE"

def test_terminal_note_requires_explicit_dev():
    e,s=fixture();e["atoms"]["full"]["type"]="Kick_off"
    assert run(e,s)["reason"]=="terminal_note_type_conflict_requires_dev_opt_in"
    r=run(e,s,allow_dev=True,allow_dev_terminal_note=True)
    assert r["status"]=="CANDIDATE_READY_DEV",r
    assert r["terminal_evidence"]["terminal_original_type"]=="Kick_off"

def test_missing_terminal_not_eof():
    e,s=fixture();e["atoms"].pop("full")
    assert run(e,s)["reason"]=="missing_native_full_time"

def test_live_goal_conflicts():
    e,s=fixture();e["atoms"]["g"]=atom("g",60,"1队球员射门进球","Goal")
    assert run(e,s)["reason"]=="live_goal_conflicts_with_scoreless_route"

def test_replay_goal_not_counted():
    e,s=fixture();e["atoms"]["g"]=atom("g",60,"1队球员射门进球","Goal",phase="REPLAY")
    assert run(e,s)["status"]=="CANDIDATE_READY"

def test_conflicting_native_score():
    e,s=fixture();e["atoms"]["last"]["scores"]["score_recognition"]="1:0"
    assert run(e,s)["reason"]=="native_score_conflicts_with_scoreless_route"
