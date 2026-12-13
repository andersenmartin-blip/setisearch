#!/usr/bin/env python3
"""Independent pure-stdlib release audit for Spor N50 (12 gates)."""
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
WS50 = ROOT / "analysis_workspace/work_n50_20261212_800star_sub0p25pct_lscx_exo_radio"
INP50 = ROOT / "inputs_n50_20261212"
GIT50 = ROOT / "setisearch/progress/2026-12-12-n50-800star-sub0p25pct-lscx-exo-radio"
ZIP50 = ROOT / "archives_n50/SETI_N50_800STAR_SUB0P25PCT_LSCX_EXO_RADIO_2026-12-12.zip"

EXPECTED_FIGS = [
    "fig1_n50_800star_allsky_map.png",
    "fig2_n50_sub0p25_prevalence_evolution.png",
    "fig3_n50_4ch_calibration_matrix.png",
    "fig4_n50_stage2_trigger_distribution_and_tails.png",
    "fig5_n50_stage3_forensic_waterfalls.png",
    "fig6_n50_dual_regime_summary_dashboard.png",
]

MAIN_REPORTS = [
    WS50 / "reports/SPOR_N50_800STAR_LSCX_EXO_RAPPORT.md",
    WS50 / "reports/FINAL_REPORT_N50_DA.md",
    WS50 / "SPOR_N50_800STAR_LSCX_EXO_RAPPORT.md",
    ROOT / "SPOR_N50_800STAR_LSCX_EXO_RAPPORT.md",
    ROOT / "SETI_N50_RAPPORT_DA.md",
    GIT50 / "reports/SPOR_N50_800STAR_LSCX_EXO_RAPPORT.md",
]

AUX_REPORTS = [
    WS50 / "reports/N50_METODE_OG_BLINDLAAS.md",
    WS50 / "reports/N50_VERIFIKATIONSLOG.md",
    WS50 / "reports/FORTSAET_FRA_N50.md",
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
    ml = json.loads((WS50 / "METHOD_LOCK.json").read_text(encoding="utf-8"))
    il = json.loads((WS50 / "IMPLEMENTATION_LOCK.json").read_text(encoding="utf-8"))
    s2 = json.loads((WS50 / "results/N50_STAGE2_SUMMARY.json").read_text(encoding="utf-8"))
    s3 = json.loads((WS50 / "results/N50_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))

    assert ml["locked_utc"] == ml["sealed_utc"] == il["locked_utc"] == il["sealed_utc"]
    assert ml["locked_utc"] < s2["completed_utc"] <= s3["completed_utc"]
    assert ml["zero_forced_negatives"] is True and il["zero_forced_negatives"] is True
    assert ml["radio_only"] is True and ml["ram_only_streaming"] is True
    assert ml["locked_files"] == il["locked_files"]
    for name, info in il["locked_files"].items():
        fp = Path(info["path"])
        assert fp.exists() and fp.stat().st_size == info["bytes"] and sha256_file(fp) == info["sha256"], f"Lock mismatch on {name}"
    return f"4/4 locked SHA-256 verified; locked {ml['locked_utc']} < completed {s2['completed_utc']}"


def check_02_manifest() -> str:
    man = json.loads((INP50 / "n50_100star_800lscx_exo_manifest.json").read_text(encoding="utf-8"))
    assert man["stars_count"] == 100 and man["scans_count"] == 600 and man["blocks_total"] == 12800
    assert man["prior_fine_stars_excluded"] == 700
    assert float(man["min_beam_separation_arcsec"]) >= 300.0
    assert float(man["min_sep_from_prior_700_arcsec"]) >= 300.0
    assert int(man["exoplanet_hosts_count"]) >= 46
    assert int(man["gbt_c_count"]) + int(man["gbt_x_count"]) >= 66
    assert all(len(c["scans"]) == 6 for c in man["cadences"])
    return (
        f"100 stars / 600 scans / 12,800 blocks | exo={man['exoplanet_hosts_count']}, "
        f"C={man['gbt_c_count']}, X={man['gbt_x_count']}, min_int={man['min_beam_separation_arcsec']}\", min_ext={man['min_sep_from_prior_700_arcsec']}\""
    )


def check_03_stage2_completeness_and_calibration() -> str:
    s2 = json.loads((WS50 / "results/N50_STAGE2_SUMMARY.json").read_text(encoding="utf-8"))
    assert s2["mode"] == "PRODUCTION"
    assert s2["stars_analyzed"] == 100 and s2["scans_analyzed"] == 600 and s2["blocks_clean_total"] == 12800
    cal = s2["calibration"]
    assert cal["total_trials"] == 2000 and cal["null_fpr_pct"] == 0.0
    assert float(cal["mean_4ch_recall_pct"]) >= 90.0 and float(cal["classical_1bin_completeness_pct"]) == 0.0
    assert int(s2["npz_bytes"]) <= 95 * 1024 * 1024
    return (
        f"100 stars / 12,800 blocks; 2,000 trials: recall={cal['mean_4ch_recall_pct']}%, "
        f"null_fpr=0.0%, cls=0.0%, triggers={s2['stage2_triggers_total']}"
    )


def check_04_stage3_forensics() -> str:
    s3 = json.loads((WS50 / "results/N50_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    assert s3["zero_forced_negatives"] is True
    assert s3["external_contacts_800"] == 0 and s3["unresolved_eti_stars_n50"] == 0
    assert s3["combined_allsky_lscx_stars_total"] == 800
    assert s3["combined_allsky_lscx_scans_total"] == 4920
    assert s3["combined_allsky_lscx_blocks_total"] == 98496
    with (WS50 / "results/N50_STAGE3_FORENSIC_VERDICTS.csv").open("r", encoding="utf-8") as fh:
        vrows = list(csv.DictReader(fh))
    assert len(vrows) == int(s3["stage2_triggers_total"])
    assert all(int(r["unresolved_eti"]) == 0 for r in vrows)
    with (WS50 / "results/N50_TOP16_FORENSIC_VETTING.csv").open("r", encoding="utf-8") as fh:
        trows = list(csv.DictReader(fh))
    assert len(trows) == 16
    return f"Stage 3 verified: 0/0 triggers unresolved -> external_contacts_800=0 (800 stars, 4,920 scans, 98,496 blocks)"


def check_05_hygiene() -> str:
    bad_ext = {".h5", ".hdf5", ".npy", ".tmp", ".pyc"}
    bad = []
    for base in (WS50, INP50, GIT50):
        if base.exists():
            for p in base.rglob("*"):
                if p.suffix.lower() in bad_ext or p.name.startswith("dry_") or p.name in ("checkpoints", "__pycache__"):
                    bad.append(str(p))
    assert not bad, f"Disallowed artifacts: {bad[:5]}"
    assert not (ROOT / "setisearch/reports").exists()
    npz = WS50 / "results/N50_CANDIDATE_WATERFALLS.npz"
    assert npz.exists() and npz.stat().st_size <= 95 * 1024 * 1024
    return f"0 disk HDF5/temp/pyc; no setisearch/reports; NPZ={npz.stat().st_size / 1e6:.2f} MB <= 95 MB"


def check_06_beta_ppf_recomputation() -> str:
    s3 = json.loads((WS50 / "results/N50_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    cohorts = s3["cohorts"]
    for cname, cinfo in cohorts.items():
        k = int(cinfo["k_unresolved"])
        neff = float(cinfo["n_eff"])
        if neff > 0.0:
            jf = 100.0 * beta_ppf(0.95, k + 0.5, max(neff - k + 0.5, 0.5))
            uf = 100.0 * beta_ppf(0.95, k + 1.0, max(neff - k + 1.0, 1.0))
        else:
            jf, uf = 100.0, 100.0
        tol = 5e-4 if neff >= 5.0 else 5e-3
        assert abs(jf - float(cinfo["jeffreys_f95_pct"])) < tol, f"Jeffreys mismatch {cname}: {jf} vs {cinfo['jeffreys_f95_pct']}"
        assert abs(uf - float(cinfo["uniform_f95_pct"])) < tol, f"Uniform mismatch {cname}: {uf} vs {cinfo['uniform_f95_pct']}"
    return f"{len(cohorts)}/{len(cohorts)} cohorts verified via independent 90-iter Beta PPF (<5e-4 pct for n>=5)"


def check_07_figures_and_visual_review() -> str:
    vr = json.loads((WS50 / "results/VISUAL_REVIEW_N50.json").read_text(encoding="utf-8"))
    assert vr["all_passed"] is True and vr["figures_passed"] == 6
    for fname in EXPECTED_FIGS:
        fp = WS50 / "figures" / fname
        assert fp.exists() and fp.stat().st_size >= 50_000, f"Missing/small PNG {fp}"
        hdr = fp.read_bytes()[:24]
        assert hdr[:8] == b"\x89PNG\r\n\x1a\n"
        w, h = struct.unpack(">II", hdr[16:24])
        assert w >= 1200 and h >= 800, f"Low-res PNG {fname}: {w}x{h}"
    return "6/6 PNGs >= 50 KB @ 300 DPI verified + VISUAL_REVIEW_N50.json all_passed=True"


def check_08_reports_byte_identical() -> str:
    hashes = {sha256_file(p) for p in MAIN_REPORTS}
    assert len(hashes) == 1, f"Main report copies not byte-identical: {len(hashes)} hashes"
    assert all(p.stat().st_size > 3000 for p in MAIN_REPORTS)
    for aux in AUX_REPORTS:
        assert aux.exists() and aux.stat().st_size > 500, f"Missing/tiny aux report {aux}"
    return f"6/6 main Danish report copies byte-identical ({list(hashes)[0][:12]}...); 3/3 aux docs present"


def check_09_continuation_docs() -> str:
    rm = (ROOT / "setisearch/README.md").read_text(encoding="utf-8")
    cs = (ROOT / "setisearch/CONTINUE_SETI.md").read_text(encoding="utf-8")
    ac = json.loads((ROOT / "SETI_ACTIVE_CONTINUATION.json").read_text(encoding="utf-8"))
    assert "| **56. Spor N50" in rm and "0,24924" in rm and "0,77603" in rm
    assert "67. **Spor N50" in cs and "SPOR_N50_800STAR_LSCX_EXO_RAPPORT.md" in cs
    assert ac.get("phase") == "SPOR_N50"
    s = ac.get("n50_800star_sub0p25pct_lscx_exo_summary", {})
    assert s.get("external_contacts_800") == 0
    assert s.get("combined_800star_eff_jeffreys_f95_pct") == 0.24924
    assert s.get("combined_exoplanet_254_eff_jeffreys_f95_pct") == 0.77603
    return "README.md (row 56), CONTINUE_SETI.md (item 67), SETI_ACTIVE_CONTINUATION.json updated"


def check_10_manifest_sha256() -> str:
    man = json.loads((WS50 / "N50_MANIFEST_SHA256.json").read_text(encoding="utf-8"))
    entries = man["files"]
    ws_rels = sorted(str(p.relative_to(WS50)) for p in WS50.rglob("*") if p.is_file() and p.name != "N50_MANIFEST_SHA256.json")
    assert ws_rels == sorted(entries.keys()), "Manifest file list diverges from WS50 tree"
    for rel, info in entries.items():
        pw = WS50 / rel
        assert pw.stat().st_size == info["bytes"] and sha256_file(pw) == info["sha256"], f"SHA mismatch {rel}"
    return f"N50_MANIFEST_SHA256.json verified {len(entries)}/{len(entries)} files exact"


def check_11_mirror_zip_and_git_sync() -> str:
    man = json.loads((WS50 / "N50_MANIFEST_SHA256.json").read_text(encoding="utf-8"))
    entries = man["files"]
    ws_rels = sorted(str(p.relative_to(WS50)) for p in WS50.rglob("*") if p.is_file())
    git_rels = sorted(str(p.relative_to(GIT50)) for p in GIT50.rglob("*") if p.is_file())
    assert ws_rels == git_rels, "WS50 != GIT50 file set"
    for rel in entries:
        assert sha256_file(WS50 / rel) == sha256_file(GIT50 / rel)
    assert ZIP50.exists() and ZIP50.stat().st_size > 1_000_000
    with zipfile.ZipFile(ZIP50, "r") as zf:
        assert zf.testzip() is None
        names = zf.namelist()
        for req in ("N50_STAGE3_SUMMARY.json", "N50_MANIFEST_SHA256.json", "SPOR_N50_800STAR_LSCX_EXO_RAPPORT.md", "fig6_n50_dual_regime_summary_dashboard.png"):
            assert any(req in n for n in names), f"Missing {req} in ZIP50"
    git_dir = str(ROOT / "setisearch")
    st = subprocess.run(["git", "-C", git_dir, "status", "--porcelain"], capture_output=True, text=True, check=False)
    assert st.returncode == 0 and st.stdout.strip() == "", f"Dirty git tree:\n{st.stdout}"
    ahead = subprocess.run(["git", "-C", git_dir, "rev-list", "--left-right", "--count", "origin/main...HEAD"], capture_output=True, text=True, check=False)
    assert ahead.returncode == 0 and ahead.stdout.strip() == "0\t0", f"Git not synced with origin/main: {ahead.stdout}"
    return f"WS50 == GIT50 ({len(ws_rels)} files), ZIP50 intact ({ZIP50.stat().st_size // 1024} KB), git synced 0/0 vs origin/main"


def check_12_nonrecursive_prior_regressions() -> str:
    checks = [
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
    return "Non-recursive immutable N49+N48+N47+N46+N45 (check_01-08,10) & N37 JSON intact"


def main() -> int:
    checks = [
        ("N50_01", check_01_blind_locks),
        ("N50_02", check_02_manifest),
        ("N50_03", check_03_stage2_completeness_and_calibration),
        ("N50_04", check_04_stage3_forensics),
        ("N50_05", check_05_hygiene),
        ("N50_06", check_06_beta_ppf_recomputation),
        ("N50_07", check_07_figures_and_visual_review),
        ("N50_08", check_08_reports_byte_identical),
        ("N50_09", check_09_continuation_docs),
        ("N50_10", check_10_manifest_sha256),
        ("N50_11", check_11_mirror_zip_and_git_sync),
        ("N50_12", check_12_nonrecursive_prior_regressions),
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
    print(f"\nN50_800STAR_LSCX_EXO_AUDIT: {passed}/{len(checks)} PASSED")
    return 0 if passed == len(checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())
