# C场抢断长程故事 — 原始 Story Agent 正式付费实验

**入口**: `run_r3_original_agent.py` + `--prepared-dir 10_standard_v0_render_only` + 付费预算（main=3, outer=3, max-calls=24, max-cost=0.10）  
**未**重跑 V3-R / 未重渲 V0 / **未**调用 Virtual Observation / **未**传入人工连续对照或 FanEdit / **未**复用历史 Story-First 候选 / **未**强制接受反思结果。

## 核验
- 标准 V0 sha256: `b23ae2c59e89fec9cb71635b47db5e6cf850991f1f90f8885a733af4a02f8525`（prepared 复用；reuse elapsed 0.105s）
- EDL sha256: `bdc15dfe4617e004832c770a6f592333d29ee95118cd91fd37aea744baa8dc08`
- Plan sha256: `77426546215156b009e60d1e441d22e9bbaa05eca824dfb7b1c24b64130d536c`
- `fresh_v3r=false`；`reuse_prior_story_first_hypotheses=false`

## 墙钟与成本（实测）
| 项 | 值 |
|----|----|
| `/usr/bin/time` | **761.51s** |
| report.elapsed_sec | **755.146** |
| audit.elapsed_sec | **754.91** |
| HTTP | **18** |
| 估计费用 USD | **0.038549**（估计非发票） |
| Token 合计 | **221315** |
| 历史标准 V0 渲染 | **139.375s**（不计入本轮 Agent） |
| 历史 V3-R | NOT_MEASURED（本轮未跑） |

分阶段墙钟（Story-First 生成 / Causal-4 / Planner / 抽帧观察 / P2 / P3 / Verifier / 各次试剪）日志无独立 elapsed：**NOT_MEASURED**，未估算。

### 角色 HTTP / Token / Cost（终态含 outer）
| 角色 | HTTP | Tokens | est USD |
|------|------|--------|---------|
| revision_planner | 1 | 8265 | 0.001423 |
| story_first_generator | 6 | 46004 | 0.009805 |
| story_first_p35_planner | 2 | 14569 | 0.002491 |
| story_first_p3_caption | 3 | 78216 | 0.012649 |
| story_first_p3_planner | 3 | 26289 | 0.004599 |
| vision | 3 | 47972 | 0.007582 |

模型：generator=`DeepSeek-V4.1-Flash`；planner=`DeepSeek-V4-Pro-0813`；vision=`Qwen3.7-Plus`。

## 轮次（原生决策，未强制推进）
1. **主循环实际 1 轮**（requested 3）：`decision=REVISE`，EDL 变且渲染 V1；`candidate_accepted=false`，`VERIFIED=false`，`IMPROVED=false`，`retain_baseline=true`；phase8 `STOP_NO_ACTION` / `PLANNER_KEEP`
2. **Story-First 反思**：主轮 P3 **1** 次 KEEP；outer 每轮各 **1** 次 P3 KEEP → 共 **3** 次反思轮，全部 `PLANNER_KEEP`，**0** local trim
3. **素材变更**（仅新增，无删除/裁剪/替换）
   - Outer1/V1：+`5635.35–5651.35` buildup_bridge（seg_story_first_9a738c0b…）
   - Outer2/V2：+`5597.61–5613.61`、`5620.37–5635.35`、`5672.904–5683.594`
   - Outer3/V3：+`5781.37–5814.27`（进球后→防守跟进桥）
4. **时长 / SHA256**
   - V0: 53.592s / `b23ae2c59e89fec9cb71635b47db5e6cf850991f1f90f8885a733af4a02f8525`
   - V1 ACCEPTED_PREVIEW: 69.637s / `3255a6748afdb9c1990e1d88761dc88f20ee7f3b472e8083428df8bd176b0f89`
   - V2 ACCEPTED_PREVIEW: 111.410s / `3ed804fccf74bd35b428e60c09c8e1e93abf1160e74f970e233709f75fcc59a7`
   - V3 ACCEPTED_PREVIEW: 144.336s / `caf39b3a02aa8a2bb137d6471a997823e4f4cb61dbefdf2c81650a7588ec29e2`
5. Outer 尝试 3 轮，`ACCEPTED_PREVIEW`×3（研究预览，**不是**质量 IMPROVED）
6. **FIRST_LIVE**=false；**VERIFIED**=false；**IMPROVED**=false；正式 delivery **v0**；`release_authorized=false`；`HUMAN_REVIEW_REQUIRED`

## 成片路径（视频不入 git）
- V0/formal: `original_agent/01_initial_story/story_clean.mp4` ≡ `99_final/story_final.mp4`
- V1: `original_agent/02_round_01/candidate_render/story_clean.mp4`
- V2: `original_agent/story_first_outer/round_02/trial_render/story_clean.mp4`
- V3: `original_agent/story_first_outer/round_03/trial_render/story_clean.mp4`

CasualStoryAgent 镜像：`/mnt/data4/migu/CasualStoryAgent/C_turnover_long_preview_v1/`
