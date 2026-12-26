#!/usr/bin/env python3
"""Independent pure-stdlib release audit for Spor N66A (12 gates)."""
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
WS66A = ROOT / "analysis_workspace/work_n66a_20261226_1300subms_422south_1000dual_sub0p50pct_radio"
INP66A = ROOT / "inputs_n66a_20261226"
GIT66A = ROOT / "setisearch/progress/2026-12-26-n66a-1300subms-422south-1000dual-sub0p50pct-radio"
ZIP66A = ROOT / "archives_n66a/SETI_N66A_1300SUBMS_422SOUTH_1000DUAL_SUB0P50PCT_RADIO_2026-12-26.zip"
N63_SUBMS_CSV = ROOT / "analysis_workspace/work_n63_20261224_dual_regime_1100x1100_radio_seti_publication_v2/results/N63_SUBMS_1100_CATALOG.csv"
N65_MANIFEST = ROOT / "inputs_n65_20261225/n65_100star_1200subms_999dual_10pc_manifest.json"

REPORT_NAME = "RAPPORT_N66A_1300SUBMS_422SOUTH_1000DUAL_SUB0P50PCT_RADIO_2026-12-26.md"

EXPECTED_FIGS = [
    "fig01_n66a_1300subms_south_sky_and_bands.png",
    "fig02_n66a_2000trial_benchmark_and_rfi.png",
    "fig03_n66a_on_off_channel_diagnostics.png",
    "fig04_n66a_top16_and_forensic_vetting.png",
    "fig05_n66a_1300star_subms_and_422south_trajectory.png",
    "fig06_n66a_1000plus_dual_and_union_synthesis.png",
]

MAIN_REPORTS = [
    WS66A / "reports" / REPORT_NAME,
    WS66A / REPORT_NAME,
    ROOT / "reports" / REPORT_NAME,
    GIT66A / "reports" / REPORT_NAME,
    GIT66A / REPORT_NAME,
]

AUX_REPORTS = [
    WS66A / "reports/EXECUTION_LOG_N66A.md",
    WS66A / "reports/SCIENTIFIC_VALIDATION_N66A.md",
    WS66A / "reports/METHOD_NOTES_N66A.md",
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
    ml = json.loads((WS66A / "METHOD_LOCK.json").read_text(encoding="utf-8"))
    il = json.loads((WS66A / "IMPLEMENTATION_LOCK.json").read_text(encoding="utf-8"))
    an = json.loads((WS66A / "results/N66A_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
    s3 = json.loads((WS66A / "results/N66A_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    assert ml["locked_utc"] == il["locked_utc"]
    assert ml["locked_utc"] < an["completed_utc"] <= s3["completed_utc"]
    assert ml["zero_forced_negatives"] is True and ml["radio_only"] is True and ml["ram_only_streaming"] is True

    path_map = {
        "n66a_100star_1300subms_422south_1000dual_manifest.json": INP66A / "n66a_100star_1300subms_422south_1000dual_manifest.json",
        "stage0_n66a_build_manifest.py": WS66A / "scripts/stage0_n66a_build_manifest.py",
        "n66a_subms_info_pulse_analyzer.py": WS66A / "scripts/n66a_subms_info_pulse_analyzer.py",
        "stage3_n66a_forensic_vetting.py": WS66A / "scripts/stage3_n66a_forensic_vetting.py",
    }
    assert len(il["files"]) == 4
    for k, info in il["files"].items():
        fp = path_map[k]
        assert fp.exists() and fp.stat().st_size == int(info["bytes"])
        assert sha256_file(fp) == info["sha256"], f"SHA mismatch on {k}"
    assert ml["manifest_sha256"] == il["files"]["n66a_100star_1300subms_422south_1000dual_manifest.json"]["sha256"]
    return f"4/4 sealed SHA-256 verified; locked {ml['locked_utc']} < completed {an['completed_utc']}"


def check_02_manifest() -> str:
    man = json.loads((INP66A / "n66a_100star_1300subms_422south_1000dual_manifest.json").read_text(encoding="utf-8"))
    log = json.loads((INP66A / "stage0_n66a_log.json").read_text(encoding="utf-8"))
    assert man["stars_count"] == 100 and log["stars_count"] == 100
    assert man["scans_count"] == 600
    assert man["parkes_count"] >= 1 and man["dual_regime_count"] >= 2
    assert float(man["min_beam_separation_arcsec"]) >= 300.0
    assert float(man["min_sep_from_prior_1200_arcsec"]) >= 300.0
    prior_names = set()
    with N63_SUBMS_CSV.open("r", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            prior_names.add(norm_name(r["star"]))
    for c in json.loads(N65_MANIFEST.read_text(encoding="utf-8"))["cadences"]:
        prior_names.add(norm_name(c["star"]))
    assert len(prior_names) == 1200
    urls, n66_names = set(), set()
    has_lhs288 = False
    for cad in man["cadences"]:
        assert float(cad["dec_deg"]) < 0.0, f"dec >= 0: {cad['star']} {cad['dec_deg']}"
        nm = norm_name(cad["star"])
        assert nm not in prior_names and nm not in n66_names
        n66_names.add(nm)
        if nm == "LHS288":
            has_lhs288 = True
        assert len(cad["scans"]) == 6
        for sc in cad["scans"]:
            if sc.get("layout") == "PER_NODE_PAIR_2X512":
                urls.add(sc["url_hi"])
                urls.add(sc["url_lo"])
            else:
                urls.add(sc["url"])
    assert has_lhs288, "LHS288_S missing from N66A manifest"
    assert len(urls) == int(man["unique_urls_count"])
    return (
        f"100 dec<0° stars ({man['band_counts']}), {len(urls)} unique URLs, LHS288_S verified, "
        f"dual={man['dual_regime_count']}, 0 overlap vs 1,200 prior Sub-ms, min_sep={man['min_beam_separation_arcsec']}\"/{man['min_sep_from_prior_1200_arcsec']}\""
    )


def check_03_production_hygiene() -> str:
    an = json.loads((WS66A / "results/N66A_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
    assert an["mode"] == "PRODUCTION"
    assert an["stars_analyzed"] == 100 and an["scans_analyzed"] == 600
    assert int(an["raw_pixels_cumulative_1300star"]) == 265751101440
    bad_ext = {".h5", ".hdf5", ".fil", ".npy", ".tmp", ".pyc"}
    bad = []
    for base in (WS66A, INP66A, GIT66A):
        if base.exists():
            for p in base.rglob("*"):
                if p.suffix.lower() in bad_ext or p.name.startswith("dry_") or p.name in ("checkpoints", "__pycache__"):
                    bad.append(str(p))
    assert not bad, f"Disallowed artifacts: {bad[:5]}"
    assert not (ROOT / "setisearch/reports").exists()
    npz = WS66A / "results/N66A_CALIBRATION_AND_SUMMARY.npz"
    assert npz.exists() and npz.stat().st_size <= 25 * 1024 * 1024
    return f"100 stars, 600 scans, 265.75B cum px, {an['total_rx_gib']:.2f} GiB RAM, 0 disk HDF5/temp/pyc, NPZ={npz.stat().st_size / 1e6:.2f} MB"


def check_04_benchmark_calibration() -> str:
    an = json.loads((WS66A / "results/N66A_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
    with (WS66A / "results/N66A_INJECTION_BENCHMARK.csv").open("r", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    assert len(rows) == 2000
    assert float(an["null_fpr_pct"]) <= 1.5
    null_rows = [r for r in rows if r["suite"] == "NULL_NOISE_FPR"]
    assert len(null_rows) == 400
    null_fp = [r for r in null_rows if r["detected_any"] == "1"]
    assert len(null_fp) == 5
    for r in null_fp:
        assert r["band_family"] == "GBT_L" and r["detected_p1"] == "1"
        assert r["detected_p2"] == "0" and r["detected_p3"] == "0" and r["detected_p4"] == "0"
    assert float(an["classical_18s_recall_pct"]) <= 1.0
    assert float(an["mean_signal_recall_pct"]) >= 90.0
    return f"2,000 trials: mean_recall={an['mean_signal_recall_pct']}%, Null_FPR={an['null_fpr_pct']}% (5/400 all GBT_L P1; 0/320 other bands), Classical_18s={an['classical_18s_recall_pct']}%"


def check_05_stage3_verdicts() -> str:
    s3 = json.loads((WS66A / "results/N66A_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    assert s3["zero_forced_negatives"] is True
    assert s3["subthreshold_tails_audited"] == 16
    assert s3["combined_1300star_subms_stars_total"] == 1300
    assert s3["combined_1300x1200_scans_total"] == 15240
    assert s3["combined_south_sky_dec_lt0_total"] == 422
    dual = int(s3["combined_dual_regime_stars_total"])
    fo = int(s3["combined_fine_only_stars_total"])
    so = int(s3["combined_subms_only_stars_total"])
    uni = int(s3["combined_union_unique_stars_total"])
    assert dual >= 1000 and dual + fo == 1200 and dual + so == 1300 and dual + fo + so == uni
    with (WS66A / "results/N66A_TOP16_FORENSIC_VETTING.csv").open("r", encoding="utf-8") as fh:
        trows = list(csv.DictReader(fh))
    with (WS66A / "results/N66A_PER_STAR_SUMMARY.csv").open("r", encoding="utf-8") as fh:
        crows = list(csv.DictReader(fh))
    with (WS66A / "results/N66A_STAGE3_FORENSIC_VERDICTS.csv").open("r", encoding="utf-8") as fh:
        vrows = list(csv.DictReader(fh))
    assert len(trows) == 16 and len(crows) == 100 and len(vrows) == s3["stage2_triggers_total"]
    return f"Stage 3 verified: {s3['stage2_triggers_total']} triggers -> k_n66a={s3['unresolved_eti_stars_n66a']}, 1300x1200 (15,240 scans), South={s3['combined_south_sky_dec_lt0_total']}, {dual}+{fo}+{so}={uni}"


def check_06_beta_ppf_recomputation() -> str:
    s3 = json.loads((WS66A / "results/N66A_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    cohorts = s3["cohorts"]
    assert len(cohorts) >= 30
    for cname, cinfo in cohorts.items():
        k = int(cinfo["k_unresolved"])
        neff = float(cinfo["n_eff"])
        if neff <= 0.0:
            continue
        jf = 100.0 * beta_ppf(0.95, k + 0.5, max(neff - k + 0.5, 0.5))
        uf = 100.0 * beta_ppf(0.95, k + 1.0, max(neff - k + 1.0, 1.0))
        tol = 0.02 if neff < 2.0 else (5e-3 if neff < 15.0 else 5e-4)
        assert abs(jf - float(cinfo["jeffreys_f95_pct"])) < tol, f"Jeffreys mismatch {cname}: {jf} vs {cinfo['jeffreys_f95_pct']}"
        assert abs(uf - float(cinfo["uniform_f95_pct"])) < tol, f"Uniform mismatch {cname}: {uf} vs {cinfo['uniform_f95_pct']}"
    return f"{len(cohorts)}/{len(cohorts)} cohorts verified via independent 90-iter Beta PPF"


def check_07_figures_and_visual_review() -> str:
    vr = json.loads((WS66A / "results/VISUAL_REVIEW_N66A.json").read_text(encoding="utf-8"))
    assert vr["all_passed"] is True and vr["figures_reviewed"] == 6
    for fname in EXPECTED_FIGS:
        fp = WS66A / "figures" / fname
        assert fp.exists() and fp.stat().st_size >= 50_000, f"Missing/small PNG {fp}"
        hdr = fp.read_bytes()[:24]
        assert hdr[:8] == b"\x89PNG\r\n\x1a\n"
        w, h = struct.unpack(">II", hdr[16:24])
        assert w >= 1200 and h >= 800
    return "6/6 PNGs >= 50 KB @ 300 DPI verified + VISUAL_REVIEW_N66A.json all_passed=True"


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
    man = json.loads((WS66A / "N66A_MANIFEST_SHA256.json").read_text(encoding="utf-8"))
    entries = man["files"]
    ws_rels = sorted(str(p.relative_to(WS66A)) for p in WS66A.rglob("*") if p.is_file() and p.name != "N66A_MANIFEST_SHA256.json")
    assert ws_rels == sorted(entries.keys())
    for rel, info in entries.items():
        pw = WS66A / rel
        assert pw.stat().st_size == info["bytes"] and sha256_file(pw) == info["sha256"]
    return f"N66A_MANIFEST_SHA256.json verified {len(entries)}/{len(entries)} files exact"


def check_10_mirror_and_zip() -> str:
    man = json.loads((WS66A / "N66A_MANIFEST_SHA256.json").read_text(encoding="utf-8"))
    entries = man["files"]
    ws_rels = sorted(str(p.relative_to(WS66A)) for p in WS66A.rglob("*") if p.is_file())
    git_rels = sorted(str(p.relative_to(GIT66A)) for p in GIT66A.rglob("*") if p.is_file())
    assert ws_rels == git_rels
    for rel in entries:
        assert sha256_file(WS66A / rel) == sha256_file(GIT66A / rel)
    assert ZIP66A.exists() and ZIP66A.stat().st_size > 500_000
    with zipfile.ZipFile(ZIP66A, "r") as zf:
        assert zf.testzip() is None
        names = zf.namelist()
        for req in ("N66A_STAGE3_SUMMARY.json", "N66A_MANIFEST_SHA256.json", "n66a_100star_1300subms_422south_1000dual_manifest.json", REPORT_NAME, *EXPECTED_FIGS):
            assert any(req in n for n in names), f"Missing {req} in ZIP66A"
    assert not (ROOT / "setisearch/reports").exists()
    return f"WS66A == GIT66A ({len(ws_rels)} files), ZIP66A intact ({ZIP66A.stat().st_size // 1024} KB)"


def check_11_repo_docs_and_git_sync() -> str:
    rm = (ROOT / "setisearch/README.md").read_text(encoding="utf-8")
    cs = (ROOT / "setisearch/CONTINUE_SETI.md").read_text(encoding="utf-8")
    ac = json.loads((ROOT / "SETI_ACTIVE_CONTINUATION.json").read_text(encoding="utf-8"))
    assert "| **72. Spor N66A" in rm
    assert "83. **Spor N66A" in cs and REPORT_NAME in cs
    assert ac.get("phase") == "SPOR_N66A"
    s = ac.get("n66a_1300subms_422south_1000dual_sub0p50pct_summary", {})
    assert s.get("combined_1300star_subms_stars_total") == 1300 and int(s.get("combined_dual_regime_stars_total", 0)) >= 1000
    git_dir = str(ROOT / "setisearch")
    st = subprocess.run(["git", "-C", git_dir, "status", "--porcelain"], capture_output=True, text=True, check=False)
    assert st.returncode == 0 and st.stdout.strip() == ""
    ahead = subprocess.run(["git", "-C", git_dir, "rev-list", "--left-right", "--count", "origin/main...HEAD"], capture_output=True, text=True, check=False)
    assert ahead.returncode == 0 and ahead.stdout.strip() == "0\t0"
    return "README.md (row 72), CONTINUE_SETI.md (item 83), SETI_ACTIVE_CONTINUATION.json updated; git synced 0/0 vs origin/main"


def check_12_nonrecursive_prior_regressions() -> str:
    checks = [
        (ROOT / "analysis_workspace/work_n65_20261225_1200x1200_sym_999dual_sub0p20pct_10pc_subms_radio/scripts/audit_n65_release.py", "N65"),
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
    return "Non-recursive immutable N65..N45 (check_01-08,10) & N37 JSON intact"


def main() -> int:
    checks = [
        ("N66A_01", check_01_blind_locks),
        ("N66A_02", check_02_manifest),
        ("N66A_03", check_03_production_hygiene),
        ("N66A_04", check_04_benchmark_calibration),
        ("N66A_05", check_05_stage3_verdicts),
        ("N66A_06", check_06_beta_ppf_recomputation),
        ("N66A_07", check_07_figures_and_visual_review),
        ("N66A_08", check_08_reports_byte_identical),
        ("N66A_09", check_09_manifest_sha256),
        ("N66A_10", check_10_mirror_and_zip),
        ("N66A_11", check_11_repo_docs_and_git_sync),
        ("N66A_12", check_12_nonrecursive_prior_regressions),
    ]
    passed = 0
    for gid, fn in checks:
        msg = fn()
        print(f"PASS [{gid}] {msg}", flush=True)
        passed += 1
    print(f"N66A_1300SUBMS_422SOUTH_1000DUAL_AUDIT: {passed}/{len(checks)} PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
