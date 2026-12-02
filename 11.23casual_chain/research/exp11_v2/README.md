# Exp11-V2 offline highlight research

Status: research candidate only. Original archive / Exp10 / existing evaluation and production API unchanged. Zero paid APIs. No online highlight. Not a real full-video highlight benchmark.

## Run (from 11.23casual_chain root, archive with research/exp11 and research/exp11_v2)
```
python research/exp11_v2/audit_alignment.py
python research/exp11_v2/prepare.py
python research/exp11_v2/run_baseline.py
python research/exp11_v2/run_trials.py
python research/exp11_v2/validate.py
python -m pytest -q research/exp11_v2/test_eval.py
```
validate.py uses prior research/exp11/cache.json (included as dependency in this package) and original zip at /mnt/data/11.23casual_chain_exp10_integration.zip. Adjust paths for another machine. The reference SHA is recorded; do not regenerate after algorithm selection. Original source Gold uses 3 pre-existing goal-to-own_goal changes relative to the raw export, not introduced here. See alignment_audit.json. 

## Protocol
63 video units, 437 frozen manual strip chains, 1739 Gold Events (existing evaluator dedup by exact time and normalized type; no new filtering). References derive from manual chain evidence, not algorithm selected windows. Explicit T0 goal/own goal/red; T1 shot with save/clearance/corner or free kick with shot. 337 eligible anchor groups; mandatory T0 plus fixed time-diverse T1 fill to six gives 287 reference clips. T2 disabled in both algorithms. Strict one-to-one maximal cardinality after exact anchor + category + first/last event keys; keys are normalized type and timestamp, not original global IDs. Optional T1 selection has no unique human answer; flexible pool precision and T0 coverage are supplementary. Input includes only atoms from the manual chains, so this is an engineering proxy, not independent full-video accuracy. All experiments on development data, no held-out test claim. 100 chains outside the T0/T1 policy are not reference candidates, but their atoms remain input.

## Experiments
B0-V2 157/287 strict, 232 outputs, F1 60.50%. Category guard 159 TP. Ungated strip prefix expansion 179 TP, but 3 new invalid transitions; reject. Safe candidate 176 TP, 232 outputs, F1 67.82%; 19 gains, 0 losses; 22 expanded clips, 25 added events, 35.773s added total, no accepted category changes. Source strip must share category and exact input identities of anchor and all existing core events, margin >=0.08; only adjacent buildup events, gap <=5s, span <=25s, cap 10, stop at hard boundaries. Existing selector unchanged. Transition regression rejected; existing invalid transitions may remain. This does not prove causal relation across teams; inputs lack reliable team/possession info. Confidence/margin retained as legacy score and explicitly marked, not recalibrated. No production integration or Git push. 

## Full timeline structural regression
All 63 units, fixed no-T2 protocol, 144 clips (51 units reused exact prior cache, 12 rerun). 8 changed, 12 added events, 13.020s additional clip duration, zero new neighboring overlaps. All clip IDs, anchor metadata, original core event identities and count retained. No new invalid transitions. No full-timeline precision/recall due to unaligned raw reference exports. 1213 original files byte-identical after filename encoding normalization; 7 tests pass. Full outputs and per-case matches in JSON reports. Next: independent aligned manual reel reference, real full-event-stream evaluation, then candidate selection and API type5 regression.
