# D场交替威胁语义修复 — 工程验证（`d63f4e4`）

同步：`dff6cb8` + `d63f4e4`（locative shooter 消歧）。本轮**未**修改算法，仅复用冻结 Evidence + score_path 重跑 R1→R2a.4→R2bc→R3。

## 1. 单元测试
模块：`test_v3r_general` / `test_causal_episodes` / `test_event_relation_graph` / `test_r2a4_roles` / `test_r2bc_patterns` / `test_r3_story_pipeline` / `test_run_fresh_v3r_general`  
结果：**111 passed**（0.85s）→ `pytest_output.txt`

## 2. D场修复前后对比（基线 `v3r_general_D_serbia_switzerland/fresh_general_v1`）

### event_000009
| 项 | 修复前 | 修复后 |
|----|--------|--------|
| notes | `2队带球到1队禁区射门` | 同左 |
| attacking_attempt.actor | **team_1** | **team_2** |
| attacking_threat.actor | **team_1** | **team_2** |
| membership | attempt+threat 各属 team_1（仅 000009） | 同属 **team_2**，并与 event_000010 合并 |

### 全场威胁 Episode
| 项 | 前 | 后 |
|----|----|----|
| attacking_threat n | **14**（t1:7 / t2:7） | **15**（t1:6 / t2:9） |
| attacking_attempt n | 13（t1:6 / t2:7） | 见 SEMANTIC_DIFF |

### actor_runs（严格交替威胁候选）
- 前：`2(1)→1(2)→2(3)→1(3)→2(1)→1(1)→2(1)→1(1)→2(1)`
- 后：`2(3)→1(1)→2(3)→1(3)→2(1)→1(1)→2(1)→1(1)→2(1)`

### 跨主体媒体窗口重叠
- 前：`[episode:2, episode:4]`
- 后：**[]**（已消除）

### R3
| 模板 | 锚点 前→后 | EDL段 前→后 | 理论时长 前→后 |
|------|------------|-------------|----------------|
| alternating_threats | 14→15 | 13→13 | 131.34s→131.34s |
| score_context | 14→15 | 13→13 | 131.34s→131.34s |

## 3. 跨比赛回归（A/B/C/FRA/CRO）

| 比赛 | 威胁主体变化 | 归因 |
|------|--------------|------|
| **D** | event_000009 team_1→team_2；威胁 14→15；重叠清除 | **locative 修复生效** |
| A | 无 | 与 r2a4_preflight 一致 |
| B | 无 | 与 r2a4_preflight 一致 |
| C | R1/R2a4 与 frozen Fresh **字节级一致**；R2bc `turnover_to_goal` 0→1 | **非 locative**（R2bc 相对 C Fresh 提交的代码漂移） |
| FRA | 同上；R2bc `turnover_to_goal` 0→1 | **非 locative**（R2bc 代码漂移） |
| CRO | 无 | 与 frozen Fresh 一致 |

完整结构化对比：`CROSS_MATCH_REPORT.json` / `SEMANTIC_DIFF.json`。

## 4. 运行时
- HTTP=0 / API Cost=0
- pytest 0.85s；六场 R1–R3 管线合计约 **1.063048s**
- 未重跑 8.31 拆条；未渲染；未付费；未用 FanEdit

产物：`artifacts/D_alternating_threats_semantic_repair_v1/`
