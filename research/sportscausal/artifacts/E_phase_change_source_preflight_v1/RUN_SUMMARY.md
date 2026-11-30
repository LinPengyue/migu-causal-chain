# E场攻势换手源修订 Preflight（`422bf4c`）

**比赛**: 2022-12-01 加拿大vs摩洛哥  
**约束**: 零付费 / 不跑 Story Agent / 不渲 V0 / 不改算法 / FanEdit 不作推理输入  
**E0 人工连续源视频核验**: **已取消**

## 1. 源文件 vs 审计
- events/causal git blob 与 `E_source_annotation_correction_audit.json` after blob **一致**
- 事件数 273；新增 LIVE 球 267/269/271/273；153 比分订正存在
- 详见 `00_source_consistency.json`

## 2. Fresh V3-R-General
| 模式 | tier | LIVE有效进球 | 无效进球 | R3 stories | threat_phase candidates | HTTP |
|------|------|-------------:|---------:|-----------:|------------------------:|-----:|
| RAW | RAW_EVENTS_ONLY | 3 | 1 | 1 | 0 | 0 |
| HUMAN | HUMAN_ATOM_ENRICHED_DEV | 3 | 1 | 2 | 0 | 0 |

两模式均 **无额外 LIVE 有效进球**；`event_000273` 正确 `cancelled`。

## 3. 乌龙球执行者 vs 比分受益方
- 标注：`event_000271` Related_Player=`team_2_player_5`，Goal_Type=Own_Goal，notes 含「自摆乌龙」
- 比分路径：0:2 → **1:2**（left/team_1 加拿大受益）
- R2a4：`own_goal_explicit`，`score_beneficiary=team_1`，`goal_executor=null`（角色解析未抽出执行者 claim；**未改算法**）

## 4. 攻势换手焦点（HUMAN）
- attacking_threat 序列：3（team_2×2 → team_1×1）
- 主体连续 run：team_2[episode:2,episode:6]；team_1[episode:9]
- R2c `threat_phase_change` **0 candidates**（每阶段需 ≥2 episode；后段仅 1）
- 前后阶段与转折区间原子事件：见 `03_exports/HUMAN_ATOM_ENRICHED_DEV/FOCUS_REPORT.json` → `phase_change_focus`

## 5. 产物路径
- RAW: `01_fresh_raw_events_only/`
- HUMAN: `02_fresh_human_atom_enriched_dev/`
- 导出: `03_exports/{RAW_EVENTS_ONLY,HUMAN_ATOM_ENRICHED_DEV}/`（score_path / R1 / R2a4 / R2c / R3 initial_edl）

**Overall pass**: True
