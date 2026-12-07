"""Class-16 synthetic fixtures: no case IDs, references, or API."""
from copy import deepcopy
import pytest
from test_v3r_general import atom
from test_sustained_threat_discovery import fixture,shot
from test_red_card_evidence_audit import red
from test_r2a4_roles import graph
from r2a4_patterns import project_roles
from red_card_evidence_audit import audit
from r3_red_card_preview import build
from r3_legacy_agent_adapter import adapt

def inputs(*,scorer=1,cancel=True,with_goal=True):
    es=[atom("pre",100,"1队门将扑救成功","Save"),red(),
        shot("post",260,1),
        atom("rescue",300,"2队门将扑救成功","Save"),
        atom("end",900,"比赛结束","Full_time",window=[850,901])]
    if with_goal:es.append(atom("goal",400,f"{scorer}队球员进球","Goal"))
    if cancel:es.append(atom("cancel",500,"1队球员射门入网，但越位进球无效","Goal"))
    e,s=fixture(*es)
    if with_goal:s["score_path"].append({"t_sec":410,"score":"1:0" if scorer==1 else "0:1",
        "delta_side":"left" if scorer==1 else "right","opening":False,"carrier_event_id":None})
    g=graph(e,s);b=project_roles(g);d=audit(e,g,b,s)
    return d,e,g,b,s

def pack(a):
    before=deepcopy(a);p=build(*a)
    assert a==before
    return p

@pytest.mark.parametrize("scorer",[1,2])
def test_valid_goals_independent_of_manpower(scorer):
    a=inputs(scorer=scorer);p=pack(a);g=p["story_graph"]
    assert g["subjects"]==["team_2"]
    assert p["selection_report"]["score_development"]==["0:0","1:0" if scorer==1 else "0:1"]
    assert g["source_candidate"]["dismissal"]["absolute_player_counts"] is None
    assert not g["release_authorized"] and not g["first_live_verified"]
    assert {n["goal_event_id"] for n in g["nodes"] if "goal_event_id" in n}=={"goal"}
    assert all(not {"end","cancel"}&set(x["event_ids"]) for x in p["initial_edl"])

def test_adapter_preserves_non_scoring_context():
    a=inputs();p=pack(a)
    q=adapt(p["story_graph"],p["initial_edl"],None,p["observation_tasks"],p["context_pool"],a[1],[])
    c=q["plan"]["a_story_template_context"]
    assert c["dismissal"]["dismissed_team"]=="team_2"
    assert [x["event_id"] for x in c["goal_targets"]]==["goal"]
    assert [x["event_id"] for x in c["cancelled_attempts"]]==["cancel"]
    assert c["terminal_context"]["localized"] is False
    assert {r["goal_event_id"] for r in q["edl"] if r.get("goal_event_id")}=={"goal"}

def test_scoreless_arc_no_fake_goal():
    a=inputs(with_goal=False);p=pack(a)
    assert p["selection_report"]["score_development"]==["0:0"]
    assert not any(n.get("goal_event_id") for n in p["story_graph"]["nodes"])

def test_tampered_audit_rejected():
    a=inputs();a[0]["phase_evidence"][0]["dismissal"]["dismissed_team"]="team_1"
    with pytest.raises(ValueError,match="frozen red-card audit mismatch"):build(*a)

def test_unlocalized_context_not_seed():
    a=inputs();p=pack(a)
    assert all("end" not in q["event_ids"] and "cancel" not in q["event_ids"] for q in p["context_pool"])
    assert any("cancel" in t["event_ids"] and "end" in t["event_ids"] for t in p["observation_tasks"])
