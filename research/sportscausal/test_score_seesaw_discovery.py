"""Score seesaw discovery: symmetric leader changes, independent closure."""
from copy import deepcopy
import pytest
from test_r3_big_win_preview import fixture
from test_r2a4_roles import graph
from r2a4_patterns import project_roles
from test_v3r_general import atom
from score_seesaw_discovery import discover

def run(steps,modify=None):
    e,s=fixture(steps)
    if modify:modify(e,s)
    g=graph(e,s); b=project_roles(g)
    frozen=deepcopy((e,g,b,s))
    r=discover(e,g,b,s)
    assert (e,g,b,s)==frozen
    assert not r["release_authorized"]
    return r

@pytest.mark.parametrize("steps,leaders",[
    (("0:1","1:1","2:1","2:2","2:3"),["team_2","team_1","team_2"]),
    (("1:0","1:1","1:2","2:2","3:2"),["team_1","team_2","team_1"]),
    (("0:1","1:1","2:1","2:2","2:3","3:3"),["team_2","team_1","team_2"]),
])
def test_real_lead_reversals(steps,leaders):
    r=run(steps)
    assert r["status"]=="CANDIDATE_READY",r
    assert [x["team"] for x in r["leader_runs"]]==leaders
    assert r["lead_reversal_count"]==2
    assert r["goal_event_ids"]==["g"+str(i) for i in range(1,len(steps)+1)]
    assert r["terminal_evidence"]["terminal_score"]==steps[-1]
    assert r["narrative_subjects"]==["team_1","team_2"]

@pytest.mark.parametrize("steps",[
    ("1:0","1:1","2:1","2:2","3:2"),
    ("0:1","1:1","2:1"),
    ("1:0","2:0","2:1"),
])
def test_ties_or_single_comeback_are_not_seesaw(steps):
    assert run(steps)["reason"]=="insufficient_lead_reversals"

def test_missing_score_action_blocks():
    r=run(("0:1","1:1","2:1","2:2","2:3"),lambda e,s:e["atoms"].pop("g3"))
    assert r["reason"]=="unlocalized_required_score_action"

def test_unbound_goal_blocks():
    def modify(e,s):
        e["atoms"]["unknown"]=atom("unknown",e["atoms"]["full"]["t"]+5,"","Goal")
    assert run(("0:1","1:1","2:1","2:2","2:3"),modify)["reason"]=="unbound_live_goal_in_story_scope"

def test_terminal_conflict_blocks():
    def modify(e,s):e["atoms"]["witness"]["scores"]={"score_recognition":"2:2"}
    assert run(("0:1","1:1","2:1","2:2","2:3"),modify)["reason"]=="terminal_score_conflicts_with_path"
