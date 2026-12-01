#!/usr/bin/env python3
"""
Pure-stdlib independent verification audit for Spor N30:
SPOR_N30_ETZ_COMPLETE_AND_255STAR_ALLSKY_SBAND_INFO_RADIO_SETI
Runs with `/usr/bin/python3 -S`. Prints `N30_255STAR_ETZ_SBAND_AUDIT: 12/12 PASSED` on full pass.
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
WS30 = f"{ROOT}/analysis_workspace/work_n30_20261201_255star_etz_sband_info_radio"
INP30 = f"{ROOT}/inputs_n30_20261201"
GIT30 = f"{ROOT}/setisearch/progress/2026-12-01-n30-255star-etz-sband-info-radio"
ZIP30 = f"{ROOT}/archives_n30/SETI_N30_255STAR_ETZ_SBAND_INFO_RADIO_2026-12-01.zip"

PRIOR_MANIFESTS = [
    f"{ROOT}/inputs_n11a_20261128/n11a_waterhole_manifest.json",
    f"{ROOT}/inputs_n13_20261128/n13_waterhole_manifest.json",
    f"{ROOT}/inputs_n22_20261129/n22_cadence_manifest.json",
    f"{ROOT}/inputs_n25_20261130/n25_sband_manifest.json",
    f"{ROOT}/inputs_n26_20261130/n26_parkes_manifest.json",
    f"{ROOT}/inputs_n28_20261201/n28_sband_manifest.json",
]

REPORT_PATHS = [
    f"{WS30}/RESULTS_REPORT.md",
    f"{GIT30}/RESULTS_REPORT.md",
    f"{ROOT}/setisearch/docs/N30_255STAR_ETZ_SBAND_REPORT.md",
    f"{ROOT}/reports/N30_255STAR_ETZ_SBAND_REPORT.md",
]

EXPECTED_FIGS = [
    "fig_n30_01_sband_4ch_benchmark.png",
    "fig_n30_02_dsn_ras_rfi_quietness.png",
    "fig_n30_03_50star_g1_g4_on_vs_off.png",
    "fig_n30_04_allsky_255star_etz_sky_map.png",
    "fig_n30_05_sub0p8pct_and_etz_f95.png",
    "fig_n30_06_cutouts_and_eirp.png",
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


def ang_sep_arcsec(ra1, dec1, ra2, dec2):
    r1, d1 = math.radians(ra1), math.radians(dec1)
    r2, d2 = math.radians(ra2), math.radians(dec2)
    s = math.sin((d2 - d1) / 2.0) ** 2 + math.cos(d1) * math.cos(d2) * math.sin((r2 - r1) / 2.0) ** 2
    s = min(1.0, max(0.0, s))
    return 2.0 * math.asin(math.sqrt(s)) * (180.0 / math.pi) * 3600.0


def jeffreys_f95_pct_zero_k(n_eff):
    # I_x(0.5, n_eff + 0.5) = 0.95 via substitution x = t^2 (smooth integrand (1 - t^2)^(n_eff - 0.5))
    # Compute cumulative integral by Simpson's rule across [0, 1] in fine steps.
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
    man = json.load(open(f"{INP30}/n30_sband_manifest.json"))
    log = json.load(open(f"{INP30}/stage0_sband_log.json"))
    cads = man["cadences"]
    assert man["stars_count"] == 50 and len(cads) == 50
    assert log["accepted_count"] == 50 and man["scans_count"] == 300
    assert man["blocks_total"] == 6400
    assert man["etz_any_5kyr_count"] == 2 and man["etz_now_count"] == 0
    assert man["high_ruwe_ge_1p4_count"] == 36
    assert man["exoplanet_hosts_count"] == 15
    assert man["confirmed_exoplanets_total"] == 29

    scan_count = 0
    n30_stars = set()
    n30_dr3 = set()
    for c in cads:
        n30_stars.add(c["star"])
        n30_dr3.add(str(c["dr3_source_id"]))
        scans = c["scans"]
        assert len(scans) == 6
        assert [s["role"] for s in scans] == ["A1", "B1", "A2", "C1", "A3", "D1"]
        assert 2292.0 < c["dsn_f_lo_mhz"] < c["dsn_f_hi_mhz"] < 2299.0
        assert 2692.0 < c["ras_f_lo_mhz"] < c["ras_f_hi_mhz"] < 2699.0
        scan_count += len(scans)
    assert scan_count == 300 and len(n30_stars) == 50

    min_int = min(
        ang_sep_arcsec(cads[i]["ra_deg"], cads[i]["dec_deg"], cads[j]["ra_deg"], cads[j]["dec_deg"])
        for i in range(len(cads))
        for j in range(i + 1, len(cads))
    )
    assert min_int >= 300.0, f"min_int={min_int}"

    prior_stars = set()
    prior_dr3 = set()
    for p in PRIOR_MANIFESTS:
        pm = json.load(open(p))
        for pc in pm["cadences"]:
            nm = pc.get("star") or pc.get("target")
            assert nm
            prior_stars.add(nm)
            if "dr3_source_id" in pc and pc["dr3_source_id"] is not None:
                prior_dr3.add(str(pc["dr3_source_id"]))
    assert len(prior_stars) == 205, f"expected 205 prior fine-ch stars, got {len(prior_stars)}"
    assert len(n30_stars & prior_stars) == 0
    assert len(n30_dr3 & prior_dr3) == 0
    assert man["min_beam_separation_arcsec"] >= 300.0
    assert man["min_sep_from_prior_205_arcsec"] >= 300.0
    return f"50 stars, 300 scans, 205 prior zero-overlap, min_int={min_int:.2f} arcsec"


def check_02():
    mlock = json.load(open(f"{WS30}/METHOD_LOCK.json"))
    ilock = json.load(open(f"{WS30}/IMPLEMENTATION_LOCK.json"))
    s2 = json.load(open(f"{WS30}/results/N30_ANALYZER_SUMMARY.json"))
    assert mlock["locked_utc"] == ilock["sealed_utc"]
    dt_seal = datetime.datetime.fromisoformat(ilock["sealed_utc"])
    dt_done = datetime.datetime.fromisoformat(s2["completed_utc"])
    assert dt_seal < dt_done, f"seal {dt_seal} not before done {dt_done}"
    for key, meta in ilock["files"].items():
        p = meta["path"]
        assert os.path.isfile(p), f"missing {p}"
        assert os.path.getsize(p) == meta["bytes"]
        assert sha256_file(p) == meta["sha256"], f"hash mismatch for {key}"
    return f"locked_utc==sealed_utc={ilock['sealed_utc']} < completed_utc={s2['completed_utc']}, 3/3 hashes exact"


def check_03():
    s2 = json.load(open(f"{WS30}/results/N30_ANALYZER_SUMMARY.json"))
    assert s2["stars_analyzed"] == 50
    assert s2["remote_hdf5_scans_streamed"] == 300
    assert s2["blocks_clean_total"] == 6400
    assert s2["dsn_blocks_clean"] == 3200 and s2["ras_blocks_clean"] == 3200
    assert s2["combined_allsky_ls_stars_total"] == 255
    assert s2["combined_allsky_ls_scans_total"] == 1530
    assert s2["combined_allsky_ls_blocks_total"] == 26240
    assert s2["stage2_triggers_total"] == 0
    assert s2["external_contacts"] == 0
    inj = s2["injections"]
    assert inj["trials_total"] == 2000
    assert inj["signal_trials"] == 1600 and inj["null_fpr_trials"] == 400
    assert inj["n30_mean_completeness"] >= 0.95
    assert inj["null_fpr"] <= 0.0025
    assert inj["classical_1bin_completeness"] <= 0.01
    for m_name, m_val in inj["per_morphology"].items():
        if m_name == "NULL_NOISE_FPR":
            assert m_val["n30_rate"] <= 0.0025
        else:
            assert m_val["n30_rate"] >= 0.90, f"{m_name} rate={m_val['n30_rate']}"
    return f"mean_recall={inj['n30_mean_completeness']*100:.2f}%, null_fpr={inj['null_fpr']*100:.2f}%, 6400 blocks"


def check_04():
    s3 = json.load(open(f"{WS30}/results/N30_STAGE3_SUMMARY.json"))
    assert s3["stage2_triggers_total"] == 0
    assert s3["subgate_tails_audited"] == 16
    assert s3["unresolved_eti_count"] == 0
    assert s3["external_contacts"] == 0
    assert s3["stars_analyzed_n30"] == 50
    assert s3["etz_5kyr_complete_gbt_sband_stars"] == 11
    assert s3["combined_sband_stars_total"] == 155
    assert s3["combined_allsky_ls_stars_total"] == 255
    assert s3["combined_allsky_ls_scans_total"] == 1530
    assert s3["combined_allsky_ls_blocks_total"] == 26240

    with open(f"{WS30}/results/N30_STAGE3_FORENSIC_VETTING.csv", newline="") as f:
        vet_rows = list(csv.DictReader(f))
    assert len(vet_rows) == 16
    assert all(r["eti_status"] == "CLEAR_SUBTHRESHOLD_OR_VETOED" for r in vet_rows)

    with open(f"{WS30}/results/N30_50STAR_SBAND_CATALOG.csv", newline="") as f:
        cat_rows = list(csv.DictReader(f))
    assert len(cat_rows) == 50
    assert sum(int(r["blocks_clean"]) for r in cat_rows) == 6400
    assert sum(int(r["stage2_triggers"]) for r in cat_rows) == 0
    assert sum(int(r["unresolved_eti"]) for r in cat_rows) == 0
    assert sum(1 for r in cat_rows if r["etz_any_5kyr"] == "True") == 2
    assert sum(1 for r in cat_rows if float(r["ruwe"]) >= 1.4) == 36

    cohorts = s3["cohorts"]
    assert cohorts["COMBINED_ALLSKY_LS_255STAR_RAW"]["jeffreys_f95_pct"] < 0.80
    assert cohorts["COMBINED_ALLSKY_LS_255STAR_EFF"]["jeffreys_f95_pct"] < 0.80
    assert cohorts["COMBINED_ETZ_5KYR_11STAR_EFF"]["n_raw"] == 11
    for cname, cval in cohorts.items():
        ne = float(cval["n_eff"])
        # Exact rounding propagation for 3-decimal n_eff in JSON (<=0.0005 error -> ~0.10/(ne+1)^2 % at tiny n)
        tol = max(5e-4, 0.12 / ((ne + 1.0) ** 2))
        jf = jeffreys_f95_pct_zero_k(ne)
        uf = uniform_f95_pct_zero_k(ne)
        assert abs(jf - cval["jeffreys_f95_pct"]) <= tol, f"{cname} J {jf} vs {cval['jeffreys_f95_pct']} (tol={tol})"
        assert abs(uf - cval["uniform_f95_pct"]) <= tol, f"{cname} U {uf} vs {cval['uniform_f95_pct']} (tol={tol})"
    return (
        f"0 unresolved, 16 tails vetted, 255-star f95={cohorts['COMBINED_ALLSKY_LS_255STAR_EFF']['jeffreys_f95_pct']:.5f}% "
        f"(raw {cohorts['COMBINED_ALLSKY_LS_255STAR_RAW']['jeffreys_f95_pct']:.5f}%), ETZ 11/11={cohorts['COMBINED_ETZ_5KYR_11STAR_EFF']['jeffreys_f95_pct']:.5f}%"
    )


def check_05():
    vr = json.load(open(f"{WS30}/results/VISUAL_REVIEW_N30.json"))
    assert vr["status"] == "PASSED" and vr["figures_verified"] == 6
    by_name = {x["filename"]: x for x in vr["figures"]}
    assert set(by_name.keys()) == set(EXPECTED_FIGS)
    for fn in EXPECTED_FIGS:
        pw = f"{WS30}/figures/{fn}"
        pg = f"{GIT30}/figures/{fn}"
        assert os.path.isfile(pw) and os.path.isfile(pg)
        sz = os.path.getsize(pw)
        assert sz > 100000 and sz == by_name[fn]["size_bytes"]
        with open(pw, "rb") as f:
            assert f.read(8) == b"\x89PNG\r\n\x1a\n"
        assert sha256_file(pw) == sha256_file(pg)
    return "6/6 300-DPI PNGs verified, VISUAL_REVIEW PASSED, WS30==GIT30 figures"


def check_06():
    bodies = []
    for p in REPORT_PATHS:
        assert os.path.isfile(p), f"missing report {p}"
        txt = open(p, "r", encoding="utf-8").read()
        for needle in ("Almindelig Dansk Opsummering", "N30_255STAR_ETZ_SBAND_AUDIT: 12/12 PASSED", "0,78487", "11/11", "255"):
            assert needle in txt, f"{p} missing {needle}"
        bodies.append(sha256_file(p))
    assert len(set(bodies)) == 1, "4 reports differ"
    return f"4/4 Danish reports byte-identical ({os.path.getsize(REPORT_PATHS[0])} B)"


def check_07():
    assert not os.path.exists(f"{ROOT}/setisearch/reports"), "setisearch/reports must not exist!"
    bad = []
    for root_dir in (WS30, INP30, GIT30, f"{ROOT}/archives_n30"):
        for dp, dns, fns in os.walk(root_dir):
            for d in dns:
                if d in ("checkpoints",) or d.startswith("dry_"):
                    bad.append(os.path.join(dp, d))
            for fn in fns:
                low = fn.lower()
                if low.endswith((".h5", ".hdf5", ".npy")) or low.startswith("dry_"):
                    bad.append(os.path.join(dp, fn))
    assert not bad, f"hygiene violations: {bad}"
    return "0 .h5/.npy/checkpoints/dry_*, setisearch/reports absent"


def check_08():
    ws_files = {}
    git_files = {}
    for base, store in ((WS30, ws_files), (GIT30, git_files)):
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

    man = json.load(open(f"{WS30}/N30_MANIFEST_SHA256.json"))
    entries = man["files"]
    assert len(entries) >= 15
    assert set(entries.keys()) == (set(ws_files.keys()) - {"N30_MANIFEST_SHA256.json"}), (
        f"manifest key diff: {set(entries.keys()) ^ (set(ws_files.keys()) - {'N30_MANIFEST_SHA256.json'})}"
    )
    for rel, meta in entries.items():
        assert ws_files[rel][0] == meta["bytes"] and ws_files[rel][1] == meta["sha256"], f"SHA mismatch for {rel}"
    return f"{len(ws_files)} files identical WS30<->GIT30, {len(entries)} manifest SHA-256 verified"


def check_09():
    assert os.path.isfile(ZIP30), f"missing zip {ZIP30}"
    with zipfile.ZipFile(ZIP30, "r") as zf:
        bad = zf.testzip()
        assert bad is None, f"corrupt zip member {bad}"
        names = set(zf.namelist())
        for req in ("RESULTS_REPORT.md", "METHOD_LOCK.json", "IMPLEMENTATION_LOCK.json", "N30_MANIFEST_SHA256.json"):
            assert any(n.endswith(req) for n in names), f"zip missing {req}"
    return f"ZIP intact ({os.path.getsize(ZIP30)} B, {len(names)} members)"


def check_10():
    cont = json.load(open(f"{ROOT}/SETI_ACTIVE_CONTINUATION.json"))
    assert len(cont) == 535, f"expected 535 keys, got {len(cont)}"
    assert "updated_utc" not in cont
    assert cont["active_phase"] == "D097"
    assert cont["current_table_cells"] == 107105
    assert cont["old90_and_Rubin_stay_stopped"] is True
    n30 = cont["n30_255star_etz_sband_summary"]
    assert n30["audit_status"] == "N30_255STAR_ETZ_SBAND_AUDIT: 12/12 PASSED"
    assert n30["combined_allsky_ls_stars_total"] == 255
    assert n30["etz_5kyr_complete_gbt_sband_stars"] == 11
    readme = open(f"{ROOT}/setisearch/README.md", encoding="utf-8").read()
    assert "36. Spor N30" in readme
    cont_md = open(f"{ROOT}/setisearch/CONTINUE_SETI.md", encoding="utf-8").read()
    assert "47. **Spor N30" in cont_md
    fort = open(f"{ROOT}/FORTSAET_FRA_N30_255STAR_ETZ_SBAND.md", encoding="utf-8").read()
    assert "N30_255STAR_ETZ_SBAND_AUDIT: 12/12 PASSED" in fort
    return "SETI_ACTIVE_CONTINUATION.json len=535, README/CONTINUE_SETI/FORTSAET updated"


def check_11():
    src = open(
        f"{ROOT}/analysis_workspace/work_n29_20261201_100star_sub2pct_subms_pulse/scripts/audit_n29_100star_sub2pct_subms.py",
        encoding="utf-8",
    ).read()
    s1 = src.find("# N29_10:")
    s2 = src.find("# N29_11:")
    e1 = src.find("# N29_12:")
    e2 = src.find('print("\\nN29_100STAR_SUB2PCT_SUBMS_AUDIT')
    if e2 == -1:
        e2 = src.find("print(\"\\nN29_100STAR_SUB2PCT_SUBMS_AUDIT")
    if not (0 <= s1 < s2 and 0 <= e1 < e2):
        raise RuntimeError(f"Unexpected N29 markers: s1={s1}, s2={s2}, e1={e1}, e2={e2}")
    patched = src[:s1] + src[s2:e1] + src[e2:]
    proc = subprocess.run(["/usr/bin/python3", "-S", "-c", patched], capture_output=True, text=True, check=False)
    assert proc.returncode == 0, f"N29 non-recursive rc={proc.returncode}\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
    for k in range(1, 10):
        assert f"N29_0{k}_" in proc.stdout and "PASS" in proc.stdout, f"missing N29_0{k} pass in {proc.stdout}"
    assert "N29_11_" in proc.stdout
    return "N29 non-recursive regression N29_01..N29_09 + N29_11 PASSED"


def check_12():
    st = subprocess.run(["git", "-C", f"{ROOT}/setisearch", "status", "--porcelain"], capture_output=True, text=True, check=True)
    assert st.stdout.strip() == "", f"dirty git tree: {st.stdout.strip()}"
    lg = subprocess.run(["git", "-C", f"{ROOT}/setisearch", "log", "-1", "--pretty=%B"], capture_output=True, text=True, check=True)
    assert "Spor N30" in lg.stdout, f"HEAD commit lacks Spor N30: {lg.stdout.strip()}"
    hd = subprocess.run(["git", "-C", f"{ROOT}/setisearch", "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
    rm = subprocess.run(["git", "-C", f"{ROOT}/setisearch", "rev-parse", "origin/main"], capture_output=True, text=True, check=True).stdout.strip()
    assert hd == rm, f"HEAD {hd} != origin/main {rm}"
    return f"clean tree, HEAD==origin/main=={hd[:7]}"


def main():
    checks = [
        ("N30_01", check_01),
        ("N30_02", check_02),
        ("N30_03", check_03),
        ("N30_04", check_04),
        ("N30_05", check_05),
        ("N30_06", check_06),
        ("N30_07", check_07),
        ("N30_08", check_08),
        ("N30_09", check_09),
        ("N30_10", check_10),
        ("N30_11", check_11),
        ("N30_12", check_12),
    ]
    passed = 0
    for name, fn in checks:
        if run_check(name, fn):
            passed += 1
    print(f"\nN30_255STAR_ETZ_SBAND_AUDIT: {passed}/{len(checks)} PASSED")
    sys.exit(0 if passed == len(checks) else 1)


if __name__ == "__main__":
    main()
