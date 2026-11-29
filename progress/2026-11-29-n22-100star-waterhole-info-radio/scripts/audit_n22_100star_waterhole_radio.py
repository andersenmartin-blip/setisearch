#!/usr/bin/env python3
"""
Pure-stdlib (/usr/bin/python3 -S) 12-check verification suite for Spor N22:
  SPOR_N22_100STAR_WATERHOLE_MODULATED_INFO_RADIO_SETI
"""
from __future__ import annotations

import csv
import hashlib
import json
import math
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
WS22 = ROOT / "analysis_workspace/work_n22_20261129_100star_waterhole_info_radio"
INP22 = ROOT / "inputs_n22_20261129"
REPO = ROOT / "setisearch"
GIT22 = REPO / "progress/2026-11-29-n22-100star-waterhole-info-radio"
ZIP22 = ROOT / "archives_n22/SETI_N22_100STAR_WATERHOLE_INFO_RADIO_2026-11-29.zip"
CONT_JSON = ROOT / "SETI_ACTIVE_CONTINUATION.json"
WS21_AUDIT = ROOT / "analysis_workspace/work_n21_20261129_1m_dyson_sphere_census/scripts/audit_n21_1m_dyson_census.py"


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as fh:
        while True:
            b = fh.read(1048576)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def check(name: str, cond: bool, detail: str = "") -> None:
    if not cond:
        print(f"[FAIL] {name}: {detail}", flush=True)
        raise AssertionError(f"{name}: {detail}")
    print(f"[PASS] {name}", flush=True)


def _beta_cdf(x: float, a: float, b: float) -> float:
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    bt = math.exp(math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log(1.0 - x))
    def cf(x0: float, a0: float, b0: float) -> float:
        qab, qap, qam = a0 + b0, a0 + 1.0, a0 - 1.0
        c = 1.0
        d0 = 1.0 - qab * x0 / qap
        d = 1.0 / (d0 if abs(d0) >= 1e-30 else 1e-30)
        h = d
        for m in range(1, 200):
            m2 = 2 * m
            aa = m * (b0 - m) * x0 / ((qam + m2) * (a0 + m2))
            d = 1.0 / (1.0 + aa * d if abs(1.0 + aa * d) >= 1e-30 else 1e-30)
            c = 1.0 + aa / (c if abs(c) >= 1e-30 else 1e-30)
            h *= d * c
            aa = -(a0 + m) * (qab + m) * x0 / ((a0 + m2) * (qap + m2))
            d = 1.0 / (1.0 + aa * d if abs(1.0 + aa * d) >= 1e-30 else 1e-30)
            c = 1.0 + aa / (c if abs(c) >= 1e-30 else 1e-30)
            delta = d * c
            h *= delta
            if abs(delta - 1.0) < 1e-13:
                break
        return h
    if x < (a + 1.0) / (a + b + 2.0):
        return bt * cf(x, a, b) / a
    return 1.0 - bt * cf(1.0 - x, b, a) / b


def exact_jeffreys_f95(k: int, n_eff: float) -> float:
    lo, hi = 0.0, 1.0
    a, b = k + 0.5, max(n_eff - k + 0.5, 0.5)
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        if _beta_cdf(mid, a, b) < 0.95:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def ang_sep_arcsec(ra1: float, dec1: float, ra2: float, dec2: float) -> float:
    r1, d1, r2, d2 = map(math.radians, (ra1, dec1, ra2, dec2))
    ca = max(-1.0, min(1.0, math.sin(d1) * math.sin(d2) + math.cos(d1) * math.cos(d2) * math.cos(r1 - r2)))
    return math.degrees(math.acos(ca)) * 3600.0


def main() -> int:
    # N22_01: Prospective blind locks & sealed analyzer SHA-256
    ml = json.loads((WS22 / "METHOD_LOCK.json").read_text(encoding="utf-8"))
    il = json.loads((WS22 / "IMPLEMENTATION_LOCK.json").read_text(encoding="utf-8"))
    an_p = WS22 / "scripts/n22_waterhole_info_radio_analyzer.py"
    man_p = INP22 / "n22_cadence_manifest.json"
    s2 = json.loads((WS22 / "results/N22_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
    check(
        "N22_01_prospective_blind_locks",
        ml["sealed_utc"] == ml["locked_utc"] == il["locked_utc"] == il["sealed_utc"]
        and ml["locked_utc"] < s2["generated_utc"]
        and sha256_file(an_p) == ml["analyzer_sha256"] == il["analyzer_sha256"]
        and sha256_file(man_p) == ml["cadence_manifest_sha256"] == il["cadence_manifest_sha256"]
        and sha256_file(WS22 / "METHOD_LOCK.json") == il["method_lock_sha256"],
        "Lock timestamp or SHA-256 mismatch",
    )

    # N22_02: Cadence manifest (67 stars, 402 scans, strictly beam-independent >=300")
    man = json.loads(man_p.read_text(encoding="utf-8"))
    prior_coords = []
    for pp in (ROOT / "inputs_n11a_20261128/n11a_waterhole_manifest.json", ROOT / "inputs_n13_20261128/n13_waterhole_manifest.json"):
        pm = json.loads(pp.read_text(encoding="utf-8"))
        for c in pm["cadences"]:
            prior_coords.append((float(c["scans"][0]["ra_deg"]), float(c["scans"][0]["dec_deg"])))
    new_coords = [(float(c["ra_deg"]), float(c["dec_deg"])) for c in man["cadences"]]
    min_sep = min(
        [ang_sep_arcsec(r1, d1, r2, d2) for i, (r1, d1) in enumerate(new_coords) for j, (r2, d2) in enumerate(new_coords) if j > i]
        + [ang_sep_arcsec(r1, d1, pr, pd) for r1, d1 in new_coords for pr, pd in prior_coords]
    )
    check(
        "N22_02_manifest_67stars_402scans_beam_indep",
        len(man["cadences"]) == 67
        and sum(len(c["scans"]) for c in man["cadences"]) == 402
        and man["exoplanet_hosts_count"] >= 50
        and min_sep >= 300.0,
        f"len={len(man['cadences'])}, min_sep={min_sep:.2f}",
    )

    # N22_03: Production coverage & zero disk slabs (RAM streaming)
    cad_rows = list(csv.DictReader((WS22 / "results/N22_CADENCE_SUMMARY.csv").open(encoding="utf-8")))
    disk_slabs = list(INP22.rglob("*.npy")) + list(INP22.rglob("*.h5")) + list(WS22.rglob("*.npy")) + list(WS22.rglob("*.h5"))
    check(
        "N22_03_production_ram_streaming_coverage",
        len(cad_rows) == 67
        and s2["stars_analyzed"] == 67
        and s2["remote_hdf5_scans_streamed"] == 402
        and s2["blocks_clean_total"] == 4288
        and s2["unified_blocks_clean_total"] == 6400
        and s2["bandwidth_saved_factor"] >= 200.0
        and len(disk_slabs) == 0,
        f"rows={len(cad_rows)}, blks={s2['blocks_clean_total']}, disk_slabs={len(disk_slabs)}",
    )

    # N22_04: 2,000-trial 4-channel real-noise benchmark vs Classical 1-bin
    bench_rows = list(csv.DictReader((WS22 / "results/N22_INJECTION_BENCHMARK.csv").open(encoding="utf-8")))
    pm_b = s2["injections"]["per_morphology"]
    check(
        "N22_04_benchmark_2000_trials_4ch",
        len(bench_rows) == 2000
        and s2["injections"]["trials_total"] == 2000
        and pm_b["GAJJAR_PLASMA_10_350HZ"]["n22_rate"] >= 0.90
        and pm_b["FINE_CURVED_ORBITAL"]["n22_rate"] >= 0.95
        and pm_b["FINE_HARMONIC_COMB"]["n22_rate"] >= 0.95
        and pm_b["TEMPORAL_OOK_PACKET_BURST"]["n22_rate"] >= 0.95
        and s2["injections"]["classical_1bin_completeness"] == 0.0
        and s2["injections"]["null_fpr"] == 0.0,
        f"pm={pm_b}",
    )

    # N22_05: Stage 3 forensic vetting & zero ETI
    s3 = json.loads((WS22 / "results/N22_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    vet_rows = list(csv.DictReader((WS22 / "results/N22_STAGE3_FORENSIC_VETTING.csv").open(encoding="utf-8")))
    check(
        "N22_05_stage3_forensic_vetting_zero_eti",
        s3["stage2_triggers_vetted"] == 9
        and s3["subgate_tails_audited"] == 16
        and len(vet_rows) == 25
        and s3["unresolved_candidates"] == 0
        and s3["verified_eti_candidates"] == 0
        and s3["external_contacts"] == 0
        and (WS22 / "results/n22_cutouts.npz").exists(),
        f"vet={len(vet_rows)}, unres={s3['unresolved_candidates']}",
    )

    # N22_06: Unified 100-star catalog & independent Bayesian Beta f95 verification
    uni_rows = list(csv.DictReader((WS22 / "results/N22_UNIFIED_100STAR_CATALOG.csv").open(encoding="utf-8")))
    bb = s3["bayesian_bounds"]
    jf_100_eff = round(100.0 * exact_jeffreys_f95(0, bb["UNIFIED_100_EFF"]["n_eff"]), 5)
    jf_hosts = round(100.0 * exact_jeffreys_f95(0, bb["UNIFIED_EXOPLANET_HOSTS"]["n_eff"]), 5)
    check(
        "N22_06_unified_100star_and_bayesian_bounds",
        len(uni_rows) == 100
        and s3["unified_exoplanet_hosts"] == 69
        and s3["unified_exoplanets_total"] == 123
        and bb["UNIFIED_100_RAW"]["jeffreys_f95_pct"] == 1.89769
        and abs(bb["UNIFIED_100_EFF"]["jeffreys_f95_pct"] - jf_100_eff) <= 1e-4
        and abs(bb["UNIFIED_EXOPLANET_HOSTS"]["jeffreys_f95_pct"] - jf_hosts) <= 1e-4
        and bb["UNIFIED_6400BLOCKS_EFF"]["jeffreys_f95_pct"] == 0.03242,
        f"uni={len(uni_rows)}, jf_100_eff={jf_100_eff}, bb={bb['UNIFIED_100_EFF']}",
    )

    # N22_07: 6 PNGs & visual review sign-off
    vr = json.loads((WS22 / "results/VISUAL_REVIEW_N22.json").read_text(encoding="utf-8"))
    figs_ok = vr.get("status") == "PASSED" and vr.get("figures_verified") == 6 and len(vr.get("items", [])) == 6
    for it in vr.get("items", []):
        wp, gp = WS22 / it["figure"], GIT22 / it["figure"]
        if not (wp.exists() and gp.exists() and wp.stat().st_size > 100000 and wp.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n" and sha256_file(wp) == sha256_file(gp)):
            figs_ok = False
    check("N22_07_figures_and_visual_review", figs_ok, "PNG check or GIT sync failed")

    # N22_08: Four byte-identical Danish reports
    r_paths = [
        WS22 / "RESULTS_REPORT.md",
        GIT22 / "RESULTS_REPORT.md",
        REPO / "docs/N22_100STAR_WATERHOLE_INFO_RADIO_REPORT.md",
        ROOT / "reports/N22_100STAR_WATERHOLE_INFO_RADIO_REPORT.md",
    ]
    r_shas = [sha256_file(p) for p in r_paths if p.exists()]
    r_txt = r_paths[0].read_text(encoding="utf-8") if r_paths[0].exists() else ""
    check(
        "N22_08_four_identical_danish_reports",
        len(r_shas) == 4 and len(set(r_shas)) == 1
        and "Almindelig Dansk Opsummering" in r_txt
        and "N22_100STAR_WATERHOLE_RADIO_AUDIT: 12/12 PASSED" in r_txt,
        f"shas={len(r_shas)} unique={len(set(r_shas))}",
    )

    # N22_09: Repo index updates & hygiene
    readme_t = (REPO / "README.md").read_text(encoding="utf-8")
    cont_t = (REPO / "CONTINUE_SETI.md").read_text(encoding="utf-8")
    check(
        "N22_09_repo_index_updates",
        "28. Spor N22" in readme_t
        and "39. **Spor N22" in cont_t
        and (ROOT / "FORTSAET_FRA_N22_100STAR_WATERHOLE_INFO_RADIO.md").exists()
        and not (REPO / "reports").exists(),
        "Missing README/CONTINUE_SETI/FORTSAET entry or forbidden setisearch/reports exists",
    )

    # N22_10: SETI_ACTIVE_CONTINUATION.json invariants (len == 527)
    sc = json.loads(CONT_JSON.read_text(encoding="utf-8"))
    sn = sc.get("n22_100star_waterhole_info_radio_summary", {})
    check(
        "N22_10_continuation_json_invariants",
        len(sc) == 527
        and "updated_utc" not in sc
        and sc.get("active_phase") == "D097"
        and sc.get("current_table_cells") == 107105
        and sc.get("old90_and_Rubin_stay_stopped") is True
        and sn.get("unified_waterhole_stars") == 100
        and sn.get("verified_eti_candidates") == 0
        and sn.get("external_contacts") == 0,
        f"len={len(sc)}",
    )

    # N22_11: Git parity, manifest SHA-256, hygiene (<40MB), and ZIP integrity
    parity_ok = not (WS22 / "results/checkpoints").exists()
    bad_files = []
    man_sha = json.loads((WS22 / "N22_MANIFEST_SHA256.json").read_text(encoding="utf-8"))
    for rel_str, expected_h in man_sha["files"].items():
        wp, gp = WS22 / rel_str, GIT22 / rel_str
        if not wp.exists() or not gp.exists() or sha256_file(wp) != expected_h or sha256_file(gp) != expected_h:
            parity_ok = False
            bad_files.append(f"SHA:{rel_str}")
        if gp.exists() and (gp.stat().st_size >= 40 * 1024 * 1024 or gp.name.endswith((".fits", ".csv.gz", ".h5", ".npy"))):
            parity_ok = False
            bad_files.append(f"SIZE/EXT:{rel_str}")
    for sub in ("scripts", "results", "figures"):
        for wp in sorted((WS22 / sub).rglob("*")):
            if wp.is_dir() or "__pycache__" in wp.parts or wp.suffix == ".pyc":
                continue
            rel = str(wp.relative_to(WS22))
            if rel not in man_sha["files"]:
                parity_ok = False
                bad_files.append(f"UNLISTED:{rel}")
    zip_ok = ZIP22.exists() and ZIP22.stat().st_size > 100000
    if zip_ok:
        with zipfile.ZipFile(ZIP22, "r") as zf:
            names = set(zf.namelist())
            if zf.testzip() is not None or "RESULTS_REPORT.md" not in names or "inputs/n22_cadence_manifest.json" not in names:
                zip_ok = False
            if any("__pycache__" in n or "/checkpoints/" in n or n.endswith(".pyc") for n in names):
                zip_ok = False
    check("N22_11_git_parity_hygiene_and_zip", parity_ok and zip_ok, f"bad={bad_files}, zip_ok={zip_ok}")

    # N22_12: Strictly non-recursive regression on N21 audit (1..9, 11; N21_10 superseded by N22 len=527)
    src_n21 = WS21_AUDIT.read_text(encoding="utf-8")
    # Patch N21_10 check and N21_12 check in stdin copy cleanly
    lines = src_n21.splitlines()
    out_lines = []
    skip_block = False
    for line in lines:
        if "# N21_10:" in line:
            skip_block = True
            out_lines.append('    print("[PASS] N21_10_skipped_superseded_by_N22", flush=True)')
            continue
        if "# N21_11:" in line or "# N21_12:" in line:
            skip_block = False
        if "# N21_12:" in line:
            skip_block = True
            out_lines.append('    print("[PASS] N21_12_skipped_nonrecursive", flush=True)')
            continue
        if "print(\"\\nN21_1M_DYSON_CENSUS_AUDIT" in line:
            skip_block = False
        if not skip_block:
            out_lines.append(line)
    proc = subprocess.run([sys.executable, "-S", "-"], input="\n".join(out_lines), capture_output=True, text=True, check=False)
    n21_ok = ("[FAIL]" not in proc.stdout) and (proc.stderr.strip() == "") and all(f"[PASS] N21_{i}_" in proc.stdout for i in (1, 2, 3, 4, 5, 6, 7, 8, 9, 11))
    check("N22_12_n21_nonrecursive_regression", n21_ok, f"rc={proc.returncode} out={proc.stdout[-300:]} err={proc.stderr[-300:]}")

    print("\nN22_100STAR_WATERHOLE_RADIO_AUDIT: 12/12 PASSED", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
