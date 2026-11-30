# D场返修后工程验证（`b72e358`）

HTTP=0；未改算法；未跑 Story Agent；FanEdit 仅作基准修订产物，未作推理输入。
产物根：`artifacts/D_post_repair_validation_v1/`（未覆盖历史实验目录）。

## 1. FanEdit v1.1.1-d-review
- status: `PROVISIONAL_PARTIAL_SOURCE_CORRECTION_NOT_GOLD` / `THREE_MISSING_GOALS_HUMAN_LOCALIZED_THREE_REPLAY_WINDOWS_EXCLUDED`
- 冻结 v1.1 未改；其余 83 场事件/短链/故事链字节级不变
- 移除回放事件 10 + ann_0008；新增 LIVE 进球 3；修订射门时刻 3
- D LIVE 进球（FanEdit）：['event_000054', 'event_000061', 'event_000109', 'event_000110', 'event_000111']
- counts: {'atomic_events': 25015, 'causal_chains': 749, 'story_chains': 173, 'story_segments': 1540}（base {'atomic_events': 25022, 'causal_chains': 750, 'story_chains': 173, 'story_segments': 1536}）

## 2. Fresh V3-R
- 目录：`01_fresh_v3r_general/`（enrich→strip831→evidence→R1→R2a4→R2bc→R3）
- Evidence Goals：['event_000054', 'event_000061', 'event_000109', 'event_000110', 'event_000111']（5）
- 墙钟：16.12s

## 3. 长程交替威胁 + Adapter
- discovery: **ANCHOR_PREVIEW_READY**；runs=7；selected=9
- Adapter: **ADAPTER_PREPARED_ZERO_HTTP**；EDL **9** 段 / **91.24s**
- plan SHA: `02b79811a48825af3793b865f9a9d5240c6528bcd0e65024be8636cb9c46079c`
- edl SHA: `180f38412dbdaedd750ecaf4f0ad0a32976264a3e388c2ccfff9acdeac5477f8`

## 4. 五 LIVE 进球 / 比分绑定 / 回放 / EDL
| event | evidence | R2a4 | goal_beat | EDL |
|-------|----------|------|-----------|-----|
| event_000054 | True | True | True | True |
| event_000061 | True | True | True | True |
| event_000109 | True | True | True | True |
| event_000110 | True | True | True | True |
| event_000111 | True | True | True | True |

- 比分绑定成功：['event_000054', 'event_000111']
- 比分绑定缺失：['event_000061', 'event_000109', 'event_000110']（记录实测，未改算法）
- 回放事件进入 EDL：无
- 与确认回放窗重叠选段：无
- EDL narrative_order / 媒体时间轴：True / True

## 5. 标准 V0
- status: **RENDERED_ONLY**；HTTP=0
- MP4：91.58s（theory 91.24s，Δ 0.34s）
- SHA256：`6821e17947633ea019dd7a93dcd5100262271282588c94371887601b7a754f9b`
- renderer：`phase5_delivery.render_dual_delivery`；accurate_seek=True
- 墙钟：175.31s

CasualStoryAgent：`/mnt/data4/migu/CasualStoryAgent/D_post_repair_validation_v1/`
