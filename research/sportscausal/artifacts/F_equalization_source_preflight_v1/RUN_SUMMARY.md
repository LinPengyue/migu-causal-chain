# F场扳平 — FanEdit v1.2 原子输入源预检

- FanEdit commit: `140e5ef751b0f64b4c249136639b9278e3a86d8a`
- match_id: `FH-1263FB6D` / video_id: `FH-1263FB6D-V96b8dd664b20`
- 输入来源: **FANEDIT_V1_2_ATOMIC_INPUT**（区别于未清洗 RAW_EVENTS_ONLY）
- 原子事件: **356**；短程因果链: **6（仅存档，不进算法）**
- F0 原始文件查找: **已取消**

## 重点检查
- 015 有效进球: **PASS**
- 210 无效进球且不进比分路径: **PASS**
- 247 有效扳平: **PASS**
- 比分 0:0→1:0→1:1: **PASS** (`['0:0', '1:0', '1:1']`)
- 主体厄瓜多尔 team_2: **PASS**
- 落后→扳平追赶素材含 210/247: **PASS**

## R3 / Adapter / P1
- fresh_general_v1: COMPLETE, HTTP=0
- R3 equalization:1: structurally_complete=false, n_edl=0, missing_required_action on score:1/score:2
- Adapter/P1: **BLOCKED**（空 EDL，fail-closed）
- 未渲染、未调用 API、未改算法、未读参考故事参与推理

**overall=SOURCE_PASS_R3_NOT_READY**
