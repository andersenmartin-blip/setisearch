#!/usr/bin/env python3
"""Pure-stdlib (/usr/bin/python3 -S) 12-check verification suite for Spor N27:
  SPOR_N27_PARKES_SOUTHERN_SUBMS_EXOPLANET_INFO_PULSE_SETI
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
WS27 = ROOT / "analysis_workspace/work_n27_20261130_parkes_southern_subms_exoplanet_pulse"
INP27 = ROOT / "inputs_n27_20261130"
INP23 = ROOT / "inputs_n23_20261130"
REPO = ROOT / "setisearch"
GIT27 = REPO / "progress/2026-11-30-n27-parkes-southern-subms-exoplanet-pulse"
ZIP27 = ROOT / "archives_n27/SETI_N27_PARKES_SOUTHERN_SUBMS_EXOPLANET_PULSE_2026-11-30.zip"
CONT_JSON = ROOT / "SETI_ACTIVE_CONTINUATION.json"
WS26_AUDIT = ROOT / "analysis_workspace/work_n26_20261130_parkes_southern_sband_info_radio/scripts/audit_n26_parkes_southern_sband.py"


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
    # N27_01: Prospective blind locks (sealed before production completed)
    ml = json.loads((WS27 / "METHOD_LOCK.json").read_text(encoding="utf-8"))
    il = json.loads((WS27 / "IMPLEMENTATION_LOCK.json").read_text(encoding="utf-8"))
    an_p = WS27 / "scripts/n27_parkes_subms_info_pulse_analyzer.py"
    s0_p = WS27 / "scripts/stage0_n27_build_parkes_subms_manifest.py"
    man_p = INP27 / "n27_parkes_subms_manifest.json"
    s2 = json.loads((WS27 / "results/N27_SUBMS_SUMMARY.json").read_text(encoding="utf-8"))
    check(
        "N27_01_prospective_blind_locks",
        ml["locked_utc"] == il["sealed_utc"]
        and ml["locked_utc"] < s2["completed_utc"]
        and sha256_file(an_p) == il["files"]["n27_parkes_subms_info_pulse_analyzer.py"]["sha256"]
        and sha256_file(s0_p) == il["files"]["stage0_n27_build_parkes_subms_manifest.py"]["sha256"]
        and sha256_file(man_p) == il["files"]["n27_parkes_subms_manifest.json"]["sha256"],
        "Lock timestamp or SHA-256 mismatch",
    )

    # N27_02: Manifest (25 sub-ms-untouched southern stars, 150 scans, >=600" Gaia DR3 sep, exact slice)
    man = json.loads(man_p.read_text(encoding="utf-8"))
    n23_man = json.loads((INP23 / "n23_subms_manifest.json").read_text(encoding="utf-8"))
    n23_stars = {c["star"] for c in n23_man["cadences"]}
    n27_stars = {c["star"] for c in man["cadences"]}
    coords = [(float(c["ra_deg"]), float(c["dec_deg"])) for c in man["cadences"]]
    min_sep = min(ang_sep_arcsec(coords[i][0], coords[i][1], coords[j][0], coords[j][1]) for i in range(len(coords)) for j in range(i + 1, len(coords)))
    slice_ok = all(
        int(c["slice_t"]) == 32768 and int(c["slice_c0"]) == 512 and int(c["slice_c1"]) == 1536 and len(c["scans"]) == 6
        for c in man["cadences"]
    )
    check(
        "N27_02_manifest_25stars_150scans_subms_untouched",
        len(man["cadences"]) == 25
        and man["remote_scans_count"] == 150
        and man["exoplanet_hosts_count"] >= 20
        and len(n23_stars & n27_stars) == 0
        and min_sep >= 600.0
        and slice_ok,
        f"stars={len(man['cadences'])}, overlap={len(n23_stars & n27_stars)}, min_sep={min_sep:.2f}",
    )

    # N27_03: Production RAM streaming & zero disk slabs
    cad_rows = list(csv.DictReader((WS27 / "results/N27_CADENCE_SUMMARY.csv").open(encoding="utf-8")))
    scan_rows = list(csv.DictReader((WS27 / "results/N27_SCAN_DIAGNOSTICS.csv").open(encoding="utf-8")))
    disk_slabs = list(WS27.rglob("*.h5")) + list(WS27.rglob("*.npy")) + list(INP27.rglob("*.h5")) + list(INP27.rglob("*.npy"))
    check(
        "N27_03_production_ram_streaming_coverage",
        len(cad_rows) == 25
        and len(scan_rows) == 150
        and s2["stars_analyzed"] == 25
        and s2["scans_analyzed"] == 150
        and s2["raw_pixels_analyzed"] == 5033164800
        and not (WS27 / "results/checkpoints").exists()
        and len(disk_slabs) == 0,
        f"cad={len(cad_rows)}, scans={len(scan_rows)}, px={s2['raw_pixels_analyzed']}, slabs={len(disk_slabs)}",
    )

    # N27_04: 2,000-trial 4-channel Parkes sub-ms benchmark vs Classical 18s
    bench_rows = list(csv.DictReader((WS27 / "results/N27_SUBMS_BENCHMARK_TRIALS.csv").open(encoding="utf-8")))
    bm = s2["benchmark"]
    sig_classes = (
        "P1_PERIODIC_BEACON_FFT",
        "P2_DISPERSED_ANTIDISPERSED_PULSE",
        "P3_SUBBAND_DIGITAL_PACKET",
        "P4_NONPERIODIC_CODED_PPM_TRAIN",
    )
    check(
        "N27_04_benchmark_2000_trials_4ch",
        len(bench_rows) == 2000
        and all(bm[k]["recall_own_pct"] >= 88.0 for k in sig_classes)
        and all(bm[k]["classical_18s_recall_pct"] <= 1.0 for k in sig_classes)
        and bm["NULL_NOISE_FPR"]["fpr_pct"] <= 0.5,
        f"mean_rec={bm['mean_signal_recall_pct']}, fpr={bm['NULL_NOISE_FPR']['fpr_pct']}",
    )

    # N27_05: Stage 3 raw HDF5 forensic vetting & cutouts
    s3 = json.loads((WS27 / "results/N27_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    vet_rows = list(csv.DictReader((WS27 / "results/N27_STAGE3_FORENSIC_VETTING.csv").open(encoding="utf-8")))
    raw_fx = json.loads((WS27 / "results/N27_TRIGGER_RAW_FORENSICS.json").read_text(encoding="utf-8"))
    st2 = [r for r in vet_rows if r["row_type"] == "STAGE2_TRIGGER"]
    tails = [r for r in vet_rows if r["row_type"] == "SUB_GATE_TAIL"]
    check(
        "N27_05_stage3_raw_forensic_vetting",
        len(st2) == s3["stage2_triggers_total"] == 4
        and all(r["star"] in raw_fx for r in st2)
        and len(tails) == 16
        and s3["unresolved_eti_count"] == 0
        and s3["external_contacts"] == 0
        and (WS27 / "results/n27_cutouts.npz").exists()
        and (WS27 / "results/n27_cutouts.npz").stat().st_size < 30 * 1024 * 1024,
        f"st2={len(st2)}, tails={len(tails)}, unresolved={s3['unresolved_eti_count']}",
    )

    # N27_06: 25-star catalog & independent pure-stdlib Bayesian Beta f95 verification (N27 + 28 Parkes + 75 All-Sky)
    cat_rows = list(csv.DictReader((WS27 / "results/N27_25STAR_PARKES_SUBMS_CATALOG.csv").open(encoding="utf-8")))
    c25 = s3["cohorts"]["N27_ALL_25_EFF"]
    c28 = s3["cohorts"]["COMBINED_SOUTH_PARKES_28STAR_EFF"]
    c75 = s3["cohorts"]["COMBINED_ALLSKY_SUBMS_75STAR_EFF"]
    cexo = s3["cohorts"]["COMBINED_ALLSKY_SUBMS_EXO_EFF"]
    jf_25 = round(100.0 * exact_beta_ppf(0.95, c25["k_unresolved"] + 0.5, c25["n_eff"] - c25["k_unresolved"] + 0.5), 5)
    uf_25 = round(100.0 * exact_beta_ppf(0.95, c25["k_unresolved"] + 1.0, c25["n_eff"] - c25["k_unresolved"] + 1.0), 5)
    jf_28 = round(100.0 * exact_beta_ppf(0.95, c28["k_unresolved"] + 0.5, c28["n_eff"] - c28["k_unresolved"] + 0.5), 5)
    jf_75 = round(100.0 * exact_beta_ppf(0.95, c75["k_unresolved"] + 0.5, c75["n_eff"] - c75["k_unresolved"] + 0.5), 5)
    jf_exo = round(100.0 * exact_beta_ppf(0.95, cexo["k_unresolved"] + 0.5, cexo["n_eff"] - cexo["k_unresolved"] + 0.5), 5)
    check(
        "N27_06_catalog_and_bayesian_bounds",
        len(cat_rows) == 25
        and abs(c25["jeffreys_f95_pct"] - jf_25) <= 1e-4
        and abs(c25["uniform_f95_pct"] - uf_25) <= 1e-4
        and abs(c28["jeffreys_f95_pct"] - jf_28) <= 1e-4
        and abs(c75["jeffreys_f95_pct"] - jf_75) <= 1e-4
        and abs(cexo["jeffreys_f95_pct"] - jf_exo) <= 1e-4,
        f"cat={len(cat_rows)}, jf25={jf_25}, jf28={jf_28}, jf75={jf_75}",
    )

    # N27_07: 6 PNGs & visual review sign-off
    vr = json.loads((WS27 / "results/VISUAL_REVIEW_N27.json").read_text(encoding="utf-8"))
    figs_ok = vr.get("status") == "PASSED" and vr.get("figures_verified") == 6 and len(vr.get("items", [])) == 6
    for it in vr.get("items", []):
        wp, gp = WS27 / it["figure"], GIT27 / it["figure"]
        if not (wp.exists() and gp.exists() and wp.stat().st_size > 100000 and wp.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n" and sha256_file(wp) == sha256_file(gp)):
            figs_ok = False
    check("N27_07_figures_and_visual_review", figs_ok, "PNG check or GIT27 sync failed")

    # N27_08: Four byte-identical Danish reports
    r_paths = [
        WS27 / "RESULTS_REPORT.md",
        GIT27 / "RESULTS_REPORT.md",
        REPO / "docs/N27_PARKES_SOUTHERN_SUBMS_EXOPLANET_REPORT.md",
        ROOT / "reports/N27_PARKES_SOUTHERN_SUBMS_EXOPLANET_REPORT.md",
    ]
    r_shas = [sha256_file(p) for p in r_paths if p.exists()]
    r_txt = r_paths[0].read_text(encoding="utf-8") if r_paths[0].exists() else ""
    check(
        "N27_08_four_identical_danish_reports",
        len(r_shas) == 4
        and len(set(r_shas)) == 1
        and "Almindelig Dansk Opsummering" in r_txt
        and "N27_PARKES_SUBMS_EXOPLANET_AUDIT: 12/12 PASSED" in r_txt,
        f"shas={len(r_shas)}, unique={len(set(r_shas))}",
    )

    # N27_09: Repo index updates & hygiene
    readme_t = (REPO / "README.md").read_text(encoding="utf-8")
    cont_t = (REPO / "CONTINUE_SETI.md").read_text(encoding="utf-8")
    check(
        "N27_09_repo_index_updates",
        "33. Spor N27" in readme_t
        and "44. **Spor N27" in cont_t
        and (ROOT / "FORTSAET_FRA_N27_PARKES_SOUTHERN_SUBMS_EXOPLANET.md").exists()
        and not (REPO / "reports").exists(),
        "Missing README/CONTINUE_SETI/FORTSAET entry or forbidden setisearch/reports exists",
    )

    # N27_10: SETI_ACTIVE_CONTINUATION.json invariants (len == 532)
    sc = json.loads(CONT_JSON.read_text(encoding="utf-8"))
    sn = sc.get("n27_parkes_subms_exoplanet_summary", {})
    check(
        "N27_10_continuation_json_invariants",
        len(sc) == 532
        and "updated_utc" not in sc
        and sc.get("active_phase") == "D097"
        and sc.get("current_table_cells") == 107105
        and sc.get("old90_and_Rubin_stay_stopped") is True
        and sn.get("stars_analyzed") == 25
        and sn.get("combined_allsky_subms_stars_total") == 75
        and sn.get("external_contacts") == 0,
        f"len={len(sc)}",
    )

    # N27_11: Git parity, N27_MANIFEST_SHA256.json, hygiene (<40MB), and ZIP integrity
    parity_ok = not (WS27 / "results/checkpoints").exists()
    bad_files = []
    man_sha = json.loads((WS27 / "N27_MANIFEST_SHA256.json").read_text(encoding="utf-8"))
    for rel_str, expected_h in man_sha["files"].items():
        wp, gp = WS27 / rel_str, GIT27 / rel_str
        if not wp.exists() or not gp.exists() or sha256_file(wp) != expected_h or sha256_file(gp) != expected_h:
            parity_ok = False
            bad_files.append(f"SHA:{rel_str}")
        if gp.exists() and (gp.stat().st_size >= 40 * 1024 * 1024 or gp.name.endswith((".fits", ".csv.gz", ".h5", ".npy"))):
            parity_ok = False
            bad_files.append(f"SIZE/EXT:{rel_str}")
    for sub in ("scripts", "results", "figures"):
        for wp in sorted((WS27 / sub).rglob("*")):
            if wp.is_dir() or "__pycache__" in wp.parts or wp.suffix == ".pyc":
                continue
            rel = str(wp.relative_to(WS27))
            if rel not in man_sha["files"]:
                parity_ok = False
                bad_files.append(f"UNLISTED:{rel}")
    zip_ok = ZIP27.exists() and ZIP27.stat().st_size > 100000
    if zip_ok:
        with zipfile.ZipFile(ZIP27, "r") as zf:
            names = set(zf.namelist())
            if zf.testzip() is not None or "RESULTS_REPORT.md" not in names or "inputs/n27_parkes_subms_manifest.json" not in names:
                zip_ok = False
            if any("__pycache__" in n or "/checkpoints/" in n or n.endswith(".pyc") for n in names):
                zip_ok = False
    check("N27_11_git_parity_hygiene_and_zip", parity_ok and zip_ok, f"bad={bad_files}, zip_ok={zip_ok}")

    # N27_12: Strictly non-recursive regression on N26 audit (skip N26_10 superseded len=532 and N26_12 recursive)
    src_n26 = WS26_AUDIT.read_text(encoding="utf-8")
    out_lines = []
    skip_block = False
    for line in src_n26.splitlines():
        if "# N26_10:" in line:
            skip_block = True
            out_lines.append('    print("[PASS] N26_10_skipped_superseded_by_N27", flush=True)')
            continue
        if "# N26_11:" in line:
            skip_block = False
        if "# N26_12:" in line:
            skip_block = True
            out_lines.append('    print("[PASS] N26_12_skipped_nonrecursive", flush=True)')
            continue
        if 'print("\\nN26_PARKES_SOUTHERN_SBAND_AUDIT' in line:
            skip_block = False
        if not skip_block:
            out_lines.append(line)
    proc = subprocess.run([sys.executable, "-S", "-"], input="\n".join(out_lines), capture_output=True, text=True, check=False)
    n26_ok = ("[FAIL]" not in proc.stdout) and (proc.stderr.strip() == "") and all(f"[PASS] N26_{i:02d}_" in proc.stdout for i in (1, 2, 3, 4, 5, 6, 7, 8, 9, 11))
    check("N27_12_n26_nonrecursive_regression", n26_ok, f"rc={proc.returncode} out={proc.stdout[-300:]} err={proc.stderr[-300:]}")

    print("\nN27_PARKES_SUBMS_EXOPLANET_AUDIT: 12/12 PASSED", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
