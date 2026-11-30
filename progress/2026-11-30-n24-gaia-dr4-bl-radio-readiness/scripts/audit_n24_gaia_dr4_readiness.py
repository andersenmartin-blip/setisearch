#!/usr/bin/env python3
"""Pure-stdlib (/usr/bin/python3 -S) 12-check verification suite for Spor N24-PREP:
  SPOR_N24_GAIA_DR4_BL_RADIO_READINESS
"""
from __future__ import annotations

import csv
import hashlib
import json
import math
import statistics
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
WS24 = ROOT / "analysis_workspace/work_n24_20261130_gaia_dr4_bl_radio_readiness"
INP24 = ROOT / "inputs_n24_20261130"
REPO = ROOT / "setisearch"
GIT24 = REPO / "progress/2026-11-30-n24-gaia-dr4-bl-radio-readiness"
ZIP24 = ROOT / "archives_n24/SETI_N24_GAIA_DR4_BL_RADIO_READINESS_2026-11-30.zip"
CONT_JSON = ROOT / "SETI_ACTIVE_CONTINUATION.json"
WS23_AUDIT = ROOT / "analysis_workspace/work_n23_20261130_subms_wideband_info_pulse_seti/scripts/audit_n23_subms_wideband_info_pulse.py"


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as fh:
        while True:
            b = fh.read(1048576)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def check(name: str, cond: bool, detail: str = "") -> None:
    if not cond:
        print(f"[FAIL] {name}: {detail}", flush=True)
        raise AssertionError(f"{name}: {detail}")
    print(f"[PASS] {name}", flush=True)


def is_true(v) -> bool:
    return str(v).strip().lower() in ("true", "1", "yes")


def ang_sep_arcsec(ra1: float, dec1: float, ra2: float, dec2: float) -> float:
    r1, d1, r2, d2 = map(math.radians, (ra1, dec1, ra2, dec2))
    ca = math.sin(d1) * math.sin(d2) + math.cos(d1) * math.cos(d2) * math.cos(r1 - r2)
    return math.degrees(math.acos(max(-1.0, min(1.0, ca)))) * 3600.0


def main() -> int:
    # N24_01: Master BL x Gaia DR3 Catalog & 6D Ecliptic Self-Check
    with (WS24 / "results/N24_BL_MASTER_GAIA_CATALOG.csv").open(encoding="utf-8") as fh:
        cat_rows = list(csv.DictReader(fh))
    s0 = json.loads((WS24 / "results/N24_STAGE0_SUMMARY.json").read_text(encoding="utf-8"))
    ecl_diffs = [
        abs(float(r["etz_beta_now_deg"]) - float(r["gaia_ecl_lat_deg"]))
        for r in cat_rows
        if r.get("gaia_ecl_lat_deg", "") != "" and r.get("etz_beta_now_deg", "") != ""
    ]
    med_ecl = statistics.median(ecl_diffs) if ecl_diffs else 999.0
    unique_sids = {int(r["dr3_source_id"]) for r in cat_rows if str(r["dr3_source_id"]).isdigit()}
    check(
        "N24_01_bl_master_gaia_catalog",
        len(cat_rows) >= 5000
        and len(unique_sids) == len(cat_rows)
        and s0["bl_gaia_dr3_matched_total"] == len(cat_rows)
        and med_ecl < 0.01,
        f"rows={len(cat_rows)}, unique_sids={len(unique_sids)}, med_ecl={med_ecl}",
    )

    # N24_02: ETZ geometry & Prior N10-N23 coverage flagging
    etz_now_cnt = sum(1 for r in cat_rows if is_true(r["etz_now"]))
    etz_any_cnt = sum(1 for r in cat_rows if is_true(r["etz_any_5kyr"]))
    cov_cnt = sum(1 for r in cat_rows if is_true(r["covered_any_prior_radio"]))
    check(
        "N24_02_etz_and_prior_coverage",
        etz_now_cnt == s0["etz_now_total"]
        and etz_any_cnt == s0["etz_any_5kyr_total"]
        and etz_now_cnt >= 20
        and etz_any_cnt >= etz_now_cnt
        and cov_cnt == s0["covered_any_prior_radio_count"]
        and cov_cnt >= 60,
        f"etz_now={etz_now_cnt}, etz_any={etz_any_cnt}, cov={cov_cnt}",
    )

    # N24_03: Stage 1 pre-indexed untouched priority radio targets
    with (WS24 / "results/N24_PREINDEXED_PRIORITY_RADIO.csv").open(encoding="utf-8") as fh:
        pre_rows = list(csv.DictReader(fh))
    s1 = json.loads((WS24 / "results/N24_STAGE1_PREINDEX_SUMMARY.json").read_text(encoding="utf-8"))
    with_files = sum(1 for r in pre_rows if int(r["n_files_total"]) > 0)
    check(
        "N24_03_preindexed_priority_radio",
        len(pre_rows) >= 200
        and s1["priority_targets_queried"] == len(pre_rows)
        and with_files >= 100
        and s1["targets_with_fine_h5"] >= 50,
        f"pre={len(pre_rows)}, with_files={with_files}, fine={s1['targets_with_fine_h5']}",
    )

    # N24_04: Day-Zero DR4 ingest script official schema & live mirror probe
    ingest_src = (WS24 / "scripts/n24_day0_gaia_dr4_ingest.py").read_text(encoding="utf-8")
    probe = json.loads((WS24 / "results/N24_DR4_ENDPOINT_PROBE.json").read_text(encoding="utf-8"))
    req_tokens = (
        "nss_masses",
        "exoplanet_candidate_hrd_proba",
        "nss_two_body_orbit",
        "nss_acceleration_astro",
        "vari_planetary_transit",
        "dr3_neighbourhood",
        "hipparcos2_best_neighbour",
    )
    check(
        "N24_04_dr4_schema_and_probe",
        all(tok in ingest_src for tok in req_tokens)
        and len(probe.get("mirrors", [])) == 4
        and any(m.get("has_gaiadr3") or m.get("has_gaiadr4") for m in probe["mirrors"]),
        f"mirrors={len(probe.get('mirrors', []))}",
    )

    # N24_05: Dry-Run DR3 End-to-End Ingestion & Tiered Ranking
    dr3_sum = json.loads((WS24 / "results/N24_DRYRUN_DR3_SUMMARY.json").read_text(encoding="utf-8"))
    with (WS24 / "results/N24_DRYRUN_DR3_RANKED_TARGETS.csv").open(encoding="utf-8") as fh:
        dr3_rows = list(csv.DictReader(fh))
    check(
        "N24_05_dryrun_dr3_end_to_end",
        len(dr3_rows) >= 5000
        and dr3_sum["targets_matched"] == len(cat_rows)
        and dr3_sum["nss_two_body_orbit_matches"] >= 150
        and dr3_sum["etz_active_or_5kyr_untouched"] >= 20,
        f"dr3_rows={len(dr3_rows)}, dr3_sum={dr3_sum}",
    )

    # N24_06: Dry-Run Radio Launcher live HTTP HEAD + HDF5 header check & zero disk slabs
    lman_p = WS24 / "results/dryrun_launcher_check/n24_verified_radio_manifest.json"
    lman = json.loads(lman_p.read_text(encoding="utf-8"))
    tgts = lman.get("targets", [])
    min_sep = min(
        (ang_sep_arcsec(tgts[i]["ra_deg"], tgts[i]["dec_deg"], tgts[j]["ra_deg"], tgts[j]["dec_deg"])
         for i in range(len(tgts)) for j in range(i + 1, len(tgts))),
        default=0.0,
    )
    hdrs_ok = all(
        c.get("scan0_hdf5_header", {}).get("tsamp_s") and len(c.get("scans", [])) == 6
        for t in tgts for c in t.get("cadences", [])
    )
    disk_slabs = list(WS24.rglob("*.h5")) + list(WS24.rglob("*.npy")) + list(INP24.rglob("*.h5")) + list(INP24.rglob("*.npy"))
    check(
        "N24_06_dryrun_radio_launcher_live_head",
        lman.get("ready_for_blind_seal") is True
        and len(tgts) >= 5
        and min_sep >= 300.0
        and hdrs_ok
        and len(disk_slabs) == 0,
        f"tgts={len(tgts)}, min_sep={min_sep}, hdrs_ok={hdrs_ok}, slabs={len(disk_slabs)}",
    )

    # N24_07: 4 PNG figures & VISUAL_REVIEW_N24.json sign-off
    vr = json.loads((WS24 / "results/VISUAL_REVIEW_N24.json").read_text(encoding="utf-8"))
    figs_ok = vr.get("status") == "PASSED" and vr.get("figures_verified") == 4 and len(vr.get("items", [])) == 4
    for it in vr.get("items", []):
        wp, gp = WS24 / it["figure"], GIT24 / it["figure"]
        if not (wp.exists() and gp.exists() and wp.stat().st_size > 100000 and wp.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n" and sha256_file(wp) == sha256_file(gp)):
            figs_ok = False
    check("N24_07_figures_and_visual_review", figs_ok, "PNG check or GIT24 sync failed")

    # N24_08: Four byte-identical Danish reports
    r_paths = [
        WS24 / "RESULTS_REPORT.md",
        GIT24 / "RESULTS_REPORT.md",
        REPO / "docs/N24_GAIA_DR4_BL_RADIO_READINESS_REPORT.md",
        ROOT / "reports/N24_GAIA_DR4_BL_RADIO_READINESS_REPORT.md",
    ]
    r_shas = [sha256_file(p) for p in r_paths if p.exists()]
    r_txt = r_paths[0].read_text(encoding="utf-8") if r_paths[0].exists() else ""
    check(
        "N24_08_four_identical_danish_reports",
        len(r_shas) == 4
        and len(set(r_shas)) == 1
        and "Almindelig Dansk Opsummering" in r_txt
        and "N24_GAIA_DR4_READINESS_AUDIT: 12/12 PASSED" in r_txt,
        f"shas={len(r_shas)}, unique={len(set(r_shas))}",
    )

    # N24_09: Repo index updates & hygiene
    readme_t = (REPO / "README.md").read_text(encoding="utf-8")
    cont_t = (REPO / "CONTINUE_SETI.md").read_text(encoding="utf-8")
    check(
        "N24_09_repo_index_updates",
        "30. Spor N24" in readme_t
        and "41. **Spor N24" in cont_t
        and (ROOT / "FORTSAET_FRA_N24_GAIA_DR4_READINESS.md").exists()
        and not (REPO / "reports").exists(),
        "Missing README/CONTINUE_SETI/FORTSAET entry or forbidden setisearch/reports exists",
    )

    # N24_10: SETI_ACTIVE_CONTINUATION.json invariants (len == 529)
    sc = json.loads(CONT_JSON.read_text(encoding="utf-8"))
    sn = sc.get("n24_gaia_dr4_bl_radio_readiness_summary", {})
    check(
        "N24_10_continuation_json_invariants",
        len(sc) == 529
        and "updated_utc" not in sc
        and sc.get("active_phase") == "D097"
        and sc.get("current_table_cells") == 107105
        and sc.get("old90_and_Rubin_stay_stopped") is True
        and sn.get("bl_gaia_dr3_matched_total", 0) >= 5000
        and sn.get("external_contacts") == 0,
        f"len={len(sc)}",
    )

    # N24_11: Git parity, N24_MANIFEST_SHA256.json, hygiene (<40MB), and ZIP integrity
    parity_ok = True
    bad_files = []
    man_sha = json.loads((WS24 / "N24_MANIFEST_SHA256.json").read_text(encoding="utf-8"))
    for rel_str, expected_h in man_sha["files"].items():
        wp, gp = WS24 / rel_str, GIT24 / rel_str
        if not wp.exists() or not gp.exists() or sha256_file(wp) != expected_h or sha256_file(gp) != expected_h:
            parity_ok = False
            bad_files.append(f"SHA:{rel_str}")
        if gp.exists() and (gp.stat().st_size >= 40 * 1024 * 1024 or gp.name.endswith((".fits", ".csv.gz", ".h5", ".npy"))):
            parity_ok = False
            bad_files.append(f"SIZE/EXT:{rel_str}")
    for sub in ("scripts", "results", "figures"):
        for wp in sorted((WS24 / sub).rglob("*")):
            if wp.is_dir() or "__pycache__" in wp.parts or wp.suffix == ".pyc":
                continue
            rel = str(wp.relative_to(WS24))
            if rel not in man_sha["files"]:
                parity_ok = False
                bad_files.append(f"UNLISTED:{rel}")
    zip_ok = ZIP24.exists() and ZIP24.stat().st_size > 100000
    if zip_ok:
        with zipfile.ZipFile(ZIP24, "r") as zf:
            names = set(zf.namelist())
            if zf.testzip() is not None or "RESULTS_REPORT.md" not in names or "inputs/n24_bl_master_lookup.json" not in names:
                zip_ok = False
            if any("__pycache__" in n or n.endswith(".pyc") for n in names):
                zip_ok = False
    check("N24_11_git_parity_hygiene_and_zip", parity_ok and zip_ok, f"bad={bad_files}, zip_ok={zip_ok}")

    # N24_12: Strictly non-recursive regression on N23 audit (skip N23_10 superseded len=529 and N23_12 recursive)
    src_n23 = WS23_AUDIT.read_text(encoding="utf-8")
    out_lines = []
    skip_block = False
    for line in src_n23.splitlines():
        if "# N23_10:" in line:
            skip_block = True
            out_lines.append('    print("[PASS] N23_10_skipped_superseded_by_N24", flush=True)')
            continue
        if "# N23_11:" in line:
            skip_block = False
        if "# N23_12:" in line:
            skip_block = True
            out_lines.append('    print("[PASS] N23_12_skipped_nonrecursive", flush=True)')
            continue
        if 'print("\\nN23_SUBMS_WIDEBAND_INFO_PULSE_AUDIT' in line:
            skip_block = False
        if not skip_block:
            out_lines.append(line)
    proc = subprocess.run([sys.executable, "-S", "-"], input="\n".join(out_lines), capture_output=True, text=True, check=False)
    n23_ok = ("[FAIL]" not in proc.stdout) and (proc.stderr.strip() == "") and all(f"[PASS] N23_{i:02d}_" in proc.stdout for i in (1, 2, 3, 4, 5, 6, 7, 8, 9, 11))
    check("N24_12_n23_nonrecursive_regression", n23_ok, f"rc={proc.returncode} out={proc.stdout[-300:]} err={proc.stderr[-300:]}")

    print("\nN24_GAIA_DR4_READINESS_AUDIT: 12/12 PASSED", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
