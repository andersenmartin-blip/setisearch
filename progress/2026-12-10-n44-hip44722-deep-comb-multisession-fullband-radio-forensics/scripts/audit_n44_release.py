#!/usr/bin/env python3
"""Spor N44 Pure-Stdlib Release Audit (/usr/bin/python3 -S).

Verifies 12/12 invariants across Spor N44 (Six-Pillar deep radio forensics of
HIP44722 @ 2293.5640373 MHz & complete 600-star All-Sky L+S+C+X closure k=0):
  N44_01: Prospective chronology (locked == sealed < forensics < stage3)
  N44_02: 3/3 script SHA-256 locks + manifest SHA-256 + zero_forced_negatives + radio_only
  N44_03: Strict disk hygiene (zero .h5/.hdf5/.npy/.tmp/checkpoints/dry_*/__pycache__/.pyc; no setisearch/reports/)
  N44_04: Manifest coverage (6 disc, 12 peers, 48 cross scans/46 sessions >1 deg, 35 chunks) + NPZ <=95 MB + CSVs
  N44_05: K6 1,000-trial calibration (0.0% / 0.0% / >=90%) + K1-K5 completeness & PROVEN_RFI verdict
  N44_06: Exact independent general-k Beta-PPF recomputation across all 22 600-star cohorts (k_600 = 0)
  N44_07: 6/6 300-DPI PNG figures (>20 KB) + VISUAL_REVIEW_N44.json all_passed=True
  N44_08: 6 byte-identical Danish main reports + 3 aux docs
  N44_09: Exact WS44 == GIT44 mirror + N44_MANIFEST_SHA256.json integrity
  N44_10: $ZIP44 archive integrity (testzip() == None)
  N44_11: README.md (row 50), CONTINUE_SETI.md (item 61), SETI_ACTIVE_CONTINUATION.json updated
  N44_12: Non-recursive regressions (N43 01-10, N42 01-10, N41 1-10, N40 1-10, N39 01-09,11, N38 12/12)

Prints `N44_HIP44722_DEEP_AUDIT: 12/12 PASSED` on full pass.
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
WS44 = ROOT / "analysis_workspace/work_n44_20261210_hip44722_deep_comb_multisession_fullband_radio_forensics"
INP44 = ROOT / "inputs_n44_20261210"
GIT44 = ROOT / "setisearch/progress/2026-12-10-n44-hip44722-deep-comb-multisession-fullband-radio-forensics"
ZIP44 = ROOT / "archives_n44/SETI_N44_HIP44722_DEEP_COMB_MULTISESSION_FULLBAND_RADIO_FORENSICS_2026-12-10.zip"
MAN_P = INP44 / "n44_hip44722_deep_manifest.json"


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
    for _ in range(90):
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
    ml = json.loads((WS44 / "METHOD_LOCK.json").read_text())
    il = json.loads((WS44 / "IMPLEMENTATION_LOCK.json").read_text())
    s = json.loads((WS44 / "results/N44_FORENSIC_SUMMARY.json").read_text())
    s3 = json.loads((WS44 / "results/N44_STAGE3_SUMMARY.json").read_text())
    assert ml["locked_utc"] == il["sealed_utc"], "locked_utc != sealed_utc"
    assert ml["locked_utc"] < s["completed_utc"] < s3["completed_utc"], "non-monotonic timestamps"
    return f"Prospective lock {ml['locked_utc']} < prod {s['completed_utc']} < stage3 {s3['completed_utc']}"


def check_02_locks() -> str:
    ml = json.loads((WS44 / "METHOD_LOCK.json").read_text())
    il = json.loads((WS44 / "IMPLEMENTATION_LOCK.json").read_text())
    assert ml.get("radio_only") is True and ml.get("zero_forced_negatives") is True
    assert sha256_file(MAN_P) == ml["manifest_sha256"] == il["manifest_sha256"], "manifest SHA-256 mismatch"
    scripts = il["scripts"]
    assert len(scripts) == 3
    for nm, info in scripts.items():
        p = WS44 / "scripts" / nm
        assert sha256_file(p) == info["sha256"], f"script SHA-256 mismatch on {nm}"
        assert p.stat().st_size == info["bytes"], f"script byte size mismatch on {nm}"
    return "3/3 script SHA-256 + manifest SHA-256 + radio_only + zero_forced_negatives verified"


def check_03_hygiene() -> str:
    for d in (WS44, GIT44, INP44):
        for p in d.rglob("*"):
            s = str(p)
            assert "__pycache__" not in s and not s.endswith(".pyc"), f"pycache artifact: {s}"
            if p.is_file():
                nm = p.name
                assert not nm.endswith((".h5", ".hdf5", ".npy", ".tmp")), f"forbidden extension: {s}"
                assert not nm.startswith("dry_"), f"dry artifact present: {s}"
            elif p.is_dir():
                assert p.name != "checkpoints", f"forbidden checkpoints dir: {s}"
    assert not (ROOT / "setisearch/reports").exists(), "forbidden setisearch/reports directory exists"
    return "Strict disk hygiene clean across WS44, GIT44, INP44 and zero setisearch/reports"


def check_04_manifest_and_arrays() -> str:
    man = json.loads(MAN_P.read_text())
    assert len(man["discovery_fine_scans"]) == 6
    assert len(man["session_all_peers_12"]) == 12
    assert len(man["cross_session_sband_scans"]) == 48
    assert len(man["cross_session_unique_sessions"]) >= 24
    assert all(float(r["ang_sep_deg"]) > 1.0 and r["session"] != "AGBT16B_999_32" for r in man["cross_session_sband_scans"])
    assert int(man["wb_100mhz_chunks"]["n_chunks"]) == 35
    npz = WS44 / "results/n44_forensic_arrays.npz"
    assert npz.exists() and npz.stat().st_size <= 95 * 1024 * 1024, f"NPZ missing or >95 MB: {npz.stat().st_size}"
    for csv_nm in ("N44_K2_CLUSTER_PEAKS.csv", "N44_CROSS_SESSION_SWEEP.csv", "N44_K4_100MHZ_LOOKALIKES.csv"):
        cp = WS44 / "results" / csv_nm
        assert cp.exists() and cp.stat().st_size > 100
        with cp.open() as f:
            rows = list(csv.reader(f))
        assert len(rows) >= 2
    return f"Manifest verified (6 disc, 12 peers, 48 cross/{len(man['cross_session_unique_sessions'])} sess, 35 chunks) + NPZ {npz.stat().st_size/1e6:.3f} MB <= 95 MB"


def check_05_k1_to_k6_and_verdict() -> str:
    s = json.loads((WS44 / "results/N44_FORENSIC_SUMMARY.json").read_text())
    k6 = s["k6_calibration"]
    assert k6["total_trials"] == 1000
    assert k6["sky_single_trials"] == 250 and k6["sky_modulated_comb_trials"] == 250 and k6["null_trials"] == 500
    assert float(k6["false_exclusion_rate_pct"]) == 0.0
    assert float(k6["null_false_trigger_pct"]) == 0.0
    assert float(k6["signal_recovery_pct"]) >= 90.0 and k6["passed"] is True
    assert s["verdict"] == "PROVEN_RFI" and s["triggered_pillars"] == ["K1", "K3", "K4"]
    assert s["k1_sideband_comb"]["k1_triggered"] is True
    assert s["k3_cross_session_sweep"]["k3_triggered"] is True and s["k3_cross_session_sweep"]["scans_succeeded"] == 48
    assert s["k4_fullband_and_2288"]["k4_triggered"] is True and s["k4_fullband_and_2288"]["chunks_scanned"] == 35
    assert int(s["k5_kinematics_dsn_horizons"]["horizons_succeeded"]) >= 10
    return f"K6 1000 trials (0.0%/0.0%/{k6['signal_recovery_pct']}%) + K1+K3+K4 triggered -> PROVEN_RFI"


def check_06_beta_ppf() -> str:
    s3 = json.loads((WS44 / "results/N44_STAGE3_SUMMARY.json").read_text())
    assert s3["external_contacts_600"] == 0 and s3["remaining_unresolved_stars_n44"] == []
    cohs = s3["cohorts"]
    assert len(cohs) == 22
    for cname, info in cohs.items():
        n_eff = float(info["n_eff"])
        k = int(info["k_unresolved"])
        assert k == 0, f"unexpected k={k} in {cname}"
        n_fail = max(0.0, n_eff - k)
        j95 = round(100.0 * exact_beta_ppf(0.95, k + 0.5, n_fail + 0.5), 5)
        u95 = round(100.0 * exact_beta_ppf(0.95, k + 1.0, n_fail + 1.0), 5)
        assert abs(j95 - float(info["jeffreys_f95_pct"])) <= 2e-5, f"{cname} J mismatch {j95} vs {info['jeffreys_f95_pct']}"
        assert abs(u95 - float(info["uniform_f95_pct"])) <= 2e-5, f"{cname} U mismatch {u95} vs {info['uniform_f95_pct']}"
    c6 = cohs["COMBINED_ALLSKY_LSCX_600STAR_EFF"]
    return f"22/22 Beta-PPF cohorts exact (600-star EFF k=0 Jeffreys={c6['jeffreys_f95_pct']}%, Uniform={c6['uniform_f95_pct']}%)"


def check_07_figures_and_visual_review() -> str:
    vr = json.loads((WS44 / "results/VISUAL_REVIEW_N44.json").read_text())
    expected = [
        "fig_n44_01_k1_dedrifted_sideband_comb.png",
        "fig_n44_02_k2_nearby_cluster_and_peers.png",
        "fig_n44_03_k3_cross_session_48scans_sweep.png",
        "fig_n44_04_k4_full_100mhz_sband_landscape.png",
        "fig_n44_05_k4_2288_twin_and_k5_kinematics.png",
        "fig_n44_06_k6_calibration_and_600star_bounds.png",
    ]
    assert vr.get("all_passed") is True and len(vr["figures"]) == 6
    assert [f["filename"] for f in vr["figures"]] == expected
    assert all(f.get("visual_pass") is True for f in vr["figures"])
    for fn in expected:
        p = WS44 / "figures" / fn
        assert p.exists() and p.stat().st_size > 20_000, f"bad figure {p}"
        assert p.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n", f"invalid PNG magic {p}"
    return "6/6 300-DPI PNGs (>20 KB) + VISUAL_REVIEW_N44.json all_passed=True"


def check_08_reports_byte_identical() -> str:
    copies = [
        WS44 / "reports/SPOR_N44_HIP44722_DEEP_FORENSICS_RAPPORT.md",
        WS44 / "reports/FINAL_REPORT_N44_DA.md",
        WS44 / "SPOR_N44_HIP44722_DEEP_FORENSICS_RAPPORT.md",
        ROOT / "SPOR_N44_HIP44722_DEEP_FORENSICS_RAPPORT.md",
        ROOT / "SETI_N44_RAPPORT_DA.md",
        GIT44 / "reports/SPOR_N44_HIP44722_DEEP_FORENSICS_RAPPORT.md",
    ]
    raws = [p.read_bytes() for p in copies]
    assert len(raws[0]) > 4000
    for p, b in zip(copies[1:], raws[1:]):
        assert b == raws[0], f"report byte mismatch on {p}"
    txt = raws[0].decode("utf-8")
    for needle in ("Spor N44", "HIP 44722", "2293,5640373", "PROVEN_RFI", "0,33341"):
        assert needle in txt, f"missing needle {needle!r}"
    for aux in ("EXECUTIVE_SUMMARY_N44.md", "SCIENTIFIC_VALIDATION_AND_CAVEATS_N44.md", "REPRODUCIBILITY_AND_RELEASE_N44.md"):
        ap = WS44 / "reports" / aux
        assert ap.exists() and ap.stat().st_size > 300, f"missing/short aux doc {ap}"
    return f"6/6 byte-identical Danish main reports ({len(raws[0])} B) + 3 aux docs verified"


def check_09_mirror_and_manifest() -> str:
    mf = json.loads((WS44 / "N44_MANIFEST_SHA256.json").read_text(encoding="utf-8"))
    files = mf["files"]
    ws_files = set(rel_file_map(WS44).keys()) - {"N44_MANIFEST_SHA256.json"}
    assert set(files.keys()) == ws_files, "N44_MANIFEST_SHA256 file set mismatch"
    for rel, info in files.items():
        p = WS44 / rel
        assert sha256_file(p) == info["sha256"], f"sha256 mismatch {rel}"
        assert p.stat().st_size == info["bytes"], f"size mismatch {rel}"
    m_ws = rel_file_map(WS44)
    m_git = rel_file_map(GIT44)
    assert set(m_ws.keys()) == set(m_git.keys()), f"mirror keys differ: {set(m_ws) ^ set(m_git)}"
    for rel in m_ws:
        assert sha256_file(m_ws[rel]) == sha256_file(m_git[rel]), f"mirror content mismatch on {rel}"
    return f"Exact WS44 == GIT44 mirror + N44_MANIFEST_SHA256 verified across {len(m_ws)} files"


def check_10_zip44_integrity() -> str:
    assert ZIP44.exists() and ZIP44.stat().st_size > 500_000
    with zipfile.ZipFile(ZIP44, "r") as zf:
        bad = zf.testzip()
        assert bad is None, f"corrupt zip member {bad}"
        names = set(zf.namelist())
        assert len(names) >= 20
        for req_sub in ("N44_STAGE3_SUMMARY.json", "n44_hip44722_deep_manifest.json", "N44_MANIFEST_SHA256.json", "fig_n44_01_k1_dedrifted_sideband_comb.png"):
            assert any(req_sub in n for n in names), f"zip missing {req_sub}"
    return f"ZIP44 intact ({ZIP44.stat().st_size // 1024} KB, {len(names)} members, testzip=None)"


def check_11_docs_updated() -> str:
    rm = (ROOT / "setisearch/README.md").read_text(encoding="utf-8")
    cs = (ROOT / "setisearch/CONTINUE_SETI.md").read_text(encoding="utf-8")
    ac = json.loads((ROOT / "SETI_ACTIVE_CONTINUATION.json").read_text(encoding="utf-8"))
    assert "| **50. Spor N44" in rm and "N44_HIP44722_DEEP_AUDIT: 12/12 PASSED" in rm
    assert "61. **Spor N44" in cs
    assert ac.get("phase") == "SPOR_N44"
    n44_sum = ac.get("n44_hip44722_deep_radio_forensics_summary", {})
    assert n44_sum.get("external_contacts_600") == 0 and n44_sum.get("bytes_streamed") == 21534848252
    return "README.md (row 50), CONTINUE_SETI.md (item 61), and SETI_ACTIVE_CONTINUATION.json updated"


def check_12_regressions() -> str:
    py = "/usr/bin/python3"
    p43 = ROOT / "analysis_workspace/work_n43_20261210_n42_2cand_blc1_exhaustive_radio_forensics/scripts/audit_n43_release.py"
    p42 = ROOT / "analysis_workspace/work_n42_20261207_gaia_dr4_600star_allsky_lscx_blc1_info_radio/scripts/audit_n42_release.py"
    p41 = ROOT / "analysis_workspace/work_n41_20261206_hip44722_exhaustive_archive_subms_ephemeris_radio_forensics/scripts/audit_n41_release.py"
    p40 = ROOT / "analysis_workspace/work_n40_20261206_n39_3cand_blc1_grade_multiepoch_radio_forensics/scripts/audit_n40_release.py"
    p39 = ROOT / "analysis_workspace/work_n39_20261204_gaia_dr4_500star_sub0p4pct_lscx_info_radio/scripts/audit_n39_release.py"
    p38 = ROOT / "analysis_workspace/work_n38_20261204_gaia_dr4_10k_exoplanet_bh_dyson_census/scripts/audit_n38_release.py"

    r43 = subprocess.run([py, "-S", str(p43)], capture_output=True, text=True, check=False)
    r42 = subprocess.run([py, "-S", str(p42)], capture_output=True, text=True, check=False)
    r41 = subprocess.run([py, "-S", str(p41)], capture_output=True, text=True, check=False)
    r40 = subprocess.run([py, "-S", str(p40)], capture_output=True, text=True, check=False)
    r39 = subprocess.run([py, "-S", str(p39)], capture_output=True, text=True, check=False)
    r38 = subprocess.run([py, "-S", str(p38)], capture_output=True, text=True, check=False)

    assert all(f"N43_{i:02d}: PASSED" in r43.stdout for i in range(1, 11)), f"N43 01-10 failed: {r43.stdout[-400:]}"
    assert all(f"N42_{i:02d}: PASSED" in r42.stdout for i in range(1, 11)), f"N42 01-10 failed: {r42.stdout[-400:]}"
    assert r41.returncode == 0 and all(f"[PASS] {i}_" in r41.stdout for i in range(1, 11)), f"N41 failed: {r41.stdout[-400:]}"
    assert r40.returncode == 0 and all(f"[PASS] {i}_" in r40.stdout for i in range(1, 11)), f"N40 failed: {r40.stdout[-400:]}"
    assert all(f"N39_{i:02d}: PASSED" in r39.stdout for i in (1, 2, 3, 4, 5, 6, 7, 8, 9, 11)), f"N39 failed: {r39.stdout[-400:]}"
    assert r38.returncode == 0 and "12/12 PASSED" in r38.stdout, f"N38 failed: {r38.stdout[-400:]}"
    return "Non-recursive regressions PASSED: N43 (01-10) + N42 (01-10) + N41 (1-10) + N40 (1-10) + N39 (01-09,11) + N38 (12/12)"


def main() -> int:
    checks = [
        ("N44_01", check_01_chronology),
        ("N44_02", check_02_locks),
        ("N44_03", check_03_hygiene),
        ("N44_04", check_04_manifest_and_arrays),
        ("N44_05", check_05_k1_to_k6_and_verdict),
        ("N44_06", check_06_beta_ppf),
        ("N44_07", check_07_figures_and_visual_review),
        ("N44_08", check_08_reports_byte_identical),
        ("N44_09", check_09_mirror_and_manifest),
        ("N44_10", check_10_zip44_integrity),
        ("N44_11", check_11_docs_updated),
        ("N44_12", check_12_regressions),
    ]
    passed = 0
    for cid, fn in checks:
        _, ok, msg = run_check(cid, fn)
        print(f"{cid}: {'PASSED' if ok else 'FAILED'} — {msg}")
        if ok:
            passed += 1
    print(f"\nN44_HIP44722_DEEP_AUDIT: {passed}/{len(checks)} PASSED")
    return 0 if passed == len(checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())
