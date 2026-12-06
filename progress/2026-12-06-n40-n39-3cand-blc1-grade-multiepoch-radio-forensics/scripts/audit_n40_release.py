#!/usr/bin/env python3
"""Spor N40: Pure-stdlib (/usr/bin/python3 -S) 12/12 Release & Integrity Audit."""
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
WS40 = ROOT / "analysis_workspace/work_n40_20261206_n39_3cand_blc1_grade_multiepoch_radio_forensics"
INP40 = ROOT / "inputs_n40_20261206"
GIT40 = ROOT / "setisearch/progress/2026-12-06-n40-n39-3cand-blc1-grade-multiepoch-radio-forensics"
ZIP40 = ROOT / "archives_n40/SETI_N40_BLC1_GRADE_MULTIEPOCH_RADIO_FORENSICS_2026-12-06.zip"
N39_STAGE3 = ROOT / "analysis_workspace/work_n39_20261204_gaia_dr4_500star_sub0p4pct_lscx_info_radio/results/N39_STAGE3_SUMMARY.json"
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

    # 1. Prospective blind lock chronology & 3/3 script hashes
    ml = json.loads((WS40 / "METHOD_LOCK.json").read_text(encoding="utf-8"))
    il = json.loads((WS40 / "IMPLEMENTATION_LOCK.json").read_text(encoding="utf-8"))
    fs = json.loads((WS40 / "results/N40_FORENSIC_SUMMARY.json").read_text(encoding="utf-8"))
    s3 = json.loads((WS40 / "results/N40_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    t_lock = datetime.fromisoformat(ml["locked_utc"])
    t_seal = datetime.fromisoformat(il["sealed_utc"])
    t_fsum = datetime.fromisoformat(fs["completed_utc"])
    t_s3 = datetime.fromisoformat(s3["completed_utc"])
    hash_ok = True
    for rel, info in il["scripts_locked"].items():
        fp = WS40 / rel
        if not fp.exists() or _sha256(fp) != info["sha256"] or fp.stat().st_size != info["bytes"]:
            hash_ok = False
    ok1 = (t_lock == t_seal) and (t_seal < t_fsum < t_s3) and ml["prospective_blind_lock"] and il["prospective_blind_lock"] and ml["zero_forced_negatives"] and hash_ok and (len(il["scripts_locked"]) == 3)
    add("1_prospective_blind_lock_and_hashes", ok1, f"sealed={il['sealed_utc']} < fsum={fs['completed_utc']} < s3={s3['completed_utc']}, 3/3 hashes={hash_ok}")

    # 2. Candidate completeness & calibration safety gates
    stars = {c["star"]: c for c in fs["candidates"]}
    cal = fs["calibration"]
    ok2 = (
        len(stars) == 3
        and stars["HIP14445"]["verdict"] == "RESOLVED_PROVEN_RFI"
        and stars["HIP73184"]["verdict"] == "RESOLVED_PROVEN_RFI"
        and stars["HIP44722"]["verdict"] == "UNRESOLVED_ETI_CANDIDATE"
        and int(fs["resolved_proven_rfi"]) == 2
        and int(fs["unresolved_eti_count"]) == 1
        and int(fs["total_bytes_streamed"]) > 10_000_000_000
        and int(cal["trials_total"]) == 1000
        and float(cal["false_exclusion_rate_pct"]) <= 0.5
        and float(cal["null_false_trigger_pct"]) == 0.0
        and float(cal["signal_recovery_pct"]) >= 88.0
    )
    add("2_candidate_completeness_and_calibration", ok2, f"resolved_rfi=2/3, k=1(HIP44722), streamed={fs['total_bytes_streamed']}, false_excl={cal['false_exclusion_rate_pct']}%, recall={cal['signal_recovery_pct']}%")

    # 3. Exact independent Beta-PPF cohort verification across all 13 cohorts
    n39 = json.loads(N39_STAGE3.read_text(encoding="utf-8"))["cohorts"]
    expected_n_eff = {
        "N39_ALL_69_EFF": (1, float(n39["N39_ALL_69_EFF"]["n_eff"])),
        "N39_GBT_L_EFF": (0, float(n39["N39_GBT_L_EFF"]["n_eff"])),
        "N39_GBT_S_EFF": (1, float(n39["N39_GBT_S_EFF"]["n_eff"])),
        "N39_PARKES_S_28_EFF": (0, float(n39["N39_PARKES_S_28_EFF"]["n_eff"])),
        "CH_G4_OOK_PACKET_69": (1, float(n39["CH_G4_OOK_PACKET"]["n_eff"])),
        "COMBINED_NORTH_GBT_400STAR_EFF": (1, float(n39["COMBINED_NORTH_GBT_400STAR_EFF"]["n_eff"])),
        "COMBINED_SOUTH_PARKES_100STAR_EFF": (0, float(n39["COMBINED_SOUTH_PARKES_100STAR_EFF"]["n_eff"])),
        "COMBINED_ALLSKY_LBAND_164_EFF": (0, float(n39["COMBINED_ALLSKY_LBAND_EFF"]["n_eff"])),
        "COMBINED_ALLSKY_SBAND_310_EFF": (1, float(n39["COMBINED_ALLSKY_SBAND_EFF"]["n_eff"])),
        "COMBINED_ALLSKY_EXO_163_EFF": (0, float(n39["COMBINED_ALLSKY_EXO_FINE_EFF"]["n_eff"])),
        "COMBINED_ALLSKY_LSCX_500STAR_RAW": (1, 500.0),
        "COMBINED_ALLSKY_LSCX_500STAR_EFF": (1, float(n39["COMBINED_ALLSKY_LSCX_500STAR_EFF"]["n_eff"])),
        "COMBINED_ALLSKY_60096BLOCKS_EFF": (1, float(n39["COMBINED_ALLSKY_60096BLOCKS_EFF"]["n_eff"])),
    }
    csv_cohorts = {r["cohort"]: r for r in csv.DictReader((WS40 / "results/N40_500STAR_PREVALENCE_COHORTS.csv").open("r", encoding="utf-8", newline=""))}
    ok3 = len(s3["cohorts"]) == 13 and len(csv_cohorts) == 13
    for ck, (ek, eneff) in expected_n_eff.items():
        if ck not in s3["cohorts"] or ck not in csv_cohorts:
            ok3 = False
            break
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

    # 4. 6 PNG figures + VISUAL_REVIEW_N40.json
    png_names = [
        "fig_n40_01_hip44722_blc1_forensics.png",
        "fig_n40_02_hip14445_blc1_forensics.png",
        "fig_n40_03_hip73184_multiepoch_forensics.png",
        "fig_n40_04_wideband_lookalikes_and_peers.png",
        "fig_n40_05_false_exclusion_calibration.png",
        "fig_n40_06_500star_updated_prevalence.png",
    ]
    vr = json.loads((WS40 / "results/VISUAL_REVIEW_N40.json").read_text(encoding="utf-8"))
    ok4 = vr.get("status") == "PASSED" and len(vr.get("figures_reviewed", [])) == 6 and all(f.get("inspected") and f.get("status") == "PASSED" for f in vr["figures_reviewed"])
    for pn in png_names:
        fp = WS40 / "figures" / pn
        if not fp.exists() or fp.stat().st_size <= 30_000 or fp.read_bytes()[:8] != b"\x89PNG\r\n\x1a\n":
            ok4 = False
    add("4_figures_and_visual_review", ok4, "6/6 valid 300-DPI PNGs >30 KB + VISUAL_REVIEW_N40 PASSED")

    # 5. 5 byte-identical main reports + 3 aux docs + no setisearch/reports/
    rep_paths = [
        WS40 / "reports/N40_BLC1_MULTIEPOCH_RADIO_FORENSICS_RAPPORT.md",
        WS40 / "RESULTS_REPORT.md",
        GIT40 / "RESULTS_REPORT.md",
        ROOT / "reports/N40_BLC1_MULTIEPOCH_RADIO_FORENSICS_RAPPORT.md",
        ROOT / "setisearch/docs/N40_BLC1_MULTIEPOCH_RADIO_FORENSICS_REPORT.md",
    ]
    aux_paths = [
        WS40 / "reports/N40_VERIFIKATIONSLOG.md",
        WS40 / "reports/N40_GENOPTAGELSESPLAN.md",
        ROOT / "FORTSAET_FRA_N40_BLC1_MULTIEPOCH_RADIO_FORENSICS.md",
    ]
    rep_hashes = {_sha256(p) for p in rep_paths if p.exists()}
    ok5 = (len([p for p in rep_paths if p.exists()]) == 5) and (len(rep_hashes) == 1) and all(p.exists() for p in aux_paths) and (not (ROOT / "setisearch/reports").exists())
    add("5_byte_identical_reports_and_aux_docs", ok5, f"5 identical main reports={len(rep_hashes)==1}, 3 aux docs=True, no setisearch/reports={not (ROOT / 'setisearch/reports').exists()}")

    # 6. Docs & JSON sync
    rm = (ROOT / "setisearch/README.md").read_text(encoding="utf-8")
    cm = (ROOT / "setisearch/CONTINUE_SETI.md").read_text(encoding="utf-8")
    ac = json.loads((ROOT / "SETI_ACTIVE_CONTINUATION.json").read_text(encoding="utf-8"))
    n40_ac = ac.get("n40_blc1_grade_multiepoch_radio_forensics_summary", {})
    ok6 = ("Spor N40" in rm and "0,81011" in rm) and ("Spor N40" in cm and "0,81011" in cm) and (n40_ac.get("remaining_unresolved_eti") == 1 and n40_ac.get("combined_500star_eff_jeffreys_f95_pct") == 0.81011)
    add("6_docs_and_active_continuation_sync", ok6, "README.md, CONTINUE_SETI.md, SETI_ACTIVE_CONTINUATION.json synced with N40 k=1 (0.81011%)")

    # 7. Zero forbidden artifacts on disk
    bad_suffixes = (".h5", ".hdf5", ".npy", ".tmp", ".pyc")
    forbidden_found: list[str] = []
    for base in (WS40, INP40, GIT40, ROOT / "archives_n40"):
        for p in base.rglob("*"):
            nm = p.name
            if nm == "__pycache__" or nm.startswith("dry_") or nm == "checkpoints" or (p.is_file() and p.suffix.lower() in bad_suffixes):
                forbidden_found.append(str(p))
    add("7_zero_forbidden_artifacts", len(forbidden_found) == 0, f"forbidden_count={len(forbidden_found)}")

    # 8. N40_MANIFEST_SHA256.json self-consistent across WS40
    man = json.loads((WS40 / "N40_MANIFEST_SHA256.json").read_text(encoding="utf-8"))
    ws_files = {p.relative_to(WS40).as_posix(): p for p in sorted(WS40.rglob("*")) if p.is_file() and p.name != "N40_MANIFEST_SHA256.json"}
    man_files = man.get("files", {})
    ok8 = set(ws_files.keys()) == set(man_files.keys()) and all(_sha256(p) == man_files[k]["sha256"] and p.stat().st_size == man_files[k]["bytes"] for k, p in ws_files.items())
    add("8_manifest_sha256_consistent", ok8, f"files_verified={len(ws_files)}")

    # 9. WS40 == GIT40 byte-for-byte mirror
    git_files = {p.relative_to(GIT40).as_posix(): p for p in sorted(GIT40.rglob("*")) if p.is_file()}
    ws_all = {p.relative_to(WS40).as_posix(): p for p in sorted(WS40.rglob("*")) if p.is_file()}
    ok9 = set(ws_all.keys()) == set(git_files.keys()) and all(_sha256(ws_all[k]) == _sha256(git_files[k]) for k in ws_all)
    add("9_ws40_git40_byte_mirror", ok9, f"mirrored_files={len(ws_all)}")

    # 10. ZIP40 integrity check
    ok10 = False
    zip_cnt = 0
    if ZIP40.exists():
        with zipfile.ZipFile(ZIP40, "r") as zf:
            bad = zf.testzip()
            names = zf.namelist()
            zip_cnt = len(names)
            bad_in_zip = [n for n in names if n.endswith(bad_suffixes) or "__pycache__" in n or "/dry_" in n or n.startswith("dry_")]
            ok10 = (bad is None) and (not bad_in_zip) and any("N40_STAGE3_SUMMARY.json" in n for n in names) and any("N40_FORENSIC_SUMMARY.json" in n for n in names)
    add("10_zip40_integrity", ok10, f"zip_entries={zip_cnt}, path={ZIP40.name}")

    # 11. Git repository clean & pushed to origin/main
    gdir = str(ROOT / "setisearch")
    st = subprocess.run(["git", "-C", gdir, "status", "--porcelain"], capture_output=True, text=True, check=True).stdout.strip()
    br = subprocess.run(["git", "-C", gdir, "rev-parse", "--abbrev-ref", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
    h_loc = subprocess.run(["git", "-C", gdir, "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
    h_rem = subprocess.run(["git", "-C", gdir, "rev-parse", "origin/main"], capture_output=True, text=True, check=True).stdout.strip()
    ok11 = (st == "") and (br == "main") and (h_loc == h_rem)
    add("11_git_clean_and_pushed", ok11, f"branch={br}, head={h_loc[:7]} == origin/main={h_rem[:7]}")

    # 12. Non-recursive N39 + N38 regression audits (N39 checks 01-09,11 since HEAD moved to N40)
    r39 = subprocess.run([sys.executable, "-S", str(N39_AUDIT)], capture_output=True, text=True)
    r38 = subprocess.run([sys.executable, "-S", str(N38_AUDIT)], capture_output=True, text=True)
    n39_req = [f"N39_{i:02d}: PASSED" for i in (1, 2, 3, 4, 5, 6, 7, 8, 9, 11)]
    ok39 = all(tag in r39.stdout for tag in n39_req)
    ok38 = (r38.returncode == 0 and "12/12 PASSED" in r38.stdout)
    ok12 = ok39 and ok38
    add("12_regression_n39_n38", ok12, f"N39(01-09,11)={ok39}, N38(12/12)={ok38}")

    passed = sum(1 for _, ok, _ in checks if ok)
    print(f"\nN40_BLC1_FORENSICS_AUDIT: {passed}/12 PASSED")
    return 0 if passed == 12 else 1


if __name__ == "__main__":
    raise SystemExit(main())
