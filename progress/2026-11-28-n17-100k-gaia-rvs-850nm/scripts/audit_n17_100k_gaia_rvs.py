#!/usr/bin/env python3
"""12-Point Pure-Stdlib Audit for Spor N17 (100k Gaia DR3 RVS / Unified 125k)."""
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
INP17 = ROOT / "inputs_n17_20261128"
REPO = ROOT / "setisearch"
GIT17 = REPO / "progress/2026-11-28-n17-100k-gaia-rvs-850nm"
ZIP17 = ROOT / "archives_n17/SETI_N17_100K_GAIA_RVS_850NM_2026-11-28.zip"

EXPECTED_ANALYZER_SHA256 = "1421cb048035e27766c57f0f80e61b27aa977103d1de75a188e6f20665ca7f27"
EXPECTED_METHOD_SHA256 = "ef2d8cc25a589d8b8f097c0e4bf61e0759578386312239e7a8dbf932817da582"
EXPECTED_CATALOG_SHA256 = "6409b521f6227354e97494ddb0568e718bbac62cd797298fb8d1f3978527d0d5"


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

    # N17_1: Prospective blind locks & sealed analyzer SHA-256
    def c1() -> None:
        il = json.loads((WS17 / "results/IMPLEMENTATION_LOCK.json").read_text(encoding="utf-8"))
        ml = json.loads((WS17 / "results/METHOD_LOCK.json").read_text(encoding="utf-8"))
        check(il.get("pre_acquisition_blind_lock") is True, "IMPLEMENTATION_LOCK not blind")
        check(ml.get("locked_utc") == il.get("sealed_utc"), "lock timestamp mismatch")
        check(il.get("analyzer_sha256") == EXPECTED_ANALYZER_SHA256, "impl analyzer sha mismatch")
        check(il.get("method_lock_sha256") == EXPECTED_METHOD_SHA256, "impl method sha mismatch")
        check(il.get("shard_catalog_sha256") == EXPECTED_CATALOG_SHA256, "impl catalog sha mismatch")
        check(sha256_file(WS17 / "scripts/n17_100k_gaia_rvs_analyzer.py") == EXPECTED_ANALYZER_SHA256, "analyzer modified")
        check(sha256_file(WS17 / "results/METHOD_LOCK.json") == EXPECTED_METHOD_SHA256, "METHOD_LOCK modified")
        check(sha256_file(INP17 / "n17_shard_catalog.json") == EXPECTED_CATALOG_SHA256, "catalog modified")

    run_check("N17_1_locks_and_sealed_analyzer_sha256", c1)

    # N17_2: 100,000 zero-overlap MW stars & 125,000 unified census
    def c2() -> None:
        s17 = json.loads((WS17 / "results/N17_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
        check(s17["strictly_milky_way"] is True and s17["zero_overlap_with_n16"] is True, "MW/overlap flag")
        check(s17["stars_analyzed"] == 100000, "stars != 100000")
        check(s17["unified_rvs_mw_stars"] == 125000, "unified != 125000")
        check(s17["unified_spectral_pixels_raw"] == 300125000, "unified pixels mismatch")
        with (WS16 / "results/N16_STAR_SUMMARY.csv").open("r", encoding="utf-8") as fh:
            sids16 = {int(r["source_id"]) for r in csv.DictReader(fh)}
        with (WS17 / "results/N17_STAR_SUMMARY.csv").open("r", encoding="utf-8") as fh:
            r17 = list(csv.DictReader(fh))
        check(len(r17) == 100000, f"star rows={len(r17)}")
        sids17 = {int(r["source_id"]) for r in r17}
        check(len(sids17) == 100000, "duplicate source_id in N17")
        check(len(sids17 & sids16) == 0, "overlap between N16 and N17")
        check(all(float(r["parallax_mas"]) > 0.05 for r in r17), "non-MW parallax")

    run_check("N17_2_100k_zero_overlap_and_125k_unified", c2)

    # N17_3: RAM streaming & zero bulk archive files on disk
    def c3() -> None:
        s17 = json.loads((WS17 / "results/N17_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
        check(s17["shards_streamed"] == 320 and s17["unified_shards_streamed"] == 405, "shards mismatch")
        for base in (WS17, INP17, GIT17):
            for p in base.rglob("*"):
                if p.is_file():
                    check(not p.name.lower().endswith((".fits", ".csv.gz", ".h5")), f"bulk file present: {p}")

    run_check("N17_3_ram_streaming_and_zero_bulk_files", c3)

    # N17_4: 1,600-trial head-to-head benchmark
    def c4() -> None:
        with (WS17 / "results/N17_INJECTION_BENCHMARK.csv").open("r", encoding="utf-8") as fh:
            brows = {r["trial_class"]: r for r in csv.DictReader(fh)}
        check(sum(int(r["n_trials"]) for r in brows.values()) == 1600, "trials != 1600")
        check(float(brows["G1_NIR_850NM_LASER"]["n17_rate"]) >= 0.95, "G1 completeness low")
        check(float(brows["G2_NIR_FREQUENCY_COMB"]["n17_rate"]) >= 0.95, "G2 completeness low")
        check(float(brows["G2_NIR_FREQUENCY_COMB"]["classical_rate"]) <= 0.01, "G2 classical unexpected")
        check(float(brows["G3_SHARP_ABSORPTION"]["n17_rate"]) >= 0.95, "G3 completeness low")
        check(float(brows["SINGLE_TRANSIT_COSMIC_RAY"]["n17_rate"]) == 0.0, "CR FPR != 0")
        check(float(brows["CAII_CHROMOSPHERIC_EMISSION"]["n17_rate"]) == 0.0, "CaII FPR != 0")
        check(float(brows["BROAD_PASCHEN_OR_DIB"]["n17_rate"]) <= 0.03, "Broad FPR > 3%")

    run_check("N17_4_benchmark_1600_trials", c4)

    # N17_5: Stage 3 live forensic vetting & 0 ETI
    def c5() -> None:
        vet = json.loads((WS17 / "results/N17_STAGE3_VETTING.json").read_text(encoding="utf-8"))
        check(vet["stage2_triggers_total"] == 0, "stage2 triggers != 0")
        check(vet["subgate_extreme_tails_audited"] == 15, "tails != 15")
        check(vet["verified_eti_candidates"] == 0, "ETI != 0")
        check(vet["external_contacts"] == 0, "external_contacts != 0")
        with (WS17 / "results/N17_CANDIDATES_VETTED.csv").open("r", encoding="utf-8") as fh:
            vrows = list(csv.DictReader(fh))
        check(len(vrows) == 15, "vetted csv != 15")
        check(all(r["final_status"] == "REJECTED_SUBGATE_NATURAL" for r in vrows), "unrejected tail")

    run_check("N17_5_stage3_forensic_vetting_zero_eti", c5)

    # N17_6: Unified 125k sub-0.002% Bayesian bounds & <100 pc sub-0.1% bound
    def c6() -> None:
        vet = json.loads((WS17 / "results/N17_STAGE3_VETTING.json").read_text(encoding="utf-8"))
        b = vet["bayesian_f95_bounds"]
        check(b["unified_125k_raw"]["jeffreys_f95_pct"] == 0.00154, "u125k raw mismatch")
        check(b["unified_125k_eff_mean"]["jeffreys_f95_pct"] == 0.00156, "u125k eff mismatch")
        check(b["unified_125k_eff_mean"]["jeffreys_f95_pct"] < 0.002, "did not break 0.002%")
        check(b["unified_nearby_100pc_raw"]["n_eff"] == 2603.0 and b["unified_nearby_100pc_raw"]["jeffreys_f95_pct"] < 0.1, "100pc bound")

    run_check("N17_6_sub0002pct_bayesian_bounds", c6)

    # N17_7: 6 PNGs + VISUAL_REVIEW_N17.json
    def c7() -> None:
        vr = json.loads((WS17 / "results/VISUAL_REVIEW_N17.json").read_text(encoding="utf-8"))
        check(vr.get("status") == "PASSED", "visual review not PASSED")
        figs = vr.get("figures_verified", [])
        check(len(figs) == 6, f"fig count={len(figs)}")
        for fn in figs:
            p = WS17 / "figures" / fn
            check(p.exists() and p.stat().st_size > 20_000, f"missing/small fig {fn}")

    run_check("N17_7_figures_and_visual_review", c7)

    # N17_8: 4 identical reports + continuation md
    def c8() -> None:
        paths = [
            WS17 / "RESULTS_REPORT.md",
            GIT17 / "RESULTS_REPORT.md",
            REPO / "docs/N17_100K_GAIA_RVS_UNIFIED_125K_REPORT.md",
            ROOT / "reports/N17_100K_GAIA_RVS_UNIFIED_125K_REPORT.md",
        ]
        digs = {sha256_file(p) for p in paths}
        check(len(digs) == 1, f"reports not byte-identical: {digs}")
        check((ROOT / "FORTSAET_FRA_N17_100K_GAIA_RVS.md").exists(), "missing FORTSAET_FRA_N17 md")

    run_check("N17_8_four_identical_reports", c8)

    # N17_9: README, CONTINUE_SETI, no setisearch/reports
    def c9() -> None:
        rd = (REPO / "README.md").read_text(encoding="utf-8")
        cs = (REPO / "CONTINUE_SETI.md").read_text(encoding="utf-8")
        check("| **23. Spor N17" in rd, "README missing Row 23")
        check("34. **Spor N17" in cs, "CONTINUE_SETI missing item 34")
        check(not (REPO / "reports").exists(), "forbidden setisearch/reports exists")

    run_check("N17_9_repo_index_updates", c9)

    # N17_10: SETI_ACTIVE_CONTINUATION.json invariants
    def c10() -> None:
        sc = json.loads((ROOT / "SETI_ACTIVE_CONTINUATION.json").read_text(encoding="utf-8"))
        check(len(sc) == 522, f"len={len(sc)} != 522")
        check(sc.get("active_phase") == "D097", "active_phase changed")
        check(sc.get("current_table_cells") == 107105, "current_table_cells changed")
        check(sc.get("old90_and_Rubin_stay_stopped") is True, "old90_and_Rubin_stay_stopped changed")
        check("updated_utc" not in sc, "forbidden updated_utc present")
        check(sc["n17_100k_gaia_rvs_unified_125k_completed"]["stars_analyzed"] == 100000, "n17 json block missing")

    run_check("N17_10_continuation_json_invariants", c10)

    # N17_11: WS17 vs GIT17 parity + git file hygiene (<40MB) + ZIP integrity
    def c11() -> None:
        for sub in ("scripts", "results", "figures"):
            ws_files = {p.name: sha256_file(p) for p in (WS17 / sub).iterdir() if p.is_file()}
            gt_files = {p.name: sha256_file(p) for p in (GIT17 / sub).iterdir() if p.is_file()}
            check(ws_files == gt_files, f"parity mismatch in {sub}")
        for p in GIT17.rglob("*"):
            if p.is_file():
                check(p.suffix.lower() not in {".fits", ".h5", ".npy", ".jsonl"}, f"forbidden ext in git: {p}")
                check("__pycache__" not in p.parts, f"pycache in git: {p}")
                check(p.stat().st_size < 40 * 1024 * 1024, f"oversized git file (>40MB): {p}")
        check(ZIP17.exists() and ZIP17.stat().st_size > 100_000, "ZIP17 missing")
        with zipfile.ZipFile(ZIP17, "r") as zf:
            check(zf.testzip() is None, "corrupt ZIP17")
            check(not any(n.lower().endswith((".fits", ".h5", ".csv.gz")) for n in zf.namelist()), "bulk archive inside ZIP17")

    run_check("N17_11_git_parity_hygiene_and_zip", c11)

    # N17_12: Non-recursive N16 audit checks (1..9, 11, 12; check 10 intentionally superseded by N17 len=522)
    def c12() -> None:
        n16_audit = WS16 / "scripts/audit_n16_25000star_gaia_rvs.py"
        src = n16_audit.read_text(encoding="utf-8").replace(
            'run_check("N16_10_continuation_json_invariants", c10)',
            "# N16_10 skipped cleanly (superseded by N17 len=522)",
        )
        res = subprocess.run(["/usr/bin/python3", "-S", "-"], input=src, capture_output=True, text=True)
        for i in (1, 2, 3, 4, 5, 6, 7, 8, 9, 11, 12):
            check(f"[PASS] N16_{i}_" in res.stdout, f"N16 check {i} failed: {res.stdout}\n{res.stderr}")

    run_check("N17_12_n16_nonrecursive_regression", c12)

    print(f"\nN17_100K_GAIA_RVS_AUDIT: {passed}/12 PASSED")
    return 0 if passed == 12 else 1


if __name__ == "__main__":
    raise SystemExit(main())
