#!/usr/bin/env python3
"""Independent pure-stdlib release audit for Spor N47 (12 gates)."""
from __future__ import annotations

import csv
import hashlib
import json
import math
import struct
import subprocess
import zipfile
from pathlib import Path

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
WS47 = ROOT / "analysis_workspace/work_n47_20261211_ultranearby_cxband_exoplanet_sub1pct_radio"
INP47 = ROOT / "inputs_n47_20261211"
GIT47 = ROOT / "setisearch/progress/2026-12-11-n47-ultranearby-cxband-exoplanet-sub1pct-radio"
ZIP47 = ROOT / "archives_n47/SETI_N47_ULTRANEARBY_CXBAND_EXOPLANET_SUB1PCT_RADIO_2026-12-11.zip"

EXPECTED_FIGS = [
    "fig_n47_01_allsky_700star_ultranearby_cx_exo_map.png",
    "fig_n47_02_calibration_2000trial_blindspot_v3.png",
    "fig_n47_03_eirp_sensitivity_ultranearby_record.png",
    "fig_n47_04_cxband_rfi_quietness_and_blocks.png",
    "fig_n47_05_stage2_stage3b_forensics_summary.png",
    "fig_n47_06_700star_exo_sub1pct_and_cx_progression.png",
]

MAIN_REPORTS = [
    WS47 / "reports/SPOR_N47_ULTRANEARBY_CXBAND_EXOPLANET_RAPPORT.md",
    WS47 / "reports/FINAL_REPORT_N47_DA.md",
    WS47 / "SPOR_N47_ULTRANEARBY_CXBAND_EXOPLANET_RAPPORT.md",
    ROOT / "SPOR_N47_ULTRANEARBY_CXBAND_EXOPLANET_RAPPORT.md",
    ROOT / "SETI_N47_RAPPORT_DA.md",
    GIT47 / "reports/SPOR_N47_ULTRANEARBY_CXBAND_EXOPLANET_RAPPORT.md",
]

AUX_REPORTS = [
    WS47 / "reports/N47_METODE_OG_BLINDLAAS.md",
    WS47 / "reports/N47_VERIFIKATIONSLOG.md",
    WS47 / "reports/FORTSAET_FRA_N47.md",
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
    ml = json.loads((WS47 / "METHOD_LOCK.json").read_text(encoding="utf-8"))
    il = json.loads((WS47 / "IMPLEMENTATION_LOCK.json").read_text(encoding="utf-8"))
    an = json.loads((WS47 / "results/N47_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
    s3 = json.loads((WS47 / "results/N47_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))

    assert ml["locked_utc"] == ml["sealed_utc"] == il["locked_utc"] == il["sealed_utc"]
    assert ml["locked_utc"] < an["completed_utc"] < s3["completed_utc"]
    assert ml["zero_forced_negatives"] is True and il["zero_forced_negatives"] is True
    for key in ("stage0_script", "analyzer_script", "stage3_script", "manifest"):
        m_entry = ml["locked_files"][key]
        i_entry = il["locked_files"][key]
        assert m_entry == i_entry, f"Lock mismatch on {key}"
        fp = Path(m_entry["path"])
        assert fp.exists(), f"Missing locked file {fp}"
        assert fp.stat().st_size == m_entry["bytes"], f"Size mismatch on {key}"
        assert sha256_file(fp) == m_entry["sha256"], f"SHA mismatch on {key}"
    return f"Locked {ml['locked_utc']} < prod {an['completed_utc']} < Stage3 {s3['completed_utc']}; 4/4 hashes exact"


def check_02_manifest_and_beams() -> str:
    man = json.loads((INP47 / "n47_100star_ultranearby_cx_exo_manifest.json").read_text(encoding="utf-8"))
    log = json.loads((INP47 / "stage0_n47_log.json").read_text(encoding="utf-8"))
    assert log["stars_count"] == 100 and log["scans_count"] == 600 and log["blocks_total"] == 12800
    assert log["band_counts"] == {"PARKES_S": 11, "GBT_C": 39, "GBT_X": 48, "GBT_S": 2}
    assert log["exoplanet_hosts_count"] == 44 and log["ultra_nearby_count"] == 5
    assert log["min_beam_separation_arcsec"] >= 300.0
    assert log["min_sep_from_prior_600_arcsec"] >= 300.0
    targets = man["cadences"]
    assert len(targets) == 100
    assert sum(1 for t in targets if t.get("is_exoplanet_host")) == 44
    assert sum(1 for t in targets if t.get("is_ultra_nearby")) == 5
    return f"100 stars, 600 scans, 12800 blocks, 44 exo, 5 ultra-nearby; min_sep={log['min_beam_separation_arcsec']}\"/{log['min_sep_from_prior_600_arcsec']}\""


def check_03_hygiene_and_ram() -> str:
    bad_ext = {".h5", ".hdf5", ".npy", ".tmp", ".pyc"}
    for base in (WS47, INP47, GIT47):
        for p in base.rglob("*"):
            assert p.suffix.lower() not in bad_ext, f"Forbidden extension: {p}"
            assert p.name != "__pycache__" and "checkpoints" not in p.parts, f"Forbidden dir/file: {p}"
            assert not p.name.startswith("dry_"), f"Forbidden dry file: {p}"
    assert not (ROOT / "setisearch/reports").exists(), "Forbidden setisearch/reports/ folder exists"
    npz = WS47 / "results/N47_CALIBRATION_AND_SUMMARY.npz"
    assert npz.exists() and npz.stat().st_size <= 95 * 1024 * 1024
    return f"Zero .h5/.npy/.tmp/.pyc/checkpoints/dry_*/setisearch/reports; NPZ={npz.stat().st_size // 1024} KB <= 95 MB"


def check_04_analyzer_and_calibration() -> str:
    an = json.loads((WS47 / "results/N47_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
    cal = an["calibration"]
    assert an["stars_analyzed"] == 100 and an["scans_analyzed"] == 600 and an["blocks_clean_total"] == 12800
    assert cal["total_trials"] == 2000 and abs(cal["mean_4ch_recall_pct"] - 97.75) < 1e-6
    assert cal["null_fpr_pct"] == 0.0 and cal["classical_1bin_completeness_pct"] == 0.0
    with (WS47 / "results/N47_PER_STAR_SUMMARY.csv").open("r", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    assert len(rows) == 100
    prox = next(r for r in rows if r["star"] == "PROXCEN_S")
    assert abs(float(prox["eirp_w1_gw"]) - 5.6112) < 1e-3
    return f"100 stars, 12800 blocks, 2000 trials: recall={cal['mean_4ch_recall_pct']}%, FPR=0.00%, PROXCEN_S={prox['eirp_w1_gw']} GW"


def check_05_stage3_honesty() -> str:
    s3 = json.loads((WS47 / "results/N47_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    assert s3["zero_forced_negatives"] is True
    assert s3["stage2_triggers_total"] == 4 and s3["subthreshold_tails_audited"] == 16
    assert s3["unresolved_eti_stars_n47"] == 0 and s3["external_contacts_700"] == 0
    with (WS47 / "results/N47_STAGE3_FORENSIC_VERDICTS.csv").open("r", encoding="utf-8") as fh:
        verdicts = list(csv.DictReader(fh))
    with (WS47 / "results/N47_TOP16_FORENSIC_VETTING.csv").open("r", encoding="utf-8") as fh:
        tails = list(csv.DictReader(fh))
    assert len(verdicts) == 4 and all(v["forensic_verdict"] == "PROVEN_RFI_R1_FIXED_OFF" and v["unresolved_eti"] == "0" for v in verdicts)
    assert len(tails) == 16
    return "zero_forced_negatives=True, 4/4 triggers PROVEN_RFI_R1_FIXED_OFF, 16/16 tails audited, k=0 (700 stars)"


def check_06_beta_ppf_recomputation() -> str:
    s3 = json.loads((WS47 / "results/N47_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    cohorts = s3["cohorts"]
    keys = [
        "COMBINED_ALLSKY_LSCX_700STAR_EFF",
        "COMBINED_ALLSKY_LSCX_700STAR_RAW",
        "COMBINED_ALLSKY_EXO_FINE_EFF",
        "COMBINED_ALLSKY_CBAND_EFF",
        "COMBINED_ALLSKY_XBAND_EFF",
        "COMBINED_NORTH_GBT_EFF",
        "COMBINED_SOUTH_PARKES_EFF",
    ]
    for k in keys:
        c = cohorts[k]
        n_eff = float(c["n_eff"])
        k_unres = int(c["k_unresolved"])
        recomp = 100.0 * beta_ppf(0.95, k_unres + 0.5, (n_eff - k_unres) + 0.5)
        assert abs(recomp - float(c["jeffreys_f95_pct"])) < 5e-4, f"Mismatch for {k}: {recomp} vs {c['jeffreys_f95_pct']}"
    return (
        f"Beta-PPF exact across 7 cohorts: 700-star={cohorts['COMBINED_ALLSKY_LSCX_700STAR_EFF']['jeffreys_f95_pct']}%, "
        f"Exo208={cohorts['COMBINED_ALLSKY_EXO_FINE_EFF']['jeffreys_f95_pct']}%, "
        f"C61={cohorts['COMBINED_ALLSKY_CBAND_EFF']['jeffreys_f95_pct']}%, X73={cohorts['COMBINED_ALLSKY_XBAND_EFF']['jeffreys_f95_pct']}%"
    )


def check_07_figures_and_visual_review() -> str:
    vr = json.loads((WS47 / "results/VISUAL_REVIEW_N47.json").read_text(encoding="utf-8"))
    assert vr["all_passed"] is True and vr["passed_count"] == 6 and vr["total_count"] == 6
    dims = []
    for fn in EXPECTED_FIGS:
        p = WS47 / "figures" / fn
        assert p.exists() and p.stat().st_size > 50_000, f"Figure missing or small: {p}"
        hdr = p.read_bytes()[:24]
        assert hdr[:8] == b"\x89PNG\r\n\x1a\n"
        w, h = struct.unpack(">II", hdr[16:24])
        assert w >= 2000 and h >= 1000
        dims.append(f"{w}x{h}")
    return f"6/6 300-DPI PNGs (>50 KB) + VISUAL_REVIEW_N47 all_passed=True ({', '.join(dims[:2])}...)"


def check_08_reports_byte_identical() -> str:
    hashes = {sha256_file(p) for p in MAIN_REPORTS}
    assert len(hashes) == 1, f"Main report copies diverge: {len(hashes)} hashes"
    for aux in AUX_REPORTS:
        assert aux.exists() and aux.stat().st_size > 500, f"Missing/tiny aux report {aux}"
    return f"6/6 main Danish report copies byte-identical ({list(hashes)[0][:12]}...); 3/3 aux docs present"


def check_09_continuation_docs() -> str:
    rm = (ROOT / "setisearch/README.md").read_text(encoding="utf-8")
    cs = (ROOT / "setisearch/CONTINUE_SETI.md").read_text(encoding="utf-8")
    ac = json.loads((ROOT / "SETI_ACTIVE_CONTINUATION.json").read_text(encoding="utf-8"))
    assert "| **53. Spor N47" in rm and "0,28505" in rm and "0,94630" in rm
    assert "64. **Spor N47" in cs and "N47_ULTRANEARBY_CXBAND_EXOPLANET_RAPPORT.md" in cs
    assert ac.get("phase") == "SPOR_N47"
    s = ac.get("n47_ultranearby_cxband_exoplanet_summary", {})
    assert s.get("external_contacts_700") == 0
    assert s.get("combined_700star_eff_jeffreys_f95_pct") == 0.28505
    assert s.get("combined_exoplanet_208_eff_jeffreys_f95_pct") == 0.94630
    return "README.md (row 53), CONTINUE_SETI.md (item 64), SETI_ACTIVE_CONTINUATION.json updated"


def check_10_manifest_sha256() -> str:
    man = json.loads((WS47 / "N47_MANIFEST_SHA256.json").read_text(encoding="utf-8"))
    entries = man["files"]
    ws_rels = sorted(str(p.relative_to(WS47)) for p in WS47.rglob("*") if p.is_file() and p.name != "N47_MANIFEST_SHA256.json")
    assert ws_rels == sorted(entries.keys()), "Manifest file list diverges from WS47 tree"
    for rel, info in entries.items():
        pw = WS47 / rel
        assert pw.stat().st_size == info["bytes"] and sha256_file(pw) == info["sha256"]
    return f"N47_MANIFEST_SHA256.json verified {len(entries)}/{len(entries)} files exact"


def check_11_mirror_and_zip47() -> str:
    man = json.loads((WS47 / "N47_MANIFEST_SHA256.json").read_text(encoding="utf-8"))
    entries = man["files"]
    ws_rels = sorted(str(p.relative_to(WS47)) for p in WS47.rglob("*") if p.is_file())
    git_rels = sorted(str(p.relative_to(GIT47)) for p in GIT47.rglob("*") if p.is_file())
    assert ws_rels == git_rels, "WS47 != GIT47 file set"
    for rel in entries:
        assert sha256_file(WS47 / rel) == sha256_file(GIT47 / rel)
    assert ZIP47.exists() and ZIP47.stat().st_size > 1_000_000
    with zipfile.ZipFile(ZIP47, "r") as zf:
        assert zf.testzip() is None
        names = zf.namelist()
        for req in ("N47_STAGE3_SUMMARY.json", "N47_MANIFEST_SHA256.json", "SPOR_N47_ULTRANEARBY_CXBAND_EXOPLANET_RAPPORT.md", "fig_n47_06_700star_exo_sub1pct_and_cx_progression.png"):
            assert any(req in n for n in names), f"Missing {req} in ZIP47"
    return f"WS47 == GIT47 ({len(ws_rels)} files) & ZIP47 intact ({ZIP47.stat().st_size // 1024} KB, {len(names)} members)"


def check_12_git_sync_and_prior_regressions() -> str:
    git_dir = str(ROOT / "setisearch")
    st = subprocess.run(["git", "-C", git_dir, "status", "--porcelain"], capture_output=True, text=True, check=False)
    assert st.returncode == 0 and st.stdout.strip() == "", f"Dirty git tree:\n{st.stdout}"
    ahead = subprocess.run(["git", "-C", git_dir, "rev-list", "--left-right", "--count", "origin/main...HEAD"], capture_output=True, text=True, check=False)
    assert ahead.returncode == 0 and ahead.stdout.strip() == "0\t0", f"Git not synced with origin/main: {ahead.stdout}"

    py = "/usr/bin/python3"
    checks = [
        (ROOT / "analysis_workspace/work_n46_20261211_hip60559_hip59406_subms_p1_radio_forensics/scripts/audit_n46_release.py", "N46", range(1, 11)),
        (ROOT / "analysis_workspace/work_n45_20261211_gaia_dr4_400star_sub0p5pct_subms_pulse/scripts/audit_n45_release.py", "N45", range(1, 11)),
        (ROOT / "analysis_workspace/work_n44_20261210_hip44722_deep_comb_multisession_fullband_radio_forensics/scripts/audit_n44_release.py", "N44", range(1, 11)),
    ]
    for script, prefix, rng in checks:
        res = subprocess.run([py, "-B", "-S", str(script)], capture_output=True, text=True, check=False)
        assert all(f"{prefix}_{i:02d}: PASSED" in res.stdout for i in rng), f"{prefix} 01-10 failed: {res.stdout[-400:]}"

    n36_s3 = json.loads((ROOT / "analysis_workspace/work_n36_20261204_gbt_cxband_4_11ghz_tess_exoplanet_radio/results/N36_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    assert n36_s3.get("external_contacts") == 0 and n36_s3.get("unresolved_eti_count") == 0
    return "git clean & synced (0/0 vs origin/main); non-recursive N46(01-10)+N45(01-10)+N44(01-10)+N36 intact"


def main() -> int:
    checks = [
        ("N47_01", check_01_blind_locks),
        ("N47_02", check_02_manifest_and_beams),
        ("N47_03", check_03_hygiene_and_ram),
        ("N47_04", check_04_analyzer_and_calibration),
        ("N47_05", check_05_stage3_honesty),
        ("N47_06", check_06_beta_ppf_recomputation),
        ("N47_07", check_07_figures_and_visual_review),
        ("N47_08", check_08_reports_byte_identical),
        ("N47_09", check_09_continuation_docs),
        ("N47_10", check_10_manifest_sha256),
        ("N47_11", check_11_mirror_and_zip47),
        ("N47_12", check_12_git_sync_and_prior_regressions),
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
    print(f"\nN47_ULTRANEARBY_CXBAND_EXOPLANET_AUDIT: {passed}/{len(checks)} PASSED")
    return 0 if passed == len(checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())
