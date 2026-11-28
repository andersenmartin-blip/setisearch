#!/usr/bin/env python3
"""12-Point Pure-Stdlib Audit for Spor N15 (1,500-Star TESS 20s / Unified 2,058-Star Census)."""
from __future__ import annotations

import csv
import hashlib
import json
import subprocess
import zipfile
from pathlib import Path

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
WS15 = ROOT / "analysis_workspace/work_n15_20261128_1500star_tess20s_blindspot"
INP15 = ROOT / "inputs_n15_20261128"
REPO = ROOT / "setisearch"
GIT15 = REPO / "progress/2026-11-28-n15-1500star-tess20s-blindspot"
ZIP15 = ROOT / "archives_n15/SETI_N15_1500STAR_TESS20S_BLINDSPOT_2026-11-28.zip"

EXPECTED_ANALYZER_SHA256 = "dcb623f824c0abfa44c3abe1bfc7cc81a90115c828d477f670bcefbde024f9f0"
EXPECTED_METHOD_SHA256 = "c351a99c7f9622d0fdce9ce1eaaaf56438ea3b75d2389bcee9ba91d993fc68d8"
EXPECTED_CATALOG_SHA256 = "cd34683f3048515aa059324afd0ee9add63182eade1e27dcf0e54ec05629aa93"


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

    # N15_1: Prospective blind locks & sealed analyzer SHA-256
    def c1() -> None:
        il = json.loads((WS15 / "results/IMPLEMENTATION_LOCK.json").read_text(encoding="utf-8"))
        ml = json.loads((WS15 / "results/METHOD_LOCK.json").read_text(encoding="utf-8"))
        check(il.get("pre_acquisition_blind_lock") is True, "IMPLEMENTATION_LOCK not blind")
        check(ml.get("locked_utc") == il.get("sealed_utc"), "lock timestamp mismatch")
        check(il.get("analyzer_sha256") == EXPECTED_ANALYZER_SHA256, "impl analyzer sha mismatch")
        check(il.get("method_lock_sha256") == EXPECTED_METHOD_SHA256, "impl method sha mismatch")
        check(il.get("target_catalog_sha256") == EXPECTED_CATALOG_SHA256, "impl catalog sha mismatch")
        check(sha256_file(WS15 / "scripts/n15_1500star_tess20s_streaming_analyzer.py") == EXPECTED_ANALYZER_SHA256, "analyzer modified")
        check(sha256_file(WS15 / "results/METHOD_LOCK.json") == EXPECTED_METHOD_SHA256, "METHOD_LOCK modified")
        check(sha256_file(INP15 / "n15_target_catalog.json") == EXPECTED_CATALOG_SHA256, "catalog modified")

    run_check("N15_1_locks_and_sealed_analyzer_sha256", c1)

    # N15_2: 1,500 Milky Way stars, zero N7 overlap, 139.22M cadences
    def c2() -> None:
        s15 = json.loads((WS15 / "results/N15_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
        check(s15["stars_analyzed"] == 1500, "stars != 1500")
        check(s15["unified_tess_mw_stars"] == 2058, "unified != 2058")
        check(s15["total_valid_20s_cadences"] == 139216912, "cadences mismatch")
        check(s15["unified_tess_cadences"] == 147855895, "unified cadences mismatch")
        with (WS15 / "results/N15_STAR_SUMMARY.csv").open("r", encoding="utf-8") as fh:
            r15 = list(csv.DictReader(fh))
        check(len(r15) == 1500, f"star rows={len(r15)}")
        with (ROOT / "analysis_workspace/work_n7_20261127_tess_milky_way_megastructures/results/N7_TESS_MILKY_WAY_CATALOG.csv").open("r", encoding="utf-8") as fh:
            n7_tics = {int(r["tic_id"]) for r in csv.DictReader(fh) if (r.get("tic_id") or "").isdigit()}
        n15_tics = {int(r["tic_id"]) for r in r15}
        check(len(n15_tics) == 1500, "duplicate TICs in N15")
        check(len(n15_tics & n7_tics) == 0, "overlap with N7 TICs")
        for r in r15:
            ra, dec = float(r["ra_deg"]), float(r["dec_deg"])
            check(not (70.0 <= ra <= 92.0 and -74.0 <= dec <= -64.0), "LMC star in N15")
            check(not (5.0 <= ra <= 25.0 and -76.0 <= dec <= -70.0), "SMC star in N15")

    run_check("N15_2_1500_stars_zero_n7_overlap_and_hygiene", c2)

    # N15_3: RAM streaming 20.808 GiB & zero bulk FITS
    def c3() -> None:
        s15 = json.loads((WS15 / "results/N15_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
        check(s15["total_fits_bytes_streamed"] == 22342878720, "bytes mismatch")
        check(not any(WS15.rglob("*.fits")), "bulk FITS found in WS15")
        check(not any((WS15 / "results").glob("n15_checkpoint_*.jsonl")), "uncleaned checkpoints")

    run_check("N15_3_ram_streaming_and_zero_bulk_fits", c3)

    # N15_4: 1,400-trial 20s vs 2-min benchmark
    def c4() -> None:
        s15 = json.loads((WS15 / "results/N15_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
        inj = s15["injections"]
        check(inj["trials_total"] == 1400, "trials != 1400")
        check(inj["per_morphology"]["F1_SUBMINUTE_LASER"]["n15_rate"] == 0.81, "F1 rate mismatch")
        check(inj["per_morphology"]["FRED_STELLAR_FLARE"]["n15_rate"] == 0.005, "FRED FPR mismatch")
        check(inj["per_morphology"]["CR_1PX"]["n15_rate"] == 0.0, "CR FPR mismatch")
        check(inj["per_morphology"]["PURE_SINUSOID"]["n15_rate"] == 0.0, "Sinusoid FPR mismatch")
        with (WS15 / "results/N15_INJECTION_BENCHMARK.csv").open("r", encoding="utf-8") as fh:
            check(len(list(csv.DictReader(fh))) == 1400, "bench rows != 1400")

    run_check("N15_4_benchmark_1400_trials", c4)

    # N15_5: Stage 3 forensic vetting -> 0 ETI
    def c5() -> None:
        v15 = json.loads((WS15 / "results/N15_STAGE3_VETTING.json").read_text(encoding="utf-8"))
        check(v15["stage2_triggers_vetted"] == 20, "triggers != 20")
        check(v15["independent_sec2_fastlc_checks"] == 10, "sec2 checks != 10")
        check(sum(v15["veto_breakdown"].values()) == 20, "veto sum != 20")
        check(v15["verified_eti_candidates"] == 0, "verified_eti != 0")
        check(v15["external_contacts"] == 0, "external_contacts != 0")
        with (WS15 / "results/N15_CANDIDATES_VETTED.csv").open("r", encoding="utf-8") as fh:
            vet = list(csv.DictReader(fh))
        check(len(vet) == 20 and all(r["eti_status"] != "UNRESOLVED_ETI_CANDIDATE" for r in vet), "unresolved trigger remains")

    run_check("N15_5_stage3_forensic_vetting_zero_eti", c5)

    # N15_6: Unified 2,058-star Bayesian bounds
    def c6() -> None:
        s15 = json.loads((WS15 / "results/N15_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
        zb = s15["provisional_zero_eti_bayesian_bounds"]
        check(zb["n15_1500stars_raw"]["jeffreys_f95_pct"] == 0.1279, "n15 raw J mismatch")
        check(zb["unified_2058_tess_raw"]["jeffreys_f95_pct"] == 0.0933, "u2058 raw J mismatch")
        check(zb["unified_2058_tess_eff"]["jeffreys_f95_pct"] == 0.1811, "u2058 eff J mismatch")
        check(zb["per_star_day_unified"]["jeffreys_f95_pct"] == 0.00366, "per_star_day mismatch")

    run_check("N15_6_unified_2058_bayesian_bounds", c6)

    # N15_7: 6 PNG figures + VISUAL_REVIEW_N15.json
    def c7() -> None:
        vr = json.loads((WS15 / "results/VISUAL_REVIEW_N15.json").read_text(encoding="utf-8"))
        check(vr.get("status") == "PASSED", "visual review not PASSED")
        figs = vr.get("figures_verified", [])
        check(len(figs) == 6, "fig count != 6")
        for fn in figs:
            p = WS15 / "figures" / fn
            check(p.exists() and p.stat().st_size > 20_000, f"missing/small fig {fn}")

    run_check("N15_7_figures_and_visual_review", c7)

    # N15_8: 4 identical reports + continuation md
    def c8() -> None:
        paths = [
            WS15 / "RESULTS_REPORT.md",
            GIT15 / "RESULTS_REPORT.md",
            REPO / "docs/N15_1500STAR_TESS20S_BLINDSPOT_REPORT.md",
            ROOT / "reports/N15_1500STAR_TESS20S_BLINDSPOT_REPORT.md",
        ]
        check(len({sha256_file(p) for p in paths}) == 1, "reports not byte-identical")
        check((ROOT / "FORTSAET_FRA_N15_1500STAR_TESS20S.md").exists(), "missing FORTSAET_FRA_N15 md")

    run_check("N15_8_four_identical_reports", c8)

    # N15_9: README Row 21 & CONTINUE_SETI item 32
    def c9() -> None:
        rd = (REPO / "README.md").read_text(encoding="utf-8")
        cs = (REPO / "CONTINUE_SETI.md").read_text(encoding="utf-8")
        check("| **21. Spor N15" in rd, "README missing Row 21")
        check("32. **Spor N15" in cs, "CONTINUE_SETI missing item 32")
        check(not (REPO / "reports").exists(), "forbidden setisearch/reports exists")

    run_check("N15_9_repo_index_updates", c9)

    # N15_10: SETI_ACTIVE_CONTINUATION.json len=520 invariants
    def c10() -> None:
        sc = json.loads((ROOT / "SETI_ACTIVE_CONTINUATION.json").read_text(encoding="utf-8"))
        check(len(sc) == 520, f"len={len(sc)} != 520")
        check(sc.get("active_phase") == "D097", "active_phase changed")
        check(sc.get("current_table_cells") == 107105, "current_table_cells changed")
        check(sc.get("old90_and_Rubin_stay_stopped") is True, "old90_and_Rubin_stay_stopped changed")
        check("updated_utc" not in sc, "forbidden updated_utc present")
        check(sc["n15_1500star_tess20s_blindspot_completed"]["stars_analyzed"] == 1500, "n15 json block missing")

    run_check("N15_10_continuation_json_invariants", c10)

    # N15_11: WS15 vs GIT15 parity + git file hygiene + ZIP integrity
    def c11() -> None:
        for sub in ("scripts", "results", "figures"):
            ws_files = {p.name: sha256_file(p) for p in (WS15 / sub).iterdir() if p.is_file()}
            gt_files = {p.name: sha256_file(p) for p in (GIT15 / sub).iterdir() if p.is_file()}
            check(ws_files == gt_files, f"parity mismatch in {sub}")
        for p in GIT15.rglob("*"):
            if p.is_file():
                check(p.suffix.lower() not in {".fits", ".h5", ".npy", ".jsonl"}, f"forbidden ext in git: {p}")
                check(p.stat().st_size < 48 * 1024 * 1024, f"oversized git file: {p}")
        check(ZIP15.exists() and ZIP15.stat().st_size > 100_000, "ZIP15 missing")
        with zipfile.ZipFile(ZIP15, "r") as zf:
            check(zf.testzip() is None, "corrupt ZIP15")
            check(not any(n.lower().endswith((".fits", ".h5")) for n in zf.namelist()), "FITS/H5 inside ZIP15")

    run_check("N15_11_git_parity_hygiene_and_zip", c11)

    # N15_12: Non-recursive N14 audit checks (1..9, 11, 12; check 10 intentionally superseded by N15 len=520)
    def c12() -> None:
        n14_audit = ROOT / "analysis_workspace/work_n14_20261128_300star_harps_transient_comb/scripts/audit_n14_300star_harps.py"
        src = n14_audit.read_text(encoding="utf-8").replace(
            'run_check("N14_10_continuation_json_invariants", c10)',
            '# N14_10 skipped cleanly (superseded by N15 len=520)',
        )
        res = subprocess.run(["/usr/bin/python3", "-S", "-"], input=src, capture_output=True, text=True)
        for i in (1, 2, 3, 4, 5, 6, 7, 8, 9, 11, 12):
            check(f"[PASS] N14_{i}_" in res.stdout, f"N14 check {i} failed: {res.stdout}\n{res.stderr}")

    run_check("N15_12_n14_nonrecursive_regression", c12)

    print(f"\nN15_1500STAR_TESS20S_AUDIT: {passed}/12 PASSED")
    return 0 if passed == 12 else 1


if __name__ == "__main__":
    raise SystemExit(main())
