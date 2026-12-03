"""Score seesaw discovery over validated score transitions and native goal actions.

An actual lead reversal is a change between successive non-level leaders,
not a tie, goal count or alternation of attacking events. Default research
scope: at least two reversals (three leader runs), distinct from a single
comeback. Draws after genuine reversals are allowed. No clock threshold,
reference stories, rendering, or API calls.
"""
from copy import deepcopy
from score_state_patterns import _score
from goal_role_semantics import is_goal,cancelled_goal
from r2bc_patterns import validate_sources,template
from state_story_patterns import state_candidates
from r3_lead_preservation_preview import _terminal
from template_graph import check,number

MIN_REVERSALS=2

def discover(e,graph,bundle,score,*,allow_dev=False,min_reversals=MIN_REVERSALS):
    validate_sources(e,graph,bundle,score)
    check(allow_dev or e["input_tier"] in {"RAW_EVENTS_ONLY","INDEPENDENT_ATOMIC_ANNOTATED"},
          "development input requires explicit opt-in")
    check(type(min_reversals) is int and min_reversals>=2,"at least two lead reversals required")
    base={"schema":"sportscausal_score_seesaw_discovery_v1","video_id":e["video_id"],
          "input_tier":e["input_tier"],"min_reversals":min_reversals,"http_calls":0,
          "first_live_verified":False,"quality_verified":False,"release_authorized":False}
    def stop(status,reason,**extra):
        return {**base,"status":status,"reason":reason,**extra}
    path=score["score_path"]
    if not path or not path[0].get("opening") or _score(path[0])!=(0,0):
        return stop("NOT_READY","complete_opening_score_required")
    signs=[]; leaders=[]; previous=None
    for i,row in enumerate(path):
        a,b=_score(row)
        if i:
            check(number(row["t_sec"]) and row["t_sec"]>path[i-1]["t_sec"],
                  "nonchronological score path")
            delta=(a-previous[0],b-previous[1])
            check(delta in {(1,0),(0,1)},"nonincremental score path")
            check(row["delta_side"]==("left" if delta==(1,0) else "right"),"score side mismatch")
        previous=(a,b)
        sign=(a>b)-(a<b)
        if not signs or signs[-1]!=sign:signs.append(sign)
        if sign and (not leaders or leaders[-1]["sign"]!=sign):
            side="left" if sign==1 else "right"
            leaders.append({"path_index":i,"sign":sign,"team":score["score_side_mapping"][side],
                            "score":row["score"]})
    n=len(leaders)-1 if leaders else 0
    info={"leader_runs":leaders,"lead_reversal_count":n,"score_path":deepcopy(path)}
    if n<min_reversals:
        return stop("NO_CANDIDATE","insufficient_lead_reversals",**info)
    t=template("score_seesaw","战局故事链","比分交替领先",
               "呈现双方领先优势反复易手、真实攻防发展与比赛结局",
               {"operator":"state_transition","signs":signs,
                "terminal_sign":signs[-1],"selection":"all"})
    # Use left scoreboard orientation only to canonicalize the candidate;
    # narrative subjects are both teams, regardless of the final result.
    cs=[c for c in state_candidates(t,score,bundle)
        if c["subjects"]==[score["score_side_mapping"]["left"]]
        and [x["score_path_index"] for x in c["nodes"]]==list(range(len(path)))]
    if len(cs)!=1:
        return stop("NOT_READY","full_score_path_candidate_mismatch",**info)
    c=cs[0]
    if c["unlocalized_state_indices"]:
        return stop("NOT_READY","unlocalized_required_score_action",candidate=c,**info)
    bound=[]
    for node in c["nodes"][1:]:
        roles=node.get("goal_roles",[])
        if len(roles)!=1 or roles[0].get("role_conflict") or not roles[0].get("score_binding"):
            return stop("NOT_READY","missing_or_conflicting_score_goal",candidate=c,**info)
        binding=roles[0]["score_binding"]
        a=e["atoms"][binding["event_id"]]
        if (not is_goal(a) or cancelled_goal(a) or a["broadcast_phase"]!="LIVE"
                or a["t"]!=binding["action_t_sec"] or a["window"]!=binding["media_window"]
                or binding["score_beneficiary"]!=node["score_beneficiary"]):
            return stop("NOT_READY","invalid_score_goal",candidate=c,**info)
        bound.append(binding["event_id"])
    if len(set(bound))!=len(bound):
        return stop("NOT_READY","duplicate_goal_binding",candidate=c,**info)
    unknown=[a["event_id"] for a in e["atoms"].values() if a["broadcast_phase"]=="LIVE"
             and is_goal(a) and not cancelled_goal(a) and a["t"]>=path[0]["t_sec"]
             and a["event_id"] not in bound]
    if unknown:
        return stop("NOT_READY","unbound_live_goal_in_story_scope",event_ids=unknown,**info)
    terminal,reason=_terminal(e,c,score,max_gap=180.)
    if terminal is None:
        return stop("NOT_READY",reason,candidate=c,**info)
    return stop("CANDIDATE_READY",None,template=t,candidate=c,
                narrative_subjects=["team_1","team_2"],canonical_state_subject=c["subjects"][0],
                goal_event_ids=bound,terminal_evidence=terminal,**info)

def reviewed_score_path(e,w,*,allow_dev=False):
    """Validate explicit development witnesses without changing evidence/OCR."""
    check(allow_dev and e["input_tier"]=="HUMAN_ATOM_ENRICHED_DEV",
          "reviewed score source is development-only")
    check(w["schema"]=="sportscausal_reviewed_score_witness_v1"
          and w["video_id"]==e["video_id"] and w["input_tier"]==e["input_tier"],
          "witness source mismatch")
    mapping=w["score_side_mapping"]
    check(set(mapping)=={"left","right"} and set(mapping.values())=={"team_1","team_2"},
          "invalid side mapping")
    path=[]
    for i,row in enumerate(w["rows"]):
        a=e["atoms"][row["carrier_event_id"]]
        check(a["broadcast_phase"]=="LIVE" and a["t"]==row["t_sec"]
              and a["scores"]["score_recognition"]==row["score"]
              and a["scores"].get("score_recognition_reason")==row["score_metadata_reason"],
              "carrier evidence mismatch")
        basis=row["basis"]
        check(basis in {"observed_score_metadata","human_reviewed_goal_outcome"},
              "unknown score witness basis")
        if basis=="human_reviewed_goal_outcome":
            check(is_goal(a) and not cancelled_goal(a) and
                  "人工" in (row["score_metadata_reason"] or "") and
                  "非该帧比分栏OCR" in row["score_metadata_reason"],
                  "human outcome witness is not explicitly distinguished from OCR")
        else:
            check(not row["score_metadata_reason"],"observed metadata has unresolved provenance")
        n={"opening":i==0,"score":row["score"],"t_sec":row["t_sec"],
           "carrier_event_id":row["carrier_event_id"],"confirmation_basis":basis,
           "delta_side":None}
        if i:
            prev=e["atoms"][row["previous_score_observed_event_id"]]
            check(prev["broadcast_phase"]=="LIVE"
                  and prev["t"]==row["previous_score_observed_t_sec"]
                  and path[-1]["t_sec"]<=prev["t"]<a["t"]
                  and prev["scores"]["score_recognition"]==path[-1]["score"],
                  "previous score witness mismatch")
            delta=tuple(x-y for x,y in zip(_score(n),_score(path[-1])))
            check(delta in {(1,0),(0,1)},"nonincremental reviewed score")
            n.update(delta_side="left" if delta==(1,0) else "right",
                     previous_score_observed_t_sec=prev["t"],
                     previous_score_observed_event_id=prev["event_id"])
        else:
            check(_score(n)==(0,0),"opening score not 0:0")
        path.append(n)
    return {"video_id":e["video_id"],"score_side_mapping":deepcopy(mapping),
            "score_path":path,"source_basis":w["schema"],"input_tier":e["input_tier"],
            "first_live_verified":False,"release_authorized":False}

def main():
    import argparse
    from pathlib import Path
    import hashlib
    from template_graph import read,write
    from episode_semantics import normalize_for_episodes
    from r2a4_relation_graph import build_role_graph
    from r2a4_patterns import project_roles
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--evidence",required=True,type=Path)
    p.add_argument("--witness",required=True,type=Path)
    p.add_argument("--out-dir",required=True,type=Path)
    p.add_argument("--allow-dev",action="store_true")
    a=p.parse_args()
    raw=a.evidence.read_bytes()
    e,w=read(a.evidence),read(a.witness)
    check(hashlib.sha1(("blob %d\0"%len(raw)).encode()+raw).hexdigest()==w["evidence_git_blob"],
          "frozen evidence bytes differ")
    score=reviewed_score_path(e,w,allow_dev=a.allow_dev)
    sem=normalize_for_episodes(e)
    graph=build_role_graph(sem,e,score)
    bundle=project_roles(graph)
    result=discover(e,graph,bundle,score,allow_dev=a.allow_dev)
    out=a.out_dir
    out.mkdir(parents=True,exist_ok=False)
    for name,obj in (("score_path",score),("semantics",sem),("relation_graph",graph),
                     ("causal_episodes",bundle),("discovery",result)):
        write(out/(name+".json"),obj)
    print(result["status"],result["reason"],result.get("goal_event_ids"))
    check(result["status"]=="CANDIDATE_READY","score seesaw source/discovery gate blocked")
    check(result["goal_event_ids"]==w["expected_goal_ids"],"unexpected reviewed goal bindings")
    check(result["terminal_evidence"]["full_time_event_id"]==w["expected_terminal_event_id"],
          "unexpected full time witness")
    check(w["terminal_score_witness"] in result["terminal_evidence"]["score_witness_event_ids"],
          "unexpected final score witness")
    write(out/"VERDICT.json",{"status":"PASS_SOURCE_DISCOVERY","http_calls":0,
                            "lead_reversal_count":result["lead_reversal_count"],
                            "goal_event_ids":result["goal_event_ids"],
                            "first_live_verified":False,"release_authorized":False})

if __name__=="__main__":main()
