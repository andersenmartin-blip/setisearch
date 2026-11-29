#!/usr/bin/env python3
"""
Pure-stdlib (/usr/bin/python3 -S) 12-check verification suite for Spor N21:
  SPOR_N21_1M_MILKY_WAY_DYSON_SPHERE_AND_RADIO_CENSUS
"""
from __future__ import annotations

import csv
import hashlib
import json
import os
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
WS21 = ROOT / "analysis_workspace/work_n21_20261129_1m_dyson_sphere_census"
INP21 = ROOT / "inputs_n21_20261129"
REPO = ROOT / "setisearch"
GIT21 = REPO / "progress/2026-11-29-n21-1m-dyson-sphere-census"
ZIP21 = ROOT / "archives_n21/SETI_N21_1M_DYSON_SPHERE_CENSUS_2026-11-29.zip"
CONT_JSON = ROOT / "SETI_ACTIVE_CONTINUATION.json"
WS20_AUDIT = ROOT / "analysis_workspace/work_n20_20261129_complete_gaia_rvs_1m_census/scripts/audit_n20_complete_gaia_rvs.py"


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


def main() -> int:
    # N21_1: Locks & sealed analyzer SHA-256
    ml = json.loads((WS21 / "results/METHOD_LOCK.json").read_text(encoding="utf-8"))
    il = json.loads((WS21 / "results/IMPLEMENTATION_LOCK.json").read_text(encoding="utf-8"))
    analyzer_p = WS21 / "scripts/n21_dyson_sphere_analyzer.py"
    manifest_p = INP21 / "n21_master_manifest.json"
    check(
        "N21_1_locks_and_sealed_analyzer_sha256",
        ml["sealed_utc"] == il["locked_utc"] == il["sealed_utc"]
        and sha256_file(analyzer_p) == ml["analyzer_sha256"] == il["analyzer_sha256"]
        and sha256_file(WS21 / "results/METHOD_LOCK.json") == il["method_lock_sha256"]
        and sha256_file(manifest_p) == ml["master_manifest_sha256"] == il["master_manifest_sha256"],
        "Lock timestamps or SHA-256 mismatch",
    )

    # N21_2: Master manifest & 948,750 AllWISE coverage
    manifest = json.loads(manifest_p.read_text(encoding="utf-8"))
    summary = json.loads((WS21 / "results/N21_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
    check(
        "N21_2_master_manifest_and_allwise_coverage",
        manifest["total_unique_stars"] == 957989
        and manifest["total_chunks"] == 192
        and summary["total_allwise_matched"] == 948750
        and summary["match_rate_pct"] >= 99.0
        and summary["pass_hygiene_stars"] == 469778
        and summary["primary_ms_clean_stars"] == 202219
        and summary["exoplanet_hosts_matched"] == 522,
        f"Unexpected coverage counts: matched={summary.get('total_allwise_matched')}",
    )

    # N21_3: Project Hephaistos II (A-G) positive control anchor
    heph_rows = list(csv.DictReader((WS21 / "results/N21_HEPHAISTOS7_BENCHMARK.csv").open(encoding="utf-8")))
    strict_cnt = sum(1 for r in heph_rows if str(r["dyson_sed_triggered"]).lower() == "true")
    phys_cnt = sum(1 for r in heph_rows if float(r["delta_chi2"]) >= 20.0 and float(r["gamma"]) >= 0.035)
    check(
        "N21_3_hephaistos7_positive_control_anchor",
        len(heph_rows) == 7 and strict_cnt == 5 and phys_cnt == 7,
        f"len={len(heph_rows)}, strict={strict_cnt}, phys={phys_cnt}",
    )

    # N21_4: 3,000-trial real-data injection benchmark
    bench_rows = list(csv.DictReader((WS21 / "results/N21_INJECTION_BENCHMARK.csv").open(encoding="utf-8")))
    bmap = {r["trial_class"]: r for r in bench_rows}
    tot_tr = sum(int(r["trials"]) for r in bench_rows)
    check(
        "N21_4_benchmark_3000_trials",
        len(bench_rows) == 7
        and tot_tr == 3000
        and float(bmap["DYSON_GAMMA_0P05"]["n21_rate"]) >= 0.98
        and float(bmap["DYSON_GAMMA_0P15"]["n21_rate"]) == 1.0
        and float(bmap["DYSON_GAMMA_0P30"]["n21_rate"]) == 1.0
        and int(bmap["NULL_PHOTOSPHERE"]["n21_detections"]) == 0
        and int(bmap["W3_SPIKE_ARTIFACT"]["n21_detections"]) == 0
        and int(bmap["REDDENED_NO_EXCESS"]["n21_detections"]) == 0,
        f"tot_tr={tot_tr}, bmap={bmap}",
    )

    # N21_5: Stage 3 forensic & radio vetting + zero forced negatives honesty
    vet_json = json.loads((WS21 / "results/N21_STAGE3_VETTING.json").read_text(encoding="utf-8"))
    vet_rows = list(csv.DictReader((WS21 / "results/N21_STAGE2_TRIGGERS_VETTED.csv").open(encoding="utf-8")))
    unres_rows = list(csv.DictReader((WS21 / "results/N21_UNRESOLVED_CANDIDATES.csv").open(encoding="utf-8")))
    exo_rows = list(csv.DictReader((WS21 / "results/N21_EXOPLANET_HOSTS_RADIO_DYSON.csv").open(encoding="utf-8")))
    unres_sids = {int(r["source_id"]) for r in unres_rows}
    check(
        "N21_5_stage3_vetting_and_unresolved_honesty",
        len(vet_rows) == 29
        and vet_json["stage2_triggers_vetted"] == 14
        and vet_json["subgate_tails_vetted"] == 15
        and vet_json["unresolved_isolated_candidates"] == 2
        and len(unres_rows) == 2
        and unres_sids == {5403198948634826752, 2865304731933162624}
        and vet_json["verified_eti_candidates"] == 0
        and vet_json["external_contacts"] == 0
        and (WS21 / "results/n21_cutouts.npz").exists()
        and vet_json["cutouts_npz_entries"] == 65
        and len(exo_rows) == 522,
        f"vet_json={vet_json}",
    )

    # N21_6: Exact Bayesian Beta(k+0.5, N_eff-k+0.5) bounds
    bb = vet_json["bayesian_bounds"]
    check(
        "N21_6_exact_bayesian_bounds",
        bb["ALL_MATCHED_ALLWISE"]["k_unresolved"] == 2
        and bb["ALL_MATCHED_ALLWISE"]["jeffreys_f95_eff_pct"] == 0.00059
        and bb["PRIMARY_MS_CLEAN"]["k_unresolved"] == 2
        and bb["PRIMARY_MS_CLEAN"]["jeffreys_f95_eff_pct"] == 0.00276
        and bb["MS_G_SOLAR"]["k_unresolved"] == 0
        and bb["MS_G_SOLAR"]["jeffreys_f95_eff_pct"] == 0.00223
        and bb["MS_EXT_500PC"]["k_unresolved"] == 0
        and bb["MS_EXT_500PC"]["jeffreys_f95_eff_pct"] == 0.0014
        and bb["EXOPLANET_HOSTS_MATCHED"]["k_unresolved"] == 0
        and bb["EXOPLANET_HOSTS_MATCHED"]["jeffreys_f95_eff_pct"] == 0.37017,
        f"bb mismatch: {bb}",
    )

    # N21_7: 6 PNGs & Visual Review sign-off
    vr = json.loads((WS21 / "results/VISUAL_REVIEW_N21.json").read_text(encoding="utf-8"))
    figs_ok = (vr.get("status") == "PASSED" and vr.get("figures_verified") == 6)
    for item in vr.get("items", []):
        fp = WS21 / item["figure"]
        if not (fp.exists() and fp.stat().st_size > 100000 and fp.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"):
            figs_ok = False
    check("N21_7_figures_and_visual_review", figs_ok, "Missing or invalid PNG or review status")

    # N21_8: Four byte-identical Danish reports
    r_paths = [
        WS21 / "RESULTS_REPORT.md",
        GIT21 / "RESULTS_REPORT.md",
        REPO / "docs/N21_1M_DYSON_SPHERE_CENSUS_REPORT.md",
        ROOT / "reports/N21_1M_DYSON_SPHERE_CENSUS_REPORT.md",
    ]
    r_shas = [sha256_file(p) for p in r_paths if p.exists()]
    r_txt = r_paths[0].read_text(encoding="utf-8") if r_paths[0].exists() else ""
    check(
        "N21_8_four_identical_reports",
        len(r_shas) == 4
        and len(set(r_shas)) == 1
        and "Almindelig Dansk Opsummering" in r_txt
        and "N21_1M_DYSON_CENSUS_AUDIT: 12/12 PASSED" in r_txt,
        f"r_shas={len(r_shas)} unique={len(set(r_shas))}",
    )

    # N21_9: Repo index updates & hygiene
    readme_t = (REPO / "README.md").read_text(encoding="utf-8")
    cont_t = (REPO / "CONTINUE_SETI.md").read_text(encoding="utf-8")
    check(
        "N21_9_repo_index_updates",
        "27. Spor N21" in readme_t
        and "38. **Spor N21" in cont_t
        and (ROOT / "FORTSAET_FRA_N21_1M_DYSON_SPHERE_CENSUS.md").exists()
        and not (REPO / "reports").exists(),
        "Missing README/CONTINUE_SETI/FORTSAET entry or forbidden setisearch/reports dir exists",
    )

    # N21_10: SETI_ACTIVE_CONTINUATION.json invariants
    sc = json.loads(CONT_JSON.read_text(encoding="utf-8"))
    s_n21 = sc.get("n21_1m_dyson_sphere_census_summary", {})
    check(
        "N21_10_continuation_json_invariants",
        len(sc) == 526
        and "updated_utc" not in sc
        and sc.get("active_phase") == "D097"
        and sc.get("current_table_cells") == 107105
        and sc.get("old90_and_Rubin_stay_stopped") is True
        and s_n21.get("total_allwise_matched") == 948750
        and s_n21.get("primary_ms_clean_stars") == 202219
        and s_n21.get("unresolved_isolated_candidates") == 2
        and s_n21.get("verified_eti_candidates") == 0
        and s_n21.get("external_contacts") == 0,
        f"len={len(sc)}, keys check failed",
    )

    # N21_11: Git parity, hygiene (<40MB, no bulk files) & ZIP verification
    parity_ok = not (WS21 / "results/checkpoints").exists()
    bad_files = []
    for sub in ("scripts", "results", "figures"):
        wdir = WS21 / sub
        gdir = GIT21 / sub
        for wp in sorted(wdir.rglob("*")):
            if wp.is_dir() or "__pycache__" in wp.parts or wp.suffix == ".pyc":
                continue
            rel = wp.relative_to(wdir)
            gp = gdir / rel
            if not gp.exists() or sha256_file(wp) != sha256_file(gp):
                parity_ok = False
                bad_files.append(str(rel))
            if gp.exists() and (gp.stat().st_size >= 40 * 1024 * 1024 or gp.name.endswith((".fits", ".csv.gz", ".h5"))):
                parity_ok = False
                bad_files.append(f"BULK:{rel}")
    zip_ok = ZIP21.exists() and ZIP21.stat().st_size > 100000
    if zip_ok:
        with zipfile.ZipFile(ZIP21, "r") as zf:
            bad = zf.testzip()
            names = set(zf.namelist())
            if bad is not None or "RESULTS_REPORT.md" not in names or "inputs/n21_master_manifest.json" not in names:
                zip_ok = False
            if any("__pycache__" in n or "/checkpoints/" in n or n.endswith(".pyc") for n in names):
                zip_ok = False
    check("N21_11_git_parity_hygiene_and_zip", parity_ok and zip_ok, f"bad={bad_files}, zip_ok={zip_ok}")

    # N21_12: Strictly non-recursive regression test on Spor N20 audit checks (1..9, 11; N20_10 superseded by N21 len=526)
    src_n20 = (
        WS20_AUDIT.read_text(encoding="utf-8")
        .replace('run_check("N20_10_continuation_json_invariants", c10)', "# N20_10 skipped (superseded by N21 len=526)")
        .replace('run_check("N20_12_n19_nonrecursive_regression", c12)', "# N20_12 skipped (non-recursive 1-hop)")
    )
    proc = subprocess.run([sys.executable, "-S", "-"], input=src_n20, capture_output=True, text=True, check=False)
    n20_ok = ("[FAIL]" not in proc.stdout) and (proc.stderr.strip() == "") and all(f"[PASS] N20_{i}_" in proc.stdout for i in (1, 2, 3, 4, 5, 6, 7, 8, 9, 11))
    check(
        "N21_12_n20_nonrecursive_regression",
        n20_ok,
        f"rc={proc.returncode} out={proc.stdout[-300:]} err={proc.stderr[-300:]}",
    )

    print("\nN21_1M_DYSON_CENSUS_AUDIT: 12/12 PASSED", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
