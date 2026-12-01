# F3 Equalization Long Preview — Zero-Paid Verification

- code_head: `f0bc195` (from `3b8449d`)
- overall: **F3_PASS**
- HTTP/render/paid/Story Agent: 0 / no / no / unchanged

## F3.0
- delta 3 files; tests 10 + 250 PASS; non-pursuit adapter identical on F2 short eq

## F3.1 F-field
- status `ANCHOR_PREVIEW_READY`; segments=4; duration=100.64s
- anchors: event_000015 / event_000247; 122/123 one segment; 209/210 cancelled setback; 244–247 in equalizer window
- input_source: FANEDIT_V1_2_ATOMIC_INPUT

## F3.2 Adapter/P1
- roles: ['opponent_opening_goal_action', 'pursuit_scoring_threat', 'pursuit_cancelled_attempt', 'equalizer_goal_action']
- P1 pairs: [['seg:1', 'seg:2'], ['seg:2', 'seg:3'], ['seg:3', 'seg:4']]
- cancel window 3297.07–3358.70 (61.63s) + visual review retained
- interval_01: events_in_llm_context=86
- interval_02: events_in_llm_context=69
- interval_03: events_in_llm_context=21

## F3.3 Cross-match
- BUILT: {'A': [], 'B': [], 'D': [], 'FRA': [], 'CRO': []}
- NOT_READY: {'A': [{'candidate_id': 'equalization:1', 'reason': 'nonlocal_score_anchor'}], 'B': [{'candidate_id': 'equalization:1', 'reason': 'unlocalized_required_score_action'}, {'candidate_id': 'equalization:2', 'reason': 'nonlocal_score_anchor'}], 'D': [{'candidate_id': 'equalization:1', 'reason': 'unlocalized_required_score_action'}, {'candidate_id': 'equalization:2', 'reason': 'unlocalized_required_score_action'}], 'FRA': [{'candidate_id': 'equalization:1', 'reason': 'unlocalized_required_score_action'}], 'CRO': [{'candidate_id': 'equalization:1', 'reason': 'missing_or_conflicting_score_binding'}]}
- NO_CANDIDATE: ['C', 'E']
- no threshold relaxation; historical artifacts untouched

