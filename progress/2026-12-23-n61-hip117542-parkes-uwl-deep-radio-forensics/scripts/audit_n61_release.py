#!/usr/bin/env python3
"""Independent pure-stdlib release audit for Spor N61 (12 gates)."""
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
WS61 = ROOT / "analysis_workspace/work_n61_20261223_hip117542_parkes_uwl_deep_radio_forensics"
INP61 = ROOT / "inputs_n61_20261223"
GIT61 = ROOT / "setisearch/progress/2026-12-23-n61-hip117542-parkes-uwl-deep-radio-forensics"
ZIP61 = ROOT / "archives_n61/SETI_N61_HIP117542_PARKES_UWL_DEEP_RADIO_FORENSICS_2026-12-23.zip"
REPORT_NAME = "RAPPORT_N61_HIP117542_PARKES_UWL_DEEP_RADIO_FORENSICS_2026-12-23.md"

EXPECTED_FIGS = [
    "fig01_n61_six_pillar_verdict_dashboard.png",
    "fig02_n61_f1_hip117542_6scan_waterfall_and_spectra.png",
    "fig03_n61_f2_integer_mhz_harmonic_ladder.png",
    "fig04_n61_f3_f4_93peer_allsky_1420mhz_census.png",
    "fig05_n61_f6_1000trial_calibration.png",
    "fig06_n61_south_sub1pct_and_1403star_union_milestone.png",
]

MAIN_REPORTS = [
    WS61 / "reports" / REPORT_NAME,
    WS61 / REPORT_NAME,
    ROOT / "reports" / REPORT_NAME,
    GIT61 / "reports" / REPORT_NAME,
    GIT61 / REPORT_NAME,
]

AUX_REPORTS = [
    WS61 / "reports/EXECUTION_LOG_N61.md",
    WS61 / "reports/SCIENTIFIC_VALIDATION_N61.md",
    WS61 / "reports/METHOD_NOTES_N61.md",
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
    ml = json.loads((WS61 / "METHOD_LOCK.json").read_text(encoding="utf-8"))
    il = json.loads((WS61 / "IMPLEMENTATION_LOCK.json").read_text(encoding="utf-8"))
    fsum = json.loads((WS61 / "results/N61_FORENSIC_SUMMARY.json").read_text(encoding="utf-8"))
    s3 = json.loads((WS61 / "results/N61_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    assert ml["locked_utc"] == il["locked_utc"]
    assert ml["locked_utc"] < fsum["completed_utc"] <= s3["completed_utc"]
    assert ml["zero_forced_negatives"] is True and ml["radio_only"] is True
    path_map = {
        "n61_hip117542_forensic_manifest.json": INP61 / "n61_hip117542_forensic_manifest.json",
        "stage0_n61_build_forensic_manifest.py": WS61 / "scripts/stage0_n61_build_forensic_manifest.py",
        "n61_hip117542_deep_forensics.py": WS61 / "scripts/n61_hip117542_deep_forensics.py",
        "stage3_n61_verdict_and_1100star_synthesis.py": WS61 / "scripts/stage3_n61_verdict_and_1100star_synthesis.py",
    }
    assert set(il["files"].keys()) == set(path_map.keys())
    for k, info in il["files"].items():
        fp = path_map[k]
        assert fp.exists() and Path(info["path"]) == fp
        assert fp.stat().st_size == info["bytes"] and sha256_file(fp) == info["sha256"]
    assert sha256_file(path_map["n61_hip117542_forensic_manifest.json"]) == ml["manifest_sha256"]
    return f"4/4 sealed locks intact (locked_utc={ml['locked_utc']} < completed_utc={fsum['completed_utc']})"


def check_02_manifest_integrity() -> str:
    man = json.loads((INP61 / "n61_hip117542_forensic_manifest.json").read_text(encoding="utf-8"))
    s0 = json.loads((INP61 / "stage0_n61_log.json").read_text(encoding="utf-8"))
    assert man["peers_count"] == 93 and man["same_session_2d_peers_count"] == 33 and s0["errors"] == 0
    assert man["trigger"]["star"] == "HIP117542" and abs(man["trigger"]["freq_mhz"] - 1420.00001144) < 1e-6
    return f"HIP117542 @ {man['trigger']['freq_mhz']} MHz, {man['peers_count']} peers (>=10°), {man['same_session_2d_peers_count']} same-session (<=2d)"


def check_03_production_hygiene() -> str:
    bad_ext = {".h5", ".hdf5", ".fil", ".npy", ".tmp", ".pyc"}
    for base in (WS61, INP61):
        for p in base.rglob("*"):
            assert "__pycache__" not in p.parts and "checkpoints" not in p.parts
            if p.is_file():
                assert p.suffix.lower() not in bad_ext and not p.name.startswith("dry_")
    assert not (ROOT / "setisearch/reports").exists()
    return "Clean WS61/INP61 trees (0 .fil/.h5/.npy/.tmp/.pyc/dry_/__pycache__); no setisearch/reports/"


def check_04_f6_calibration() -> str:
    fsum = json.loads((WS61 / "results/N61_FORENSIC_SUMMARY.json").read_text(encoding="utf-8"))
    f6 = fsum["f6_calibration"]
    assert fsum["mode"] == "PRODUCTION" and f6["n_trials"] == 1000
    assert f6["false_exclusion_pct"] == 0.0 and f6["null_fpr_pct"] == 0.0
    assert f6["eti_recovery_pct"] >= 90.0 and f6["rfi_rejection_pct"] >= 95.0
    with (WS61 / "results/N61_F6_CALIBRATION.csv").open("r", encoding="utf-8", newline="") as f:
        assert sum(1 for _ in csv.DictReader(f)) == 1000
    return f"F6 1,000 trials: ETI={f6['eti_recovery_pct']:.2f}%, FalseExcl={f6['false_exclusion_pct']:.2f}%, RFI_rej={f6['rfi_rejection_pct']:.2f}%, NullFPR={f6['null_fpr_pct']:.2f}%"


def check_05_stage3_verdict_and_milestones() -> str:
    s3 = json.loads((WS61 / "results/N61_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    assert s3["mode"] == "PRODUCTION" and s3["zero_forced_negatives"] is True
    assert s3["proven_rfi"] is True and s3["unresolved_eti_count"] == 0 and s3["external_contacts"] == 0
    assert s3["independent_rfi_pillars_passed"] >= 2
    co = s3["cohorts"]
    assert co["COMBINED_SOUTH_PARKES_FINE_211_EFF"]["jeffreys_f95_pct"] < 1.0
    assert co["COMBINED_ALLSKY_FINE_1100_EFF"]["jeffreys_f95_pct"] < 0.19
    assert co["UNION_ALLSKY_UNIQUE_1403_EFF"]["jeffreys_f95_pct"] < 0.15
    with (WS61 / "results/N61_PEER_CENSUS_93.csv").open("r", encoding="utf-8", newline="") as f:
        assert sum(1 for _ in csv.DictReader(f)) == 93
    return (f"{s3['verdict']} ({s3['independent_rfi_pillars_passed']}/4 pillars), k=0, "
            f"South={co['COMBINED_SOUTH_PARKES_FINE_211_EFF']['jeffreys_f95_pct']:.5f}%, "
            f"Fine1100={co['COMBINED_ALLSKY_FINE_1100_EFF']['jeffreys_f95_pct']:.5f}%, "
            f"Union1403={co['UNION_ALLSKY_UNIQUE_1403_EFF']['jeffreys_f95_pct']:.5f}%")


def check_06_beta_ppf_recomputation() -> str:
    s3 = json.loads((WS61 / "results/N61_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    checked = 0
    for name, c in s3["cohorts"].items():
        neff, k = float(c["n_eff"]), int(c["k_unresolved"])
        eps_n = 0.000501
        j_lo = 100.0 * beta_ppf(0.95, k + 0.5, max(neff + eps_n - k + 0.5, 0.5))
        j_hi = 100.0 * beta_ppf(0.95, k + 0.5, max(neff - eps_n - k + 0.5, 0.5))
        u_lo = 100.0 * beta_ppf(0.95, k + 1.0, max(neff + eps_n - k + 1.0, 1.0))
        u_hi = 100.0 * beta_ppf(0.95, k + 1.0, max(neff - eps_n - k + 1.0, 1.0))
        assert j_lo - 5e-4 <= c["jeffreys_f95_pct"] <= j_hi + 5e-4, name
        assert u_lo - 5e-4 <= c["uniform_f95_pct"] <= u_hi + 5e-4, name
        checked += 1
    return f"Independent 90-iter Beta PPF exact across {checked}/{checked} cohorts"


def check_07_figures_and_visual_review() -> str:
    for fn in EXPECTED_FIGS:
        fp = WS61 / "figures" / fn
        assert fp.exists() and fp.stat().st_size >= 50_000 and fp.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"
    vr = json.loads((WS61 / "results/VISUAL_REVIEW_N61.json").read_text(encoding="utf-8"))
    assert vr.get("figures_reviewed") == 6 and vr.get("all_passed") is True
    return "6/6 PNGs (>=50 KB, valid header) & VISUAL_REVIEW_N61.json all_passed=True"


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
    man = json.loads((WS61 / "N61_MANIFEST_SHA256.json").read_text(encoding="utf-8"))
    entries = man["files"]
    ws_rels = sorted(str(p.relative_to(WS61)) for p in WS61.rglob("*") if p.is_file() and p.name != "N61_MANIFEST_SHA256.json")
    assert ws_rels == sorted(entries.keys())
    for rel, info in entries.items():
        pw = WS61 / rel
        assert pw.stat().st_size == info["bytes"] and sha256_file(pw) == info["sha256"]
    return f"N61_MANIFEST_SHA256.json verified {len(entries)}/{len(entries)} files exact"


def check_10_mirror_and_zip() -> str:
    man = json.loads((WS61 / "N61_MANIFEST_SHA256.json").read_text(encoding="utf-8"))
    entries = man["files"]
    ws_rels = sorted(str(p.relative_to(WS61)) for p in WS61.rglob("*") if p.is_file())
    git_rels = sorted(str(p.relative_to(GIT61)) for p in GIT61.rglob("*") if p.is_file())
    assert ws_rels == git_rels
    for rel in entries:
        assert sha256_file(WS61 / rel) == sha256_file(GIT61 / rel)
    assert ZIP61.exists() and ZIP61.stat().st_size > 500_000
    with zipfile.ZipFile(ZIP61, "r") as zf:
        assert zf.testzip() is None
        names = zf.namelist()
        for req in ("N61_STAGE3_SUMMARY.json", "N61_MANIFEST_SHA256.json", "n61_hip117542_forensic_manifest.json", REPORT_NAME, *EXPECTED_FIGS):
            assert any(req in n for n in names), f"Missing {req} in ZIP61"
    assert not (ROOT / "setisearch/reports").exists()
    return f"WS61 == GIT61 ({len(ws_rels)} files), ZIP61 intact ({ZIP61.stat().st_size // 1024} KB)"


def check_11_repo_docs_and_git_sync() -> str:
    rm = (ROOT / "setisearch/README.md").read_text(encoding="utf-8")
    cs = (ROOT / "setisearch/CONTINUE_SETI.md").read_text(encoding="utf-8")
    ac = json.loads((ROOT / "SETI_ACTIVE_CONTINUATION.json").read_text(encoding="utf-8"))
    assert "| **67. Spor N61" in rm
    assert "78. **Spor N61" in cs and REPORT_NAME in cs
    assert ac.get("phase") == "SPOR_N61"
    s = ac.get("n61_hip117542_deep_forensics_summary", {})
    assert s.get("unresolved_eti_count") == 0 and s.get("combined_union_unique_stars_total") == 1403
    git_dir = str(ROOT / "setisearch")
    st = subprocess.run(["git", "-C", git_dir, "status", "--porcelain"], capture_output=True, text=True, check=False)
    assert st.returncode == 0 and st.stdout.strip() == ""
    ahead = subprocess.run(["git", "-C", git_dir, "rev-list", "--left-right", "--count", "origin/main...HEAD"], capture_output=True, text=True, check=False)
    assert ahead.returncode == 0 and ahead.stdout.strip() == "0\t0"
    return "README.md (row 67), CONTINUE_SETI.md (item 78), SETI_ACTIVE_CONTINUATION.json updated; git synced 0/0 vs origin/main"


def check_12_nonrecursive_prior_regressions() -> str:
    checks = [
        (ROOT / "analysis_workspace/work_n60_20261223_parkes_uwl_100star_south_sub1pct_waterhole_radio/scripts/audit_n60_release.py", "N60"),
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
        assert len(fn_names) == 9
        for fn_name in fn_names:
            getattr(mod, fn_name)()
    n37_s3 = json.loads((ROOT / "analysis_workspace/work_n37_20261204_gbt_cxband_4_11ghz_subms_info_pulse/results/N37_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    assert n37_s3.get("external_contacts") == 0 and n37_s3.get("unresolved_eti_count") == 0
    return "Non-recursive immutable N60..N45 (check_01-08,10) & N37 JSON intact"


def main() -> int:
    checks = [
        ("N61_01", check_01_blind_locks),
        ("N61_02", check_02_manifest_integrity),
        ("N61_03", check_03_production_hygiene),
        ("N61_04", check_04_f6_calibration),
        ("N61_05", check_05_stage3_verdict_and_milestones),
        ("N61_06", check_06_beta_ppf_recomputation),
        ("N61_07", check_07_figures_and_visual_review),
        ("N61_08", check_08_reports_byte_identical),
        ("N61_09", check_09_manifest_sha256),
        ("N61_10", check_10_mirror_and_zip),
        ("N61_11", check_11_repo_docs_and_git_sync),
        ("N61_12", check_12_nonrecursive_prior_regressions),
    ]
    passed = 0
    for gid, fn in checks:
        msg = fn()
        print(f"PASS [{gid}] {msg}", flush=True)
        passed += 1
    print(f"N61_HIP117542_PARKES_UWL_FORENSICS_AUDIT: {passed}/{len(checks)} PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
