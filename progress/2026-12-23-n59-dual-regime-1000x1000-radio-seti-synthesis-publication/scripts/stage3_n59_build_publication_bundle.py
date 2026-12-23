#!/usr/bin/env python3
"""Spor N59 Stage 3: Build AAS/VizieR Machine-Readable Tables (.csv, .fits, .mrt),
VizieR_ReadMe.txt, and DATA_AVAILABILITY_AND_REPRODUCIBILITY.md.

Strictly reads N59 synthesizer outputs and writes 5 table trios (15 files) into
$WS59/publication/tables/. Supports --dry-run.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from astropy.io import fits

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
WS59 = ROOT / "analysis_workspace/work_n59_20261223_dual_regime_1000x1000_radio_seti_synthesis_publication"
RES59 = WS59 / "results"
PUB59 = WS59 / "publication"
TAB59 = PUB59 / "tables"


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        while True:
            b = f.read(1048576)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def _f(v: object) -> float:
    try:
        x = float(v)
        return x if math.isfinite(x) else float("nan")
    except Exception:
        return float("nan")


def _i(v: object) -> int:
    try:
        return int(round(float(v)))
    except Exception:
        return 0


def _fmt_mrt_val(val: object, kind: str, width: int, prec: int = 2) -> str:
    if kind == "str":
        s = str(val if val is not None else "").strip() or "---"
        return f"{s[:width]:<{width}s}"
    if kind == "int":
        iv = _i(val)
        return f"{iv:>{width}d}"
    fv = _f(val)
    if not math.isfinite(fv):
        return f"{'---':>{width}s}"
    s = f"{fv:.{prec}f}"
    if len(s) > width:
        s = f"{fv:.{max(1, width - 7)}e}"
    return f"{s:>{width}s}"


def write_trio(out_dir: Path, base: str, title: str, specs: list[tuple], rows: list[dict]) -> dict:
    """specs: (key, kind['str'|'int'|'float'], width, prec, mrt_fmt, unit, desc)"""
    out_dir.mkdir(parents=True, exist_ok=True)
    csv_p = out_dir / f"{base}.csv"
    fits_p = out_dir / f"{base}.fits"
    mrt_p = out_dir / f"{base}.mrt"

    # CSV
    keys = [s[0] for s in specs]
    with csv_p.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=keys)
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in keys})

    # FITS
    cols = []
    for k, kind, width, prec, mrt_fmt, unit, desc in specs:
        if kind == "str":
            arr = np.array([str(r.get(k, ""))[:width] for r in rows], dtype=f"S{max(1, width)}")
            cols.append(fits.Column(name=k[:16], format=f"{max(1, width)}A", unit=unit if unit != "---" else "", array=arr))
        elif kind == "int":
            arr = np.array([_i(r.get(k, 0)) for r in rows], dtype=np.int64)
            cols.append(fits.Column(name=k[:16], format="K", unit=unit if unit != "---" else "", array=arr))
        else:
            arr = np.array([_f(r.get(k, float("nan"))) for r in rows], dtype=np.float64)
            cols.append(fits.Column(name=k[:16], format="D", unit=unit if unit != "---" else "", array=arr))
    hdu = fits.BinTableHDU.from_columns(cols, name=base[:16].upper())
    hdu.header["EXTNAME"] = base[:16].upper()
    hdu.header["TITLE"] = title[:68]
    hdu.header["ORIGIN"] = "Andersen 2026 Spor N59"
    fits.HDUList([fits.PrimaryHDU(), hdu]).writeto(fits_p, overwrite=True)

    # MRT (fixed-width VizieR ASCII)
    lines = []
    lines.append(f"Title: {title}")
    lines.append("Authors: M. Andersen (2026)")
    lines.append("Table: " + base)
    lines.append("=" * 80)
    lines.append("Byte-by-byte Description of file: " + mrt_p.name)
    lines.append("-" * 80)
    pos = 1
    for k, kind, width, prec, mrt_fmt, unit, desc in specs:
        end = pos + width - 1
        lines.append(f" {pos:3d}-{end:3d}  {mrt_fmt:<7s} {unit:<8s} {k:<24s} {desc}")
        pos = end + 2
    lines.append("-" * 80)
    for r in rows:
        line = " ".join(_fmt_mrt_val(r.get(k, ""), kind, width, prec) for k, kind, width, prec, _, _, _ in specs)
        lines.append(line)
    mrt_p.write_text("\n".join(lines) + "\n", encoding="utf-8")

    # Verify FITS roundtrip
    with fits.open(fits_p) as hdul:
        n_fits = len(hdul[1].data)
    assert n_fits == len(rows), f"FITS row mismatch on {base}: {n_fits} vs {len(rows)}"

    return {
        "table": base,
        "title": title,
        "rows": len(rows),
        "cols": len(specs),
        "fits_verified": True,
        "csv": {"bytes": csv_p.stat().st_size, "sha256": sha256_file(csv_p)},
        "fits": {"bytes": fits_p.stat().st_size, "sha256": sha256_file(fits_p)},
        "mrt": {"bytes": mrt_p.stat().st_size, "sha256": sha256_file(mrt_p)},
        "specs": specs,
    }


def load_csv(p: Path) -> list[dict]:
    with p.open(encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def main() -> int:
    parser = argparse.ArgumentParser(description="Spor N59 Stage 3 AAS/VizieR Publication Table Builder")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    prefix = "dry_" if args.dry_run else ""

    out_dir = (RES59 / "dry_tables") if args.dry_run else TAB59
    out_dir.mkdir(parents=True, exist_ok=True)

    syn = json.loads((RES59 / f"{prefix}N59_SYNTHESIS_SUMMARY.json").read_text(encoding="utf-8"))
    fine = load_csv(RES59 / f"{prefix}N59_FINE_1000_CATALOG.csv")
    subms = load_csv(RES59 / f"{prefix}N59_SUBMS_1000_CATALOG.csv")
    union = load_csv(RES59 / f"{prefix}N59_UNIFIED_MASTER_CATALOG.csv")
    lin37 = load_csv(RES59 / f"{prefix}N59_CAMPAIGN_LINEAGE_37.csv")
    grid = load_csv(RES59 / f"{prefix}N59_COHORTS_AND_EIRP_GRID.csv")

    t1_specs = [
        ("star", "str", 16, 0, "A16", "---", "Primary target identifier"),
        ("common_name", "str", 20, 0, "A20", "---", "Common or alternate designation"),
        ("campaign", "str", 6, 0, "A6", "---", "Originating fine-channel campaign"),
        ("telescope", "str", 8, 0, "A8", "---", "Observing telescope (GBT or Parkes)"),
        ("hemisphere", "str", 6, 0, "A6", "---", "Hemisphere (North or South)"),
        ("bands_observed", "str", 16, 0, "A16", "---", "Observed radio receiver band(s)"),
        ("n_cadences", "int", 3, 0, "I3", "---", "Number of ABACAD cadences"),
        ("ra_deg", "float", 10, 5, "F10.5", "deg", "Right Ascension (ICRS)"),
        ("dec_deg", "float", 10, 5, "F10.5", "deg", "Declination (ICRS)"),
        ("dist_pc", "float", 9, 3, "F9.3", "pc", "Stellar distance"),
        ("is_exoplanet_host", "int", 2, 0, "I2", "---", "Exoplanet host flag (1=yes)"),
        ("n_exoplanets", "int", 3, 0, "I3", "---", "Number of known exoplanets"),
        ("blocks_clean", "int", 5, 0, "I5", "---", "Clean spectral blocks analyzed"),
        ("bw_clean_mhz", "float", 8, 2, "F8.2", "MHz", "Clean bandwidth analyzed"),
        ("mean_rfi_5sig_pct", "float", 8, 4, "F8.4", "%", "Mean >5sigma RFI occupancy"),
        ("eirp_w1_gw", "float", 12, 2, "F12.2", "GW", "Min detectable EIRP (10sigma, G1-G3)"),
        ("triggers_stage2", "int", 3, 0, "I3", "---", "Stage 2 triggers (all resolved RFI)"),
        ("unresolved_eti", "int", 2, 0, "I2", "---", "Unresolved ETI count (0)"),
    ]
    t2_specs = [
        ("star", "str", 16, 0, "A16", "---", "Primary target identifier"),
        ("common_name", "str", 20, 0, "A20", "---", "Common or alternate designation"),
        ("campaign", "str", 6, 0, "A6", "---", "Originating sub-ms campaign"),
        ("telescope", "str", 8, 0, "A8", "---", "Observing telescope (GBT or Parkes)"),
        ("hemisphere", "str", 6, 0, "A6", "---", "Hemisphere (North or South)"),
        ("bands_observed", "str", 16, 0, "A16", "---", "Observed radio receiver band(s)"),
        ("n_cadences", "int", 3, 0, "I3", "---", "Number of ABACAD cadences"),
        ("ra_deg", "float", 10, 5, "F10.5", "deg", "Right Ascension (ICRS)"),
        ("dec_deg", "float", 10, 5, "F10.5", "deg", "Declination (ICRS)"),
        ("dist_pc", "float", 9, 3, "F9.3", "pc", "Stellar distance"),
        ("is_exoplanet_host", "int", 2, 0, "I2", "---", "Exoplanet host flag (1=yes)"),
        ("n_exoplanets", "int", 3, 0, "I3", "---", "Number of known exoplanets"),
        ("mean_rfi_pct", "float", 7, 3, "F7.3", "%", "Mean masked subband RFI fraction"),
        ("fluence_8p5sig_jyms", "float", 8, 4, "F8.4", "Jy.ms", "8.5sigma pulse fluence threshold"),
        ("eirp_peak_gw", "float", 14, 2, "F14.2", "GW", "Peak EIRP threshold (sub-ms pulse)"),
        ("e_iso_pulse_tj", "float", 13, 2, "F13.2", "TJ", "Isotropic pulse energy threshold"),
        ("triggers_stage2", "int", 3, 0, "I3", "---", "Stage 2 triggers (all resolved RFI)"),
        ("unresolved_eti", "int", 2, 0, "I2", "---", "Unresolved ETI count (0)"),
    ]
    t3_specs = [
        ("master_id", "str", 24, 0, "A24", "---", "Unified Radio-SETI Master ID"),
        ("star", "str", 16, 0, "A16", "---", "Primary target identifier"),
        ("common_name", "str", 20, 0, "A20", "---", "Common or alternate designation"),
        ("regime_coverage", "str", 12, 0, "A12", "---", "DUAL_REGIME / FINE_ONLY / SUBMS_ONLY"),
        ("in_fine", "int", 2, 0, "I2", "---", "In Fine-Channel 1,000 catalog"),
        ("in_subms", "int", 2, 0, "I2", "---", "In Sub-ms 1,000 catalog"),
        ("fine_campaign", "str", 6, 0, "A6", "---", "Fine-channel source campaign"),
        ("subms_campaign", "str", 6, 0, "A6", "---", "Sub-ms source campaign"),
        ("telescope", "str", 11, 0, "A11", "---", "Telescope(s)"),
        ("hemisphere", "str", 6, 0, "A6", "---", "Hemisphere"),
        ("ra_deg", "float", 10, 5, "F10.5", "deg", "Right Ascension (ICRS)"),
        ("dec_deg", "float", 10, 5, "F10.5", "deg", "Declination (ICRS)"),
        ("dist_pc", "float", 9, 3, "F9.3", "pc", "Stellar distance"),
        ("is_exoplanet_host", "int", 2, 0, "I2", "---", "Exoplanet host flag (1=yes)"),
        ("n_exoplanets", "int", 3, 0, "I3", "---", "Known exoplanet count"),
        ("fine_eirp_gw", "float", 12, 2, "F12.2", "GW", "Fine-channel EIRP limit"),
        ("subms_e_iso_tj", "float", 13, 2, "F13.2", "TJ", "Sub-ms isotropic pulse energy limit"),
        ("unresolved_eti", "int", 2, 0, "I2", "---", "Unresolved ETI count (0)"),
    ]
    t4_specs = [
        ("campaign", "str", 6, 0, "A6", "---", "Campaign identifier (N11A-N58)"),
        ("regime", "str", 16, 0, "A16", "---", "FINE_CHANNEL / SUBMS / FORENSICS"),
        ("n_unique_stars", "int", 5, 0, "I5", "---", "Unique stars in campaign"),
        ("n_cadences", "int", 5, 0, "I5", "---", "ABACAD cadences or audits"),
        ("n_scans", "int", 6, 0, "I6", "---", "Raw HDF5 scans analyzed"),
        ("blocks_clean", "int", 7, 0, "I7", "---", "Clean spectral blocks (fine)"),
        ("bw_clean_mhz", "float", 9, 2, "F9.2", "MHz", "Bandwidth covered"),
        ("raw_pixels", "int", 14, 0, "I14", "---", "Raw sub-ms pixels streamed"),
        ("stage2_triggers", "int", 5, 0, "I5", "---", "Stage 2 triggers"),
        ("unresolved_eti", "int", 3, 0, "I3", "---", "Remaining unresolved ETI (0)"),
        ("bench_trials", "int", 6, 0, "I6", "---", "Injection benchmark trials"),
        ("bench_recall_pct", "float", 7, 3, "F7.3", "%", "Signal recall"),
        ("bench_null_fpr_pct", "float", 7, 3, "F7.3", "%", "Null-noise FPR"),
        ("classical_recall_pct", "float", 7, 3, "F7.3", "%", "Classical baseline recall"),
    ]
    t5_specs = [
        ("kind", "str", 20, 0, "A20", "---", "COHORT / RATE_FINE_CHANNEL / RATE_SUBMS"),
        ("name", "str", 34, 0, "A34", "---", "Cohort or luminosity threshold label"),
        ("n_raw", "int", 5, 0, "I5", "---", "Raw star count"),
        ("n_eff", "float", 9, 3, "F9.3", "---", "Completeness-adjusted effective N"),
        ("k_unresolved", "int", 3, 0, "I3", "---", "Unresolved candidate count (0)"),
        ("jeffreys_f95_pct", "float", 9, 5, "F9.5", "%", "Jeffreys 95% upper limit on transmitter rate"),
        ("uniform_f95_pct", "float", 9, 5, "F9.5", "%", "Uniform 95% upper limit on transmitter rate"),
    ]

    meta_list = [
        write_trio(out_dir, "table1_fine_channel_1000star_catalog", "Spor N59 Table 1: Fine-Channel 1,000-Star Radio-SETI Catalog (N11A-N54)", t1_specs, fine),
        write_trio(out_dir, "table2_subms_1000star_catalog", "Spor N59 Table 2: Sub-Millisecond 1,000-Star Radio-SETI Catalog (N23-N58)", t2_specs, subms),
        write_trio(out_dir, "table3_unified_unique_and_dual_regime_master", "Spor N59 Table 3: Unified Deduplicated Union and Dual-Regime Master Catalog", t3_specs, union),
        write_trio(out_dir, "table4_campaign_lineage_37campaigns", "Spor N59 Table 4: Complete 37-Campaign Radio-SETI Lineage and Forensic Ledger", t4_specs, lin37),
        write_trio(out_dir, "table5_bayesian_constraints_and_eirp_grid", "Spor N59 Table 5: Bayesian 95% Transmitter-Rate Limits and EIRP/E_iso Grids", t5_specs, grid),
    ]

    if not args.dry_run:
        readme_lines = [
            "J/AJ/2026/N59  Dual-Regime 1,000+1,000 Radio-SETI Survey (Andersen, 2026)",
            "=========================================================================",
            "Title: A Symmetric 1,000 + 1,000 Star Dual-Regime Radio Technosignature",
            "       Survey Across 1.1-11.1 GHz (N11A-N58): Fine-Channel and",
            "       Sub-Millisecond Blind-Spot Searches",
            "Authors: M. Andersen (2026)",
            "",
            "File Summary:",
            "-------------------------------------------------------------------------",
            " FileName                                        Lrecl   Records  Explanations",
            "-------------------------------------------------------------------------",
        ]
        for m in meta_list:
            lrecl = sum(s[2] + 1 for s in m["specs"])
            readme_lines.append(f" {m['table'] + '.mrt':<47s} {lrecl:5d} {m['rows']:9d}  {m['title']}")
        readme_lines.append("-------------------------------------------------------------------------")
        (TAB59 / "VizieR_ReadMe.txt").write_text("\n".join(readme_lines) + "\n", encoding="utf-8")

        data_avail = (
            "# Data Availability & Reproducibility — Spor N59\n\n"
            "All five machine-readable catalogs (`table1`–`table5`) are provided in CSV, FITS Binary Table, "
            "and VizieR fixed-width MRT formats inside `tables/`, accompanied by `VizieR_ReadMe.txt`.\n\n"
            "- **Primary raw radio data:** Breakthrough Listen Open Data Archive (`https://bldata.berkeley.edu/`), "
            "streamed exclusively in RAM via HTTP/HTTPS byte-range requests across GBT (`L/S/C/X`) and Parkes/Murriyang (`S`).\n"
            "- **Campaign lineage:** 37 radio-SETI campaigns (`N11A–N58`) with SHA-256 verified manifests, zero forced negatives (`k = 0`), "
            "and pure-stdlib 12-gate release audits.\n"
        )
        (PUB59 / "DATA_AVAILABILITY_AND_REPRODUCIBILITY.md").write_text(data_avail, encoding="utf-8")

    # Strip specs from summary JSON for compactness
    tables_clean = [{k: v for k, v in m.items() if k != "specs"} for m in meta_list]
    s3_out = {
        "campaign": "SPOR_N59_DUAL_REGIME_1000X1000_RADIO_SETI_SYNTHESIS_PUBLICATION",
        "mode": "DRY-RUN" if args.dry_run else "PRODUCTION",
        "completed_utc": datetime.now(timezone.utc).isoformat(),
        "zero_forced_negatives": True,
        "radio_only": True,
        "campaigns_total": syn["campaigns_total"],
        "fine_unique_stars": syn["fine_stats"]["n_unique_stars"],
        "subms_unique_stars": syn["subms_stats"]["n_unique_stars"],
        "union_unique_stars": syn["union_meta"]["union_unique_total"],
        "dual_regime_stars": syn["union_meta"]["dual_regime_total"],
        "combined_cadences_total": syn["combined_cadences_total"],
        "combined_scans_total": syn["combined_scans_total"],
        "combined_stage2_triggers_total": syn["combined_stage2_triggers_total"],
        "external_contacts": 0,
        "unresolved_eti_count": 0,
        "tables_count": len(tables_clean),
        "tables_verified_fits": all(t["fits_verified"] for t in tables_clean),
        "tables": tables_clean,
        "cohorts": syn["cohorts"],
    }
    (RES59 / f"{prefix}N59_STAGE3_SUMMARY.json").write_text(json.dumps(s3_out, indent=2) + "\n", encoding="utf-8")
    print(
        f"[N59 Stage 3 DONE] mode={s3_out['mode']} tables={len(tables_clean)} "
        f"(rows={[t['rows'] for t in tables_clean]}) FITS_OK={s3_out['tables_verified_fits']}",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
