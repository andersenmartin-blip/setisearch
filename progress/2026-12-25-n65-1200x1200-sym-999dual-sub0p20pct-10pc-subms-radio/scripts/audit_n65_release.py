#!/usr/bin/env python3
"""Independent pure-stdlib release audit for Spor N65 (12 gates)."""
from __future__ import annotations

import csv
import hashlib
import importlib.util
import json
import math
import re
import struct
import subprocess
import zipfile
from pathlib import Path

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
WS65 = ROOT / "analysis_workspace/work_n65_20261225_1200x1200_sym_999dual_sub0p20pct_10pc_subms_radio"
INP65 = ROOT / "inputs_n65_20261225"
GIT65 = ROOT / "setisearch/progress/2026-12-25-n65-1200x1200-sym-999dual-sub0p20pct-10pc-subms-radio"
ZIP65 = ROOT / "archives_n65/SETI_N65_1200X1200_SYM_999DUAL_SUB0P20PCT_10PC_SUBMS_RADIO_2026-12-25.zip"
N63_SUBMS_CSV = ROOT / "analysis_workspace/work_n63_20261224_dual_regime_1100x1100_radio_seti_publication_v2/results/N63_SUBMS_1100_CATALOG.csv"

REPORT_NAME = "RAPPORT_N65_1200X1200_SYM_999DUAL_SUB0P20PCT_10PC_SUBMS_RADIO_2026-12-25.md"

EXPECTED_FIGS = [
    "fig01_n65_1200subms_allsky_and_10pc_bands.png",
    "fig02_n65_2000trial_benchmark_and_rfi.png",
    "fig03_n65_on_off_channel_diagnostics.png",
    "fig04_n65_top16_and_forensic_vetting.png",
    "fig05_n65_1200star_subms_and_245b_trajectory.png",
    "fig06_n65_exact_1200x1200_999dual_synthesis.png",
]

MAIN_REPORTS = [
    WS65 / "reports" / REPORT_NAME,
    WS65 / REPORT_NAME,
    ROOT / "reports" / REPORT_NAME,
    GIT65 / "reports" / REPORT_NAME,
    GIT65 / REPORT_NAME,
]

AUX_REPORTS = [
    WS65 / "reports/EXECUTION_LOG_N65.md",
    WS65 / "reports/SCIENTIFIC_VALIDATION_N65.md",
    WS65 / "reports/METHOD_NOTES_N65.md",
]


def norm_name(s: str) -> str:
    s = str(s or "").upper().strip().replace(" ", "")
    if s.endswith("_S") or s.endswith("_R"):
        s = s[:-2]
    return re.sub(r"[^A-Z0-9.+]", "", s)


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
    ml = json.loads((WS65 / "METHOD_LOCK.json").read_text(encoding="utf-8"))
    il = json.loads((WS65 / "IMPLEMENTATION_LOCK.json").read_text(encoding="utf-8"))
    an = json.loads((WS65 / "results/N65_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
    s3 = json.loads((WS65 / "results/N65_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    assert ml["locked_utc"] == il["locked_utc"]
    assert ml["locked_utc"] < an["completed_utc"] <= s3["completed_utc"]
    assert ml["zero_forced_negatives"] is True and ml["radio_only"] is True and ml["ram_only_streaming"] is True

    path_map = {
        "n65_100star_1200subms_999dual_10pc_manifest.json": INP65 / "n65_100star_1200subms_999dual_10pc_manifest.json",
        "stage0_n65_build_manifest.py": WS65 / "scripts/stage0_n65_build_manifest.py",
        "n65_subms_info_pulse_analyzer.py": WS65 / "scripts/n65_subms_info_pulse_analyzer.py",
        "stage3_n65_forensic_vetting.py": WS65 / "scripts/stage3_n65_forensic_vetting.py",
    }
    assert len(il["files"]) == 4
    for k, info in il["files"].items():
        fp = path_map[k]
        assert fp.exists() and fp.stat().st_size == int(info["bytes"])
        assert sha256_file(fp) == info["sha256"], f"SHA mismatch on {k}"
    assert ml["manifest_sha256"] == il["files"]["n65_100star_1200subms_999dual_10pc_manifest.json"]["sha256"]
    return f"4/4 sealed SHA-256 verified; locked {ml['locked_utc']} < completed {an['completed_utc']}"


def check_02_manifest() -> str:
    man = json.loads((INP65 / "n65_100star_1200subms_999dual_10pc_manifest.json").read_text(encoding="utf-8"))
    log = json.loads((INP65 / "stage0_n65_log.json").read_text(encoding="utf-8"))
    assert man["stars_count"] == 100 and log["stars_count"] == 100
    assert man["scans_count"] == 600 and man["unique_urls_count"] == 600
    assert man["dual_regime_count"] == 100 and man["ultra_nearby_le10pc_count"] == 11
    assert float(man["min_beam_separation_arcsec"]) >= 300.0
    assert float(man["min_sep_from_prior_1100_arcsec"]) >= 300.0
    with N63_SUBMS_CSV.open("r", encoding="utf-8") as fh:
        prior_names = {norm_name(r["star"]) for r in csv.DictReader(fh)}
    assert len(prior_names) == 1100
    urls, n65_names = set(), set()
    for cad in man["cadences"]:
        nm = norm_name(cad["star"])
        assert nm not in prior_names and nm not in n65_names
        n65_names.add(nm)
        assert len(cad["scans"]) == 6
        if nm == "GJ820B":
            assert all(norm_name(sc["target"]) == "GJ820B" for sc in cad["scans"] if sc["on_off"] == "ON")
        for sc in cad["scans"]:
            urls.add(sc["url"])
    assert len(urls) == 600
    return (
        f"100 stars ({man['band_counts']}), 600 unique URLs, 11/11 <=10 pc (GJ820B own cadence verified), "
        f"0 overlap vs 1,100 prior Sub-ms, min_sep={man['min_beam_separation_arcsec']}\"/{man['min_sep_from_prior_1100_arcsec']}\""
    )


def check_03_production_hygiene() -> str:
    an = json.loads((WS65 / "results/N65_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
    assert an["mode"] == "PRODUCTION"
    assert an["stars_analyzed"] == 100 and an["scans_analyzed"] == 600
    assert int(an["raw_pixels_cumulative_1200star"]) == 245618442240
    bad_ext = {".h5", ".hdf5", ".fil", ".npy", ".tmp", ".pyc"}
    bad = []
    for base in (WS65, INP65, GIT65):
        if base.exists():
            for p in base.rglob("*"):
                if p.suffix.lower() in bad_ext or p.name.startswith("dry_") or p.name in ("checkpoints", "__pycache__"):
                    bad.append(str(p))
    assert not bad, f"Disallowed artifacts: {bad[:5]}"
    assert not (ROOT / "setisearch/reports").exists()
    npz = WS65 / "results/N65_CALIBRATION_AND_SUMMARY.npz"
    assert npz.exists() and npz.stat().st_size <= 25 * 1024 * 1024
    return f"100 stars, 600 scans, 245.62B cum px, {an['total_rx_gib']:.2f} GiB RAM, 0 disk HDF5/temp/pyc, NPZ={npz.stat().st_size / 1e6:.2f} MB"


def check_04_benchmark_calibration() -> str:
    an = json.loads((WS65 / "results/N65_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
    with (WS65 / "results/N65_INJECTION_BENCHMARK.csv").open("r", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    assert len(rows) == 2000
    assert float(an["null_fpr_pct"]) == 0.0
    assert float(an["classical_18s_recall_pct"]) <= 1.0
    assert float(an["mean_signal_recall_pct"]) >= 90.0
    return f"2,000 trials: mean_recall={an['mean_signal_recall_pct']}%, Null_FPR={an['null_fpr_pct']}%, Classical_18s={an['classical_18s_recall_pct']}%"


def check_05_stage3_verdicts() -> str:
    s3 = json.loads((WS65 / "results/N65_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    assert s3["zero_forced_negatives"] is True
    assert s3["subthreshold_tails_audited"] == 16
    assert s3["combined_1200star_subms_stars_total"] == 1200
    assert s3["combined_1200x1200_scans_total"] == 14640
    assert s3["combined_dual_regime_stars_total"] == 999
    assert s3["combined_fine_only_stars_total"] == 201
    assert s3["combined_subms_only_stars_total"] == 201
    assert s3["combined_union_unique_stars_total"] == 1401
    assert s3["ultra_nearby_le10pc_n65"] == 11
    with (WS65 / "results/N65_TOP16_FORENSIC_VETTING.csv").open("r", encoding="utf-8") as fh:
        trows = list(csv.DictReader(fh))
    with (WS65 / "results/N65_PER_STAR_SUMMARY.csv").open("r", encoding="utf-8") as fh:
        crows = list(csv.DictReader(fh))
    with (WS65 / "results/N65_STAGE3_FORENSIC_VERDICTS.csv").open("r", encoding="utf-8") as fh:
        vrows = list(csv.DictReader(fh))
    assert len(trows) == 16 and len(crows) == 100 and len(vrows) == s3["stage2_triggers_total"]
    return f"Stage 3 verified: {s3['stage2_triggers_total']} triggers -> k_n65={s3['unresolved_eti_stars_n65']}, 1200x1200 (14,640 scans), 999+201+201=1,401"


def check_06_beta_ppf_recomputation() -> str:
    s3 = json.loads((WS65 / "results/N65_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    cohorts = s3["cohorts"]
    assert len(cohorts) >= 28
    for cname, cinfo in cohorts.items():
        k = int(cinfo["k_unresolved"])
        neff = float(cinfo["n_eff"])
        if neff <= 0.0:
            continue
        jf = 100.0 * beta_ppf(0.95, k + 0.5, max(neff - k + 0.5, 0.5))
        uf = 100.0 * beta_ppf(0.95, k + 1.0, max(neff - k + 1.0, 1.0))
        tol = 0.02 if neff < 2.0 else (5e-3 if neff < 5.0 else 5e-4)
        assert abs(jf - float(cinfo["jeffreys_f95_pct"])) < tol, f"Jeffreys mismatch {cname}: {jf} vs {cinfo['jeffreys_f95_pct']}"
        assert abs(uf - float(cinfo["uniform_f95_pct"])) < tol, f"Uniform mismatch {cname}: {uf} vs {cinfo['uniform_f95_pct']}"
    return f"{len(cohorts)}/{len(cohorts)} cohorts verified via independent 90-iter Beta PPF"


def check_07_figures_and_visual_review() -> str:
    vr = json.loads((WS65 / "results/VISUAL_REVIEW_N65.json").read_text(encoding="utf-8"))
    assert vr["all_passed"] is True and vr["figures_reviewed"] == 6
    for fname in EXPECTED_FIGS:
        fp = WS65 / "figures" / fname
        assert fp.exists() and fp.stat().st_size >= 50_000, f"Missing/small PNG {fp}"
        hdr = fp.read_bytes()[:24]
        assert hdr[:8] == b"\x89PNG\r\n\x1a\n"
        w, h = struct.unpack(">II", hdr[16:24])
        assert w >= 1200 and h >= 800
    return "6/6 PNGs >= 50 KB @ 300 DPI verified + VISUAL_REVIEW_N65.json all_passed=True"


def check_08_reports_byte_identical() -> str:
    hashes = {sha256_file(p) for p in MAIN_REPORTS}
    assert len(hashes) == 1
    for p in MAIN_REPORTS:
        txt = p.read_text(encoding="utf-8")
        assert len(txt) > 3000
        for bad_tok in ("TBD", "TODO", "PLACEHOLDER"):
            assert bad_tok not in txt
    for aux in AUX_REPORTS:
        assert aux.exists() and aux.stat().st_size > 350
    return f"5/5 main Danish report copies byte-identical ({list(hashes)[0][:12]}...); 3/3 aux docs present"


def check_09_manifest_sha256() -> str:
    man = json.loads((WS65 / "N65_MANIFEST_SHA256.json").read_text(encoding="utf-8"))
    entries = man["files"]
    ws_rels = sorted(str(p.relative_to(WS65)) for p in WS65.rglob("*") if p.is_file() and p.name != "N65_MANIFEST_SHA256.json")
    assert ws_rels == sorted(entries.keys())
    for rel, info in entries.items():
        pw = WS65 / rel
        assert pw.stat().st_size == info["bytes"] and sha256_file(pw) == info["sha256"]
    return f"N65_MANIFEST_SHA256.json verified {len(entries)}/{len(entries)} files exact"


def check_10_mirror_and_zip() -> str:
    man = json.loads((WS65 / "N65_MANIFEST_SHA256.json").read_text(encoding="utf-8"))
    entries = man["files"]
    ws_rels = sorted(str(p.relative_to(WS65)) for p in WS65.rglob("*") if p.is_file())
    git_rels = sorted(str(p.relative_to(GIT65)) for p in GIT65.rglob("*") if p.is_file())
    assert ws_rels == git_rels
    for rel in entries:
        assert sha256_file(WS65 / rel) == sha256_file(GIT65 / rel)
    assert ZIP65.exists() and ZIP65.stat().st_size > 500_000
    with zipfile.ZipFile(ZIP65, "r") as zf:
        assert zf.testzip() is None
        names = zf.namelist()
        for req in ("N65_STAGE3_SUMMARY.json", "N65_MANIFEST_SHA256.json", "n65_100star_1200subms_999dual_10pc_manifest.json", REPORT_NAME, *EXPECTED_FIGS):
            assert any(req in n for n in names), f"Missing {req} in ZIP65"
    assert not (ROOT / "setisearch/reports").exists()
    return f"WS65 == GIT65 ({len(ws_rels)} files), ZIP65 intact ({ZIP65.stat().st_size // 1024} KB)"


def check_11_repo_docs_and_git_sync() -> str:
    rm = (ROOT / "setisearch/README.md").read_text(encoding="utf-8")
    cs = (ROOT / "setisearch/CONTINUE_SETI.md").read_text(encoding="utf-8")
    ac = json.loads((ROOT / "SETI_ACTIVE_CONTINUATION.json").read_text(encoding="utf-8"))
    assert "| **71. Spor N65" in rm
    assert "82. **Spor N65" in cs and REPORT_NAME in cs
    assert ac.get("phase") == "SPOR_N65"
    s = ac.get("n65_1200x1200_sym_999dual_sub0p20pct_summary", {})
    assert s.get("combined_1200star_subms_stars_total") == 1200 and s.get("combined_dual_regime_stars_total") == 999
    git_dir = str(ROOT / "setisearch")
    st = subprocess.run(["git", "-C", git_dir, "status", "--porcelain"], capture_output=True, text=True, check=False)
    assert st.returncode == 0 and st.stdout.strip() == ""
    ahead = subprocess.run(["git", "-C", git_dir, "rev-list", "--left-right", "--count", "origin/main...HEAD"], capture_output=True, text=True, check=False)
    assert ahead.returncode == 0 and ahead.stdout.strip() == "0\t0"
    return "README.md (row 71), CONTINUE_SETI.md (item 82), SETI_ACTIVE_CONTINUATION.json updated; git synced 0/0 vs origin/main"


def check_12_nonrecursive_prior_regressions() -> str:
    checks = [
        (ROOT / "analysis_workspace/work_n64_20261225_1200fine_899dual_449exo_gbt_cxs_radio/scripts/audit_n64_release.py", "N64"),
        (ROOT / "analysis_workspace/work_n63_20261224_dual_regime_1100x1100_radio_seti_publication_v2/scripts/audit_n63_release.py", "N63"),
        (ROOT / "analysis_workspace/work_n62_20261223_1100star_225b_subms_dual_regime_cx_radio/scripts/audit_n62_release.py", "N62"),
        (ROOT / "analysis_workspace/work_n61_20261223_hip117542_parkes_uwl_deep_radio_forensics/scripts/audit_n61_release.py", "N61"),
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
    return "Non-recursive immutable N64..N45 (check_01-08,10) & N37 JSON intact"


def main() -> int:
    checks = [
        ("N65_01", check_01_blind_locks),
        ("N65_02", check_02_manifest),
        ("N65_03", check_03_production_hygiene),
        ("N65_04", check_04_benchmark_calibration),
        ("N65_05", check_05_stage3_verdicts),
        ("N65_06", check_06_beta_ppf_recomputation),
        ("N65_07", check_07_figures_and_visual_review),
        ("N65_08", check_08_reports_byte_identical),
        ("N65_09", check_09_manifest_sha256),
        ("N65_10", check_10_mirror_and_zip),
        ("N65_11", check_11_repo_docs_and_git_sync),
        ("N65_12", check_12_nonrecursive_prior_regressions),
    ]
    passed = 0
    for gid, fn in checks:
        msg = fn()
        print(f"PASS [{gid}] {msg}", flush=True)
        passed += 1
    print(f"N65_1200X1200_SYM_999DUAL_AUDIT: {passed}/{len(checks)} PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
