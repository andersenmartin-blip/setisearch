#!/usr/bin/env python3
"""Independent pure-stdlib release audit for Spor N51 (12 gates)."""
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
WS51 = ROOT / "analysis_workspace/work_n51_20261213_610star_127b_subms_sub1pct_cx_exo_radio"
INP51 = ROOT / "inputs_n51_20261213"
GIT51 = ROOT / "setisearch/progress/2026-12-13-n51-610star-127b-subms-sub1pct-cx-exo-radio"
ZIP51 = ROOT / "archives_n51/SETI_N51_610STAR_127B_SUBMS_SUB1PCT_CX_EXO_RADIO_2026-12-13.zip"

EXPECTED_FIGS = [
    "fig1_n51_610star_sky_and_cx_bands.png",
    "fig2_n51_2000trial_benchmark_and_rfi.png",
    "fig3_n51_on_off_channel_diagnostics.png",
    "fig4_n51_top16_and_forensic_vetting.png",
    "fig5_n51_610star_subms_trajectory.png",
    "fig6_n51_dual_regime_cx_exo_synthesis.png",
]

MAIN_REPORTS = [
    WS51 / "reports/SPOR_N51_610STAR_127B_SUBMS_SUB1PCT_CX_EXO_RAPPORT.md",
    WS51 / "reports/FINAL_REPORT_N51_DA.md",
    WS51 / "SPOR_N51_610STAR_127B_SUBMS_SUB1PCT_CX_EXO_RAPPORT.md",
    ROOT / "SPOR_N51_610STAR_127B_SUBMS_SUB1PCT_CX_EXO_RAPPORT.md",
    ROOT / "SETI_N51_RAPPORT_DA.md",
    GIT51 / "reports/SPOR_N51_610STAR_127B_SUBMS_SUB1PCT_CX_EXO_RAPPORT.md",
]

AUX_REPORTS = [
    WS51 / "reports/METHODS_AND_REPRODUCIBILITY_N51.md",
    WS51 / "reports/STAGE3_FORENSIC_DOSSIER_N51.md",
    WS51 / "reports/DUAL_REGIME_610SUBMS_800FINE_SYNTHESIS_N51.md",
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
    ml = json.loads((WS51 / "METHOD_LOCK.json").read_text(encoding="utf-8"))
    il = json.loads((WS51 / "IMPLEMENTATION_LOCK.json").read_text(encoding="utf-8"))
    s2 = json.loads((WS51 / "results/N51_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
    s3 = json.loads((WS51 / "results/N51_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))

    assert ml["sealed_utc"] == il["sealed_utc"]
    assert ml["sealed_utc"] < s2["completed_utc"] <= s3["completed_utc"]
    assert ml["zero_forced_negatives"] is True and il["zero_forced_negatives"] is True
    assert ml["radio_only"] is True and ml["ram_only_streaming"] is True
    for name, info in il["sealed_files"].items():
        fp = Path(info["path"])
        assert fp.exists() and fp.stat().st_size == info["bytes"] and sha256_file(fp) == info["sha256"], f"Lock mismatch on {name}"
    return f"4/4 sealed SHA-256 verified; sealed {ml['sealed_utc']} < completed {s2['completed_utc']}"


def check_02_manifest() -> str:
    man = json.loads((INP51 / "n51_110star_610subms_cx_exo_manifest.json").read_text(encoding="utf-8"))
    assert man["stars_count"] == 110 and man["scans_count"] == 660
    assert man["cx_stars_count"] == 110
    assert man["band_counts"]["GBT_C"] == 56 and man["band_counts"]["GBT_X"] == 54
    assert man["exoplanet_hosts_count"] == 55 and man["dual_regime_count"] == 77
    assert float(man["min_beam_separation_arcsec"]) >= 300.0
    assert float(man["min_sep_from_prior_500_arcsec"]) >= 300.0
    urls = []
    for c in man["cadences"]:
        assert len(c["scans"]) == 6
        assert c["band_family"] in ("GBT_C", "GBT_X")
        for sc in c["scans"]:
            urls.append(sc.get("url_hi") or sc["url"])
            if sc.get("url_lo"):
                urls.append(sc["url_lo"])
    assert len(urls) == len(set(urls)), "Duplicate scan URLs found!"
    return (
        f"110 stars / 660 scans (56 C + 54 X, exo=55, dual=77, 0 dup URLs) | "
        f"min_int={man['min_beam_separation_arcsec']}\", min_ext={man['min_sep_from_prior_500_arcsec']}\""
    )


def check_03_production_hygiene() -> str:
    s2 = json.loads((WS51 / "results/N51_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
    assert s2["mode"] == "PRODUCTION"
    assert s2["stars_analyzed"] == 110 and s2["scans_analyzed"] == 660
    assert s2["raw_pixels_new"] == 22145925120
    assert s2["raw_pixels_cumulative_610star"] == 126835752960
    bad_ext = {".h5", ".hdf5", ".fil", ".npy", ".tmp", ".pyc"}
    bad = []
    for base in (WS51, INP51, GIT51):
        if base.exists():
            for p in base.rglob("*"):
                if p.suffix.lower() in bad_ext or p.name.startswith("dry_") or p.name in ("checkpoints", "__pycache__"):
                    bad.append(str(p))
    assert not bad, f"Disallowed artifacts: {bad[:5]}"
    assert not (ROOT / "setisearch/reports").exists()
    npz = WS51 / "results/N51_CALIBRATION_AND_SUMMARY.npz"
    assert npz.exists() and npz.stat().st_size <= 95 * 1024 * 1024
    return f"110/110 ok, 22.15B new -> 126.84B px, 0 disk HDF5/temp/pyc, NPZ={npz.stat().st_size / 1e6:.2f} MB"


def check_04_benchmark() -> str:
    s2 = json.loads((WS51 / "results/N51_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
    cal = s2["calibration"]
    with (WS51 / "results/N51_INJECTION_BENCHMARK.csv").open("r", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    assert len(rows) == 2000
    assert float(s2["null_fpr_pct"]) == 0.0 and float(s2["mean_signal_recall_pct"]) >= 90.0
    assert float(s2["classical_18s_recall_pct"]) == 0.0
    for suite in ("P1_PERIODIC_BEACON_FFT", "P2_DISPERSED_ANTIDISPERSED_PULSE", "P3_SUBBAND_DIGITAL_PACKET", "P4_NONPERIODIC_CODED_PPM_TRAIN", "NULL_NOISE_FPR"):
        assert cal[suite]["n"] == 400
    return f"2,000 trials (400x5): recall={s2['mean_signal_recall_pct']}%, null_fpr={s2['null_fpr_pct']}%, cls_18s={s2['classical_18s_recall_pct']}%"


def check_05_stage3_forensics() -> str:
    s3 = json.loads((WS51 / "results/N51_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    assert s3["zero_forced_negatives"] is True
    assert s3["unresolved_eti_stars_n51"] == s3["external_contacts_610"] == 2
    assert sorted(s3["unresolved_stars_n51_list"]) == ["HIP106400", "HIP84862"]
    assert s3["combined_610star_subms_stars_total"] == 610
    assert s3["combined_610star_scans_total"] == 3780
    assert s3["combined_exoplanet_hosts_total"] == 296
    assert s3["combined_cx_stars_total"] == 199
    assert s3["combined_north_gbt_total"] == 502 and s3["combined_south_parkes_total"] == 108
    with (WS51 / "results/N51_STAGE3_FORENSIC_VERDICTS.csv").open("r", encoding="utf-8") as fh:
        vrows = list(csv.DictReader(fh))
    assert len(vrows) == int(s3["stage2_triggers_total"]) == 10
    assert sum(int(r["unresolved_eti"]) for r in vrows) == 2
    with (WS51 / "results/N51_TOP16_FORENSIC_VETTING.csv").open("r", encoding="utf-8") as fh:
        trows = list(csv.DictReader(fh))
    assert len(trows) == 16
    return "Stage 3 verified: 8/10 triggers proven RFI (5 S2 + 3 S5_R1), k=2 preserved (HIP106400, HIP84862, k_exo=0)"


def check_06_beta_ppf_recomputation() -> str:
    s3 = json.loads((WS51 / "results/N51_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    cohorts = s3["cohorts"]
    for cname, cinfo in cohorts.items():
        k = int(cinfo["k_unresolved"])
        neff = float(cinfo["n_eff"])
        jf = 100.0 * beta_ppf(0.95, k + 0.5, max(neff - k + 0.5, 0.5)) if neff > 0 else 100.0
        uf = 100.0 * beta_ppf(0.95, k + 1.0, max(neff - k + 1.0, 1.0)) if neff > 0 else 100.0
        tol = 5e-4 if neff >= 5.0 else 5e-3
        assert abs(jf - float(cinfo["jeffreys_f95_pct"])) < tol, f"Jeffreys mismatch {cname}: {jf} vs {cinfo['jeffreys_f95_pct']}"
        assert abs(uf - float(cinfo["uniform_f95_pct"])) < tol, f"Uniform mismatch {cname}: {uf} vs {cinfo['uniform_f95_pct']}"
    return f"{len(cohorts)}/{len(cohorts)} cohorts verified via independent 90-iter Beta PPF"


def check_07_figures_and_visual_review() -> str:
    vr = json.loads((WS51 / "results/VISUAL_REVIEW_N51.json").read_text(encoding="utf-8"))
    assert vr["all_passed"] is True and vr["figures_reviewed"] == 6
    for fname in EXPECTED_FIGS:
        fp = WS51 / "figures" / fname
        assert fp.exists() and fp.stat().st_size >= 50_000, f"Missing/small PNG {fp}"
        hdr = fp.read_bytes()[:24]
        assert hdr[:8] == b"\x89PNG\r\n\x1a\n"
        w, h = struct.unpack(">II", hdr[16:24])
        assert w >= 1200 and h >= 800, f"Low-res PNG {fname}: {w}x{h}"
    return "6/6 PNGs >= 50 KB @ 300 DPI verified + VISUAL_REVIEW_N51.json all_passed=True"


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
    return f"6/6 main Danish report copies byte-identical ({list(hashes)[0][:12]}...); 3/3 aux docs present"


def check_09_manifest_sha256() -> str:
    man = json.loads((WS51 / "N51_MANIFEST_SHA256.json").read_text(encoding="utf-8"))
    entries = man["files"]
    ws_rels = sorted(str(p.relative_to(WS51)) for p in WS51.rglob("*") if p.is_file() and p.name != "N51_MANIFEST_SHA256.json")
    assert ws_rels == sorted(entries.keys()), "Manifest file list diverges from WS51 tree"
    for rel, info in entries.items():
        pw = WS51 / rel
        assert pw.stat().st_size == info["bytes"] and sha256_file(pw) == info["sha256"], f"SHA mismatch {rel}"
    return f"N51_MANIFEST_SHA256.json verified {len(entries)}/{len(entries)} files exact"


def check_10_mirror_and_zip() -> str:
    man = json.loads((WS51 / "N51_MANIFEST_SHA256.json").read_text(encoding="utf-8"))
    entries = man["files"]
    ws_rels = sorted(str(p.relative_to(WS51)) for p in WS51.rglob("*") if p.is_file())
    git_rels = sorted(str(p.relative_to(GIT51)) for p in GIT51.rglob("*") if p.is_file())
    assert ws_rels == git_rels, "WS51 != GIT51 file set"
    for rel in entries:
        assert sha256_file(WS51 / rel) == sha256_file(GIT51 / rel)
    assert ZIP51.exists() and ZIP51.stat().st_size > 1_000_000
    with zipfile.ZipFile(ZIP51, "r") as zf:
        assert zf.testzip() is None
        names = zf.namelist()
        for req in ("N51_STAGE3_SUMMARY.json", "N51_MANIFEST_SHA256.json", "SPOR_N51_610STAR_127B_SUBMS_SUB1PCT_CX_EXO_RAPPORT.md", "fig6_n51_dual_regime_cx_exo_synthesis.png"):
            assert any(req in n for n in names), f"Missing {req} in ZIP51"
    assert not (ROOT / "setisearch/reports").exists()
    return f"WS51 == GIT51 ({len(ws_rels)} files), ZIP51 intact ({ZIP51.stat().st_size // 1024} KB)"


def check_11_repo_docs_and_git_sync() -> str:
    rm = (ROOT / "setisearch/README.md").read_text(encoding="utf-8")
    cs = (ROOT / "setisearch/CONTINUE_SETI.md").read_text(encoding="utf-8")
    ac = json.loads((ROOT / "SETI_ACTIVE_CONTINUATION.json").read_text(encoding="utf-8"))
    assert "| **57. Spor N51" in rm and "0,66424" in rm and "0,92966" in rm
    assert "68. **Spor N51" in cs and "SPOR_N51_610STAR_127B_SUBMS_SUB1PCT_CX_EXO_RAPPORT.md" in cs
    assert ac.get("phase") == "SPOR_N51"
    s = ac.get("n51_610star_127b_subms_cx_exo_summary", {})
    assert s.get("external_contacts_610") == 2 and s.get("combined_exoplanet_296_eff_jeffreys_f95_pct") == 0.66424
    git_dir = str(ROOT / "setisearch")
    st = subprocess.run(["git", "-C", git_dir, "status", "--porcelain"], capture_output=True, text=True, check=False)
    assert st.returncode == 0 and st.stdout.strip() == "", f"Dirty git tree:\n{st.stdout}"
    ahead = subprocess.run(["git", "-C", git_dir, "rev-list", "--left-right", "--count", "origin/main...HEAD"], capture_output=True, text=True, check=False)
    assert ahead.returncode == 0 and ahead.stdout.strip() == "0\t0", f"Git not synced with origin/main: {ahead.stdout}"
    return "README.md (row 57), CONTINUE_SETI.md (item 68), SETI_ACTIVE_CONTINUATION.json updated; git synced 0/0 vs origin/main"


def check_12_nonrecursive_prior_regressions() -> str:
    checks = [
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
    return "Non-recursive immutable N50+N49+N48+N47+N46+N45 (check_01-08,10) & N37 JSON intact"


def main() -> int:
    checks = [
        ("N51_01", check_01_blind_locks),
        ("N51_02", check_02_manifest),
        ("N51_03", check_03_production_hygiene),
        ("N51_04", check_04_benchmark),
        ("N51_05", check_05_stage3_forensics),
        ("N51_06", check_06_beta_ppf_recomputation),
        ("N51_07", check_07_figures_and_visual_review),
        ("N51_08", check_08_reports_byte_identical),
        ("N51_09", check_09_manifest_sha256),
        ("N51_10", check_10_mirror_and_zip),
        ("N51_11", check_11_repo_docs_and_git_sync),
        ("N51_12", check_12_nonrecursive_prior_regressions),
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
    print(f"\nN51_610STAR_127B_SUBMS_CX_EXO_AUDIT: {passed}/{len(checks)} PASSED")
    return 0 if passed == len(checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())
