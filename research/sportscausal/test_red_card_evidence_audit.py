"""O0/O1 conservative dismissal inventory and phase evidence tests."""
from copy import deepcopy
import pytest
from test_v3r_general import atom
from test_sustained_threat_discovery import fixture,shot
from test_r2a4_roles import graph
from r2a4_patterns import project_roles
from red_card_evidence_audit import audit,inventory

def red(i="card",t=200,side=2,number=4,window=None,phase="LIVE",note=None):
    return atom(i,t,note or f"裁判向{side}队{number}号球员出示红牌","Receive_a_card",
                {"Card_Type":["Red_Card"]},window=window,phase=phase)

def run(*extra,card=None,tier=None,allow_dev=False):
    e,s=fixture(shot("before",100,2),card or red(),shot("after",300,1),*extra)
    if tier:e["input_tier"]=tier
    g=graph(e,s);b=project_roles(g);before=deepcopy((e,s,g,b))
    out=audit(e,g,b,s,allow_dev=allow_dev)
    assert before==(e,s,g,b) and not out["first_live_verified"] and not out["release_authorized"]
    return out

@pytest.mark.parametrize("side",[1,2])
def test_explicit_recipient_and_no_absolute_manpower(side):
    d=run(card=red(side=side))
    assert d["status"]=="EVIDENCE_READY_FOR_STORY_DESIGN"
    a=d["dismissals"][0]
    assert a["dismissed_team"]==f"team_{side}" and a["dismissed_player_number"]=="4"
    assert a["annotated_manpower_delta"][f"team_{side}"]==-1 and a["absolute_player_counts"] is None
    q=d["phase_evidence"][0]
    assert q["pre_attack_counts"]=={"team_1":0,"team_2":1}
    assert q["post_attack_counts"]=={"team_1":1,"team_2":0}
    assert not q["causal_verified"] and not q["tactical_change_verified"]

def test_recipient_not_foul_victim():
    d=run(card=red(note="2队4号球员对1队8号犯规，裁判向2队4号球员出示红牌"))
    assert d["dismissals"][0]["dismissed_team"]=="team_2"

def test_unresolved_recipient_not_guessed_from_related_player():
    a=red(note="裁判出示红牌")
    a["attributes"]["Related_Player"]=["team_1_player_7"]
    assert not run(card=a)["dismissals"]

def test_yellow_not_red():
    a=red(note="2队4号球员吃到黄牌")
    a["attributes"]["Card_Type"]=["Yellow_Card"]
    assert not run(card=a)["dismissals"]

def test_replay_not_red_seed():
    e,_=fixture(red(phase="REPLAY"))
    ds,rej=inventory(e)
    assert not ds and rej[0]["reason"]=="nonlive_red_mention"

def test_red_rescinded_blocked():
    assert not run(card=red(note="裁判向2队4号出示红牌，随后取消红牌"))["dismissals"]

def test_duplicate_same_player_merged():
    a=red(window=[198,204]);b=red("duplicate",201,window=[198,204])
    d=run(b,card=a)
    assert len(d["dismissals"])==1 and len(d["dismissals"][0]["event_ids"])==2

def test_conflicting_overlapping_recipient_blocked():
    a=red(window=[198,204]);b=red("other",201,side=1,window=[198,204])
    d=run(b,card=a)
    assert not d["dismissals"]

def test_no_post_terminal_action():
    d=run(atom("end",250,"全场比赛结束","Full_time"))
    assert "missing_post_action_evidence" in d["phase_evidence"][0]["blockers"]

def test_dev_gate():
    with pytest.raises(ValueError,match="development input"):
        run(tier="HUMAN_ATOM_ENRICHED_DEV")
    assert run(tier="HUMAN_ATOM_ENRICHED_DEV",allow_dev=True)["dismissals"]
