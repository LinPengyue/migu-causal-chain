| prediction | reference | n_seg | dur | F1@0.5 | mIoU | Event F1 | event_f1_status |
|---|---|---:|---:|---:|---:|---:|---|
| old_v0 | v1.2.3-CEF-review | 21 | 162.78 | 0.2143 | 0.2121 | 0.1538 | strict_mapped |
| old_v0 | v1.2.4-ACEF-review | 21 | 162.78 | 0.2667 | 0.2951 | 0.5333 | strict_mapped |
| old_v1 | v1.2.3-CEF-review | 25 | 224.98 | 0.1875 | 0.1641 | 0.1395 | strict_mapped |
| old_v1 | v1.2.4-ACEF-review | 25 | 224.98 | 0.2353 | 0.2292 | 0.5000 | strict_mapped |
| old_v2 | v1.2.3-CEF-review | 28 | 270.18 | 0.1714 | 0.1409 | 0.1304 | strict_mapped |
| old_v2 | v1.2.4-ACEF-review | 28 | 270.18 | 0.2162 | 0.1972 | 0.4776 | strict_mapped |
| old_v3 | v1.2.3-CEF-review | 31 | 309.29 | 0.1579 | 0.1255 | 0.1224 | strict_mapped |
| old_v3 | v1.2.4-ACEF-review | 31 | 309.29 | 0.2000 | 0.1760 | 0.4571 | strict_mapped |
| focused_v0 | v1.2.3-CEF-review | 12 | 87.40 | 0.3158 | 0.3289 | 0.2400 | strict_mapped |
| focused_v0 | v1.2.4-ACEF-review | 12 | 87.40 | 0.3810 | 0.4527 | 0.6957 | strict_mapped |

Attribution:
- ST-080 7→9 segments / 94.54→117.60s; equalizer+leadup added; same-window membership enriched. Improves Event F1/mIoU for ALL predictions vs v1.2.4 without algorithm change.
- Business-focused arc omits first deficit goal and earlier montage; same frozen inputs. Compare focused_v0 vs old_v0 under the SAME reference version.
