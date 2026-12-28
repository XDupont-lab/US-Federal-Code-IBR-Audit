#!/usr/bin/env python3
"""
01_audit_ibr_1cfr51.py — Batch 4: 1 CFR Part 51 Incorporation by Reference (IBR) Audit.

Reuses scripts/audit_common.py and intermediate/ecfr_index.sqlite from
US-Federal-Code-CrossRef-Audit (zero new downloads, pure Python 3.12 stdlib).
Deterministic across PYTHONHASHSEED (no timing in JSON, explicit sort keys).

Hardened fixes over scratch prototype:
- Rejects letter-prefixed 4-digit standard IDs (e.g., 'SAE J-1928', 'SAE J-1942',
  'ASTM D-1945') so they are never miscounted as edition years 1928/1942/1945.
- Separates '5 U.S.C. 552' without '(a)' (e.g., 16 CFR 1261.2) into its own bucket
  ('covered_552_no_sub_a') instead of lumping it into 'missing_552a_part_wide'.
- Tracks 'has_1cfr51_self' / 'has_1cfr51_part_hub' explicitly so internal SEC/FAR/NOFO
  'incorporated by reference' wording is distinguishable from 1 CFR part 51 approvals.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sqlite3
import sys
import time
from collections import Counter
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CROSSREF = REPO_ROOT.parent / "US-Federal-Code-CrossRef-Audit"
sys.path.insert(0, str(DEFAULT_CROSSREF / "scripts"))

from audit_common import resolve_ecfr_db, sorted_counter_items  # noqa: E402

IBR_RE = re.compile(r"\bincorporat(?:ed|ion)\s+by\s+reference\b", re.I)
HAS_552A_RE = re.compile(r"\b5\s+U\.?\s*S\.?\s*C\.?\s*(?:§+\s*)?552\s*\(\s*a\s*\)|\bsection\s+552\s*\(\s*a\s*\)\s+of\s+title\s+5", re.I)
HAS_552_BARE_RE = re.compile(r"\b5\s+U\.?\s*S\.?\s*C\.?\s*(?:§+\s*)?552(?![a-zA-Z0-9]|\s*\(\s*a\s*\))", re.I)
HAS_522A_RE = re.compile(r"\b5\s+U\.?\s*S\.?\s*C\.?\s*(?:§+\s*)?522\s*\(\s*a\s*\)", re.I)
HAS_1CFR51_RE = re.compile(r"\b1\s+CFR\s+part\s+51\b", re.I)

LINKED_SEC_FULL_RE = re.compile(r"\b(?:see|in|under|to)\s+(\d{1,2})\s+CFR\s+(?:§+\s*)?(\d+(?:-\d+)?\.\d+[a-zA-Z0-9-]*)", re.I)
LINKED_SEC_LOCAL_RE = re.compile(r"\b(?:see|in|under|listed\s+in|found\s+in|set\s+forth\s+in)\s+(?:§+|sec(?:tion)?\.?)\s*(\d+(?:-\d+)?\.\d+[a-zA-Z0-9-]*)", re.I)
LINKED_PART_FULL_RE = re.compile(r"\b(?:see|in|under)\s+(\d{1,2})\s+CFR\s+part\s+(\d+(?:-\d+)?[a-zA-Z]?)", re.I)
LINKED_PART_LOCAL_RE = re.compile(r"\b(?:see|in|under)\s+part\s+(\d+(?:-\d+)?[a-zA-Z]?)", re.I)

DYNAMIC_RE = re.compile(
    r"\b(?:"
    r"(?:most\s+recent|latest|newest|current|currently\s+effective)\s+(?:edition|version|revision)|"
    r"as\s+(?:subsequently\s+)?amended\s+from\s+time\s+to\s+time|"
    r"future\s+(?:amendments?|revisions?|editions?)|"
    r"subsequent\s+(?:amendments?|revisions?|editions?)|"
    r"later\s+(?:amendments?|revisions?|editions?)|"
    r"updated\s+edition"
    r")\b",
    re.I,
)
NEGATION_RE = re.compile(
    r"\b(?:"
    r"no\s+(?:later|subsequent|future)|"
    r"not\s+(?:includ\w*|incorporat\w*|appl\w*|any\s+later|subject)|"
    r"does\s+not\s+include|"
    r"do\s+not\s+include|"
    r"without\s+(?:any\s+)?(?:later|subsequent|future)|"
    r"exclusive\s+of|"
    r"exclud(?:e|es|ing)|"
    r"except\s+as\s+noted|"
    r"other\s+than|"
    r"prohibited|"
    r"are\s+not\s+included|"
    r"approved\s+by\s+the\s+director"
    r")\b",
    re.I,
)
MONTHS = r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:t\.?|tember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)"
SDO_NAMES = r"(?:ASTM|ANSI|ISO|IEEE|NFPA|ASHRAE|ASME|API|UL|SAE)"

# Requires explicit edition delimiter and stops before quotes / IBR boilerplate
SDO_EDITION_RE = re.compile(
    rf"\b({SDO_NAMES})\b"
    rf"(?:\s+[A-Z0-9./-]+){{0,3}}?"
    rf"(?:"
    rf"[:\-]\s*(19[2-9]\d|20[0-2]\d)(?!\d)|"
    rf"\(\s*(?:{MONTHS}\.?\s+)?(19[2-9]\d|20[0-2]\d)\s*\)|"
    rf"\s+(19[2-9]\d|20[0-2]\d)\s+(?:ed(?:ition|\.)?|Handbook|Code)\b|"
    rf",\s*(19[2-9]\d|20[0-2]\d)\s+ed(?:ition|\.)?\b|"
    rf"\s+{MONTHS}\.?\s+(19[2-9]\d|20[0-2]\d)(?!\d)"
    rf")",
    re.I,
)
# Reject whitespace-preceded standard identifiers like 'SAE J-1928', 'SAE J-1942', 'ASTM D-1945'
# without rejecting dot-qualified edition years like 'ASME BPVC.II.A-2021'.
STD_ID_FALSE_YEAR_RE = re.compile(r"(?<=\s)(?:J|D|E|F|A|B|C|M|P|Z)\s*-\s*(19[2-9]\d|20[0-2]\d)\b")
SDO_CHUNK_SPLIT_RE = re.compile(r'[;\u201d"]|\bIBR\s+approved\b|\bincorporated\s+by\s+reference\b', re.I)

GPO_LEGACY_RE = re.compile(r"https?://(?:www\.|ecfr\.)?(?:access\.gpo\.gov|gpoaccess\.gov)\S*", re.I)
ARCHIVES_IBR_RE = re.compile(r"https?://www\.archives\.gov/federal_register/code_of_federal_regulations/ibr_locations\.html", re.I)


def write_csv(path: Path, headers: list[str], rows: list[list]) -> None:
    with path.open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(headers)
        w.writerows(rows)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ecfr-db", default=None)
    ap.add_argument("--out-dir", default=None)
    args = ap.parse_args()

    t0 = time.time()
    ecfr_db = resolve_ecfr_db(args.ecfr_db, DEFAULT_CROSSREF)
    if not ecfr_db.exists():
        print(f"MISSING {ecfr_db}", file=sys.stderr)
        return 1
    out_dir = Path(args.out_dir) if args.out_dir else (REPO_ROOT / "results")
    out_dir.mkdir(parents=True, exist_ok=True)

    con = sqlite3.connect(ecfr_db)
    ibr_rows = con.execute(
        """
        SELECT s.title, s.part_num, s.sec_norm, s.xml_n, s.heading, s.body_text
        FROM sections_fts f
        JOIN sections s ON s.rowid = f.rowid
        WHERE s.is_reserved = 0
          AND (sections_fts MATCH '"incorporated by reference" OR "incorporation by reference"')
        ORDER BY s.title, s.ord
        """
    ).fetchall()

    sec_has_552a: set[tuple[int, str]] = set()
    part_has_552a_hub: set[tuple[int, str]] = set()
    part_has_1cfr51_hub: set[tuple[int, str]] = set()

    for t, pnum, sn, xml_n, hd, body in ibr_rows:
        if HAS_552A_RE.search(body):
            if sn:
                sec_has_552a.add((t, sn))
            if pnum:
                part_has_552a_hub.add((t, pnum))
        if HAS_1CFR51_RE.search(body) and pnum:
            part_has_1cfr51_hub.add((t, pnum))

    extra_hubs = con.execute(
        """
        SELECT s.title, s.part_num, s.sec_norm, s.body_text
        FROM sections_fts f
        JOIN sections s ON s.rowid = f.rowid
        WHERE s.is_reserved = 0
          AND (sections_fts MATCH '"1 CFR part 51"')
        ORDER BY s.title, s.ord
        """
    ).fetchall()
    for t, pnum, sn, body in extra_hubs:
        if HAS_552A_RE.search(body):
            if sn:
                sec_has_552a.add((t, sn))
            if pnum:
                part_has_552a_hub.add((t, pnum))
        if pnum:
            part_has_1cfr51_hub.add((t, pnum))

    cov_counts = Counter()
    title_ibr_counts = Counter()
    sdo_counts = Counter()
    decade_counts = Counter()
    typo_522a_rows = []
    bare_552_rows = []
    missing_552a_rows = []
    dynamic_rows = []
    old_ed_rows = []
    rejected_std_ids = 0
    archives_ibr_count = 0

    for t, pnum, sn, xml_n, hd, body in ibr_rows:
        title_ibr_counts[t] += 1
        h552a = bool(HAS_552A_RE.search(body))
        h552_bare = bool(HAS_552_BARE_RE.search(body))
        h522a = bool(HAS_522A_RE.search(body))
        h51 = bool(HAS_1CFR51_RE.search(body))

        if ARCHIVES_IBR_RE.search(body):
            archives_ibr_count += 1

        if h522a:
            m = HAS_522A_RE.search(body)
            ctx = body[max(0, m.start() - 80):min(len(body), m.end() + 100)]
            typo_522a_rows.append([t, xml_n, pnum, hd[:90], ctx[:240]])

        if h552a:
            cov = "covered_self"
        elif (t, pnum) in part_has_552a_hub and pnum != "":
            cov = "covered_part_hub"
        else:
            linked_ok = False
            for m in LINKED_SEC_FULL_RE.finditer(body):
                if (int(m.group(1)), m.group(2).lower().rstrip(".,;:")) in sec_has_552a:
                    linked_ok = True
                    break
            if not linked_ok:
                for m in LINKED_SEC_LOCAL_RE.finditer(body):
                    if (t, m.group(1).lower().rstrip(".,;:")) in sec_has_552a:
                        linked_ok = True
                        break
            if not linked_ok:
                for m in LINKED_PART_FULL_RE.finditer(body):
                    if (int(m.group(1)), m.group(2).lower().rstrip(".,;:")) in part_has_552a_hub:
                        linked_ok = True
                        break
            if not linked_ok:
                for m in LINKED_PART_LOCAL_RE.finditer(body):
                    if (t, m.group(1).lower().rstrip(".,;:")) in part_has_552a_hub:
                        linked_ok = True
                        break
            if linked_ok:
                cov = "covered_linked_hub"
            elif h522a:
                cov = "typo_522a_only"
            elif h552_bare:
                cov = "covered_552_no_sub_a"
                mb = HAS_552_BARE_RE.search(body)
                ctx = body[max(0, mb.start() - 80):min(len(body), mb.end() + 100)]
                bare_552_rows.append([t, pnum, xml_n, int(h51), hd[:90], ctx[:240]])
            else:
                cov = "missing_552a_part_wide"
                m0 = IBR_RE.search(body)
                ctx = body[max(0, m0.start() - 80):min(len(body), m0.end() + 120)] if m0 else body[:200]
                missing_552a_rows.append([t, pnum, xml_n, int(h51), int((t, pnum) in part_has_1cfr51_hub), hd[:90], ctx[:240]])

        cov_counts[cov] += 1

        for m_ibr in IBR_RE.finditer(body):
            win = body[max(0, m_ibr.start() - 100):min(len(body), m_ibr.end() + 180)]
            m_dyn = DYNAMIC_RE.search(win)
            if not m_dyn:
                continue
            if NEGATION_RE.search(win[max(0, m_dyn.start() - 55):min(len(win), m_dyn.end() + 65)]):
                continue
            dynamic_rows.append([t, pnum, xml_n, m_dyn.group(0), hd[:80], win[:260]])
            break

        for chunk in SDO_CHUNK_SPLIT_RE.split(body):
            if len(chunk) < 10:
                continue
            for m_sdo in SDO_EDITION_RE.finditer(chunk):
                tok = m_sdo.group(0).strip()
                if STD_ID_FALSE_YEAR_RE.search(tok):
                    rejected_std_ids += 1
                    continue
                sdo = m_sdo.group(1).upper()
                yr_str = next((g for g in m_sdo.groups()[1:] if g), "")
                if not yr_str:
                    continue
                yr = int(yr_str)
                sdo_counts[sdo] += 1
                decade_counts[(yr // 10) * 10] += 1
                if yr <= 1969:
                    old_ed_rows.append([t, pnum, xml_n, sdo, yr, tok[:80], hd[:80]])

    gpo_rows = con.execute(
        """
        SELECT s.title, s.part_num, s.xml_n, s.heading, s.body_text
        FROM sections_fts f
        JOIN sections s ON s.rowid = f.rowid
        WHERE s.is_reserved = 0
          AND (sections_fts MATCH '"access.gpo.gov" OR "gpoaccess.gov"')
        ORDER BY s.title, s.ord
        """
    ).fetchall()
    legacy_gpo_rows = []
    for t, pnum, xml_n, hd, body in gpo_rows:
        for m in GPO_LEGACY_RE.finditer(body):
            url = m.group(0).rstrip(").,;:\"'")
            ctx = body[max(0, m.start() - 60):min(len(body), m.end() + 80)]
            legacy_gpo_rows.append([t, pnum, xml_n, int(bool(IBR_RE.search(body))), url, ctx[:220]])

    con.close()

    typo_522a_rows.sort()
    bare_552_rows.sort()
    missing_552a_rows.sort()
    dynamic_rows.sort()
    old_ed_rows.sort()
    legacy_gpo_rows.sort()

    write_csv(out_dir / "b4_ibr_522a_typos.csv", ["cfr_title", "cfr_sec", "part_num", "heading", "context"], typo_522a_rows)
    write_csv(
        out_dir / "b4_ibr_552_without_sub_a.csv",
        ["cfr_title", "part_num", "cfr_sec", "has_1cfr51_self", "heading", "context"],
        bare_552_rows,
    )
    write_csv(
        out_dir / "b4_ibr_missing_552a_part_wide.csv",
        ["cfr_title", "part_num", "cfr_sec", "has_1cfr51_self", "has_1cfr51_part_hub", "heading", "context"],
        missing_552a_rows,
    )
    write_csv(
        out_dir / "b4_ibr_dynamic_candidates.csv",
        ["cfr_title", "part_num", "cfr_sec", "matched_phrase", "heading", "window"],
        dynamic_rows,
    )
    write_csv(
        out_dir / "b4_ibr_pre1970_sdo_editions.csv",
        ["cfr_title", "part_num", "cfr_sec", "sdo", "year", "matched", "heading"],
        old_ed_rows,
    )
    write_csv(
        out_dir / "b4_legacy_gpo_access_urls.csv",
        ["cfr_title", "part_num", "cfr_sec", "is_ibr_sec", "url", "context"],
        legacy_gpo_rows,
    )

    missing_with_1cfr51_part = sum(1 for r in missing_552a_rows if r[4] == 1)
    old_by_title = Counter(r[0] for r in old_ed_rows)
    old_by_sdo = Counter(r[3] for r in old_ed_rows)

    summary = {
        "total_ibr_sections": len(ibr_rows),
        "archives_gov_ibr_locations_sections": archives_ibr_count,
        "coverage_552a": sorted_counter_items(cov_counts),
        "missing_552a_in_1cfr51_part": missing_with_1cfr51_part,
        "ibr_522a_typo_sections": len(typo_522a_rows),
        "ibr_552_no_sub_a_sections": len(bare_552_rows),
        "dynamic_candidates": len(dynamic_rows),
        "sdo_dated_edition_mentions_total": sum(sdo_counts.values()),
        "sdo_rejected_std_id_false_years": rejected_std_ids,
        "sdo_counts": sorted_counter_items(sdo_counts),
        "edition_decades": [[k, v] for k, v in sorted(decade_counts.items())],
        "pre1970_sdo_mentions": len(old_ed_rows),
        "pre1970_by_title": sorted_counter_items(old_by_title),
        "pre1970_by_sdo": sorted_counter_items(old_by_sdo),
        "legacy_gpo_access_url_hits": len(legacy_gpo_rows),
        "legacy_gpo_access_sections": len(gpo_rows),
        "top_ibr_titles": sorted_counter_items(title_ibr_counts)[:15],
    }
    (out_dir / "b4_summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print(f"BATCH 4 DONE in {time.time() - t0:.2f}s | ibr_secs={len(ibr_rows):,}", file=sys.stderr)
    print(f"  552a_coverage={sorted_counter_items(cov_counts)}")
    print(f"  missing_in_1cfr51_part={missing_with_1cfr51_part} | bare_552={len(bare_552_rows)} | 522a_typos={len(typo_522a_rows)}")
    print(f"  dynamic={len(dynamic_rows)} | pre1970_sdo={len(old_ed_rows)} (rejected_std_ids={rejected_std_ids}) | legacy_gpo={len(legacy_gpo_rows)}")
    print(f"  decades={sorted(decade_counts.items())}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
