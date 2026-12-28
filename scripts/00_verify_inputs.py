#!/usr/bin/env python3
"""
00_verify_inputs.py — Verify upstream SHA-256 manifest and sibling SQLite index for Batch 4.
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CROSSREF = REPO_ROOT.parent / "US-Federal-Code-CrossRef-Audit"
DEFAULT_AUTH = REPO_ROOT.parent / "US-Federal-Code-CFR-Authority-Audit"

sys.path.insert(0, str(DEFAULT_CROSSREF / "scripts"))
from audit_common import resolve_ecfr_db, sha256_file  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-root", default=None, help="Root holding data/raw/")
    ap.add_argument("--ecfr-db", default=None, help="Path to ecfr_index.sqlite")
    args = ap.parse_args()

    raw_base = Path(args.data_root) if args.data_root else DEFAULT_AUTH
    manifest = json.loads((REPO_ROOT / "data" / "MANIFEST_SHA256.json").read_text(encoding="utf-8"))
    entries = [(m["local_name"], m) for m in sorted(manifest["files"], key=lambda x: x.get("local_name", ""))]

    ok = 0
    bad = 0
    for rel, meta in entries:
        fp = raw_base / rel
        if not fp.exists():
            fp = raw_base / "data" / "raw" / rel
        if not fp.exists():
            print(f"MISSING: {rel} (under {raw_base})")
            bad += 1
            continue
        if sha256_file(fp) != meta.get("sha256", ""):
            print(f"MISMATCH: {rel}")
            bad += 1
        else:
            ok += 1

    ecfr_db = resolve_ecfr_db(args.ecfr_db, DEFAULT_CROSSREF)
    if not ecfr_db.exists():
        print(f"MISSING ECFR_SQLITE: {ecfr_db}")
        return 1
    ec_sha = sha256_file(ecfr_db)
    con = sqlite3.connect(ecfr_db)
    meta = dict(con.execute("SELECT key, value FROM meta").fetchall())
    con.close()

    print(f"MANIFEST: ok={ok} bad={bad} total={len(entries)} (base={raw_base})")
    print(
        f"ECFR_SQLITE: {ecfr_db.name} bytes={ecfr_db.stat().st_size} sha256={ec_sha} "
        f"div5={meta.get('total_div5_parts')} div8={meta.get('total_div8_sections')}"
    )
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
