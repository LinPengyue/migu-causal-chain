# E场攻势换手 — 原始 Story Agent 正式付费实验

**入口**: `run_r3_original_agent.py` + prepared V0 + 付费预算；环境按 C 场正式配置恢复 `STORY_API_ENABLE=1` / `STORY_FIRST_LLM_MODEL=DeepSeek-V4.1-Flash`（Planner=`DeepSeek-V4-Pro-0813`，Vision=`Qwen3.7-Plus`）。
**未**重跑 V3-R / **未**重渲 V0 / **未**改 EDL/算法/Prompt。

## 预算台账（累计）
- 失败误配运行（已保留）: HTTP=1, est_cost=$0.000973
- 本正式运行: HTTP=22, est_cost=$0.057592, wall=1061.32s
- **累计**: HTTP=23/24, est_cost=$0.058565/0.10, within_cap=True

## 原生结果（未强制接受）
- main rounds actual=1 / requested 3
- outer: NATIVE_OUTER_COMPARISON
- revision_applied=True; candidate_rendered=True
- delivery=HUMAN_REVIEW_REQUIRED; release_authorized=False
- blocked_reasons=[]
- phase8_transition={"schema": "v3a_phase8_transition_v1", "next_action": "STOP_NO_ACTION", "working_ref": "v0", "best_ref": "v0", "reason_codes": ["story_first_p3_caption_revision_finished"], "promote": false, "stop_reason": "PLANNER_KEEP", "continue_allowed": false, "current_round_outcome": "REPLAN_FROM_BEST", "record_confirmed_negative": false, "candidate_version_id": "v1", "parent_version_id": "v0", "safety": "UNKNOWN", "quality": "UNCERTAIN", "evidence": "INSUFFICIENT", "accept_candidate_ignored": true, "compa

## P1
- proposals=18; intervals=interval_01:GENERATED(n=0), interval_02:GENERATED(n=0), interval_03:GENERATED(n=0), interval_04:INSUFFICIENT_EVENTS(n=0), interval_05:GENERATED(n=0)

## 进球
- 267/269/271 final retained=True
- 273 in final EDL=[]

## 版本（仅实际存在）
- v0: status=V3_R, dur=77.044, sha=7fb812a4d26333c7b9c47a17a86e97b56e26ff08c6e766863424ca86485ced85, mp4=/data2/lpy1/worktrees/migu-sportscausal-template-gen/research/sportscausal/artifacts/E_layered_phase_long_preview_v1/04_original_agent_paid/original_agent/01_initial_story/story_clean.mp4
- v1: status=ACCEPTED_PREVIEW, dur=120.814, sha=9640227729d3ee08236c4836d929b872d654ecdb64693b06c06bda0ce24622aa, mp4=/data2/lpy1/worktrees/migu-sportscausal-template-gen/research/sportscausal/artifacts/E_layered_phase_long_preview_v1/04_original_agent_paid/original_agent/02_round_01/candidate_render/story_clean.mp4
- v2: status=ACCEPTED_PREVIEW, dur=184.785, sha=209566ca11fd18452d850f5acee94ece35999510312ca9368680da17a5831426, mp4=/data2/lpy1/worktrees/migu-sportscausal-template-gen/research/sportscausal/artifacts/E_layered_phase_long_preview_v1/04_original_agent_paid/original_agent/story_first_outer/round_02/trial_render/story_clean.mp4
- v3: status=NEEDS_REVISION, dur=184.785, sha=209566ca11fd18452d850f5acee94ece35999510312ca9368680da17a5831426, mp4=/data2/lpy1/worktrees/migu-sportscausal-template-gen/research/sportscausal/artifacts/E_layered_phase_long_preview_v1/04_original_agent_paid/original_agent/story_first_outer/round_02/trial_render/story_clean.mp4

- V0 canon: `/mnt/data4/migu/CasualStoryAgent/E_layered_phase_long_preview_v1/E_RAW_layered_phase_standard_v0_story_clean.mp4`
- CasualStoryAgent: `/mnt/data4/migu/CasualStoryAgent/E_layered_phase_long_preview_v1/04_original_agent_paid/`
- 误配运行保留: `artifacts/E_layered_phase_long_preview_v1/04_original_agent_paid_misconfig_missing_STORY_FIRST_LLM_MODEL/`

**experiment_completed=True**
