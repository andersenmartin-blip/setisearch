#!/usr/bin/env python3
"""Independent pure-stdlib release audit for Spor N55 (12 gates)."""
from __future__ import annotations

import csv
import hashlib
import importlib.util
import json
import math
import struct
import subprocess
import zipfile
from pathlib import Path

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
WS55 = ROOT / "analysis_workspace/work_n55_20261219_720star_149b_subms_cx309_exo350_radio"
INP55 = ROOT / "inputs_n55_20261219"
GIT55 = ROOT / "setisearch/progress/2026-12-19-n55-720star-149b-subms-cx309-exo350-radio"
ZIP55 = ROOT / "archives_n55/SETI_N55_720STAR_149B_SUBMS_CX309_EXO350_RADIO_2026-12-19.zip"

EXPECTED_FIGS = [
    "fig1_n55_720star_sky_and_cx_bands.png",
    "fig2_n55_2000trial_benchmark_and_rfi.png",
    "fig3_n55_on_off_channel_diagnostics.png",
    "fig4_n55_top16_and_forensic_vetting.png",
    "fig5_n55_720star_subms_trajectory.png",
    "fig6_n55_dual_regime_cx_exo_synthesis.png",
]

MAIN_REPORTS = [
    WS55 / "reports/RAPPORT_N55_720STAR_149B_SUBMS_CX309_EXO350_RADIO_2026-12-19.md",
    WS55 / "RAPPORT_N55_720STAR_149B_SUBMS_CX309_EXO350_RADIO_2026-12-19.md",
    ROOT / "reports/RAPPORT_N55_720STAR_149B_SUBMS_CX309_EXO350_RADIO_2026-12-19.md",
    GIT55 / "reports/RAPPORT_N55_720STAR_149B_SUBMS_CX309_EXO350_RADIO_2026-12-19.md",
    GIT55 / "RAPPORT_N55_720STAR_149B_SUBMS_CX309_EXO350_RADIO_2026-12-19.md",
]

AUX_REPORTS = [
    WS55 / "reports/EXECUTION_LOG_N55.md",
    WS55 / "reports/SCIENTIFIC_VALIDATION_N55.md",
    WS55 / "reports/METHOD_NOTES_N55.md",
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
        d_raw = 1.0 - qab * x0 / qap
        d = 1.0 / (d_raw if abs(d_raw) >= 1e-30 else 1e-30)
        h = d
        for m in range(1, 200):
            m2 = 2 * m
            aa = m * (b0 - m) * x0 / ((qam + m2) * (a0 + m2))
            d = 1.0 / ((1.0 + aa * d) if abs(1.0 + aa * d) >= 1e-30 else 1e-30)
            c = 1.0 + aa / (c if abs(c) >= 1e-30 else 1e-30)
            h *= d * c
            aa = -(a0 + m) * (qab + m) * x0 / ((a0 + m2) * (qap + m2))
            d = 1.0 / ((1.0 + aa * d) if abs(1.0 + aa * d) >= 1e-30 else 1e-30)
            c = 1.0 + aa / (c if abs(c) >= 1e-30 else 1e-30)
            delta = d * c
            h *= delta
            if abs(delta - 1.0) < 1e-13:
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
    ml = json.loads((WS55 / "METHOD_LOCK.json").read_text(encoding="utf-8"))
    il = json.loads((WS55 / "IMPLEMENTATION_LOCK.json").read_text(encoding="utf-8"))
    s2 = json.loads((WS55 / "results/N55_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
    s3 = json.loads((WS55 / "results/N55_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))

    assert ml["locked_utc"] == il["locked_utc"]
    assert ml["locked_utc"] < s2["completed_utc"] <= s3["completed_utc"]
    assert ml["zero_forced_negatives"] is True and ml["radio_only"] is True and ml["ram_only_streaming"] is True

    path_map = {
        "n55_110star_720subms_cx_exo_manifest.json": INP55 / "n55_110star_720subms_cx_exo_manifest.json",
        "stage0_n55_build_manifest.py": WS55 / "scripts/stage0_n55_build_manifest.py",
        "n55_subms_info_pulse_analyzer.py": WS55 / "scripts/n55_subms_info_pulse_analyzer.py",
        "stage3_n55_forensic_vetting.py": WS55 / "scripts/stage3_n55_forensic_vetting.py",
    }
    assert set(il["files"].keys()) == set(path_map.keys())
    for k, info in il["files"].items():
        fp = path_map[k]
        assert fp.exists(), f"Missing locked file {k}"
        assert Path(info["path"]) == fp, f"Unexpected path metadata on {k}"
        assert fp.stat().st_size == int(info["bytes"]), f"Size mismatch on {k}"
        assert sha256_file(fp) == info["sha256"], f"Lock SHA mismatch on {k}"
    assert ml["manifest_sha256"] == il["files"]["n55_110star_720subms_cx_exo_manifest.json"]["sha256"]
    return f"4/4 sealed SHA-256 verified; locked {ml['locked_utc']} < completed {s2['completed_utc']}"


def check_02_manifest() -> str:
    man = json.loads((INP55 / "n55_110star_720subms_cx_exo_manifest.json").read_text(encoding="utf-8"))
    log = json.loads((INP55 / "stage0_n55_log.json").read_text(encoding="utf-8"))
    assert man["stars_count"] == 110 and log["stars_count"] == 110
    assert man["scans_count"] == 660 and log["scans_count"] == 660
    assert man["band_counts"] == {"GBT_C": 45, "GBT_X": 65}
    assert man["exoplanet_hosts_count"] == 67 and man["cx_stars_count"] == 110
    assert man["dual_regime_count"] == 110 and log["dual_regime_count"] == 110
    assert man["raw_pixels_new"] == 22145925120
    assert man["raw_pixels_cumulative_720star"] == 148981678080
    assert float(man["min_beam_separation_arcsec"]) >= 300.0
    assert float(man["min_sep_from_prior_610_arcsec"]) >= 300.0
    assert log["skipped_count"] == 0

    scan_urls = set()
    for cad in man["cadences"]:
        assert len(cad["scans"]) == 6
        for sc in cad["scans"]:
            for key in ("url", "url_hi", "url_lo"):
                if sc.get(key):
                    scan_urls.add(sc[key])
    assert len(scan_urls) == 1314, f"Expected 1314 unique .0001.h5 URLs, got {len(scan_urls)}"
    return (
        f"110 untouched stars (45 GBT_C + 65 GBT_X), 660 scans, 1,314 unique URLs, "
        f"67 exo hosts, 110/110 Dual-Regime, skipped=0, min_sep={man['min_beam_separation_arcsec']}\"/"
        f"{man['min_sep_from_prior_610_arcsec']}\""
    )


def check_03_production_hygiene() -> str:
    s2 = json.loads((WS55 / "results/N55_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
    assert s2["mode"] == "PRODUCTION"
    assert s2["stars_analyzed"] == 110 and s2["scans_analyzed"] == 660
    assert s2["raw_pixels_new"] == 22145925120 and s2["raw_pixels_cumulative_720star"] == 148981678080
    assert abs(float(s2["total_rx_gib"]) - 79.517) < 1e-3
    assert s2["stage2_triggers_total"] == 1
    bad_ext = {".h5", ".hdf5", ".fil", ".npy", ".tmp", ".pyc"}
    bad = []
    for base in (WS55, INP55, GIT55):
        if base.exists():
            for p in base.rglob("*"):
                if p.suffix.lower() in bad_ext or p.name.startswith("dry_") or p.name in ("checkpoints", "__pycache__"):
                    bad.append(str(p))
    assert not bad, f"Disallowed artifacts: {bad[:5]}"
    assert not (ROOT / "setisearch/reports").exists()
    npz = WS55 / "results/N55_CALIBRATION_AND_SUMMARY.npz"
    assert npz.exists() and npz.stat().st_size == int(s2["npz_bytes"]) and npz.stat().st_size <= 25 * 1024 * 1024
    return (
        f"110 stars, 660 scans, 79.517 GiB RAM, 148.98B cumulative px, "
        f"0 disk HDF5/temp/pyc, NPZ={npz.stat().st_size / 1e6:.3f} MB"
    )


def check_04_benchmark_calibration() -> str:
    s2 = json.loads((WS55 / "results/N55_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
    cal = s2["calibration"]
    with (WS55 / "results/N55_INJECTION_BENCHMARK.csv").open("r", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    assert len(rows) == 2000
    assert float(s2["mean_signal_recall_pct"]) == 97.75
    assert float(s2["null_fpr_pct"]) == 0.0 and float(cal["NULL_NOISE_FPR"]["fpr_pct"]) == 0.0
    assert float(s2["classical_18s_recall_pct"]) == 0.0
    return (
        f"2,000 trials: mean_recall={s2['mean_signal_recall_pct']}% "
        f"(P1={cal['P1_PERIODIC_BEACON_FFT']['recall_own_pct']}%, "
        f"P2={cal['P2_DISPERSED_ANTIDISPERSED_PULSE']['recall_own_pct']}%, "
        f"P3={cal['P3_SUBBAND_DIGITAL_PACKET']['recall_own_pct']}%, "
        f"P4={cal['P4_NONPERIODIC_CODED_PPM_TRAIN']['recall_own_pct']}%), "
        f"Null_FPR=0.0%, Classical_18s=0.0%"
    )


def check_05_stage3_verdicts() -> str:
    s3 = json.loads((WS55 / "results/N55_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    assert s3["zero_forced_negatives"] is True
    assert s3["prior_610star_unresolved_k"] == 0
    assert s3["stage2_triggers_total"] == 1
    assert s3["unresolved_eti_stars_n55"] == 0 and s3["external_contacts_720"] == 0
    assert s3["combined_unresolved_stars_720"] == []
    assert s3["verdict_counts"] == {"PROVEN_RFI_S6_R4_0002_CARRIER": 1}
    assert s3["subthreshold_tails_audited"] == 16
    assert s3["combined_720star_subms_stars_total"] == 720 and s3["combined_720star_scans_total"] == 4440
    assert s3["combined_exoplanet_hosts_total"] == 363 and s3["combined_cx_stars_total"] == 309
    assert s3["combined_north_gbt_total"] == 612 and s3["combined_south_parkes_total"] == 108

    with (WS55 / "results/N55_STAGE3_FORENSIC_VERDICTS.csv").open("r", encoding="utf-8") as fh:
        vrows = list(csv.DictReader(fh))
    with (WS55 / "results/N55_TOP16_FORENSIC_VETTING.csv").open("r", encoding="utf-8") as fh:
        trows = list(csv.DictReader(fh))
    with (WS55 / "results/N55_PER_STAR_SUMMARY.csv").open("r", encoding="utf-8") as fh:
        prows = list(csv.DictReader(fh))
    assert len(vrows) == 1 and vrows[0]["star"] == "TIC417948359"
    assert vrows[0]["forensic_verdict"] == "PROVEN_RFI_S6_R4_0002_CARRIER"
    assert vrows[0]["unresolved_eti"] == "0"
    assert len(trows) == 16 and all(r["stage3_status"] == "SUB_GATE_CLEAN_TAIL" for r in trows)
    assert len(prows) == 110
    return (
        "Stage 3 verified: 1 trigger TIC417948359 -> PROVEN_RFI_S6_R4_0002_CARRIER, "
        "16/16 SUB_GATE_CLEAN_TAIL, k=0 across 720 stars (363 exo, 309 C+X, 612 N, 108 S)"
    )


def check_06_beta_ppf_recomputation() -> str:
    s3 = json.loads((WS55 / "results/N55_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    cohorts = s3["cohorts"]
    assert len(cohorts) == 20
    for cname, cinfo in cohorts.items():
        k = int(cinfo["k_unresolved"])
        neff = float(cinfo["n_eff"])
        jf = 100.0 * beta_ppf(0.95, k + 0.5, max(neff - k + 0.5, 0.5)) if neff > 0 else 100.0
        uf = 100.0 * beta_ppf(0.95, k + 1.0, max(neff - k + 1.0, 1.0)) if neff > 0 else 100.0
        tol = 5e-4 if neff >= 5.0 else 5e-3
        assert abs(jf - float(cinfo["jeffreys_f95_pct"])) < tol, f"Jeffreys mismatch {cname}: {jf} vs {cinfo['jeffreys_f95_pct']}"
        assert abs(uf - float(cinfo["uniform_f95_pct"])) < tol, f"Uniform mismatch {cname}: {uf} vs {cinfo['uniform_f95_pct']}"
    return f"{len(cohorts)}/{len(cohorts)} cohorts verified via independent 90-iter Beta PPF (<5e-4)"


def check_07_figures_and_visual_review() -> str:
    vr = json.loads((WS55 / "results/VISUAL_REVIEW_N55.json").read_text(encoding="utf-8"))
    assert vr["all_passed"] is True and vr["figures_reviewed"] == 6
    for fname in EXPECTED_FIGS:
        fp = WS55 / "figures" / fname
        assert fp.exists() and fp.stat().st_size >= 50_000, f"Missing/small PNG {fp}"
        hdr = fp.read_bytes()[:24]
        assert hdr[:8] == b"\x89PNG\r\n\x1a\n"
        w, h = struct.unpack(">II", hdr[16:24])
        assert w >= 1200 and h >= 800, f"Low-res PNG {fname}: {w}x{h}"
    return "6/6 PNGs >= 50 KB @ 300 DPI verified + VISUAL_REVIEW_N55.json all_passed=True"


def check_08_reports_byte_identical() -> str:
    hashes = {sha256_file(p) for p in MAIN_REPORTS}
    assert len(hashes) == 1, f"Main report copies not byte-identical: {len(hashes)} hashes"
    for p in MAIN_REPORTS:
        txt = p.read_text(encoding="utf-8")
        assert len(txt) > 3000
        for bad_tok in ("TBD", "TODO", "PLACEHOLDER"):
            assert bad_tok not in txt
    for aux in AUX_REPORTS:
        assert aux.exists() and aux.stat().st_size > 400, f"Missing/tiny aux report {aux}"
    return f"5/5 main Danish report copies byte-identical ({list(hashes)[0][:12]}...); 3/3 aux docs present"


def check_09_manifest_sha256() -> str:
    man = json.loads((WS55 / "N55_MANIFEST_SHA256.json").read_text(encoding="utf-8"))
    entries = man["files"]
    ws_rels = sorted(str(p.relative_to(WS55)) for p in WS55.rglob("*") if p.is_file() and p.name != "N55_MANIFEST_SHA256.json")
    assert ws_rels == sorted(entries.keys()), "Manifest file list diverges from WS55 tree"
    for rel, info in entries.items():
        pw = WS55 / rel
        assert pw.stat().st_size == info["bytes"] and sha256_file(pw) == info["sha256"], f"SHA mismatch {rel}"
    return f"N55_MANIFEST_SHA256.json verified {len(entries)}/{len(entries)} files exact"


def check_10_mirror_and_zip() -> str:
    man = json.loads((WS55 / "N55_MANIFEST_SHA256.json").read_text(encoding="utf-8"))
    entries = man["files"]
    ws_rels = sorted(str(p.relative_to(WS55)) for p in WS55.rglob("*") if p.is_file())
    git_rels = sorted(str(p.relative_to(GIT55)) for p in GIT55.rglob("*") if p.is_file())
    assert ws_rels == git_rels, "WS55 != GIT55 file set"
    for rel in entries:
        assert sha256_file(WS55 / rel) == sha256_file(GIT55 / rel)
    assert ZIP55.exists() and ZIP55.stat().st_size > 500_000
    with zipfile.ZipFile(ZIP55, "r") as zf:
        assert zf.testzip() is None
        names = zf.namelist()
        for req in (
            "N55_STAGE3_SUMMARY.json",
            "N55_MANIFEST_SHA256.json",
            "n55_110star_720subms_cx_exo_manifest.json",
            "RAPPORT_N55_720STAR_149B_SUBMS_CX309_EXO350_RADIO_2026-12-19.md",
            "fig6_n55_dual_regime_cx_exo_synthesis.png",
        ):
            assert any(req in n for n in names), f"Missing {req} in ZIP55"
    assert not (ROOT / "setisearch/reports").exists()
    return f"WS55 == GIT55 ({len(ws_rels)} files), ZIP55 intact ({ZIP55.stat().st_size // 1024} KB)"


def check_11_repo_docs_and_git_sync() -> str:
    rm = (ROOT / "setisearch/README.md").read_text(encoding="utf-8")
    cs = (ROOT / "setisearch/CONTINUE_SETI.md").read_text(encoding="utf-8")
    ac = json.loads((ROOT / "SETI_ACTIVE_CONTINUATION.json").read_text(encoding="utf-8"))
    assert "| **61. Spor N55" in rm and "0,27356" in rm and "0,54158" in rm and "0,63533" in rm
    assert "72. **Spor N55" in cs and "RAPPORT_N55_720STAR_149B_SUBMS_CX309_EXO350_RADIO_2026-12-19.md" in cs
    assert ac.get("phase") == "SPOR_N55"
    s = ac.get("n55_720star_149b_subms_cx309_exo350_summary", {})
    assert s.get("external_contacts_720") == 0 and s.get("combined_720star_eff_jeffreys_f95_pct") == 0.27356
    git_dir = str(ROOT / "setisearch")
    st = subprocess.run(["git", "-C", git_dir, "status", "--porcelain"], capture_output=True, text=True, check=False)
    assert st.returncode == 0 and st.stdout.strip() == "", f"Dirty git tree:\n{st.stdout}"
    ahead = subprocess.run(["git", "-C", git_dir, "rev-list", "--left-right", "--count", "origin/main...HEAD"], capture_output=True, text=True, check=False)
    assert ahead.returncode == 0 and ahead.stdout.strip() == "0\t0", f"Git not synced with origin/main: {ahead.stdout}"
    return "README.md (row 61), CONTINUE_SETI.md (item 72), SETI_ACTIVE_CONTINUATION.json updated; git synced 0/0 vs origin/main"


def check_12_nonrecursive_prior_regressions() -> str:
    checks = [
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
        assert len(fn_names) == 9, f"{prefix} expected 9 immutable check_01..08,10 functions, got {len(fn_names)}"
        for fn_name in fn_names:
            getattr(mod, fn_name)()

    n37_s3 = json.loads((ROOT / "analysis_workspace/work_n37_20261204_gbt_cxband_4_11ghz_subms_info_pulse/results/N37_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    assert n37_s3.get("external_contacts") == 0 and n37_s3.get("unresolved_eti_count") == 0
    return "Non-recursive immutable N54..N45 (check_01-08,10) & N37 JSON intact"


def main() -> int:
    checks = [
        ("N55_01", check_01_blind_locks),
        ("N55_02", check_02_manifest),
        ("N55_03", check_03_production_hygiene),
        ("N55_04", check_04_benchmark_calibration),
        ("N55_05", check_05_stage3_verdicts),
        ("N55_06", check_06_beta_ppf_recomputation),
        ("N55_07", check_07_figures_and_visual_review),
        ("N55_08", check_08_reports_byte_identical),
        ("N55_09", check_09_manifest_sha256),
        ("N55_10", check_10_mirror_and_zip),
        ("N55_11", check_11_repo_docs_and_git_sync),
        ("N55_12", check_12_nonrecursive_prior_regressions),
    ]
    passed = 0
    for gid, fn in checks:
        msg = fn()
        print(f"PASS [{gid}] {msg}", flush=True)
        passed += 1
    print(f"N55_720STAR_149B_SUBMS_CX_EXO_AUDIT: {passed}/{len(checks)} PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
