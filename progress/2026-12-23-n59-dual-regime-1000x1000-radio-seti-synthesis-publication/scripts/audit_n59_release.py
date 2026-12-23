#!/usr/bin/env python3
"""Independent pure-stdlib release audit for Spor N59 (12 gates)."""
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
WS59 = ROOT / "analysis_workspace/work_n59_20261223_dual_regime_1000x1000_radio_seti_synthesis_publication"
INP59 = ROOT / "inputs_n59_20261223"
GIT59 = ROOT / "setisearch/progress/2026-12-23-n59-dual-regime-1000x1000-radio-seti-synthesis-publication"
ZIP59 = ROOT / "archives_n59/SETI_N59_DUAL_REGIME_1000X1000_RADIO_SETI_SYNTHESIS_PUBLICATION_2026-12-23.zip"

TEX_NAME = "ANDERSEN_2026_RADIO_DUAL_REGIME_1000X1000_SETI.tex"
PDF_NAME = "ANDERSEN_2026_RADIO_DUAL_REGIME_1000X1000_SETI.pdf"
TAR_NAME = "arxiv_submission_andersen2026_radio_dual_regime_n59.tar.gz"
REPORT_NAME = "RAPPORT_N59_DUAL_REGIME_1000X1000_RADIO_SETI_SYNTHESIS_PUBLICATION_2026-12-23.md"

EXPECTED_FIGS = [
    "fig01_n59_allsky_dual_regime_1000x1000_map.png",
    "fig02_n59_campaign_growth_and_k0_trajectory.png",
    "fig03_n59_blindspot_benchmark_and_forensic_ledger.png",
    "fig04_n59_eirp_and_pulse_energy_rate_limits.png",
    "fig05_n59_four_band_and_exoplanet_symmetry.png",
    "fig06_n59_distance_shell_and_dual_regime_venn.png",
]

MAIN_REPORTS = [
    WS59 / "reports" / REPORT_NAME,
    WS59 / REPORT_NAME,
    ROOT / "reports" / REPORT_NAME,
    GIT59 / "reports" / REPORT_NAME,
    GIT59 / REPORT_NAME,
]

AUX_REPORTS = [
    WS59 / "reports/EXECUTION_LOG_N59.md",
    WS59 / "reports/SCIENTIFIC_VALIDATION_N59.md",
    WS59 / "reports/METHOD_NOTES_N59.md",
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
    ml = json.loads((WS59 / "METHOD_LOCK.json").read_text(encoding="utf-8"))
    il = json.loads((WS59 / "IMPLEMENTATION_LOCK.json").read_text(encoding="utf-8"))
    syn = json.loads((WS59 / "results/N59_SYNTHESIS_SUMMARY.json").read_text(encoding="utf-8"))
    s3 = json.loads((WS59 / "results/N59_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))

    assert ml["locked_utc"] == il["locked_utc"]
    assert ml["locked_utc"] < syn["completed_utc"] <= s3["completed_utc"]
    assert ml["zero_forced_negatives"] is True and ml["radio_only"] is True and ml["offline_reproducible"] is True

    path_map = {
        "n59_dual_regime_lineage_manifest.json": INP59 / "n59_dual_regime_lineage_manifest.json",
        "stage0_n59_build_lineage_manifest.py": WS59 / "scripts/stage0_n59_build_lineage_manifest.py",
        "n59_dual_regime_master_synthesizer.py": WS59 / "scripts/n59_dual_regime_master_synthesizer.py",
        "stage3_n59_build_publication_bundle.py": WS59 / "scripts/stage3_n59_build_publication_bundle.py",
    }
    assert set(il["files"].keys()) == set(path_map.keys())
    for k, info in il["files"].items():
        fp = path_map[k]
        assert fp.exists(), f"Missing locked file {k}"
        assert Path(info["path"]) == fp, f"Path mismatch on {k}"
        assert fp.stat().st_size == info["bytes"], f"Size mismatch on {k}"
        assert sha256_file(fp) == info["sha256"], f"SHA-256 mismatch on {k}"
    assert sha256_file(path_map["n59_dual_regime_lineage_manifest.json"]) == ml["manifest_sha256"]
    return f"4/4 sealed locks intact (locked_utc={ml['locked_utc']} < completed_utc={syn['completed_utc']})"


def check_02_lineage_manifest() -> str:
    mp = INP59 / "n59_dual_regime_lineage_manifest.json"
    man = json.loads(mp.read_text(encoding="utf-8"))
    s0 = json.loads((INP59 / "stage0_n59_log.json").read_text(encoding="utf-8"))
    assert man.get("errors", []) == [] or len(man.get("errors", [])) == 0
    assert s0.get("errors", 0) == 0

    fine_c = man.get("fine_surveys", [])
    subms_c = man.get("subms_surveys", [])
    for_c = man.get("forensic_campaigns", [])
    assert len(fine_c) == 16 and len(subms_c) == 13 and len(for_c) == 8
    total_c = len(fine_c) + len(subms_c) + len(for_c)
    assert total_c == 37

    hashed_count = 0
    def verify_entry(obj: object) -> None:
        nonlocal hashed_count
        if isinstance(obj, dict):
            if "path" in obj and "sha256" in obj and "bytes" in obj:
                fp = Path(obj["path"])
                assert fp.exists(), f"Missing lineage file {fp}"
                assert fp.stat().st_size == obj["bytes"], f"Size mismatch lineage file {fp}"
                assert sha256_file(fp) == obj["sha256"], f"SHA-256 mismatch lineage file {fp}"
                hashed_count += 1
            else:
                for v in obj.values():
                    verify_entry(v)
        elif isinstance(obj, list):
            for it in obj:
                verify_entry(it)

    verify_entry(man)
    assert hashed_count == 123, f"Expected 123 hashed lineage files, got {hashed_count}"
    return f"37 campaigns (16 Fine + 13 Sub-ms + 8 Forensics), {hashed_count}/123 hashed files verified exact"


def check_03_production_hygiene() -> str:
    bad_ext = {".h5", ".hdf5", ".fil", ".npy", ".tmp", ".pyc"}
    for base in (WS59, INP59):
        for p in base.rglob("*"):
            assert "__pycache__" not in p.parts, f"Found __pycache__: {p}"
            assert "checkpoints" not in p.parts, f"Found checkpoints: {p}"
            if p.is_file():
                assert p.suffix.lower() not in bad_ext, f"Forbidden file type: {p}"
                assert not p.name.startswith("dry_"), f"Leftover dry_ file: {p}"
    assert not (ROOT / "setisearch/reports").exists(), "Forbidden setisearch/reports directory exists"
    return "Clean WS59/INP59 trees (0 HDF5/npy/tmp/pyc/dry_/__pycache__); no setisearch/reports/"


def check_04_master_catalog_counts() -> str:
    syn = json.loads((WS59 / "results/N59_SYNTHESIS_SUMMARY.json").read_text(encoding="utf-8"))
    assert syn["campaigns_total"] == 37
    assert syn["fine_stats"]["n_unique_stars"] == 1000
    assert syn["subms_stats"]["n_unique_stars"] == 1000
    assert syn["combined_cadences_total"] == 2040
    assert syn["combined_scans_total"] == 12240
    assert syn["combined_stage2_triggers_total"] == 158
    assert syn["external_contacts"] == 0 and syn["unresolved_eti_count"] == 0
    assert syn["union_meta"]["dual_regime_total"] == 693
    assert syn["union_meta"]["union_unique_total"] == 1307
    assert syn["union_meta"]["exact_name_overlap"] == 692
    assert syn["union_meta"]["coord_60arcsec_extra_matches"] == 1

    def count_rows(p: Path) -> int:
        with p.open("r", encoding="utf-8", newline="") as f:
            return sum(1 for _ in csv.DictReader(f))

    assert count_rows(WS59 / "results/N59_FINE_1000_CATALOG.csv") == 1000
    assert count_rows(WS59 / "results/N59_SUBMS_1000_CATALOG.csv") == 1000
    assert count_rows(WS59 / "results/N59_UNIFIED_MASTER_CATALOG.csv") == 1307
    assert count_rows(WS59 / "results/N59_CAMPAIGN_LINEAGE_37.csv") == 37
    return "1,000 Fine + 1,000 Sub-ms, 2,040 cad., 12,240 scans, 1,307 Union, 693 Dual-Regime, 158->k=0"


def check_05_publication_bundle() -> str:
    s3 = json.loads((WS59 / "results/N59_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    pub = WS59 / "publication"
    tabs = pub / "tables"
    assert s3["tables_count"] == 5 and s3["tables_verified_fits"] is True
    for t in s3["tables"]:
        stem = t["table"]
        assert t["fits_verified"] is True
        for ext in ("csv", "fits", "mrt"):
            fp = tabs / f"{stem}.{ext}"
            assert fp.exists(), f"Missing {fp}"
            assert fp.stat().st_size == t[ext]["bytes"], f"Size mismatch {fp}"
            assert sha256_file(fp) == t[ext]["sha256"], f"SHA mismatch {fp}"
    assert (tabs / "VizieR_ReadMe.txt").exists() and (tabs / "VizieR_ReadMe.txt").stat().st_size > 400
    assert (pub / "DATA_AVAILABILITY_AND_REPRODUCIBILITY.md").exists()

    tex = pub / TEX_NAME
    pdf = pub / PDF_NAME
    tar = pub / TAR_NAME
    assert tex.exists() and tex.stat().st_size > 10_000
    assert pdf.exists() and pdf.stat().st_size > 500_000
    assert pdf.read_bytes()[:5] == b"%PDF-"
    pi = subprocess.run(["pdfinfo", str(pdf)], capture_output=True, text=True, check=False)
    assert pi.returncode == 0
    pages = int(next(line.split(":")[1].strip() for line in pi.stdout.splitlines() if line.startswith("Pages:")))
    assert pages >= 6, f"Expected >=6 pages, got {pages}"

    assert tar.exists() and tar.stat().st_size > 500_000
    with tarfile.open(tar, "r:gz") as tf:
        names = set(tf.getnames())
    for req in ["00README.XXX", TEX_NAME, *EXPECTED_FIGS]:
        assert req in names, f"Missing {req} in arXiv tarball"
    return f"5/5 table trios (15 files), VizieR_ReadMe, .tex, {pages}-pg PDF, arXiv .tar.gz ({len(names)} members) verified"


def check_06_beta_ppf_recomputation() -> str:
    syn = json.loads((WS59 / "results/N59_SYNTHESIS_SUMMARY.json").read_text(encoding="utf-8"))
    checked = 0
    for name, c in syn["cohorts"].items():
        neff = float(c["n_eff"])
        k = int(c["k_unresolved"])
        tol = 5e-4 if neff >= 20.0 else 1e-3
        if neff <= 0.0:
            assert c["jeffreys_f95_pct"] == 100.0 and c["uniform_f95_pct"] == 100.0
        else:
            j = 100.0 * beta_ppf(0.95, k + 0.5, neff - k + 0.5)
            u = 100.0 * beta_ppf(0.95, k + 1.0, neff - k + 1.0)
            assert abs(j - c["jeffreys_f95_pct"]) <= tol, f"{name} Jeffreys {j} vs {c['jeffreys_f95_pct']}"
            assert abs(u - c["uniform_f95_pct"]) <= tol, f"{name} Uniform {u} vs {c['uniform_f95_pct']}"
        checked += 1
    for curve_name in ("fine_rate_curve", "subms_rate_curve"):
        for r in syn[curve_name]:
            neff = float(r["n_eff"])
            k = int(r["k_unresolved"])
            tol = 5e-4 if neff >= 20.0 else 1e-3
            if neff <= 0.0:
                assert r["jeffreys_f95_pct"] == 100.0 and r["uniform_f95_pct"] == 100.0
            else:
                j = 100.0 * beta_ppf(0.95, k + 0.5, neff - k + 0.5)
                u = 100.0 * beta_ppf(0.95, k + 1.0, neff - k + 1.0)
                assert abs(j - r["jeffreys_f95_pct"]) <= tol, f"{curve_name} {r['threshold_label']} J"
                assert abs(u - r["uniform_f95_pct"]) <= tol, f"{curve_name} {r['threshold_label']} U"
            checked += 1
    return f"Independent 90-iter Beta PPF exact across {checked}/{checked} cohorts & EIRP/E_iso grid points"


def check_07_figures_and_visual_review() -> str:
    for fn in EXPECTED_FIGS:
        fp = WS59 / "figures" / fn
        assert fp.exists() and fp.stat().st_size >= 50_000, f"Missing/tiny figure {fp}"
        assert fp.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n", f"Invalid PNG header {fp}"
    vr = json.loads((WS59 / "results/VISUAL_REVIEW_N59.json").read_text(encoding="utf-8"))
    assert vr.get("figures_reviewed") == 6 and vr.get("pdf_pages") == 8 and vr.get("all_passed") is True
    return "6/6 PNGs (>=50 KB, valid header) & VISUAL_REVIEW_N59.json (6 figs, 8 PDF pages, all_passed=True)"


def check_08_reports_byte_identical() -> str:
    hashes = set()
    for rp in MAIN_REPORTS:
        assert rp.exists() and rp.stat().st_size > 1500, f"Missing/tiny report {rp}"
        txt = rp.read_text(encoding="utf-8")
        for bad in ("TBD", "TODO", "PLACEHOLDER"):
            assert bad not in txt, f"Found {bad} in {rp}"
        hashes.add(sha256_file(rp))
    assert len(hashes) == 1, f"Main report copies diverged: {hashes}"
    for aux in AUX_REPORTS:
        assert aux.exists() and aux.stat().st_size > 400, f"Missing/tiny aux report {aux}"
    return f"5/5 main Danish report copies byte-identical ({list(hashes)[0][:12]}...); 3/3 aux docs present"


def check_09_manifest_sha256() -> str:
    man = json.loads((WS59 / "N59_MANIFEST_SHA256.json").read_text(encoding="utf-8"))
    entries = man["files"]
    ws_rels = sorted(str(p.relative_to(WS59)) for p in WS59.rglob("*") if p.is_file() and p.name != "N59_MANIFEST_SHA256.json")
    assert ws_rels == sorted(entries.keys()), "Manifest file list diverges from WS59 tree"
    for rel, info in entries.items():
        pw = WS59 / rel
        assert pw.stat().st_size == info["bytes"] and sha256_file(pw) == info["sha256"], f"SHA mismatch {rel}"
    return f"N59_MANIFEST_SHA256.json verified {len(entries)}/{len(entries)} files exact"


def check_10_mirror_and_zip() -> str:
    man = json.loads((WS59 / "N59_MANIFEST_SHA256.json").read_text(encoding="utf-8"))
    entries = man["files"]
    ws_rels = sorted(str(p.relative_to(WS59)) for p in WS59.rglob("*") if p.is_file())
    git_rels = sorted(str(p.relative_to(GIT59)) for p in GIT59.rglob("*") if p.is_file())
    assert ws_rels == git_rels, "WS59 != GIT59 file set"
    for rel in entries:
        assert sha256_file(WS59 / rel) == sha256_file(GIT59 / rel)
    assert ZIP59.exists() and ZIP59.stat().st_size > 1_000_000
    with zipfile.ZipFile(ZIP59, "r") as zf:
        assert zf.testzip() is None
        names = zf.namelist()
        for req in (
            "N59_SYNTHESIS_SUMMARY.json",
            "N59_STAGE3_SUMMARY.json",
            "N59_MANIFEST_SHA256.json",
            "n59_dual_regime_lineage_manifest.json",
            PDF_NAME,
            TEX_NAME,
            TAR_NAME,
            "VizieR_ReadMe.txt",
            REPORT_NAME,
            *EXPECTED_FIGS,
        ):
            assert any(req in n for n in names), f"Missing {req} in ZIP59"
    assert not (ROOT / "setisearch/reports").exists()
    return f"WS59 == GIT59 ({len(ws_rels)} files), ZIP59 intact ({ZIP59.stat().st_size // 1024} KB)"


def check_11_repo_docs_and_git_sync() -> str:
    rm = (ROOT / "setisearch/README.md").read_text(encoding="utf-8")
    cs = (ROOT / "setisearch/CONTINUE_SETI.md").read_text(encoding="utf-8")
    ac = json.loads((ROOT / "SETI_ACTIVE_CONTINUATION.json").read_text(encoding="utf-8"))
    assert "| **65. Spor N59" in rm and "0,15171" in rm and "0,19746" in rm and "0,19901" in rm
    assert "76. **Spor N59" in cs and REPORT_NAME in cs
    assert ac.get("phase") == "SPOR_N59"
    s = ac.get("n59_dual_regime_1000x1000_publication_summary", {})
    assert s.get("external_contacts") == 0 and s.get("union_unique_stars") == 1307 and s.get("dual_regime_stars") == 693
    git_dir = str(ROOT / "setisearch")
    st = subprocess.run(["git", "-C", git_dir, "status", "--porcelain"], capture_output=True, text=True, check=False)
    assert st.returncode == 0 and st.stdout.strip() == "", f"Dirty git tree:\n{st.stdout}"
    ahead = subprocess.run(["git", "-C", git_dir, "rev-list", "--left-right", "--count", "origin/main...HEAD"], capture_output=True, text=True, check=False)
    assert ahead.returncode == 0 and ahead.stdout.strip() == "0\t0", f"Git not synced with origin/main: {ahead.stdout}"
    return "README.md (row 65), CONTINUE_SETI.md (item 76), SETI_ACTIVE_CONTINUATION.json updated; git synced 0/0 vs origin/main"


def check_12_nonrecursive_prior_regressions() -> str:
    checks = [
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
        assert len(fn_names) == 9, f"{prefix} expected 9 immutable check_01..08,10 functions, got {len(fn_names)}"
        for fn_name in fn_names:
            getattr(mod, fn_name)()

    n37_s3 = json.loads((ROOT / "analysis_workspace/work_n37_20261204_gbt_cxband_4_11ghz_subms_info_pulse/results/N37_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    assert n37_s3.get("external_contacts") == 0 and n37_s3.get("unresolved_eti_count") == 0
    return "Non-recursive immutable N58..N45 (check_01-08,10) & N37 JSON intact"


def main() -> int:
    checks = [
        ("N59_01", check_01_blind_locks),
        ("N59_02", check_02_lineage_manifest),
        ("N59_03", check_03_production_hygiene),
        ("N59_04", check_04_master_catalog_counts),
        ("N59_05", check_05_publication_bundle),
        ("N59_06", check_06_beta_ppf_recomputation),
        ("N59_07", check_07_figures_and_visual_review),
        ("N59_08", check_08_reports_byte_identical),
        ("N59_09", check_09_manifest_sha256),
        ("N59_10", check_10_mirror_and_zip),
        ("N59_11", check_11_repo_docs_and_git_sync),
        ("N59_12", check_12_nonrecursive_prior_regressions),
    ]
    passed = 0
    for gid, fn in checks:
        msg = fn()
        print(f"PASS [{gid}] {msg}", flush=True)
        passed += 1
    print(f"N59_DUAL_REGIME_1000X1000_PUB_AUDIT: {passed}/{len(checks)} PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
