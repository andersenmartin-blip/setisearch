#!/usr/bin/env python3
"""Pure-stdlib (/usr/bin/python3 -S) post-push release audit for Spor N36 (N35A)."""
import csv
import hashlib
import json
import math
import os
import subprocess
import zipfile

ROOT = "/home/martin/SETI_Fortsaettelse_2026-11-14"
WS36 = f"{ROOT}/analysis_workspace/work_n36_20261204_gbt_cxband_4_11ghz_tess_exoplanet_radio"
INP36 = f"{ROOT}/inputs_n36_20261204"
GIT36 = f"{ROOT}/setisearch/progress/2026-12-04-n36-gbt-cxband-4-11ghz-tess-exoplanet-radio"
ZIP36 = f"{ROOT}/archives_n36/SETI_N36_GBT_CXBAND_4_11GHZ_TESS_EXOPLANET_RADIO_2026-12-04.zip"

PRIOR_FINE_CATALOGS = [
    f"{ROOT}/analysis_workspace/work_n11_20261126_info_radio_seti/results/N11A_23STAR_CALIBRATION_CATALOG.csv",
    f"{ROOT}/analysis_workspace/work_n13_20261127_real_10star_info_radio_seti/results/N13_10STAR_INFOTRACK_CATALOG.csv",
    f"{ROOT}/analysis_workspace/work_n22_20261129_100star_waterhole_info_radio/results/N22_67STAR_WATERHOLE_CATALOG.csv",
    f"{ROOT}/analysis_workspace/work_n25_20261130_sband_dsn_ras_etz_info_radio/results/N25_30STAR_SBAND_ETZ_CATALOG.csv",
    f"{ROOT}/analysis_workspace/work_n26_20261130_parkes_southern_sband_info_radio/results/N26_25STAR_PARKES_SBAND_CATALOG.csv",
    f"{ROOT}/analysis_workspace/work_n28_20261201_205star_sub1pct_sband_info_radio/results/N28_50STAR_SBAND_CATALOG.csv",
    f"{ROOT}/analysis_workspace/work_n30_20261201_255star_etz_sband_info_radio/results/N30_50STAR_ETZ_SBAND_CATALOG.csv",
    f"{ROOT}/analysis_workspace/work_n31_20261202_gaia_dr4_day0_305star_info_radio/results/N31_50STAR_DR4_LS_CATALOG.csv",
    f"{ROOT}/analysis_workspace/work_n34_20261203_gaia_dr4_405star_sub0p5pct_info_radio/results/N34_100STAR_DR4_LS_CATALOG.csv",
]

EXPECTED_FIGS = [
    "fig_n36_01_cxband_4ch_benchmark.png",
    "fig_n36_02_on_off_diagnostic_4ch.png",
    "fig_n36_03_cxband_tess_sky_and_schelling.png",
    "fig_n36_04_431star_lscx_prevalence.png",
    "fig_n36_05_stage3_tail_audit_and_rfi.png",
    "fig_n36_06_cutouts_and_eirp_cx.png",
]

MAIN_REPORT_COPIES = [
    f"{WS36}/reports/N36_GBT_CXBAND_4_11GHZ_RAPPORT.md",
    f"{WS36}/RESULTS_REPORT.md",
    f"{GIT36}/RESULTS_REPORT.md",
    f"{ROOT}/reports/N36_GBT_CXBAND_4_11GHZ_RAPPORT.md",
    f"{ROOT}/setisearch/docs/N36_GBT_CXBAND_4_11GHZ_REPORT.md",
]

AUX_REPORTS = [
    f"{WS36}/reports/N36_VERIFIKATIONSLOG.md",
    f"{WS36}/reports/N36_GENOPTAGELSESPLAN.md",
    f"{ROOT}/FORTSAET_FRA_N36_GBT_CXBAND_4_11GHZ_TESS_EXOPLANET_RADIO.md",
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
    for base in (WS36, INP36, GIT36):
        for dp, dns, fns in os.walk(base):
            assert "checkpoints" not in dns, f"stray checkpoints in {dp}"
            for fn in fns:
                low = fn.lower()
                assert not low.startswith("dry_"), f"stray dry file {dp}/{fn}"
                assert not low.endswith((".h5", ".hdf5", ".npy", ".tmp")), f"forbidden binary {dp}/{fn}"
    return "0 .h5/.hdf5/.npy/.tmp, 0 dry_*, 0 checkpoints across WS36/INP36/GIT36"


def check_02():
    ml = json.load(open(f"{WS36}/METHOD_LOCK.json"))
    il = json.load(open(f"{WS36}/IMPLEMENTATION_LOCK.json"))
    s2 = json.load(open(f"{WS36}/results/N36_ANALYZER_SUMMARY.json"))
    s3 = json.load(open(f"{WS36}/results/N36_STAGE3_SUMMARY.json"))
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
    man = json.load(open(f"{INP36}/n36_gbt_cxband_46cadence_manifest.json"))
    cads = man["cadences"]
    assert len(cads) == 46
    assert sum(1 for c in cads if c["band_family"] == "GBT_C") == 21
    assert sum(1 for c in cads if c["band_family"] == "GBT_X") == 25
    assert sum(len(c["scans"]) for c in cads) == 276
    stars = {c["star"] for c in cads}
    assert len(stars) == 26
    for c in cads:
        assert len(c["scans"]) == 6
        assert float(c["dist_pc"]) > 0.0 and c["gaia_release"] == "Gaia DR4"

    prior_pts = []
    prior_stars = set()
    for cp in PRIOR_FINE_CATALOGS:
        with open(cp, encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                prior_stars.add(r["star"])
                prior_pts.append((r["star"], float(r["ra_deg"]), float(r["dec_deg"])))
    assert len(prior_stars) == 405
    assert not (stars & prior_stars)
    min_prior = min(
        ang_sep_arcsec(c["ra_deg"], c["dec_deg"], ra_p, dec_p)
        for c in cads for _, ra_p, dec_p in prior_pts
    )
    assert min_prior >= 300.0
    return f"46 cadences (21 C + 25 X), 26 unique TESS stars (26/26 Gaia DR4), 276 scans, min_prior_405={min_prior:.2f}\""


def check_04():
    cad = list(csv.DictReader(open(f"{WS36}/results/N36_CADENCE_SUMMARY.csv", encoding="utf-8")))
    cat = list(csv.DictReader(open(f"{WS36}/results/N36_26STAR_46CADENCE_CXBAND_CATALOG.csv", encoding="utf-8")))
    blk = list(csv.DictReader(open(f"{WS36}/results/N36_BLOCK_DIAGNOSTICS.csv", encoding="utf-8")))
    inj = list(csv.DictReader(open(f"{WS36}/results/N36_INJECTION_BENCHMARK.csv", encoding="utf-8")))
    trg = list(csv.DictReader(open(f"{WS36}/results/N36_STAGE2_TRIGGERS.csv", encoding="utf-8")))
    vet = list(csv.DictReader(open(f"{WS36}/results/N36_STAGE3_FORENSIC_VETTING.csv", encoding="utf-8")))
    tail = list(csv.DictReader(open(f"{WS36}/results/N36_SUBGATE_TAIL_AUDIT.csv", encoding="utf-8")))
    coh = list(csv.DictReader(open(f"{WS36}/results/N36_PREVALENCE_COHORTS.csv", encoding="utf-8")))
    assert len(cad) == 46 and len(cat) == 46
    assert len({r["star"] for r in cat}) == 26
    assert len(blk) == 5824 and len(inj) == 2000 and len(trg) == 0
    assert len(vet) == 16 and len(tail) == 16 and len(coh) == 9
    npz_p = f"{WS36}/results/n36_cutouts.npz"
    with zipfile.ZipFile(npz_p, "r") as zf:
        assert zf.testzip() is None
        assert len(zf.namelist()) >= 100
    return "CSVs exact (46 cad, 26 stars, 5824 blk, 2000 trials, 0 trig, 16 tails, 9 cohorts) + cutouts NPZ intact"


def check_05():
    s2 = json.load(open(f"{WS36}/results/N36_ANALYZER_SUMMARY.json"))
    inj = s2["injections"]
    assert abs(inj["G1_recall_pct"] - 91.50) < 0.01
    assert abs(inj["G2_recall_pct"] - 99.75) < 0.01
    assert abs(inj["G3_recall_pct"] - 98.75) < 0.01
    assert abs(inj["G4_recall_pct"] - 98.00) < 0.01
    assert abs(inj["mean_signal_recall_pct"] - 97.00) < 0.01
    assert inj["null_noise_fpr_pct"] == 0.0
    assert inj["classical_1bin_completeness_pct"] == 0.0
    return "Benchmark: 97.00% mean recall (G1=91.50%, G2=99.75%, G3=98.75%, G4=98.00%), 0.00% null FPR, 0.0% classical"


def check_06():
    s2 = json.load(open(f"{WS36}/results/N36_ANALYZER_SUMMARY.json"))
    s3 = json.load(open(f"{WS36}/results/N36_STAGE3_SUMMARY.json"))
    assert s2["stage2_triggers_total"] == 0 and s3["stage2_triggers_total"] == 0
    assert s3["unresolved_eti_count"] == 0 and s3["subgate_tails_resolved"] == 16
    vet = list(csv.DictReader(open(f"{WS36}/results/N36_STAGE3_FORENSIC_VETTING.csv", encoding="utf-8")))
    assert len(vet) == 16
    for r in vet:
        assert r["verdict"] == "SUB_GATE_TAIL" and int(r["unresolved_eti"]) == 0
        assert float(r["on_2nd_score"]) < float(r["gate_threshold"])
    assert s2["mean_rfi_5sig_pct_overall"] < 0.05
    return f"Stage 3 verified: 0 Stage 2 triggers, 16/16 tails below gates -> 0 ETI, RFI mean={s2['mean_rfi_5sig_pct_overall']:.4f}%"


def check_07():
    s3 = json.load(open(f"{WS36}/results/N36_STAGE3_SUMMARY.json"))
    cs = s3["cohorts"]
    expected = {
        "N36_GBT_C_21STAR_EFF": (21, 20.37),
        "N36_GBT_X_25STAR_EFF": (25, 24.25),
        "N36_DUAL_CX_20STAR_EFF": (20, 19.40),
        "N36_ALL_CX_26STAR_EFF": (26, 25.22),
        "N36_BLOCKS_5824_EFF": (5824, 5649.28),
        "COMBINED_ALLSKY_EXO_FINE_EFF": (163, 157.809),
        "COMBINED_ALLSKY_LSCX_431STAR_RAW": (431, 431.0),
        "COMBINED_ALLSKY_LSCX_431STAR_EFF": (431, 413.733),
        "COMBINED_ALLSKY_51264BLOCKS_EFF": (51264, 49455.578),
    }
    assert set(cs.keys()) == set(expected.keys())
    for k, (nr, ne) in expected.items():
        row = cs[k]
        assert int(row["n_raw"]) == nr and abs(float(row["n_eff"]) - ne) < 0.01
        assert int(row["k_unresolved"]) == 0
        jf = jeffreys_f95_pct_zero_k(float(row["n_eff"]))
        uf = uniform_f95_pct_zero_k(float(row["n_eff"]))
        assert abs(jf - float(row["jeffreys_f95_pct"])) < 0.0005, (k, jf, row["jeffreys_f95_pct"])
        assert abs(uf - float(row["uniform_f95_pct"])) < 0.0005, (k, uf, row["uniform_f95_pct"])
    assert cs["COMBINED_ALLSKY_LSCX_431STAR_EFF"]["jeffreys_f95_pct"] < 0.50
    return (
        f"9/9 Beta-PPF cohorts exact: 431-star LSCX={cs['COMBINED_ALLSKY_LSCX_431STAR_EFF']['jeffreys_f95_pct']:.5f}% (<0.50%), "
        f"163 exo={cs['COMBINED_ALLSKY_EXO_FINE_EFF']['jeffreys_f95_pct']:.5f}%, "
        f"51264 blk={cs['COMBINED_ALLSKY_51264BLOCKS_EFF']['jeffreys_f95_pct']:.5f}%"
    )


def check_08():
    vr = json.load(open(f"{WS36}/results/VISUAL_REVIEW_N36.json", encoding="utf-8"))
    assert vr["all_passed"] is True and vr["dpi"] == 300
    revs = vr["figures_reviewed"]
    assert set(revs.keys()) == set(EXPECTED_FIGS)
    for fn in EXPECTED_FIGS:
        p1 = f"{WS36}/figures/{fn}"
        p2 = f"{GIT36}/figures/{fn}"
        assert os.path.isfile(p1) and os.path.isfile(p2)
        sz = os.path.getsize(p1)
        assert sz >= 100_000 and sz == os.path.getsize(p2)
        assert revs[fn]["passed"] is True and revs[fn]["size_bytes"] == sz
    return "6/6 300-DPI PNGs (>100 KB) visually reviewed + WS36==GIT36"


def check_09():
    bodies = []
    for p in MAIN_REPORT_COPIES:
        assert os.path.isfile(p), f"missing report {p}"
        txt = open(p, "r", encoding="utf-8").read()
        for needle in ("0,46289", "431", "51.264", "97,00", "12/12 PASSED"):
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
    for base, store in ((WS36, ws_files), (GIT36, git_files)):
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
    man = json.load(open(f"{WS36}/N36_MANIFEST_SHA256.json"))
    entries = man["files"]
    assert set(entries.keys()) == (set(ws_files.keys()) - {"N36_MANIFEST_SHA256.json"})
    for rel, meta in entries.items():
        assert ws_files[rel][0] == meta["bytes"] and ws_files[rel][1] == meta["sha256"], f"SHA mismatch {rel}"

    cont = json.load(open(f"{ROOT}/SETI_ACTIVE_CONTINUATION.json"))
    assert cont["n36_gbt_cxband_4_11ghz_tess_exoplanet_radio_summary"]["combined_allsky_lscx_stars_total"] == 431
    assert "42. Spor N36" in open(f"{ROOT}/setisearch/README.md", encoding="utf-8").read()
    assert "53. **Spor N36" in open(f"{ROOT}/setisearch/CONTINUE_SETI.md", encoding="utf-8").read()
    st = subprocess.run(["git", "-C", f"{ROOT}/setisearch", "status", "--porcelain"], capture_output=True, text=True, check=True)
    assert st.stdout.strip() == "", f"dirty git working tree:\n{st.stdout}"
    loc = subprocess.run(["git", "-C", f"{ROOT}/setisearch", "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
    rem = subprocess.run(["git", "-C", f"{ROOT}/setisearch", "rev-parse", "origin/main"], capture_output=True, text=True, check=True).stdout.strip()
    assert loc == rem, f"HEAD {loc} != origin/main {rem}"
    return f"WS36==GIT36 ({len(ws_files)} files), SHA256 manifest exact, git clean & synced @ {loc[:12]}"


def check_11():
    assert os.path.isfile(ZIP36), f"missing {ZIP36}"
    with zipfile.ZipFile(ZIP36, "r") as zf:
        bad = zf.testzip()
        assert bad is None, f"corrupt member {bad}"
        names = zf.namelist()
        for n in names:
            assert not n.lower().endswith((".h5", ".hdf5", ".npy", ".tmp"))
        for req in ("N36_ANALYZER_SUMMARY.json", "N36_STAGE3_SUMMARY.json", "RESULTS_REPORT.md", "N36_MANIFEST_SHA256.json", "n36_gbt_cxband_46cadence_manifest.json"):
            assert any(n.endswith(req) for n in names), f"zip missing {req}"
    return f"ZIP intact ({os.path.getsize(ZIP36)} B, {len(names)} members, 0 .h5/.hdf5/.npy)"


def check_12():
    src35 = open(
        f"{ROOT}/analysis_workspace/work_n35_20261203_gaia_dr4_250star_sub0p8pct_subms_pulse/scripts/audit_n35_release.py",
        encoding="utf-8",
    ).read()
    patched35 = src35.replace('        ("N35_10", check_10),\n', "").replace('        ("N35_12", check_12),\n', "")
    p35 = subprocess.run(["/usr/bin/python3", "-S", "-c", patched35], capture_output=True, text=True, check=False)
    assert p35.returncode == 0, f"N35 non-recursive rc={p35.returncode}\nSTDOUT:\n{p35.stdout}\nSTDERR:\n{p35.stderr}"
    for k in list(range(1, 10)) + [11]:
        assert f"N35_{k:02d}: PASSED" in p35.stdout, f"missing N35_{k:02d}"

    src34 = open(
        f"{ROOT}/analysis_workspace/work_n34_20261203_gaia_dr4_405star_sub0p5pct_info_radio/scripts/audit_n34_release.py",
        encoding="utf-8",
    ).read()
    patched34 = src34.replace('        ("N34_10", check_10),\n', "").replace('        ("N34_12", check_12),\n', "")
    p34 = subprocess.run(["/usr/bin/python3", "-S", "-c", patched34], capture_output=True, text=True, check=False)
    assert p34.returncode == 0, f"N34 non-recursive rc={p34.returncode}\nSTDOUT:\n{p34.stdout}\nSTDERR:\n{p34.stderr}"
    for k in list(range(1, 10)) + [11]:
        assert f"N34_{k:02d}: PASSED" in p34.stdout, f"missing N34_{k:02d}"

    return "Non-recursive regression PASSED: N35 (01-09,11) + N34 (01-09,11)"


def main():
    checks = [
        ("N36_01", check_01),
        ("N36_02", check_02),
        ("N36_03", check_03),
        ("N36_04", check_04),
        ("N36_05", check_05),
        ("N36_06", check_06),
        ("N36_07", check_07),
        ("N36_08", check_08),
        ("N36_09", check_09),
        ("N36_10", check_10),
        ("N36_11", check_11),
        ("N36_12", check_12),
    ]
    passed = 0
    for cid, fn in checks:
        msg = fn()
        passed += 1
        print(f"{cid}: PASSED — {msg}")
    print(f"N36_GBT_CXBAND_4_11GHZ_AUDIT: {passed}/{len(checks)} PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
