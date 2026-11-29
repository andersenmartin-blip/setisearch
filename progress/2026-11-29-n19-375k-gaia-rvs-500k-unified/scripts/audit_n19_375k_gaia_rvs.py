#!/usr/bin/env python3
"""12-Point Pure-Stdlib Audit for Spor N19 (375k Gaia DR3 RVS / Unified 500k / Combined 525k)."""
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
WS18 = ROOT / "analysis_workspace/work_n18_20261128_25k_desi_dr1_optical"
WS19 = ROOT / "analysis_workspace/work_n19_20261129_375k_gaia_rvs_500k_unified"
INP19 = ROOT / "inputs_n19_20261129"
REPO = ROOT / "setisearch"
GIT19 = REPO / "progress/2026-11-29-n19-375k-gaia-rvs-500k-unified"
ZIP19 = ROOT / "archives_n19/SETI_N19_375K_GAIA_RVS_500K_UNIFIED_2026-11-29.zip"

EXPECTED_ANALYZER_SHA256 = "900ad50294df8c4cdd233ac73ea30af0a4b3b0d5987df89de4556dc454f8cd04"
EXPECTED_METHOD_SHA256 = "458e011cd2124a138acd91e526aebeb951042e2971a761d4f57dd19bdc78c941"
EXPECTED_CATALOG_SHA256 = "38dcae4479775e2ecbb273bf510e7e1f3e2bb1172c507c99ae895ba8eb666ec3"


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

    # N19_1: Prospective blind locks & sealed analyzer SHA-256
    def c1() -> None:
        il = json.loads((WS19 / "results/IMPLEMENTATION_LOCK.json").read_text(encoding="utf-8"))
        ml = json.loads((WS19 / "results/METHOD_LOCK.json").read_text(encoding="utf-8"))
        check(il.get("pre_acquisition_blind_lock") is True, "IMPLEMENTATION_LOCK not blind")
        check(ml.get("locked_utc") == il.get("sealed_utc"), "lock timestamp mismatch")
        check(il.get("analyzer_sha256") == EXPECTED_ANALYZER_SHA256, "impl analyzer sha mismatch")
        check(il.get("method_lock_sha256") == EXPECTED_METHOD_SHA256, "impl method sha mismatch")
        check(il.get("shard_catalog_sha256") == EXPECTED_CATALOG_SHA256, "impl catalog sha mismatch")
        check(sha256_file(WS19 / "scripts/n19_375k_gaia_rvs_analyzer.py") == EXPECTED_ANALYZER_SHA256, "analyzer modified")
        check(sha256_file(WS19 / "results/METHOD_LOCK.json") == EXPECTED_METHOD_SHA256, "METHOD_LOCK modified")
        check(sha256_file(INP19 / "n19_shard_catalog.json") == EXPECTED_CATALOG_SHA256, "catalog modified")

    run_check("N19_1_locks_and_sealed_analyzer_sha256", c1)

    # N19_2: 375,000 zero-overlap MW stars & 500,000 unified Gaia RVS / 525,000 combined
    def c2() -> None:
        s19 = json.loads((WS19 / "results/N19_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
        check(s19["strictly_milky_way"] is True and s19["zero_overlap_with_n16_n17"] is True, "MW/overlap flag")
        check(s19["stars_analyzed"] == 375000, "stars != 375000")
        check(s19["unified_rvs_mw_stars"] == 500000, "unified != 500000")
        check(s19["combined_gaia_desi_mw_stars"] == 525000, "combined != 525000")
        check(s19["unified_spectral_pixels_raw"] == 1200500000, "unified pixels mismatch")
        check(s19["combined_gaia_desi_pixels_raw"] == 1399450000, "combined pixels mismatch")
        with (WS16 / "results/N16_STAR_SUMMARY.csv").open("r", encoding="utf-8") as fh:
            sids16 = {int(r["source_id"]) for r in csv.DictReader(fh)}
        with (WS17 / "results/N17_STAR_SUMMARY.csv").open("r", encoding="utf-8") as fh:
            sids17 = {int(r["source_id"]) for r in csv.DictReader(fh)}
        prior = sids16 | sids17
        check(len(prior) == 125000, "prior ID count != 125000")

        sids19: set[int] = set()
        for p_name in ("N19_STAR_SUMMARY_PART1.csv", "N19_STAR_SUMMARY_PART2.csv", "N19_STAR_SUMMARY_PART3.csv"):
            p = WS19 / "results" / p_name
            check(p.exists() and p.stat().st_size < 40 * 1024 * 1024, f"missing or oversized part {p_name}")
            part_rows = 0
            with p.open("r", encoding="utf-8") as fh:
                for r in csv.DictReader(fh):
                    part_rows += 1
                    sids19.add(int(r["source_id"]))
                    check(float(r["parallax_mas"]) >= 0.05, "non-MW parallax in N19")
            check(part_rows == 125000, f"{p_name} rows={part_rows} != 125000")
        check(len(sids19) == 375000, f"unique sids19={len(sids19)} != 375000")
        check(len(sids19 & prior) == 0, "overlap between N19 and N16+N17")

    run_check("N19_2_375k_zero_overlap_and_500k_unified", c2)

    # N19_3: RAM streaming & zero bulk archive files on disk
    def c3() -> None:
        s19 = json.loads((WS19 / "results/N19_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
        check(s19["shards_streamed"] == 1256 and s19["unified_shards_streamed"] == 1661, "shards mismatch")
        check(not (WS19 / "results/checkpoints").exists(), "stale checkpoints dir remains")
        for base in (WS19, INP19, GIT19):
            for p in base.rglob("*"):
                if p.is_file():
                    nm = p.name.lower()
                    check(
                        not nm.endswith((".fits", ".fits.gz", ".csv.gz", ".h5", ".npy", ".jsonl")),
                        f"bulk/forbidden file present: {p}",
                    )

    run_check("N19_3_ram_streaming_and_zero_bulk_files", c3)

    # N19_4: 2,400-trial head-to-head benchmark
    def c4() -> None:
        with (WS19 / "results/N19_INJECTION_BENCHMARK.csv").open("r", encoding="utf-8") as fh:
            brows = {r["trial_class"]: r for r in csv.DictReader(fh)}
        check(sum(int(r["n_trials"]) for r in brows.values()) == 2400, "trials != 2400")
        check(float(brows["G1_NIR_850NM_LASER"]["n19_rate"]) >= 0.95, "G1 completeness low")
        check(float(brows["G2_NIR_FREQUENCY_COMB"]["n19_rate"]) >= 0.95, "G2 completeness low")
        check(float(brows["G2_NIR_FREQUENCY_COMB"]["classical_rate"]) <= 0.01, "G2 classical unexpected")
        check(float(brows["G3_SHARP_ABSORPTION"]["n19_rate"]) >= 0.95, "G3 completeness low")
        check(float(brows["SINGLE_TRANSIT_COSMIC_RAY"]["n19_rate"]) == 0.0, "CR FPR != 0")
        check(float(brows["CAII_CHROMOSPHERIC_EMISSION"]["n19_rate"]) == 0.0, "CaII FPR != 0")
        check(float(brows["BROAD_PASCHEN_OR_DIB"]["n19_rate"]) <= 0.03, "Broad FPR > 3%")

    run_check("N19_4_benchmark_2400_trials", c4)

    # N19_5: Stage 3 live forensic vetting & NASA Exoplanet Archive cross-match
    def c5() -> None:
        vet = json.loads((WS19 / "results/N19_STAGE3_VETTING.json").read_text(encoding="utf-8"))
        check(vet["stage2_triggers_total"] == 1, "stage2 triggers != 1")
        check(vet["stage2_triggers_vetted_natural_or_inst"] == 1, "stage2 triggers vetted != 1")
        check(vet["subgate_extreme_tails_audited"] == 15, "tails != 15")
        check(vet["verified_eti_candidates"] == 0, "ETI != 0")
        check(vet["external_contacts"] == 0, "external_contacts != 0")
        with (WS19 / "results/N19_CANDIDATES_VETTED.csv").open("r", encoding="utf-8") as fh:
            vrows = list(csv.DictReader(fh))
        check(len(vrows) == 16, f"vetted csv len={len(vrows)} != 16")
        check(all(r["final_status"] != "UNRESOLVED_STAGE2_SURVIVOR" for r in vrows), "unresolved survivor in vetted csv")
        exo = vet["unified_500k_stratification"]["exoplanet_hosts"]
        check(exo["confirmed_hosts"] == 288 and exo["confirmed_planets"] == 409, "exoplanet counts mismatch")
        with (WS19 / "results/N19_UNIFIED_500K_EXOPLANET_HOSTS.csv").open("r", encoding="utf-8") as fh:
            erows = list(csv.DictReader(fh))
        check(len(erows) == 288, f"exoplanet csv rows={len(erows)} != 288")

    run_check("N19_5_stage3_forensic_vetting_and_exoplanets", c5)

    # N19_6: Unified 500k & Combined 525k sub-0.0004% Bayesian bounds
    def c6() -> None:
        vet = json.loads((WS19 / "results/N19_STAGE3_VETTING.json").read_text(encoding="utf-8"))
        b = vet["bayesian_f95_bounds"]
        check(b["unified_500k_raw"]["jeffreys_f95_pct"] == 0.00038, "u500k raw mismatch")
        check(b["unified_500k_eff_mean"]["jeffreys_f95_pct"] == 0.00039, "u500k eff mismatch")
        check(b["unified_500k_eff_mean"]["jeffreys_f95_pct"] < 0.00045, "did not break 0.00045%")
        check(b["combined_525k_gaia_desi_raw"]["jeffreys_f95_pct"] == 0.00037, "c525k raw mismatch")
        check(b["combined_525k_gaia_desi_eff"]["jeffreys_f95_pct"] == 0.00038, "c525k eff mismatch")
        check(b["unified_nearby_100pc_raw"]["n_eff"] == 10543.0 and b["unified_nearby_100pc_raw"]["jeffreys_f95_pct"] < 0.025, "100pc bound")

    run_check("N19_6_sub0004pct_bayesian_bounds", c6)

    # N19_7: 6 PNGs + VISUAL_REVIEW_N19.json
    def c7() -> None:
        vr = json.loads((WS19 / "results/VISUAL_REVIEW_N19.json").read_text(encoding="utf-8"))
        check(vr.get("status") == "PASSED", "visual review not PASSED")
        figs = vr.get("figures_verified", [])
        check(len(figs) == 6, f"fig count={len(figs)}")
        for fn in figs:
            p = WS19 / "figures" / fn
            check(p.exists() and p.stat().st_size > 20_000, f"missing/small fig {fn}")

    run_check("N19_7_figures_and_visual_review", c7)

    # N19_8: 4 identical reports + continuation md
    def c8() -> None:
        paths = [
            WS19 / "RESULTS_REPORT.md",
            GIT19 / "RESULTS_REPORT.md",
            REPO / "docs/N19_375K_GAIA_RVS_UNIFIED_500K_REPORT.md",
            ROOT / "reports/N19_375K_GAIA_RVS_UNIFIED_500K_REPORT.md",
        ]
        digs = {sha256_file(p) for p in paths}
        check(len(digs) == 1, f"reports not byte-identical: {digs}")
        check((ROOT / "FORTSAET_FRA_N19_375K_GAIA_RVS_500K_UNIFIED.md").exists(), "missing FORTSAET_FRA_N19 md")

    run_check("N19_8_four_identical_reports", c8)

    # N19_9: README, CONTINUE_SETI, no setisearch/reports
    def c9() -> None:
        rd = (REPO / "README.md").read_text(encoding="utf-8")
        cs = (REPO / "CONTINUE_SETI.md").read_text(encoding="utf-8")
        check("| **25. Spor N19" in rd, "README missing Row 25")
        check("36. **Spor N19" in cs, "CONTINUE_SETI missing item 36")
        check(not (REPO / "reports").exists(), "forbidden setisearch/reports exists")

    run_check("N19_9_repo_index_updates", c9)

    # N19_10: SETI_ACTIVE_CONTINUATION.json invariants
    def c10() -> None:
        sc = json.loads((ROOT / "SETI_ACTIVE_CONTINUATION.json").read_text(encoding="utf-8"))
        check(len(sc) == 524, f"len={len(sc)} != 524")
        check(sc.get("active_phase") == "D097", "active_phase changed")
        check(sc.get("current_table_cells") == 107105, "current_table_cells changed")
        check(sc.get("old90_and_Rubin_stay_stopped") is True, "old90_and_Rubin_stay_stopped changed")
        check("updated_utc" not in sc, "forbidden updated_utc present")
        n19_b = sc["n19_375k_gaia_rvs_unified_500k_summary"]
        check(n19_b["stars_analyzed"] == 375000 and n19_b["unified_rvs_mw_stars"] == 500000, "n19 json block mismatch")

    run_check("N19_10_continuation_json_invariants", c10)

    # N19_11: WS19 vs GIT19 parity + git file hygiene (<40MB) + ZIP integrity
    def c11() -> None:
        for sub in ("scripts", "results", "figures"):
            ws_files = {p.name: sha256_file(p) for p in (WS19 / sub).iterdir() if p.is_file()}
            gt_files = {p.name: sha256_file(p) for p in (GIT19 / sub).iterdir() if p.is_file()}
            check(ws_files == gt_files, f"parity mismatch in {sub}")
        for p in GIT19.rglob("*"):
            if p.is_file():
                check(p.suffix.lower() not in {".fits", ".h5", ".npy", ".jsonl"}, f"forbidden ext in git: {p}")
                check("__pycache__" not in p.parts, f"pycache in git: {p}")
                check(p.stat().st_size < 40 * 1024 * 1024, f"oversized git file (>40MB): {p}")
        check(ZIP19.exists() and ZIP19.stat().st_size > 100_000, "ZIP19 missing")
        with zipfile.ZipFile(ZIP19, "r") as zf:
            check(zf.testzip() is None, "corrupt ZIP19")
            check(not any(n.lower().endswith((".fits", ".h5", ".csv.gz", ".npy", ".jsonl")) for n in zf.namelist()), "bulk archive inside ZIP19")

    run_check("N19_11_git_parity_hygiene_and_zip", c11)

    # N19_12: Non-recursive N18 audit checks (1..9, 11, 12; check 10 intentionally superseded by N19 len=524)
    def c12() -> None:
        n18_audit = WS18 / "scripts/audit_n18_25k_desi_optical.py"
        src = n18_audit.read_text(encoding="utf-8").replace(
            'run_check("N18_10_continuation_json_invariants", c10)',
            "# N18_10 skipped cleanly (superseded by N19 len=524)",
        )
        res = subprocess.run(["/usr/bin/python3", "-S", "-"], input=src, capture_output=True, text=True)
        for i in (1, 2, 3, 4, 5, 6, 7, 8, 9, 11, 12):
            check(f"[PASS] N18_{i}_" in res.stdout, f"N18 check {i} failed: {res.stdout}\n{res.stderr}")

    run_check("N19_12_n18_nonrecursive_regression", c12)

    print(f"\nN19_375K_GAIA_RVS_AUDIT: {passed}/12 PASSED")
    return 0 if passed == 12 else 1


if __name__ == "__main__":
    raise SystemExit(main())
