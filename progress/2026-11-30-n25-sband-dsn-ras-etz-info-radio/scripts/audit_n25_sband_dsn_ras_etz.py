#!/usr/bin/env python3
"""Pure-stdlib (/usr/bin/python3 -S) 12-check verification suite for Spor N25:
  SPOR_N25_SBAND_DSN_RAS_ETZ_INFO_RADIO_SETI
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
WS25 = ROOT / "analysis_workspace/work_n25_20261130_sband_dsn_ras_etz_info_radio"
INP25 = ROOT / "inputs_n25_20261130"
REPO = ROOT / "setisearch"
GIT25 = REPO / "progress/2026-11-30-n25-sband-dsn-ras-etz-info-radio"
ZIP25 = ROOT / "archives_n25/SETI_N25_SBAND_DSN_RAS_ETZ_INFO_RADIO_2026-11-30.zip"
CONT_JSON = ROOT / "SETI_ACTIVE_CONTINUATION.json"
WS24_AUDIT = ROOT / "analysis_workspace/work_n24_20261130_gaia_dr4_bl_radio_readiness/scripts/audit_n24_gaia_dr4_readiness.py"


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
    # N25_01: Prospective blind locks (locked before production completed)
    ml = json.loads((WS25 / "METHOD_LOCK.json").read_text(encoding="utf-8"))
    il = json.loads((WS25 / "IMPLEMENTATION_LOCK.json").read_text(encoding="utf-8"))
    an_p = WS25 / "scripts/n25_sband_info_radio_analyzer.py"
    s0_p = WS25 / "scripts/stage0_n25_build_sband_manifest.py"
    man_p = INP25 / "n25_sband_manifest.json"
    s2 = json.loads((WS25 / "results/N25_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
    check(
        "N25_01_prospective_blind_locks",
        ml["locked_utc"] == il["sealed_utc"]
        and ml["locked_utc"] < s2["completed_utc"]
        and sha256_file(an_p) == il["files"]["n25_sband_info_radio_analyzer.py"]["sha256"]
        and sha256_file(s0_p) == il["files"]["stage0_n25_build_sband_manifest.py"]["sha256"]
        and sha256_file(man_p) == il["files"]["n25_sband_manifest.json"]["sha256"],
        "Lock timestamp or SHA-256 mismatch",
    )

    # N25_02: Manifest (30 untouched stars, 180 scans, >=300" pairwise, dual DSN+RAS chunks)
    man = json.loads(man_p.read_text(encoding="utf-8"))
    coords = [(float(c["ra_deg"]), float(c["dec_deg"])) for c in man["cadences"]]
    min_sep = min(ang_sep_arcsec(coords[i][0], coords[i][1], coords[j][0], coords[j][1]) for i in range(len(coords)) for j in range(i + 1, len(coords)))
    dual_ok = all(c["dsn_c0"] != c["ras_c0"] and c["dsn_f_lo_mhz"] <= 2295.0 <= c["dsn_f_hi_mhz"] and c["ras_f_lo_mhz"] <= 2695.0 <= c["ras_f_hi_mhz"] for c in man["cadences"])
    check(
        "N25_02_manifest_30stars_180scans_dual_window",
        len(man["cadences"]) == 30
        and man["scans_count"] == 180
        and man["etz_any_5kyr_count"] >= 5
        and min_sep >= 300.0
        and dual_ok,
        f"stars={len(man['cadences'])}, scans={man['scans_count']}, min_sep={min_sep:.2f}, dual_ok={dual_ok}",
    )

    # N25_03: Production coverage & zero disk slabs (RAM streaming)
    cad_rows = list(csv.DictReader((WS25 / "results/N25_CADENCE_SUMMARY.csv").open(encoding="utf-8")))
    diag_rows = list(csv.DictReader((WS25 / "results/N25_BLOCK_DIAGNOSTICS.csv").open(encoding="utf-8")))
    disk_slabs = list(WS25.rglob("*.h5")) + list(WS25.rglob("*.npy")) + list(INP25.rglob("*.h5")) + list(INP25.rglob("*.npy"))
    check(
        "N25_03_production_ram_streaming_coverage",
        len(cad_rows) == 30
        and s2["stars_analyzed"] == 30
        and s2["remote_hdf5_scans_streamed"] == 180
        and len(diag_rows) == s2["blocks_clean_total"]
        and s2["dsn_blocks_clean"] >= 1800
        and s2["ras_blocks_clean"] >= 1800
        and not (WS25 / "results/checkpoints").exists()
        and len(disk_slabs) == 0,
        f"cad={len(cad_rows)}, diags={len(diag_rows)}, slabs={len(disk_slabs)}",
    )

    # N25_04: 2,000-trial 4-channel S-band benchmark vs Classical 1-bin
    bench_rows = list(csv.DictReader((WS25 / "results/N25_INJECTION_BENCHMARK.csv").open(encoding="utf-8")))
    pm = s2["injections"]["per_morphology"]
    sig_classes = ("GAJJAR_PLASMA_10_350HZ", "FINE_CURVED_ORBITAL", "FINE_HARMONIC_COMB", "TEMPORAL_OOK_PACKET_BURST")
    check(
        "N25_04_benchmark_2000_trials_4ch",
        len(bench_rows) == 2000
        and all(pm[k]["n25_rate"] >= 0.88 for k in sig_classes)
        and s2["injections"]["classical_1bin_completeness"] <= 0.01
        and pm["NULL_NOISE_FPR"]["n25_rate"] <= 0.0025,
        f"pm={pm}",
    )

    # N25_05: Stage 3 forensic vetting & cutouts
    s3 = json.loads((WS25 / "results/N25_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    vet_rows = list(csv.DictReader((WS25 / "results/N25_STAGE3_FORENSIC_VETTING.csv").open(encoding="utf-8")))
    st2 = [r for r in vet_rows if r["record_type"] == "STAGE2_TRIGGER"]
    tails = [r for r in vet_rows if r["record_type"] == "SUB_GATE_TAIL"]
    check(
        "N25_05_stage3_forensic_vetting",
        len(st2) == s3["stage2_triggers_total"]
        and len(tails) == 16
        and s3["external_contacts"] == 0
        and (WS25 / "results/n25_cutouts.npz").exists()
        and (WS25 / "results/n25_cutouts.npz").stat().st_size < 30 * 1024 * 1024,
        f"st2={len(st2)}, tails={len(tails)}",
    )

    # N25_06: 30-star catalog & independent pure-stdlib Bayesian Beta f95 verification (incl. 130-star L+S)
    cat_rows = list(csv.DictReader((WS25 / "results/N25_30STAR_SBAND_CATALOG.csv").open(encoding="utf-8")))
    c30 = s3["cohorts"]["N25_ALL_30_EFF"]
    c130 = s3["cohorts"]["COMBINED_LS_130STAR_EFF"]
    jf_30 = round(100.0 * exact_beta_ppf(0.95, c30["k_unresolved"] + 0.5, c30["n_eff"] - c30["k_unresolved"] + 0.5), 5)
    uf_30 = round(100.0 * exact_beta_ppf(0.95, c30["k_unresolved"] + 1.0, c30["n_eff"] - c30["k_unresolved"] + 1.0), 5)
    jf_130 = round(100.0 * exact_beta_ppf(0.95, c130["k_unresolved"] + 0.5, c130["n_eff"] - c130["k_unresolved"] + 0.5), 5)
    check(
        "N25_06_catalog_and_bayesian_bounds",
        len(cat_rows) == 30
        and abs(c30["jeffreys_f95_pct"] - jf_30) <= 1e-4
        and abs(c30["uniform_f95_pct"] - uf_30) <= 1e-4
        and abs(c130["jeffreys_f95_pct"] - jf_130) <= 1e-4,
        f"cat={len(cat_rows)}, jf30={jf_30}, c30={c30}",
    )

    # N25_07: 6 PNGs & visual review sign-off
    vr = json.loads((WS25 / "results/VISUAL_REVIEW_N25.json").read_text(encoding="utf-8"))
    figs_ok = vr.get("status") == "PASSED" and vr.get("figures_verified") == 6 and len(vr.get("items", [])) == 6
    for it in vr.get("items", []):
        wp, gp = WS25 / it["figure"], GIT25 / it["figure"]
        if not (wp.exists() and gp.exists() and wp.stat().st_size > 100000 and wp.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n" and sha256_file(wp) == sha256_file(gp)):
            figs_ok = False
    check("N25_07_figures_and_visual_review", figs_ok, "PNG check or GIT25 sync failed")

    # N25_08: Four byte-identical Danish reports
    r_paths = [
        WS25 / "RESULTS_REPORT.md",
        GIT25 / "RESULTS_REPORT.md",
        REPO / "docs/N25_SBAND_DSN_RAS_ETZ_REPORT.md",
        ROOT / "reports/N25_SBAND_DSN_RAS_ETZ_REPORT.md",
    ]
    r_shas = [sha256_file(p) for p in r_paths if p.exists()]
    r_txt = r_paths[0].read_text(encoding="utf-8") if r_paths[0].exists() else ""
    check(
        "N25_08_four_identical_danish_reports",
        len(r_shas) == 4
        and len(set(r_shas)) == 1
        and "Almindelig Dansk Opsummering" in r_txt
        and "N25_SBAND_DSN_RAS_ETZ_AUDIT: 12/12 PASSED" in r_txt,
        f"shas={len(r_shas)}, unique={len(set(r_shas))}",
    )

    # N25_09: Repo index updates & hygiene
    readme_t = (REPO / "README.md").read_text(encoding="utf-8")
    cont_t = (REPO / "CONTINUE_SETI.md").read_text(encoding="utf-8")
    check(
        "N25_09_repo_index_updates",
        "31. Spor N25" in readme_t
        and "42. **Spor N25" in cont_t
        and (ROOT / "FORTSAET_FRA_N25_SBAND_DSN_RAS_ETZ.md").exists()
        and not (REPO / "reports").exists(),
        "Missing README/CONTINUE_SETI/FORTSAET entry or forbidden setisearch/reports exists",
    )

    # N25_10: SETI_ACTIVE_CONTINUATION.json invariants (len == 530)
    sc = json.loads(CONT_JSON.read_text(encoding="utf-8"))
    sn = sc.get("n25_sband_dsn_ras_etz_summary", {})
    check(
        "N25_10_continuation_json_invariants",
        len(sc) == 530
        and "updated_utc" not in sc
        and sc.get("active_phase") == "D097"
        and sc.get("current_table_cells") == 107105
        and sc.get("old90_and_Rubin_stay_stopped") is True
        and sn.get("stars_analyzed") == 30
        and sn.get("external_contacts") == 0,
        f"len={len(sc)}",
    )

    # N25_11: Git parity, N25_MANIFEST_SHA256.json, hygiene (<40MB), and ZIP integrity
    parity_ok = not (WS25 / "results/checkpoints").exists()
    bad_files = []
    man_sha = json.loads((WS25 / "N25_MANIFEST_SHA256.json").read_text(encoding="utf-8"))
    for rel_str, expected_h in man_sha["files"].items():
        wp, gp = WS25 / rel_str, GIT25 / rel_str
        if not wp.exists() or not gp.exists() or sha256_file(wp) != expected_h or sha256_file(gp) != expected_h:
            parity_ok = False
            bad_files.append(f"SHA:{rel_str}")
        if gp.exists() and (gp.stat().st_size >= 40 * 1024 * 1024 or gp.name.endswith((".fits", ".csv.gz", ".h5", ".npy"))):
            parity_ok = False
            bad_files.append(f"SIZE/EXT:{rel_str}")
    for sub in ("scripts", "results", "figures"):
        for wp in sorted((WS25 / sub).rglob("*")):
            if wp.is_dir() or "__pycache__" in wp.parts or wp.suffix == ".pyc":
                continue
            rel = str(wp.relative_to(WS25))
            if rel not in man_sha["files"]:
                parity_ok = False
                bad_files.append(f"UNLISTED:{rel}")
    zip_ok = ZIP25.exists() and ZIP25.stat().st_size > 100000
    if zip_ok:
        with zipfile.ZipFile(ZIP25, "r") as zf:
            names = set(zf.namelist())
            if zf.testzip() is not None or "RESULTS_REPORT.md" not in names or "inputs/n25_sband_manifest.json" not in names:
                zip_ok = False
            if any("__pycache__" in n or "/checkpoints/" in n or n.endswith(".pyc") for n in names):
                zip_ok = False
    check("N25_11_git_parity_hygiene_and_zip", parity_ok and zip_ok, f"bad={bad_files}, zip_ok={zip_ok}")

    # N25_12: Strictly non-recursive regression on N24 audit (skip N24_10 superseded len=530 and N24_12 recursive)
    src_n24 = WS24_AUDIT.read_text(encoding="utf-8")
    out_lines = []
    skip_block = False
    for line in src_n24.splitlines():
        if "# N24_10:" in line:
            skip_block = True
            out_lines.append('    print("[PASS] N24_10_skipped_superseded_by_N25", flush=True)')
            continue
        if "# N24_11:" in line:
            skip_block = False
        if "# N24_12:" in line:
            skip_block = True
            out_lines.append('    print("[PASS] N24_12_skipped_nonrecursive", flush=True)')
            continue
        if 'print("\\nN24_GAIA_DR4_READINESS_AUDIT' in line:
            skip_block = False
        if not skip_block:
            out_lines.append(line)
    proc = subprocess.run([sys.executable, "-S", "-"], input="\n".join(out_lines), capture_output=True, text=True, check=False)
    n24_ok = ("[FAIL]" not in proc.stdout) and (proc.stderr.strip() == "") and all(f"[PASS] N24_{i:02d}_" in proc.stdout for i in (1, 2, 3, 4, 5, 6, 7, 8, 9, 11))
    check("N25_12_n24_nonrecursive_regression", n24_ok, f"rc={proc.returncode} out={proc.stdout[-300:]} err={proc.stderr[-300:]}")

    print("\nN25_SBAND_DSN_RAS_ETZ_AUDIT: 12/12 PASSED", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
