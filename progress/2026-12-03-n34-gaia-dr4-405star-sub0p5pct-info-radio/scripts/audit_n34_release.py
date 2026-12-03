#!/usr/bin/env python3
"""Pure-stdlib independent verification audit for Spor N34:
SPOR_N34_GAIA_DR4_405STAR_SUB0P5PCT_ALLSKY_INFO_RADIO_SETI
Runs with `/usr/bin/python3 -S`. Prints `N34_GAIA_DR4_405STAR_AUDIT: 12/12 PASSED` on full pass.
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
WS34 = f"{ROOT}/analysis_workspace/work_n34_20261203_gaia_dr4_405star_sub0p5pct_info_radio"
INP34 = f"{ROOT}/inputs_n34_20261203"
GIT34 = f"{ROOT}/setisearch/progress/2026-12-03-n34-gaia-dr4-405star-sub0p5pct-info-radio"
ZIP34 = f"{ROOT}/archives_n34/SETI_N34_GAIA_DR4_405STAR_SUB0P5PCT_INFO_RADIO_2026-12-03.zip"

PRIOR_MANIFESTS = [
    f"{ROOT}/inputs_n11a_20261128/n11a_waterhole_manifest.json",
    f"{ROOT}/inputs_n13_20261128/n13_waterhole_manifest.json",
    f"{ROOT}/inputs_n22_20261129/n22_cadence_manifest.json",
    f"{ROOT}/inputs_n25_20261130/n25_sband_manifest.json",
    f"{ROOT}/inputs_n26_20261130/n26_parkes_manifest.json",
    f"{ROOT}/inputs_n28_20261201/n28_sband_manifest.json",
    f"{ROOT}/inputs_n30_20261201/n30_sband_manifest.json",
    f"{ROOT}/inputs_n31_20261202/n31_dr4_50star_fine_manifest.json",
]

MAIN_REPORT_COPIES = [
    f"{WS34}/reports/N34_GAIA_DR4_405STAR_SUB0P5PCT_RAPPORT.md",
    f"{WS34}/RESULTS_REPORT.md",
    f"{GIT34}/RESULTS_REPORT.md",
    f"{ROOT}/setisearch/docs/N34_GAIA_DR4_405STAR_SUB0P5PCT_REPORT.md",
    f"{ROOT}/reports/N34_GAIA_DR4_405STAR_SUB0P5PCT_RAPPORT.md",
]

AUX_REPORTS = [
    f"{WS34}/reports/N34_VERIFIKATIONSLOG.md",
    f"{WS34}/reports/N34_GENOPTAGELSESPLAN.md",
]

EXPECTED_FIGS = [
    "fig_n34_01_dr4_4ch_benchmark.png",
    "fig_n34_02_6window_rfi_quietness.png",
    "fig_n34_03_100star_g1_g4_on_vs_off.png",
    "fig_n34_04_allsky_405star_dr4_sky_map.png",
    "fig_n34_05_sub0p5pct_405star_f95.png",
    "fig_n34_06_cutouts_and_eirp.png",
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
    mlock = json.load(open(f"{WS34}/METHOD_LOCK.json"))
    ilock = json.load(open(f"{WS34}/IMPLEMENTATION_LOCK.json"))
    assert mlock["prospective_blind_lock"] is True
    assert mlock["zero_forced_negatives"] is True
    assert len(ilock["files"]) == 3
    for key, meta in ilock["files"].items():
        p = meta["path"]
        assert os.path.isfile(p), f"missing locked file {p}"
        assert os.path.getsize(p) == meta["bytes"], f"size mismatch {key}"
        assert sha256_file(p) == meta["sha256"], f"sha256 mismatch {key}"
    return f"3/3 locked files exact SHA-256 + size match (sealed_utc={ilock['sealed_utc']})"


def check_02():
    mlock = json.load(open(f"{WS34}/METHOD_LOCK.json"))
    ilock = json.load(open(f"{WS34}/IMPLEMENTATION_LOCK.json"))
    s2 = json.load(open(f"{WS34}/results/N34_ANALYZER_SUMMARY.json"))
    s3 = json.load(open(f"{WS34}/results/N34_STAGE3_SUMMARY.json"))
    assert mlock["locked_utc"] == ilock["sealed_utc"]
    dt_seal = datetime.datetime.fromisoformat(ilock["sealed_utc"])
    dt_s2 = datetime.datetime.fromisoformat(s2["completed_utc"])
    dt_s3 = datetime.datetime.fromisoformat(s3["completed_utc"])
    assert dt_seal < dt_s2 < dt_s3, f"order violation: {dt_seal} < {dt_s2} < {dt_s3}"
    return f"locked==sealed={ilock['sealed_utc']} < s2={s2['completed_utc']} < s3={s3['completed_utc']}"


def check_03():
    assert not os.path.exists(f"{ROOT}/setisearch/reports"), "setisearch/reports must NEVER exist!"
    bad = []
    for root_dir in (WS34, INP34, GIT34, f"{ROOT}/archives_n34"):
        for dp, dns, fns in os.walk(root_dir):
            for d in dns:
                if d in ("checkpoints",) or d.startswith("dry_"):
                    bad.append(os.path.join(dp, d))
            for fn in fns:
                low = fn.lower()
                if low.endswith((".h5", ".hdf5", ".npy")) or low.startswith(("dry_", "ckpt_")):
                    bad.append(os.path.join(dp, fn))
    assert not bad, f"hygiene violations: {bad}"
    return "0 .h5/.hdf5/.npy/checkpoints/dry_*/ckpt_*, setisearch/reports absent"


def check_04():
    man = json.load(open(f"{INP34}/n34_dr4_100star_fine_manifest.json"))
    cads = man["cadences"]
    assert len(cads) == 100 and man["stars_count"] == 100
    assert man["scans_count"] == 600 and man["blocks_total"] == 12800
    assert man["band_counts"] == {"GBT_L": 30, "GBT_S": 38, "PARKES_S": 32}
    assert man["min_beam_separation_arcsec"] >= 300.0
    assert man["min_sep_from_prior_305_arcsec"] >= 300.0
    n34_stars = {c["star"] for c in cads}
    n34_dr3 = {str(c["dr3_source_id"]) for c in cads if c.get("dr3_source_id") is not None}
    assert len(n34_stars) == 100
    assert sum(len(c["scans"]) for c in cads) == 600

    prior_stars = set()
    prior_dr3 = set()
    for p in PRIOR_MANIFESTS:
        pm = json.load(open(p))
        for pc in pm["cadences"]:
            nm = pc.get("star") or pc.get("target")
            assert nm
            prior_stars.add(nm)
            if pc.get("dr3_source_id") is not None:
                prior_dr3.add(str(pc["dr3_source_id"]))
    assert len(prior_stars) == 305, f"expected 305 prior fine stars, got {len(prior_stars)}"
    assert len(n34_stars & prior_stars) == 0, f"overlap: {n34_stars & prior_stars}"
    assert len(n34_dr3 & prior_dr3) == 0, f"dr3 overlap: {n34_dr3 & prior_dr3}"
    return "100 unique stars (GBT_L=30, GBT_S=38, PARKES_S=32), 600 scans, 12800 blocks, 0 overlap vs 305 prior"


def check_05():
    s2 = json.load(open(f"{WS34}/results/N34_ANALYZER_SUMMARY.json"))
    assert s2["stars_analyzed"] == 100 and s2["remote_hdf5_scans_streamed"] == 600
    assert s2["blocks_clean_total"] == 12800
    assert s2["combined_allsky_ls_stars_total"] == 405
    assert s2["combined_allsky_ls_scans_total"] == 2430
    assert s2["combined_allsky_ls_blocks_total"] == 45440
    inj = s2["injections"]
    assert inj["trials_total"] == 2000
    assert inj["signal_trials"] == 1600 and inj["null_fpr_trials"] == 400
    assert inj["n34_mean_completeness"] >= 0.94
    assert inj["null_fpr"] == 0.0
    assert inj["classical_1bin_completeness"] == 0.0
    for m_name, m_val in inj["per_morphology"].items():
        if m_name == "NULL_NOISE_FPR":
            assert m_val["n34_rate"] == 0.0
        else:
            assert m_val["classical_1bin_rate"] == 0.0
            assert m_val["n34_rate"] >= 0.85
    return f"2000 trials: mean_recall={inj['n34_mean_completeness']*100:.2f}%, null_fpr=0.00%, classical=0.00%"


def check_06():
    s3b_path = f"{WS34}/results/N34_STAGE3B_RAW_FORENSICS.json"
    assert os.path.isfile(s3b_path), "missing N34_STAGE3B_RAW_FORENSICS.json"
    s3b = json.load(open(s3b_path))
    assert s3b["scans_streamed_in_ram"] == 30
    s3 = json.load(open(f"{WS34}/results/N34_STAGE3_SUMMARY.json"))
    assert s3["stage2_triggers_total"] == 12
    assert s3["subgate_tails_audited"] == 16
    assert s3["unresolved_eti_count"] == 0
    assert s3["external_contacts"] == 0
    assert s3["stage3b_raw_forensics_applied"] is True

    with open(f"{WS34}/results/N34_STAGE3_FORENSIC_VETTING.csv", newline="") as f:
        rows = list(csv.DictReader(f))
    trigs = [r for r in rows if r["record_type"] == "STAGE2_TRIGGER"]
    tails = [r for r in rows if r["record_type"] == "SUB_GATE_TAIL"]
    assert len(trigs) == 12 and len(tails) == 16
    assert all(r["eti_status"] in ("REJECTED_PROVEN_RFI", "REJECTED_PROVEN_ARTIFACT") and r["evidence"].strip() for r in trigs)
    assert all(r["eti_status"] == "CLEAR_SUBTHRESHOLD_OR_VETOED" for r in tails)
    return f"Stage 3+3B verified: 12/12 triggers resolved ({s3['verdict_counts']}), 16/16 tails audited, 0 unresolved"


def check_07():
    s3 = json.load(open(f"{WS34}/results/N34_STAGE3_SUMMARY.json"))
    cohorts = s3["cohorts"]
    assert cohorts["COMBINED_ALLSKY_LS_405STAR_EFF"]["jeffreys_f95_pct"] < 0.50
    assert cohorts["COMBINED_ALLSKY_LS_405STAR_RAW"]["jeffreys_f95_pct"] < 0.50
    assert cohorts["COMBINED_ALLSKY_LS_45440_BLOCKS_EFF"]["n_raw"] == 45440
    assert cohorts["COMBINED_ALLSKY_EXO_HOSTS_EFF"]["n_raw"] == 137
    for cname, cval in cohorts.items():
        assert int(cval["k_unresolved"]) == 0
        ne = float(cval["n_eff"])
        tol = max(5e-4, 0.16 / ((ne + 1.0) ** 2))
        jf = jeffreys_f95_pct_zero_k(ne)
        uf = uniform_f95_pct_zero_k(ne)
        assert abs(jf - cval["jeffreys_f95_pct"]) <= tol, f"{cname} J {jf} vs {cval['jeffreys_f95_pct']}"
        assert abs(uf - cval["uniform_f95_pct"]) <= tol, f"{cname} U {uf} vs {cval['uniform_f95_pct']}"
    return (
        f"405-star EFF={cohorts['COMBINED_ALLSKY_LS_405STAR_EFF']['jeffreys_f95_pct']:.5f}% (<0.50% SUB-0.5%), "
        f"RAW={cohorts['COMBINED_ALLSKY_LS_405STAR_RAW']['jeffreys_f95_pct']:.5f}%, "
        f"45440-blk={cohorts['COMBINED_ALLSKY_LS_45440_BLOCKS_EFF']['jeffreys_f95_pct']:.5f}% ({len(cohorts)}/{len(cohorts)} exact)"
    )


def check_08():
    vr = json.load(open(f"{WS34}/results/VISUAL_REVIEW_N34.json"))
    assert vr["all_passed"] is True and vr["dpi"] == 300
    by_name = {x["filename"]: x for x in vr["figures"]}
    assert set(by_name.keys()) == set(EXPECTED_FIGS)
    for fn in EXPECTED_FIGS:
        assert by_name[fn]["status"] == "PASSED"
        pw = f"{WS34}/figures/{fn}"
        pg = f"{GIT34}/figures/{fn}"
        assert os.path.isfile(pw) and os.path.isfile(pg)
        assert os.path.getsize(pw) > 50000
        with open(pw, "rb") as f:
            assert f.read(8) == b"\x89PNG\r\n\x1a\n"
        assert sha256_file(pw) == sha256_file(pg)
    return "6/6 300-DPI PNGs (>50 KB) visually reviewed + WS34==GIT34"


def check_09():
    bodies = []
    for p in MAIN_REPORT_COPIES:
        assert os.path.isfile(p), f"missing report {p}"
        txt = open(p, "r", encoding="utf-8").read()
        for needle in ("Almindelig Dansk Opsummering", "N34_GAIA_DR4_405STAR_AUDIT: 12/12 PASSED", "0,49284", "405", "HIP8070", "HIP71181", "HIP59406"):
            assert needle in txt, f"{p} missing {needle}"
        bodies.append(sha256_file(p))
    assert len(set(bodies)) == 1, "main report copies differ"
    for p in AUX_REPORTS:
        assert os.path.isfile(p) and os.path.getsize(p) > 200, f"missing/empty aux report {p}"
    with open(f"{WS34}/results/N34_100STAR_DR4_CATALOG.csv", newline="") as f:
        cat_rows = list(csv.DictReader(f))
    assert len(cat_rows) == 100
    return "5/5 main report copies byte-identical + 2 aux reports + 100-row DR4 catalog"


def check_10():
    assert not os.path.exists(f"{ROOT}/setisearch/reports")
    ws_files = {}
    git_files = {}
    for base, store in ((WS34, ws_files), (GIT34, git_files)):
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
    man = json.load(open(f"{WS34}/N34_MANIFEST_SHA256.json"))
    entries = man["files"]
    assert set(entries.keys()) == (set(ws_files.keys()) - {"N34_MANIFEST_SHA256.json"})
    for rel, meta in entries.items():
        assert ws_files[rel][0] == meta["bytes"] and ws_files[rel][1] == meta["sha256"], f"SHA mismatch {rel}"

    cont = json.load(open(f"{ROOT}/SETI_ACTIVE_CONTINUATION.json"))
    assert cont["n34_gaia_dr4_405star_sub0p5pct_info_radio_summary"]["combined_allsky_ls_stars_total"] == 405
    assert "40. Spor N34" in open(f"{ROOT}/setisearch/README.md", encoding="utf-8").read()
    assert "51. **Spor N34" in open(f"{ROOT}/setisearch/CONTINUE_SETI.md", encoding="utf-8").read()
    assert os.path.isfile(f"{ROOT}/FORTSAET_FRA_N34_GAIA_DR4_405STAR_SUB0P5PCT_INFO_RADIO.md")

    st = subprocess.run(["git", "-C", f"{ROOT}/setisearch", "status", "--porcelain"], capture_output=True, text=True, check=True)
    assert st.stdout.strip() == "", f"dirty git tree: {st.stdout.strip()}"
    lg = subprocess.run(["git", "-C", f"{ROOT}/setisearch", "log", "-1", "--pretty=%B"], capture_output=True, text=True, check=True)
    assert "Spor N34" in lg.stdout, f"HEAD commit lacks Spor N34: {lg.stdout.strip()}"
    hd = subprocess.run(["git", "-C", f"{ROOT}/setisearch", "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
    rm = subprocess.run(["git", "-C", f"{ROOT}/setisearch", "rev-parse", "origin/main"], capture_output=True, text=True, check=True).stdout.strip()
    assert hd == rm, f"HEAD {hd} != origin/main {rm}"
    return f"{len(ws_files)} files synced WS34==GIT34, docs updated, HEAD==origin/main=={hd[:7]}"


def check_11():
    assert os.path.isfile(ZIP34), f"missing zip {ZIP34}"
    with zipfile.ZipFile(ZIP34, "r") as zf:
        bad = zf.testzip()
        assert bad is None, f"corrupt zip member {bad}"
        names = set(zf.namelist())
        assert not any(n.lower().endswith((".h5", ".hdf5", ".npy")) for n in names), "ZIP contains forbidden binary"
        for req in ("RESULTS_REPORT.md", "METHOD_LOCK.json", "IMPLEMENTATION_LOCK.json", "N34_MANIFEST_SHA256.json", "N34_STAGE3B_RAW_FORENSICS.json", "n34_dr4_100star_fine_manifest.json"):
            assert any(n.endswith(req) for n in names), f"zip missing {req}"
    return f"ZIP intact ({os.path.getsize(ZIP34)} B, {len(names)} members, 0 .h5/.npy)"


def check_12():
    # Non-recursive regression of Spor N33 (N33_01..N33_09 + N33_11..N33_12)
    src33 = open(
        f"{ROOT}/analysis_workspace/work_n33_20261203_gaia_dr4_200star_sub1pct_subms_pulse/scripts/audit_n33_release.py",
        encoding="utf-8",
    ).read()
    patched33 = src33.replace('        ("N33_10", check_10),\n', '')
    p33 = subprocess.run(["/usr/bin/python3", "-S", "-c", patched33], capture_output=True, text=True, check=False)
    assert p33.returncode == 0, f"N33 non-recursive rc={p33.returncode}\nSTDOUT:\n{p33.stdout}\nSTDERR:\n{p33.stderr}"
    for k in list(range(1, 10)) + [11, 12]:
        assert f"N33_{k:02d}: PASSED" in p33.stdout, f"missing N33_{k:02d}"

    # Non-recursive regression of Spor N31 (N31_01..N31_09 + N31_11)
    src31 = open(
        f"{ROOT}/analysis_workspace/work_n31_20261202_gaia_dr4_day0_bl_crossmatch/scripts/audit_n31_release.py",
        encoding="utf-8",
    ).read()
    patched31 = src31.replace('        ("N31_10", check_10),\n', '').replace('        ("N31_12", check_12),\n', '')
    p31 = subprocess.run(["/usr/bin/python3", "-S", "-c", patched31], capture_output=True, text=True, check=False)
    assert p31.returncode == 0, f"N31 non-recursive rc={p31.returncode}\nSTDOUT:\n{p31.stdout}\nSTDERR:\n{p31.stderr}"
    for k in list(range(1, 10)) + [11]:
        assert f"N31_{k:02d}: PASSED" in p31.stdout, f"missing N31_{k:02d}"

    return "Non-recursive regression PASSED: N33 (01-09,11-12) + N31 (01-09,11)"


def main():
    checks = [
        ("N34_01", check_01),
        ("N34_02", check_02),
        ("N34_03", check_03),
        ("N34_04", check_04),
        ("N34_05", check_05),
        ("N34_06", check_06),
        ("N34_07", check_07),
        ("N34_08", check_08),
        ("N34_09", check_09),
        ("N34_10", check_10),
        ("N34_11", check_11),
        ("N34_12", check_12),
    ]
    passed = 0
    for name, fn in checks:
        if run_check(name, fn):
            passed += 1
    print(f"\nN34_GAIA_DR4_405STAR_AUDIT: {passed}/{len(checks)} PASSED")
    sys.exit(0 if passed == len(checks) else 1)


if __name__ == "__main__":
    main()
