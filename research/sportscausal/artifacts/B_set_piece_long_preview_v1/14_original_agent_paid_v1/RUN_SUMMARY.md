# B场定位球长程故事 — 原始 Story Agent 正式执行

**入口**: `run_r3_original_agent.py` + `--prepared-dir 12_standard_v0_render_only` + 付费预算（main=3, outer=3, max-calls=24, max-cost=0.10）  
**未**重跑 V3-R / 未重渲 V0 / **未**调用 `audit_virtual_story_observation`。

## 核验
- 标准 V0 sha256: `97ef21cc3cbb3d48f2fc3aeb3495b62a984146e280f65c4b6c61f3860509688a`（prepared 复用）
- `fresh_v3r=false`；EDL/plan 来自冻结 `09_adapter`

## 墙钟与成本（实测）
| 项 | 值 |
|----|----|
| `/usr/bin/time` | **884.20s** |
| report.elapsed_sec | **872.337** |
| HTTP | **22** |
| 估计费用 USD | **0.082444**（估计非发票） |
| 历史标准 V0 渲染 | **66.947s**（不计入本轮 Agent） |
| 历史 V3-R | NOT_MEASURED（本轮未跑） |

分阶段墙钟（Story-First 生成 / Causal-4 / Planner / 抽帧观察 / P2 / P3 / Verifier / 各次试剪）日志无独立 elapsed：**NOT_MEASURED**，未估算。

## 轮次（原生决策，未强制推进）
- Main 实际 **1** 轮：`decision=REVISE`，EDL 变且出了 V1 候选成片；`candidate_accepted=false`，`VERIFIED=false`，`IMPROVED=false`，`retain_baseline=true`
- P3 stop: `PLANNER_KEEP`（PLANNER_KEEP）
- Outer 尝试 3 轮，`ACCEPTED_PREVIEW` 变化 3 次（研究预览，**不是**质量 IMPROVED）
- 正式 delivery 版本 **v0**；`release_authorized=false`；`HUMAN_REVIEW_REQUIRED`

## 成片（视频不入 git）
- V0: `/data2/lpy1/worktrees/migu-sportscausal-template-gen/research/sportscausal/artifacts/B_set_piece_long_preview_v1/14_original_agent_paid_v1/original_agent/01_initial_story/story_clean.mp4`
- V1 ACCEPTED_PREVIEW: `/data2/lpy1/worktrees/migu-sportscausal-template-gen/research/sportscausal/artifacts/B_set_piece_long_preview_v1/14_original_agent_paid_v1/original_agent/02_round_01/candidate_render/story_clean.mp4`
- V2 ACCEPTED_PREVIEW: `/data2/lpy1/worktrees/migu-sportscausal-template-gen/research/sportscausal/artifacts/B_set_piece_long_preview_v1/14_original_agent_paid_v1/original_agent/story_first_outer/round_02/trial_render/story_clean.mp4`
- V3 ACCEPTED_PREVIEW: `/data2/lpy1/worktrees/migu-sportscausal-template-gen/research/sportscausal/artifacts/B_set_piece_long_preview_v1/14_original_agent_paid_v1/original_agent/story_first_outer/round_03/trial_render/story_clean.mp4`
- 正式 final 快照仍为 V0（`99_final/story_final.mp4` 对齐 delivery v0）

CasualStoryAgent 镜像见 `/mnt/data4/migu/CasualStoryAgent/B_set_piece_long_preview_v1_original_agent_paid_v1/`
