#!/usr/bin/env python3
"""Spor N59 Stage 0: Build Offline-Verified 37-Campaign Lineage Manifest (N11A-N58).

Registers and SHA-256 hashes every source manifest, per-star/cadence CSV, and
analyzer/Stage 3 summary JSON across:
  - 16 Fine-Channel surveys (N11A, N13, N22, N25, N26, N28, N30, N31, N34, N36, N39, N42, N47, N50, N53, N54)
  - 13 Sub-millisecond surveys (N23, N27, N29, N32, N33, N35, N37, N45, N48, N51, N55, N56, N57)
  -  8 Deep Radio Forensics campaigns (N40, N41, N43, N44, N46, N49, N52, N58)

100% Radio-Only, 100% Offline Pure-Stdlib Verification.
"""
from __future__ import annotations

import hashlib
import json
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
INP59 = ROOT / "inputs_n59_20261223"
INP59.mkdir(parents=True, exist_ok=True)


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        while True:
            b = f.read(1048576)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def file_entry(p: Path) -> dict:
    assert p.exists(), f"Missing lineage file: {p}"
    return {
        "path": str(p),
        "rel_path": str(p.relative_to(ROOT)),
        "bytes": p.stat().st_size,
        "sha256": sha256_file(p),
    }


FINE_SPECS = [
    ("N11A", "inputs_n11a_20261128/n11a_waterhole_manifest.json", "analysis_workspace/work_n11a_20261128_fine_waterhole_gajjar_plasma", "results/N11A_CADENCE_SUMMARY.csv", "results/N11A_ANALYZER_SUMMARY.json", ""),
    ("N13", "inputs_n13_20261128/n13_waterhole_manifest.json", "analysis_workspace/work_n13_20261128_scaled_waterhole_plasma_dechirp_comb", "results/N13_CADENCE_SUMMARY.csv", "results/N13_ANALYZER_SUMMARY.json", ""),
    ("N22", "inputs_n22_20261129/n22_cadence_manifest.json", "analysis_workspace/work_n22_20261129_100star_waterhole_info_radio", "results/N22_CADENCE_SUMMARY.csv", "results/N22_ANALYZER_SUMMARY.json", "results/N22_STAGE3_SUMMARY.json"),
    ("N25", "inputs_n25_20261130/n25_sband_manifest.json", "analysis_workspace/work_n25_20261130_sband_dsn_ras_etz_info_radio", "results/N25_CADENCE_SUMMARY.csv", "results/N25_ANALYZER_SUMMARY.json", "results/N25_STAGE3_SUMMARY.json"),
    ("N26", "inputs_n26_20261130/n26_parkes_manifest.json", "analysis_workspace/work_n26_20261130_parkes_southern_sband_info_radio", "results/N26_CADENCE_SUMMARY.csv", "results/N26_ANALYZER_SUMMARY.json", "results/N26_STAGE3_SUMMARY.json"),
    ("N28", "inputs_n28_20261201/n28_sband_manifest.json", "analysis_workspace/work_n28_20261130_205star_sub1pct_sband_info_radio", "results/N28_CADENCE_SUMMARY.csv", "results/N28_ANALYZER_SUMMARY.json", "results/N28_STAGE3_SUMMARY.json"),
    ("N30", "inputs_n30_20261201/n30_sband_manifest.json", "analysis_workspace/work_n30_20261201_255star_etz_sband_info_radio", "results/N30_CADENCE_SUMMARY.csv", "results/N30_ANALYZER_SUMMARY.json", "results/N30_STAGE3_SUMMARY.json"),
    ("N31", "inputs_n31_20261202/n31_dr4_50star_fine_manifest.json", "analysis_workspace/work_n31_20261202_gaia_dr4_day0_bl_crossmatch", "results/N31_CADENCE_SUMMARY.csv", "results/N31_ANALYZER_SUMMARY.json", "results/N31_STAGE3_SUMMARY.json"),
    ("N34", "inputs_n34_20261203/n34_dr4_100star_fine_manifest.json", "analysis_workspace/work_n34_20261203_gaia_dr4_405star_sub0p5pct_info_radio", "results/N34_CADENCE_SUMMARY.csv", "results/N34_ANALYZER_SUMMARY.json", "results/N34_STAGE3_SUMMARY.json"),
    ("N36", "inputs_n36_20261204/n36_gbt_cxband_46cadence_manifest.json", "analysis_workspace/work_n36_20261204_gbt_cxband_4_11ghz_tess_exoplanet_radio", "results/N36_CADENCE_SUMMARY.csv", "results/N36_ANALYZER_SUMMARY.json", "results/N36_STAGE3_SUMMARY.json"),
    ("N39", "inputs_n39_20261204/n39_dr4_69star_fine_manifest.json", "analysis_workspace/work_n39_20261204_gaia_dr4_500star_sub0p4pct_lscx_info_radio", "results/N39_CADENCE_SUMMARY.csv", "results/N39_ANALYZER_SUMMARY.json", "results/N39_STAGE3_SUMMARY.json"),
    ("N42", "inputs_n42_20261207/n42_dr4_100star_fine_manifest.json", "analysis_workspace/work_n42_20261207_gaia_dr4_600star_allsky_lscx_blc1_info_radio", "results/N42_CADENCE_SUMMARY.csv", "results/N42_ANALYZER_SUMMARY.json", "results/N42_STAGE3_SUMMARY.json"),
    ("N47", "inputs_n47_20261211/n47_100star_ultranearby_cx_exo_manifest.json", "analysis_workspace/work_n47_20261211_ultranearby_cxband_exoplanet_sub1pct_radio", "results/N47_PER_STAR_SUMMARY.csv", "results/N47_ANALYZER_SUMMARY.json", "results/N47_STAGE3_SUMMARY.json"),
    ("N50", "inputs_n50_20261212/n50_100star_800lscx_exo_manifest.json", "analysis_workspace/work_n50_20261212_800star_sub0p25pct_lscx_exo_radio", "results/N50_CADENCE_SUMMARY.csv", "results/N50_STAGE2_SUMMARY.json", "results/N50_STAGE3_SUMMARY.json"),
    ("N53", "inputs_n53_20261213/n53_100star_900lscx_exo_manifest.json", "analysis_workspace/work_n53_20261213_900star_sub0p22pct_lscx_exo_radio", "results/N53_CADENCE_SUMMARY.csv", "results/N53_STAGE2_SUMMARY.json", "results/N53_STAGE3_SUMMARY.json"),
    ("N54", "inputs_n54_20261214/n54_100star_1000lscx_exo_manifest.json", "analysis_workspace/work_n54_20261214_1000star_sub0p20pct_lscx_exo_radio", "results/N54_CADENCE_SUMMARY.csv", "results/N54_STAGE2_SUMMARY.json", "results/N54_STAGE3_SUMMARY.json"),
]

SUBMS_SPECS = [
    ("N23", "inputs_n23_20261130/n23_subms_manifest.json", "analysis_workspace/work_n23_20261130_subms_wideband_info_pulse_seti", "results/N23_CADENCE_SUMMARY.csv", "results/N23_SUBMS_SUMMARY.json", "results/N23_STAGE3_SUMMARY.json"),
    ("N27", "inputs_n27_20261130/n27_parkes_subms_manifest.json", "analysis_workspace/work_n27_20261130_parkes_southern_subms_exoplanet_pulse", "results/N27_CADENCE_SUMMARY.csv", "results/N27_SUBMS_SUMMARY.json", "results/N27_STAGE3_SUMMARY.json"),
    ("N29", "inputs_n29_20261201/n29_gbt_subms_manifest.json", "analysis_workspace/work_n29_20261201_100star_sub2pct_subms_pulse", "results/N29_CADENCE_SUMMARY.csv", "results/N29_SUBMS_SUMMARY.json", "results/N29_STAGE3_SUMMARY.json"),
    ("N32", "inputs_n32_20261203/n32_dr4_50star_subms_manifest.json", "analysis_workspace/work_n32_20261203_gaia_dr4_150star_subms_pulse", "results/N32_CADENCE_SUMMARY.csv", "results/N32_SUBMS_SUMMARY.json", "results/N32_STAGE3_SUMMARY.json"),
    ("N33", "inputs_n33_20261203/n33_dr4_50star_subms_manifest.json", "analysis_workspace/work_n33_20261203_gaia_dr4_200star_sub1pct_subms_pulse", "results/N33_CADENCE_SUMMARY.csv", "results/N33_SUBMS_SUMMARY.json", "results/N33_STAGE3_SUMMARY.json"),
    ("N35", "inputs_n35_20261203/n35_dr4_50star_subms_manifest.json", "analysis_workspace/work_n35_20261203_gaia_dr4_250star_sub0p8pct_subms_pulse", "results/N35_CADENCE_SUMMARY.csv", "results/N35_SUBMS_SUMMARY.json", "results/N35_STAGE3_SUMMARY.json"),
    ("N37", "inputs_n37_20261204/n37_gbt_cxband_46cadence_subms_manifest.json", "analysis_workspace/work_n37_20261204_gbt_cxband_4_11ghz_subms_info_pulse", "results/N37_CADENCE_SUMMARY.csv", "results/N37_SUBMS_SUMMARY.json", "results/N37_STAGE3_SUMMARY.json"),
    ("N45", "inputs_n45_20261211/n45_dr4_124star_subms_manifest.json", "analysis_workspace/work_n45_20261211_gaia_dr4_400star_sub0p5pct_subms_pulse", "results/N45_CADENCE_SUMMARY.csv", "results/N45_SUBMS_SUMMARY.json", "results/N45_STAGE3_SUMMARY.json"),
    ("N48", "inputs_n48_20261212/n48_100star_500subms_exo_cx_manifest.json", "analysis_workspace/work_n48_20261212_500star_100b_subms_exo_sub1pct_cx_radio", "results/N48_PER_STAR_SUMMARY.csv", "results/N48_ANALYZER_SUMMARY.json", "results/N48_STAGE3_SUMMARY.json"),
    ("N51", "inputs_n51_20261213/n51_110star_610subms_cx_exo_manifest.json", "analysis_workspace/work_n51_20261213_610star_127b_subms_sub1pct_cx_exo_radio", "results/N51_PER_STAR_SUMMARY.csv", "results/N51_ANALYZER_SUMMARY.json", "results/N51_STAGE3_SUMMARY.json"),
    ("N55", "inputs_n55_20261219/n55_110star_720subms_cx_exo_manifest.json", "analysis_workspace/work_n55_20261219_720star_149b_subms_cx309_exo350_radio", "results/N55_PER_STAR_SUMMARY.csv", "results/N55_ANALYZER_SUMMARY.json", "results/N55_STAGE3_SUMMARY.json"),
    ("N56", "inputs_n56_20261219/n56_110star_830subms_cx_exo_manifest.json", "analysis_workspace/work_n56_20261219_830star_171b_subms_cx419_exo405_radio", "results/N56_PER_STAR_SUMMARY.csv", "results/N56_ANALYZER_SUMMARY.json", "results/N56_STAGE3_SUMMARY.json"),
    ("N57", "inputs_n57_20261220/n57_170star_1000subms_lscx_exo_manifest.json", "analysis_workspace/work_n57_20261220_1000star_205b_subms_all4bands_exo500_radio", "results/N57_PER_STAR_SUMMARY.csv", "results/N57_ANALYZER_SUMMARY.json", "results/N57_STAGE3_SUMMARY.json"),
]

DEEP_FORENSICS_SPECS = [
    ("N40", "FINE_FORENSICS", "analysis_workspace/work_n40_20261206_n39_3cand_blc1_grade_multiepoch_radio_forensics", "results/N40_STAGE3_SUMMARY.json"),
    ("N41", "FINE_FORENSICS", "analysis_workspace/work_n41_20261206_hip44722_exhaustive_archive_subms_ephemeris_radio_forensics", "results/N41_STAGE3_SUMMARY.json"),
    ("N43", "FINE_FORENSICS", "analysis_workspace/work_n43_20261210_n42_2cand_blc1_exhaustive_radio_forensics", "results/N43_STAGE3_SUMMARY.json"),
    ("N44", "FINE_FORENSICS", "analysis_workspace/work_n44_20261210_hip44722_deep_comb_multisession_fullband_radio_forensics", "results/N44_STAGE3_SUMMARY.json"),
    ("N46", "SUBMS_FORENSICS", "analysis_workspace/work_n46_20261211_hip60559_hip59406_subms_p1_radio_forensics", "results/N46_STAGE3_SUMMARY.json"),
    ("N49", "SUBMS_FORENSICS", "analysis_workspace/work_n49_20261212_4cand_subms_deep_radio_forensics", "results/N49_STAGE3_SUMMARY.json"),
    ("N52", "SUBMS_FORENSICS", "analysis_workspace/work_n52_20261213_2cand_subms_deep_radio_forensics", "results/N52_STAGE3_SUMMARY.json"),
    ("N58", "SUBMS_FORENSICS", "analysis_workspace/work_n58_20261223_2cand_1000star_subms_deep_radio_forensics", "results/N58_STAGE3_SUMMARY.json"),
]


def main() -> int:
    t0 = time.time()
    fine_entries = []
    for tag, man_rel, ws_rel, csv_rel, an_rel, s3_rel in FINE_SPECS:
        ws = ROOT / ws_rel
        ent = {
            "campaign": tag,
            "regime": "FINE_CHANNEL",
            "workspace": str(ws),
            "manifest": file_entry(ROOT / man_rel),
            "table_csv": file_entry(ws / csv_rel),
            "analyzer_summary": file_entry(ws / an_rel),
            "stage3_summary": file_entry(ws / s3_rel) if s3_rel else None,
        }
        fine_entries.append(ent)

    subms_entries = []
    for tag, man_rel, ws_rel, csv_rel, an_rel, s3_rel in SUBMS_SPECS:
        ws = ROOT / ws_rel
        ent = {
            "campaign": tag,
            "regime": "SUBMS",
            "workspace": str(ws),
            "manifest": file_entry(ROOT / man_rel),
            "table_csv": file_entry(ws / csv_rel),
            "analyzer_summary": file_entry(ws / an_rel),
            "stage3_summary": file_entry(ws / s3_rel) if s3_rel else None,
        }
        subms_entries.append(ent)

    forensic_entries = []
    for tag, reg, ws_rel, s3_rel in DEEP_FORENSICS_SPECS:
        ws = ROOT / ws_rel
        forensic_entries.append({
            "campaign": tag,
            "regime": reg,
            "workspace": str(ws),
            "stage3_summary": file_entry(ws / s3_rel),
        })

    # Count total distinct files verified
    total_files = 0
    total_bytes = 0
    for grp in (fine_entries, subms_entries):
        for e in grp:
            for k in ("manifest", "table_csv", "analyzer_summary", "stage3_summary"):
                if e.get(k):
                    total_files += 1
                    total_bytes += int(e[k]["bytes"])
    for e in forensic_entries:
        total_files += 1
        total_bytes += int(e["stage3_summary"]["bytes"])

    n22_uni = ROOT / "analysis_workspace/work_n22_20261129_100star_waterhole_info_radio/results/N22_UNIFIED_100STAR_CATALOG.csv"
    extra_refs = {"n22_unified_100star_catalog": file_entry(n22_uni)}
    total_files += 1
    total_bytes += int(extra_refs["n22_unified_100star_catalog"]["bytes"])

    manifest = {
        "schema": "SPOR_N59_DUAL_REGIME_LINEAGE_MANIFEST_V1",
        "campaign": "SPOR_N59_DUAL_REGIME_1000X1000_RADIO_SETI_SYNTHESIS_PUBLICATION",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "campaigns_total": len(fine_entries) + len(subms_entries) + len(forensic_entries),
        "fine_surveys_count": len(fine_entries),
        "subms_surveys_count": len(subms_entries),
        "deep_forensics_count": len(forensic_entries),
        "total_source_files_verified": total_files,
        "total_source_bytes": total_bytes,
        "missing_count": 0,
        "extra_references": extra_refs,
        "fine_surveys": fine_entries,
        "subms_surveys": subms_entries,
        "deep_forensics": forensic_entries,
    }
    (INP59 / "n59_dual_regime_lineage_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    log = {
        "created_utc": manifest["created_utc"],
        "elapsed_s": round(time.time() - t0, 3),
        "campaigns_total": manifest["campaigns_total"],
        "fine_surveys_count": len(fine_entries),
        "subms_surveys_count": len(subms_entries),
        "deep_forensics_count": len(forensic_entries),
        "total_source_files_verified": total_files,
        "total_source_bytes": total_bytes,
        "missing_count": 0,
        "errors": 0,
    }
    (INP59 / "stage0_n59_log.json").write_text(json.dumps(log, indent=2) + "\n", encoding="utf-8")
    print(
        f"[N59 Stage 0 DONE] campaigns={log['campaigns_total']} "
        f"(Fine={len(fine_entries)}, Subms={len(subms_entries)}, Forensics={len(forensic_entries)}), "
        f"files={total_files} ({total_bytes / 1e6:.2f} MB), errors=0 in {log['elapsed_s']}s"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
