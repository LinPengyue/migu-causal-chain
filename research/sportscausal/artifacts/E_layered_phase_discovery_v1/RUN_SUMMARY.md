# E Layered Phase Discovery v1 (`e621268`)

Zero-HTTP validation of isolated `layered_phase_discovery.py` over frozen R2a.4 evidence/episodes.

## Stage E2.0
- isolation `5e9b148→e621268`: **PASS**
- new tests: `10 passed in 0.03s`
- full pytest: `212 passed in 0.73s`

## Stage E2.1 E场
- 摩洛哥独立物理进攻片段（候选 phase）: **6** PASS
- 加拿大独立物理进攻片段（候选 phase）: **3** PASS
- 普通有效进球 267/269 与射门同窗去重: PASS
- 乌龙 271: 仅 `transition_score_context`，`attacking_actor_inferred=false`，不进 physical_beats: PASS
- 无效进球相关射门 272: `counter_beat_ids=[phase_beat:8]`: PASS
- RAW/HUMAN: physical beats + phase 结构一致；transition score context 中 RAW 额外带上 shot 270: 记录为可解释差异，发现结论一致: PASS
- `strict_threat_metric_eligible=false`: PASS
- E2.1: **PASS**

## Stage E2.2 Cross-match
- **A**: beats=20 (strict=10, attempt=10), dedup_delta=4, candidates=2, reason=None
- **B**: beats=13 (strict=3, attempt=10), dedup_delta=1, candidates=0, reason=no_phase_change_candidate_formed
- **C**: beats=4 (strict=0, attempt=4), dedup_delta=0, candidates=0, reason=no_phase_change_candidate_formed
- **D**: beats=12 (strict=11, attempt=1), dedup_delta=14, candidates=0, reason=no_phase_change_candidate_formed
- **FRA**: beats=14 (strict=5, attempt=9), dedup_delta=5, candidates=0, reason=no_phase_change_candidate_formed
- **CRO**: beats=8 (strict=5, attempt=3), dedup_delta=4, candidates=0, reason=no_phase_change_candidate_formed

**Overall: PASS**
