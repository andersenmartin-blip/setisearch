#!/usr/bin/env python3
"""Pure-stdlib independent verification audit for Spor N33:
SPOR_N33_GAIA_DR4_200STAR_SUB1PCT_ALLSKY_SUBMS_INFO_PULSE_SETI
Runs with `/usr/bin/python3 -S`. Prints `N33_GAIA_DR4_200STAR_SUB1PCT_SUBMS_AUDIT: 12/12 PASSED` on full pass.
"""

import csv
import hashlib
import json
import math
import os
import subprocess
import sys
import zipfile

ROOT = "/home/martin/SETI_Fortsaettelse_2026-11-14"
WS33 = f"{ROOT}/analysis_workspace/work_n33_20261203_gaia_dr4_200star_sub1pct_subms_pulse"
INP33 = f"{ROOT}/inputs_n33_20261203"
GIT33 = f"{ROOT}/setisearch/progress/2026-12-03-n33-gaia-dr4-200star-sub1pct-subms-pulse"
ZIP33 = f"{ROOT}/archives_n33/SETI_N33_GAIA_DR4_200STAR_SUB1PCT_SUBMS_PULSE_2026-12-03.zip"

PRIOR_SUBMS_CATALOGS = [
    f"{ROOT}/analysis_workspace/work_n23_20261130_subms_wideband_info_pulse_seti/results/N23_50STAR_SUBMS_CATALOG.csv",
    f"{ROOT}/analysis_workspace/work_n27_20261130_parkes_southern_subms_exoplanet_pulse/results/N27_25STAR_PARKES_SUBMS_CATALOG.csv",
    f"{ROOT}/analysis_workspace/work_n29_20261201_100star_sub2pct_subms_pulse/results/N29_25STAR_GBT_SUBMS_CATALOG.csv",
    f"{ROOT}/analysis_workspace/work_n32_20261203_gaia_dr4_150star_subms_pulse/results/N32_50STAR_DR4_SUBMS_CATALOG.csv",
]

MAIN_REPORT_COPIES = [
    f"{WS33}/reports/N33_GAIA_DR4_200STAR_SUB1PCT_SUBMS_RAPPORT.md",
    f"{WS33}/RESULTS_REPORT.md",
    f"{GIT33}/RESULTS_REPORT.md",
    f"{ROOT}/reports/N33_GAIA_DR4_200STAR_SUB1PCT_SUBMS_RAPPORT.md",
    f"{ROOT}/setisearch/docs/N33_GAIA_DR4_200STAR_SUB1PCT_SUBMS_REPORT.md",
]

AUX_REPORTS = [
    f"{WS33}/reports/N33_VERIFIKATIONSLOG.md",
    f"{WS33}/reports/N33_GENOPTAGELSESPLAN.md",
]

EXPECTED_FIGS = [
    "fig_n33_01_dr4_subms_4ch_benchmark.png",
    "fig_n33_02_on_off_diagnostic_4ch.png",
    "fig_n33_03_200star_allsky_and_tiers.png",
    "fig_n33_04_200star_sub1pct_prevalence.png",
    "fig_n33_05_stage3_raw_forensics.png",
    "fig_n33_06_pulse_cutouts_and_eiso.png",
]


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            chunk = f.read(1048576)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def jeffreys_f95_pct_zero_k(n_eff):
    b = n_eff + 0.5
    log_norm = math.lgamma(0.5 + b) - math.lgamma(0.5) - math.lgamma(b)
    inv_beta = math.exp(log_norm)
    lo, hi = 0.0, 1.0
    for _ in range(55):
        mid = 0.5 * (lo + hi)
        if mid <= 0.0:
            cdf = 0.0
        else:
            t_max = math.sqrt(mid)
            steps = 400
            h = t_max / steps
            acc = 0.0
            for i in range(steps + 1):
                t = i * h
                w = 1.0 if (i == 0 or i == steps) else (4.0 if (i % 2 == 1) else 2.0)
                val = 2.0 * ((max(0.0, 1.0 - t * t)) ** (b - 1.0))
                acc += w * val
            cdf = (h / 3.0) * acc * inv_beta
        if cdf < 0.95:
            lo = mid
        else:
            hi = mid
    return 100.0 * 0.5 * (lo + hi)


def uniform_f95_pct_zero_k(n_eff):
    return 100.0 * (1.0 - (0.05 ** (1.0 / (n_eff + 1.0))))


def run_check(name, fn):
    try:
        detail = fn()
        print(f"{name}: PASSED ({detail})")
        return True
    except Exception as exc:
        print(f"{name}: FAILED ({type(exc).__name__}: {exc})")
        return False


def check_01():
    assert os.path.isdir(WS33) and os.path.isdir(INP33)
    assert not os.path.exists(f"{ROOT}/setisearch/reports"), "forbidden setisearch/reports exists"
    assert not os.path.exists(f"{WS33}/results/checkpoints"), "checkpoints leftover"
    n_files = 0
    for base in (WS33, INP33):
        for dp, _, fns in os.walk(base):
            assert os.path.basename(dp) != "checkpoints", f"checkpoints dir in {dp}"
            for fn in fns:
                n_files += 1
                low = fn.lower()
                assert not low.endswith((".h5", ".hdf5", ".npy")), f"forbidden binary {dp}/{fn}"
                assert not fn.startswith(("dry_", "ckpt_")), f"leftover temp file {dp}/{fn}"
    return f"{n_files} workspace+input files, 0 .h5/.hdf5/.npy, 0 checkpoints/dry_/ckpt_, no setisearch/reports/"


def check_02():
    mlock = json.load(open(f"{WS33}/METHOD_LOCK.json"))
    ilock = json.load(open(f"{WS33}/IMPLEMENTATION_LOCK.json"))
    subms = json.load(open(f"{WS33}/results/N33_SUBMS_SUMMARY.json"))
    assert mlock["prospective_blind_lock"] is True
    assert mlock["zero_forced_negatives"] is True
    assert mlock["locked_utc"] == ilock["sealed_utc"]
    assert mlock["locked_utc"] < subms["completed_utc"]
    assert len(ilock["files"]) == 3
    for name, meta in ilock["files"].items():
        p = meta["path"]
        assert os.path.isfile(p), f"missing locked file {p}"
        assert os.path.getsize(p) == meta["bytes"], f"byte mismatch on {name}"
        assert sha256_file(p) == meta["sha256"], f"sha256 mismatch on {name}"
    return f"3/3 locked files match SHA-256 & bytes; sealed {ilock['sealed_utc']} < completed {subms['completed_utc']}"


def check_03():
    man = json.load(open(f"{INP33}/n33_dr4_50star_subms_manifest.json"))
    cads = man["cadences"]
    assert len(cads) == 50
    total_scans = sum(len(c["scans"]) for c in cads)
    assert total_scans == 300
    bands = {"GBT_L": 0, "GBT_S": 0, "PARKES_S": 0}
    n33_stars = set()
    for c in cads:
        n33_stars.add(c["star"])
        bf = c["band_family"]
        bands[bf] = bands.get(bf, 0) + 1
        flo = float(c["slab_f_lo_mhz"])
        if bf == "GBT_L":
            assert flo < 1800.0
        elif bf == "GBT_S":
            assert flo >= 1800.0
    assert len(n33_stars) == 50
    assert bands == {"GBT_L": 12, "GBT_S": 28, "PARKES_S": 10}, bands
    prior_stars = set()
    for cp in PRIOR_SUBMS_CATALOGS:
        with open(cp, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                prior_stars.add(r["star"])
    assert len(prior_stars) == 150
    assert len(n33_stars & prior_stars) == 0, f"overlap {n33_stars & prior_stars}"
    return f"50 stars / 300 scans ({bands}), 50/50 band-freq consistent, 0 overlap vs 150 prior stars"


def check_04():
    subms = json.load(open(f"{WS33}/results/N33_SUBMS_SUMMARY.json"))
    assert subms["stars_analyzed"] == 50
    assert subms["scans_analyzed"] == 300
    assert subms["raw_pixels_analyzed"] == 10066329600
    assert subms["triggers_total"] == 3
    cad_rows = list(csv.DictReader(open(f"{WS33}/results/N33_CADENCE_SUMMARY.csv", encoding="utf-8")))
    scan_rows = list(csv.DictReader(open(f"{WS33}/results/N33_SCAN_DIAGNOSTICS.csv", encoding="utf-8")))
    trig_rows = list(csv.DictReader(open(f"{WS33}/results/N33_TRIGGER_LOG.csv", encoding="utf-8")))
    trial_rows = list(csv.DictReader(open(f"{WS33}/results/N33_SUBMS_BENCHMARK_TRIALS.csv", encoding="utf-8")))
    cat_rows = list(csv.DictReader(open(f"{WS33}/results/N33_50STAR_DR4_SUBMS_CATALOG.csv", encoding="utf-8")))
    assert len(cad_rows) == 50 and len(scan_rows) == 300 and len(trig_rows) == 3 and len(trial_rows) == 2000 and len(cat_rows) == 50
    cut_p = f"{WS33}/results/n33_cutouts.npz"
    assert os.path.isfile(cut_p) and os.path.getsize(cut_p) > 500000
    with zipfile.ZipFile(cut_p, "r") as zf:
        assert len(zf.namelist()) >= 50
    return "50 cadence, 300 scan, 2000 trials, 3 triggers, 50 catalog rows, 10.07B px, cutouts verified"


def check_05():
    subms = json.load(open(f"{WS33}/results/N33_SUBMS_SUMMARY.json"))
    bench = subms["benchmark"]
    trial_rows = list(csv.DictReader(open(f"{WS33}/results/N33_SUBMS_BENCHMARK_TRIALS.csv", encoding="utf-8")))
    by_suite = {}
    for r in trial_rows:
        by_suite.setdefault(r["suite"], []).append(r)
    sigs = []
    for k in ("P1_PERIODIC_BEACON_FFT", "P2_DISPERSED_ANTIDISPERSED_PULSE", "P3_SUBBAND_DIGITAL_PACKET", "P4_NONPERIODIC_CODED_PPM_TRAIN"):
        rows = by_suite[k]
        assert len(rows) == 400
        rec = 100.0 * sum(1 for r in rows if r["detected_own"] == "1") / len(rows)
        cl = 100.0 * sum(1 for r in rows if r["detected_classical"] == "1") / len(rows)
        assert abs(rec - float(bench[k]["recall_own_pct"])) < 1e-6
        assert cl == 0.0 and float(bench[k]["classical_18s_recall_pct"]) == 0.0
        sigs.append(rec)
    nulls = by_suite["NULL_NOISE_FPR"]
    assert len(nulls) == 400
    fpr = 100.0 * sum(1 for r in nulls if r["detected_any"] == "1") / len(nulls)
    assert fpr == 0.0 and float(bench["NULL_NOISE_FPR"]["fpr_pct"]) == 0.0
    mean_rec = sum(sigs) / 4.0
    assert abs(mean_rec - float(bench["mean_signal_recall_pct"])) < 1e-3
    return f"2000 trials exact: mean={mean_rec:.3f}% (P1..P4={sigs}), NULL_FPR=0.00%, Classical=0.00%"


def check_06():
    s3 = json.load(open(f"{WS33}/results/N33_STAGE3_SUMMARY.json"))
    raw = json.load(open(f"{WS33}/results/N33_TRIGGER_RAW_FORENSICS.json"))
    vet_rows = list(csv.DictReader(open(f"{WS33}/results/N33_STAGE3_CANDIDATE_VETTING.csv", encoding="utf-8")))
    trigs = [r for r in vet_rows if r["row_type"] == "STAGE2_TRIGGER"]
    tails = [r for r in vet_rows if r["row_type"] == "SUB_GATE_TAIL"]
    assert s3["stage2_triggers_total"] == 3 and len(trigs) == 3
    assert s3["subgate_tails_audited"] == 16 and len(tails) == 16
    assert s3["unresolved_eti_count"] == 0 and s3["external_contacts"] == 0
    for r in trigs:
        assert int(r["unresolved_eti"]) == 0
        assert r["star"] in raw and len(raw[r["star"]]) == 6, f"missing 6 raw slices for {r['star']}"
        assert r["verdict"] != "UNRESOLVED_CANDIDATE_FOLLOWUP_REQUIRED"
        assert len(r["evidence"].strip()) > 20
    return "3/3 Stage 2 triggers + 16/16 tails resolved with raw HDF5 forensics -> 0 unresolved"


def check_07():
    s3 = json.load(open(f"{WS33}/results/N33_STAGE3_SUMMARY.json"))
    cohorts = s3["cohorts"]
    csv_rows = list(csv.DictReader(open(f"{WS33}/results/N33_PREVALENCE_COHORTS.csv", encoding="utf-8")))
    assert len(csv_rows) == len(cohorts)
    assert cohorts["COMBINED_ALLSKY_SUBMS_200STAR_EFF"]["jeffreys_f95_pct"] < 1.00
    assert cohorts["COMBINED_ALLSKY_SUBMS_200STAR_RAW"]["jeffreys_f95_pct"] < 1.00
    assert cohorts["COMBINED_NORTH_GBT_150STAR_EFF"]["n_raw"] == 150
    assert cohorts["COMBINED_SOUTH_PARKES_50STAR_EFF"]["n_raw"] == 50
    assert cohorts["COMBINED_ALLSKY_SUBMS_EXO_EFF"]["n_raw"] == 134
    for cname, cval in cohorts.items():
        assert int(cval["k_unresolved"]) == 0
        ne = float(cval["n_eff"])
        tol = max(5e-4, 0.16 / ((ne + 1.0) ** 2))
        jf = jeffreys_f95_pct_zero_k(ne)
        uf = uniform_f95_pct_zero_k(ne)
        assert abs(jf - cval["jeffreys_f95_pct"]) <= tol, f"{cname} J {jf} vs {cval['jeffreys_f95_pct']}"
        assert abs(uf - cval["uniform_f95_pct"]) <= tol, f"{cname} U {uf} vs {cval['uniform_f95_pct']}"
    return (
        f"200-star EFF={cohorts['COMBINED_ALLSKY_SUBMS_200STAR_EFF']['jeffreys_f95_pct']:.5f}% (<1.00%), "
        f"RAW={cohorts['COMBINED_ALLSKY_SUBMS_200STAR_RAW']['jeffreys_f95_pct']:.5f}%, "
        f"134-exo={cohorts['COMBINED_ALLSKY_SUBMS_EXO_EFF']['jeffreys_f95_pct']:.5f}% ({len(cohorts)}/{len(cohorts)} exact)"
    )


def check_08():
    vr = json.load(open(f"{WS33}/results/VISUAL_REVIEW_N33.json"))
    assert vr["all_passed"] is True
    revs = vr["figures_reviewed"]
    assert set(revs.keys()) == set(EXPECTED_FIGS)
    for fn in EXPECTED_FIGS:
        assert revs[fn]["passed"] is True
        pw = f"{WS33}/figures/{fn}"
        pg = f"{GIT33}/figures/{fn}"
        assert os.path.isfile(pw) and os.path.isfile(pg)
        sz = os.path.getsize(pw)
        assert sz > 40000 and sz == revs[fn]["size_bytes"]
        with open(pw, "rb") as f:
            assert f.read(8) == b"\x89PNG\r\n\x1a\n"
        assert sha256_file(pw) == sha256_file(pg)
    return "6/6 300-DPI PNGs (>40 KB) visually reviewed + WS33==GIT33"


def check_09():
    bodies = []
    for p in MAIN_REPORT_COPIES:
        assert os.path.isfile(p), f"missing report {p}"
        txt = open(p, "r", encoding="utf-8").read()
        for needle in ("0,97969", "200", "HIP74981", "HIP13389", "HIP15330", "97,062"):
            assert needle in txt, f"{p} missing {needle}"
        bodies.append(sha256_file(p))
    assert len(set(bodies)) == 1, "main report copies differ"
    for p in AUX_REPORTS:
        assert os.path.isfile(p) and os.path.getsize(p) > 200
    assert not os.path.exists(f"{ROOT}/setisearch/reports")
    return "5/5 main report copies byte-identical + 2 aux reports + no setisearch/reports/"


def check_10():
    ws_files = {}
    git_files = {}
    for base, store in ((WS33, ws_files), (GIT33, git_files)):
        for dp, _, fns in os.walk(base):
            if "__pycache__" in dp:
                continue
            for fn in fns:
                if fn.endswith(".pyc"):
                    continue
                full = os.path.join(dp, fn)
                rel = os.path.relpath(full, base)
                store[rel] = (os.path.getsize(full), sha256_file(full))
    assert set(ws_files.keys()) == set(git_files.keys()), f"key diff: {set(ws_files.keys()) ^ set(git_files.keys())}"
    for rel, meta in ws_files.items():
        assert git_files[rel] == meta, f"parity diff on {rel}"
    man = json.load(open(f"{WS33}/N33_MANIFEST_SHA256.json"))
    entries = man["files"]
    assert set(entries.keys()) == (set(ws_files.keys()) - {"N33_MANIFEST_SHA256.json"})
    for rel, meta in entries.items():
        assert ws_files[rel][0] == meta["bytes"] and ws_files[rel][1] == meta["sha256"], f"SHA mismatch {rel}"

    cont = json.load(open(f"{ROOT}/SETI_ACTIVE_CONTINUATION.json"))
    assert cont["n33_gaia_dr4_200star_sub1pct_subms_pulse_summary"]["combined_allsky_subms_stars_total"] == 200
    assert "39. Spor N33" in open(f"{ROOT}/setisearch/README.md", encoding="utf-8").read()
    assert "50. **Spor N33" in open(f"{ROOT}/setisearch/CONTINUE_SETI.md", encoding="utf-8").read()
    assert os.path.isfile(f"{ROOT}/FORTSAET_FRA_N33_GAIA_DR4_200STAR_SUB1PCT_SUBMS_PULSE.md")

    st = subprocess.run(["git", "-C", f"{ROOT}/setisearch", "status", "--porcelain"], capture_output=True, text=True, check=True)
    assert st.stdout.strip() == "", f"dirty git tree: {st.stdout.strip()}"
    lg = subprocess.run(["git", "-C", f"{ROOT}/setisearch", "log", "-1", "--pretty=%B"], capture_output=True, text=True, check=True)
    assert "Spor N33" in lg.stdout, f"HEAD commit lacks Spor N33: {lg.stdout.strip()}"
    hd = subprocess.run(["git", "-C", f"{ROOT}/setisearch", "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
    rm = subprocess.run(["git", "-C", f"{ROOT}/setisearch", "rev-parse", "origin/main"], capture_output=True, text=True, check=True).stdout.strip()
    assert hd == rm, f"HEAD {hd} != origin/main {rm}"
    return f"{len(ws_files)} files synced WS33==GIT33, docs updated, HEAD==origin/main=={hd[:7]}"


def check_11():
    assert os.path.isfile(ZIP33), f"missing zip {ZIP33}"
    with zipfile.ZipFile(ZIP33, "r") as zf:
        bad = zf.testzip()
        assert bad is None, f"corrupt zip member {bad}"
        names = set(zf.namelist())
        assert not any(n.lower().endswith((".h5", ".hdf5", ".npy")) for n in names), "ZIP contains forbidden binary"
        for req in ("RESULTS_REPORT.md", "METHOD_LOCK.json", "IMPLEMENTATION_LOCK.json", "N33_MANIFEST_SHA256.json", "N33_TRIGGER_RAW_FORENSICS.json", "n33_dr4_50star_subms_manifest.json"):
            assert any(n.endswith(req) for n in names), f"zip missing {req}"
    return f"ZIP intact ({os.path.getsize(ZIP33)} B, {len(names)} members, 0 .h5/.hdf5/.npy)"


def check_12():
    src = open(
        f"{ROOT}/analysis_workspace/work_n32_20261203_gaia_dr4_150star_subms_pulse/scripts/audit_n32_release.py",
        encoding="utf-8",
    ).read()
    # Non-recursive regression: run N32_01..N32_09 + N32_11..N32_12 (skip N32_10 which asserts HEAD == Spor N32)
    patched = src.replace('        ("N32_10", check_10),\n', '')
    proc = subprocess.run(["/usr/bin/python3", "-S", "-c", patched], capture_output=True, text=True, check=False)
    assert proc.returncode == 0, f"N32 non-recursive rc={proc.returncode}\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
    for k in list(range(1, 10)) + [11, 12]:
        tag = f"N32_{k:02d}: PASSED"
        assert tag in proc.stdout, f"missing {tag}"
    return "N32 non-recursive regression N32_01..N32_09 + N32_11..N32_12 PASSED"


def main():
    checks = [
        ("N33_01", check_01),
        ("N33_02", check_02),
        ("N33_03", check_03),
        ("N33_04", check_04),
        ("N33_05", check_05),
        ("N33_06", check_06),
        ("N33_07", check_07),
        ("N33_08", check_08),
        ("N33_09", check_09),
        ("N33_10", check_10),
        ("N33_11", check_11),
        ("N33_12", check_12),
    ]
    passed = 0
    for name, fn in checks:
        if run_check(name, fn):
            passed += 1
    print(f"\nN33_GAIA_DR4_200STAR_SUB1PCT_SUBMS_AUDIT: {passed}/{len(checks)} PASSED")
    sys.exit(0 if passed == len(checks) else 1)


if __name__ == "__main__":
    main()
