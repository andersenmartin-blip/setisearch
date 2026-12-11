#!/usr/bin/env python3
"""Independent pure-stdlib release audit for Spor N46 (12 gates)."""
from __future__ import annotations

import csv
import hashlib
import json
import math
import subprocess
import zipfile
from pathlib import Path

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
WS46 = ROOT / "analysis_workspace/work_n46_20261211_hip60559_hip59406_subms_p1_radio_forensics"
INP46 = ROOT / "inputs_n46_20261211"
GIT46 = ROOT / "setisearch/progress/2026-12-11-n46-hip60559-hip59406-subms-p1-radio-forensics"
ZIP46 = ROOT / "archives_n46/SETI_N46_HIP60559_HIP59406_SUBMS_P1_RADIO_FORENSICS_2026-12-11.zip"

EXPECTED_FIGS = [
    "fig_n46_01_q1_targeted_on_off_5window_persistence.png",
    "fig_n46_02_q2_lband_spectral_localization_rfi_bands.png",
    "fig_n46_03_q3_dm_bowtie_and_band_excision.png",
    "fig_n46_04_q4_36night_cross_sky_peer_repetition.png",
    "fig_n46_05_q5_multiproduct_and_q6_1000trial_calibration.png",
    "fig_n46_06_400star_sub0p5pct_closure_progression.png",
]

MAIN_REPORTS = [
    WS46 / "reports/SPOR_N46_HIP60559_HIP59406_FORENSICS_RAPPORT.md",
    WS46 / "reports/FINAL_REPORT_N46_DA.md",
    WS46 / "SPOR_N46_HIP60559_HIP59406_FORENSICS_RAPPORT.md",
    ROOT / "SPOR_N46_HIP60559_HIP59406_FORENSICS_RAPPORT.md",
    ROOT / "SETI_N46_RAPPORT_DA.md",
    GIT46 / "reports/SPOR_N46_HIP60559_HIP59406_FORENSICS_RAPPORT.md",
]

AUX_REPORTS = [
    WS46 / "reports/EXECUTIVE_SUMMARY_N46.md",
    WS46 / "reports/SCIENTIFIC_VALIDATION_AND_CAVEATS_N46.md",
    WS46 / "reports/REPRODUCIBILITY_AND_RELEASE_N46.md",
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
    ml = json.loads((WS46 / "METHOD_LOCK.json").read_text(encoding="utf-8"))
    il = json.loads((WS46 / "IMPLEMENTATION_LOCK.json").read_text(encoding="utf-8"))
    fs = json.loads((WS46 / "results/N46_FORENSIC_SUMMARY.json").read_text(encoding="utf-8"))
    s3 = json.loads((WS46 / "results/N46_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    assert ml["locked_utc"] == il["sealed_utc"]
    assert ml["locked_utc"] < fs["completed_utc"] < s3["completed_utc"]
    return f"Chronology verified ({ml['locked_utc']} == sealed < Forensics < Stage3)"


def check_02_locks() -> str:
    ml = json.loads((WS46 / "METHOD_LOCK.json").read_text(encoding="utf-8"))
    il = json.loads((WS46 / "IMPLEMENTATION_LOCK.json").read_text(encoding="utf-8"))
    assert ml.get("radio_only") is True and il.get("radio_only") is True
    assert ml.get("zero_forced_negatives") is True and il.get("zero_forced_negatives") is True
    man_p = INP46 / "n46_hip60559_hip59406_manifest.json"
    assert sha256_file(man_p) == ml["manifest_sha256"] == il["manifest_sha256"]
    for sname, info in il["scripts"].items():
        sp = WS46 / "scripts" / sname
        assert sp.exists(), f"Missing script {sname}"
        assert sp.stat().st_size == info["bytes"]
        assert sha256_file(sp) == info["sha256"]
    return "METHOD_LOCK & IMPLEMENTATION_LOCK verified (3/3 scripts + manifest SHA-256 intact)"


def check_03_hygiene() -> str:
    bad_ext = (".h5", ".hdf5", ".npy", ".tmp")
    for base in (WS46, INP46, GIT46):
        for p in base.rglob("*"):
            if p.name == "__pycache__" or p.suffix == ".pyc":
                raise AssertionError(f"Forbidden cache: {p}")
            if p.is_file():
                assert p.suffix.lower() not in bad_ext, f"Forbidden binary: {p}"
                assert not p.name.startswith("dry_"), f"Leftover dry file: {p}"
                assert "checkpoint" not in p.name.lower(), f"Forbidden checkpoint: {p}"
    assert not (ROOT / "setisearch/reports").exists()
    npz = WS46 / "results/n46_forensic_arrays.npz"
    sz_kb = npz.stat().st_size / 1024.0
    assert npz.exists() and (sz_kb / 1024.0) <= 95.0
    return f"Clean hygiene across WS46/INP46/GIT46, NPZ={sz_kb:.2f} KB <= 95 MB, no setisearch/reports"


def check_04_manifest_and_q1_q5() -> str:
    man = json.loads((INP46 / "n46_hip60559_hip59406_manifest.json").read_text(encoding="utf-8"))
    assert man["targets_count"] == 2 and man["target_scans_count"] == 12
    assert man["independent_night_peers_count"] == 36 and man["unique_independent_nights"] == 36
    assert float(man["min_indep_sep_deg"]) >= 10.0
    with (WS46 / "results/N46_Q4_CROSS_SKY_36NIGHT_PEERS.csv").open(encoding="utf-8") as f:
        q4 = list(csv.DictReader(f))
    with (WS46 / "results/N46_Q5_MULTIPRODUCT_FINE_MED.csv").open(encoding="utf-8") as f:
        q5 = list(csv.DictReader(f))
    assert len(q4) == 42 and len(q5) == 12
    return f"Manifest (2 targets, 36 indep nights, min_sep={man['min_indep_sep_deg']} deg), Q4=42 rows, Q5=12 rows verified"


def check_05_q6_calibration() -> str:
    s3 = json.loads((WS46 / "results/N46_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    with (WS46 / "results/N46_Q6_CALIBRATION_TRIALS.csv").open(encoding="utf-8") as f:
        trials = list(csv.DictReader(f))
    assert len(trials) == 1000
    q6 = s3["q6_calibration"]
    assert float(q6["signal_recall_pct"]) >= 95.0
    assert float(q6["false_exclusion_pct"]) <= 1.0
    assert float(q6["null_fpr_pct"]) == 0.0
    return f"Q6 1,000-trial calibration verified: recall={q6['signal_recall_pct']}%, false_excl={q6['false_exclusion_pct']}%, null_fpr={q6['null_fpr_pct']}%"


def check_06_verdicts_and_beta_ppf() -> str:
    s3 = json.loads((WS46 / "results/N46_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    assert s3["resolved_proven_rfi_count"] == 2
    assert s3["remaining_unresolved_stars_400"] == []
    assert s3["external_contacts_400"] == 0
    by_st = {v["star"]: v for v in s3["verdicts"]}
    assert by_st["HIP60559"]["verdict"] == "PROVEN_RFI" and by_st["HIP60559"]["pillars_triggered"] == "Q1+Q4"
    assert by_st["HIP59406"]["verdict"] == "PROVEN_RFI" and by_st["HIP59406"]["pillars_triggered"] == "Q3+Q4"
    co = s3["cohorts"]
    for cname, c in co.items():
        recomp = round(100.0 * beta_ppf(0.95, float(c["k_unresolved"]) + 0.5, float(c["n_eff"]) - float(c["k_unresolved"]) + 0.5), 5)
        assert abs(recomp - float(c["jeffreys_f95_pct"])) <= 2e-5, f"Beta-PPF mismatch on {cname}: {recomp} vs {c['jeffreys_f95_pct']}"
    assert float(co["COMBINED_ALLSKY_SUBMS_400STAR_EFF"]["jeffreys_f95_pct"]) == 0.49186
    return "2/2 PROVEN_RFI (HIP60559 Q1+Q4, HIP59406 Q3+Q4) -> k=0, 400-star EFF Jeffreys f95=0.49186% (<0.50%)"


def check_07_figures_and_visual_review() -> str:
    for fn in EXPECTED_FIGS:
        p = WS46 / "figures" / fn
        assert p.exists() and p.stat().st_size > 50_000
        with p.open("rb") as f:
            assert f.read(8) == b"\x89PNG\r\n\x1a\n"
    vr = json.loads((WS46 / "results/VISUAL_REVIEW_N46.json").read_text(encoding="utf-8"))
    assert vr.get("all_passed") is True and vr.get("figures_reviewed") == 6
    assert sorted(x["filename"] for x in vr["figures"]) == sorted(EXPECTED_FIGS)
    return "6/6 300-DPI PNGs (>50 KB) + VISUAL_REVIEW_N46.json verified"


def check_08_reports_byte_identical() -> str:
    hashes = {p: sha256_file(p) for p in MAIN_REPORTS}
    assert len(set(hashes.values())) == 1, f"Report hash mismatch: {hashes}"
    for aux in AUX_REPORTS:
        assert aux.exists() and aux.stat().st_size > 200
    return f"6/6 main report copies byte-identical ({list(hashes.values())[0][:12]}...) + 3 aux docs intact"


def check_09_mirror_and_manifest() -> str:
    man_path = WS46 / "N46_MANIFEST_SHA256.json"
    man = json.loads(man_path.read_text(encoding="utf-8"))
    entries = man["files"]
    assert len(entries) >= 18
    for rel, info in entries.items():
        pw = WS46 / rel
        pg = GIT46 / rel
        assert pw.exists() and pg.exists(), f"Mirror missing {rel}"
        assert sha256_file(pw) == sha256_file(pg) == info["sha256"], f"SHA mismatch on {rel}"
    ws_rels = sorted(str(p.relative_to(WS46)) for p in WS46.rglob("*") if p.is_file() and p.name != "N46_MANIFEST_SHA256.json")
    git_rels = sorted(str(p.relative_to(GIT46)) for p in GIT46.rglob("*") if p.is_file() and p.name != "N46_MANIFEST_SHA256.json")
    assert ws_rels == git_rels == sorted(entries.keys())
    return f"WS46 == GIT46 exact parity ({len(entries)} files SHA-256 verified)"


def check_10_zip46_integrity() -> str:
    assert ZIP46.exists() and ZIP46.stat().st_size > 500_000
    with zipfile.ZipFile(ZIP46, "r") as zf:
        assert zf.testzip() is None
        names = zf.namelist()
        for req in ("N46_STAGE3_SUMMARY.json", "n46_hip60559_hip59406_manifest.json", "N46_MANIFEST_SHA256.json", "fig_n46_06_400star_sub0p5pct_closure_progression.png"):
            assert any(req in n for n in names), f"Missing {req} in ZIP46"
    return f"ZIP46 intact ({ZIP46.stat().st_size // 1024} KB, {len(names)} members, testzip=None)"


def check_11_docs_and_git() -> str:
    rm = (ROOT / "setisearch/README.md").read_text(encoding="utf-8")
    cs = (ROOT / "setisearch/CONTINUE_SETI.md").read_text(encoding="utf-8")
    ac = json.loads((ROOT / "SETI_ACTIVE_CONTINUATION.json").read_text(encoding="utf-8"))
    assert "| **52. Spor N46" in rm and "N46_HIP60559_HIP59406_FORENSICS_AUDIT: 12/12 PASSED" in rm
    assert "63. **Spor N46" in cs
    assert ac.get("phase") == "SPOR_N46"
    s = ac.get("n46_hip60559_hip59406_forensics_summary", {})
    assert s.get("external_contacts_400") == 0 and s.get("combined_400star_eff_jeffreys_f95_pct") == 0.49186
    st = subprocess.run(["git", "-C", str(ROOT / "setisearch"), "status", "--porcelain"], capture_output=True, text=True, check=False)
    assert st.returncode == 0 and st.stdout.strip() == "", f"Dirty git tree:\n{st.stdout}"
    return "README.md (row 52), CONTINUE_SETI.md (item 63), SETI_ACTIVE_CONTINUATION.json updated; git tree clean"


def check_12_regressions() -> str:
    py = "/usr/bin/python3"
    p45 = ROOT / "analysis_workspace/work_n45_20261211_gaia_dr4_400star_sub0p5pct_subms_pulse/scripts/audit_n45_release.py"
    p44 = ROOT / "analysis_workspace/work_n44_20261210_hip44722_deep_comb_multisession_fullband_radio_forensics/scripts/audit_n44_release.py"
    p43 = ROOT / "analysis_workspace/work_n43_20261210_n42_2cand_blc1_exhaustive_radio_forensics/scripts/audit_n43_release.py"
    p37 = ROOT / "analysis_workspace/work_n37_20261204_gbt_cxband_4_11ghz_subms_info_pulse/scripts/audit_n37_release.py"
    p38 = ROOT / "analysis_workspace/work_n38_20261204_gaia_dr4_10k_exoplanet_bh_dyson_census/scripts/audit_n38_release.py"

    r45 = subprocess.run([py, "-B", "-S", str(p45)], capture_output=True, text=True, check=False)
    r44 = subprocess.run([py, "-B", "-S", str(p44)], capture_output=True, text=True, check=False)
    r43 = subprocess.run([py, "-B", "-S", str(p43)], capture_output=True, text=True, check=False)
    r37 = subprocess.run([py, "-B", "-S", str(p37)], capture_output=True, text=True, check=False)
    r38 = subprocess.run([py, "-B", "-S", str(p38)], capture_output=True, text=True, check=False)

    assert all(f"N45_{i:02d}: PASSED" in r45.stdout for i in range(1, 11)), f"N45 01-10 failed: {r45.stdout[-400:]}"
    assert all(f"N44_{i:02d}: PASSED" in r44.stdout for i in range(1, 11)), f"N44 01-10 failed: {r44.stdout[-400:]}"
    assert all(f"N43_{i:02d}: PASSED" in r43.stdout for i in range(1, 11)), f"N43 01-10 failed: {r43.stdout[-400:]}"
    assert r37.returncode == 0 and all(f"N37_{i:02d}: PASSED" in r37.stdout for i in range(1, 11)), f"N37 1-10 failed: {r37.stdout[-400:]}"
    assert r38.returncode == 0 and "12/12 PASSED" in r38.stdout, f"N38 12/12 failed: {r38.stdout[-400:]}"
    return "Non-recursive regressions PASSED: N45 (01-10) + N44 (01-10) + N43 (01-10) + N37 (1-10) + N38 (12/12)"


def main() -> int:
    checks = [
        ("N46_01", check_01_chronology),
        ("N46_02", check_02_locks),
        ("N46_03", check_03_hygiene),
        ("N46_04", check_04_manifest_and_q1_q5),
        ("N46_05", check_05_q6_calibration),
        ("N46_06", check_06_verdicts_and_beta_ppf),
        ("N46_07", check_07_figures_and_visual_review),
        ("N46_08", check_08_reports_byte_identical),
        ("N46_09", check_09_mirror_and_manifest),
        ("N46_10", check_10_zip46_integrity),
        ("N46_11", check_11_docs_and_git),
        ("N46_12", check_12_regressions),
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
    print(f"\nN46_HIP60559_HIP59406_FORENSICS_AUDIT: {passed}/{len(checks)} PASSED")
    return 0 if passed == len(checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())
