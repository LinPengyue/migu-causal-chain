# D场返修后 — 原始 Story Agent 正式付费实验

**入口**: `run_r3_original_agent.py` + `--prepared-dir 04_standard_v0_render_only` + 付费预算（main=3, outer=3, max-calls=24, max-cost=0.10）  
**未**重跑 V3-R / **未**重渲 V0 / **未** native broadcast observation / **未** virtual observation / **未** FanEdit 作推理输入 / **未**强制接受反思。

## 核验
- 标准 V0 sha256: `6821e17947633ea019dd7a93dcd5100262271282588c94371887601b7a754f9b`（91.58s；prepared 复用，reuse elapsed 0.146s）
- EDL / plan: `180f38412dbdaedd750ecaf4f0ad0a32976264a3e388c2ccfff9acdeac5477f8` / `02b79811a48825af3793b865f9a9d5240c6528bcd0e65024be8636cb9c46079c`
- `fresh_v3r=false`；`reuse_prior_story_first_hypotheses=false`

## 墙钟与成本（实测）
| 项 | 值 |
|----|----|
| `/usr/bin/time` | **738.37s** |
| report.elapsed_sec | **728.333** |
| HTTP | **9** |
| 估计费用 USD | **0.016775**（估计非发票） |

## 原生轮次结果（未强制推进）
- 主循环实际执行：**1** 轮（requested 3）
- phase8 `stop_reason`: **STOP_NO_ACTION** / reason: `[{'next_action': 'STOP_NO_ACTION', 'reason_codes': ['no_executable_revision_or_valid_source'], 'candidate_version_id': 'v1', 'working_ref': 'v0', 'best_ref': 'v0', 'quality': 'UNCERTAIN', 'safety': 'PASS'}]`
- `revision_applied=false`；`candidate_rendered=false`；EDL 相对 V0 **未变**
- Story-First outer trial render：**未生成**（无 `story_first_outer/`；无独立 V1/V2/V3 成片）
- 交付 version：**v0**；`delivery_status=BLOCKED`；`release_authorized=false`
- blocked_reasons: ['unresolved_without_safe_candidate_preview', 'final_edl_missing_goal_anchors']

### Global Critic / Planner / Verifier（round 1）
- diagnosis_issue_count: 4
- revision_status: `{"schema": "v3a_revision_status_v1", "APPLIED": false, "VERIFIED": false, "IMPROVED": false, "safety_ok": true, "edl_changed": false, "candidate_rendered": false, "candidate_accepted": false, "vision_backed": false, "semantic_passed": false, "quality_delta": "NOT_EVALUATED", "BETTER_not_auto_IMPROVED": true, "note": "APPLIED=EDL mutated under safety; VERIFIED=accepted with vision; IMPROVED=verifie`
- llm_revision_planner decision fields preserved in `02_round_01/llm_revision_planner.json`
- verifier_report: `02_round_01/verifier_report.json`
- observe: `02_round_01/observe/layered_observe.json`

### 五个 LIVE 进球窗口保留（baseline=final EDL）
- event_000054: 保留 [{'media_in': 1770.07, 'media_out': 1780.14, 'segment_id': 'seg:3'}]
- event_000061: 保留 [{'media_in': 2172.91, 'media_out': 2182.97, 'segment_id': 'seg:4'}]
- event_000109: 保留 [{'media_in': 2682.97, 'media_out': 2693.87, 'segment_id': 'seg:5'}]
- event_000110: 保留 [{'media_in': 3238.89, 'media_out': 3248.93, 'segment_id': 'seg:6'}]
- event_000111: 保留 [{'media_in': 4627.18, 'media_out': 4636.2, 'segment_id': 'seg:7'}]

### 素材增删替换
- EDL diff / apply_report: 无有效可执行修订（`edl_unchanged`；无新增/删除/替换窗）
- 详见 `02_round_01/edl_diff.json`、`revision_cases.json`、`goal_video_repair_decisions.json`

### 进球源视频审查
- localization_summary: `{"schema": "v3_p3_first_live_localization_v1", "role": "goal_gap_goal_coverage_00_to_01", "score_before": [0, 0], "score_after": [0, 1], "score_confirmation_sec": 1890.5, "score_bounds": {"last_before": {"media_sec": 1776.5, "score_tuple": [0, 0], "source": "ocr", "status": "ok"}, "first_after": {"media_sec": 1890.5, "score_tuple": [0, 1], "source": "event_score_recognition", "event_id": "event_000055", "status": "event"}, "unknown_interval": {"media_in": 1776.5, "media_out": 1890.5}}, "n_candid`

## 成片路径（视频不入 git）
- V0 / formal baseline MP4: `original_agent/01_initial_story/story_clean.mp4`（复用 prepared V0；sha `6821e17947633ea019dd7a93dcd5100262271282588c94371887601b7a754f9b`）
- V1/V2/V3 独立试剪: **未生成**
- final_edl: `original_agent/99_final/final_edl.json`（与 V0 EDL 相同）

CasualStoryAgent：`/mnt/data4/migu/CasualStoryAgent/D_post_repair_validation_v1/11_original_agent_paid_v1/`
