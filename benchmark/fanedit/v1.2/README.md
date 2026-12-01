# FanEdit Benchmark84 v1.2 (2026-12-01)

Frozen operational comparison reference. All 84 matches and 105 video sources are retained. The archive contains 24,626 atomic events, 674 short causal chains, 172 story chains and 1,509 story segments.

## Download / reconstruct

The full ZIP could not be uploaded in a single request through the connector, so this release stores eight byte-exact binary parts. From this directory, run:

```sh
python assemble_release.py
unzip FanEdit_Benchmark84_v1.2.zip -d FanEdit_Benchmark84_v1.2
cd FanEdit_Benchmark84_v1.2
sha256sum -c SHA256SUMS
python eval_v2/regression_v12.py
```

On macOS use `shasum -a 256 -c SHA256SUMS` instead. The script validates the ZIP SHA256 `bb597e5edb3805c53ee61604bc38eeba014796751964f642621e8429774d5de7`, byte length 3436756 and each part's Git blob SHA. The reconstructed ZIP is identical to the local frozen release artifact.

## Provenance and scope

Parent: Repair Candidate 03. D-match correction: source commit `e621268f212cb62d67cd5fd0315e5efc831a6e72`, source correction blob `a764767decfec75afb563a42d3f2f3ec6bdff918`. Frozen Eval v2 commit `db25a77fe7d6b66f28abf8e9ae20ade67df1be98`; evaluator Git blob `2313cc9a8b98181788880fd58e14a7c5cf1bf9b8` unchanged. Twelve local evaluator regression checks passed; these are not model performance. Only D match content changed from C03; other 83 match record values were retained.

The archive includes the full dataset, public input, provenance, quarantine ledgers, validation and regression reports. Provisional annotation flags remain unchanged. No paid model calls. This is not a fully visually verified gold set; see the archive README and manifest for limitations, including non-exhaustive reference stories and known development matches. Do not expose GT to normal inference.
