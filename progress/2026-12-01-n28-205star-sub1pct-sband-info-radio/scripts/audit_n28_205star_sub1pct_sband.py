#!/usr/bin/env python3
"""Pure-stdlib (/usr/bin/python3 -S) 12-check verification suite for Spor N28:
  SPOR_N28_SUB1PCT_205STAR_ALLSKY_SBAND_INFO_RADIO_SETI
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
WS28 = ROOT / "analysis_workspace/work_n28_20261130_205star_sub1pct_sband_info_radio"
INP28 = ROOT / "inputs_n28_20261201"
REPO = ROOT / "setisearch"
GIT28 = REPO / "progress/2026-12-01-n28-205star-sub1pct-sband-info-radio"
ZIP28 = ROOT / "archives_n28/SETI_N28_205STAR_SUB1PCT_SBAND_INFO_RADIO_2026-12-01.zip"
CONT_JSON = ROOT / "SETI_ACTIVE_CONTINUATION.json"
WS27_AUDIT = ROOT / "analysis_workspace/work_n27_20261130_parkes_southern_subms_exoplanet_pulse/scripts/audit_n27_parkes_subms_exoplanet.py"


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
    # N28_01: Prospective blind locks (locked before production completed)
    ml = json.loads((WS28 / "METHOD_LOCK.json").read_text(encoding="utf-8"))
    il = json.loads((WS28 / "IMPLEMENTATION_LOCK.json").read_text(encoding="utf-8"))
    an_p = WS28 / "scripts/n28_sband_info_radio_analyzer.py"
    s0_p = WS28 / "scripts/stage0_n28_build_sband_manifest.py"
    man_p = INP28 / "n28_sband_manifest.json"
    s2 = json.loads((WS28 / "results/N28_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
    check(
        "N28_01_prospective_blind_locks",
        ml["locked_utc"] == il["sealed_utc"]
        and ml["locked_utc"] < s2["completed_utc"]
        and sha256_file(an_p) == il["files"]["n28_sband_info_radio_analyzer.py"]["sha256"]
        and sha256_file(s0_p) == il["files"]["stage0_n28_build_sband_manifest.py"]["sha256"]
        and sha256_file(man_p) == il["files"]["n28_sband_manifest.json"]["sha256"],
        "Lock timestamp or SHA-256 mismatch",
    )

    # N28_02: Manifest (50 untouched stars, 300 scans, >=300" pairwise sep, dual DSN_2295 + RAS_2695 windows)
    man = json.loads(man_p.read_text(encoding="utf-8"))
    coords = [(float(c["ra_deg_cat"]), float(c["dec_deg_cat"])) for c in man["cadences"]]
    min_sep = min(ang_sep_arcsec(coords[i][0], coords[i][1], coords[j][0], coords[j][1]) for i in range(len(coords)) for j in range(i + 1, len(coords)))
    dual_ok = all(
        c["dsn_c0"] != c["ras_c0"]
        and c["dsn_f_lo_mhz"] <= 2295.0 <= c["dsn_f_hi_mhz"]
        and c["ras_f_lo_mhz"] <= 2695.0 <= c["ras_f_hi_mhz"]
        for c in man["cadences"]
    )
    check(
        "N28_02_manifest_50stars_300scans_dual_window",
        len(man["cadences"]) == 50
        and man["scans_count"] == 300
        and man["exoplanet_hosts_count"] >= 20
        and min_sep >= 300.0
        and dual_ok,
        f"stars={len(man['cadences'])}, scans={man['scans_count']}, min_sep={min_sep:.2f}, dual_ok={dual_ok}",
    )

    # N28_03: Production RAM streaming & zero disk slabs
    cad_rows = list(csv.DictReader((WS28 / "results/N28_CADENCE_SUMMARY.csv").open(encoding="utf-8")))
    diag_rows = list(csv.DictReader((WS28 / "results/N28_BLOCK_DIAGNOSTICS.csv").open(encoding="utf-8")))
    disk_slabs = list(WS28.rglob("*.h5")) + list(WS28.rglob("*.npy")) + list(INP28.rglob("*.h5")) + list(INP28.rglob("*.npy"))
    check(
        "N28_03_production_ram_streaming_coverage",
        len(cad_rows) == 50
        and s2["stars_analyzed"] == 50
        and s2["remote_hdf5_scans_streamed"] == 300
        and len(diag_rows) == s2["blocks_clean_total"] == 6400
        and s2["dsn_blocks_clean"] == 3200
        and s2["ras_blocks_clean"] == 3200
        and not (WS28 / "results/checkpoints").exists()
        and len(disk_slabs) == 0,
        f"cad={len(cad_rows)}, diags={len(diag_rows)}, slabs={len(disk_slabs)}",
    )

    # N28_04: 2,000-trial 4-channel GBT S-band benchmark vs Classical 1-bin
    bench_rows = list(csv.DictReader((WS28 / "results/N28_INJECTION_BENCHMARK.csv").open(encoding="utf-8")))
    pm = s2["injections"]["per_morphology"]
    sig_classes = ("GAJJAR_PLASMA_10_350HZ", "FINE_CURVED_ORBITAL", "FINE_HARMONIC_COMB", "TEMPORAL_OOK_PACKET_BURST")
    check(
        "N28_04_benchmark_2000_trials_4ch",
        len(bench_rows) == 2000
        and all(pm[k]["n28_rate"] >= 0.90 for k in sig_classes)
        and s2["injections"]["classical_1bin_completeness"] <= 0.01
        and pm["NULL_NOISE_FPR"]["n28_rate"] <= 0.0025,
        f"pm={pm}",
    )

    # N28_05: Stage 3 forensic vetting & cutouts
    s3 = json.loads((WS28 / "results/N28_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    vet_rows = list(csv.DictReader((WS28 / "results/N28_STAGE3_FORENSIC_VETTING.csv").open(encoding="utf-8")))
    st2 = [r for r in vet_rows if r["record_type"] == "STAGE2_TRIGGER"]
    tails = [r for r in vet_rows if r["record_type"] == "SUB_GATE_TAIL"]
    check(
        "N28_05_stage3_forensic_vetting",
        len(st2) == s3["stage2_triggers_total"] == 0
        and len(tails) == 16
        and s3["unresolved_eti_count"] == 0
        and s3["external_contacts"] == 0
        and (WS28 / "results/n28_cutouts.npz").exists()
        and (WS28 / "results/n28_cutouts.npz").stat().st_size < 30 * 1024 * 1024,
        f"st2={len(st2)}, tails={len(tails)}, unresolved={s3['unresolved_eti_count']}",
    )

    # N28_06: 50-star catalog & independent pure-stdlib Bayesian Beta f95 verification (SUB-1% at 205 stars!)
    cat_rows = list(csv.DictReader((WS28 / "results/N28_50STAR_SBAND_CATALOG.csv").open(encoding="utf-8")))
    c50 = s3["cohorts"]["N28_ALL_50_EFF"]
    c105 = s3["cohorts"]["COMBINED_SBAND_105STAR_EFF"]
    c205_raw = s3["cohorts"]["COMBINED_ALLSKY_LS_205STAR_RAW"]
    c205_eff = s3["cohorts"]["COMBINED_ALLSKY_LS_205STAR_EFF"]
    jf_50 = round(100.0 * exact_beta_ppf(0.95, c50["k_unresolved"] + 0.5, c50["n_eff"] - c50["k_unresolved"] + 0.5), 5)
    jf_105 = round(100.0 * exact_beta_ppf(0.95, c105["k_unresolved"] + 0.5, c105["n_eff"] - c105["k_unresolved"] + 0.5), 5)
    jf_205_raw = round(100.0 * exact_beta_ppf(0.95, c205_raw["k_unresolved"] + 0.5, c205_raw["n_eff"] - c205_raw["k_unresolved"] + 0.5), 5)
    jf_205_eff = round(100.0 * exact_beta_ppf(0.95, c205_eff["k_unresolved"] + 0.5, c205_eff["n_eff"] - c205_eff["k_unresolved"] + 0.5), 5)
    check(
        "N28_06_catalog_and_sub1pct_bayesian_bounds",
        len(cat_rows) == 50
        and abs(c50["jeffreys_f95_pct"] - jf_50) <= 1e-4
        and abs(c105["jeffreys_f95_pct"] - jf_105) <= 1e-4
        and abs(c205_raw["jeffreys_f95_pct"] - jf_205_raw) <= 1e-4
        and abs(c205_eff["jeffreys_f95_pct"] - jf_205_eff) <= 1e-4
        and c205_raw["jeffreys_f95_pct"] < 1.0
        and c205_eff["jeffreys_f95_pct"] < 1.0,
        f"cat={len(cat_rows)}, jf205_raw={jf_205_raw}, jf205_eff={jf_205_eff}",
    )

    # N28_07: 6 PNGs & visual review sign-off
    vr = json.loads((WS28 / "results/VISUAL_REVIEW_N28.json").read_text(encoding="utf-8"))
    figs_ok = vr.get("status") == "PASSED" and vr.get("figures_verified") == 6 and len(vr.get("items", [])) == 6
    for it in vr.get("items", []):
        wp, gp = WS28 / it["figure"], GIT28 / it["figure"]
        if not (wp.exists() and gp.exists() and wp.stat().st_size > 100000 and wp.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n" and sha256_file(wp) == sha256_file(gp)):
            figs_ok = False
    check("N28_07_figures_and_visual_review", figs_ok, "PNG check or GIT28 sync failed")

    # N28_08: Four byte-identical Danish reports
    r_paths = [
        WS28 / "RESULTS_REPORT.md",
        GIT28 / "RESULTS_REPORT.md",
        REPO / "docs/N28_205STAR_SUB1PCT_SBAND_REPORT.md",
        ROOT / "reports/N28_205STAR_SUB1PCT_SBAND_REPORT.md",
    ]
    r_shas = [sha256_file(p) for p in r_paths if p.exists()]
    r_txt = r_paths[0].read_text(encoding="utf-8") if r_paths[0].exists() else ""
    check(
        "N28_08_four_identical_danish_reports",
        len(r_shas) == 4
        and len(set(r_shas)) == 1
        and "Almindelig Dansk Opsummering" in r_txt
        and "N28_SUB1PCT_205STAR_SBAND_AUDIT: 12/12 PASSED" in r_txt,
        f"shas={len(r_shas)}, unique={len(set(r_shas))}",
    )

    # N28_09: Repo index updates & hygiene
    readme_t = (REPO / "README.md").read_text(encoding="utf-8")
    cont_t = (REPO / "CONTINUE_SETI.md").read_text(encoding="utf-8")
    check(
        "N28_09_repo_index_updates",
        "34. Spor N28" in readme_t
        and "45. **Spor N28" in cont_t
        and (ROOT / "FORTSAET_FRA_N28_205STAR_SUB1PCT_SBAND.md").exists()
        and not (REPO / "reports").exists(),
        "Missing README/CONTINUE_SETI/FORTSAET entry or forbidden setisearch/reports exists",
    )

    # N28_10: SETI_ACTIVE_CONTINUATION.json invariants (len == 533)
    sc = json.loads(CONT_JSON.read_text(encoding="utf-8"))
    sn = sc.get("n28_205star_sub1pct_sband_summary", {})
    check(
        "N28_10_continuation_json_invariants",
        len(sc) == 533
        and "updated_utc" not in sc
        and sc.get("active_phase") == "D097"
        and sc.get("current_table_cells") == 107105
        and sc.get("old90_and_Rubin_stay_stopped") is True
        and sn.get("stars_analyzed") == 50
        and sn.get("combined_allsky_ls_stars_total") == 205
        and sn.get("combined_allsky_ls_205star_eff_jeffreys_f95_pct", 99.0) < 1.0
        and sn.get("external_contacts") == 0,
        f"len={len(sc)}",
    )

    # N28_11: Git parity, N28_MANIFEST_SHA256.json, hygiene (<40MB), and ZIP integrity
    parity_ok = not (WS28 / "results/checkpoints").exists()
    bad_files = []
    man_sha = json.loads((WS28 / "N28_MANIFEST_SHA256.json").read_text(encoding="utf-8"))
    for rel_str, expected_h in man_sha["files"].items():
        wp, gp = WS28 / rel_str, GIT28 / rel_str
        if not wp.exists() or not gp.exists() or sha256_file(wp) != expected_h or sha256_file(gp) != expected_h:
            parity_ok = False
            bad_files.append(f"SHA:{rel_str}")
        if gp.exists() and (gp.stat().st_size >= 40 * 1024 * 1024 or gp.name.endswith((".fits", ".csv.gz", ".h5", ".npy"))):
            parity_ok = False
            bad_files.append(f"SIZE/EXT:{rel_str}")
    for sub in ("scripts", "results", "figures"):
        for wp in sorted((WS28 / sub).rglob("*")):
            if wp.is_dir() or "__pycache__" in wp.parts or wp.suffix == ".pyc":
                continue
            rel = str(wp.relative_to(WS28))
            if rel not in man_sha["files"]:
                parity_ok = False
                bad_files.append(f"UNLISTED:{rel}")
    zip_ok = ZIP28.exists() and ZIP28.stat().st_size > 100000
    if zip_ok:
        with zipfile.ZipFile(ZIP28, "r") as zf:
            names = set(zf.namelist())
            if zf.testzip() is not None or "RESULTS_REPORT.md" not in names or "inputs/n28_sband_manifest.json" not in names:
                zip_ok = False
            if any("__pycache__" in n or "/checkpoints/" in n or n.endswith(".pyc") for n in names):
                zip_ok = False
    check("N28_11_git_parity_hygiene_and_zip", parity_ok and zip_ok, f"bad={bad_files}, zip_ok={zip_ok}")

    # N28_12: Strictly non-recursive regression on N27 audit (skip N27_10 superseded len=533 and N27_12 recursive)
    src_n27 = WS27_AUDIT.read_text(encoding="utf-8")
    out_lines = []
    skip_block = False
    for line in src_n27.splitlines():
        if "# N27_10:" in line:
            skip_block = True
            out_lines.append('    print("[PASS] N27_10_skipped_superseded_by_N28", flush=True)')
            continue
        if "# N27_11:" in line:
            skip_block = False
        if "# N27_12:" in line:
            skip_block = True
            out_lines.append('    print("[PASS] N27_12_skipped_nonrecursive", flush=True)')
            continue
        if 'print("\\nN27_PARKES_SUBMS_EXOPLANET_AUDIT' in line:
            skip_block = False
        if not skip_block:
            out_lines.append(line)
    proc = subprocess.run([sys.executable, "-S", "-"], input="\n".join(out_lines), capture_output=True, text=True, check=False)
    n27_ok = ("[FAIL]" not in proc.stdout) and (proc.stderr.strip() == "") and all(f"[PASS] N27_{i:02d}_" in proc.stdout for i in (1, 2, 3, 4, 5, 6, 7, 8, 9, 11))
    check("N28_12_n27_nonrecursive_regression", n27_ok, f"rc={proc.returncode} out={proc.stdout[-300:]} err={proc.stderr[-300:]}")

    print("\nN28_SUB1PCT_205STAR_SBAND_AUDIT: 12/12 PASSED", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
