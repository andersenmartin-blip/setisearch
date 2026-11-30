#!/usr/bin/env python3
"""
Pure-stdlib (/usr/bin/python3 -S) 12-check verification suite for Spor N23:
  SPOR_N23_SUBMS_WIDEBAND_INFO_PULSE_BEACON_SETI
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
WS23 = ROOT / "analysis_workspace/work_n23_20261130_subms_wideband_info_pulse_seti"
INP23 = ROOT / "inputs_n23_20261130"
REPO = ROOT / "setisearch"
GIT23 = REPO / "progress/2026-11-30-n23-subms-wideband-info-pulse-seti"
ZIP23 = ROOT / "archives_n23/SETI_N23_SUBMS_WIDEBAND_INFO_PULSE_SETI_2026-11-30.zip"
CONT_JSON = ROOT / "SETI_ACTIVE_CONTINUATION.json"
WS22_AUDIT = ROOT / "analysis_workspace/work_n22_20261129_100star_waterhole_info_radio/scripts/audit_n22_100star_waterhole_radio.py"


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
    ca = max(-1.0, min(1.0, math.sin(d1) * math.sin(d2) + math.cos(d1) * math.cos(d2) * math.cos(r1 - r2)))
    return math.degrees(math.acos(ca)) * 3600.0


def main() -> int:
    # N23_01: Prospective blind locks & sealed analyzer SHA-256
    ml = json.loads((WS23 / "METHOD_LOCK.json").read_text(encoding="utf-8"))
    il = json.loads((WS23 / "IMPLEMENTATION_LOCK.json").read_text(encoding="utf-8"))
    an_p = WS23 / "scripts/n23_subms_info_pulse_analyzer.py"
    man_p = INP23 / "n23_subms_manifest.json"
    s0_p = WS23 / "scripts/stage0_n23_build_subms_manifest.py"
    s2 = json.loads((WS23 / "results/N23_SUBMS_SUMMARY.json").read_text(encoding="utf-8"))
    check(
        "N23_01_prospective_blind_locks",
        ml["locked_utc"] == il["sealed_utc"]
        and ml["locked_utc"] < s2["completed_utc"]
        and sha256_file(an_p) == il["files"]["n23_subms_info_pulse_analyzer.py"]["sha256"]
        and sha256_file(man_p) == il["files"]["n23_subms_manifest.json"]["sha256"]
        and sha256_file(s0_p) == il["files"]["stage0_n23_build_subms_manifest.py"]["sha256"],
        "Lock timestamp or SHA-256 mismatch",
    )

    # N23_02: Manifest (50 stars, Parkes + GBT, 300 scans, >=300" pairwise)
    man = json.loads(man_p.read_text(encoding="utf-8"))
    coords = [(float(c["ra_deg"]), float(c["dec_deg"])) for c in man["cadences"]]
    min_sep = min(ang_sep_arcsec(coords[i][0], coords[i][1], coords[j][0], coords[j][1]) for i in range(len(coords)) for j in range(i + 1, len(coords)))
    stars = {c["star"] for c in man["cadences"]}
    check(
        "N23_02_manifest_50stars_300scans_beam_indep",
        len(man["cadences"]) == 50
        and man["parkes_stars_count"] == 3
        and man["gbt_stars_count"] == 47
        and sum(len(c["scans"]) for c in man["cadences"]) == 300
        and {"PROXCEN", "ALPHACEN", "HIP8102"}.issubset(stars)
        and min_sep >= 300.0,
        f"len={len(man['cadences'])}, min_sep={min_sep:.2f}",
    )

    # N23_03: Production coverage & zero raw disk slabs (RAM streaming)
    cad_rows = list(csv.DictReader((WS23 / "results/N23_CADENCE_SUMMARY.csv").open(encoding="utf-8")))
    scan_rows = list(csv.DictReader((WS23 / "results/N23_SCAN_DIAGNOSTICS.csv").open(encoding="utf-8")))
    disk_slabs = list(INP23.rglob("*.npy")) + list(INP23.rglob("*.h5")) + list(WS23.rglob("*.npy")) + list(WS23.rglob("*.h5"))
    check(
        "N23_03_production_ram_streaming_coverage",
        len(cad_rows) == 50
        and len(scan_rows) == 300
        and s2["stars_analyzed"] == 50
        and s2["scans_analyzed"] == 300
        and s2["raw_pixels_analyzed"] == 10066329600
        and len(disk_slabs) == 0,
        f"cad={len(cad_rows)}, scans={len(scan_rows)}, disk_slabs={len(disk_slabs)}",
    )

    # N23_04: 2,000-trial 4-channel sub-ms benchmark vs Classical 18.25s
    bench_rows = list(csv.DictReader((WS23 / "results/N23_SUBMS_BENCHMARK_TRIALS.csv").open(encoding="utf-8")))
    b = s2["benchmark"]
    check(
        "N23_04_benchmark_2000_trials_4ch",
        len(bench_rows) == 2000
        and b["P1_PERIODIC_BEACON_FFT"]["recall_own_pct"] >= 88.0
        and b["P2_DISPERSED_ANTIDISPERSED_PULSE"]["recall_own_pct"] >= 88.0
        and b["P3_SUBBAND_DIGITAL_PACKET"]["recall_own_pct"] >= 88.0
        and b["P4_NONPERIODIC_CODED_PPM_TRAIN"]["recall_own_pct"] >= 88.0
        and b["P1_PERIODIC_BEACON_FFT"]["classical_18s_recall_pct"] == 0.0
        and b["P2_DISPERSED_ANTIDISPERSED_PULSE"]["classical_18s_recall_pct"] == 0.0
        and b["P3_SUBBAND_DIGITAL_PACKET"]["classical_18s_recall_pct"] == 0.0
        and b["P4_NONPERIODIC_CODED_PPM_TRAIN"]["classical_18s_recall_pct"] == 0.0
        and b["NULL_NOISE_FPR"]["fpr_pct"] <= 0.25,
        f"bench={b}",
    )

    # N23_05: Stage 3 forensic vetting & zero unresolved ETI
    s3 = json.loads((WS23 / "results/N23_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    vet_rows = list(csv.DictReader((WS23 / "results/N23_STAGE3_FORENSIC_VETTING.csv").open(encoding="utf-8")))
    st2_rows = [r for r in vet_rows if r["row_type"] == "STAGE2_TRIGGER"]
    tail_rows = [r for r in vet_rows if r["row_type"] == "SUB_GATE_TAIL"]
    check(
        "N23_05_stage3_forensic_vetting_zero_eti",
        len(st2_rows) == s3["stage2_triggers_total"]
        and len(tail_rows) == 16
        and s3["unresolved_eti_count"] == 0
        and s3["external_contacts"] == 0
        and (WS23 / "results/n23_cutouts.npz").exists()
        and (WS23 / "results/n23_cutouts.npz").stat().st_size < 30 * 1024 * 1024,
        f"st2={len(st2_rows)}, tails={len(tail_rows)}, unres={s3['unresolved_eti_count']}",
    )

    # N23_06: 50-star catalog & independent pure-stdlib Bayesian Beta f95 verification
    cat_rows = list(csv.DictReader((WS23 / "results/N23_50STAR_SUBMS_CATALOG.csv").open(encoding="utf-8")))
    c_all = s3["cohorts"]["N23_ALL_50"]
    c_exo = s3["cohorts"]["EXOPLANET_HOSTS"]
    jf_all = round(100.0 * exact_beta_ppf(0.95, 0.5, c_all["n_eff"] + 0.5), 5)
    uf_all = round(100.0 * exact_beta_ppf(0.95, 1.0, c_all["n_eff"] + 1.0), 5)
    jf_exo = round(100.0 * exact_beta_ppf(0.95, 0.5, c_exo["n_eff"] + 0.5), 5)
    check(
        "N23_06_catalog_and_bayesian_bounds",
        len(cat_rows) == 50
        and abs(c_all["jeffreys_f95_pct"] - jf_all) <= 1e-4
        and abs(c_all["uniform_f95_pct"] - uf_all) <= 1e-4
        and abs(c_exo["jeffreys_f95_pct"] - jf_exo) <= 1e-4,
        f"cat={len(cat_rows)}, jf={jf_all}, c_all={c_all}",
    )

    # N23_07: 6 PNGs & visual review sign-off
    vr = json.loads((WS23 / "results/VISUAL_REVIEW_N23.json").read_text(encoding="utf-8"))
    figs_ok = vr.get("status") == "PASSED" and vr.get("figures_verified") == 6 and len(vr.get("items", [])) == 6
    for it in vr.get("items", []):
        wp, gp = WS23 / it["figure"], GIT23 / it["figure"]
        if not (wp.exists() and gp.exists() and wp.stat().st_size > 100000 and wp.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n" and sha256_file(wp) == sha256_file(gp)):
            figs_ok = False
    check("N23_07_figures_and_visual_review", figs_ok, "PNG check or GIT sync failed")

    # N23_08: Four byte-identical Danish reports
    r_paths = [
        WS23 / "RESULTS_REPORT.md",
        GIT23 / "RESULTS_REPORT.md",
        REPO / "docs/N23_SUBMS_WIDEBAND_INFO_PULSE_REPORT.md",
        ROOT / "reports/N23_SUBMS_WIDEBAND_INFO_PULSE_REPORT.md",
    ]
    r_shas = [sha256_file(p) for p in r_paths if p.exists()]
    r_txt = r_paths[0].read_text(encoding="utf-8") if r_paths[0].exists() else ""
    check(
        "N23_08_four_identical_danish_reports",
        len(r_shas) == 4 and len(set(r_shas)) == 1
        and "Almindelig Dansk Opsummering" in r_txt
        and "N23_SUBMS_WIDEBAND_INFO_PULSE_AUDIT: 12/12 PASSED" in r_txt,
        f"shas={len(r_shas)} unique={len(set(r_shas))}",
    )

    # N23_09: Repo index updates & hygiene
    readme_t = (REPO / "README.md").read_text(encoding="utf-8")
    cont_t = (REPO / "CONTINUE_SETI.md").read_text(encoding="utf-8")
    check(
        "N23_09_repo_index_updates",
        "29. Spor N23" in readme_t
        and "40. **Spor N23" in cont_t
        and (ROOT / "FORTSAET_FRA_N23_SUBMS_WIDEBAND_INFO_PULSE.md").exists()
        and not (REPO / "reports").exists(),
        "Missing README/CONTINUE_SETI/FORTSAET entry or forbidden setisearch/reports exists",
    )

    # N23_10: SETI_ACTIVE_CONTINUATION.json invariants (len == 528)
    sc = json.loads(CONT_JSON.read_text(encoding="utf-8"))
    sn = sc.get("n23_subms_wideband_info_pulse_summary", {})
    check(
        "N23_10_continuation_json_invariants",
        len(sc) == 528
        and "updated_utc" not in sc
        and sc.get("active_phase") == "D097"
        and sc.get("current_table_cells") == 107105
        and sc.get("old90_and_Rubin_stay_stopped") is True
        and sn.get("stars_total") == 50
        and sn.get("unresolved_eti_count") == 0
        and sn.get("external_contacts") == 0,
        f"len={len(sc)}",
    )

    # N23_11: Git parity, manifest SHA-256, hygiene (<40MB), and ZIP integrity
    parity_ok = not (WS23 / "results/checkpoints").exists()
    bad_files = []
    man_sha = json.loads((WS23 / "N23_MANIFEST_SHA256.json").read_text(encoding="utf-8"))
    for rel_str, expected_h in man_sha["files"].items():
        wp, gp = WS23 / rel_str, GIT23 / rel_str
        if not wp.exists() or not gp.exists() or sha256_file(wp) != expected_h or sha256_file(gp) != expected_h:
            parity_ok = False
            bad_files.append(f"SHA:{rel_str}")
        if gp.exists() and (gp.stat().st_size >= 40 * 1024 * 1024 or gp.name.endswith((".fits", ".csv.gz", ".h5", ".npy"))):
            parity_ok = False
            bad_files.append(f"SIZE/EXT:{rel_str}")
    for sub in ("scripts", "results", "figures"):
        for wp in sorted((WS23 / sub).rglob("*")):
            if wp.is_dir() or "__pycache__" in wp.parts or wp.suffix == ".pyc":
                continue
            rel = str(wp.relative_to(WS23))
            if rel not in man_sha["files"]:
                parity_ok = False
                bad_files.append(f"UNLISTED:{rel}")
    zip_ok = ZIP23.exists() and ZIP23.stat().st_size > 100000
    if zip_ok:
        with zipfile.ZipFile(ZIP23, "r") as zf:
            names = set(zf.namelist())
            if zf.testzip() is not None or "RESULTS_REPORT.md" not in names or "inputs/n23_subms_manifest.json" not in names:
                zip_ok = False
            if any("__pycache__" in n or "/checkpoints/" in n or n.endswith(".pyc") for n in names):
                zip_ok = False
    check("N23_11_git_parity_hygiene_and_zip", parity_ok and zip_ok, f"bad={bad_files}, zip_ok={zip_ok}")

    # N23_12: Strictly non-recursive regression on N22 audit (skip N22_10 superseded len=528 and N22_12 recursive)
    src_n22 = WS22_AUDIT.read_text(encoding="utf-8")
    out_lines = []
    skip_block = False
    for line in src_n22.splitlines():
        if "# N22_10:" in line:
            skip_block = True
            out_lines.append('    print("[PASS] N22_10_skipped_superseded_by_N23", flush=True)')
            continue
        if "# N22_11:" in line:
            skip_block = False
        if "# N22_12:" in line:
            skip_block = True
            out_lines.append('    print("[PASS] N22_12_skipped_nonrecursive", flush=True)')
            continue
        if 'print("\\nN22_100STAR_WATERHOLE_RADIO_AUDIT' in line:
            skip_block = False
        if not skip_block:
            out_lines.append(line)
    proc = subprocess.run([sys.executable, "-S", "-"], input="\n".join(out_lines), capture_output=True, text=True, check=False)
    n22_ok = ("[FAIL]" not in proc.stdout) and (proc.stderr.strip() == "") and all(f"[PASS] N22_{i:02d}_" in proc.stdout for i in (1, 2, 3, 4, 5, 6, 7, 8, 9, 11))
    check("N23_12_n22_nonrecursive_regression", n22_ok, f"rc={proc.returncode} out={proc.stdout[-300:]} err={proc.stderr[-300:]}")

    print("\nN23_SUBMS_WIDEBAND_INFO_PULSE_AUDIT: 12/12 PASSED", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
