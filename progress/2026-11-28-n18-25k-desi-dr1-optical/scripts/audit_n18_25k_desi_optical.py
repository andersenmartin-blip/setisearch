#!/usr/bin/env python3
"""12-Point Pure-Stdlib Audit for Spor N18 (25,000 DESI DR1 Full-Optical 360-980 nm)."""
from __future__ import annotations

import csv
import hashlib
import json
import subprocess
import zipfile
from pathlib import Path

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
WS17 = ROOT / "analysis_workspace/work_n17_20261128_100k_gaia_rvs_850nm"
WS18 = ROOT / "analysis_workspace/work_n18_20261128_25k_desi_dr1_optical"
INP18 = ROOT / "inputs_n18_20261128"
REPO = ROOT / "setisearch"
GIT18 = REPO / "progress/2026-11-28-n18-25k-desi-dr1-optical"
ZIP18 = ROOT / "archives_n18/SETI_N18_25K_DESI_DR1_OPTICAL_2026-11-28.zip"

EXPECTED_ANALYZER_SHA256 = "46031ed2d4a9eeb4f10e1319f469c36b26e111d1ea0627d458d2a3987d32e140"
EXPECTED_METHOD_SHA256 = "e320619736161d500fd065bf584dfd3859d7751be946002114fe1d0cba27a024"
EXPECTED_CATALOG_SHA256 = "ee7b0e75d828b156e7e8abfe0eb57f62c33bd15af4e585b2d0c9349c4a0a9c68"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def check(cond: bool, msg: str) -> None:
    if not cond:
        raise AssertionError(msg)


def main() -> int:
    passed = 0

    def run_check(cid: str, fn) -> None:
        nonlocal passed
        fn()
        passed += 1
        print(f"[PASS] {cid}")

    # N18_1: Prospective blind locks & sealed analyzer SHA-256
    def c1() -> None:
        il = json.loads((WS18 / "results/IMPLEMENTATION_LOCK.json").read_text(encoding="utf-8"))
        ml = json.loads((WS18 / "results/METHOD_LOCK.json").read_text(encoding="utf-8"))
        check(il.get("pre_acquisition_blind_lock") is True, "IMPLEMENTATION_LOCK not blind")
        check(ml.get("locked_utc") == il.get("sealed_utc"), "lock timestamp mismatch")
        check(il.get("analyzer_sha256") == EXPECTED_ANALYZER_SHA256, "impl analyzer sha mismatch")
        check(il.get("method_lock_sha256") == EXPECTED_METHOD_SHA256, "impl method sha mismatch")
        check(il.get("healpix_catalog_sha256") == EXPECTED_CATALOG_SHA256, "impl catalog sha mismatch")
        check(sha256_file(WS18 / "scripts/n18_25k_desi_optical_analyzer.py") == EXPECTED_ANALYZER_SHA256, "analyzer modified")
        check(sha256_file(WS18 / "results/METHOD_LOCK.json") == EXPECTED_METHOD_SHA256, "METHOD_LOCK modified")
        check(sha256_file(INP18 / "n18_healpix_catalog.json") == EXPECTED_CATALOG_SHA256, "catalog modified")

    run_check("N18_1_locks_and_sealed_analyzer_sha256", c1)

    # N18_2: 25,000 strict MW COADD_NUMEXP >= 3 stars across 365-975 nm
    def c2() -> None:
        s18 = json.loads((WS18 / "results/N18_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
        check(s18["stars_analyzed"] == 25000, f"stars != 25000: {s18['stars_analyzed']}")
        check(s18["raw_sensor_pixels_analyzed"] == 198950000, "raw pixels mismatch")
        with (WS18 / "results/N18_STAR_SUMMARY.csv").open("r", encoding="utf-8") as fh:
            rows = list(csv.DictReader(fh))
        check(len(rows) == 25000, f"csv rows={len(rows)}")
        tids = {int(r["targetid"]) for r in rows}
        check(len(tids) == 25000, "duplicate targetid")
        check(all(int(r["coadd_numexp"]) >= 3 for r in rows), "COADD_NUMEXP < 3")
        check(all(float(r["parallax_mas"]) > 0.0 for r in rows), "parallax <= 0")
        check(all(abs(float(r["z"])) <= 0.0020 for r in rows), "|z| > 0.0020")

    run_check("N18_2_25k_strict_mw_nexp_ge3", c2)

    # N18_3: 4-call HTTP Range >4x savings & zero bulk files on disk
    def c3() -> None:
        s18 = json.loads((WS18 / "results/N18_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
        rt = s18["range_telemetry"]
        check(rt["coadd_range_savings_factor"] > 4.0, f"Range savings <= 4x: {rt['coadd_range_savings_factor']}")
        for base in (WS18, INP18, GIT18):
            for p in base.rglob("*"):
                if p.is_file():
                    check(not p.name.lower().endswith((".fits", ".fits.gz", ".csv.gz", ".h5", ".npy", ".jsonl")), f"bulk/forbidden file: {p}")

    run_check("N18_3_http_range_savings_and_zero_bulk", c3)

    # N18_4: 1,500-trial real-data injection benchmark
    def c4() -> None:
        with (WS18 / "results/N18_INJECTION_BENCHMARK.csv").open("r", encoding="utf-8") as fh:
            brows = list(csv.DictReader(fh))
        check(len(brows) == 1500, f"bench trials={len(brows)}")
        d1 = [r for r in brows if r["channel"] == "D1_LASER"]
        d2 = [r for r in brows if r["channel"] == "D2_COMB"]
        check(len(d1) == 750 and len(d2) == 750, "D1/D2 trial counts mismatch")
        s18 = json.loads((WS18 / "results/N18_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
        check(s18["benchmark"]["d1_curve"][-1]["completeness"] >= 0.75, "D1 top completeness low")
        check(s18["benchmark"]["d2_curve"][-1]["completeness"] >= 0.30, "D2 top completeness low")

    run_check("N18_4_benchmark_1500_trials", c4)

    # N18_5: Stage 3 multi-exposure cframe + live TAP vetting & 0 ETI
    def c5() -> None:
        vet = json.loads((WS18 / "results/N18_STAGE3_VETTING.json").read_text(encoding="utf-8"))
        tb = vet["triage_breakdown"]
        check(vet["stage2_triggers_total"] == 4001, "stage2 total != 4001")
        check(tb["d3_cataloged_photospheric_or_H2O"] == 3525, "d3 catalog mismatch")
        check(tb["d1_systematic_uv_cn_fei_or_H2O"] == 197, "d1 sys mismatch")
        check(tb["forwarded_to_cframe_exposure_vetting"] == 461, "fwd != 461")
        check(tb["unique_cframe_ranges_fetched"] == 802, "unique cframes != 802")
        check(tb["single_exposure_cr_vetoed"] == 410, "CR vetoed != 410")
        check(tb["persistent_multi_exposure_candidates"] == 50, "persistent != 50")
        check(vet["unexplained_persistent_candidates"] == 0, "unexplained != 0")
        check(vet["verified_eti_detections"] == 0, "ETI != 0")
        check(vet["subgate_tails_live_vetted"] == 15, "subgate tails != 15")
        with (WS18 / "results/N18_CANDIDATES_VETTED.csv").open("r", encoding="utf-8") as fh:
            vrows = list(csv.DictReader(fh))
        check(len(vrows) == 476, f"vetted csv rows={len(vrows)}")

    run_check("N18_5_stage3_cframe_and_live_vetting_zero_eti", c5)

    # N18_6: Jeffreys Bayesian f95 bounds
    def c6() -> None:
        vet = json.loads((WS18 / "results/N18_STAGE3_VETTING.json").read_text(encoding="utf-8"))
        fp = vet["f95_jeffreys_limits_percent"]
        check(fp["n18_25k_raw"] == 0.00768, f"raw f95 mismatch: {fp['n18_25k_raw']}")
        check(fp["n18_25k_eff_mean"] == 0.01549, f"eff f95 mismatch: {fp['n18_25k_eff_mean']}")
        check(fp["n18_lt_100pc"] == 1.79149, f"100pc f95 mismatch: {fp['n18_lt_100pc']}")
        check(fp["unified_mw_optical_spec_150k_raw"] == 0.00128, f"150k f95 mismatch: {fp['unified_mw_optical_spec_150k_raw']}")

    run_check("N18_6_jeffreys_f95_bounds", c6)

    # N18_7: 6 PNGs + VISUAL_REVIEW_N18.json
    def c7() -> None:
        vr = json.loads((WS18 / "results/VISUAL_REVIEW_N18.json").read_text(encoding="utf-8"))
        check(vr.get("status") == "PASSED", "visual review not PASSED")
        figs = vr.get("figures_verified", [])
        check(len(figs) == 6, f"fig count={len(figs)}")
        for fn in figs:
            p = WS18 / "figures" / fn
            check(p.exists() and p.stat().st_size > 100_000, f"missing/small fig {fn}")

    run_check("N18_7_figures_and_visual_review", c7)

    # N18_8: 4 byte-identical Danish reports + continuation md
    def c8() -> None:
        paths = [
            WS18 / "results/RESULTS_REPORT.md",
            GIT18 / "RESULTS_REPORT.md",
            REPO / "docs/N18_25K_DESI_DR1_FULL_OPTICAL_REPORT.md",
            ROOT / "RAPPORT_N18_25K_DESI_DR1_OPTICAL.md",
        ]
        digs = {sha256_file(p) for p in paths}
        check(len(digs) == 1, f"4 reports not byte-identical: {digs}")
        check((ROOT / "FORTSAET_FRA_N18_25K_DESI_DR1_OPTICAL.md").exists(), "missing FORTSAET_FRA_N18 md")

    run_check("N18_8_four_identical_reports", c8)

    # N18_9: README Row 24, CONTINUE_SETI item 35, no setisearch/reports
    def c9() -> None:
        rd = (REPO / "README.md").read_text(encoding="utf-8")
        cs = (REPO / "CONTINUE_SETI.md").read_text(encoding="utf-8")
        check("| **24. Spor N18" in rd, "README missing Row 24")
        check("35. **Spor N18" in cs, "CONTINUE_SETI missing item 35")
        check(not (REPO / "reports").exists(), "forbidden setisearch/reports exists")

    run_check("N18_9_repo_index_updates", c9)

    # N18_10: SETI_ACTIVE_CONTINUATION.json invariants (len=523)
    def c10() -> None:
        sc = json.loads((ROOT / "SETI_ACTIVE_CONTINUATION.json").read_text(encoding="utf-8"))
        check(len(sc) == 523, f"len={len(sc)} != 523")
        check(sc.get("active_phase") == "D097", "active_phase changed")
        check(sc.get("current_table_cells") == 107105, "current_table_cells changed")
        check(sc.get("old90_and_Rubin_stay_stopped") is True, "old90_and_Rubin_stay_stopped changed")
        check("updated_utc" not in sc, "forbidden updated_utc present")
        n18 = sc["n18_25k_desi_dr1_optical_summary"]
        check(n18["stars_analyzed"] == 25000, "n18 stars != 25000")
        check(n18["verified_eti_detections"] == 0, "n18 ETI != 0")
        check(n18["external_contacts"] == 0, "external_contacts != 0")

    run_check("N18_10_continuation_json_invariants", c10)

    # N18_11: WS18 vs GIT18 parity + git hygiene (<40MB) + ZIP integrity
    def c11() -> None:
        exclude_res = {"stage3_cframe_checkpoint.json"}
        for sub in ("scripts", "results", "figures"):
            ws_files = {
                p.name: sha256_file(p)
                for p in (WS18 / sub).iterdir()
                if p.is_file() and p.name not in exclude_res
            }
            gt_files = {p.name: sha256_file(p) for p in (GIT18 / sub).iterdir() if p.is_file()}
            check(ws_files == gt_files, f"parity mismatch in {sub}: diff={set(ws_files)^set(gt_files)}")
        for p in GIT18.rglob("*"):
            if p.is_file():
                check(p.suffix.lower() not in {".fits", ".h5", ".npy", ".jsonl"}, f"forbidden ext in git: {p}")
                check("__pycache__" not in p.parts, f"pycache in git: {p}")
                check(p.stat().st_size < 40 * 1024 * 1024, f"oversized git file (>40MB): {p}")
        check(ZIP18.exists() and ZIP18.stat().st_size > 100_000, "ZIP18 missing")
        with zipfile.ZipFile(ZIP18, "r") as zf:
            check(zf.testzip() is None, "corrupt ZIP18")
            check(not any(n.lower().endswith((".fits", ".h5", ".csv.gz")) for n in zf.namelist()), "bulk archive inside ZIP18")

    run_check("N18_11_git_parity_hygiene_and_zip", c11)

    # N18_12: Non-recursive N17 audit checks (1..9, 11, 12; N17_10 superseded by N18 len=523)
    def c12() -> None:
        n17_audit = WS17 / "scripts/audit_n17_100k_gaia_rvs.py"
        src = n17_audit.read_text(encoding="utf-8").replace(
            'run_check("N17_10_continuation_json_invariants", c10)',
            "# N17_10 skipped cleanly (superseded by N18 len=523)",
        )
        res = subprocess.run(["/usr/bin/python3", "-S", "-"], input=src, capture_output=True, text=True)
        for i in (1, 2, 3, 4, 5, 6, 7, 8, 9, 11, 12):
            check(f"[PASS] N17_{i}_" in res.stdout, f"N17 check {i} failed: {res.stdout}\n{res.stderr}")

    run_check("N18_12_n17_nonrecursive_regression", c12)

    print(f"\nN18_25K_DESI_DR1_OPTICAL_AUDIT: {passed}/12 PASSED")
    return 0 if passed == 12 else 1


if __name__ == "__main__":
    raise SystemExit(main())
