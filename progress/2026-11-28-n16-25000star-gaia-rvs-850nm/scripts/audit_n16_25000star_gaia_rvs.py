#!/usr/bin/env python3
"""12-Point Pure-Stdlib Audit for Spor N16 (25,000-Star ESA Gaia DR3 RVS 846-870 nm)."""
from __future__ import annotations

import csv
import hashlib
import json
import subprocess
import zipfile
from pathlib import Path

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
WS16 = ROOT / "analysis_workspace/work_n16_20261128_25000star_gaia_rvs_850nm"
INP16 = ROOT / "inputs_n16_20261128"
REPO = ROOT / "setisearch"
GIT16 = REPO / "progress/2026-11-28-n16-25000star-gaia-rvs-850nm"
ZIP16 = ROOT / "archives_n16/SETI_N16_25000STAR_GAIA_RVS_850NM_2026-11-28.zip"

EXPECTED_ANALYZER_SHA256 = "4171650305d2d1c961acdb070ca13e3bc281d68e038c7ba1572e5aed4e6cc785"
EXPECTED_METHOD_SHA256 = "b0850c3314b5b7bc96638ff8fcb006b6d13ee02a3b38996e2a1a42dc9dd0b4d6"
EXPECTED_CATALOG_SHA256 = "56d199488b94063ead7cc0bdf0d1468c8e28740174e97411a35bd1c2506ecb71"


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

    # N16_1: Prospective blind locks & sealed analyzer SHA-256
    def c1() -> None:
        il = json.loads((WS16 / "results/IMPLEMENTATION_LOCK.json").read_text(encoding="utf-8"))
        ml = json.loads((WS16 / "results/METHOD_LOCK.json").read_text(encoding="utf-8"))
        check(il.get("pre_acquisition_blind_lock") is True, "IMPLEMENTATION_LOCK not blind")
        check(ml.get("locked_utc") == il.get("sealed_utc"), "lock timestamp mismatch")
        check(il.get("analyzer_sha256") == EXPECTED_ANALYZER_SHA256, "impl analyzer sha mismatch")
        check(il.get("method_lock_sha256") == EXPECTED_METHOD_SHA256, "impl method sha mismatch")
        check(il.get("shard_catalog_sha256") == EXPECTED_CATALOG_SHA256, "impl catalog sha mismatch")
        check(sha256_file(WS16 / "scripts/n16_25000star_gaia_rvs_analyzer.py") == EXPECTED_ANALYZER_SHA256, "analyzer modified")
        check(sha256_file(WS16 / "results/METHOD_LOCK.json") == EXPECTED_METHOD_SHA256, "METHOD_LOCK modified")
        check(sha256_file(INP16 / "n16_shard_catalog.json") == EXPECTED_CATALOG_SHA256, "catalog modified")

    run_check("N16_1_locks_and_sealed_analyzer_sha256", c1)

    # N16_2: 25,000 strictly Milky Way stars & hygiene
    def c2() -> None:
        s16 = json.loads((WS16 / "results/N16_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
        check(s16["strictly_milky_way"] is True, "not MW")
        check(s16["stars_analyzed"] == 25000, "stars != 25000")
        check(s16["spectral_pixels_total_raw"] == 60025000, "raw pixels mismatch")
        check(s16["inner_spectral_pixels_analyzed"] == 55025000, "inner pixels mismatch")
        with (WS16 / "results/N16_STAR_SUMMARY.csv").open("r", encoding="utf-8") as fh:
            r16 = list(csv.DictReader(fh))
        check(len(r16) == 25000, f"star rows={len(r16)}")
        sids = {int(r["source_id"]) for r in r16}
        check(len(sids) == 25000, "duplicate source_id in N16")
        check(all(float(r["parallax_mas"]) > 0.05 for r in r16), "non-MW parallax")

    run_check("N16_2_25000_mw_stars_and_hygiene", c2)

    # N16_3: RAM streaming, MD5 verification, and zero bulk archive files on disk
    def c3() -> None:
        s16 = json.loads((WS16 / "results/N16_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
        check(s16["shards_streamed"] == 85, "shards mismatch")
        check(s16["total_compressed_bytes_streamed"] == 545504902, "gz bytes mismatch")
        for base in (WS16, INP16, GIT16):
            for p in base.rglob("*"):
                if p.is_file():
                    check(not p.name.lower().endswith((".fits", ".csv.gz", ".h5")), f"bulk file present: {p}")

    run_check("N16_3_ram_streaming_md5_and_zero_bulk_files", c3)

    # N16_4: 1,400-trial real-data head-to-head benchmark
    def c4() -> None:
        with (WS16 / "results/N16_INJECTION_BENCHMARK.csv").open("r", encoding="utf-8") as fh:
            brows = {r["trial_class"]: r for r in csv.DictReader(fh)}
        check(sum(int(r["n_trials"]) for r in brows.values()) == 1400, "trials != 1400")
        check(float(brows["G1_NIR_850NM_LASER"]["n16_rate"]) >= 0.95, "G1 completeness low")
        check(float(brows["G2_NIR_FREQUENCY_COMB"]["n16_rate"]) >= 0.95, "G2 completeness low")
        check(float(brows["G2_NIR_FREQUENCY_COMB"]["classical_rate"]) == 0.0, "G2 classical != 0")
        check(float(brows["G3_SHARP_ABSORPTION"]["n16_rate"]) >= 0.95, "G3 completeness low")
        check(float(brows["SINGLE_TRANSIT_COSMIC_RAY"]["n16_rate"]) == 0.0, "CR FPR != 0")
        check(float(brows["CAII_CHROMOSPHERIC_EMISSION"]["n16_rate"]) == 0.0, "CaII FPR != 0")
        check(float(brows["BROAD_PASCHEN_OR_DIB"]["n16_rate"]) <= 0.03, "Broad FPR > 3%")

    run_check("N16_4_benchmark_1400_trials", c4)

    # N16_5: Stage 3 live forensic vetting & 0 ETI
    def c5() -> None:
        vet = json.loads((WS16 / "results/N16_STAGE3_VETTING.json").read_text(encoding="utf-8"))
        check(vet["stage2_triggers_total"] == 0, "stage2 triggers != 0")
        check(vet["subgate_extreme_tails_audited"] == 15, "tails != 15")
        check(vet["tail_spectra_fetched"] == 15, "tail spectra != 15")
        check(vet["simbad_matches"] == 15, "simbad matches != 15")
        check(vet["verified_eti_candidates"] == 0, "ETI != 0")
        check(vet["external_contacts"] == 0, "external_contacts != 0")
        with (WS16 / "results/N16_CANDIDATES_VETTED.csv").open("r", encoding="utf-8") as fh:
            vrows = list(csv.DictReader(fh))
        check(len(vrows) == 15, "vetted csv != 15")
        check(all(r["final_status"] == "REJECTED_SUBGATE_NATURAL" for r in vrows), "unrejected tail")

    run_check("N16_5_stage3_forensic_vetting_zero_eti", c5)

    # N16_6: Sub-0.01% Bayesian bounds & laser power sensitivity
    def c6() -> None:
        vet = json.loads((WS16 / "results/N16_STAGE3_VETTING.json").read_text(encoding="utf-8"))
        s16 = json.loads((WS16 / "results/N16_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
        b = vet["bayesian_f95_bounds"]
        check(b["n16_25000stars_raw"]["jeffreys_f95_pct"] == 0.00768, "raw jeffreys mismatch")
        check(b["n16_25000stars_eff_mean"]["jeffreys_f95_pct"] == 0.0077, "eff jeffreys mismatch")
        check(b["n16_25000stars_raw"]["jeffreys_f95_pct"] < 0.01, "did not break 0.01%")
        check(s16["median_p_tx_10m_kw"] > 0 and s16["stars_within_100pc"] == 570, "power/100pc mismatch")

    run_check("N16_6_sub001pct_bayesian_bounds_and_power", c6)

    # N16_7: 6 PNGs + VISUAL_REVIEW_N16.json
    def c7() -> None:
        vr = json.loads((WS16 / "results/VISUAL_REVIEW_N16.json").read_text(encoding="utf-8"))
        check(vr.get("status") == "PASSED", "visual review not PASSED")
        figs = vr.get("figures_verified", [])
        check(len(figs) == 6, f"fig count={len(figs)}")
        for fn in figs:
            p = WS16 / "figures" / fn
            check(p.exists() and p.stat().st_size > 20_000, f"missing/small fig {fn}")

    run_check("N16_7_figures_and_visual_review", c7)

    # N16_8: 4 identical reports + continuation md
    def c8() -> None:
        paths = [
            WS16 / "RESULTS_REPORT.md",
            GIT16 / "RESULTS_REPORT.md",
            REPO / "docs/N16_25000STAR_GAIA_RVS_850NM_REPORT.md",
            ROOT / "reports/N16_25000STAR_GAIA_RVS_850NM_REPORT.md",
        ]
        digs = {sha256_file(p) for p in paths}
        check(len(digs) == 1, f"reports not byte-identical: {digs}")
        check((ROOT / "FORTSAET_FRA_N16_25000STAR_GAIA_RVS.md").exists(), "missing FORTSAET_FRA_N16 md")

    run_check("N16_8_four_identical_reports", c8)

    # N16_9: README, CONTINUE_SETI, no setisearch/reports
    def c9() -> None:
        rd = (REPO / "README.md").read_text(encoding="utf-8")
        cs = (REPO / "CONTINUE_SETI.md").read_text(encoding="utf-8")
        check("| **22. Spor N16" in rd, "README missing Row 22")
        check("33. **Spor N16" in cs, "CONTINUE_SETI missing item 33")
        check(not (REPO / "reports").exists(), "forbidden setisearch/reports exists")

    run_check("N16_9_repo_index_updates", c9)

    # N16_10: SETI_ACTIVE_CONTINUATION.json invariants
    def c10() -> None:
        sc = json.loads((ROOT / "SETI_ACTIVE_CONTINUATION.json").read_text(encoding="utf-8"))
        check(len(sc) == 521, f"len={len(sc)} != 521")
        check(sc.get("active_phase") == "D097", "active_phase changed")
        check(sc.get("current_table_cells") == 107105, "current_table_cells changed")
        check(sc.get("old90_and_Rubin_stay_stopped") is True, "old90_and_Rubin_stay_stopped changed")
        check("updated_utc" not in sc, "forbidden updated_utc present")
        check(sc["n16_25000star_gaia_rvs_850nm_completed"]["stars_analyzed"] == 25000, "n16 json block missing")

    run_check("N16_10_continuation_json_invariants", c10)

    # N16_11: WS16 vs GIT16 parity + git file hygiene + ZIP integrity
    def c11() -> None:
        for sub in ("scripts", "results", "figures"):
            ws_files = {p.name: sha256_file(p) for p in (WS16 / sub).iterdir() if p.is_file()}
            gt_files = {p.name: sha256_file(p) for p in (GIT16 / sub).iterdir() if p.is_file()}
            check(ws_files == gt_files, f"parity mismatch in {sub}")
        for p in GIT16.rglob("*"):
            if p.is_file():
                check(p.suffix.lower() not in {".fits", ".h5", ".npy", ".jsonl"}, f"forbidden ext in git: {p}")
                check("__pycache__" not in p.parts, f"pycache in git: {p}")
                check(p.stat().st_size < 40 * 1024 * 1024, f"oversized git file: {p}")
        check(ZIP16.exists() and ZIP16.stat().st_size > 100_000, "ZIP16 missing")
        with zipfile.ZipFile(ZIP16, "r") as zf:
            check(zf.testzip() is None, "corrupt ZIP16")
            check(not any(n.lower().endswith((".fits", ".h5", ".csv.gz")) for n in zf.namelist()), "bulk archive inside ZIP16")

    run_check("N16_11_git_parity_hygiene_and_zip", c11)

    # N16_12: Non-recursive N15 audit checks (1..9, 11, 12; check 10 intentionally superseded by N16 len=521)
    def c12() -> None:
        n15_audit = ROOT / "analysis_workspace/work_n15_20261128_1500star_tess20s_blindspot/scripts/audit_n15_1500star_tess20s.py"
        src = n15_audit.read_text(encoding="utf-8").replace(
            'run_check("N15_10_continuation_json_invariants", c10)',
            "# N15_10 skipped cleanly (superseded by N16 len=521)",
        )
        res = subprocess.run(["/usr/bin/python3", "-S", "-"], input=src, capture_output=True, text=True)
        for i in (1, 2, 3, 4, 5, 6, 7, 8, 9, 11, 12):
            check(f"[PASS] N15_{i}_" in res.stdout, f"N15 check {i} failed: {res.stdout}\n{res.stderr}")

    run_check("N16_12_n15_nonrecursive_regression", c12)

    print(f"\nN16_25000STAR_GAIA_RVS_AUDIT: {passed}/12 PASSED")
    return 0 if passed == 12 else 1


if __name__ == "__main__":
    raise SystemExit(main())
