#!/usr/bin/env python3
"""Pure-stdlib (/usr/bin/python3 -S) post-push release audit for Spor N37."""
import csv
import hashlib
import json
import math
import os
import subprocess
import zipfile

ROOT = "/home/martin/SETI_Fortsaettelse_2026-11-14"
WS37 = f"{ROOT}/analysis_workspace/work_n37_20261204_gbt_cxband_4_11ghz_subms_info_pulse"
INP37 = f"{ROOT}/inputs_n37_20261204"
GIT37 = f"{ROOT}/setisearch/progress/2026-12-04-n37-gbt-cxband-4-11ghz-subms-info-pulse"
ZIP37 = f"{ROOT}/archives_n37/SETI_N37_GBT_CXBAND_4_11GHZ_SUBMS_INFO_PULSE_2026-12-04.zip"

PRIOR_SUBMS_CATALOGS = [
    f"{ROOT}/analysis_workspace/work_n23_20261130_subms_wideband_info_pulse_seti/results/N23_50STAR_SUBMS_CATALOG.csv",
    f"{ROOT}/analysis_workspace/work_n27_20261130_parkes_southern_subms_exoplanet_pulse/results/N27_25STAR_PARKES_SUBMS_CATALOG.csv",
    f"{ROOT}/analysis_workspace/work_n29_20261201_100star_sub2pct_subms_pulse/results/N29_25STAR_GBT_SUBMS_CATALOG.csv",
    f"{ROOT}/analysis_workspace/work_n32_20261203_gaia_dr4_150star_subms_pulse/results/N32_50STAR_DR4_SUBMS_CATALOG.csv",
    f"{ROOT}/analysis_workspace/work_n33_20261203_gaia_dr4_200star_sub1pct_subms_pulse/results/N33_50STAR_DR4_SUBMS_CATALOG.csv",
    f"{ROOT}/analysis_workspace/work_n35_20261203_gaia_dr4_250star_sub0p8pct_subms_pulse/results/N35_50STAR_DR4_SUBMS_CATALOG.csv",
]

EXPECTED_FIGS = [
    "fig_n37_01_cxband_subms_4ch_benchmark.png",
    "fig_n37_02_on_off_diagnostic_4ch.png",
    "fig_n37_03_276star_lscx_subms_sky_and_bands.png",
    "fig_n37_04_276star_lscx_subms_prevalence.png",
    "fig_n37_05_stage3_forensics_and_rfi.png",
    "fig_n37_06_pulse_cutouts_and_eiso_cx.png",
]

MAIN_REPORT_COPIES = [
    f"{WS37}/reports/N37_GBT_CXBAND_SUBMS_RAPPORT.md",
    f"{WS37}/RESULTS_REPORT.md",
    f"{GIT37}/RESULTS_REPORT.md",
    f"{ROOT}/reports/N37_GBT_CXBAND_SUBMS_RAPPORT.md",
    f"{ROOT}/setisearch/docs/N37_GBT_CXBAND_SUBMS_REPORT.md",
]

AUX_REPORTS = [
    f"{WS37}/reports/N37_VERIFIKATIONSLOG.md",
    f"{WS37}/reports/N37_GENOPTAGELSESPLAN.md",
    f"{ROOT}/FORTSAET_FRA_N37_GBT_CXBAND_4_11GHZ_SUBMS_INFO_PULSE.md",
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
    for base in (WS37, INP37, GIT37):
        for dp, dns, fns in os.walk(base):
            assert "checkpoints" not in dns, f"stray checkpoints in {dp}"
            for fn in fns:
                low = fn.lower()
                assert not low.startswith("dry_"), f"stray dry file {dp}/{fn}"
                assert not low.endswith((".h5", ".hdf5", ".npy", ".tmp")), f"forbidden binary {dp}/{fn}"
    return "0 .h5/.hdf5/.npy/.tmp, 0 dry_*, 0 checkpoints across WS37/INP37/GIT37"


def check_02():
    ml = json.load(open(f"{WS37}/METHOD_LOCK.json"))
    il = json.load(open(f"{WS37}/IMPLEMENTATION_LOCK.json"))
    s2 = json.load(open(f"{WS37}/results/N37_SUBMS_SUMMARY.json"))
    s3 = json.load(open(f"{WS37}/results/N37_STAGE3_SUMMARY.json"))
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
    man = json.load(open(f"{INP37}/n37_gbt_cxband_46cadence_subms_manifest.json"))
    cads = man["cadences"]
    assert len(cads) == 46 and man["unique_stars_count"] == 26 and man["scans_count"] == 276
    assert sum(1 for c in cads if c["band_family"] == "GBT_C") == 21
    assert sum(1 for c in cads if c["band_family"] == "GBT_X") == 25
    assert man["raw_pixels_total"] == 9261023232
    for c in cads:
        assert len(c["scans"]) == 6
        assert float(c["dist_pc"]) > 0.0 and c["gaia_release"] == "Gaia DR4"

    prior_pts = []
    prior_stars = set()
    for cp in PRIOR_SUBMS_CATALOGS:
        with open(cp, encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                prior_stars.add(r["star"])
                prior_pts.append((r["star"], float(r["ra_deg"]), float(r["dec_deg"])))
    assert len(prior_stars) == 250
    n37_stars = {c["star"] for c in cads}
    assert len(n37_stars) == 26 and not (n37_stars & prior_stars)
    min_prior = min(
        ang_sep_arcsec(c["ra_deg"], c["dec_deg"], ra_p, dec_p)
        for c in cads for _, ra_p, dec_p in prior_pts
    )
    assert min_prior >= 300.0
    return f"46 cadences (21 C + 25 X), 26 unique TESS stars, 276 scans (9.26B px), min_prior_250={min_prior:.2f}\""


def check_04():
    cad = list(csv.DictReader(open(f"{WS37}/results/N37_CADENCE_SUMMARY.csv", encoding="utf-8")))
    scn = list(csv.DictReader(open(f"{WS37}/results/N37_SCAN_DIAGNOSTICS.csv", encoding="utf-8")))
    trg = list(csv.DictReader(open(f"{WS37}/results/N37_TRIGGER_LOG.csv", encoding="utf-8")))
    cat = list(csv.DictReader(open(f"{WS37}/results/N37_26STAR_46CADENCE_CXBAND_SUBMS_CATALOG.csv", encoding="utf-8")))
    inj = list(csv.DictReader(open(f"{WS37}/results/N37_INJECTION_BENCHMARK.csv", encoding="utf-8")))
    vet = list(csv.DictReader(open(f"{WS37}/results/N37_STAGE3_FORENSIC_VETTING.csv", encoding="utf-8")))
    tail = list(csv.DictReader(open(f"{WS37}/results/N37_SUBGATE_TAIL_AUDIT.csv", encoding="utf-8")))
    coh = list(csv.DictReader(open(f"{WS37}/results/N37_PREVALENCE_COHORTS.csv", encoding="utf-8")))
    assert len(cad) == 46 and len(cat) == 46 and len({r["star"] for r in cat}) == 26
    assert len(scn) == 276 and len(inj) == 2000 and len(trg) == 1
    assert len(vet) == 17 and len(tail) == 16 and len(coh) == 11
    with zipfile.ZipFile(f"{WS37}/results/n37_pulse_cutouts.npz", "r") as zf:
        assert zf.testzip() is None
        assert len(zf.namelist()) >= 40
    return "CSVs exact (46 cad, 276 scans, 2000 trials, 1 trig, 17 vetting, 16 tails, 11 cohorts) + cutouts NPZ intact"


def check_05():
    s2 = json.load(open(f"{WS37}/results/N37_SUBMS_SUMMARY.json"))
    b = s2["benchmark"]
    assert abs(b["P1_PERIODIC_BEACON_FFT"]["recall_own_pct"] - 97.00) < 0.01
    assert abs(b["P2_DISPERSED_ANTIDISPERSED_PULSE"]["recall_own_pct"] - 98.50) < 0.01
    assert abs(b["P3_SUBBAND_DIGITAL_PACKET"]["recall_own_pct"] - 99.50) < 0.01
    assert abs(b["P4_NONPERIODIC_CODED_PPM_TRAIN"]["recall_own_pct"] - 96.50) < 0.01
    assert abs(b["mean_signal_recall_pct"] - 97.875) < 0.01
    assert b["null_noise_fpr_pct"] == 0.0
    assert b["classical_18s_recall_pct"] == 0.0
    return "Benchmark: 97.875% mean recall (P1=97.0%, P2=98.5%, P3=99.5%, P4=96.5%), 0.00% null FPR, 0.0% classical"


def check_06():
    s2 = json.load(open(f"{WS37}/results/N37_SUBMS_SUMMARY.json"))
    s3 = json.load(open(f"{WS37}/results/N37_STAGE3_SUMMARY.json"))
    rf = json.load(open(f"{WS37}/results/N37_TRIGGER_RAW_FORENSICS.json"))
    assert s2["triggers_total"] == 1 and s3["stage2_triggers_total"] == 1
    assert s3["unresolved_eti_count"] == 0 and s3["subgate_tails_audited"] == 16
    assert len(rf) == 1 and rf[0]["cadence_key"] == "TIC281731203_GBT_C"
    assert rf[0]["verdict"] == "ZERO_DM_CONTINUUM_BLOCK_HIGHPASS_RINGING" and rf[0]["unresolved_eti"] == 0
    assert abs(rf[0]["scans"][0]["p1_z_at_2794_raw"] - 14.24) < 0.1 and rf[0]["scans"][0]["p1_z_at_2794_zdm"] < 2.0
    assert rf[0]["scans"][1]["nohp_p_2794hz"] > rf[0]["scans"][0]["nohp_p_2794hz"]
    assert rf[0]["scans"][3]["valid_bands_6668"] == 0
    vet = list(csv.DictReader(open(f"{WS37}/results/N37_STAGE3_FORENSIC_VETTING.csv", encoding="utf-8")))
    assert len(vet) == 17 and all(int(r["unresolved_eti"]) == 0 for r in vet)
    return "Stage 3 verified: 1/1 trigger (TIC281731203 ZDM-HP ringing) + 16/16 tails -> 0 unresolved ETI"


def check_07():
    s3 = json.load(open(f"{WS37}/results/N37_STAGE3_SUMMARY.json"))
    cs = s3["cohorts"]
    expected = {
        "N37_GBT_C_21STAR_EFF": (21, 20.554),
        "N37_GBT_X_25STAR_EFF": (25, 24.469),
        "N37_DUAL_CX_20STAR_EFF": (20, 19.575),
        "N37_ALL_CX_26STAR_EFF": (26, 25.448),
        "N37_CLEAN_RFI_LE80_EFF": (26, 25.448),
        "COMBINED_NORTH_GBT_201STAR_EFF": (201, 195.970),
        "COMBINED_SOUTH_PARKES_75STAR_EFF": (75, 73.196),
        "COMBINED_ALLSKY_SUBMS_EXO_160STAR_EFF": (160, 155.778),
        "COMBINED_CLEAN_RFI_LE80_266STAR_EFF": (266, 259.356),
        "COMBINED_ALLSKY_SUBMS_276STAR_RAW": (276, 276.000),
        "COMBINED_ALLSKY_SUBMS_276STAR_EFF": (276, 269.165),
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
    assert cs["COMBINED_ALLSKY_SUBMS_276STAR_EFF"]["jeffreys_f95_pct"] < 0.72
    assert cs["COMBINED_NORTH_GBT_201STAR_EFF"]["jeffreys_f95_pct"] < 1.00
    assert cs["COMBINED_ALLSKY_SUBMS_EXO_160STAR_EFF"]["jeffreys_f95_pct"] < 1.25
    return (
        f"11/11 Beta-PPF cohorts exact: 276-star={cs['COMBINED_ALLSKY_SUBMS_276STAR_EFF']['jeffreys_f95_pct']:.5f}% (<0.72%), "
        f"201 GBT={cs['COMBINED_NORTH_GBT_201STAR_EFF']['jeffreys_f95_pct']:.5f}%, "
        f"160 Exo={cs['COMBINED_ALLSKY_SUBMS_EXO_160STAR_EFF']['jeffreys_f95_pct']:.5f}%"
    )


def check_08():
    vr = json.load(open(f"{WS37}/results/VISUAL_REVIEW_N37.json", encoding="utf-8"))
    assert vr["all_passed"] is True and vr["dpi"] == 300
    revs = vr["figures_reviewed"]
    assert set(revs.keys()) == set(EXPECTED_FIGS)
    for fn in EXPECTED_FIGS:
        p1 = f"{WS37}/figures/{fn}"
        p2 = f"{GIT37}/figures/{fn}"
        assert os.path.isfile(p1) and os.path.isfile(p2)
        sz = os.path.getsize(p1)
        assert sz >= 100_000 and sz == os.path.getsize(p2)
        assert revs[fn]["passed"] is True and revs[fn]["size_bytes"] == sz
    return "6/6 300-DPI PNGs (>100 KB) visually reviewed + WS37==GIT37"


def check_09():
    bodies = []
    for p in MAIN_REPORT_COPIES:
        assert os.path.isfile(p), f"missing report {p}"
        txt = open(p, "r", encoding="utf-8").read()
        for needle in ("0,71039", "276", "TIC281731203_GBT_C", "97,875", "12/12 PASSED"):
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
    for base, store in ((WS37, ws_files), (GIT37, git_files)):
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
    man = json.load(open(f"{WS37}/N37_MANIFEST_SHA256.json"))
    entries = man["files"]
    assert set(entries.keys()) == (set(ws_files.keys()) - {"N37_MANIFEST_SHA256.json"})
    for rel, meta in entries.items():
        assert ws_files[rel][0] == meta["bytes"] and ws_files[rel][1] == meta["sha256"], f"SHA mismatch {rel}"

    cont = json.load(open(f"{ROOT}/SETI_ACTIVE_CONTINUATION.json"))
    assert cont["n37_gbt_cxband_4_11ghz_subms_info_pulse_summary"]["combined_allsky_subms_stars_total"] == 276
    assert "43. Spor N37" in open(f"{ROOT}/setisearch/README.md", encoding="utf-8").read()
    assert "54. **Spor N37" in open(f"{ROOT}/setisearch/CONTINUE_SETI.md", encoding="utf-8").read()
    st = subprocess.run(["git", "-C", f"{ROOT}/setisearch", "status", "--porcelain"], capture_output=True, text=True, check=True)
    assert st.stdout.strip() == "", f"dirty git working tree:\n{st.stdout}"
    loc = subprocess.run(["git", "-C", f"{ROOT}/setisearch", "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
    rem = subprocess.run(["git", "-C", f"{ROOT}/setisearch", "rev-parse", "origin/main"], capture_output=True, text=True, check=True).stdout.strip()
    assert loc == rem, f"HEAD {loc} != origin/main {rem}"
    return f"WS37==GIT37 ({len(ws_files)} files), SHA256 manifest exact, git clean & synced @ {loc[:12]}"


def check_11():
    assert os.path.isfile(ZIP37), f"missing {ZIP37}"
    with zipfile.ZipFile(ZIP37, "r") as zf:
        bad = zf.testzip()
        assert bad is None, f"corrupt member {bad}"
        names = zf.namelist()
        for n in names:
            assert not n.lower().endswith((".h5", ".hdf5", ".npy", ".tmp"))
        for req in ("N37_SUBMS_SUMMARY.json", "N37_STAGE3_SUMMARY.json", "N37_TRIGGER_RAW_FORENSICS.json", "RESULTS_REPORT.md", "N37_MANIFEST_SHA256.json", "n37_gbt_cxband_46cadence_subms_manifest.json"):
            assert any(n.endswith(req) for n in names), f"zip missing {req}"
    return f"ZIP intact ({os.path.getsize(ZIP37)} B, {len(names)} members, 0 .h5/.hdf5/.npy)"


def check_12():
    src36 = open(
        f"{ROOT}/analysis_workspace/work_n36_20261204_gbt_cxband_4_11ghz_tess_exoplanet_radio/scripts/audit_n36_release.py",
        encoding="utf-8",
    ).read()
    patched36 = src36.replace('        ("N36_10", check_10),\n', "").replace('        ("N36_12", check_12),\n', "")
    p36 = subprocess.run(["/usr/bin/python3", "-S", "-c", patched36], capture_output=True, text=True, check=False)
    assert p36.returncode == 0, f"N36 non-recursive rc={p36.returncode}\nSTDOUT:\n{p36.stdout}\nSTDERR:\n{p36.stderr}"
    for k in list(range(1, 10)) + [11]:
        assert f"N36_{k:02d}: PASSED" in p36.stdout, f"missing N36_{k:02d}"

    src35 = open(
        f"{ROOT}/analysis_workspace/work_n35_20261203_gaia_dr4_250star_sub0p8pct_subms_pulse/scripts/audit_n35_release.py",
        encoding="utf-8",
    ).read()
    patched35 = src35.replace('        ("N35_10", check_10),\n', "").replace('        ("N35_12", check_12),\n', "")
    p35 = subprocess.run(["/usr/bin/python3", "-S", "-c", patched35], capture_output=True, text=True, check=False)
    assert p35.returncode == 0, f"N35 non-recursive rc={p35.returncode}\nSTDOUT:\n{p35.stdout}\nSTDERR:\n{p35.stderr}"
    for k in list(range(1, 10)) + [11]:
        assert f"N35_{k:02d}: PASSED" in p35.stdout, f"missing N35_{k:02d}"

    return "Non-recursive regression PASSED: N36 (01-09,11) + N35 (01-09,11)"


def main():
    checks = [
        ("N37_01", check_01),
        ("N37_02", check_02),
        ("N37_03", check_03),
        ("N37_04", check_04),
        ("N37_05", check_05),
        ("N37_06", check_06),
        ("N37_07", check_07),
        ("N37_08", check_08),
        ("N37_09", check_09),
        ("N37_10", check_10),
        ("N37_11", check_11),
        ("N37_12", check_12),
    ]
    passed = 0
    for cid, fn in checks:
        msg = fn()
        passed += 1
        print(f"{cid}: PASSED — {msg}")
    print(f"N37_GBT_CXBAND_SUBMS_AUDIT: {passed}/{len(checks)} PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
