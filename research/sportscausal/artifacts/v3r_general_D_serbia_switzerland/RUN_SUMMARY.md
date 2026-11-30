# D场 塞尔维亚vs瑞士 — Fresh V3-R 零付费预检

**入口**: `run_fresh_v3r_general.py`（无 `--template-id`，保留全部模板 + 严格交替威胁 / 混合比分上下文独立结果）  
**输入层级**: `HUMAN_ATOM_ENRICHED_DEV`（`--causal-atoms-json` + `--allow-dev`）  
**算法**: 现有 8.31 production rule-only 短链；**未**改算法 / **未**渲染 / **未**跑 Story Agent / **未**用 FanEdit 作算法输入  
**HTTP=0 / API Cost=0**

## 1. 输入核验
| 项 | 值 |
|----|----|
| 视频 | `/mnt/data4/migu/2022-12-03 塞尔维亚vs瑞士.mp4` |
| 视频 SHA256 | `35392511902ca8913d1d491b24b30f1d579a198c659866161c3d33b18fa3b778` |
| ffprobe 时长 | **8054.468s**（HEVC 1920x1080@50, AAC） |
| 事件 JSON | `data/交付_out/2022-12-03 塞尔维亚vs瑞士.json`（自 `11.23casual_chain/data/足球第一批` 导入；交付目录原先缺失） |
| 事件 SHA256 | `cbb368db79d3d36b4ac3972f4af671b949f1f91ff337c1483c962d1ba3818cc3` |
| causal atoms | 同目录 `*_causal.json` / SHA256 `7add0b5a4c50936bd12d9e865ffdda46337e45fe89f50cdbcec7cb6149a56423` |
| 事件数 | **108**（LIVE **94** / REPLAY **14**） |
| 时间轴 | event_time ∈ [422.96, 7790.74] ⊆ 视频时长；标注 video.duration 与 ffprobe 一致 |
| team_1 / team_2 | **塞尔维亚** / **瑞士**（来自 JSON `teams`，非文件名臆测） |
| score-left-team | **team_1**（独立交叉核验：2队进球→右列 0:0→0:1；1队进球→左列 0:1→1:1） |

详见 `INPUT_AUDIT.json`。

## 2. Fresh 运行
- 状态: **COMPLETE**；墙钟 **/usr/bin/time 12.14s**
- enrich: raw 108 → enriched 108（atoms 18 全部 duplicate skip，注入 0）
- strip831: **30** chains；adapt **30**；evidence atoms **94**；score_nodes **6**
- R2bc candidates: comeback1 / equalization2 / lead_preservation1 / threat_phase_change1
- R3 stories: **9**（含 alternating_threats×1 + alternating_threats_score_context×1）

分阶段墙钟: **NOT_MEASURED**（manifest 无独立 elapsed）。

## 3. 交替威胁审计（严格 vs 混合）
| 项 | 严格 `alternating_threats` | 混合 `alternating_threats_score_context` |
|----|---------------------------|----------------------------------------|
| attacking_threat episodes | **14**（team_1:7 / team_2:7） | 同左（混合假设，**不可**计入严格威胁指标） |
| attacking_attempt | **13**（team_1:6 / team_2:7） | — |
| R2a4 候选数 | **1** | **1** |
| actor_runs | team2→1→2→1→2→1→2→1→2（9 runs） | 无独立 actor_runs 字段；R3 source 含 `mixed_role_runs` |
| 跨主体窗口重叠 | episode:2 ↔ episode:4（同窗 636.29–646.33） | 同左 |
| 比分绑定 | 已绑定 **1**（0:0→0:1 / team_2 / event_000054）；未绑定 **4** | `strict_threat_metric_eligible=false`；score_only=0；unassigned=[] |
| 主体证据 | annotated_shot / dangerous_shot_result / keeper-note opponent / independent_goal_action | **不得**把比分受益方当进攻主体 |

完整节点/事件窗/短链支持见 `ALTERNATING_THREATS_AUDIT.json` + `ALTERNATING_THREATS_INVENTORY.csv`。

## 4. R3 现有结果（未做新长程选择/阈值/裁剪）
| 模板 | 候选 | 语义锚点 | 物理EDL段 | 理论时长 |
|------|------|----------|-----------|----------|
| alternating_threats | 1 | **14** | **13** | **131.34s** |
| alternating_threats_score_context | 1 | **14** | **13** | **131.34s** |

- 严格故事 `strict_threat_metric_eligible=true`；混合故事为独立假设（R3 summary 亦标 eligible 字段，但审计上**不**并入严格威胁识别统计）。
- 进球覆盖：故事图 goal-like 节点见审计 JSON；比分路径 5 次变化仅 **1** 次完成 LIVE goal 唯一定位绑定。
- 攻势阶段分布：见 `phase_predicate_actor_distribution` / inventory CSV。

## 5. 产物路径
`research/sportscausal/artifacts/v3r_general_D_serbia_switzerland/`
- `fresh_general_v1/`（完整 Fresh）
- `INPUT_AUDIT.json`
- `ALTERNATING_THREATS_AUDIT.json`
- `ALTERNATING_THREATS_INVENTORY.csv`
- `RUN_SUMMARY.md`
- `RUNTIME_PROFILE.json`
