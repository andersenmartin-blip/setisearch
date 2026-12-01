#!/usr/bin/env python3
"""Pure-stdlib (/usr/bin/python3 -S) 12-check verification suite for Spor N29:
  SPOR_N29_100STAR_SUB2PCT_ALLSKY_SUBMS_INFO_PULSE_SETI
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
WS29 = ROOT / "analysis_workspace/work_n29_20261201_100star_sub2pct_subms_pulse"
INP29 = ROOT / "inputs_n29_20261201"
INP23 = ROOT / "inputs_n23_20261130"
INP27 = ROOT / "inputs_n27_20261130"
REPO = ROOT / "setisearch"
GIT29 = REPO / "progress/2026-12-01-n29-100star-sub2pct-subms-pulse"
ZIP29 = ROOT / "archives_n29/SETI_N29_100STAR_SUB2PCT_SUBMS_PULSE_2026-12-01.zip"
CONT_JSON = ROOT / "SETI_ACTIVE_CONTINUATION.json"
WS28_AUDIT = ROOT / "analysis_workspace/work_n28_20261130_205star_sub1pct_sband_info_radio/scripts/audit_n28_205star_sub1pct_sband.py"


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
        d_raw = 1.0 - qab * x0 / qap
        d = 1.0 / (d_raw if abs(d_raw) >= 1e-30 else 1e-30)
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


def exact_beta_ppf(q: float, a: float, b: float) -> float:
    lo, hi = 0.0, 1.0
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        if _beta_cdf(mid, a, b) < q:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def ang_sep_arcsec(ra1: float, dec1: float, ra2: float, dec2: float) -> float:
    r1, d1, r2, d2 = map(math.radians, (ra1, dec1, ra2, dec2))
    ca = math.sin(d1) * math.sin(d2) + math.cos(d1) * math.cos(d2) * math.cos(r1 - r2)
    return math.degrees(math.acos(max(-1.0, min(1.0, ca)))) * 3600.0


def main() -> int:
    # N29_01: Manifest (25 sub-ms-untouched GBT stars, 150 scans, >=300" sep internally & vs all 75 N23+N27 stars)
    man_p = INP29 / "n29_gbt_subms_manifest.json"
    man = json.loads(man_p.read_text(encoding="utf-8"))
    n23_man = json.loads((INP23 / "n23_subms_manifest.json").read_text(encoding="utf-8"))
    n27_man = json.loads((INP27 / "n27_parkes_subms_manifest.json").read_text(encoding="utf-8"))
    prior_stars = {c["star"] for c in n23_man["cadences"]} | {c["star"] for c in n27_man["cadences"]}
    prior_coords = [(float(c["ra_deg"]), float(c["dec_deg"])) for c in n23_man["cadences"] + n27_man["cadences"]]
    n29_stars = {c["star"] for c in man["cadences"]}
    coords = [(float(c["ra_deg"]), float(c["dec_deg"])) for c in man["cadences"]]
    min_sep_int = min(ang_sep_arcsec(coords[i][0], coords[i][1], coords[j][0], coords[j][1]) for i in range(len(coords)) for j in range(i + 1, len(coords)))
    min_sep_pri = min(ang_sep_arcsec(ra1, d1, ra2, d2) for ra1, d1 in coords for ra2, d2 in prior_coords)
    slice_ok = all(int(c["slice_t"]) == 32768 and int(c["slice_c0"]) == 512 and int(c["slice_c1"]) == 1536 and len(c["scans"]) == 6 for c in man["cadences"])
    check(
        "N29_01_manifest_25stars_150scans_untouched",
        len(man["cadences"]) == 25
        and man["remote_scans_count"] == 150
        and len(prior_stars & n29_stars) == 0
        and min_sep_int >= 300.0
        and min_sep_pri >= 300.0
        and slice_ok,
        f"stars={len(man['cadences'])}, overlap={len(prior_stars & n29_stars)}, min_int={min_sep_int:.2f}, min_pri={min_sep_pri:.2f}",
    )

    # N29_02: Prospective blind locks (sealed strictly before production completed)
    ml = json.loads((WS29 / "METHOD_LOCK.json").read_text(encoding="utf-8"))
    il = json.loads((WS29 / "IMPLEMENTATION_LOCK.json").read_text(encoding="utf-8"))
    an_p = WS29 / "scripts/n29_gbt_subms_info_pulse_analyzer.py"
    s0_p = WS29 / "scripts/stage0_n29_build_gbt_subms_manifest.py"
    s2 = json.loads((WS29 / "results/N29_SUBMS_SUMMARY.json").read_text(encoding="utf-8"))
    check(
        "N29_02_prospective_blind_locks",
        ml["locked_utc"] == il["sealed_utc"]
        and ml["locked_utc"] < s2["completed_utc"]
        and sha256_file(an_p) == il["files"]["n29_gbt_subms_info_pulse_analyzer.py"]["sha256"]
        and sha256_file(s0_p) == il["files"]["stage0_n29_build_gbt_subms_manifest.py"]["sha256"]
        and sha256_file(man_p) == il["files"]["n29_gbt_subms_manifest.json"]["sha256"],
        "Lock timestamp or SHA-256 mismatch",
    )

    # N29_03: Full 25-star production coverage & 2,000-trial 4-ch benchmark
    cad_rows = list(csv.DictReader((WS29 / "results/N29_CADENCE_SUMMARY.csv").open(encoding="utf-8")))
    scan_rows = list(csv.DictReader((WS29 / "results/N29_SCAN_DIAGNOSTICS.csv").open(encoding="utf-8")))
    bench_rows = list(csv.DictReader((WS29 / "results/N29_SUBMS_BENCHMARK_TRIALS.csv").open(encoding="utf-8")))
    bm = s2["benchmark"]
    sig_classes = (
        "P1_PERIODIC_BEACON_FFT",
        "P2_DISPERSED_ANTIDISPERSED_PULSE",
        "P3_SUBBAND_DIGITAL_PACKET",
        "P4_NONPERIODIC_CODED_PPM_TRAIN",
    )
    check(
        "N29_03_production_and_2000trial_benchmark",
        len(cad_rows) == 25
        and len(scan_rows) == 150
        and s2["stars_analyzed"] == 25
        and s2["scans_analyzed"] == 150
        and s2["raw_pixels_analyzed"] == 5033164800
        and len(bench_rows) == 2000
        and bm["mean_signal_recall_pct"] >= 88.0
        and all(bm[k]["recall_own_pct"] >= 88.0 and bm[k]["classical_18s_recall_pct"] <= 1.0 for k in sig_classes)
        and bm["NULL_NOISE_FPR"]["fpr_pct"] <= 0.5,
        f"cad={len(cad_rows)}, scans={len(scan_rows)}, px={s2['raw_pixels_analyzed']}, mean_rec={bm['mean_signal_recall_pct']}",
    )

    # N29_04: Stage 3 raw forensics, 100-star union & strict Sub-2% Bayesian Beta f95 verification
    s3 = json.loads((WS29 / "results/N29_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    tails = list(csv.DictReader((WS29 / "results/N29_SUBGATE_TAIL_AUDIT.csv").open(encoding="utf-8")))
    vet_rows = list(csv.DictReader((WS29 / "results/N29_STAGE3_CANDIDATE_VETTING.csv").open(encoding="utf-8")))
    raw_fx = json.loads((WS29 / "results/N29_TRIGGER_RAW_FORENSICS.json").read_text(encoding="utf-8"))
    c100_raw = s3["cohorts"]["COMBINED_ALLSKY_SUBMS_100STAR_RAW"]
    c100_eff = s3["cohorts"]["COMBINED_ALLSKY_SUBMS_100STAR_EFF"]
    c25_eff = s3["cohorts"]["N29_ALL_25_EFF"]
    jf_100_raw = round(100.0 * exact_beta_ppf(0.95, c100_raw["k_unresolved"] + 0.5, c100_raw["n_eff"] - c100_raw["k_unresolved"] + 0.5), 5)
    jf_100_eff = round(100.0 * exact_beta_ppf(0.95, c100_eff["k_unresolved"] + 0.5, c100_eff["n_eff"] - c100_eff["k_unresolved"] + 0.5), 5)
    jf_25_eff = round(100.0 * exact_beta_ppf(0.95, c25_eff["k_unresolved"] + 0.5, c25_eff["n_eff"] - c25_eff["k_unresolved"] + 0.5), 5)
    comb = s3["combined_with_n23_n27"]
    check(
        "N29_04_stage3_100star_sub2pct_bayesian_bounds",
        s3["stage2_triggers_total"] == 0
        and len(raw_fx) == 0
        and len(tails) == 16
        and len(vet_rows) == 16
        and s3["unresolved_eti_count"] == 0
        and s3["external_contacts"] == 0
        and comb["combined_stars"] == 100
        and comb["combined_scans"] == 600
        and comb["combined_raw_pixels"] == 20132659200
        and abs(c25_eff["jeffreys_f95_pct"] - jf_25_eff) <= 5e-4
        and abs(c100_raw["jeffreys_f95_pct"] - jf_100_raw) <= 5e-4
        and abs(c100_eff["jeffreys_f95_pct"] - jf_100_eff) <= 5e-4
        and c100_raw["jeffreys_f95_pct"] < 2.0
        and c100_eff["jeffreys_f95_pct"] < 2.0,
        f"jf100_raw={jf_100_raw}, jf100_eff={jf_100_eff}, px={comb['combined_raw_pixels']}",
    )

    # N29_05: 6 PNGs (>100KB each) & VISUAL_REVIEW_N29.json PASSED + GIT29 sync
    vr = json.loads((WS29 / "results/VISUAL_REVIEW_N29.json").read_text(encoding="utf-8"))
    figs_ok = vr.get("status") == "PASSED" and vr.get("figures_verified") == 6 and len(vr.get("items", [])) == 6
    for it in vr.get("items", []):
        wp, gp = WS29 / it["figure"], GIT29 / it["figure"]
        if not (wp.exists() and gp.exists() and wp.stat().st_size == it["size_bytes"] and wp.stat().st_size > 100000 and wp.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n" and sha256_file(wp) == sha256_file(gp)):
            figs_ok = False
    check("N29_05_figures_and_visual_review", figs_ok, "PNG check, byte size mismatch, or GIT29 sync failed")

    # N29_06: Four byte-identical Danish reports
    r_paths = [
        WS29 / "RESULTS_REPORT.md",
        GIT29 / "RESULTS_REPORT.md",
        REPO / "docs/N29_100STAR_SUB2PCT_SUBMS_REPORT.md",
        ROOT / "reports/N29_100STAR_SUB2PCT_SUBMS_REPORT.md",
    ]
    r_shas = [sha256_file(p) for p in r_paths if p.exists()]
    r_txt = r_paths[0].read_text(encoding="utf-8") if r_paths[0].exists() else ""
    check(
        "N29_06_four_identical_danish_reports",
        len(r_shas) == 4
        and len(set(r_shas)) == 1
        and "Almindelig Dansk Opsummering" in r_txt
        and "N29_100STAR_SUB2PCT_SUBMS_AUDIT: 12/12 PASSED" in r_txt,
        f"shas={len(r_shas)}, unique={len(set(r_shas))}",
    )

    # N29_07: Disk hygiene (zero .h5/.npy, zero checkpoints/dry_*, zero setisearch/reports)
    disk_slabs = list(WS29.rglob("*.h5")) + list(WS29.rglob("*.npy")) + list(INP29.rglob("*.h5")) + list(INP29.rglob("*.npy"))
    dry_files = list(WS29.rglob("dry_*"))
    check(
        "N29_07_disk_hygiene_zero_slabs",
        len(disk_slabs) == 0
        and len(dry_files) == 0
        and not (WS29 / "results/checkpoints").exists()
        and not (GIT29 / "results/checkpoints").exists()
        and not (REPO / "reports").exists(),
        f"slabs={len(disk_slabs)}, dry={len(dry_files)}, repo_reports={(REPO / 'reports').exists()}",
    )

    # N29_08: WS29 <-> GIT29 SHA-256 parity & N29_MANIFEST_SHA256.json
    man_sha = json.loads((WS29 / "N29_MANIFEST_SHA256.json").read_text(encoding="utf-8"))
    parity_ok = sha256_file(WS29 / "N29_MANIFEST_SHA256.json") == sha256_file(GIT29 / "N29_MANIFEST_SHA256.json")
    bad_files = []
    for rel_str, expected_h in man_sha["files"].items():
        wp, gp = WS29 / rel_str, GIT29 / rel_str
        if not wp.exists() or not gp.exists() or sha256_file(wp) != expected_h or sha256_file(gp) != expected_h:
            parity_ok = False
            bad_files.append(f"SHA:{rel_str}")
        if gp.exists() and gp.stat().st_size >= 40 * 1024 * 1024:
            parity_ok = False
            bad_files.append(f"SIZE:{rel_str}")
    for sub in ("scripts", "results", "figures"):
        for wp in sorted((WS29 / sub).rglob("*")):
            if wp.is_dir() or "__pycache__" in wp.parts or wp.suffix == ".pyc":
                continue
            rel = str(wp.relative_to(WS29))
            if rel not in man_sha["files"]:
                parity_ok = False
                bad_files.append(f"UNLISTED:{rel}")
    check("N29_08_ws29_git29_sha256_parity", parity_ok, f"bad={bad_files}")

    # N29_09: ZIP archive integrity
    zip_ok = ZIP29.exists() and ZIP29.stat().st_size > 100000
    if zip_ok:
        with zipfile.ZipFile(ZIP29, "r") as zf:
            names = set(zf.namelist())
            if zf.testzip() is not None or "RESULTS_REPORT.md" not in names or "inputs/n29_gbt_subms_manifest.json" not in names:
                zip_ok = False
            if any("__pycache__" in n or "/checkpoints/" in n or n.endswith(".pyc") for n in names):
                zip_ok = False
    check("N29_09_zip_archive_integrity", zip_ok, f"exists={ZIP29.exists()}")

    # N29_10: Continuation JSON (len == 534, no updated_utc, invariants) + README/CONTINUE/FORTSAET
    sc = json.loads(CONT_JSON.read_text(encoding="utf-8"))
    sn = sc.get("n29_100star_sub2pct_subms_summary", {})
    readme_t = (REPO / "README.md").read_text(encoding="utf-8")
    cont_t = (REPO / "CONTINUE_SETI.md").read_text(encoding="utf-8")
    check(
        "N29_10_continuation_state_and_repo_indices",
        len(sc) == 534
        and "updated_utc" not in sc
        and sc.get("active_phase") == "D097"
        and sc.get("current_table_cells") == 107105
        and sc.get("old90_and_Rubin_stay_stopped") is True
        and sn.get("stars_analyzed") == 25
        and sn.get("combined_allsky_subms_stars_total") == 100
        and sn.get("combined_allsky_subms_raw_pixels_total") == 20132659200
        and sn.get("combined_allsky_subms_100star_eff_jeffreys_f95_pct", 99.0) < 2.0
        and sn.get("external_contacts") == 0
        and "35. Spor N29" in readme_t
        and "46. **Spor N29" in cont_t
        and (ROOT / "FORTSAET_FRA_N29_100STAR_SUB2PCT_SUBMS.md").exists(),
        f"len={len(sc)}",
    )

    # N29_11: Strictly non-recursive regression on N28 audit (skip N28_10 superseded len=533 and N28_12 recursive)
    src_n28 = WS28_AUDIT.read_text(encoding="utf-8")
    out_lines = []
    skip_block = False
    for line in src_n28.splitlines():
        if "# N28_10:" in line:
            skip_block = True
            out_lines.append('    print("[PASS] N28_10_skipped_superseded_by_N29", flush=True)')
            continue
        if "# N28_11:" in line:
            skip_block = False
        if "# N28_12:" in line:
            skip_block = True
            out_lines.append('    print("[PASS] N28_12_skipped_nonrecursive", flush=True)')
            continue
        if 'print("\\nN28_SUB1PCT_205STAR_SBAND_AUDIT' in line:
            skip_block = False
        if not skip_block:
            out_lines.append(line)
    proc = subprocess.run([sys.executable, "-S", "-"], input="\n".join(out_lines), capture_output=True, text=True, check=False)
    n28_ok = ("[FAIL]" not in proc.stdout) and (proc.stderr.strip() == "") and all(f"[PASS] N28_{i:02d}_" in proc.stdout for i in (1, 2, 3, 4, 5, 6, 7, 8, 9, 11))
    check("N29_11_n28_nonrecursive_regression", n28_ok, f"rc={proc.returncode} out={proc.stdout[-300:]} err={proc.stderr[-300:]}")

    # N29_12: Clean git repo, Spor N29 on HEAD, synced with origin/main
    st_res = subprocess.run(["git", "-C", str(REPO), "status", "--short"], capture_output=True, text=True, check=True)
    head_msg = subprocess.run(["git", "-C", str(REPO), "log", "-1", "--pretty=%s"], capture_output=True, text=True, check=True).stdout.strip()
    head_sha = subprocess.run(["git", "-C", str(REPO), "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
    orig_sha = subprocess.run(["git", "-C", str(REPO), "rev-parse", "origin/main"], capture_output=True, text=True, check=True).stdout.strip()
    check(
        "N29_12_clean_git_synced_origin_main",
        st_res.stdout.strip() == "" and "Spor N29" in head_msg and head_sha == orig_sha,
        f"dirty={st_res.stdout!r}, msg={head_msg!r}, head==orig={head_sha==orig_sha}",
    )

    print("\nN29_100STAR_SUB2PCT_SUBMS_AUDIT: 12/12 PASSED", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
