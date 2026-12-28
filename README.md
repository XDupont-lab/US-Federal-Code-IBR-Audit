# US-Federal-Code-IBR-Audit

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25703372.svg)](https://doi.org/10.5281/zenodo.25703372)

> Deterministic, `PYTHONHASHSEED`-invariant `1 CFR Part 51` Incorporation by Reference (IBR) and legacy GPO Access URL audit across all 49 active titles of the eCFR (`227,294` sections, current through `2026-12-22`).

*Release status:* `v1.0.0` published on GitHub and archived on Zenodo ([`10.5281/zenodo.25703372`](https://doi.org/10.5281/zenodo.25703372); concept DOI `10.5281/zenodo.25703371`). Reuses `scripts/audit_common.py` and `intermediate/ecfr_index.sqlite` from `US-Federal-Code-CrossRef-Audit` `v1.0.0` (`10.5281/zenodo.25702980`) and the SHA-256-verified raw snapshots from `US-Federal-Code-CFR-Authority-Audit` `v1.0.0` (`10.5281/zenodo.25701965`).

## Verified Findings (`v1.0.0`)

- **Population:** `4,161` active eCFR sections matching `incorporated by reference` or `incorporation by reference` (top titles: Title 40 `1,038`, Title 46 `777`, Title 21 `485`, Title 49 `316`, Title 30 `148`, Title 10 `122`, Title 29 `110`), plus a full-corpus scan of all `227,294` sections for retired GPO Access URLs.
- **Hub-aware `5 U.S.C. 552(a)` coverage (`1 CFR § 51.9(b)(5)`):**
  - `2,439` `covered_part_hub`
  - `1,003` `covered_self`
  - `239` `covered_linked_hub`
  - `11` `covered_552_no_sub_a` (`results/b4_ibr_552_without_sub_a.csv`: `16 CFR 1261.2` citing `5 U.S.C. 552 and 1 CFR part 51` without `(a)`, plus `10` FOIA `552`/`552(b)` sections)
  - `6` `typo_522a_only` (Parts where only non-existent `5 U.S.C. 522(a)` appears, with no valid `552(a)` anywhere in the Part)
  - `463` `missing_552a_part_wide` (mostly non-`1 CFR part 51` internal incorporation wording in SEC Title 17, FAR Title 48, and grant rules; `16` sit inside Parts that mention `1 CFR part 51`, of which `12` explicitly link to the four `522(a)`-typo hubs)
- **Verified `5 U.S.C. 522(a)` typos in IBR clauses (`results/b4_ibr_522a_typos.csv`):** `11` of `11` confirmed (`7 CFR 1755.405`, `10 CFR 434.701`, `20 CFR 718.5`, `21 CFR 177.1210`, `30 CFR 75.833`, `38 CFR 39.63`, `40 CFR 799.2155`, `40 CFR 799.4360`, `43 CFR 419.1`, `46 CFR 197.510`, `49 CFR 561.4`).
- **Dynamic/prospective edition candidates under `1 CFR § 51.1(f)` (`results/b4_ibr_dynamic_candidates.csv`):** `15` raw hits retained for transparent review (most are fixed-edition disclaimers or unrelated doctrines). Substantive hits after reading full sentences: `43 CFR 3176.8` ("The use of later editions of API RP-49 is deemed to comply"), `30 CFR 285.825` (conditional later-edition compliance), and `47 CFR 80.1085` ("most recent edition" of the IMO GMDSS Master Plan, standalone carriage sentence).
- **Pre-1970 mandatory SDO editions (`results/b4_ibr_pre1970_sdo_editions.csv`):** `158` verified mentions (`14` from `1950–1959`, `144` from `1960–1969`), after rejecting `8` whitespace-preceded standard-ID false positives (`SAE J-1928` 5x, `SAE J-1942` 3x) while retaining dot-qualified editions such as `ASME BPVC.II.A-2021` (`1,992` total dated SDO edition mentions). `141` of `158` (`89.2%`) are in Title 29 (OSHA), reaching back to `ASME Code-1950`.
- **Retired GPO Access URLs (`results/b4_legacy_gpo_access_urls.csv`):** `11` active sections across the entire eCFR still link to `access.gpo.gov`, `gpoaccess.gov`, or `ecfr.gpoaccess.gov` (incl. `40 CFR 1602.2` with `su__docs`, and `48 CFR 901.105-1` / `901.105-3`). Additionally, `760` active IBR sections still carry the legacy `http://www.archives.gov/federal_register/code_of_federal_regulations/ibr_locations.html` URL.

## Quick Start

```bash
python scripts/00_verify_inputs.py
python scripts/01_audit_ibr_1cfr51.py
python scripts/02_verify_outputs_manifest.py
```

## Licensing

- **Scripts (`scripts/`):** MIT License.
- **Documentation & outputs (`README.md`, `REPRODUCIBILITY.md`, `methods/`, `docs/`, `results/`):** CC BY 4.0.
- **Upstream eCFR / U.S. Code XML:** U.S. Government public domain (`17 U.S.C. 105`), not redistributed.
