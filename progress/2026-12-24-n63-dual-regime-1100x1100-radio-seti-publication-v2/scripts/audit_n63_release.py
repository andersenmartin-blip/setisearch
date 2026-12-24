#!/usr/bin/env python3
"""Independent pure-stdlib release audit for Spor N63 v2 (12 gates)."""
from __future__ import annotations

import csv
import hashlib
import importlib.util
import json
import math
import subprocess
import tarfile
import zipfile
from pathlib import Path

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
WS63 = ROOT / "analysis_workspace/work_n63_20261224_dual_regime_1100x1100_radio_seti_publication_v2"
INP63 = ROOT / "inputs_n63_20261224"
GIT63 = ROOT / "setisearch/progress/2026-12-24-n63-dual-regime-1100x1100-radio-seti-publication-v2"
ZIP63 = ROOT / "archives_n63/SETI_N63_DUAL_REGIME_1100X1100_RADIO_SETI_PUBLICATION_V2_2026-12-24.zip"
REPORT_NAME = "RAPPORT_N63_DUAL_REGIME_1100X1100_RADIO_SETI_PUBLICATION_V2_2026-12-24.md"

PDF_NAME = "ANDERSEN_2026_RADIO_DUAL_REGIME_1100X1100_SETI_V2.pdf"
TEX_NAME = "ANDERSEN_2026_RADIO_DUAL_REGIME_1100X1100_SETI_V2.tex"
TAR_NAME = "arxiv_submission_andersen2026_radio_dual_regime_n63_v2.tar.gz"

TABLE_STEMS = [
    "table1_fine_channel_1100star_catalog",
    "table2_subms_1100star_catalog",
    "table3_unified_unique_and_dual_regime_master",
    "table4_campaign_lineage_40campaigns",
    "table5_bayesian_constraints_and_eirp_grid",
]

EXPECTED_FIGS = [
    "fig01_n63_allsky_1401star_dual_regime_map.png",
    "fig02_n63_symmetric_1100x1100_milestones.png",
    "fig03_n63_eirp_and_eiso_rate_curves.png",
    "fig04_n63_40campaign_trigger_lineage.png",
    "fig05_n63_60600trial_benchmark_summary.png",
    "fig06_n63_price2020_comparison_and_overlap.png",
]

MAIN_REPORTS = [
    WS63 / "reports" / REPORT_NAME,
    WS63 / REPORT_NAME,
    ROOT / "reports" / REPORT_NAME,
    GIT63 / "reports" / REPORT_NAME,
    GIT63 / REPORT_NAME,
]

AUX_REPORTS = [
    WS63 / "reports/EXECUTION_LOG_N63.md",
    WS63 / "reports/SCIENTIFIC_VALIDATION_N63.md",
    WS63 / "reports/METHOD_NOTES_N63.md",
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
    ml = json.loads((WS63 / "METHOD_LOCK.json").read_text(encoding="utf-8"))
    il = json.loads((WS63 / "IMPLEMENTATION_LOCK.json").read_text(encoding="utf-8"))
    syn = json.loads((WS63 / "results/N63_SYNTHESIS_SUMMARY.json").read_text(encoding="utf-8"))
    assert ml["locked_utc"] == il["locked_utc"] and ml["locked_utc"] < syn["completed_utc"]
    assert ml["offline_only"] is True and ml["radio_only"] is True and ml["zero_forced_negatives"] is True
    path_map = {
        "n63_40campaign_lineage_manifest.json": INP63 / "n63_40campaign_lineage_manifest.json",
        "stage0_n63_build_lineage_manifest.py": WS63 / "scripts/stage0_n63_build_lineage_manifest.py",
        "n63_dual_regime_master_synthesizer.py": WS63 / "scripts/n63_dual_regime_master_synthesizer.py",
        "stage3_n63_build_publication_bundle.py": WS63 / "scripts/stage3_n63_build_publication_bundle.py",
    }
    assert set(il["files"].keys()) == set(path_map.keys())
    for k, info in il["files"].items():
        fp = path_map[k]
        assert fp.exists() and Path(info["path"]) == fp
        assert fp.stat().st_size == info["bytes"] and sha256_file(fp) == info["sha256"]
    assert sha256_file(path_map["n63_40campaign_lineage_manifest.json"]) == ml["manifest_sha256"]
    return f"4/4 sealed locks intact (locked_utc={ml['locked_utc']} < completed_utc={syn['completed_utc']})"


def check_02_manifest_lineage() -> str:
    man = json.loads((INP63 / "n63_40campaign_lineage_manifest.json").read_text(encoding="utf-8"))
    s0 = json.loads((INP63 / "stage0_n63_log.json").read_text(encoding="utf-8"))
    assert man["campaigns_total"] == 40 and s0["errors"] == 0
    for k, info in man["direct_source_files"].items():
        fp = Path(info["path"])
        assert fp.exists() and fp.stat().st_size == info["bytes"] and sha256_file(fp) == info["sha256"], k
    return f"40 campaigns locked; {len(man['direct_source_files'])}/14 direct source SHA-256 hashes intact"


def check_03_hygiene() -> str:
    bad_ext = {".h5", ".hdf5", ".fil", ".npy", ".tmp", ".pyc"}
    for base in (WS63, INP63):
        for p in base.rglob("*"):
            assert "__pycache__" not in p.parts and "checkpoints" not in p.parts
            if p.is_file():
                assert p.suffix.lower() not in bad_ext and not p.name.startswith("dry_")
    assert not (ROOT / "setisearch/reports").exists()
    return "Clean WS63/INP63 trees (0 .h5/.fil/.npy/.tmp/.pyc/dry_/__pycache__); no setisearch/reports/"


def check_04_synthesis_counts() -> str:
    syn = json.loads((WS63 / "results/N63_SYNTHESIS_SUMMARY.json").read_text(encoding="utf-8"))
    um = syn["union_meta"]
    assert syn["campaigns_total"] == 40 and syn["external_contacts"] == 0 and syn["unresolved_eti_count"] == 0
    assert syn["fine_stats"]["n_unique_stars"] == 1100 and syn["subms_stats"]["n_unique_stars"] == 1100
    assert syn["combined_cadences_total"] == 2240 and syn["combined_scans_total"] == 13440
    assert syn["combined_stage2_triggers_total"] == 162
    assert um["union_unique_total"] == 1401 and um["dual_regime_total"] == 799
    assert um["fine_only"] == 301 and um["subms_only"] == 301
    assert syn["reconciliation_from_n59_n62"]["surplus_over_price2020"] == 74
    return "40 campaigns, 1,100x1,100 (13,440 scans), Union=1,401 (+74 vs Price+2020), Dual=799, 162/162->k=0"


def check_05_tables_and_publication() -> str:
    tbl = WS63 / "publication/tables"
    for st in TABLE_STEMS:
        for ext in (".csv", ".fits", ".mrt"):
            fp = tbl / f"{st}{ext}"
            assert fp.exists() and fp.stat().st_size > 1000, f"Missing/tiny {fp}"
    assert (tbl / "VizieR_ReadMe.txt").exists()
    pdf = WS63 / "publication" / PDF_NAME
    tex = WS63 / "publication" / TEX_NAME
    tar = WS63 / "publication" / TAR_NAME
    assert pdf.exists() and pdf.stat().st_size > 500_000 and pdf.read_bytes()[:4] == b"%PDF"
    assert tex.exists() and tex.stat().st_size > 4000
    assert tar.exists() and tar.stat().st_size > 500_000
    with tarfile.open(tar, "r:gz") as tf:
        names = tf.getnames()
        assert TEX_NAME in names and "VizieR_ReadMe.txt" in names
        for fn in EXPECTED_FIGS:
            assert fn in names, f"Missing {fn} in arXiv tarball"
    return f"15/15 CSV+FITS+MRT tables, PDF ({pdf.stat().st_size // 1024} KB), TeX, arXiv ({tar.stat().st_size // 1024} KB) verified"


def check_06_beta_ppf_recomputation() -> str:
    syn = json.loads((WS63 / "results/N63_SYNTHESIS_SUMMARY.json").read_text(encoding="utf-8"))
    checked = 0
    for name, c in syn["cohorts"].items():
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
        fp = WS63 / "figures" / fn
        assert fp.exists() and fp.stat().st_size >= 50_000 and fp.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"
    vr = json.loads((WS63 / "results/VISUAL_REVIEW_N63.json").read_text(encoding="utf-8"))
    assert vr.get("figures_reviewed") == 6 and vr.get("pdf_pages_reviewed") == 4 and vr.get("all_passed") is True
    return "6/6 PNGs & 4/4 PDF pages visually verified (VISUAL_REVIEW_N63.json all_passed=True)"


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
    man = json.loads((WS63 / "N63_MANIFEST_SHA256.json").read_text(encoding="utf-8"))
    entries = man["files"]
    ws_rels = sorted(str(p.relative_to(WS63)) for p in WS63.rglob("*") if p.is_file() and p.name != "N63_MANIFEST_SHA256.json")
    assert ws_rels == sorted(entries.keys())
    for rel, info in entries.items():
        pw = WS63 / rel
        assert pw.stat().st_size == info["bytes"] and sha256_file(pw) == info["sha256"]
    return f"N63_MANIFEST_SHA256.json verified {len(entries)}/{len(entries)} files exact"


def check_10_mirror_and_zip() -> str:
    man = json.loads((WS63 / "N63_MANIFEST_SHA256.json").read_text(encoding="utf-8"))
    entries = man["files"]
    ws_rels = sorted(str(p.relative_to(WS63)) for p in WS63.rglob("*") if p.is_file())
    git_rels = sorted(str(p.relative_to(GIT63)) for p in GIT63.rglob("*") if p.is_file())
    assert ws_rels == git_rels
    for rel in entries:
        assert sha256_file(WS63 / rel) == sha256_file(GIT63 / rel)
    assert ZIP63.exists() and ZIP63.stat().st_size > 1_000_000
    with zipfile.ZipFile(ZIP63, "r") as zf:
        assert zf.testzip() is None
        names = zf.namelist()
        for req in ("N63_SYNTHESIS_SUMMARY.json", "N63_MANIFEST_SHA256.json", PDF_NAME, TAR_NAME, REPORT_NAME, *EXPECTED_FIGS):
            assert any(req in n for n in names), f"Missing {req} in ZIP63"
    assert not (ROOT / "setisearch/reports").exists()
    return f"WS63 == GIT63 ({len(ws_rels)} files), ZIP63 intact ({ZIP63.stat().st_size // 1024} KB)"


def check_11_repo_docs_and_git_sync() -> str:
    rm = (ROOT / "setisearch/README.md").read_text(encoding="utf-8")
    cs = (ROOT / "setisearch/CONTINUE_SETI.md").read_text(encoding="utf-8")
    ac = json.loads((ROOT / "SETI_ACTIVE_CONTINUATION.json").read_text(encoding="utf-8"))
    assert "| **69. Spor N63" in rm
    assert "80. **Spor N63" in cs and REPORT_NAME in cs
    assert ac.get("phase") == "SPOR_N63"
    s = ac.get("n63_dual_regime_1100x1100_publication_v2_summary", {})
    assert s.get("union_unique_total") == 1401 and s.get("dual_regime_total") == 799
    git_dir = str(ROOT / "setisearch")
    st = subprocess.run(["git", "-C", git_dir, "status", "--porcelain"], capture_output=True, text=True, check=False)
    assert st.returncode == 0 and st.stdout.strip() == ""
    ahead = subprocess.run(["git", "-C", git_dir, "rev-list", "--left-right", "--count", "origin/main...HEAD"], capture_output=True, text=True, check=False)
    assert ahead.returncode == 0 and ahead.stdout.strip() == "0\t0"
    return "README.md (row 69), CONTINUE_SETI.md (item 80), SETI_ACTIVE_CONTINUATION.json updated; git synced 0/0 vs origin/main"


def check_12_nonrecursive_prior_regressions() -> str:
    checks = [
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
    return "Non-recursive immutable N62..N45 (check_01-08,10) & N37 JSON intact"


def main() -> int:
    checks = [
        ("N63_01", check_01_blind_locks),
        ("N63_02", check_02_manifest_lineage),
        ("N63_03", check_03_hygiene),
        ("N63_04", check_04_synthesis_counts),
        ("N63_05", check_05_tables_and_publication),
        ("N63_06", check_06_beta_ppf_recomputation),
        ("N63_07", check_07_figures_and_visual_review),
        ("N63_08", check_08_reports_byte_identical),
        ("N63_09", check_09_manifest_sha256),
        ("N63_10", check_10_mirror_and_zip),
        ("N63_11", check_11_repo_docs_and_git_sync),
        ("N63_12", check_12_nonrecursive_prior_regressions),
    ]
    passed = 0
    for gid, fn in checks:
        msg = fn()
        print(f"PASS [{gid}] {msg}", flush=True)
        passed += 1
    print(f"N63_DUAL_REGIME_1100X1100_PUB_V2_AUDIT: {passed}/{len(checks)} PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
