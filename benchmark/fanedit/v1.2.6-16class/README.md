# FanEdit Benchmark84 v1.2.6-16class — build candidate

User decision: retire 苦守保平 from the official task. It has zero active reference stories; the sole original candidate ST-037-BD7F78A9 was quarantined because its match had no eligible paired causal chains. The 16 populated story subtypes remain; 84 matches, 105 sources, 24,626 atoms, 674 causal chains, 172 stories, 1,529 segments remain unchanged. All reference and public event-input bytes must match v1.2.5. No category is merged or renamed, and no historical quarantine entry is deleted.

Record FH-835FE2ED (Croatia–Belgium) as known_development because it was used for actual method development even though this subtype is now retired. Expected 10 known development matches and an optional 74-match subset, not a certified held-out split. No new input events or reference labels.

Build:
```sh
python assemble_release.py --parent-zip /path/to/FanEdit_Benchmark84_v1.2.5-ACEFH-review.zip
```
Expected parent SHA256: 57873c6505a494b70c92ac891f7d1796cccbee42d3822f663c85ce2077da06c1.

Archive and frozen evaluator regression checks are pending server execution. All future taxonomy-conditioned baselines should load the 16-class vocabulary; old prompts/outputs are historical, not new formal results. Preserve previous releases.
