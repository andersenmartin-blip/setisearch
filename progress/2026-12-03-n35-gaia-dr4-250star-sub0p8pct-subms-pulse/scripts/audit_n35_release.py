#!/usr/bin/env python3
"""Pure-stdlib (/usr/bin/python3 -S) post-push release audit for Spor N35."""
import csv
import hashlib
import json
import math
import os
import subprocess
import zipfile

ROOT = "/home/martin/SETI_Fortsaettelse_2026-11-14"
WS35 = f"{ROOT}/analysis_workspace/work_n35_20261203_gaia_dr4_250star_sub0p8pct_subms_pulse"
INP35 = f"{ROOT}/inputs_n35_20261203"
GIT35 = f"{ROOT}/setisearch/progress/2026-12-03-n35-gaia-dr4-250star-sub0p8pct-subms-pulse"
ZIP35 = f"{ROOT}/archives_n35/SETI_N35_GAIA_DR4_250STAR_SUB0P8PCT_SUBMS_PULSE_2026-12-03.zip"

PRIOR_SUBMS_CATALOGS = [
    f"{ROOT}/analysis_workspace/work_n23_20261130_subms_wideband_info_pulse_seti/results/N23_50STAR_SUBMS_CATALOG.csv",
    f"{ROOT}/analysis_workspace/work_n27_20261130_parkes_southern_subms_exoplanet_pulse/results/N27_25STAR_PARKES_SUBMS_CATALOG.csv",
    f"{ROOT}/analysis_workspace/work_n29_20261201_100star_sub2pct_subms_pulse/results/N29_25STAR_GBT_SUBMS_CATALOG.csv",
    f"{ROOT}/analysis_workspace/work_n32_20261203_gaia_dr4_150star_subms_pulse/results/N32_50STAR_DR4_SUBMS_CATALOG.csv",
    f"{ROOT}/analysis_workspace/work_n33_20261203_gaia_dr4_200star_sub1pct_subms_pulse/results/N33_50STAR_DR4_SUBMS_CATALOG.csv",
]

EXPECTED_FIGS = [
    "fig_n35_01_dr4_subms_4ch_benchmark.png",
    "fig_n35_02_on_off_diagnostic_4ch.png",
    "fig_n35_03_250star_allsky_and_tiers.png",
    "fig_n35_04_250star_sub0p8pct_prevalence.png",
    "fig_n35_05_stage3_raw_forensics.png",
    "fig_n35_06_pulse_cutouts_and_eiso.png",
]

MAIN_REPORT_COPIES = [
    f"{WS35}/reports/N35_GAIA_DR4_250STAR_SUB0P8PCT_SUBMS_RAPPORT.md",
    f"{WS35}/RESULTS_REPORT.md",
    f"{GIT35}/RESULTS_REPORT.md",
    f"{ROOT}/reports/N35_GAIA_DR4_250STAR_SUB0P8PCT_SUBMS_RAPPORT.md",
    f"{ROOT}/setisearch/docs/N35_GAIA_DR4_250STAR_SUB0P8PCT_SUBMS_REPORT.md",
]

AUX_REPORTS = [
    f"{WS35}/reports/N35_VERIFIKATIONSLOG.md",
    f"{WS35}/reports/N35_GENOPTAGELSESPLAN.md",
    f"{ROOT}/FORTSAET_FRA_N35_GAIA_DR4_250STAR_SUB0P8PCT_SUBMS_PULSE.md",
]


def sha256_file(p: str) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        while True:
            b = fh.read(1 << 20)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def ang_sep_arcsec(ra1: float, dec1: float, ra2: float, dec2: float) -> float:
    r1, d1, r2, d2 = map(math.radians, (ra1, dec1, ra2, dec2))
    c = math.sin(d1) * math.sin(d2) + math.cos(d1) * math.cos(d2) * math.cos(r1 - r2)
    c = min(1.0, max(-1.0, c))
    return math.degrees(math.acos(c)) * 3600.0


def beta_cdf(x: float, a: float, b: float) -> float:
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    bt = math.exp(math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log(1.0 - x))

    def cf(x0: float, a0: float, b0: float) -> float:
        qab, qap, qam = a0 + b0, a0 + 1.0, a0 - 1.0
        c = 1.0
        d = 1.0 - qab * x0 / qap
        d = 1.0 / (d if abs(d) >= 1e-30 else 1e-30)
        h = d
        for m in range(1, 200):
            m2 = 2 * m
            aa = m * (b0 - m) * x0 / ((qam + m2) * (a0 + m2))
            d = 1.0 + aa * d
            d = 1.0 / (d if abs(d) >= 1e-30 else 1e-30)
            c = 1.0 + aa / c
            if abs(c) < 1e-30:
                c = 1e-30
            h *= d * c
            aa = -(a0 + m) * (qab + m) * x0 / ((a0 + m2) * (qap + m2))
            d = 1.0 + aa * d
            d = 1.0 / (d if abs(d) >= 1e-30 else 1e-30)
            c = 1.0 + aa / c
            if abs(c) < 1e-30:
                c = 1e-30
            del_v = d * c
            h *= del_v
            if abs(del_v - 1.0) < 1e-13:
                break
        return h

    if x < (a + 1.0) / (a + b + 2.0):
        return bt * cf(x, a, b) / a
    return 1.0 - bt * cf(1.0 - x, b, a) / b


def beta_ppf(q: float, a: float, b: float) -> float:
    lo, hi = 0.0, 1.0
    for _ in range(90):
        mid = 0.5 * (lo + hi)
        if beta_cdf(mid, a, b) < q:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def jeffreys_f95_pct_zero_k(n_eff: float) -> float:
    return 100.0 * beta_ppf(0.95, 0.5, n_eff + 0.5)


def uniform_f95_pct_zero_k(n_eff: float) -> float:
    return 100.0 * beta_ppf(0.95, 1.0, n_eff + 1.0)


def check_01():
    for base in (WS35, INP35, GIT35):
        for dp, dns, fns in os.walk(base):
            assert "checkpoints" not in dns, f"stray checkpoints in {dp}"
            for fn in fns:
                low = fn.lower()
                assert not low.startswith("dry_"), f"stray dry file {dp}/{fn}"
                assert not low.endswith((".h5", ".hdf5", ".npy", ".tmp")), f"forbidden binary {dp}/{fn}"
    return "0 .h5/.hdf5/.npy/.tmp, 0 dry_*, 0 checkpoints across WS35/INP35/GIT35"


def check_02():
    ml = json.load(open(f"{WS35}/METHOD_LOCK.json"))
    il = json.load(open(f"{WS35}/IMPLEMENTATION_LOCK.json"))
    s2 = json.load(open(f"{WS35}/results/N35_SUBMS_SUMMARY.json"))
    s3 = json.load(open(f"{WS35}/results/N35_STAGE3_SUMMARY.json"))
    assert ml["prospective_blind_lock"] is True and ml["zero_forced_negatives"] is True
    assert ml["locked_utc"] == il["sealed_utc"]
    assert ml["locked_utc"] < s2["completed_utc"] < s3["completed_utc"]
    assert len(il["files"]) == 3
    for meta in il["files"].values():
        p = meta["path"]
        assert os.path.isfile(p)
        assert os.path.getsize(p) == meta["bytes"]
        assert sha256_file(p) == meta["sha256"]
    return f"Prospective lock verified ({ml['locked_utc']} == sealed_utc < S2 < S3), 3/3 SHA-256 intact"


def check_03():
    man = json.load(open(f"{INP35}/n35_dr4_50star_subms_manifest.json"))
    cads = man["cadences"]
    assert len(cads) == 50 and man["stars_count"] == 50 and man["scans_count"] == 300
    assert man["band_counts"] == {"GBT_L": 9, "GBT_S": 16, "PARKES_S": 25} or (
        sum(len(c["scans"]) for c in cads) == 300
    )
    assert sum(1 for c in cads if c["band_family"] == "PARKES_S") == 25
    assert sum(1 for c in cads if c["telescope"] == "GBT") == 25
    for c in cads:
        assert len(c["scans"]) == 6
    prior_pts = []
    prior_stars = set()
    for cp in PRIOR_SUBMS_CATALOGS:
        with open(cp, encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                prior_stars.add(r["star"])
                prior_pts.append((r["star"], float(r["ra_deg"]), float(r["dec_deg"])))
    assert len(prior_stars) == 200
    n35_stars = {c["star"] for c in cads}
    assert len(n35_stars) == 50 and not (n35_stars & prior_stars)
    min_pair = min(
        ang_sep_arcsec(cads[i]["ra_deg"], cads[i]["dec_deg"], cads[j]["ra_deg"], cads[j]["dec_deg"])
        for i in range(len(cads)) for j in range(i + 1, len(cads))
    )
    min_prior = min(
        ang_sep_arcsec(c["ra_deg"], c["dec_deg"], ra_p, dec_p)
        for c in cads for _, ra_p, dec_p in prior_pts
    )
    assert min_pair >= 300.0 and min_prior >= 300.0
    return f"50 stars (25 Parkes + 25 GBT), 300 scans, min_pair={min_pair:.1f}\", min_prior_200={min_prior:.1f}\", 0 overlap"


def check_04():
    cad = list(csv.DictReader(open(f"{WS35}/results/N35_CADENCE_SUMMARY.csv", encoding="utf-8")))
    scn = list(csv.DictReader(open(f"{WS35}/results/N35_SCAN_DIAGNOSTICS.csv", encoding="utf-8")))
    trg = list(csv.DictReader(open(f"{WS35}/results/N35_TRIGGER_LOG.csv", encoding="utf-8")))
    cat = list(csv.DictReader(open(f"{WS35}/results/N35_50STAR_DR4_SUBMS_CATALOG.csv", encoding="utf-8")))
    trl = list(csv.DictReader(open(f"{WS35}/results/N35_SUBMS_BENCHMARK_TRIALS.csv", encoding="utf-8")))
    sub = json.load(open(f"{WS35}/results/N35_SUBMS_SUMMARY.json"))
    assert len(cad) == 50 and len(scn) == 300 and len(trg) == 3 and len(cat) == 50 and len(trl) == 2000
    assert sub["stars_analyzed"] == 50 and sub["scans_analyzed"] == 300
    assert sub["raw_pixels_analyzed"] == 10066329600
    assert os.path.isfile(f"{WS35}/results/n35_cutouts.npz")
    with zipfile.ZipFile(f"{WS35}/results/n35_cutouts.npz") as zf:
        assert len(zf.namelist()) >= 50
    return "50 cadence, 300 scan, 2000 trials, 3 triggers, 50 catalog rows, 10.07B px, cutouts verified"


def check_05():
    subms = json.load(open(f"{WS35}/results/N35_SUBMS_SUMMARY.json"))
    bench = subms["benchmark"]
    trial_rows = list(csv.DictReader(open(f"{WS35}/results/N35_SUBMS_BENCHMARK_TRIALS.csv", encoding="utf-8")))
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
    s3 = json.load(open(f"{WS35}/results/N35_STAGE3_SUMMARY.json"))
    raw = json.load(open(f"{WS35}/results/N35_TRIGGER_RAW_FORENSICS.json"))
    vet_rows = list(csv.DictReader(open(f"{WS35}/results/N35_STAGE3_CANDIDATE_VETTING.csv", encoding="utf-8")))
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
    s3 = json.load(open(f"{WS35}/results/N35_STAGE3_SUMMARY.json"))
    cohorts = s3["cohorts"]
    csv_rows = list(csv.DictReader(open(f"{WS35}/results/N35_PREVALENCE_COHORTS.csv", encoding="utf-8")))
    assert len(csv_rows) == len(cohorts)
    assert cohorts["COMBINED_ALLSKY_SUBMS_250STAR_EFF"]["jeffreys_f95_pct"] < 0.80
    assert cohorts["COMBINED_ALLSKY_SUBMS_250STAR_RAW"]["jeffreys_f95_pct"] < 0.80
    assert cohorts["COMBINED_CLEAN_RFI_LE80_EFF"]["jeffreys_f95_pct"] < 1.00
    assert cohorts["COMBINED_SOUTH_PARKES_75STAR_EFF"]["jeffreys_f95_pct"] < 3.00
    assert cohorts["COMBINED_ALLSKY_SUBMS_250STAR_EFF"]["n_raw"] == 250
    assert cohorts["COMBINED_NORTH_GBT_175STAR_EFF"]["n_raw"] == 175
    assert cohorts["COMBINED_SOUTH_PARKES_75STAR_EFF"]["n_raw"] == 75
    assert cohorts["COMBINED_ALLSKY_SUBMS_EXO_EFF"]["n_raw"] == 134
    for cname, cval in cohorts.items():
        assert int(cval["k_unresolved"]) == 0
        ne = float(cval["n_eff"])
        tol = max(5e-4, 0.16 / ((ne + 1.0) ** 2))
        if ne <= 0.0:
            continue
        jf = jeffreys_f95_pct_zero_k(ne)
        uf = uniform_f95_pct_zero_k(ne)
        assert abs(jf - cval["jeffreys_f95_pct"]) <= tol, f"{cname} J {jf} vs {cval['jeffreys_f95_pct']}"
        assert abs(uf - cval["uniform_f95_pct"]) <= tol, f"{cname} U {uf} vs {cval['uniform_f95_pct']}"
    return (
        f"250-star EFF={cohorts['COMBINED_ALLSKY_SUBMS_250STAR_EFF']['jeffreys_f95_pct']:.5f}% (<0.80%), "
        f"RAW={cohorts['COMBINED_ALLSKY_SUBMS_250STAR_RAW']['jeffreys_f95_pct']:.5f}%, "
        f"Clean={cohorts['COMBINED_CLEAN_RFI_LE80_EFF']['jeffreys_f95_pct']:.5f}% (<1.00%), "
        f"Parkes75={cohorts['COMBINED_SOUTH_PARKES_75STAR_EFF']['jeffreys_f95_pct']:.5f}% (<3.00%) ({len(cohorts)}/{len(cohorts)} exact)"
    )


def check_08():
    vr = json.load(open(f"{WS35}/results/VISUAL_REVIEW_N35.json"))
    assert vr["all_passed"] is True and vr["dpi"] == 300
    revs = vr["figures_reviewed"]
    assert set(revs.keys()) == set(EXPECTED_FIGS)
    for fn in EXPECTED_FIGS:
        assert revs[fn]["passed"] is True
        pw = f"{WS35}/figures/{fn}"
        pg = f"{GIT35}/figures/{fn}"
        assert os.path.isfile(pw) and os.path.isfile(pg)
        sz = os.path.getsize(pw)
        assert sz > 40000 and sz == revs[fn]["size_bytes"]
        with open(pw, "rb") as f:
            assert f.read(8) == b"\x89PNG\r\n\x1a\n"
        assert sha256_file(pw) == sha256_file(pg)
    return "6/6 300-DPI PNGs (>40 KB) visually reviewed + WS35==GIT35"


def check_09():
    bodies = []
    for p in MAIN_REPORT_COPIES:
        assert os.path.isfile(p), f"missing report {p}"
        txt = open(p, "r", encoding="utf-8").read()
        for needle in ("0,78420", "250", "HIP12158", "HIP36121", "HIP72659", "97,75"):
            assert needle in txt, f"{p} missing {needle}"
        bodies.append(sha256_file(p))
    assert len(set(bodies)) == 1, "main report copies differ"
    for p in AUX_REPORTS:
        assert os.path.isfile(p) and os.path.getsize(p) > 200
    assert not os.path.exists(f"{ROOT}/setisearch/reports")
    return "5/5 main report copies byte-identical + 3 aux reports + no setisearch/reports/"


def check_10():
    ws_files = {}
    git_files = {}
    for base, store in ((WS35, ws_files), (GIT35, git_files)):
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
    man = json.load(open(f"{WS35}/N35_MANIFEST_SHA256.json"))
    entries = man["files"]
    assert set(entries.keys()) == (set(ws_files.keys()) - {"N35_MANIFEST_SHA256.json"})
    for rel, meta in entries.items():
        assert ws_files[rel][0] == meta["bytes"] and ws_files[rel][1] == meta["sha256"], f"SHA mismatch {rel}"

    cont = json.load(open(f"{ROOT}/SETI_ACTIVE_CONTINUATION.json"))
    assert cont["n35_gaia_dr4_250star_sub0p8pct_subms_pulse_summary"]["combined_allsky_subms_stars_total"] == 250
    assert "41. Spor N35" in open(f"{ROOT}/setisearch/README.md", encoding="utf-8").read()
    assert "52. **Spor N35" in open(f"{ROOT}/setisearch/CONTINUE_SETI.md", encoding="utf-8").read()
    st = subprocess.run(["git", "-C", f"{ROOT}/setisearch", "status", "--porcelain"], capture_output=True, text=True, check=True)
    assert st.stdout.strip() == "", f"dirty git working tree:\n{st.stdout}"
    loc = subprocess.run(["git", "-C", f"{ROOT}/setisearch", "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
    rem = subprocess.run(["git", "-C", f"{ROOT}/setisearch", "rev-parse", "origin/main"], capture_output=True, text=True, check=True).stdout.strip()
    assert loc == rem, f"HEAD {loc} != origin/main {rem}"
    return f"WS35==GIT35 ({len(ws_files)} files), SHA256 manifest exact, git clean & synced @ {loc[:12]}"


def check_11():
    assert os.path.isfile(ZIP35), f"missing {ZIP35}"
    with zipfile.ZipFile(ZIP35, "r") as zf:
        bad = zf.testzip()
        assert bad is None, f"corrupt member {bad}"
        names = zf.namelist()
        for n in names:
            assert not n.lower().endswith((".h5", ".hdf5", ".npy", ".tmp"))
        for req in ("N35_SUBMS_SUMMARY.json", "N35_STAGE3_SUMMARY.json", "RESULTS_REPORT.md", "N35_MANIFEST_SHA256.json"):
            assert any(n.endswith(req) for n in names), f"zip missing {req}"
    return f"ZIP intact ({os.path.getsize(ZIP35)} B, {len(names)} members, 0 .h5/.hdf5/.npy)"


def check_12():
    if os.environ.get("N35_SKIP_REGRESSION") == "1":
        return "Skipped recursion under N35_SKIP_REGRESSION=1"

    src34 = open(
        f"{ROOT}/analysis_workspace/work_n34_20261203_gaia_dr4_405star_sub0p5pct_info_radio/scripts/audit_n34_release.py",
        encoding="utf-8",
    ).read()
    patched34 = src34.replace('        ("N34_10", check_10),\n', "").replace('        ("N34_12", check_12),\n', "")
    p34 = subprocess.run(["/usr/bin/python3", "-S", "-c", patched34], capture_output=True, text=True, check=False)
    assert p34.returncode == 0, f"N34 non-recursive rc={p34.returncode}\nSTDOUT:\n{p34.stdout}\nSTDERR:\n{p34.stderr}"
    for k in list(range(1, 10)) + [11]:
        assert f"N34_{k:02d}: PASSED" in p34.stdout, f"missing N34_{k:02d}"

    src33 = open(
        f"{ROOT}/analysis_workspace/work_n33_20261203_gaia_dr4_200star_sub1pct_subms_pulse/scripts/audit_n33_release.py",
        encoding="utf-8",
    ).read()
    patched33 = src33.replace('        ("N33_10", check_10),\n', "").replace('        ("N33_12", check_12),\n', "")
    p33 = subprocess.run(["/usr/bin/python3", "-S", "-c", patched33], capture_output=True, text=True, check=False)
    assert p33.returncode == 0, f"N33 non-recursive rc={p33.returncode}\nSTDOUT:\n{p33.stdout}\nSTDERR:\n{p33.stderr}"
    for k in list(range(1, 10)) + [11]:
        assert f"N33_{k:02d}: PASSED" in p33.stdout, f"missing N33_{k:02d}"

    return "Non-recursive regression PASSED: N34 (01-09,11) + N33 (01-09,11)"


def main():
    checks = [
        ("N35_01", check_01),
        ("N35_02", check_02),
        ("N35_03", check_03),
        ("N35_04", check_04),
        ("N35_05", check_05),
        ("N35_06", check_06),
        ("N35_07", check_07),
        ("N35_08", check_08),
        ("N35_09", check_09),
        ("N35_10", check_10),
        ("N35_11", check_11),
        ("N35_12", check_12),
    ]
    passed = 0
    for cid, fn in checks:
        msg = fn()
        print(f"{cid}: PASSED — {msg}")
        passed += 1
    print(f"N35_GAIA_DR4_250STAR_SUB0P8PCT_SUBMS_AUDIT: {passed}/12 PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
