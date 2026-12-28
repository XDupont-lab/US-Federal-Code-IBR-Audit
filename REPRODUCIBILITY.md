# Reproducibility Guide

Pure Python 3.12 standard library only (zero third-party runtime packages). Reuses `scripts/audit_common.py` and `intermediate/ecfr_index.sqlite` from sibling repo `US-Federal-Code-CrossRef-Audit` `v1.0.0`.

## 1. Determinism

- Verified byte-identical across `PYTHONHASHSEED=111` and `PYTHONHASHSEED=999` (`results/OUTPUT_SHA256.json`).
- Approximate runtime on 7800X3D: `~7.8 s` per full run over `4,161` IBR sections and `227,294` eCFR sections via SQLite FTS5.

## 2. Verified Inputs

- `data/MANIFEST_SHA256.json`: `50` upstream files (`932,851,553` bytes total, OLRC U.S. Code `119-154` ZIP + `49` active eCFR XML titles)
- `ecfr_index.sqlite`: `939,061,248` bytes, SHA-256 `f192583aa47780952c141c0cfd16ac4059df52524288592306ef775bc039dc6d` (`9,708` `DIV5` Parts, `227,294` `DIV8` sections)

## 3. Commands

```bash
python scripts/00_verify_inputs.py
python scripts/01_audit_ibr_1cfr51.py
python scripts/02_verify_outputs_manifest.py
```

## 4. Outputs (`results/`)

1. `b4_ibr_522a_typos.csv` (`11` rows)
2. `b4_ibr_552_without_sub_a.csv` (`11` rows: `16 CFR 1261.2` + `10` FOIA `552`/`552(b)` rows)
3. `b4_ibr_dynamic_candidates.csv` (`15` rows)
4. `b4_ibr_missing_552a_part_wide.csv` (`463` rows; `16` in Parts referencing `1 CFR part 51`)
5. `b4_ibr_pre1970_sdo_editions.csv` (`158` rows)
6. `b4_legacy_gpo_access_urls.csv` (`11` rows)
7. `b4_summary.json`
8. `OUTPUT_SHA256.json` (exact byte sizes and SHA-256 digests of items 1–7)
