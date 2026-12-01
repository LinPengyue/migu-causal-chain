# E场攻势换手 — 原始 Story Agent 正式付费实验

**入口**: `run_r3_original_agent.py` + `--prepared-dir 03_standard_v0_render_only` + 付费预算（main=3, outer=3, max-calls=24, max-cost=0.10）  
**未**重跑 V3-R / **未**重渲 V0 / **未**改 EDL / **未**强制接受反思。

## 核验
- 标准 V0 sha256: `7fb812a4d26333c7b9c47a17a86e97b56e26ff08c6e766863424ca86485ced85`（6段 / 理论 76.81s / 成片 77.044s；prepared 复用）
- `fresh_v3r=false`；`reuse_prior_story_first_hypotheses=false`

## 墙钟与成本（实测）
| 项 | 值 |
|----|----|
| `/usr/bin/time` | **121.89s** |
| report.elapsed_sec | **113.757** |
| HTTP | **1** |
| 估计费用 USD | **0.000973**（估计非发票） |

## 原生轮次结果（未强制推进）
- 主循环实际执行：**1** 轮（requested 3）
- phase8 transition: `{"schema": "v3a_phase8_transition_v1", "next_action": "STOP_NO_ACTION", "working_ref": "v0", "best_ref": "v0", "reason_codes": ["no_executable_revision_or_valid_source"], "promote": false, "stop_reason": "STOP_NO_ACTION", "continue_allowed": false, "current_round_outcome": "STOP_NO_ACTION", "record_confirmed_negative": false, "candidate_version_id": "v1", "parent_version_id": "v0", "safety": "PASS", "quality": "UNCERTAIN", "evidence": "INSUFFICIENT", "accept_candidate_ignored": true, "compared_against_best": true, "note": "candidate_accepted boolean does not drive this policy; formal release remains stricter than exploration. Budget does not discard the just-finished round outcome."}`
- `revision_applied=False`；`candidate_rendered=False`
- Story-First outer trial render：**未生成**（`outer.status=NO_NATIVE_OUTER_COMPARISON`；无独立 V1/V2/V3 成片）
- 交付：`BLOCKED`；`release_authorized=False`
- blocked_reasons: ['unresolved_without_safe_candidate_preview']

## P1
- pool proposals: **0**
- intervals: interval_01(props=0, events≈56), interval_02(props=0, events≈32), interval_03(props=0, events≈13), interval_04(props=0, events≈0), interval_05(props=0, events≈77)

## 进球锚点
- 267/269/271 baseline 保留: **True**
- 267/269/271 final 保留: **True**
- 273 出现在 final EDL: `[]`

## 素材增删替换
- EDL 相对 V0 是否变化: **False**（unchanged=True）
- 详见 `original_agent/02_round_01/edl_diff.json`、`apply_report.json`、`revision_cases.json`

## 成片路径（视频不入 git）
- V0 / formal baseline MP4: `/mnt/data4/migu/CasualStoryAgent/E_layered_phase_long_preview_v1/E_RAW_layered_phase_standard_v0_story_clean.mp4`
- V1/V2/V3 独立试剪: **未生成**
- final story symlink: `original_agent/99_final/story_final.mp4` → 同上 V0

CasualStoryAgent：`/mnt/data4/migu/CasualStoryAgent/E_layered_phase_long_preview_v1/04_original_agent_paid/`
