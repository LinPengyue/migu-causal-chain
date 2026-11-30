# Exp10 strip research handoff (2026-11-30)

Status: **research candidate, not a production release**. Base commit:
`46291df0adfb473f5b13b2bb313f1e0db8ef2a13`. Six algorithm files are byte-identical
to the locally tested cumulative Exp7-D8 + Exp8-D4 + Exp9-D1 + Exp10-E5/D0 source.
Original production profiles, API, evaluator, datasets, story/highlight code are
not changed on this branch. All new algorithm switches are opt-in.

## Reproduce before integration

From `11.23casual_chain/`, using the existing project dependencies:

```bash
python research/exp10/test_confirm.py
python research/exp10/reproduce.py fanedit offline --out reports/exp10_fanedit_offline.json
python research/exp10/reproduce.py fanedit online --out reports/exp10_fanedit_online.json
python research/exp10/reproduce.py delivery offline --out reports/exp10_delivery_offline.json
python research/exp10/reproduce.py delivery online --out reports/exp10_delivery_online.json
```

The two JSON profiles are frozen research configurations, not replacements for
production.json (their internal name/description retain the original profile metadata).
The runner installs the exact Exp5-D3 process-local identity NMS wrapper; this
is essential to reproduce the Online metrics. Do not run the standard evaluator
directly with the new profile and expect identical results before integrating NMS.

Local handoff rerun: 8/8 tests and all four full evaluations passed, with exact
aggregate counts and media latency matching Exp10 FINAL.

| Dataset / mode | Videos | Gold | Strict TP | Predictions/tracks | P | R | F1 | P50 s | P90 s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| FanEdit offline | 99 | 715 | 653 | 699 | 93.42 | 91.33 | 92.36 | - | - |
| FanEdit online | 99 | 715 | 610 | 731 | 83.45 | 85.31 | 84.37 | 8 | 52.82 |
| delivery offline | 63 | 437 | 367 | 391 | 93.86 | 83.98 | 88.65 | - | - |
| delivery online | 63 | 437 | 346 | 424 | 81.60 | 79.18 | 80.37 | 8 | 45.882 |

Rule-only, Gold Events, unchanged strict matching. Offline uses per-gold-clip
oracle events; online uses the evaluator's existing merged event stream and
one-to-one track matching. No extra input cleaning, no paid API, no future events.
Latency is media time, not wall-clock API latency. FanEdit is v1.1.1-d-review,
known development excluded (34); 99 videos, 715 chains. Local benchmark ZIP
SHA256: 2968aa12d5449728b45ed54d43983dd26490d285d3ebe60e73335fa9fb59a940.
Remote index summary matches; its recorded benchmark directory differs from
the local build, and the full remote dataset has not been byte-verified.
If needed rebuild with the unchanged `scripts/build_fanedit_datasets.py --benchmark-dir <v1.1.1-d-review>`.
For an archive with #U-escaped delivery directory names, use a read-only
symlink mirror with decoded directory names and pass its parent as --data-root;
do not edit the annotation files.

## Cursor integration checklist

1. Work on a separate integration branch; do not change the original delivery
   branch or story/highlight algorithms. Review the six source changes and
   reproduce the table above before any further changes.
2. Formalize Exp5-D3 in source, with a default-off flag. Attach the ordered
   full-window event IDs at scoring time (not the truncated classification
   input); preserve original redundancy predicate AND same terminal event ID
   AND event-ID-set Jaccard >= 0.30. If any ID is missing, retain legacy behavior.
   Preserve repeated input events. No global monkeypatch in production. Add
   tests for same/different terminal IDs, overlap, missing IDs, default-off
   equivalence, and online/offline parity. Do not alter the evaluator.
3. Preserve separate profiles: offline pre/post/window/step = 120/60/180/90 s,
   max_events=20, post NMS off; online = 60/15/90/45 s, max_events=20,
   post NMS on, identity NMS D3, keeper_save_anchor_v1, 8 s anchor wait,
   cache_selection. Both use rule_confidence_v2 and key_event_support_v1.
4. Verify profile-off legacy behavior, profile-on exact reproduction, all
   previous tests, independent unseen matches, real event streams, callback/API
   contract, and hybrid LLM/VLM integration. Exp10 cache assumes append-only
   scored pools and static match configuration; reset clears it. Exp10 options
   are disabled for hybrid LLM/VLM. Raw rule score is not a calibrated probability.
5. Freeze only after review. No further parameter search on these two sets
   unless a specific regression demands it. They overlap in source videos
   and are not an independent generalization test.

The final 8-second window is fixed, not an adaptive learned policy. Delivery
F1 is ~0.0022 percentage points below Exp9 despite identical rounded F1.
P90 <=45 s target was not achieved. Selection-cache counts are not wall-clock
speedup. No production API or independent holdout verification has been done.
The full local experiment archive exp10_results.zip (SHA256
2d26fe217ee4964576ae604f749a2590acd81a9c4c00ab96da2c0b98323a5556) remains
outside GitHub; no raw video or annotation data was newly uploaded.
