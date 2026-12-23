#!/usr/bin/env python3
"""Independent pure-stdlib release audit for Spor N60 (12 gates)."""
from __future__ import annotations

import csv
import hashlib
import importlib.util
import json
import math
import subprocess
import zipfile
from pathlib import Path

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
WS60 = ROOT / "analysis_workspace/work_n60_20261223_parkes_uwl_100star_south_sub1pct_waterhole_radio"
INP60 = ROOT / "inputs_n60_20261223"
GIT60 = ROOT / "setisearch/progress/2026-12-23-n60-parkes-uwl-100star-south-sub1pct-waterhole-radio"
ZIP60 = ROOT / "archives_n60/SETI_N60_PARKES_UWL_100STAR_SOUTH_SUB1PCT_WATERHOLE_RADIO_2026-12-23.zip"
REPORT_NAME = "RAPPORT_N60_PARKES_UWL_100STAR_SOUTH_SUB1PCT_WATERHOLE_RADIO_2026-12-23.md"

EXPECTED_FIGS = [
    "fig01_n60_southern_sky_parkes_uwl_map.png",
    "fig02_n60_uwl_bandpass_rfi_and_blocks.png",
    "fig03_n60_blindspot_v3_calibration_benchmark.png",
    "fig04_n60_forensics_and_subthreshold_tails.png",
    "fig05_n60_south_sub1pct_and_1100star_limits.png",
    "fig06_n60_eirp_sensitivity_and_distance_profile.png",
]

MAIN_REPORTS = [
    WS60 / "reports" / REPORT_NAME,
    WS60 / REPORT_NAME,
    ROOT / "reports" / REPORT_NAME,
    GIT60 / "reports" / REPORT_NAME,
    GIT60 / REPORT_NAME,
]

AUX_REPORTS = [
    WS60 / "reports/EXECUTION_LOG_N60.md",
    WS60 / "reports/SCIENTIFIC_VALIDATION_N60.md",
    WS60 / "reports/METHOD_NOTES_N60.md",
]


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        while True:
            b = f.read(65536)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def beta_cdf(x: float, a: float, b: float) -> float:
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    bt = math.exp(math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log(1.0 - x))

    def cf(x0: float, a0: float, b0: float) -> float:
        qab, qap, qam = a0 + b0, a0 + 1.0, a0 - 1.0
        c = 1.0
        d = 1.0 / (1.0 - qab * x0 / qap if abs(1.0 - qab * x0 / qap) >= 1e-30 else 1e-30)
        h = d
        for m in range(1, 250):
            m2 = 2 * m
            aa = m * (b0 - m) * x0 / ((qam + m2) * (a0 + m2))
            d = 1.0 / ((1.0 + aa * d) if abs(1.0 + aa * d) >= 1e-30 else 1e-30)
            c = 1.0 + aa / (c if abs(c) >= 1e-30 else 1e-30)
            h *= d * c
            aa = -(a0 + m) * (qab + m) * x0 / ((a0 + m2) * (qap + m2))
            d = 1.0 / ((1.0 + aa * d) if abs(1.0 + aa * d) >= 1e-30 else 1e-30)
            c = 1.0 + aa / (c if abs(c) >= 1e-30 else 1e-30)
            dl = d * c
            h *= dl
            if abs(dl - 1.0) < 1e-13:
                break
        return h

    if x < (a + 1.0) / (a + b + 2.0):
        return bt * cf(x, a, b) / a
    return 1.0 - bt * cf(1.0 - x, b, a) / b


def beta_ppf(p: float, a: float, b: float) -> float:
    lo, hi = 0.0, 1.0
    for _ in range(90):
        mid = 0.5 * (lo + hi)
        if beta_cdf(mid, a, b) < p:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def check_01_blind_locks() -> str:
    ml = json.loads((WS60 / "METHOD_LOCK.json").read_text(encoding="utf-8"))
    il = json.loads((WS60 / "IMPLEMENTATION_LOCK.json").read_text(encoding="utf-8"))
    asum = json.loads((WS60 / "results/N60_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
    s3 = json.loads((WS60 / "results/N60_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))

    assert ml["locked_utc"] == il["locked_utc"]
    assert ml["locked_utc"] < asum["completed_utc"] <= s3["completed_utc"]
    assert ml["zero_forced_negatives"] is True and ml["radio_only"] is True and ml["ram_only_streaming"] is True

    path_map = {
        "n60_parkes_uwl_100star_manifest.json": INP60 / "n60_parkes_uwl_100star_manifest.json",
        "stage0_n60_build_parkes_uwl_manifest.py": WS60 / "scripts/stage0_n60_build_parkes_uwl_manifest.py",
        "n60_parkes_uwl_radio_analyzer.py": WS60 / "scripts/n60_parkes_uwl_radio_analyzer.py",
        "stage3_n60_forensic_vetting.py": WS60 / "scripts/stage3_n60_forensic_vetting.py",
    }
    assert set(il["files"].keys()) == set(path_map.keys())
    for k, info in il["files"].items():
        fp = path_map[k]
        assert fp.exists() and Path(info["path"]) == fp
        assert fp.stat().st_size == info["bytes"] and sha256_file(fp) == info["sha256"]
    assert sha256_file(path_map["n60_parkes_uwl_100star_manifest.json"]) == ml["manifest_sha256"]
    return f"4/4 sealed locks intact (locked_utc={ml['locked_utc']} < completed_utc={asum['completed_utc']})"


def check_02_manifest_integrity() -> str:
    man = json.loads((INP60 / "n60_parkes_uwl_100star_manifest.json").read_text(encoding="utf-8"))
    s0 = json.loads((INP60 / "stage0_n60_log.json").read_text(encoding="utf-8"))
    assert man["stars_count"] == 100 and s0["stars_count"] == 100 and s0["errors"] == 0
    assert man["min_sep_prior_arcsec"] >= 600.0 and man["min_sep_internal_arcsec"] >= 600.0
    assert len({c["star"] for c in man["cadences"]}) == 100
    for c in man["cadences"]:
        assert len(c["slabs"]) == 2 and all(len(sl["scans"]) == 6 for sl in c["slabs"])
    return f"100/100 Parkes stars (PKSUWL={man['pksuwl_count']}, 10cm_H5={man['parkes_10cm_h5_count']}), min_prior={man['min_sep_prior_arcsec']}\", min_int={man['min_sep_internal_arcsec']}\""


def check_03_production_hygiene() -> str:
    bad_ext = {".h5", ".hdf5", ".fil", ".npy", ".tmp", ".pyc"}
    for base in (WS60, INP60):
        for p in base.rglob("*"):
            assert "__pycache__" not in p.parts, f"Found __pycache__: {p}"
            assert "checkpoints" not in p.parts, f"Found checkpoints: {p}"
            if p.is_file():
                assert p.suffix.lower() not in bad_ext, f"Forbidden file: {p}"
                assert not p.name.startswith("dry_"), f"Leftover dry_ file: {p}"
    assert not (ROOT / "setisearch/reports").exists()
    return "Clean WS60/INP60 trees (0 .fil/.h5/.npy/.tmp/.pyc/dry_/checkpoints/__pycache__); no setisearch/reports/"


def check_04_analyzer_and_benchmark() -> str:
    asum = json.loads((WS60 / "results/N60_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
    assert asum["mode"] == "PRODUCTION"
    assert asum["stars_analyzed"] == 100 and asum["scans_analyzed"] == 600
    assert asum["bench_trials_total"] == 2000
    assert asum["mean_signal_recall_pct"] >= 90.0 and asum["null_noise_fpr_pct"] == 0.0
    with (WS60 / "results/N60_CADENCE_SUMMARY.csv").open("r", encoding="utf-8", newline="") as f:
        n_cad = sum(1 for _ in csv.DictReader(f))
    with (WS60 / "results/N60_INJECTION_BENCHMARK.csv").open("r", encoding="utf-8", newline="") as f:
        n_bn = sum(1 for _ in csv.DictReader(f))
    assert n_cad == 100 and n_bn == 2000
    return f"100 stars / 600 scans / {asum['blocks_clean_total']} blks, 2,000 trials recall={asum['mean_signal_recall_pct']:.3f}%, NullFPR={asum['null_noise_fpr_pct']:.2f}%"


def check_05_stage3_forensics_and_counts() -> str:
    s3 = json.loads((WS60 / "results/N60_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    assert s3["mode"] == "PRODUCTION" and s3["zero_forced_negatives"] is True
    assert s3["combined_allsky_fine_stars_total"] == 1100
    assert s3["combined_south_parkes_fine_total"] == 211
    with (WS60 / "results/N60_STAGE2_TRIGGERS.csv").open("r", encoding="utf-8", newline="") as f:
        n_t2 = sum(1 for _ in csv.DictReader(f))
    with (WS60 / "results/N60_STAGE3_FORENSIC_VETTING.csv").open("r", encoding="utf-8", newline="") as f:
        n_t3 = sum(1 for _ in csv.DictReader(f))
    assert n_t2 == n_t3 == s3["stage2_triggers_total"]
    return f"triggers={n_t2} vetted, k={s3['unresolved_eti_count_n60']}, South={s3['combined_south_parkes_fine_total']}, Fine={s3['combined_allsky_fine_stars_total']}, Union={s3['combined_union_unique_stars_total']}"


def check_06_beta_ppf_recomputation() -> str:
    s3 = json.loads((WS60 / "results/N60_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    checked = 0
    for name, c in s3["cohorts"].items():
        neff = float(c["n_eff"])
        k = int(c["k_unresolved"])
        j_rep, u_rep = float(c["jeffreys_f95_pct"]), float(c["uniform_f95_pct"])
        if neff <= 0.0:
            assert j_rep == 100.0 and u_rep == 100.0
        else:
            eps_n = 0.000501
            n_lo, n_hi = max(1e-6, neff - eps_n), neff + eps_n
            j_lo = 100.0 * beta_ppf(0.95, k + 0.5, max(n_hi - k + 0.5, 0.5))
            j_hi = 100.0 * beta_ppf(0.95, k + 0.5, max(n_lo - k + 0.5, 0.5))
            u_lo = 100.0 * beta_ppf(0.95, k + 1.0, max(n_hi - k + 1.0, 1.0))
            u_hi = 100.0 * beta_ppf(0.95, k + 1.0, max(n_lo - k + 1.0, 1.0))
            assert j_lo - 5e-4 <= j_rep <= j_hi + 5e-4, f"{name} J {j_rep} outside [{j_lo:.5f},{j_hi:.5f}]"
            assert u_lo - 5e-4 <= u_rep <= u_hi + 5e-4, f"{name} U {u_rep} outside [{u_lo:.5f},{u_hi:.5f}]"
        checked += 1
    return f"Independent 90-iter Beta PPF exact across {checked}/{checked} cohorts"


def check_07_figures_and_visual_review() -> str:
    for fn in EXPECTED_FIGS:
        fp = WS60 / "figures" / fn
        assert fp.exists() and fp.stat().st_size >= 50_000
        assert fp.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"
    vr = json.loads((WS60 / "results/VISUAL_REVIEW_N60.json").read_text(encoding="utf-8"))
    assert vr.get("figures_reviewed") == 6 and vr.get("all_passed") is True
    return "6/6 PNGs (>=50 KB, valid header) & VISUAL_REVIEW_N60.json all_passed=True"


def check_08_reports_byte_identical() -> str:
    hashes = set()
    for rp in MAIN_REPORTS:
        assert rp.exists() and rp.stat().st_size > 1500
        txt = rp.read_text(encoding="utf-8")
        for bad in ("TBD", "TODO", "PLACEHOLDER"):
            assert bad not in txt
        hashes.add(sha256_file(rp))
    assert len(hashes) == 1
    for aux in AUX_REPORTS:
        assert aux.exists() and aux.stat().st_size > 400
    return f"5/5 main Danish report copies byte-identical ({list(hashes)[0][:12]}...); 3/3 aux docs present"


def check_09_manifest_sha256() -> str:
    man = json.loads((WS60 / "N60_MANIFEST_SHA256.json").read_text(encoding="utf-8"))
    entries = man["files"]
    ws_rels = sorted(str(p.relative_to(WS60)) for p in WS60.rglob("*") if p.is_file() and p.name != "N60_MANIFEST_SHA256.json")
    assert ws_rels == sorted(entries.keys())
    for rel, info in entries.items():
        pw = WS60 / rel
        assert pw.stat().st_size == info["bytes"] and sha256_file(pw) == info["sha256"]
    return f"N60_MANIFEST_SHA256.json verified {len(entries)}/{len(entries)} files exact"


def check_10_mirror_and_zip() -> str:
    man = json.loads((WS60 / "N60_MANIFEST_SHA256.json").read_text(encoding="utf-8"))
    entries = man["files"]
    ws_rels = sorted(str(p.relative_to(WS60)) for p in WS60.rglob("*") if p.is_file())
    git_rels = sorted(str(p.relative_to(GIT60)) for p in GIT60.rglob("*") if p.is_file())
    assert ws_rels == git_rels
    for rel in entries:
        assert sha256_file(WS60 / rel) == sha256_file(GIT60 / rel)
    assert ZIP60.exists() and ZIP60.stat().st_size > 500_000
    with zipfile.ZipFile(ZIP60, "r") as zf:
        assert zf.testzip() is None
        names = zf.namelist()
        for req in ("N60_STAGE3_SUMMARY.json", "N60_MANIFEST_SHA256.json", "n60_parkes_uwl_100star_manifest.json", REPORT_NAME, *EXPECTED_FIGS):
            assert any(req in n for n in names), f"Missing {req} in ZIP60"
    assert not (ROOT / "setisearch/reports").exists()
    return f"WS60 == GIT60 ({len(ws_rels)} files), ZIP60 intact ({ZIP60.stat().st_size // 1024} KB)"


def check_11_repo_docs_and_git_sync() -> str:
    rm = (ROOT / "setisearch/README.md").read_text(encoding="utf-8")
    cs = (ROOT / "setisearch/CONTINUE_SETI.md").read_text(encoding="utf-8")
    ac = json.loads((ROOT / "SETI_ACTIVE_CONTINUATION.json").read_text(encoding="utf-8"))
    assert "| **66. Spor N60" in rm
    assert "77. **Spor N60" in cs and REPORT_NAME in cs
    assert ac.get("phase") == "SPOR_N60"
    s = ac.get("n60_parkes_uwl_south_sub1pct_summary", {})
    assert s.get("stars_analyzed_n60") == 100 and s.get("combined_south_parkes_fine_total") == 211
    git_dir = str(ROOT / "setisearch")
    st = subprocess.run(["git", "-C", git_dir, "status", "--porcelain"], capture_output=True, text=True, check=False)
    assert st.returncode == 0 and st.stdout.strip() == ""
    ahead = subprocess.run(["git", "-C", git_dir, "rev-list", "--left-right", "--count", "origin/main...HEAD"], capture_output=True, text=True, check=False)
    assert ahead.returncode == 0 and ahead.stdout.strip() == "0\t0"
    return "README.md (row 66), CONTINUE_SETI.md (item 77), SETI_ACTIVE_CONTINUATION.json updated; git synced 0/0 vs origin/main"


def check_12_nonrecursive_prior_regressions() -> str:
    checks = [
        (ROOT / "analysis_workspace/work_n59_20261223_dual_regime_1000x1000_radio_seti_synthesis_publication/scripts/audit_n59_release.py", "N59"),
        (ROOT / "analysis_workspace/work_n58_20261223_2cand_1000star_subms_deep_radio_forensics/scripts/audit_n58_release.py", "N58"),
        (ROOT / "analysis_workspace/work_n57_20261220_1000star_205b_subms_all4bands_exo500_radio/scripts/audit_n57_release.py", "N57"),
        (ROOT / "analysis_workspace/work_n56_20261219_830star_171b_subms_cx419_exo405_radio/scripts/audit_n56_release.py", "N56"),
        (ROOT / "analysis_workspace/work_n55_20261219_720star_149b_subms_cx309_exo350_radio/scripts/audit_n55_release.py", "N55"),
        (ROOT / "analysis_workspace/work_n54_20261214_1000star_sub0p20pct_lscx_exo_radio/scripts/audit_n54_release.py", "N54"),
        (ROOT / "analysis_workspace/work_n53_20261213_900star_sub0p22pct_lscx_exo_radio/scripts/audit_n53_release.py", "N53"),
        (ROOT / "analysis_workspace/work_n52_20261213_2cand_subms_deep_radio_forensics/scripts/audit_n52_release.py", "N52"),
        (ROOT / "analysis_workspace/work_n51_20261213_610star_127b_subms_sub1pct_cx_exo_radio/scripts/audit_n51_release.py", "N51"),
        (ROOT / "analysis_workspace/work_n50_20261212_800star_sub0p25pct_lscx_exo_radio/scripts/audit_n50_release.py", "N50"),
        (ROOT / "analysis_workspace/work_n49_20261212_4cand_subms_deep_radio_forensics/scripts/audit_n49_release.py", "N49"),
        (ROOT / "analysis_workspace/work_n48_20261212_500star_100b_subms_exo_sub1pct_cx_radio/scripts/audit_n48_release.py", "N48"),
        (ROOT / "analysis_workspace/work_n47_20261211_ultranearby_cxband_exoplanet_sub1pct_radio/scripts/audit_n47_release.py", "N47"),
        (ROOT / "analysis_workspace/work_n46_20261211_hip60559_hip59406_subms_p1_radio_forensics/scripts/audit_n46_release.py", "N46"),
        (ROOT / "analysis_workspace/work_n45_20261211_gaia_dr4_400star_sub0p5pct_subms_pulse/scripts/audit_n45_release.py", "N45"),
    ]
    for script, prefix in checks:
        spec = importlib.util.spec_from_file_location(f"mod_{prefix}", str(script))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        fn_names = sorted(n for n in dir(mod) if any(n.startswith(f"check_{i:02d}") for i in (1, 2, 3, 4, 5, 6, 7, 8, 10)))
        assert len(fn_names) == 9, f"{prefix} expected 9 immutable functions, got {len(fn_names)}"
        for fn_name in fn_names:
            getattr(mod, fn_name)()
    n37_s3 = json.loads((ROOT / "analysis_workspace/work_n37_20261204_gbt_cxband_4_11ghz_subms_info_pulse/results/N37_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    assert n37_s3.get("external_contacts") == 0 and n37_s3.get("unresolved_eti_count") == 0
    return "Non-recursive immutable N59..N45 (check_01-08,10) & N37 JSON intact"


def main() -> int:
    checks = [
        ("N60_01", check_01_blind_locks),
        ("N60_02", check_02_manifest_integrity),
        ("N60_03", check_03_production_hygiene),
        ("N60_04", check_04_analyzer_and_benchmark),
        ("N60_05", check_05_stage3_forensics_and_counts),
        ("N60_06", check_06_beta_ppf_recomputation),
        ("N60_07", check_07_figures_and_visual_review),
        ("N60_08", check_08_reports_byte_identical),
        ("N60_09", check_09_manifest_sha256),
        ("N60_10", check_10_mirror_and_zip),
        ("N60_11", check_11_repo_docs_and_git_sync),
        ("N60_12", check_12_nonrecursive_prior_regressions),
    ]
    passed = 0
    for gid, fn in checks:
        msg = fn()
        print(f"PASS [{gid}] {msg}", flush=True)
        passed += 1
    print(f"N60_PARKES_UWL_SOUTH_SUB1PCT_AUDIT: {passed}/{len(checks)} PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
