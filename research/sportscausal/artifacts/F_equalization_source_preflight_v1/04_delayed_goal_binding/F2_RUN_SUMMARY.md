# F2 Delayed Goal Binding — Zero-Paid Verification

- code_head: `f7d8bcc` (delta from `d395c96`)
- overall: **F2_PASS**
- HTTP/render/paid/algo: 0 / no / no / no
- prior F1 VERDICT retained: `SOURCE_PASS_R3_NOT_READY`

## F2.0 Isolation
- new tests: 12 PASS; full sportscausal top-level: 240 PASS
- delta files only: `['research/sportscausal/goal_role_semantics.py', 'research/sportscausal/semantic_normalization.py', 'research/sportscausal/test_delayed_goal_binding.py']`

## F2.1 F-field resume
- score:1 → event_000015 @ 765.03s; score:2 → event_000247 @ 3770.86s
- both `witnessed_delayed_score_confirmation`; confirms 1022.96 / 4022.80
- event_000210 cancelled, unbound; subject team_2; no missing_required_action
- EDL uses real event windows; Adapter/P1 OK (ctx 296, HTTP 0)

### Catch-up candidates between valid goals
- 122_123_shot_save:
  - event_000122 t=None preds=None
  - event_000123 t=None preds=None
- 209_210_invalid_goal:
  - event_000209 t=None preds=None
  - event_000210 t=None preds=None
- interest_atoms:
  - event_000122 t=None None
  - event_000123 t=None None
  - event_000209 t=None None
  - event_000210 t=None None
  - event_000244 t=None None
  - event_000245 t=None None
  - event_000246 t=None None

## F2.2 Cross-match
- A/B/C/D/E/FRA/CRO: bindings **identical** to frozen baselines; no new delayed; no cancelled wrongly bound
- accepted template EDL artifacts not overwritten

