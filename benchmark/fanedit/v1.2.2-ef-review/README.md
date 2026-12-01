# FanEdit Benchmark84 v1.2.2-EF-review

Cumulative E and F annotation review candidate, preserving the frozen v1.2
archive (commit `140e5ef751b0f64b4c249136639b9278e3a86d8a`) and the complete
E-only v1.2.1 review and VRR protocol addendum.

## F source-grounded changes

- ST-114 (equalization): 5 -> 7 segments, 336.70 -> 134.86 seconds.
  Add source-annotated dribble/shot/save, corner/aerial contest, free
  kick/aerial contest and throw-in/aerial contest. Enrich goal and
  cancellation context within existing source windows. End at the equalizer.
- ST-115 (decision and turning point): 5 -> 4 segments, 439.75 -> 98.37 seconds.
  Preserve the original disallowed-goal short-chain link and event membership.
  Add the source-annotated subsequent free kick/aerial contest. Remove an
  unrelated 115.41s foul window and the overlong final-whistle window.
  Keep the original subtype, but do not claim controversy or referee error
  solely from the cancelled goal.
- Both stories remove the 236.59s terminal clip; ST-114 also removes the
  post-equalizer late shot/save clip. These events and short chains remain in
  the benchmark's atomic and causal tasks. No artificial trimming boundary.
- All retained F event bindings were checked against the frozen original
  source atoms, exact source media windows and LIVE/non-replay metadata.
  No known non-live overlap was found in these annotations. This does not
  prove first-live footage or full visual correctness. The long cancellation
  window (61.63s) remains pending independent visual review.
- The post-development review was prompted by F5, not an independent test.
  F is marked known_development. Do not infer causal links between separated
  episodes. The reference is not gold-certified.

## Combined counts

| Scope | Frozen v1.2 | E-only candidate | E+F candidate |
|---|---:|---:|---:|
| Matches | 84 | 84 | 84 |
| Video sources | 105 | 105 | 105 |
| Atomic events | 24,626 | 24,626 | 24,626 |
| Short causal chains | 674 | 674 | 674 |
| Story chains | 172 | 172 | 172 |
| Story segments | 1,509 | 1,516 | 1,517 |
| Known development matches | 5 | 6 | 7 |
| Optional development-excluded matches | 79 | 78 | 77 |

Four story rows and two match-exposure rows change relative to frozen v1.2.
All other 168 story rows, public event inputs, taxonomy, atoms, causal labels
and the evaluator remain unchanged. The optional subset is not a certified
held-out split. The earlier VRR protocol is retained on the branch and in
the candidate archive without modifying the matching evaluator.

## Rebuild from exact frozen parent

From this directory run:

```sh
python assemble_release.py
```

Or use `--parent-zip /path/to/FanEdit_Benchmark84_v1.2.zip`.
The script checks original archive digests, runs the E-only repair and its
frozen regression gate, applies F's exact before/after patch, verifies
immutable input digests and all changed records, and runs a further 12
synthetic evaluator cases for all 84 and the revised 77-match subset.
Only after all gates pass does it emit
`FanEdit_Benchmark84_v1.2.2-EF-review.zip`.

## Status

F annotation patch has been authored and checked directly against the
frozen archive data. The full combined ZIP build and Python evaluator
regressions have not yet been executed; this branch is a review candidate,
not a released benchmark. Keep ongoing baseline tests tied to frozen
v1.2. After common reference approval, rescore saved predictions for every
method using the same reference and report the version explicitly. No new
paid HTTP requests are required for reference-only rescoring.
