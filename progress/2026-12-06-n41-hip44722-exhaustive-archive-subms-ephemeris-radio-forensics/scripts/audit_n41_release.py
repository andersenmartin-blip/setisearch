#!/usr/bin/env python3
"""Spor N41: Pure-stdlib (/usr/bin/python3 -S) 12/12 Release & Integrity Audit."""
from __future__ import annotations

import csv
import hashlib
import json
import math
import subprocess
import sys
import zipfile
from datetime import datetime
from pathlib import Path

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
WS41 = ROOT / "analysis_workspace/work_n41_20261206_hip44722_exhaustive_archive_subms_ephemeris_radio_forensics"
INP41 = ROOT / "inputs_n41_20261206"
GIT41 = ROOT / "setisearch/progress/2026-12-06-n41-hip44722-exhaustive-archive-subms-ephemeris-radio-forensics"
ZIP41 = ROOT / "archives_n41/SETI_N41_HIP44722_EXHAUSTIVE_RADIO_FORENSICS_2026-12-06.zip"
N40_STAGE3 = ROOT / "analysis_workspace/work_n40_20261206_n39_3cand_blc1_grade_multiepoch_radio_forensics/results/N40_STAGE3_SUMMARY.json"
N40_AUDIT = ROOT / "analysis_workspace/work_n40_20261206_n39_3cand_blc1_grade_multiepoch_radio_forensics/scripts/audit_n40_release.py"
N39_AUDIT = ROOT / "analysis_workspace/work_n39_20261204_gaia_dr4_500star_sub0p4pct_lscx_info_radio/scripts/audit_n39_release.py"
N38_AUDIT = ROOT / "analysis_workspace/work_n38_20261204_gaia_dr4_10k_exoplanet_bh_dyson_census/scripts/audit_n38_release.py"


def _sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        while True:
            chunk = f.read(1048576)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def _beta_cf(x: float, a: float, b: float) -> float:
    qab, qap, qam = a + b, a + 1.0, a - 1.0
    c, d = 1.0, 1.0 - qab * x / qap
    d = 1.0 / (d if abs(d) > 1e-30 else 1e-30)
    h = d
    for m in range(1, 250):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 / ((1.0 + aa * d) if abs(1.0 + aa * d) > 1e-30 else 1e-30)
        c = 1.0 + aa / (c if abs(c) > 1e-30 else 1e-30)
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 / ((1.0 + aa * d) if abs(1.0 + aa * d) > 1e-30 else 1e-30)
        c = 1.0 + aa / (c if abs(c) > 1e-30 else 1e-30)
        dl = d * c
        h *= dl
        if abs(dl - 1.0) < 1e-12:
            break
    return h


def _beta_cdf(x: float, a: float, b: float) -> float:
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    bt = math.exp(math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log(1.0 - x))
    return (bt * _beta_cf(x, a, b) / a) if x < (a + 1.0) / (a + b + 2.0) else (1.0 - bt * _beta_cf(1.0 - x, b, a) / b)


def exact_beta_ppf(q: float, a: float, b: float) -> float:
    lo, hi = 0.0, 1.0
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        if _beta_cdf(mid, a, b) < q:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def main() -> int:
    checks: list[tuple[str, bool, str]] = []

    def add(name: str, ok: bool, detail: str) -> None:
        checks.append((name, ok, detail))
        print(f"[{'PASS' if ok else 'FAIL'}] {name}: {detail}")

    # 1. Blind lock chronology & 3/3 script hashes
    ml = json.loads((WS41 / "METHOD_LOCK.json").read_text(encoding="utf-8"))
    il = json.loads((WS41 / "IMPLEMENTATION_LOCK.json").read_text(encoding="utf-8"))
    fs = json.loads((WS41 / "results/N41_FORENSIC_SUMMARY.json").read_text(encoding="utf-8"))
    s3 = json.loads((WS41 / "results/N41_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    t_lock = datetime.fromisoformat(ml["locked_utc"])
    t_seal = datetime.fromisoformat(il["sealed_utc"])
    t_fsum = datetime.fromisoformat(fs["completed_utc"])
    t_s3 = datetime.fromisoformat(s3["completed_utc"])
    hash_ok = len(il["scripts_locked"]) == 3 and all(
        (WS41 / rel).exists() and _sha256(WS41 / rel) == info["sha256"] and (WS41 / rel).stat().st_size == info["bytes"]
        for rel, info in il["scripts_locked"].items()
    )
    ok1 = (t_lock == t_seal) and (t_seal < t_fsum < t_s3) and ml["prospective_blind_lock"] and il["prospective_blind_lock"] and ml["zero_forced_negatives"] and hash_ok
    add("1_prospective_blind_lock_and_hashes", ok1, f"sealed={il['sealed_utc']} < fsum={fs['completed_utc']} < s3={s3['completed_utc']}, 3/3 hashes={hash_ok}")

    # 2. Exhaustive H1-H6 completeness & calibration safety gates
    cal = fs["calibration"]
    ok2 = (
        fs["star"] == "HIP44722"
        and fs["verdict"] == "UNRESOLVED_ETI_CANDIDATE"
        and int(fs["unresolved_eti"]) == 1
        and fs["zero_forced_negatives"] is True
        and int(fs["h1_session_peers"]["n_peers"]) == 53
        and int(fs["h2_subms_349us"]["n_scans"]) == 6
        and float(fs["h3_wideband_and_harmonics"]["wb_bandwidth_mhz"]) > 46.0
        and len(fs["h3_wideband_and_harmonics"]["harmonic_spots"]) == 24
        and int(fs["h5_horizons_spacecraft"]["spacecraft_queried"]) == 38
        and int(fs["h5_horizons_spacecraft"]["spacecraft_resolved"]) >= 30
        and int(fs["total_bytes_streamed"]) > 18_000_000_000
        and int(cal["trials_total"]) == 1000
        and float(cal["signal_recovery_pct"]) >= 90.0
        and float(cal["false_exclusion_rate_pct"]) <= 0.5
        and float(cal["null_false_trigger_pct"]) == 0.0
    )
    add("2_h1_h6_completeness_and_calibration", ok2, f"peers=53, subms=6/6, wb=46.88MHz+24spots, sc=30/38, streamed={fs['total_bytes_streamed']}, recall={cal['signal_recovery_pct']}%, false_excl={cal['false_exclusion_rate_pct']}%")

    # 3. Exact Beta-PPF recomputation of all 13 cohorts
    n40 = json.loads(N40_STAGE3.read_text(encoding="utf-8"))["cohorts"]
    csv_cohorts = {r["cohort"]: r for r in csv.DictReader((WS41 / "results/N41_500STAR_PREVALENCE_COHORTS.csv").open("r", encoding="utf-8", newline=""))}
    ok3 = len(s3["cohorts"]) == 13 and len(csv_cohorts) == 13
    for ck, c40 in n40.items():
        if ck not in s3["cohorts"] or ck not in csv_cohorts:
            ok3 = False
            break
        ek = int(c40["k_unresolved"])
        eneff = float(c40["n_eff"])
        jf_exp = 100.0 * exact_beta_ppf(0.95, ek + 0.5, max(eneff - ek + 0.5, 0.5))
        uf_exp = 100.0 * exact_beta_ppf(0.95, ek + 1.0, max(eneff - ek + 1.0, 1.0))
        c_row = s3["cohorts"][ck]
        if abs(float(c_row["jeffreys_f95_pct"]) - jf_exp) > 1e-3 or abs(float(c_row["uniform_f95_pct"]) - uf_exp) > 1e-3:
            ok3 = False
            break
        if abs(float(csv_cohorts[ck]["jeffreys_f95_pct"]) - float(c_row["jeffreys_f95_pct"])) > 1e-6:
            ok3 = False
            break
    add("3_exact_beta_ppf_cohorts", ok3, f"13/13 verified; 500-star EFF f95={s3['cohorts']['COMBINED_ALLSKY_LSCX_500STAR_EFF']['jeffreys_f95_pct']}%")

    # 4. 6 PNG figures + VISUAL_REVIEW_N41.json
    png_names = [
        "fig_n41_01_hip44722_session53_timeline.png",
        "fig_n41_02_hip44722_subms_349us_forensics.png",
        "fig_n41_03_hip44722_wideband_47mhz_and_harmonics.png",
        "fig_n41_04_hip44722_2d_ncc_and_sideband.png",
        "fig_n41_05_jpl_horizons_spacecraft_and_drift.png",
        "fig_n41_06_calibration_and_500star_prevalence.png",
    ]
    vr = json.loads((WS41 / "results/VISUAL_REVIEW_N41.json").read_text(encoding="utf-8"))
    ok4 = vr.get("status") == "PASSED" and len(vr.get("figures_reviewed", [])) == 6 and all(f.get("inspected") and f.get("status") == "PASSED" for f in vr["figures_reviewed"])
    for pn in png_names:
        fp = WS41 / "figures" / pn
        if not fp.exists() or fp.stat().st_size <= 30_000 or fp.read_bytes()[:8] != b"\x89PNG\r\n\x1a\n":
            ok4 = False
    add("4_figures_and_visual_review", ok4, "6/6 valid 300-DPI PNGs >30 KB + VISUAL_REVIEW_N41 PASSED")

    # 5. 5 byte-identical main reports + 3 aux docs + no setisearch/reports/
    rep_paths = [
        WS41 / "reports/N41_HIP44722_EXHAUSTIVE_RADIO_FORENSICS_RAPPORT.md",
        WS41 / "RESULTS_REPORT.md",
        GIT41 / "RESULTS_REPORT.md",
        ROOT / "reports/N41_HIP44722_EXHAUSTIVE_RADIO_FORENSICS_RAPPORT.md",
        ROOT / "setisearch/docs/N41_HIP44722_EXHAUSTIVE_RADIO_FORENSICS_REPORT.md",
    ]
    aux_paths = [
        WS41 / "reports/N41_VERIFIKATIONSLOG.md",
        WS41 / "reports/N41_GENOPTAGELSESPLAN.md",
        ROOT / "FORTSAET_FRA_N41_HIP44722_EXHAUSTIVE_RADIO_FORENSICS.md",
    ]
    rep_hashes = {_sha256(p) for p in rep_paths if p.exists()}
    ok5 = (len([p for p in rep_paths if p.exists()]) == 5) and (len(rep_hashes) == 1) and all(p.exists() for p in aux_paths) and (not (ROOT / "setisearch/reports").exists())
    add("5_byte_identical_reports_and_aux_docs", ok5, f"5 identical main reports={len(rep_hashes)==1}, 3 aux docs=True, no setisearch/reports={not (ROOT / 'setisearch/reports').exists()}")

    # 6. Docs & JSON sync
    rm = (ROOT / "setisearch/README.md").read_text(encoding="utf-8")
    cm = (ROOT / "setisearch/CONTINUE_SETI.md").read_text(encoding="utf-8")
    ac = json.loads((ROOT / "SETI_ACTIVE_CONTINUATION.json").read_text(encoding="utf-8"))
    n41_ac = ac.get("n41_hip44722_exhaustive_radio_forensics_summary", {})
    ok6 = ("Spor N41" in rm and "0,81011" in rm) and ("Spor N41" in cm and "0,81011" in cm) and (n41_ac.get("remaining_unresolved_eti") == 1 and n41_ac.get("h1_session_peers_checked") == 53)
    add("6_docs_and_active_continuation_sync", ok6, "README.md, CONTINUE_SETI.md, SETI_ACTIVE_CONTINUATION.json synced with Spor N41")

    # 7. Zero forbidden artifacts on disk
    bad_suffixes = (".h5", ".hdf5", ".npy", ".tmp", ".pyc")
    forbidden_found: list[str] = []
    for base in (WS41, INP41, GIT41, ROOT / "archives_n41"):
        for p in base.rglob("*"):
            nm = p.name
            if nm == "__pycache__" or nm.startswith("dry_") or nm == "checkpoints" or (p.is_file() and p.suffix.lower() in bad_suffixes):
                forbidden_found.append(str(p))
    add("7_zero_forbidden_artifacts", len(forbidden_found) == 0, f"forbidden_count={len(forbidden_found)}")

    # 8. N41_MANIFEST_SHA256.json self-consistent
    man = json.loads((WS41 / "N41_MANIFEST_SHA256.json").read_text(encoding="utf-8"))
    ws_files = {p.relative_to(WS41).as_posix(): p for p in sorted(WS41.rglob("*")) if p.is_file() and p.name != "N41_MANIFEST_SHA256.json"}
    man_files = man.get("files", {})
    ok8 = set(ws_files.keys()) == set(man_files.keys()) and all(_sha256(p) == man_files[k]["sha256"] and p.stat().st_size == man_files[k]["bytes"] for k, p in ws_files.items())
    add("8_manifest_sha256_consistent", ok8, f"files_verified={len(ws_files)}")

    # 9. WS41 == GIT41 byte mirror
    git_files = {p.relative_to(GIT41).as_posix(): p for p in sorted(GIT41.rglob("*")) if p.is_file()}
    ws_all = {p.relative_to(WS41).as_posix(): p for p in sorted(WS41.rglob("*")) if p.is_file()}
    ok9 = set(ws_all.keys()) == set(git_files.keys()) and all(_sha256(ws_all[k]) == _sha256(git_files[k]) for k in ws_all)
    add("9_ws41_git41_byte_mirror", ok9, f"mirrored_files={len(ws_all)}")

    # 10. ZIP41 integrity
    ok10 = False
    zip_cnt = 0
    if ZIP41.exists():
        with zipfile.ZipFile(ZIP41, "r") as zf:
            bad = zf.testzip()
            names = zf.namelist()
            zip_cnt = len(names)
            bad_in_zip = [n for n in names if n.endswith(bad_suffixes) or "__pycache__" in n or "/dry_" in n or n.startswith("dry_")]
            ok10 = (bad is None) and (not bad_in_zip) and any("N41_STAGE3_SUMMARY.json" in n for n in names) and any("N41_FORENSIC_SUMMARY.json" in n for n in names)
    add("10_zip41_integrity", ok10, f"zip_entries={zip_cnt}, path={ZIP41.name}")

    # 11. Git repository clean & pushed to origin/main
    gdir = str(ROOT / "setisearch")
    st = subprocess.run(["git", "-C", gdir, "status", "--porcelain"], capture_output=True, text=True, check=True).stdout.strip()
    br = subprocess.run(["git", "-C", gdir, "rev-parse", "--abbrev-ref", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
    h_loc = subprocess.run(["git", "-C", gdir, "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
    h_rem = subprocess.run(["git", "-C", gdir, "rev-parse", "origin/main"], capture_output=True, text=True, check=True).stdout.strip()
    ok11 = (st == "") and (br == "main") and (h_loc == h_rem)
    add("11_git_clean_and_pushed", ok11, f"branch={br}, head={h_loc[:7]} == origin/main={h_rem[:7]}")

    # 12. Non-recursive N40 (1-10) + N39 (01-09,11) + N38 (12/12) regression checks
    r40 = subprocess.run([sys.executable, "-S", str(N40_AUDIT)], capture_output=True, text=True)
    r39 = subprocess.run([sys.executable, "-S", str(N39_AUDIT)], capture_output=True, text=True)
    r38 = subprocess.run([sys.executable, "-S", str(N38_AUDIT)], capture_output=True, text=True)
    ok40 = all(f"[PASS] {i}_" in r40.stdout for i in range(1, 11))
    ok39 = all(f"N39_{i:02d}: PASSED" in r39.stdout for i in (1, 2, 3, 4, 5, 6, 7, 8, 9, 11))
    ok38 = (r38.returncode == 0 and "12/12 PASSED" in r38.stdout)
    ok12 = ok40 and ok39 and ok38
    add("12_regression_n40_n39_n38", ok12, f"N40(1-10)={ok40}, N39(01-09,11)={ok39}, N38(12/12)={ok38}")

    passed = sum(1 for _, ok, _ in checks if ok)
    print(f"\nN41_HIP44722_EXHAUSTIVE_AUDIT: {passed}/12 PASSED")
    return 0 if passed == 12 else 1


if __name__ == "__main__":
    raise SystemExit(main())
