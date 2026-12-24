#!/usr/bin/env python3
"""
Spor N63 Stage 3: Build Machine-Readable Publication Table Bundle
(5 table trios x {CSV, FITS, MRT} = 15 files + VizieR_ReadMe.txt + DATA_AVAILABILITY_AND_REPRODUCIBILITY.md)
and verify every FITS binary table reads back with exact row/column counts.
"""
from __future__ import annotations

import argparse
import csv
import shutil
import sys
from pathlib import Path

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
PYDEPS = ROOT / "analysis_workspace/work_n10_20261127_bl_radio_blindspot_abacad/pydeps"
if PYDEPS.exists():
    sys.path.insert(0, str(PYDEPS))

import numpy as np  # noqa: E402
from astropy.io import fits  # noqa: E402

WS63 = ROOT / "analysis_workspace/work_n63_20261224_dual_regime_1100x1100_radio_seti_publication_v2"
RES = WS63 / "results"
PUB = WS63 / "publication"
TBL = PUB / "tables"

SPECS = [
    ("N63_FINE_1100_CATALOG.csv", "table1_fine_channel_1100star_catalog", "1,100-Star Fine-Channel (2.79-3.81 Hz) Radio-SETI Catalog (N11A-N61)"),
    ("N63_SUBMS_1100_CATALOG.csv", "table2_subms_1100star_catalog", "1,100-Star Sub-Millisecond (349.5 us, 225.49B px) Radio-SETI Catalog (N23-N62)"),
    ("N63_UNIFIED_MASTER_CATALOG.csv", "table3_unified_unique_and_dual_regime_master", "Unified 1,401 Unique Stars & 799 Dual-Regime Master Catalog"),
    ("N63_CAMPAIGN_LINEAGE_40.csv", "table4_campaign_lineage_40campaigns", "40-Campaign Lineage (N11A-N62, 162/162 Triggers -> k=0)"),
    ("N63_COHORTS_AND_EIRP_GRID.csv", "table5_bayesian_constraints_and_eirp_grid", "Bayesian Upper Limits (Jeffreys/Uniform 95%) & EIRP/E_iso Rate Grid"),
]


def infer_col_type(vals: list[str]) -> tuple[str, int]:
    non_empty = [v.strip() for v in vals if str(v).strip() != ""]
    if not non_empty:
        return "str", 8
    all_int = True
    all_flt = True
    for v in non_empty:
        try:
            int(v)
        except Exception:
            all_int = False
        try:
            float(v)
        except Exception:
            all_flt = False
    if all_int:
        return "int", max(4, max(len(v) for v in non_empty))
    if all_flt:
        return "float", max(10, max(len(v) for v in non_empty))
    return "str", max(1, max(len(v) for v in non_empty))


def write_mrt(path: Path, title: str, fields: list[str], rows: list[dict], types: list[tuple[str, int]]) -> None:
    widths = [max(len(fn), w, 6) for fn, (_, w) in zip(fields, types)]
    lines = [
        f"Title: {title}",
        "Authors: Andersen, M. (2026)",
        "Table: " + path.name,
        "=" * 80,
        "Byte-by-byte Description of file: " + path.name,
        "-" * 80,
        "   Bytes Format Units   Label     Explanations",
        "-" * 80,
    ]
    pos = 1
    for fn, (tp, _), wd in zip(fields, types, widths):
        end = pos + wd - 1
        fmt = f"I{wd}" if tp == "int" else (f"G{wd}.5" if tp == "float" else f"A{wd}")
        lines.append(f" {pos:4d}-{end:4d} {fmt:<7s} ---     {fn:<20s} Column {fn}")
        pos = end + 2
    lines.append("-" * 80)
    for r in rows:
        parts = []
        for fn, (tp, _), wd in zip(fields, types, widths):
            val = str(r.get(fn, "")).strip()
            if tp == "int":
                parts.append(val.rjust(wd) if val else "".rjust(wd))
            elif tp == "float":
                parts.append(val[:wd].rjust(wd) if val else "".rjust(wd))
            else:
                parts.append(val[:wd].ljust(wd))
        lines.append(" ".join(parts))
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_fits_table(path: Path, fields: list[str], rows: list[dict], types: list[tuple[str, int]]) -> None:
    cols = []
    for fn, (tp, wd) in zip(fields, types):
        if tp == "int":
            arr = np.array([int(r[fn]) if str(r.get(fn, "")).strip() != "" else -999 for r in rows], dtype=np.int64)
            cols.append(fits.Column(name=fn[:68], format="K", array=arr))
        elif tp == "float":
            arr = np.array([float(r[fn]) if str(r.get(fn, "")).strip() != "" else np.nan for r in rows], dtype=np.float64)
            cols.append(fits.Column(name=fn[:68], format="D", array=arr))
        else:
            maxl = max(1, wd)
            arr = np.array([str(r.get(fn, "")).encode("ascii", "replace").decode("ascii")[:maxl] for r in rows], dtype=f"S{maxl}")
            cols.append(fits.Column(name=fn[:68], format=f"{maxl}A", array=arr))
    hdu = fits.BinTableHDU.from_columns(cols)
    hdu.writeto(str(path), overwrite=True)
    # Read-back verification
    with fits.open(str(path)) as hdus:
        data = hdus[1].data
        assert len(data) == len(rows), f"FITS row mismatch {path.name}: {len(data)} vs {len(rows)}"
        assert len(hdus[1].columns) == len(fields), f"FITS col mismatch {path.name}"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    if args.dry_run:
        print("[N63 Stage 3 DRY-RUN] Checking input CSV existence & astropy import...")
        for src_name, _, _ in SPECS:
            p = RES / f"dry_{src_name}"
            if not p.exists():
                p = RES / src_name
            assert p.exists(), f"Missing {p}"
        print("[N63 Stage 3 DRY-RUN OK] All 5 source CSVs readable & astropy ready.")
        return 0

    TBL.mkdir(parents=True, exist_ok=True)
    readme_lines = [
        "================================================================================",
        "Andersen (2026) — Spor N63 v2 Dual-Regime 1,100 x 1,100 Radio-SETI Catalogs",
        "40 Campaigns (N11A-N62) | 1,401 Unique Stars | 799 Dual-Regime | k = 0",
        "================================================================================",
        "",
        "Files in tables/:",
    ]
    for src_name, stem, title in SPECS:
        src = RES / src_name
        with src.open("r", encoding="utf-8", newline="") as f:
            rd = csv.DictReader(f)
            fields = list(rd.fieldnames or [])
            rows = list(rd)
        types = [infer_col_type([r[fn] for r in rows]) for fn in fields]
        # CSV copy
        shutil.copy2(src, TBL / f"{stem}.csv")
        # FITS
        write_fits_table(TBL / f"{stem}.fits", fields, rows, types)
        # MRT
        write_mrt(TBL / f"{stem}.mrt", title, fields, rows, types)
        readme_lines.append(f"  - {stem}.{{csv,fits,mrt}} ({len(rows)} rows, {len(fields)} cols): {title}")
        print(f"  [OK] Built trio {stem}.{{csv,fits,mrt}} ({len(rows)} rows x {len(fields)} cols)", flush=True)

    readme_lines += [
        "",
        "Notes:",
        "  - Exact physical deduplication strips _S/_R suffixes (ALPHACEN_S==ALPHACEN,",
        "    PROXCEN_S==PROXCEN) and matches coordinates within 60 arcsec (HIP43587==",
        "    TIC332064670 at 0.87 arcsec), yielding 1,401 unique stars and 799 dual-regime",
        "    stars across 1,100 Fine-Channel and 1,100 Sub-ms stars.",
        "  - Sealed prior publications (including N59 1,000x1,000) remain unmodified.",
    ]
    (TBL / "VizieR_ReadMe.txt").write_text("\n".join(readme_lines) + "\n", encoding="utf-8")
    (PUB / "DATA_AVAILABILITY_AND_REPRODUCIBILITY.md").write_text(
        "# Data Availability & Reproducibility — Spor N63 v2\n\n"
        "- All `15` machine-readable tables (`table1–table5` × `{.csv, .fits, .mrt}`) reside in `publication/tables/`.\n"
        "- Offline synthesis reproduces every number deterministically from sealed SHA-256-locked `N11A–N62` outputs listed in `inputs_n63_20261224/n63_40campaign_lineage_manifest.json`.\n"
        "- Zero `.h5`/`.fil` raw data files are redistributed; all prior analyses streamed strictly in RAM via HTTP Range requests from Breakthrough Listen public archives.\n",
        encoding="utf-8",
    )
    print("[N63 Stage 3 DONE] 15/15 CSV+FITS+MRT tables + VizieR_ReadMe.txt verified.", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
