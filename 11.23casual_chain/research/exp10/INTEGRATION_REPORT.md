# Exp10 Final engineering integration report

Branch: `research/strip-exp10-integration-20261130`  
Base research freeze: `b0cfae7` (on `research/strip-exp10-20261130`)  
Original 11.23 delivery commit: `46291df`

## What changed in this integration

1. **Exp5-D3 identity NMS sourced** (default **off**):
   - `ScoredSegment.identity` holds ordered full-window event IDs from `events[seg.i0:seg.i1+1]` (not truncated classify input).
   - Attached in `score_segment_chain4`.
   - `_same_chain_redundant` / `post_score_candidate_nms` / `finalize_strip_selection` take `identity_nms_d3`.
   - Wired from profile `strip.identity_nms_d3` in batch strip and `OnlineStripEngine`.
2. **`research/exp10/online.json`**: set `"identity_nms_d3": true` (offline profile unchanged; post NMS off).
3. **`research/exp10/reproduce.py`**: removed process-local monkeypatch; relies on sourced flag.
4. **Tests**: `research/exp10/test_identity_nms_d3.py` (9 cases).

No changes to evaluators, datasets, event-type maps, story/highlight algorithms, or `production.json` defaults.

## Source change list (algo)

| File | Role |
|------|------|
| `algo/causal_chain2/timeline_highlights.py` | `identity` field; D3 gate on `_same_chain_redundant`; NMS flag |
| `algo/causal_chain6/strip_pipeline.py` | attach full-window IDs; pass D3 through finalize / batch |
| `algo/causal_chain6/online_strip_engine.py` | pass D3 from profile into finalize |
| `research/exp10/online.json` | enable D3 for online research profile |
| `research/exp10/reproduce.py` | no monkeypatch |
| `research/exp10/test_identity_nms_d3.py` | D3 unit tests |
| `research/exp10/INTEGRATION_REPORT.md` | this report |

Prior Exp7–Exp10 cumulative diffs vs `46291df` remain as on the freeze branch (rule_confidence_v2, key_event_support, adaptive_confirm, keeper_save_anchor, etc.).

## Metrics reproduction (Gold Events, rule-only)

| Dataset / mode | P | R | F1 | P50 | P90 | Match target |
|---|---:|---:|---:|---:|---:|:---:|
| FanEdit offline | 93.42 | 91.33 | **92.36** | - | - | yes |
| FanEdit online | 83.45 | 85.31 | **84.37** | 8.00s | 52.82s | yes |
| delivery offline | 93.86 | 83.98 | **88.65** | - | - | yes |
| delivery online | 81.60 | 79.18 | **80.37** | 8.00s | 45.88s | yes |

Reports: `reports/exp10_integration/{fanedit,delivery}_{offline,online}.json`

## Regression / acceptance

| Check | Result |
|-------|--------|
| `python research/exp10/test_confirm.py` | 8/8 OK |
| `python research/exp10/test_identity_nms_d3.py` | 9/9 OK |
| `production.json` `identity_nms_d3` default | false (legacy path) |
| Legacy offline smoke (`--profile production`, 2 matches) | OK |
| Real short event stream (offline + online engine) | OK |
| `pytest api/tests` | **58 passed** |
| Paid API | not called |
| Independent holdout / remote FanEdit byte-hash | still open (per freeze README) |

## How to reproduce

```bash
cd 11.23casual_chain
export PYTHONPATH=$PWD/algo:$PWD/eval
python research/exp10/test_confirm.py
python research/exp10/test_identity_nms_d3.py
python research/exp10/reproduce.py fanedit offline --out reports/exp10_integration/fanedit_offline.json
python research/exp10/reproduce.py fanedit online --out reports/exp10_integration/fanedit_online.json
python research/exp10/reproduce.py delivery offline --out reports/exp10_integration/delivery_offline.json
python research/exp10/reproduce.py delivery online --out reports/exp10_integration/delivery_online.json
```

## Review notes

- Research profiles only; do not merge to production delivery branch until reviewed.
- Online P90 ≤45s target still not met (FanEdit 52.82s).
- FanEdit / delivery share source videos; not an independent generalization test.
