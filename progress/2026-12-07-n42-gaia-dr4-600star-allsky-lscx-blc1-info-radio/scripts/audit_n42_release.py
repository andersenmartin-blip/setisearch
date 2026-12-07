#!/usr/bin/env python3
"""Spor N42 Pure-Stdlib Release Audit (/usr/bin/python3 -S).

Verifies 12/12 invariants across Spor N42 (600-star all-sky L+S+C+X radio SETI),
including prospective chronology, 3/3 script SHA-256 locks, zero forbidden artifacts,
independent Beta-PPF recomputation, Stage 3B BLC1 vetting + 16/16 tails, 6 figures +
VISUAL_REVIEW_N42, 5-copy byte-identical Danish main reports + 3 aux docs,
exact WS42 == GIT42 mirror, $ZIP42 integrity, N42_MANIFEST_SHA256.json,
README/CONTINUE_SETI/SETI_ACTIVE_CONTINUATION updates, and non-recursive regressions
(N41, N40, N39, N38).

Prints `N42_600STAR_LSCX_AUDIT: 12/12 PASSED` on full pass.
"""
from __future__ import annotations

import csv
import hashlib
import json
import math
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
WS42 = ROOT / "analysis_workspace/work_n42_20261207_gaia_dr4_600star_allsky_lscx_blc1_info_radio"
INP42 = ROOT / "inputs_n42_20261207"
GIT42 = ROOT / "setisearch/progress/2026-12-07-n42-gaia-dr4-600star-allsky-lscx-blc1-info-radio"
ZIP42 = ROOT / "archives_n42/SETI_N42_600STAR_ALLSKY_LSCX_RADIO_2026-12-07.zip"
MAN_P = INP42 / "n42_dr4_100star_fine_manifest.json"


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
        d = 1.0 + aa * d
        c = 1.0 + aa / c
        d = 1.0 / (d if abs(d) > 1e-30 else 1e-30)
        h *= d * (c if abs(c) > 1e-30 else 1e-30)
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        c = 1.0 + aa / c
        d = 1.0 / (d if abs(d) > 1e-30 else 1e-30)
        dl = d * (c if abs(c) > 1e-30 else 1e-30)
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
    ml = json.loads((WS42 / "METHOD_LOCK.json").read_text(encoding="utf-8"))
    il = json.loads((WS42 / "IMPLEMENTATION_LOCK.json").read_text(encoding="utf-8"))
    s2 = json.loads((WS42 / "results/N42_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
    s3 = json.loads((WS42 / "results/N42_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    t_lock = ml["locked_utc"]
    t_seal = il["sealed_utc"]
    t_s2 = s2["completed_utc"]
    t_hotfix = il["stage3_network_hotfix_sealed_utc"]
    t_s3 = s3["completed_utc"]
    assert t_lock == t_seal, f"locked_utc != sealed_utc: {t_lock} vs {t_seal}"
    assert t_seal < t_s2 < t_hotfix < t_s3, f"Chronology broken: {t_seal} < {t_s2} < {t_hotfix} < {t_s3}"
    assert il.get("stage3_hotfix_scope") == "network_retry_ram_cache_and_identical_order_shortcircuit_zero_threshold_changes"
    return f"Chronology valid ({t_seal} -> {t_s2} -> {t_hotfix} -> {t_s3})"


def check_02_locks() -> str:
    ml = json.loads((WS42 / "METHOD_LOCK.json").read_text(encoding="utf-8"))
    il = json.loads((WS42 / "IMPLEMENTATION_LOCK.json").read_text(encoding="utf-8"))
    assert ml.get("zero_forced_negatives") is True and il.get("zero_forced_negatives") is True
    assert ml.get("radio_only") is True
    assert ml.get("manifest_sha256") == sha256_file(MAN_P), "manifest sha256 mismatch"
    files = il["files"]
    assert len(files) == 3
    for rel, info in files.items():
        p = WS42 / rel
        assert p.exists(), f"missing {p}"
        assert sha256_file(p) == info["sha256"], f"sha256 mismatch on {rel}"
        assert p.stat().st_size == info["bytes"], f"byte size mismatch on {rel}"
    return "3/3 locked scripts + manifest SHA-256 verified"


def check_03_hygiene() -> str:
    assert not (ROOT / "setisearch/reports").exists(), "forbidden setisearch/reports exists"
    bad_hits = []
    for root_dir in (WS42, INP42, GIT42, ROOT / "archives_n42"):
        assert root_dir.exists(), f"missing dir {root_dir}"
        for p in root_dir.rglob("*"):
            if p.suffix in (".h5", ".hdf5", ".npy", ".tmp", ".pyc") or p.name in ("checkpoints", "__pycache__") or p.name.startswith("dry_"):
                bad_hits.append(str(p))
    assert not bad_hits, f"forbidden disk artifacts: {bad_hits}"
    return "Zero forbidden disk artifacts across WS42/INP42/GIT42/archives_n42 and no setisearch/reports/"


def check_04_math_and_beta() -> str:
    man = json.loads(MAN_P.read_text(encoding="utf-8"))
    s2 = json.loads((WS42 / "results/N42_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
    s3 = json.loads((WS42 / "results/N42_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    assert man["stars_count"] == 100 and man["scans_count"] == 600 and man["blocks_total"] == 12800
    assert man["min_beam_separation_arcsec"] >= 300.0 and man["min_sep_from_prior_500_arcsec"] >= 300.0
    assert s2["stars_analyzed"] == 100 and s2["scans_analyzed"] == 600 and s2["blocks_clean_total"] == 12800
    bm = s2["benchmark"]
    assert bm["total_trials"] == 2000 and bm["mean_4ch_recall_pct"] >= 90.0
    assert bm["null_noise_fpr_pct"] == 0.0 and bm["classical_1bin_completeness_pct"] == 0.0

    co = s3["cohorts"]
    for cname in (
        "COMBINED_ALLSKY_LSCX_600STAR_EFF",
        "COMBINED_ALLSKY_LSCX_600STAR_RAW",
        "COMBINED_NORTH_GBT_500STAR_EFF",
        "COMBINED_SOUTH_PARKES_100STAR_EFF",
        "COMBINED_ALLSKY_EXO_FINE_EFF",
        "COMBINED_ALLSKY_72896BLOCKS_EFF",
    ):
        d = co[cname]
        k, ne = int(d["k_unresolved"]), float(d["n_eff"])
        jf = 100.0 * exact_beta_ppf(0.95, k + 0.5, max(ne - k + 0.5, 0.5))
        uf = 100.0 * exact_beta_ppf(0.95, k + 1.0, max(ne - k + 1.0, 1.0))
        assert abs(jf - float(d["jeffreys_f95_pct"])) <= 1e-4, f"{cname} Jeffreys mismatch"
        assert abs(uf - float(d["uniform_f95_pct"])) <= 1e-4, f"{cname} Uniform mismatch"

    assert co["COMBINED_ALLSKY_LSCX_600STAR_EFF"]["n_raw"] == 600
    assert co["COMBINED_ALLSKY_LSCX_600STAR_EFF"]["k_unresolved"] == 3
    assert co["COMBINED_SOUTH_PARKES_100STAR_EFF"]["k_unresolved"] == 0
    return f"100/600/12800 + 2,000 trials (recall={bm['mean_4ch_recall_pct']}%, FPR=0.0%) + 6/6 Beta-PPF verified"


def check_05_stage3b_and_tails() -> str:
    s3 = json.loads((WS42 / "results/N42_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    s3b = json.loads((WS42 / "results/N42_STAGE3B_RAW_FORENSICS.json").read_text(encoding="utf-8"))
    vet = list(csv.DictReader((WS42 / "results/N42_STAGE3_FORENSIC_VETTING.csv").open("r", encoding="utf-8", newline="")))
    tails = list(csv.DictReader((WS42 / "results/N42_SUBGATE_TAIL_AUDIT.csv").open("r", encoding="utf-8", newline="")))
    assert s3["zero_forced_negatives"] is True and s3["stage3b_raw_forensics_applied"] is True
    assert len(vet) == 35 and s3b["raw_hdf5_cases_streamed"] == 35
    unres = [v for v in vet if int(v["unresolved_eti"]) > 0]
    assert len(unres) == 3
    assert sorted({v["star"] for v in unres}) == ["HIP108156", "HIP43726"]
    assert s3["combined_unresolved_stars_600"] == ["HIP44722", "HIP108156", "HIP43726"]
    assert len(tails) == 16 and len({t["channel"] for t in tails}) == 4
    return "35/35 Stage 3B BLC1 triggers vetted -> 32 RFI, 3 unresolved (2 stars) + 16/16 tails"


def check_06_figures_and_visual_review() -> str:
    vr = json.loads((WS42 / "results/VISUAL_REVIEW_N42.json").read_text(encoding="utf-8"))
    assert vr.get("all_passed") is True and len(vr.get("figures", [])) == 6
    expected = {
        "fig_n42_01_allsky_600star_footprint.png",
        "fig_n42_02_injection_benchmark_4ch.png",
        "fig_n42_03_stage3b_blc1_vetting_matrix.png",
        "fig_n42_04_subgate_tail_distribution.png",
        "fig_n42_05_prevalence_trajectory_600star.png",
        "fig_n42_06_hemispheric_and_band_progress.png",
    }
    assert {f["file"] for f in vr["figures"]} == expected
    assert all(f.get("inspected") is True and f.get("status") == "PASS" for f in vr["figures"])
    for fn in expected:
        p = WS42 / "figures" / fn
        assert p.exists() and p.stat().st_size > 20_000, f"bad figure {p}"
        assert p.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n", f"invalid PNG magic {p}"
    return "6/6 300-DPI PNGs (>20 KB) + VISUAL_REVIEW_N42 all_passed=True"


def check_07_reports_byte_identical() -> str:
    copies = [
        WS42 / "reports/N42_600STAR_ALLSKY_LSCX_RADIO_REPORT.md",
        WS42 / "N42_600STAR_ALLSKY_LSCX_RADIO_REPORT.md",
        ROOT / "SETI_N42_600STAR_ALLSKY_LSCX_RADIO_REPORT_2026-12-07.md",
        GIT42 / "reports/N42_600STAR_ALLSKY_LSCX_RADIO_REPORT.md",
        GIT42 / "N42_600STAR_ALLSKY_LSCX_RADIO_REPORT.md",
        ROOT / "setisearch/docs/N42_600STAR_ALLSKY_LSCX_RADIO_REPORT.md",
    ]
    raws = [p.read_bytes() for p in copies]
    assert len(raws[0]) > 4000
    for p, b in zip(copies[1:], raws[1:]):
        assert b == raws[0], f"report byte mismatch on {p}"
    txt = raws[0].decode("utf-8")
    for needle in ("Spor N42", "600", "72.896", "1,21869", "HIP44722", "HIP43726", "HIP108156"):
        assert needle in txt, f"missing needle {needle!r} in report"
    for aux in ("N42_TARGET_MANIFEST_SUMMARY.md", "N42_METHOD_AND_LOCK.md", "N42_STAGE3B_FORENSICS_NOTE.md"):
        assert (WS42 / "reports" / aux).exists() and (WS42 / "reports" / aux).stat().st_size > 300
    return f"{len(copies)} byte-identical main reports ({len(raws[0])} B) + 3 aux docs verified"


def check_08_exact_mirror() -> str:
    m_ws = rel_file_map(WS42)
    m_git = rel_file_map(GIT42)
    assert set(m_ws.keys()) == set(m_git.keys()), f"mirror keys differ: diff={set(m_ws)^set(m_git)}"
    for rel in m_ws:
        assert sha256_file(m_ws[rel]) == sha256_file(m_git[rel]), f"mirror content mismatch on {rel}"
    return f"Exact WS42 == GIT42 mirror verified ({len(m_ws)} files)"


def check_09_zip42_integrity() -> str:
    assert ZIP42.exists() and ZIP42.stat().st_size > 500_000
    with zipfile.ZipFile(ZIP42, "r") as zf:
        bad = zf.testzip()
        assert bad is None, f"corrupt zip member {bad}"
        names = set(zf.namelist())
        assert len(names) >= 20
        for req_sub in ("N42_STAGE3_SUMMARY.json", "n42_dr4_100star_fine_manifest.json", "N42_MANIFEST_SHA256.json", "fig_n42_01_allsky_600star_footprint.png"):
            assert any(req_sub in n for n in names), f"zip missing {req_sub}"
    return f"ZIP42 intact ({ZIP42.stat().st_size // 1024} KB, {len(names)} members, testzip=None)"


def check_10_manifest_sha256() -> str:
    mf = json.loads((WS42 / "N42_MANIFEST_SHA256.json").read_text(encoding="utf-8"))
    files = mf["files"]
    ws_files = set(rel_file_map(WS42).keys()) - {"N42_MANIFEST_SHA256.json"}
    assert set(files.keys()) == ws_files, "manifest file set mismatch"
    for rel, info in files.items():
        p = WS42 / rel
        assert sha256_file(p) == info["sha256"], f"sha256 mismatch {rel}"
        assert p.stat().st_size == info["bytes"], f"size mismatch {rel}"
    return f"N42_MANIFEST_SHA256.json verified across {len(files)} files"


def check_11_docs_updated() -> str:
    rm = (ROOT / "setisearch/README.md").read_text(encoding="utf-8")
    cs = (ROOT / "setisearch/CONTINUE_SETI.md").read_text(encoding="utf-8")
    ac = json.loads((ROOT / "SETI_ACTIVE_CONTINUATION.json").read_text(encoding="utf-8"))
    assert "| **48. Spor N42" in rm and "N42_600STAR_LSCX_AUDIT: 12/12 PASSED" in rm
    assert "59. **Spor N42" in cs and "1,21869" in cs
    assert ac.get("phase") == "SPOR_N42"
    n42_sum = ac.get("n42_600star_allsky_lscx_radio_summary", {})
    assert n42_sum.get("combined_allsky_lscx_stars_total") == 600
    assert abs(float(n42_sum.get("combined_600star_eff_jeffreys_f95_pct", 0.0)) - 1.21869) < 1e-5
    return "README.md (row 48), CONTINUE_SETI.md (item 59), and SETI_ACTIVE_CONTINUATION.json updated"


def check_12_regressions() -> str:
    py = "/usr/bin/python3"
    p41 = ROOT / "analysis_workspace/work_n41_20261206_hip44722_exhaustive_archive_subms_ephemeris_radio_forensics/scripts/audit_n41_release.py"
    p40 = ROOT / "analysis_workspace/work_n40_20261206_n39_3cand_blc1_grade_multiepoch_radio_forensics/scripts/audit_n40_release.py"
    p39 = ROOT / "analysis_workspace/work_n39_20261204_gaia_dr4_500star_sub0p4pct_lscx_info_radio/scripts/audit_n39_release.py"
    p38 = ROOT / "analysis_workspace/work_n38_20261204_gaia_dr4_10k_exoplanet_bh_dyson_census/scripts/audit_n38_release.py"

    r41 = subprocess.run([py, "-S", str(p41)], capture_output=True, text=True, check=False)
    r40 = subprocess.run([py, "-S", str(p40)], capture_output=True, text=True, check=False)
    r39 = subprocess.run([py, "-S", str(p39)], capture_output=True, text=True, check=False)
    r38 = subprocess.run([py, "-S", str(p38)], capture_output=True, text=True, check=False)

    assert r41.returncode == 0 and all(f"[PASS] {i}_" in r41.stdout for i in range(1, 11)), f"N41 failed: {r41.stdout[-400:]}"
    assert r40.returncode == 0 and all(f"[PASS] {i}_" in r40.stdout for i in range(1, 11)), f"N40 failed: {r40.stdout[-400:]}"
    assert r39.returncode == 0 and all(f"N39_{i:02d}: PASSED" in r39.stdout for i in (1, 2, 3, 4, 5, 6, 7, 8, 9, 11)), f"N39 failed: {r39.stdout[-400:]}"
    assert r38.returncode == 0 and "12/12 PASSED" in r38.stdout, f"N38 failed: {r38.stdout[-400:]}"
    return "Non-recursive regressions PASSED: N41 (1-10) + N40 (1-10) + N39 (01-09,11) + N38 (12/12)"


def main() -> int:
    checks = [
        ("N42_01", check_01_chronology),
        ("N42_02", check_02_locks),
        ("N42_03", check_03_hygiene),
        ("N42_04", check_04_math_and_beta),
        ("N42_05", check_05_stage3b_and_tails),
        ("N42_06", check_06_figures_and_visual_review),
        ("N42_07", check_07_reports_byte_identical),
        ("N42_08", check_08_exact_mirror),
        ("N42_09", check_09_zip42_integrity),
        ("N42_10", check_10_manifest_sha256),
        ("N42_11", check_11_docs_updated),
        ("N42_12", check_12_regressions),
    ]
    passed = 0
    for cid, fn in checks:
        _, ok, msg = run_check(cid, fn)
        print(f"{cid}: {'PASSED' if ok else 'FAILED'} — {msg}")
        if ok:
            passed += 1
    print(f"\nN42_600STAR_LSCX_AUDIT: {passed}/{len(checks)} PASSED")
    return 0 if passed == len(checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())
