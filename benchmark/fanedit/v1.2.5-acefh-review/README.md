# FanEdit Benchmark84 v1.2.5-ACEFH-review

H / Japan–Croatia, ST-194-C3E25598. Review patch based on native atomic annotations, not predictions. Add five source-bound reference segments: two opposed regulation attacks at 1:1, regulation end, extra-time kickoff, one extra-time attack/rescue. Preserve existing ten reference windows and IDs. Correct event_000437 description only, including public event input, from team 2 to team 1; retain the original observed match score and raw phase attributes. Causal labels remain unchanged; exact outcome of the sixth kick remains an independently flagged ambiguity (saved vs post). H development exposure is recorded if not already known.

Expected: 84 matches, 105 videos, 24,626 atomic events, 674 short chains, 172 stories, 1,529 story segments. H ST-194: 10 to 15 segments, +60.88 seconds. Known development count 8 if H was already marked, otherwise 9. Only H public event changes relative to v1.2.4; C and H relative to v1.2. All other input rows remain byte-identical. Never treat the old H results as new-input performance.

Build with exact v1.2.4 ZIP (SHA256 b312d39076cb622925d1cd4905791e93748dd23a1624b2766c5203b1c6b346c5):
```bash
python assemble_release.py --parent-zip /path/to/FanEdit_Benchmark84_v1.2.4-ACEF-review.zip
```
Full ZIP assembly and 12 evaluator regressions have not yet been executed. No independent video confirmation or gold claim.
