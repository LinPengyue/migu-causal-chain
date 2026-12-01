# FanEdit Benchmark84 v1.2.1-E-review

E-only annotation repair candidate, based on the frozen v1.2 release commit
`140e5ef751b0f64b4c249136639b9278e3a86d8a`.

The committed `E_annotation_repair.json` contains exact before/after records,
source atoms and the change ledger. These records were derived from the
frozen parent archive, not from predicted EDL boundaries. The annotation
review was prompted by E's development experiments; E is a known development
match and must not be presented as independent held-out evidence.

| Scope | Before | After |
|---|---:|---:|
| Matches | 84 | 84 |
| Video sources | 105 | 105 |
| Atoms | 24,626 | 24,626 |
| Causal chains | 674 | 674 |
| Story chains | 172 | 172 |
| Story segments | 1,509 | 1,516 |
| Known development matches | 5 | 6 |
| Optional development-excluded matches | 79 | 78 |

ST-053 (lead preservation): 5 to 10 segments; 63.54 to 137.27 seconds.
ST-054 (threat phase change): 10 to 12 segments; 125.11 to 148.83 seconds.
ST-055 and ST-057 remain unchanged. All 170 other stories remain unchanged.
Only E's exposure metadata changes in matches.jsonl; all atoms, causal
chains, videos, public event inputs and the evaluator are immutable.

## Reconstruct and verify

Run from this directory with the frozen v1.2 parent parts checked out:

```sh
python assemble_release.py
```

Or with an existing exact parent ZIP:

```sh
python assemble_release.py --parent-zip /path/to/FanEdit_Benchmark84_v1.2.zip
```

The script verifies the complete parent SHA256, every original checksum,
exact before rows, native windows and active non-live overlap; applies only
the committed replacement records; and executes the unchanged frozen
evaluator's 12 synthetic regressions for all 84 and the revised 78-match
optional subset. It emits the revised archive only on success.

## Status and limitations

The replacement data were authored and checked directly against the source
atoms and actual parent story records. Full Python ZIP rebuild and frozen
evaluator execution are **pending** at the time of this patch commit. Do
not claim those regressions have passed before executing the script.
The repair remains provisional; no independent visual/first-live
certification is asserted, and no new gold labels are claimed.

Keep existing comparisons tied to v1.2. If the revised candidate is
approved, evaluate all methods against the same revised reference, not
only the development Agent.
