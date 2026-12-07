"""Class 16: annotation-bound red-card narrative anchors, without reference access.

Keep actual role evidence and score changes separate from manpower hypotheses.
Pick representative independent action windows per score phase and actor;
a dismissal alone does not establish tactical change. No arbitrary time crops.
"""
import argparse
from copy import deepcopy
from pathlib import Path
from red_card_evidence_audit import audit,TID,END,HALF
from goal_role_semantics import is_goal,cancelled_goal
from story_graph_compiler import compile_story
from story_materializer import materialize,windows_for
from r3_legacy_agent_adapter import sha
from template_graph import check,read,write

POLICY="red_card_observed_response_arc"

def build(result,e,graph,bundle,score,index=0,*,allow_dev=False):
    fresh=audit(e,graph,bundle,score,allow_dev=allow_dev)
    check({k:v for k,v in result.items() if k!="input_sha256"}==fresh,"frozen red-card audit mismatch")
    check(type(index) is int and 0<=index<len(fresh["phase_evidence"]),"invalid dismissal index")
    c=deepcopy(fresh["phase_evidence"][index])
    check(not c["blockers"],"red-card evidence incomplete")
    atoms=e["atoms"];roles={a["event_id"]:a for a in graph["atoms"]}
    d=c["dismissal"];side=d["dismissed_team"];lo,hi=d["window"];end=c["post_interval"][1]
    nonlive=[a["window"] for a in atoms.values() if a["broadcast_phase"]!="LIVE"]
    def windows(ids):return [x["window"] for x in windows_for(e,ids)]
    def eligible(ids):
        ws=windows(ids)
        return len(ws)==1 and not any(a<v and b>u for a,b in ws for u,v in nonlive)
    def ordered(ids):return sorted(set(ids),key=lambda x:(atoms[x]["t"],x))
    def node(kind,pred,actor,ids,t,**kw):
        ids=ordered(ids)
        check(bool(ids) and eligible(ids),"unusable anchor window")
        return {"node_id":kind+":"+ids[0],"kind":kind,"predicate":pred,"actor":actor,
                "event_ids":ids,"media_windows":windows(ids),"anchor_t":t,
                "causal_verified":False,**kw}
    bound={b["event_id"]:b for b in graph["goal_bindings"]["bindings"]}
    # Do not permit a source goal of unknown validity to become a seed.
    unknown=[a["event_id"] for a in atoms.values() if a["broadcast_phase"]=="LIVE"
             and c["pre_interval"][0]<=a["t"]<=end and is_goal(a)
             and not cancelled_goal(a) and a["event_id"] not in bound]
    check(not unknown,"unresolved source goal validity")
    def score_at(t):
        return next((b["score_after"] for b in reversed(graph["goal_bindings"]["bindings"])
                     if b["action_t_sec"]<t),score["score_path"][0]["score"])
    def response(ep,kind):
        ids=ep["event_ids"]
        return node(kind,"goalkeeper_rescue" if kind.endswith("keeper") else "attacking_threat",
                    ep["actor"],ids,ep["anchor_t"],
                    actor_role="goalkeeper_team" if kind.endswith("keeper") else "attacking_team",
                    score=score_at(ep["anchor_t"]))
    # Pre-card context is evidence of a match state, not proof of a change
    # in measured dominance. Prefer the most recent localized strong action.
    pre=[(b,"pre_attack") for b in c["pre_attack_beats"] if b["grade"]=="strict_threat"
         and not set(b["event_ids"])&set(bound) and eligible(b["event_ids"])]
    pre += [(b,"pre_keeper") for b in c["pre_keeper_responses"] if eligible(b["event_ids"])]
    nodes=[]
    if pre:
        b,k=max(pre,key=lambda x:(x[0]["anchor_t"],x[0]["event_ids"]))
        nodes.append(response(b,k))
    else:
        check(c["pre_score_bindings"],"no localized pre-card context")
        b=c["pre_score_bindings"][-1];eid=b["event_id"]
        nodes.append(node("pre_score","scoring_outcome",b["score_beneficiary"],[eid],b["action_t_sec"],
            actor_role="score_beneficiary",score=b["score_after"],goal_event_id=eid,
            goal_roles=[deepcopy(roles[eid]["goal_roles"])]))
    nodes.append(node("dismissal","red_card_turning_point",side,d["event_ids"],d["action_t_sec"],
        actor_role="dismissed_team",score=c["pre_score"],dismissal=deepcopy(d)))
    # Per actor/role/score phase retain first and last response; retain any
    # shared attack-rescue material as a directly witnessed opposing response.
    # Never count score-only nodes as independent attacks.
    post=[(b,"post_attack") for b in c["post_attack_beats"] if b["grade"]=="strict_threat"
          and not set(b["event_ids"])&set(bound) and eligible(b["event_ids"])]
    post += [(b,"post_keeper") for b in c["post_keeper_responses"] if eligible(b["event_ids"])]
    groups={}
    for b,k in post:groups.setdefault((k,b["actor"],score_at(b["anchor_t"])),[]).append(b)
    chosen={}
    for (k,actor,state),bs in groups.items():
        bs.sort(key=lambda x:(x["anchor_t"],x["event_ids"]))
        for b in (bs[0],bs[-1]):chosen[(k,tuple(b["event_ids"]))]=(b,k)
    for b,k in post:
        if any(k!=j and set(b["event_ids"])&set(a["event_ids"]) for a,j in post):
            chosen[(k,tuple(b["event_ids"]))]=(b,k)
    for b,k in chosen.values():nodes.append(response(b,k))
    check(bool(chosen),"no localized non-scoring post-card action evidence")
    for b in c["post_score_bindings"]:
        eid=b["event_id"];r=roles[eid]["goal_roles"]
        check(r["score_binding"]==b and not cancelled_goal(atoms[eid]),"invalid effective score")
        nodes.append(node("post_score","scoring_outcome",b["score_beneficiary"],[eid],b["action_t_sec"],
            actor_role="score_beneficiary",score=b["score_after"],goal_event_id=eid,goal_roles=[deepcopy(r)]))
    nodes.sort(key=lambda x:(x["media_windows"][0][0],x["anchor_t"],x["node_id"]))
    # Cancellations and full-time markers are semantic context, not automatically
    # playable action windows. The referee decision may be outside the atom.
    cancelled=[{"event_id":a["event_id"],"window":a["window"],"action_t_sec":a["t"],
                "score_before":score_at(a["t"]),"score_after":score_at(a["t"]),
                "score_increment":False,"localized_decision":False}
               for a in atoms.values() if a["broadcast_phase"]=="LIVE" and hi<=a["t"]<=end
               and is_goal(a) and cancelled_goal(a)]
    terminal=[{"event_id":a["event_id"],"annotation_window":a["window"],"t":a["t"]}
              for a in atoms.values() if a["type"]=="Full_time" and a["broadcast_phase"]=="LIVE"
              and a["t"]==end and END.search(a.get("notes") or "") and not HALF.search(a.get("notes") or "")]
    check(c["post_score_bindings"] or terminal,"no localized score or terminal state")
    score_development=[c["pre_score"]]+[b["score_after"] for b in c["post_score_bindings"]]
    tasks={t["task_id"]:deepcopy(t) for t in bundle["observation_tasks"]}
    task_id="observe:red_card:"+str(index)
    check(task_id not in tasks,"duplicate task")
    tasks[task_id]={"task_id":task_id,"video_id":e["video_id"],"task_type":"red_card_narrative_review",
        "event_ids":ordered(d["event_ids"]+[x["event_id"] for x in cancelled+terminal]),
        "resolved":False,"preview_only":True,"media_windows":[],
        "questions":["Verify actual first-live dismissal and role-bound responses.",
                     "Locate any disallowed goal together with its decision, never count it as a score.",
                     "Locate terminal whistle independently; do not use a coarse terminal annotation as footage.",
                     "Assess attack/defense reorganization without asserting continuous control or causal impact."]}
    used={x for n in nodes for x in n["event_ids"]}
    blocked={x["event_id"] for x in cancelled+terminal}
    def context(a,b):
        return [{"episode_id":"red_context:"+x,"predicate":"source_event_context","actor":None,
                 "actor_role":"unassigned_context","event_ids":[x],"media_windows":windows([x]),"causal_verified":False}
                for x in ordered(atoms) if x not in used|blocked and atoms[x]["broadcast_phase"]=="LIVE"
                and a<=atoms[x]["window"][0]<atoms[x]["window"][1]<=b
                and atoms[x]["type"]!="Full_time" and eligible([x])]
    c.update(candidate_id=TID+":"+str(index+1),subjects=[side],nodes=nodes,
        score_development=score_development,cancelled_context=cancelled,
        terminal_context={"markers":terminal,"last_observed_score":score_development[-1],
                          "localized":False,"final_score_verified":False},
        observation_task_ids=[task_id],
        edges=[{"from":a["node_id"],"to":b["node_id"],"relation":"observed_narrative_order_not_direct_causation",
                "causal_verified":False} for a,b in zip(nodes,nodes[1:])],
        interval_context=[{"from":a["node_id"],"to":b["node_id"],
                           "certain_interior":[a["media_windows"][-1][1],b["media_windows"][0][0]],
                           "context_candidates":context(a["media_windows"][-1][1],b["media_windows"][0][0])}
                          for a,b in zip(nodes,nodes[1:]) if a["media_windows"][-1][1]<=b["media_windows"][0][0]],
        post_last_anchor_context_candidates=context(nodes[-1]["media_windows"][-1][1],end))
    template={"template_id":TID,"category":"关键转折故事链","subtype":"红牌冲击与攻守重构",
              "narrative_goal":["呈现红牌前比赛背景、红牌事件及之后有证据的攻防响应和真实比分变化；不预设人数优势必然获胜或因果关系。"]}
    g=compile_story({"video_id":e["video_id"],"input_tier":e["input_tier"],"template":template},
                    c,TID,tasks)
    g.update(composition_policy=POLICY,adapter_authorized=True,render_authorized=True,
             agent_seed={"file":"initial_edl.json","status":"anchor_preview","first_live_verified":False,"release_authorized":False},
             legacy_seed={"status":"not_applicable"})
    out=materialize(g,e,tasks)
    check(out["story_diagnostics"]["structurally_complete"],"missing red-card anchor")
    check(all(not set(r["event_ids"])&blocked for r in out["initial_edl"]),"unlocalized context selected")
    out["selection_report"]={"status":"ANCHOR_PREVIEW_READY","candidate_id":c["candidate_id"],
        "n_segments":len(out["initial_edl"]),"duration_sec":out["story_diagnostics"]["duration_sec"],
        "score_development":score_development,"cancelled_context":cancelled,"terminal_context":c["terminal_context"],
        "reference_used":False,"http_calls":0,"first_live_verified":False,"release_authorized":False}
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("result","evidence","graph","episodes","score","source-mp4","out-dir"):
        p.add_argument("--"+k,required=True,type=Path)
    p.add_argument("--expected-source-sha256",required=True)
    p.add_argument("--dismissal-index",type=int,default=0)
    p.add_argument("--allow-dev",action="store_true")
    a=p.parse_args();d=read(a.result)
    paths=(a.evidence,a.graph,a.episodes,a.score)
    for x in paths:
        expected=[v for k,v in d["input_sha256"].items() if Path(k).name==x.name]
        check(len(expected)==1 and sha(x)==expected[0],"frozen input mismatch "+str(x))
    check(sha(a.source_mp4)==a.expected_source_sha256,"source video mismatch")
    out=build(d,*(read(x) for x in paths),a.dismissal_index,allow_dev=a.allow_dev)
    out["selection_report"]["input_sha256"]={str(x):sha(x) for x in (a.result,*paths)}
    a.out_dir.mkdir(parents=True,exist_ok=False)
    for k in ("story_graph","materials","initial_edl","context_pool","observation_tasks","story_diagnostics","selection_report"):
        write(a.out_dir/(k+".json"),out[k])

if __name__=="__main__":main()
