#!/usr/bin/env python3
"""Pure-stdlib (/usr/bin/python3 -S) independent verification audit for Spor N39:
SPOR_N39_GAIA_DR4_500STAR_SUB0P4PCT_LSCX_INFO_RADIO_SETI.
Prints `N39_500STAR_LSCX_AUDIT: 12/12 PASSED` on full pass.
"""
import csv
import datetime
import hashlib
import json
import math
import os
import subprocess
import sys
import zipfile

ROOT = "/home/martin/SETI_Fortsaettelse_2026-11-14"
WS39 = f"{ROOT}/analysis_workspace/work_n39_20261204_gaia_dr4_500star_sub0p4pct_lscx_info_radio"
INP39 = f"{ROOT}/inputs_n39_20261204"
GIT39 = f"{ROOT}/setisearch/progress/2026-12-04-n39-gaia-dr4-500star-sub0p4pct-lscx-info-radio"
ZIP39 = f"{ROOT}/archives_n39/SETI_N39_GAIA_DR4_500STAR_SUB0P4PCT_LSCX_INFO_RADIO_2026-12-04.zip"

PRIOR_MANIFESTS = [
    f"{ROOT}/inputs_n11a_20261128/n11a_waterhole_manifest.json",
    f"{ROOT}/inputs_n13_20261128/n13_waterhole_manifest.json",
    f"{ROOT}/inputs_n22_20261129/n22_cadence_manifest.json",
    f"{ROOT}/inputs_n25_20261130/n25_sband_manifest.json",
    f"{ROOT}/inputs_n26_20261130/n26_parkes_manifest.json",
    f"{ROOT}/inputs_n28_20261201/n28_sband_manifest.json",
    f"{ROOT}/inputs_n30_20261201/n30_sband_manifest.json",
    f"{ROOT}/inputs_n31_20261202/n31_dr4_50star_fine_manifest.json",
    f"{ROOT}/inputs_n34_20261203/n34_dr4_100star_fine_manifest.json",
    f"{ROOT}/inputs_n36_20261204/n36_gbt_cxband_46cadence_manifest.json",
]

MAIN_REPORT_COPIES = [
    f"{WS39}/reports/N39_500STAR_SUB0P4PCT_LSCX_RADIO_RAPPORT.md",
    f"{WS39}/RESULTS_REPORT.md",
    f"{GIT39}/RESULTS_REPORT.md",
    f"{ROOT}/setisearch/docs/N39_500STAR_SUB0P4PCT_LSCX_RADIO_REPORT.md",
    f"{ROOT}/reports/N39_500STAR_SUB0P4PCT_LSCX_RADIO_RAPPORT.md",
]

AUX_REPORTS = [
    f"{WS39}/reports/N39_VERIFIKATIONSLOG.md",
    f"{WS39}/reports/N39_GENOPTAGELSESPLAN.md",
    f"{ROOT}/FORTSAET_FRA_N39_GAIA_DR4_500STAR_SUB0P4PCT_LSCX_INFO_RADIO.md",
]

EXPECTED_FIGS = [
    "fig_n39_01_4ch_benchmark_2000trials.png",
    "fig_n39_02_6window_rfi_quietness.png",
    "fig_n39_03_69star_g1_g4_on_vs_off.png",
    "fig_n39_04_allsky_500star_dr4_sky_map.png",
    "fig_n39_05_sub0p4pct_500star_f95.png",
    "fig_n39_06_dynamic_spectra_cutouts.png",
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


def _beta_cf(x, a, b):
    qab, qap, qam = a + b, a + 1.0, a - 1.0
    c = 1.0
    d = 1.0 - qab * x / qap
    if abs(d) < 1e-30:
        d = 1e-30
    d = 1.0 / d
    h = d
    for m in range(1, 250):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        c = 1.0 + aa / c
        d = 1.0 / (d if abs(d) > 1e-30 else 1e-30)
        h *= d * (c if abs(c) > 1e-30 else 1e-30)
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        c = 1.0 + aa / c
        d = 1.0 / (d if abs(d) > 1e-30 else 1e-30)
        dl = d * (c if abs(c) > 1e-30 else 1e-30)
        h *= dl
        if abs(dl - 1.0) < 1e-12:
            break
    return h


def _beta_cdf(x, a, b):
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    bt = math.exp(math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log(1.0 - x))
    if x < (a + 1.0) / (a + b + 2.0):
        return bt * _beta_cf(x, a, b) / a
    return 1.0 - bt * _beta_cf(1.0 - x, b, a) / b


def exact_beta_ppf_pct(q, a, b):
    lo, hi = 0.0, 1.0
    for _ in range(70):
        mid = 0.5 * (lo + hi)
        if _beta_cdf(mid, a, b) < q:
            lo = mid
        else:
            hi = mid
    return 100.0 * 0.5 * (lo + hi)


def run_check(name, fn):
    try:
        detail = fn()
        print(f"{name}: PASSED ({detail})")
        return True
    except Exception as exc:
        print(f"{name}: FAILED ({type(exc).__name__}: {exc})")
        return False


def check_01():
    mlock = json.load(open(f"{WS39}/METHOD_LOCK.json"))
    ilock = json.load(open(f"{WS39}/IMPLEMENTATION_LOCK.json"))
    assert mlock["prospective_blind_lock"] is True
    assert mlock["zero_forced_negatives"] is True
    assert len(ilock["files"]) == 3
    for key, meta in ilock["files"].items():
        p = meta["path"]
        assert os.path.isfile(p), f"missing locked file {p}"
        assert os.path.getsize(p) == meta["bytes"], f"size mismatch {key}"
        assert sha256_file(p) == meta["sha256"], f"sha256 mismatch {key}"
    return f"3/3 locked scripts exact SHA-256 + size match (sealed_utc={ilock['sealed_utc']})"


def check_02():
    mlock = json.load(open(f"{WS39}/METHOD_LOCK.json"))
    ilock = json.load(open(f"{WS39}/IMPLEMENTATION_LOCK.json"))
    s2 = json.load(open(f"{WS39}/results/N39_ANALYZER_SUMMARY.json"))
    s3 = json.load(open(f"{WS39}/results/N39_STAGE3_SUMMARY.json"))
    assert mlock["locked_utc"] == ilock["sealed_utc"]
    dt_seal = datetime.datetime.fromisoformat(ilock["sealed_utc"])
    dt_s2 = datetime.datetime.fromisoformat(s2["completed_utc"])
    dt_s3 = datetime.datetime.fromisoformat(s3["completed_utc"])
    assert dt_seal < dt_s2 < dt_s3, f"order violation: {dt_seal} < {dt_s2} < {dt_s3}"
    return f"locked==sealed={ilock['sealed_utc']} < s2={s2['completed_utc']} < s3={s3['completed_utc']}"


def check_03():
    assert not os.path.exists(f"{ROOT}/setisearch/reports"), "setisearch/reports must NEVER exist!"
    bad = []
    for root_dir in (WS39, INP39, GIT39, f"{ROOT}/archives_n39"):
        for dp, dns, fns in os.walk(root_dir):
            for d in dns:
                if d in ("checkpoints",) or d.startswith("dry_"):
                    bad.append(os.path.join(dp, d))
            for fn in fns:
                low = fn.lower()
                if low.endswith((".h5", ".hdf5", ".npy", ".tmp")) or low.startswith(("dry_", "ckpt_")):
                    bad.append(os.path.join(dp, fn))
    assert not bad, f"hygiene violations: {bad}"
    return "0 .h5/.hdf5/.npy/.tmp/checkpoints/dry_*, setisearch/reports absent"


def check_04():
    man = json.load(open(f"{INP39}/n39_dr4_69star_fine_manifest.json"))
    cads = man["cadences"]
    assert len(cads) == 69 and man["stars_count"] == 69
    assert man["scans_count"] == 414 and man["blocks_total"] == 8832
    assert man["band_counts"]["PARKES_S"] == 28
    assert man["band_counts"]["GBT_L"] + man["band_counts"]["GBT_S"] == 41
    assert man["min_beam_separation_arcsec"] >= 300.0
    assert man["min_sep_from_prior_431_arcsec"] >= 300.0
    n39_stars = {c["star"] for c in cads}
    n39_dr3 = {str(c["dr3_source_id"]) for c in cads if c.get("dr3_source_id")}
    assert len(n39_stars) == 69 and sum(len(c["scans"]) for c in cads) == 414

    prior_stars = set()
    prior_dr3 = set()
    for p in PRIOR_MANIFESTS:
        pm = json.load(open(p))
        for pc in pm["cadences"]:
            nm = pc.get("star") or pc.get("target")
            assert nm
            prior_stars.add(nm)
            if pc.get("dr3_source_id"):
                prior_dr3.add(str(pc["dr3_source_id"]))
    assert len(prior_stars) == 431, f"expected 431 prior fine stars, got {len(prior_stars)}"
    assert len(n39_stars & prior_stars) == 0, f"overlap: {n39_stars & prior_stars}"
    assert len(n39_dr3 & prior_dr3) == 0, f"dr3 overlap: {n39_dr3 & prior_dr3}"
    return f"69 unique stars (Parkes_S=28, GBT={41}), 414 scans, 8832 blocks, 0 overlap vs 431 prior"


def check_05():
    s2 = json.load(open(f"{WS39}/results/N39_ANALYZER_SUMMARY.json"))
    assert s2["stars_analyzed"] == 69 and s2["scans_analyzed"] == 414
    assert s2["blocks_clean_total"] == 8832
    assert s2["combined_allsky_lscx_stars_total"] == 500
    assert s2["combined_allsky_lscx_scans_total"] == 3120
    assert s2["combined_allsky_lscx_blocks_total"] == 60096
    bmk = s2["benchmark"]
    assert bmk["total_trials"] == 2000 and bmk["trials_per_morphology"] == 400
    assert bmk["mean_4ch_recall_pct"] >= 94.0
    assert bmk["null_noise_fpr_pct"] == 0.0
    assert bmk["classical_1bin_completeness_pct"] == 0.0
    for m_name, m_val in bmk["per_morphology"].items():
        if m_name == "NULL_NOISE_FPR":
            assert m_val["n39_recall_pct"] == 0.0
        else:
            assert m_val["classical_1bin_pct"] == 0.0
            assert m_val["n39_recall_pct"] >= 85.0
    return f"2000 trials: mean_recall={bmk['mean_4ch_recall_pct']:.2f}%, null_fpr=0.00%, classical=0.00%"


def check_06():
    s3b_path = f"{WS39}/results/N39_STAGE3B_RAW_FORENSICS.json"
    assert os.path.isfile(s3b_path), "missing N39_STAGE3B_RAW_FORENSICS.json"
    s3 = json.load(open(f"{WS39}/results/N39_STAGE3_SUMMARY.json"))
    assert s3["subgate_tails_audited"] == 16
    with open(f"{WS39}/results/N39_STAGE3_FORENSIC_VETTING.csv", newline="") as f:
        vrows = list(csv.DictReader(f))
    with open(f"{WS39}/results/N39_SUBGATE_TAIL_AUDIT.csv", newline="") as f:
        trows = list(csv.DictReader(f))
    assert len(vrows) == int(s3["stage2_triggers_total"])
    assert len(trows) == 16
    assert sum(int(v["unresolved_eti"]) for v in vrows) == int(s3["unresolved_eti_count"])
    for v in vrows:
        assert v["forensic_verdict"].strip() and v["evidence_summary"].strip()
    return f"Stage 3 verified: {len(vrows)} triggers -> {s3['unresolved_eti_count']} unresolved, 16/16 tails audited"


def check_07():
    s3 = json.load(open(f"{WS39}/results/N39_STAGE3_SUMMARY.json"))
    cohorts = s3["cohorts"]
    assert cohorts["COMBINED_ALLSKY_LSCX_500STAR_EFF"]["n_raw"] == 500
    assert cohorts["COMBINED_ALLSKY_LSCX_500STAR_RAW"]["n_raw"] == 500
    assert cohorts["COMBINED_NORTH_GBT_400STAR_EFF"]["n_raw"] == 400
    assert cohorts["COMBINED_SOUTH_PARKES_100STAR_EFF"]["n_raw"] == 100
    assert cohorts["COMBINED_ALLSKY_60096BLOCKS_EFF"]["n_raw"] == 60096
    k_main = int(cohorts["COMBINED_ALLSKY_LSCX_500STAR_EFF"]["k_unresolved"])
    if k_main == 0:
        assert cohorts["COMBINED_ALLSKY_LSCX_500STAR_EFF"]["jeffreys_f95_pct"] < 0.40
        assert cohorts["COMBINED_ALLSKY_LSCX_500STAR_RAW"]["jeffreys_f95_pct"] < 0.40

    for cname, cval in cohorts.items():
        k = int(cval["k_unresolved"])
        ne = float(cval["n_eff"])
        if ne <= 0.0:
            jf = 100.0
            uf = 100.0
        else:
            jf = exact_beta_ppf_pct(0.95, k + 0.5, max(ne - k + 0.5, 0.5))
            uf = exact_beta_ppf_pct(0.95, k + 1.0, max(ne - k + 1.0, 1.0))
        tol = max(5e-4, 0.25 / ((ne + 1.0) ** 2))
        assert abs(jf - cval["jeffreys_f95_pct"]) <= tol, f"{cname} J {jf} vs {cval['jeffreys_f95_pct']}"
        assert abs(uf - cval["uniform_f95_pct"]) <= tol, f"{cname} U {uf} vs {cval['uniform_f95_pct']}"
    return (
        f"500-star EFF={cohorts['COMBINED_ALLSKY_LSCX_500STAR_EFF']['jeffreys_f95_pct']:.5f}% (k={k_main}), "
        f"North400={cohorts['COMBINED_NORTH_GBT_400STAR_EFF']['jeffreys_f95_pct']:.5f}%, "
        f"South100={cohorts['COMBINED_SOUTH_PARKES_100STAR_EFF']['jeffreys_f95_pct']:.5f}% ({len(cohorts)}/{len(cohorts)} exact)"
    )


def check_08():
    vr = json.load(open(f"{WS39}/results/VISUAL_REVIEW_N39.json"))
    assert vr["all_passed"] is True and vr["dpi"] == 300
    by_name = {x["filename"]: x for x in vr["figures"]}
    assert set(by_name.keys()) == set(EXPECTED_FIGS)
    for fn in EXPECTED_FIGS:
        assert by_name[fn]["status"] == "PASSED"
        pw = f"{WS39}/figures/{fn}"
        pg = f"{GIT39}/figures/{fn}"
        assert os.path.isfile(pw) and os.path.isfile(pg)
        assert os.path.getsize(pw) > 50000
        with open(pw, "rb") as f:
            assert f.read(8) == b"\x89PNG\r\n\x1a\n"
        assert sha256_file(pw) == sha256_file(pg)
    return "6/6 300-DPI PNGs (>50 KB) visually reviewed + WS39==GIT39"


def check_09():
    bodies = []
    for p in MAIN_REPORT_COPIES:
        assert os.path.isfile(p), f"missing report {p}"
        txt = open(p, "r", encoding="utf-8").read()
        for needle in ("Almindelig Dansk Opsummering", "N39_500STAR_LSCX_AUDIT: 12/12 PASSED", "500", "60.096", "HIP44722", "HIP14445", "HIP73184", "1,45655"):
            assert needle in txt, f"{p} missing {needle}"
        bodies.append(sha256_file(p))
    assert len(set(bodies)) == 1, "main report copies differ"
    for p in AUX_REPORTS:
        assert os.path.isfile(p) and os.path.getsize(p) > 200, f"missing/empty aux report {p}"
    with open(f"{WS39}/results/N39_69STAR_DR4_CATALOG.csv", newline="") as f:
        cat_rows = list(csv.DictReader(f))
    assert len(cat_rows) == 69
    return "5/5 main report copies byte-identical + 3 aux reports + 69-row DR4 catalog"


def check_10():
    assert not os.path.exists(f"{ROOT}/setisearch/reports")
    ws_files = {}
    git_files = {}
    for base, store in ((WS39, ws_files), (GIT39, git_files)):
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
    man = json.load(open(f"{WS39}/N39_MANIFEST_SHA256.json"))
    entries = man["files"]
    assert set(entries.keys()) == (set(ws_files.keys()) - {"N39_MANIFEST_SHA256.json"})
    for rel, meta in entries.items():
        assert ws_files[rel][0] == meta["bytes"] and ws_files[rel][1] == meta["sha256"], f"SHA mismatch {rel}"

    cont = json.load(open(f"{ROOT}/SETI_ACTIVE_CONTINUATION.json"))
    assert cont["n39_gaia_dr4_500star_sub0p4pct_lscx_info_radio_summary"]["combined_allsky_lscx_stars_total"] == 500
    assert "45. Spor N39" in open(f"{ROOT}/setisearch/README.md", encoding="utf-8").read()
    assert "56. **Spor N39" in open(f"{ROOT}/setisearch/CONTINUE_SETI.md", encoding="utf-8").read()

    st = subprocess.run(["git", "-C", f"{ROOT}/setisearch", "status", "--porcelain"], capture_output=True, text=True, check=True)
    assert st.stdout.strip() == "", f"dirty git tree: {st.stdout.strip()}"
    lg = subprocess.run(["git", "-C", f"{ROOT}/setisearch", "log", "-1", "--pretty=%B"], capture_output=True, text=True, check=True)
    assert "Spor N39" in lg.stdout, f"HEAD commit lacks Spor N39: {lg.stdout.strip()}"
    hd = subprocess.run(["git", "-C", f"{ROOT}/setisearch", "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
    rm = subprocess.run(["git", "-C", f"{ROOT}/setisearch", "rev-parse", "origin/main"], capture_output=True, text=True, check=True).stdout.strip()
    assert hd == rm, f"HEAD {hd} != origin/main {rm}"
    return f"{len(ws_files)} files synced WS39==GIT39, docs updated, HEAD==origin/main=={hd[:7]}"


def check_11():
    assert os.path.isfile(ZIP39), f"missing zip {ZIP39}"
    with zipfile.ZipFile(ZIP39, "r") as zf:
        bad = zf.testzip()
        assert bad is None, f"corrupt zip member {bad}"
        names = set(zf.namelist())
        assert not any(n.lower().endswith((".h5", ".hdf5", ".npy", ".tmp")) for n in names), "ZIP contains forbidden binary"
        for req in ("RESULTS_REPORT.md", "METHOD_LOCK.json", "IMPLEMENTATION_LOCK.json", "N39_MANIFEST_SHA256.json", "N39_STAGE3B_RAW_FORENSICS.json", "N39_STAGE3C_CANDIDATE_MORPHOLOGY.json", "n39_dr4_69star_fine_manifest.json"):
            assert any(n.endswith(req) for n in names), f"zip missing {req}"
    return f"ZIP intact ({os.path.getsize(ZIP39)} B, {len(names)} members, 0 .h5/.npy/.tmp)"


def check_12():
    src38 = open(
        f"{ROOT}/analysis_workspace/work_n38_20261204_gaia_dr4_10k_exoplanet_bh_dyson_census/scripts/audit_n38_release.py",
        encoding="utf-8",
    ).read()
    patched38 = src38.replace('        ("N38_10", check_10),\n', "").replace('        ("N38_12", check_12),\n', "")
    p38 = subprocess.run(["/usr/bin/python3", "-S", "-c", patched38], capture_output=True, text=True, check=False)
    assert p38.returncode == 0, f"N38 non-recursive rc={p38.returncode}\nSTDOUT:\n{p38.stdout}\nSTDERR:\n{p38.stderr}"
    for k in list(range(1, 10)) + [11]:
        assert f"N38_{k:02d}: PASSED" in p38.stdout, f"missing N38_{k:02d}"

    src37 = open(
        f"{ROOT}/analysis_workspace/work_n37_20261204_gbt_cxband_4_11ghz_subms_info_pulse/scripts/audit_n37_release.py",
        encoding="utf-8",
    ).read()
    patched37 = src37.replace('        ("N37_10", check_10),\n', "").replace('        ("N37_12", check_12),\n', "")
    p37 = subprocess.run(["/usr/bin/python3", "-S", "-c", patched37], capture_output=True, text=True, check=False)
    assert p37.returncode == 0, f"N37 non-recursive rc={p37.returncode}\nSTDOUT:\n{p37.stdout}\nSTDERR:\n{p37.stderr}"
    for k in list(range(1, 10)) + [11]:
        assert f"N37_{k:02d}: PASSED" in p37.stdout, f"missing N37_{k:02d}"

    return "Non-recursive regression PASSED: N38 (01-09,11) + N37 (01-09,11)"


def main():
    checks = [
        ("N39_01", check_01),
        ("N39_02", check_02),
        ("N39_03", check_03),
        ("N39_04", check_04),
        ("N39_05", check_05),
        ("N39_06", check_06),
        ("N39_07", check_07),
        ("N39_08", check_08),
        ("N39_09", check_09),
        ("N39_10", check_10),
        ("N39_11", check_11),
        ("N39_12", check_12),
    ]
    passed = 0
    for name, fn in checks:
        if run_check(name, fn):
            passed += 1
    print(f"\nN39_500STAR_LSCX_AUDIT: {passed}/{len(checks)} PASSED")
    sys.exit(0 if passed == len(checks) else 1)


if __name__ == "__main__":
    main()
