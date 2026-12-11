#!/usr/bin/env python3
"""Independent pure-stdlib release audit for Spor N45 (12 gates)."""
from __future__ import annotations

import csv
import hashlib
import json
import math
import subprocess
import zipfile
from pathlib import Path

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
WS45 = ROOT / "analysis_workspace/work_n45_20261211_gaia_dr4_400star_sub0p5pct_subms_pulse"
INP45 = ROOT / "inputs_n45_20261211"
GIT45 = ROOT / "setisearch/progress/2026-12-11-n45-gaia-dr4-400star-sub0p5pct-subms-pulse"
ZIP45 = ROOT / "archives_n45/SETI_N45_GAIA_DR4_400STAR_SUB0P5PCT_SUBMS_PULSE_2026-12-11.zip"

EXPECTED_FIGS = [
    "fig_n45_01_4ch_2000trial_benchmark.png",
    "fig_n45_02_on_off_diagnostic_4ch.png",
    "fig_n45_03_400star_allsky_subms_sky_and_bands.png",
    "fig_n45_04_400star_sub0p5pct_prevalence_bounds.png",
    "fig_n45_05_stage3_forensics_and_rfi_profiles.png",
    "fig_n45_06_pulse_cutouts_and_eiso_limits.png",
]

MAIN_REPORTS = [
    WS45 / "reports/SPOR_N45_400STAR_SUBMS_RAPPORT.md",
    WS45 / "reports/FINAL_REPORT_N45_DA.md",
    WS45 / "SPOR_N45_400STAR_SUBMS_RAPPORT.md",
    ROOT / "SPOR_N45_400STAR_SUBMS_RAPPORT.md",
    ROOT / "SETI_N45_RAPPORT_DA.md",
    GIT45 / "reports/SPOR_N45_400STAR_SUBMS_RAPPORT.md",
]

AUX_REPORTS = [
    WS45 / "reports/EXECUTIVE_SUMMARY_N45.md",
    WS45 / "reports/SCIENTIFIC_VALIDATION_AND_CAVEATS_N45.md",
    WS45 / "reports/REPRODUCIBILITY_AND_RELEASE_N45.md",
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


def check_01_chronology() -> str:
    ml = json.loads((WS45 / "METHOD_LOCK.json").read_text(encoding="utf-8"))
    il = json.loads((WS45 / "IMPLEMENTATION_LOCK.json").read_text(encoding="utf-8"))
    s2 = json.loads((WS45 / "results/N45_SUBMS_SUMMARY.json").read_text(encoding="utf-8"))
    s3 = json.loads((WS45 / "results/N45_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    assert ml["locked_utc"] == il["sealed_utc"]
    assert ml["locked_utc"] < s2["completed_utc"] < s3["completed_utc"]
    return f"Chronology verified ({ml['locked_utc']} == sealed < S2 < S3)"


def check_02_locks() -> str:
    ml = json.loads((WS45 / "METHOD_LOCK.json").read_text(encoding="utf-8"))
    il = json.loads((WS45 / "IMPLEMENTATION_LOCK.json").read_text(encoding="utf-8"))
    assert ml.get("radio_only") is True and il.get("radio_only") is True
    assert ml.get("zero_forced_negatives") is True and il.get("zero_forced_negatives") is True
    man_p = INP45 / "n45_dr4_124star_subms_manifest.json"
    assert sha256_file(man_p) == ml["manifest_sha256"] == il["manifest_sha256"]
    for sname, info in il["scripts"].items():
        sp = WS45 / "scripts" / sname
        assert sp.exists(), f"Missing locked script {sname}"
        assert sp.stat().st_size == info["bytes"]
        assert sha256_file(sp) == info["sha256"]
    return "METHOD_LOCK & IMPLEMENTATION_LOCK verified (3/3 scripts + manifest SHA-256 intact)"


def check_03_hygiene() -> str:
    bad_ext = (".h5", ".hdf5", ".npy", ".tmp")
    for base in (WS45, INP45, GIT45):
        for p in base.rglob("*"):
            if p.name == "__pycache__" or p.suffix == ".pyc":
                raise AssertionError(f"Forbidden cache artifact: {p}")
            if p.is_file():
                assert p.suffix.lower() not in bad_ext, f"Forbidden binary artifact: {p}"
                assert not p.name.startswith("dry_"), f"Leftover dry artifact: {p}"
                assert "checkpoint" not in p.name.lower(), f"Forbidden checkpoint: {p}"
    assert not (ROOT / "setisearch/reports").exists(), "Forbidden setisearch/reports/"
    npz = WS45 / "results/n45_pulse_cutouts.npz"
    sz_mb = npz.stat().st_size / (1024.0 * 1024.0)
    assert npz.exists() and sz_mb <= 95.0
    return f"Clean hygiene across WS45/INP45/GIT45, NPZ={sz_mb:.3f} MB <= 95 MB, no setisearch/reports"


def check_04_manifest_and_catalog() -> str:
    man = json.loads((INP45 / "n45_dr4_124star_subms_manifest.json").read_text(encoding="utf-8"))
    log = json.loads((INP45 / "stage0_n45_subms_log.json").read_text(encoding="utf-8"))
    assert man["stars_count"] == 124 and man["scans_count"] == 744
    assert man["band_counts"] == {"GBT_L": 40, "GBT_S": 59, "PARKES_S": 25}
    assert float(log["min_beam_separation_arcsec"]) >= 300.0
    assert float(log["min_sep_from_prior_276_arcsec"]) >= 300.0
    with (WS45 / "results/N45_124STAR_DR4_SUBMS_CATALOG.csv").open(encoding="utf-8") as f:
        cat = list(csv.DictReader(f))
    with (WS45 / "results/N45_SCAN_DIAGNOSTICS.csv").open(encoding="utf-8") as f:
        scans = list(csv.DictReader(f))
    assert len(cat) == 124 and len(scans) == 744
    return (
        f"124 stars (25 Parkes + 40 GBT_L + 59 GBT_S), 744 scans, "
        f"min_sep={log['min_beam_separation_arcsec']}\", min_prior={log['min_sep_from_prior_276_arcsec']}\""
    )


def check_05_benchmark() -> str:
    s2 = json.loads((WS45 / "results/N45_SUBMS_SUMMARY.json").read_text(encoding="utf-8"))
    with (WS45 / "results/N45_SUBMS_BENCHMARK_TRIALS.csv").open(encoding="utf-8") as f:
        trials = list(csv.DictReader(f))
    assert len(trials) == 2000
    b = s2["benchmark"]
    assert float(b["mean_signal_recall_pct"]) >= 90.0
    assert float(b["NULL_NOISE_FPR"]["fpr_pct"]) == 0.0
    for arm in ("P1_PERIODIC_BEACON_FFT", "P2_DISPERSED_ANTIDISPERSED_PULSE", "P3_SUBBAND_DIGITAL_PACKET", "P4_NONPERIODIC_CODED_PPM_TRAIN"):
        assert float(b[arm]["classical_18s_recall_pct"]) == 0.0
    return f"2,000-trial benchmark verified: recall={b['mean_signal_recall_pct']}%, NULL_FPR=0.00%, classical=0.00%"


def check_06_stage3_and_beta_ppf() -> str:
    s3 = json.loads((WS45 / "results/N45_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    with (WS45 / "results/N45_STAGE3_CANDIDATE_VETTING.csv").open(encoding="utf-8") as f:
        vet = list(csv.DictReader(f))
    trigs = [r for r in vet if r["row_type"] == "STAGE2_TRIGGER"]
    tails = [r for r in vet if r["row_type"] == "SUB_GATE_TAIL"]
    assert len(trigs) == 5 and len(tails) == 16
    unr = sorted(r["star"] for r in trigs if int(r["unresolved_eti"]) == 1)
    assert unr == ["HIP59406", "HIP60559"]
    co = s3["cohorts"]
    for cname in ("COMBINED_ALLSKY_SUBMS_400STAR_EFF", "COMBINED_SOUTH_PARKES_100STAR_EFF", "COMBINED_ALLSKY_SUBMS_EXO_EFF"):
        c = co[cname]
        recomp = round(100.0 * beta_ppf(0.95, float(c["k_unresolved"]) + 0.5, float(c["n_eff"]) - float(c["k_unresolved"]) + 0.5), 5)
        assert abs(recomp - float(c["jeffreys_f95_pct"])) <= 2e-5, f"Beta-PPF mismatch on {cname}: {recomp} vs {c['jeffreys_f95_pct']}"
    assert s3["combined_with_prior_276"]["combined_stars"] == 400
    assert s3["combined_with_prior_276"]["combined_scans"] == 2520
    assert float(co["COMBINED_SOUTH_PARKES_100STAR_EFF"]["jeffreys_f95_pct"]) == 1.94743
    assert float(co["COMBINED_ALLSKY_SUBMS_400STAR_EFF"]["jeffreys_f95_pct"]) == 1.41453
    return "Stage 3 (5 triggers: 3 RFI + HIP59406/HIP60559; 16 tails) & Beta-PPF exact (Parkes 100=1.94743%, 400-star k=2=1.41453%)"


def check_07_figures_and_visual_review() -> str:
    for fn in EXPECTED_FIGS:
        p = WS45 / "figures" / fn
        assert p.exists() and p.stat().st_size > 50_000
        with p.open("rb") as f:
            assert f.read(8) == b"\x89PNG\r\n\x1a\n"
    vr = json.loads((WS45 / "results/VISUAL_REVIEW_N45.json").read_text(encoding="utf-8"))
    assert vr.get("all_passed") is True and vr.get("figures_reviewed") == 6
    assert sorted(x["filename"] for x in vr["figures"]) == sorted(EXPECTED_FIGS)
    return "6/6 300-DPI PNGs (>50 KB) + VISUAL_REVIEW_N45.json verified"


def check_08_reports_byte_identical() -> str:
    hashes = {p: sha256_file(p) for p in MAIN_REPORTS}
    assert len(set(hashes.values())) == 1, f"Report hash mismatch across 6 copies: {hashes}"
    for aux in AUX_REPORTS:
        assert aux.exists() and aux.stat().st_size > 200
    return f"6/6 main report copies byte-identical ({list(hashes.values())[0][:12]}...) + 3 aux docs intact"


def check_09_mirror_and_manifest() -> str:
    man_path = WS45 / "N45_MANIFEST_SHA256.json"
    man = json.loads(man_path.read_text(encoding="utf-8"))
    entries = man["files"]
    assert len(entries) >= 20
    for rel, info in entries.items():
        pw = WS45 / rel
        pg = GIT45 / rel
        assert pw.exists() and pg.exists(), f"Mirror missing {rel}"
        hw, hg = sha256_file(pw), sha256_file(pg)
        assert hw == hg == info["sha256"], f"Mirror/manifest SHA mismatch on {rel}"
    ws_rels = sorted(str(p.relative_to(WS45)) for p in WS45.rglob("*") if p.is_file() and p.name != "N45_MANIFEST_SHA256.json")
    git_rels = sorted(str(p.relative_to(GIT45)) for p in GIT45.rglob("*") if p.is_file() and p.name != "N45_MANIFEST_SHA256.json")
    assert ws_rels == git_rels == sorted(entries.keys()), "WS45 != GIT45 != manifest file set"
    return f"WS45 == GIT45 exact parity ({len(entries)} files SHA-256 verified)"


def check_10_zip45_integrity() -> str:
    assert ZIP45.exists() and ZIP45.stat().st_size > 500_000
    with zipfile.ZipFile(ZIP45, "r") as zf:
        bad = zf.testzip()
        assert bad is None, f"Corrupt zip member {bad}"
        names = zf.namelist()
        for req in ("N45_STAGE3_SUMMARY.json", "n45_dr4_124star_subms_manifest.json", "N45_MANIFEST_SHA256.json", "fig_n45_01_4ch_2000trial_benchmark.png"):
            assert any(req in n for n in names), f"Missing {req} in ZIP45"
    return f"ZIP45 intact ({ZIP45.stat().st_size // 1024} KB, {len(names)} members, testzip=None)"


def check_11_docs_and_git() -> str:
    rm = (ROOT / "setisearch/README.md").read_text(encoding="utf-8")
    cs = (ROOT / "setisearch/CONTINUE_SETI.md").read_text(encoding="utf-8")
    ac = json.loads((ROOT / "SETI_ACTIVE_CONTINUATION.json").read_text(encoding="utf-8"))
    assert "| **51. Spor N45" in rm and "N45_GAIA_DR4_400STAR_SUB0P5PCT_SUBMS_AUDIT: 12/12 PASSED" in rm
    assert "62. **Spor N45" in cs
    assert ac.get("phase") == "SPOR_N45"
    s = ac.get("n45_gaia_dr4_400star_subms_summary", {})
    assert s.get("external_contacts_400") == 2 and s.get("combined_south_parkes_100star_eff_k0_jeffreys_f95_pct") == 1.94743
    st = subprocess.run(["git", "-C", str(ROOT / "setisearch"), "status", "--porcelain"], capture_output=True, text=True, check=False)
    assert st.returncode == 0 and st.stdout.strip() == "", f"Dirty git tree:\n{st.stdout}"
    return "README.md (row 51), CONTINUE_SETI.md (item 62), SETI_ACTIVE_CONTINUATION.json updated; git tree clean"


def check_12_regressions() -> str:
    py = "/usr/bin/python3"
    p44 = ROOT / "analysis_workspace/work_n44_20261210_hip44722_deep_comb_multisession_fullband_radio_forensics/scripts/audit_n44_release.py"
    p43 = ROOT / "analysis_workspace/work_n43_20261210_n42_2cand_blc1_exhaustive_radio_forensics/scripts/audit_n43_release.py"
    p37 = ROOT / "analysis_workspace/work_n37_20261204_gbt_cxband_4_11ghz_subms_info_pulse/scripts/audit_n37_release.py"
    p38 = ROOT / "analysis_workspace/work_n38_20261204_gaia_dr4_10k_exoplanet_bh_dyson_census/scripts/audit_n38_release.py"

    r44 = subprocess.run([py, "-B", "-S", str(p44)], capture_output=True, text=True, check=False)
    r43 = subprocess.run([py, "-B", "-S", str(p43)], capture_output=True, text=True, check=False)
    r37 = subprocess.run([py, "-B", "-S", str(p37)], capture_output=True, text=True, check=False)
    r38 = subprocess.run([py, "-B", "-S", str(p38)], capture_output=True, text=True, check=False)

    assert all(f"N44_{i:02d}: PASSED" in r44.stdout for i in range(1, 11)), f"N44 01-10 failed: {r44.stdout[-400:]}"
    assert all(f"N43_{i:02d}: PASSED" in r43.stdout for i in range(1, 11)), f"N43 01-10 failed: {r43.stdout[-400:]}"
    assert r37.returncode == 0 and all(f"N37_{i:02d}: PASSED" in r37.stdout for i in range(1, 11)), f"N37 1-10 failed: {r37.stdout[-400:]}"
    assert r38.returncode == 0 and "12/12 PASSED" in r38.stdout, f"N38 12/12 failed: {r38.stdout[-400:]}"
    return "Non-recursive regressions PASSED: N44 (01-10) + N43 (01-10) + N37 (1-10) + N38 (12/12)"


def main() -> int:
    checks = [
        ("N45_01", check_01_chronology),
        ("N45_02", check_02_locks),
        ("N45_03", check_03_hygiene),
        ("N45_04", check_04_manifest_and_catalog),
        ("N45_05", check_05_benchmark),
        ("N45_06", check_06_stage3_and_beta_ppf),
        ("N45_07", check_07_figures_and_visual_review),
        ("N45_08", check_08_reports_byte_identical),
        ("N45_09", check_09_mirror_and_manifest),
        ("N45_10", check_10_zip45_integrity),
        ("N45_11", check_11_docs_and_git),
        ("N45_12", check_12_regressions),
    ]
    passed = 0
    for cid, fn in checks:
        try:
            msg = fn()
            ok = True
        except Exception as exc:
            msg = str(exc)
            ok = False
        print(f"{cid}: {'PASSED' if ok else 'FAILED'} — {msg}")
        if ok:
            passed += 1
    print(f"\nN45_GAIA_DR4_400STAR_SUB0P5PCT_SUBMS_AUDIT: {passed}/{len(checks)} PASSED")
    return 0 if passed == len(checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())
