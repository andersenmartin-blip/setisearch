#!/usr/bin/env python3
"""12-Point Pure-Stdlib Audit for Spor N20 (100% Complete Gaia DR3 RVS / 957,989 RVS / 982,989 Combined)."""
from __future__ import annotations

import csv
import hashlib
import json
import subprocess
import zipfile
from pathlib import Path

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
WS16 = ROOT / "analysis_workspace/work_n16_20261128_25000star_gaia_rvs_850nm"
WS17 = ROOT / "analysis_workspace/work_n17_20261128_100k_gaia_rvs_850nm"
WS19 = ROOT / "analysis_workspace/work_n19_20261129_375k_gaia_rvs_500k_unified"
WS20 = ROOT / "analysis_workspace/work_n20_20261129_complete_gaia_rvs_1m_census"
INP20 = ROOT / "inputs_n20_20261129"
REPO = ROOT / "setisearch"
GIT20 = REPO / "progress/2026-11-29-n20-complete-gaia-rvs-1m-census"
ZIP20 = ROOT / "archives_n20/SETI_N20_COMPLETE_GAIA_RVS_1M_CENSUS_2026-11-29.zip"

EXPECTED_ANALYZER_SHA256 = "b569f6f28af4d16f14bb3a7c710928bae010e053b3a4a1bc50eabae8cc52f0f9"
EXPECTED_METHOD_SHA256 = "d06160f9019971edf04050d82442082f2c07efdb53fabb15326ec1eea4235abd"
EXPECTED_CATALOG_SHA256 = "7aeeb579b0f0abfe75ce504ecb36a1158beeb81900ac565ada785768da951b11"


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

    # N20_1: Prospective blind locks & sealed analyzer SHA-256
    def c1() -> None:
        il = json.loads((WS20 / "results/IMPLEMENTATION_LOCK.json").read_text(encoding="utf-8"))
        ml = json.loads((WS20 / "results/METHOD_LOCK.json").read_text(encoding="utf-8"))
        check(il.get("pre_acquisition_blind_lock") is True, "IMPLEMENTATION_LOCK not blind")
        check(ml.get("locked_utc") == il.get("sealed_utc"), "lock timestamp mismatch")
        check(il.get("analyzer_sha256") == EXPECTED_ANALYZER_SHA256, "impl analyzer sha mismatch")
        check(il.get("method_lock_sha256") == EXPECTED_METHOD_SHA256, "impl method sha mismatch")
        check(il.get("shard_catalog_sha256") == EXPECTED_CATALOG_SHA256, "impl catalog sha mismatch")
        check(sha256_file(WS20 / "scripts/n20_complete_gaia_rvs_analyzer.py") == EXPECTED_ANALYZER_SHA256, "analyzer modified")
        check(sha256_file(WS20 / "results/METHOD_LOCK.json") == EXPECTED_METHOD_SHA256, "METHOD_LOCK modified")
        check(sha256_file(INP20 / "n20_shard_catalog.json") == EXPECTED_CATALOG_SHA256, "catalog modified")

    run_check("N20_1_locks_and_sealed_analyzer_sha256", c1)

    # N20_2: 100.00% complete zero-overlap MW stars & unified 957,989 / combined 982,989
    def c2() -> None:
        s20 = json.loads((WS20 / "results/N20_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
        check(s20["strictly_milky_way"] is True and s20["zero_overlap_with_n16_n17_n19"] is True, "MW/overlap flag")
        check(s20["catalog_completion_pct"] == 100.0, "catalog_completion_pct != 100.0")
        check(s20["unified_unique_cdn_shards_covered"] == 3233, "unique shards != 3233")
        check(s20["stars_analyzed"] == 457989, "stars != 457989")
        check(s20["unified_rvs_mw_stars"] == 957989, "unified != 957989")
        check(s20["combined_gaia_desi_mw_stars"] == 982989, "combined != 982989")
        check(s20["unified_spectral_pixels_raw"] == 2300131589, "unified pixels mismatch")
        check(s20["combined_gaia_desi_pixels_raw"] == 2499081589, "combined pixels mismatch")
        check(s20["rejected_prior_overlap_untouched"] == 0, "untouched shard overlap != 0")

        prior: set[int] = set()
        for p in (
            WS16 / "results/N16_STAR_SUMMARY.csv",
            WS17 / "results/N17_STAR_SUMMARY.csv",
            WS19 / "results/N19_STAR_SUMMARY_PART1.csv",
            WS19 / "results/N19_STAR_SUMMARY_PART2.csv",
            WS19 / "results/N19_STAR_SUMMARY_PART3.csv",
        ):
            with p.open("r", encoding="utf-8") as fh:
                for r in csv.DictReader(fh):
                    prior.add(int(r["source_id"]))
        check(len(prior) == 500000, f"prior count={len(prior)} != 500000")

        sids20: set[int] = set()
        for p_name, exp_cnt in s20["star_summary_part_counts"].items():
            p = WS20 / "results" / p_name
            check(p.exists() and p.stat().st_size < 40 * 1024 * 1024, f"missing or oversized part {p_name}")
            part_rows = 0
            with p.open("r", encoding="utf-8") as fh:
                for r in csv.DictReader(fh):
                    part_rows += 1
                    sids20.add(int(r["source_id"]))
                    check(float(r["parallax_mas"]) >= 0.05, "non-MW parallax in N20")
            check(part_rows == exp_cnt, f"{p_name} rows={part_rows} != {exp_cnt}")
        check(len(sids20) == 457989, f"unique sids20={len(sids20)} != 457989")
        check(len(sids20 & prior) == 0, "overlap between N20 and N16+N17+N19")

    run_check("N20_2_100pct_complete_zero_overlap_unified", c2)

    # N20_3: RAM streaming & zero bulk archive files on disk
    def c3() -> None:
        s20 = json.loads((WS20 / "results/N20_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
        check(s20["untouched_shards_streamed"] == 1572 and s20["boundary_rescan_shards_streamed"] == 24, "shard counts mismatch")
        check(s20["shards_streamed"] == 1596, "total streamed != 1596")
        check(not (WS20 / "results/checkpoints").exists(), "stale checkpoints dir remains")
        for base in (WS20, INP20, GIT20):
            for p in base.rglob("*"):
                if p.is_file():
                    nm = p.name.lower()
                    check(
                        not nm.endswith((".fits", ".fits.gz", ".csv.gz", ".h5", ".npy", ".jsonl")),
                        f"bulk/forbidden file present: {p}",
                    )

    run_check("N20_3_ram_streaming_and_zero_bulk_files", c3)

    # N20_4: 3,000-trial head-to-head benchmark
    def c4() -> None:
        with (WS20 / "results/N20_INJECTION_BENCHMARK.csv").open("r", encoding="utf-8") as fh:
            brows = {r["trial_class"]: r for r in csv.DictReader(fh)}
        check(sum(int(r["n_trials"]) for r in brows.values()) == 3000, "trials != 3000")
        check(float(brows["G1_NIR_850NM_LASER"]["n20_rate"]) >= 0.95, "G1 completeness low")
        check(float(brows["G2_NIR_FREQUENCY_COMB"]["n20_rate"]) >= 0.95, "G2 completeness low")
        check(float(brows["G2_NIR_FREQUENCY_COMB"]["classical_rate"]) <= 0.01, "G2 classical unexpected")
        check(float(brows["G3_SHARP_ABSORPTION"]["n20_rate"]) >= 0.95, "G3 completeness low")
        check(float(brows["SINGLE_TRANSIT_COSMIC_RAY"]["n20_rate"]) == 0.0, "CR FPR != 0")
        check(float(brows["CAII_CHROMOSPHERIC_EMISSION"]["n20_rate"]) == 0.0, "CaII FPR != 0")
        check(float(brows["BROAD_PASCHEN_OR_DIB"]["n20_rate"]) <= 0.03, "Broad FPR > 3%")

    run_check("N20_4_benchmark_3000_trials", c4)

    # N20_5: Stage 3 live forensic vetting & NASA Exoplanet Archive cross-match
    def c5() -> None:
        vet = json.loads((WS20 / "results/N20_STAGE3_VETTING.json").read_text(encoding="utf-8"))
        check(vet["stage2_triggers_total"] == 1, "stage2 triggers != 1")
        check(vet["stage2_triggers_vetted_natural_or_inst"] == 1, "stage2 triggers vetted != 1")
        check(vet["subgate_extreme_tails_audited"] == 15, "tails != 15")
        check(vet["verified_eti_candidates"] == 0, "ETI != 0")
        check(vet["external_contacts"] == 0, "external_contacts != 0")
        with (WS20 / "results/N20_CANDIDATES_VETTED.csv").open("r", encoding="utf-8") as fh:
            vrows = list(csv.DictReader(fh))
        check(len(vrows) == 16, f"vetted csv len={len(vrows)} != 16")
        check(all(r["final_status"] != "UNRESOLVED_STAGE2_SURVIVOR" for r in vrows), "unresolved survivor in vetted csv")
        exo = vet["unified_complete_stratification"]["exoplanet_hosts"]
        check(exo["confirmed_hosts"] == 523 and exo["confirmed_planets"] == 750, "exoplanet counts mismatch")
        with (WS20 / "results/N20_UNIFIED_COMPLETE_EXOPLANET_HOSTS.csv").open("r", encoding="utf-8") as fh:
            erows = list(csv.DictReader(fh))
        check(len(erows) == 523, f"exoplanet csv rows={len(erows)} != 523")

    run_check("N20_5_stage3_forensic_vetting_and_exoplanets", c5)

    # N20_6: Unified 958k & Combined 983k sub-0.00025% Bayesian bounds + <100 pc sub-0.01%
    def c6() -> None:
        vet = json.loads((WS20 / "results/N20_STAGE3_VETTING.json").read_text(encoding="utf-8"))
        b = vet["bayesian_f95_bounds"]
        check(b["unified_complete_rvs_raw"]["jeffreys_f95_pct"] == 0.00020, "u958k raw mismatch")
        check(b["unified_complete_rvs_eff_mean"]["jeffreys_f95_pct"] == 0.00020, "u958k eff mismatch")
        check(b["unified_complete_rvs_eff_mean"]["jeffreys_f95_pct"] < 0.00025, "did not break 0.00025%")
        check(b["combined_gaia_complete_plus_desi_raw"]["jeffreys_f95_pct"] == 0.00020, "c983k raw mismatch")
        check(b["combined_gaia_complete_plus_desi_eff"]["jeffreys_f95_pct"] == 0.00020, "c983k eff mismatch")
        check(b["unified_nearby_100pc_raw"]["n_eff"] == 19462.0 and b["unified_nearby_100pc_raw"]["jeffreys_f95_pct"] < 0.012, "100pc bound")

    run_check("N20_6_sub00025pct_bayesian_bounds", c6)

    # N20_7: 6 PNGs + VISUAL_REVIEW_N20.json
    def c7() -> None:
        vr = json.loads((WS20 / "results/VISUAL_REVIEW_N20.json").read_text(encoding="utf-8"))
        check(vr.get("status") == "PASSED", "visual review not PASSED")
        figs = vr.get("figures_verified", [])
        check(len(figs) == 6, f"fig count={len(figs)}")
        for fn in figs:
            p = WS20 / "figures" / fn
            check(p.exists() and p.stat().st_size > 20_000, f"missing/small fig {fn}")

    run_check("N20_7_figures_and_visual_review", c7)

    # N20_8: 4 identical reports + continuation md
    def c8() -> None:
        paths = [
            WS20 / "RESULTS_REPORT.md",
            GIT20 / "RESULTS_REPORT.md",
            REPO / "docs/N20_COMPLETE_GAIA_RVS_1M_CENSUS_REPORT.md",
            ROOT / "reports/N20_COMPLETE_GAIA_RVS_1M_CENSUS_REPORT.md",
        ]
        digs = {sha256_file(p) for p in paths}
        check(len(digs) == 1, f"reports not byte-identical: {digs}")
        check((ROOT / "FORTSAET_FRA_N20_COMPLETE_GAIA_RVS_1M_CENSUS.md").exists(), "missing FORTSAET_FRA_N20 md")

    run_check("N20_8_four_identical_reports", c8)

    # N20_9: README, CONTINUE_SETI, no setisearch/reports
    def c9() -> None:
        rd = (REPO / "README.md").read_text(encoding="utf-8")
        cs = (REPO / "CONTINUE_SETI.md").read_text(encoding="utf-8")
        check("| **26. Spor N20" in rd, "README missing Row 26")
        check("37. **Spor N20" in cs, "CONTINUE_SETI missing item 37")
        check(not (REPO / "reports").exists(), "forbidden setisearch/reports exists")

    run_check("N20_9_repo_index_updates", c9)

    # N20_10: SETI_ACTIVE_CONTINUATION.json invariants
    def c10() -> None:
        sc = json.loads((ROOT / "SETI_ACTIVE_CONTINUATION.json").read_text(encoding="utf-8"))
        check(len(sc) == 525, f"len={len(sc)} != 525")
        check(sc.get("active_phase") == "D097", "active_phase changed")
        check(sc.get("current_table_cells") == 107105, "current_table_cells changed")
        check(sc.get("old90_and_Rubin_stay_stopped") is True, "old90_and_Rubin_stay_stopped changed")
        check("updated_utc" not in sc, "forbidden updated_utc present")
        n20_b = sc["n20_100pct_complete_gaia_rvs_census_summary"]
        check(n20_b["stars_analyzed"] == 457989 and n20_b["unified_rvs_mw_stars"] == 957989 and n20_b["unified_unique_cdn_shards_covered"] == 3233, "n20 json block mismatch")

    run_check("N20_10_continuation_json_invariants", c10)

    # N20_11: WS20 vs GIT20 parity + git file hygiene (<40MB) + ZIP integrity
    def c11() -> None:
        for sub in ("scripts", "results", "figures"):
            ws_files = {p.name: sha256_file(p) for p in (WS20 / sub).iterdir() if p.is_file()}
            gt_files = {p.name: sha256_file(p) for p in (GIT20 / sub).iterdir() if p.is_file()}
            check(ws_files == gt_files, f"parity mismatch in {sub}")
        for p in GIT20.rglob("*"):
            if p.is_file():
                check(p.suffix.lower() not in {".fits", ".h5", ".npy", ".jsonl"}, f"forbidden ext in git: {p}")
                check("__pycache__" not in p.parts, f"pycache in git: {p}")
                check(p.stat().st_size < 40 * 1024 * 1024, f"oversized git file (>40MB): {p}")
        check(ZIP20.exists() and ZIP20.stat().st_size > 100_000, "ZIP20 missing")
        with zipfile.ZipFile(ZIP20, "r") as zf:
            check(zf.testzip() is None, "corrupt ZIP20")
            check(not any(n.lower().endswith((".fits", ".h5", ".csv.gz", ".npy", ".jsonl")) for n in zf.namelist()), "bulk archive inside ZIP20")

    run_check("N20_11_git_parity_hygiene_and_zip", c11)

    # N20_12: Non-recursive N19 audit checks (1..9, 11, 12; check 10 intentionally superseded by N20 len=525)
    def c12() -> None:
        n19_audit = WS19 / "scripts/audit_n19_375k_gaia_rvs.py"
        src = n19_audit.read_text(encoding="utf-8").replace(
            'run_check("N19_10_continuation_json_invariants", c10)',
            "# N19_10 skipped cleanly (superseded by N20 len=525)",
        )
        res = subprocess.run(["/usr/bin/python3", "-S", "-"], input=src, capture_output=True, text=True)
        for i in (1, 2, 3, 4, 5, 6, 7, 8, 9, 11, 12):
            check(f"[PASS] N19_{i}_" in res.stdout, f"N19 check {i} failed: {res.stdout}\n{res.stderr}")

    run_check("N20_12_n19_nonrecursive_regression", c12)

    print(f"\nN20_COMPLETE_GAIA_RVS_AUDIT: {passed}/12 PASSED")
    return 0 if passed == 12 else 1


if __name__ == "__main__":
    raise SystemExit(main())
