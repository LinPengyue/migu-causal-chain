# FanEdit Benchmark84 v1.2.3-CEF-review

Cumulative source-grounded review candidate, inheriting E and F reviews,
including the VRR protocol. The exact frozen v1.2 archive remains unchanged.

## C correction (FH-35DA83FD)

Independent user source-video review confirmed three valid goals and one
offside cancellation at 1411.009s, linked by exact source_bz_id to FanEdit
event_000152 (1411.01s). The old score 1:1 is inconsistent with the effective
score after cancellation. Correct the atomic event and its public-input
counterpart to 0:1 and explicitly describe the cancellation. Preserve the
original score in the repair ledger; the corrected effective score is not
a newly observed OCR value. Preserve event ID, event type, timestamps,
physical window, other attributes, and causal chain membership.

- ST-041: 11 -> 17 segments, 204.37 -> 289.85 seconds. Preserve complete
  original goal windows; enrich their same-window event membership and
  terminal witness. Add possession recovery, a corner, shot/save/clearance,
  corner/save, late winner shot/opponent save, and late opponent shot/save
  from source annotations. Do not assert direct causality across episodes.
- ST-042: 15 -> 14 segments, 240.37 -> 226.24 seconds. Remove opponent
  goalkeeper save from the named Rayo goalkeeper story; enrich same-window
  shot and response context. The removed source event remains available.
- ST-043 and ST-044: retain 3 and 4 original segments respectively, but
  correct the cancellation and score descriptions and enrich exact
  same-window action membership.
- ST-045 and all seven short causal chains unchanged.
- The second valid goal has conflicting shot/goal shirt numbers in its
  source annotations. Retain the evidence without asserting an unverified
  exact scorer number in the new story description.

The added clips are derived from original atomic event windows, not
Agent-proposed clipping boundaries. All modified stories passed source-ID,
native-window, chronology and active annotated non-live overlap checks
during patch authoring. This is not full visual verification or gold
certification. C is a known development match.

## Counts

| Scope | Frozen v1.2 | E/F candidate | C/E/F candidate |
|---|---:|---:|---:|
| Matches | 84 | 84 | 84 |
| Videos | 105 | 105 | 105 |
| Atomic events | 24,626 | 24,626 | 24,626 |
| Short causal chains | 674 | 674 | 674 |
| Story chains | 172 | 172 | 172 |
| Story segments | 1,509 | 1,517 | 1,522 |
| Known development matches | 5 | 7 | 8 |
| Optional development-excluded matches | 79 | 77 | 76 |

Relative to v1.2, exactly eight story rows, three exposure rows, one atomic
event and one nested public event change. All non-target JSONL rows remain
byte-identical; causal labels, video inventory, taxonomy and evaluator
remain unchanged. Earlier score patch counters are historical; this one
human correction is separately recorded.

## Rebuild and evaluation

```sh
python assemble_release.py
```

Or supply `--parent-zip /path/to/FanEdit_Benchmark84_v1.2.zip`.
The script rebuilds E/F first, applies C's exact before/after patch,
verifies immutable records and source bindings, runs 12 further frozen
evaluator regressions on 84 and 76 matches, and emits
`FanEdit_Benchmark84_v1.2.3-CEF-review.zip` only after all gates pass.

The full cumulative build and Python regression have not yet been executed.
No API calls were made. The review branch is not a released benchmark.

For existing baseline predictions, continue reporting frozen v1.2 results.
Once the common revised version is approved, C must be regenerated for
new-input evaluation because its public input changed. All other predictions
can be reused if their actual per-method inputs and configuration are
identical. E/F are reference-only changes. Old-input C predictions can be
rescored for explicitly retrospective diagnostics, not represented as
new-input performance. The 76-match subset is not a certified held-out split.
VRR is inherited unchanged; recompute it using actual valid scheduled
responses for the selected experiment version.
