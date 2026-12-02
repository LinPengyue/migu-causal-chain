# Exp11 V4 / A7 — offline highlight research

Status: CONTROLLED_TARGET_MET_PRODUCTION_NOT_READY. No online highlight, API requests, production edits or GitHub push.

## Reproduction
Extract the A6 research archive (included dependencies here) over a clean extraction of 11.23casual_chain_exp10_integration.zip. Run from the project root:
```
python research/exp11_v4/run.py
python -m pytest -q research/exp11_v4/test_v4.py
python research/exp11_v4/validate.py
```
The final validation script expects original uploaded ZIPs at /mnt/data; change the two archive paths if reproducing elsewhere. B0, A5-3, A6 predictions are re-scored from frozen prior artifacts; A7 is actually rerun on fixed Gold Events and Exp10 strip cache. Full timeline reruns A7 using previous A5 baseline clips and cached strip outputs for 61 units (recomputed 2). No ground-truth is consumed by algorithm.py. Tests include duplicates, fake IDs, missing intermediate events, singleton goals, and exact reference/hash checks. All 1213 original source/data files byte-identical to supplied integration archive; frozen reference byte-identical to A6 archive.

## V4 evaluator
All 337 eligible manual-strip highlighter anchor groups, no fixed quota or time-bin selection. Reference variants frozen, not reannotated. Anchor detected from actual predicted event sequence using existing goal/red or qualifying shot/save/corner/free-kick semantics; maximum one prediction counted per unique reference anchor, prioritizing full correctness. Anchor P/R/F1 separate from logical completeness: full exact normalized event identity sequence (timestamp and type), category agreement, >=2 events, source identity and temporal bounds, and existing template transition validation. Strict recall = strict TP / full pool. Logical completeness = strict TP / all predictions, conservative on unmatched outputs. Schema validation is the existing annotation-mode rules, not independent causal reasoning or strict canonical matching. Exact event sequence does not establish semantic causality; team, replay, and possession data are not available in standardized input. T1 includes qualifying set pieces in addition to danger. No separate untouched test; all trials are development-set experiments on Gold Events. Precision for anchor recognition is conditional on artificial input and does not represent production precision.

## A7
- Remove fixed six-highlight quota and time-bin selection; keep anchor competition and nested-chain suppression from A6.
- Repair illegal legacy template only if evidence supports a valid alternative in the same or explicit goal/save category, using frozen rules; no relaxing legality checks.
- Test contiguous prefix extension under 5s/8s limits; final uses 8s only for T1 so T0 is not changed by prefix extension. No invented atoms. Unresolved legacy predictions remain, not deleted to improve completeness.
- All trials stored (including redundant evidence-filter trial which made no change). Selected all_repair_prefix8s_t1: 335 predicted, 327 anchor matches, 272 strict, 81.194% completeness, 80.712% strict recall; A6 strict anchor set retained (219), 53 gains. 17 legacy transition-invalid and 4 singleton outputs remain.

## Full timeline and blockers
63/63 structural checks; 359 clips (A6 310); 202 prior critical atom identities retained, 0 lost. 123 temporal overlap pairs (116 T0/T0, 7 T1/T1); 47 share event identities (40 T0/T0, 7 T1/T1). 21 transition-invalid and 13 singleton legacy outputs remain; no new candidate violates basic checked structure. Source standardized events only order,type,t_ms,event_id. Distinct replay instances cannot be confidently collapsed without identity/provenance. A8 remains pending; full timeline accuracy unmeasurable with present alignment; independent human-authored reel test and Type 5 integration pending. No claim of production acceptance.
