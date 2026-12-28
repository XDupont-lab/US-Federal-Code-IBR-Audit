# Source Data Provenance & Integrity

Raw source files (`data/raw/*`) and `ecfr_index.sqlite` are excluded from this package and reused verbatim from:

- `US-Federal-Code-CFR-Authority-Audit` `v1.0.0` (`10.5281/zenodo.25701965`): `50` upstream files (`932,851,553` bytes, listed in `data/MANIFEST_SHA256.json`).
- `US-Federal-Code-CrossRef-Audit` `v1.0.0` (`10.5281/zenodo.25702980`): `scripts/audit_common.py` and `intermediate/ecfr_index.sqlite` (`939,061,248` bytes, SHA-256 `f192583aa47780952c141c0cfd16ac4059df52524288592306ef775bc039dc6d`).

Run `python scripts/00_verify_inputs.py` to verify all checksums locally. Upstream U.S. government texts are public domain under `17 U.S.C. 105`.
