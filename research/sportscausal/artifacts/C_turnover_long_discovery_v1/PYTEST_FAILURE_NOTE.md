# Pytest failure note (no algo fix)

`test_single_core_narrative_discovery.py` failed 2 cases because the unit fixture's
`r2bc_patterns.run(... turnover_to_goal)` returns **0 local candidates** under the
current relation patterns (`n local 0`). Downstream `discover()` therefore returns
an empty candidate list.

Real C/A/B/FRA discovery using recovered/frozen local turnover results still runs
and produces expanded unselected context pools.

Algorithm was **not** modified per task policy.
