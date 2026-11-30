# D场交替威胁长程 Preview + Adapter（`bc4b8c2`）

同步 ChatGPT 提交后仅做工程验证；**未**改算法 / **未**拆条 / **未**渲染 / **未**付费 Story Agent / **未**用 FanEdit。HTTP=0。

## 1. 单元测试
72 passed / 0.74s → `pytest_output.txt`

## 2. D场长程发现与 R3 Preview
入口：`alternating_narrative_preview.py`（修复后冻结严格候选 `alternating_threats:1`）

| 项 | 实测 |
|----|------|
| discovery status | **ANCHOR_PREVIEW_READY** |
| actor runs / beats | **9** / **13** |
| selected / unselected | **10** / **3** |
| EDL 段数 / 理论时长 | **10** / **100.33s** |
| 跨主体冲突 | [] |

### 审计要点
- Episode→物理情节映射：**完整**（15/15）
- 进球候选窗口（goal_action beats=3）：**全部 selected**
- 未选情节：['beat:3', 'beat:5', 'beat:8'] → 均在 `story_graph.context_candidates`（inter_anchor）
- EDL：narrative_order 递增；无相邻媒体重叠；无重复 event 集合
- 观察任务：源 5 条全部保留（含 4×`missing_goal_localization` 未定位比分变化）

攻势阶段（run）与选中情节见 `08_r3/long_discovery.json` / `PREVIEW_AUDIT.json`。

## 3. Adapter / 原始 P1（`09_adapter`）
- status: **ADAPTER_PREPARED_ZERO_HTTP**；story_id=`alternating_threats:1:long`；P1 HTTP=0
- `a_story_template_context` 含：subjects、run_index 阶段编号、initial_story_structure、goal_targets（已绑定进球）、context_policy（长程上下文搜索策略）
- P1 区间 9 个；未选情节均可在对应 gap inventory 中重新进入：
  - beat:3/`event_000042` → interval_02
  - beat:5/`event_000056,57` → interval_03
  - beat:8/`event_000075` → interval_05

## 4. 跨比赛（修复后冻结严格候选）
| 比赛 | 结果 | 原因/产物 |
|------|------|-----------|
| A | ANCHOR_PREVIEW_READY | 3 段 / 33.26s |
| B | NO_STRICT_CANDIDATE | 仅 team_1 威胁，无法交替 |
| C | NO_STRICT_CANDIDATE | attacking_threat=0 |
| FRA | NO_STRICT_CANDIDATE | 仅 team_1 威胁 |
| CRO | NO_STRICT_CANDIDATE | 仅 team_1 威胁 |

无候选时**未强制生成**故事；详见 `CROSS_MATCH_REPORT.json`。

## 5. 耗时
- pytest 0.74s；D preview 0.06s；adapter 0.17s；cross-match 0.053751s

产物根：`artifacts/D_alternating_long_preview_v1/`
