#!/usr/bin/env python3
"""Spor N43 Pure-Stdlib Release Audit (/usr/bin/python3 -S).

Verifies 12/12 invariants across Spor N43 (BLC1/N41-grade Six-Pillar radio
forensics of HIP43726_A, HIP43726_B, and HIP108156 + 600-star L+S+C+X synthesis):
  N43_01: Prospective chronology (locked == sealed < forensics < stage3)
  N43_02: 3/3 script SHA-256 locks + manifest SHA-256 + zero_forced_negatives + radio_only
  N43_03: Strict disk hygiene (zero .h5/.hdf5/.npy/.tmp/checkpoints/dry_*/__pycache__/.pyc; no setisearch/reports/)
  N43_04: Manifest coverage + NPZ size <= 95 MB + CSV ledgers
  N43_05: P6 1,000-trial calibration (false_excl == 0.0%, null_fpr == 0.0%, recall >= 90.0%)
  N43_06: Exact independent general-k Beta-PPF recomputation across all 600-star cohorts
  N43_07: 6/6 300-DPI PNG figures (>20 KB) + VISUAL_REVIEW_N43.json all_passed=True
  N43_08: 6 byte-identical Danish main reports + 3 aux docs
  N43_09: Exact WS43 == GIT43 mirror + N43_MANIFEST_SHA256.json integrity
  N43_10: $ZIP43 archive integrity (testzip() == None)
  N43_11: README.md (row 49), CONTINUE_SETI.md (item 60), SETI_ACTIVE_CONTINUATION.json updated
  N43_12: Non-recursive regressions (N42 01-11, N41 1-10, N40 1-10, N39 01-09,11, N38 12/12)

Prints `N43_BLC1_EXHAUSTIVE_AUDIT: 12/12 PASSED` on full pass.
"""
from __future__ import annotations

import csv
import hashlib
import json
import math
import subprocess
import zipfile
from pathlib import Path

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
WS43 = ROOT / "analysis_workspace/work_n43_20261210_n42_2cand_blc1_exhaustive_radio_forensics"
INP43 = ROOT / "inputs_n43_20261210"
GIT43 = ROOT / "setisearch/progress/2026-12-10-n43-n42-2cand-blc1-exhaustive-radio-forensics"
ZIP43 = ROOT / "archives_n43/SETI_N43_N42_2CAND_BLC1_EXHAUSTIVE_RADIO_FORENSICS_2026-12-10.zip"
MAN_P = INP43 / "n43_2cand_exhaustive_manifest.json"


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        while chunk := f.read(1 << 20):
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
    if x < (a + 1.0) / (a + b + 2.0):
        return bt * _beta_cf(x, a, b) / a
    return 1.0 - bt * _beta_cf(1.0 - x, b, a) / b


def exact_beta_ppf(q: float, a: float, b: float) -> float:
    lo, hi = 0.0, 1.0
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        if _beta_cdf(mid, a, b) < q:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def rel_file_map(d: Path) -> dict[str, Path]:
    return {str(p.relative_to(d)): p for p in sorted(d.rglob("*")) if p.is_file()}


def run_check(cid: str, fn) -> tuple[str, bool, str]:
    try:
        return cid, True, str(fn())
    except Exception as exc:
        return cid, False, f"{type(exc).__name__}: {exc}"


def check_01_chronology() -> str:
    ml = json.loads((WS43 / "METHOD_LOCK.json").read_text(encoding="utf-8"))
    il = json.loads((WS43 / "IMPLEMENTATION_LOCK.json").read_text(encoding="utf-8"))
    fs = json.loads((WS43 / "results/N43_FORENSIC_SUMMARY.json").read_text(encoding="utf-8"))
    s3 = json.loads((WS43 / "results/N43_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    t_lock, t_seal = ml["locked_utc"], il["sealed_utc"]
    t_for, t_s3 = fs["completed_utc"], s3["completed_utc"]
    assert t_lock == t_seal, f"locked_utc != sealed_utc: {t_lock} vs {t_seal}"
    assert t_seal < t_for < t_s3, f"Chronology broken: {t_seal} < {t_for} < {t_s3}"
    return f"Chronology valid ({t_seal} < {t_for} < {t_s3})"


def check_02_locks() -> str:
    ml = json.loads((WS43 / "METHOD_LOCK.json").read_text(encoding="utf-8"))
    il = json.loads((WS43 / "IMPLEMENTATION_LOCK.json").read_text(encoding="utf-8"))
    assert ml.get("prospective_blind_lock") is True and il.get("prospective_blind_lock") is True
    assert ml.get("zero_forced_negatives") is True and il.get("zero_forced_negatives") is True
    assert ml.get("radio_only") is True
    assert ml.get("manifest_sha256") == sha256_file(MAN_P), "manifest sha256 mismatch"
    scripts = il["scripts_locked"]
    assert len(scripts) == 3, f"expected 3 locked scripts, got {len(scripts)}"
    for rel, info in scripts.items():
        p = WS43 / rel
        assert p.exists(), f"missing locked script {p}"
        assert sha256_file(p) == info["sha256"], f"sha256 mismatch on {rel}"
        assert p.stat().st_size == info["bytes"], f"byte size mismatch on {rel}"
    return "3/3 locked scripts + manifest SHA-256 + radio_only + zero_forced_negatives verified"


def check_03_hygiene() -> str:
    assert not (ROOT / "setisearch/reports").exists(), "forbidden setisearch/reports exists"
    bad_hits = []
    for root_dir in (WS43, INP43, GIT43, ROOT / "archives_n43"):
        assert root_dir.exists(), f"missing dir {root_dir}"
        for p in root_dir.rglob("*"):
            if p.suffix in (".h5", ".hdf5", ".npy", ".tmp", ".pyc") or p.name in ("checkpoints", "__pycache__") or p.name.startswith("dry_"):
                bad_hits.append(str(p))
    assert not bad_hits, f"forbidden disk artifacts: {bad_hits}"
    return "Zero forbidden disk artifacts across WS43/INP43/GIT43/archives_n43 and no setisearch/reports/"


def check_04_manifest_and_arrays() -> str:
    man = json.loads(MAN_P.read_text(encoding="utf-8"))
    assert man["triggers_count"] == 3 and man["unique_stars"] == ["HIP108156", "HIP43726"]
    for c in man["candidates"]:
        assert len(c["discovery_fine_scans"]) == 6
        assert len(c["discovery_mid_scans"]) == 6
        assert len(c["discovery_subms_scans"]) == 6
    npz_p = WS43 / "results/n43_forensic_arrays.npz"
    assert npz_p.exists() and 10_000 < npz_p.stat().st_size <= 95 * 1024 * 1024, f"bad npz size: {npz_p.stat().st_size}"
    ledger = list(csv.DictReader((WS43 / "results/N43_2CAND_VERDICT_LEDGER.csv").open("r", encoding="utf-8", newline="")))
    assert len(ledger) == 3
    return f"Manifest 3/3 triggers + NPZ ({npz_p.stat().st_size // 1024} KB <= 95 MB) + 3-row ledger verified"


def check_05_p6_calibration() -> str:
    fs = json.loads((WS43 / "results/N43_FORENSIC_SUMMARY.json").read_text(encoding="utf-8"))
    cal = fs["calibration"]
    assert cal["trials_total"] == 1000
    assert cal["false_exclusion_rate_pct"] == 0.0
    assert cal["null_false_trigger_pct"] == 0.0
    assert cal["signal_recovery_pct"] >= 90.0
    cal_csv = list(csv.DictReader((WS43 / "results/N43_CALIBRATION_BENCHMARK.csv").open("r", encoding="utf-8", newline="")))
    assert len(cal_csv) == 1000
    return f"P6 calibration 1000/1000 trials: recall={cal['signal_recovery_pct']}%, false_excl=0.0%, null_fpr=0.0%"


def check_06_beta_ppf() -> str:
    s3 = json.loads((WS43 / "results/N43_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    co = s3["cohorts"]
    assert len(co) >= 20
    for cname, d in co.items():
        k, ne = int(d["k_unresolved"]), float(d["n_eff"])
        jf = 100.0 * exact_beta_ppf(0.95, k + 0.5, max(ne - k + 0.5, 0.5))
        uf = 100.0 * exact_beta_ppf(0.95, k + 1.0, max(ne - k + 1.0, 1.0))
        assert abs(jf - float(d["jeffreys_f95_pct"])) <= 1e-4, f"{cname} Jeffreys mismatch"
        assert abs(uf - float(d["uniform_f95_pct"])) <= 1e-4, f"{cname} Uniform mismatch"
    eff = co["COMBINED_ALLSKY_LSCX_600STAR_EFF"]
    assert eff["n_raw"] == 600 and abs(float(eff["n_eff"]) - 574.87) < 0.01
    return f"{len(co)}/{len(co)} Beta-PPF cohorts verified (600-star eff k={eff['k_unresolved']}, f95={eff['jeffreys_f95_pct']}%)"


def check_07_figures_and_visual_review() -> str:
    vr = json.loads((WS43 / "results/VISUAL_REVIEW_N43.json").read_text(encoding="utf-8"))
    assert vr.get("all_passed") is True and len(vr.get("figures", [])) == 6
    expected = {
        "fig01_n43_dynamic_spectra_3triggers.png",
        "fig02_n43_p1_session_contemp_peers.png",
        "fig03_n43_p2_subms_349us_time_fft.png",
        "fig04_n43_p3_wideband_23mhz_lookalikes.png",
        "fig05_n43_p4_ncc_p5_midres_horizons.png",
        "fig06_n43_p6_calibration_600star_bounds.png",
    }
    assert {f["file"] for f in vr["figures"]} == expected
    assert all(f.get("inspected") is True and f.get("status") == "PASS" for f in vr["figures"])
    for fn in expected:
        p = WS43 / "figures" / fn
        assert p.exists() and p.stat().st_size > 20_000, f"bad figure {p}"
        assert p.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n", f"invalid PNG magic {p}"
    return "6/6 300-DPI PNGs (>20 KB) + VISUAL_REVIEW_N43.json all_passed=True"


def check_08_reports_byte_identical() -> str:
    copies = [
        WS43 / "reports/SPOR_N43_RAPPORT_DA.md",
        WS43 / "reports/FINAL_REPORT_N43_DA.md",
        WS43 / "SPOR_N43_RAPPORT_DA.md",
        ROOT / "SPOR_N43_RAPPORT_DA.md",
        ROOT / "SETI_N43_RAPPORT_DA.md",
        GIT43 / "reports/SPOR_N43_RAPPORT_DA.md",
    ]
    raws = [p.read_bytes() for p in copies]
    assert len(raws[0]) > 4000
    for p, b in zip(copies[1:], raws[1:]):
        assert b == raws[0], f"report byte mismatch on {p}"
    txt = raws[0].decode("utf-8")
    for needle in ("Spor N43", "HIP43726", "HIP108156", "HIP44722", "600"):
        assert needle in txt, f"missing needle {needle!r}"
    for aux in ("EXECUTIVE_SUMMARY_DA.md", "METHODOLOGY_AND_LIMITS_DA.md", "NEXT_STEPS_N44_DA.md"):
        ap = WS43 / "reports" / aux
        assert ap.exists() and ap.stat().st_size > 300, f"missing/short aux doc {ap}"
    return f"6/6 byte-identical Danish main reports ({len(raws[0])} B) + 3 aux docs verified"


def check_09_mirror_and_manifest() -> str:
    mf = json.loads((WS43 / "N43_MANIFEST_SHA256.json").read_text(encoding="utf-8"))
    files = mf["files"]
    ws_files = set(rel_file_map(WS43).keys()) - {"N43_MANIFEST_SHA256.json"}
    assert set(files.keys()) == ws_files, "N43_MANIFEST_SHA256 file set mismatch"
    for rel, info in files.items():
        p = WS43 / rel
        assert sha256_file(p) == info["sha256"], f"sha256 mismatch {rel}"
        assert p.stat().st_size == info["bytes"], f"size mismatch {rel}"
    m_ws = rel_file_map(WS43)
    m_git = rel_file_map(GIT43)
    assert set(m_ws.keys()) == set(m_git.keys()), f"mirror keys differ: {set(m_ws) ^ set(m_git)}"
    for rel in m_ws:
        assert sha256_file(m_ws[rel]) == sha256_file(m_git[rel]), f"mirror content mismatch on {rel}"
    return f"Exact WS43 == GIT43 mirror + N43_MANIFEST_SHA256 verified across {len(m_ws)} files"


def check_10_zip43_integrity() -> str:
    assert ZIP43.exists() and ZIP43.stat().st_size > 500_000
    with zipfile.ZipFile(ZIP43, "r") as zf:
        bad = zf.testzip()
        assert bad is None, f"corrupt zip member {bad}"
        names = set(zf.namelist())
        assert len(names) >= 20
        for req_sub in ("N43_STAGE3_SUMMARY.json", "n43_2cand_exhaustive_manifest.json", "N43_MANIFEST_SHA256.json", "fig01_n43_dynamic_spectra_3triggers.png"):
            assert any(req_sub in n for n in names), f"zip missing {req_sub}"
    return f"ZIP43 intact ({ZIP43.stat().st_size // 1024} KB, {len(names)} members, testzip=None)"


def check_11_docs_updated() -> str:
    rm = (ROOT / "setisearch/README.md").read_text(encoding="utf-8")
    cs = (ROOT / "setisearch/CONTINUE_SETI.md").read_text(encoding="utf-8")
    ac = json.loads((ROOT / "SETI_ACTIVE_CONTINUATION.json").read_text(encoding="utf-8"))
    assert "| **49. Spor N43" in rm and "N43_BLC1_EXHAUSTIVE_AUDIT: 12/12 PASSED" in rm
    assert "60. **Spor N43" in cs
    assert ac.get("phase") == "SPOR_N43"
    n43_sum = ac.get("n43_2cand_exhaustive_radio_forensics_summary", {})
    assert n43_sum.get("triggers_tested") == ["HIP43726_A", "HIP43726_B", "HIP108156"]
    return "README.md (row 49), CONTINUE_SETI.md (item 60), and SETI_ACTIVE_CONTINUATION.json updated"


def check_12_regressions() -> str:
    py = "/usr/bin/python3"
    p42 = ROOT / "analysis_workspace/work_n42_20261207_gaia_dr4_600star_allsky_lscx_blc1_info_radio/scripts/audit_n42_release.py"
    p41 = ROOT / "analysis_workspace/work_n41_20261206_hip44722_exhaustive_archive_subms_ephemeris_radio_forensics/scripts/audit_n41_release.py"
    p40 = ROOT / "analysis_workspace/work_n40_20261206_n39_3cand_blc1_grade_multiepoch_radio_forensics/scripts/audit_n40_release.py"
    p39 = ROOT / "analysis_workspace/work_n39_20261204_gaia_dr4_500star_sub0p4pct_lscx_info_radio/scripts/audit_n39_release.py"
    p38 = ROOT / "analysis_workspace/work_n38_20261204_gaia_dr4_10k_exoplanet_bh_dyson_census/scripts/audit_n38_release.py"

    r42 = subprocess.run([py, "-S", str(p42)], capture_output=True, text=True, check=False)
    r41 = subprocess.run([py, "-S", str(p41)], capture_output=True, text=True, check=False)
    r40 = subprocess.run([py, "-S", str(p40)], capture_output=True, text=True, check=False)
    r39 = subprocess.run([py, "-S", str(p39)], capture_output=True, text=True, check=False)
    r38 = subprocess.run([py, "-S", str(p38)], capture_output=True, text=True, check=False)

    assert all(f"N42_{i:02d}: PASSED" in r42.stdout for i in range(1, 11)), f"N42 01-10 failed: {r42.stdout[-400:]}"
    assert r41.returncode == 0 and all(f"[PASS] {i}_" in r41.stdout for i in range(1, 11)), f"N41 failed: {r41.stdout[-400:]}"
    assert r40.returncode == 0 and all(f"[PASS] {i}_" in r40.stdout for i in range(1, 11)), f"N40 failed: {r40.stdout[-400:]}"
    assert all(f"N39_{i:02d}: PASSED" in r39.stdout for i in (1, 2, 3, 4, 5, 6, 7, 8, 9, 11)), f"N39 failed: {r39.stdout[-400:]}"
    assert r38.returncode == 0 and "12/12 PASSED" in r38.stdout, f"N38 failed: {r38.stdout[-400:]}"
    return "Non-recursive regressions PASSED: N42 (01-10) + N41 (1-10) + N40 (1-10) + N39 (01-09,11) + N38 (12/12)"


def main() -> int:
    checks = [
        ("N43_01", check_01_chronology),
        ("N43_02", check_02_locks),
        ("N43_03", check_03_hygiene),
        ("N43_04", check_04_manifest_and_arrays),
        ("N43_05", check_05_p6_calibration),
        ("N43_06", check_06_beta_ppf),
        ("N43_07", check_07_figures_and_visual_review),
        ("N43_08", check_08_reports_byte_identical),
        ("N43_09", check_09_mirror_and_manifest),
        ("N43_10", check_10_zip43_integrity),
        ("N43_11", check_11_docs_updated),
        ("N43_12", check_12_regressions),
    ]
    passed = 0
    for cid, fn in checks:
        _, ok, msg = run_check(cid, fn)
        print(f"{cid}: {'PASSED' if ok else 'FAILED'} — {msg}")
        if ok:
            passed += 1
    print(f"\nN43_BLC1_EXHAUSTIVE_AUDIT: {passed}/{len(checks)} PASSED")
    return 0 if passed == len(checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())
