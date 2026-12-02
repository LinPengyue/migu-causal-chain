# Exp10 + Exp11-A10 Final RC — Cursor integration

- Base branch: `research/strip-exp10-integration-20261130` @ `3c1aa30`
- Integration branch: `integrate/exp10-exp11-a10-final-rc-20261202`
- Patch: `HANDOFF/runtime_update.patch` (`git apply --check` clean; baseline zip SHA matched)
- Runtime enable: `MIGU_STRIP_PROFILE=exp10_online` + `MIGU_HIGHLIGHT_MODE=exp11_a10`
- Protocol unchanged: Type 1–4 strip; Type 5 / chainType 19 post-match highlight; no online highlight

## Acceptance (rule-only, 2026-12-02)

| Suite | Result |
|---|---|
| pytest api/tests + exp10 unit | **78 passed** |
| verify controlled 0–63 | counts match; semantic parity **63/63**; V4 logic 81.79 / P 97.61 / R 97.03 / F1 97.32 / strict recall 81.31 |
| verify full 0–63 | known exact_parity **63/63**; lost_critical **0** |
| delivery offline strip | logic **83.98** / P **93.86** / R **83.98** / F1 **88.65** (367/437, pred 391) |
| delivery online strip | logic **79.18** / P **81.60** / R **79.18** / F1 **80.37**; P50 **8s**; P90 **45.882s** |

Not deployed. Default remains legacy unless env vars set.
