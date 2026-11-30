# D场 Story-First 续跑（Adapter role-only repair → native outer）

**入口**: `resume_story_first_after_adapter.py` + 新 Adapter pack + prior `11_original_agent_paid_v1`（STOP_NO_ACTION / planner parse failure）  
**预算**: max-calls=15 / max-cost-usd=0.083225（承接原 24/$0.10 剩余）  
**未**重跑 V3-R / **未**重渲 baseline V0 / **未**改算法或标注 / **未** FanEdit 作推理 / **未**提升 first_live。

## Stage 0（跨模板隔离）
- 0.1 数据/算法隔离: **PASS**（`101471f`→`c44c1b3`）
- 0.2 Adapter 回归: **PASS**（blocking 17/17；D 验收 5 goal_action / 9 seg / 91.24s）
- 0.3 pytest: **PASS**（`202 passed`）
- 详见 `00_cross_template_regression/00_STAGE0_VERDICT.json`

## Stage 2–3
- Adapter: `ADAPTER_PREPARED_ZERO_HTTP`；9 seg；91.24s；5 goal_actions；`first_live_verified=false`
- Preflight: `CONTINUATION_PREPARED_ZERO_HTTP`；HTTP=0；复用 P1 候选 **29**

## Stage 4 付费续跑（实测）
| 项 | 值 |
|----|----|
| status | **NATIVE_OUTER_RETURNED** |
| elapsed_sec | **1073.644** |
| HTTP | **15** / 15 |
| 估计费用 USD | **0.038765** / 0.083225 |
| 累计（prior+续跑）HTTP | **24** |
| 累计估计费用 | **0.05554** |
| P3 | `PLANNER_KEEP`；preview_accepted=True |
| Outer | attempted=3 / requested=3 |
| first_live_verified | **false** |
| release_authorized | **false** |
| preview_only / fresh_e2e | true / false |

## EDL
| 版本 | n_seg | theory_s | sha256 |
|------|------:|---------:|--------|
| baseline_candidate | 9 | 91.24 | `d8c9d82dca0670d8…` |
| trial_edl | 10 | 108.86 | `5ea2ac8092127af4…` |
| v0 | 9 | 91.24 | `d8c9d82dca0670d8…` |
| v1 | 10 | 108.86 | `5ea2ac8092127af4…` |
| v2 | 11 | 124.86 | `0a7bcae3f0853a01…` |
| v3 | 14 | 174.78 | `5156987ea44ee547…` |

## 成片（视频不入 git）
- v0_prior_story_clean: `artifacts/D_post_repair_validation_v1/11_original_agent_paid_v1/original_agent/01_initial_story/story_clean.mp4` sha `6821e17947633ea019dd7a93dcd5100262271282588c94371887601b7a754f9b` (30882374 bytes)
- trial_story_clean: `artifacts/D_story_first_resume_v1/11_paid_resume/trial_render/story_clean.mp4` sha `51a7b3b58e0e1ff8452b88db68d98b4cd6b703ebbd1d947d4c917ae19514f578` (36602327 bytes)
- outer_r2_story_clean: `artifacts/D_story_first_resume_v1/11_paid_resume/story_first_outer/round_02/trial_render/story_clean.mp4` sha `f4a830ea2fe9a3dd09c1bf02076cad0597f1d8665e09964379ac179015ab5060` (39924220 bytes)

## 门禁
- `first_live_verified=false`；未宣称 FIRST_LIVE
- `release_authorized=false`；ACCEPTED_PREVIEW ≠ IMPROVED
- 研究预览续跑，非正式交付

CasualStoryAgent：`/mnt/data4/migu/CasualStoryAgent/D_story_first_resume_v1/`
