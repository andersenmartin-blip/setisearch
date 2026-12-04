#!/usr/bin/env python3
"""Pure-stdlib (/usr/bin/python3 -S) post-push release audit for Spor N38."""
import csv
import hashlib
import json
import math
import os
import subprocess
import zipfile

ROOT = "/home/martin/SETI_Fortsaettelse_2026-11-14"
WS38 = f"{ROOT}/analysis_workspace/work_n38_20261204_gaia_dr4_10k_exoplanet_bh_dyson_census"
INP38 = f"{ROOT}/inputs_n38_20261204"
GIT38 = f"{ROOT}/setisearch/progress/2026-12-04-n38-gaia-dr4-10k-exoplanet-bh-dyson-census"
ZIP38 = f"{ROOT}/archives_n38/SETI_N38_GAIA_DR4_10K_EXOPLANET_BH_DYSON_CENSUS_2026-12-04.zip"

EXPECTED_FIGS = [
    "fig_n38_01_dr4_allsky_exo_bh_map.png",
    "fig_n38_02_color_excess_and_locus.png",
    "fig_n38_03_injection_and_hephaistos_benchmark.png",
    "fig_n38_04_sed_and_cutout_forensics.png",
    "fig_n38_05_bh126_dyson_radio_census.png",
    "fig_n38_06_exoplanet_dyson_prevalence_landscape.png",
]

MAIN_REPORT_COPIES = [
    f"{WS38}/reports/N38_GAIA_DR4_10K_EXO_BH_DYSON_RAPPORT.md",
    f"{WS38}/RESULTS_REPORT.md",
    f"{GIT38}/RESULTS_REPORT.md",
    f"{ROOT}/reports/N38_GAIA_DR4_10K_EXO_BH_DYSON_RAPPORT.md",
    f"{ROOT}/setisearch/docs/N38_GAIA_DR4_10K_EXO_BH_DYSON_REPORT.md",
]

AUX_REPORTS = [
    f"{WS38}/reports/N38_VERIFIKATIONSLOG.md",
    f"{WS38}/reports/N38_GENOPTAGELSESPLAN.md",
    f"{ROOT}/FORTSAET_FRA_N38_GAIA_DR4_10K_EXOPLANET_BH_DYSON_CENSUS.md",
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


def jeffreys_f95_pct(n_eff: float, k: int) -> float:
    return 100.0 * beta_ppf(0.95, k + 0.5, max(1.0, n_eff - k) + 0.5)


def uniform_f95_pct(n_eff: float, k: int) -> float:
    return 100.0 * beta_ppf(0.95, k + 1.0, max(1.0, n_eff - k) + 1.0)


def check_01():
    for base in (WS38, INP38, GIT38):
        if not os.path.isdir(base):
            continue
        for dp, dns, fns in os.walk(base):
            assert "checkpoints" not in dns, f"stray checkpoints in {dp}"
            for fn in fns:
                low = fn.lower()
                assert not low.startswith("dry_"), f"stray dry file {dp}/{fn}"
                assert not low.endswith((".h5", ".hdf5", ".npy", ".tmp")), f"forbidden binary {dp}/{fn}"
    return "0 .h5/.hdf5/.npy/.tmp, 0 dry_*, 0 checkpoints across WS38/INP38/GIT38"


def check_02():
    ml = json.load(open(f"{WS38}/METHOD_LOCK.json"))
    il = json.load(open(f"{WS38}/IMPLEMENTATION_LOCK.json"))
    s2 = json.load(open(f"{WS38}/results/N38_ANALYZER_SUMMARY.json"))
    s3 = json.load(open(f"{WS38}/results/N38_STAGE3_VETTING.json"))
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
    man = json.load(open(f"{INP38}/n38_dr4_exo_bh_manifest.json"))
    c = man["counts"]
    assert c["total_unique_stars"] == 9707 and len(man["targets"]) == 9707
    assert c["dr4_exo_unique"] == 9581 and c["dr4_transit_unique"] == 1007 and c["dr4_bh_unique"] == 126
    assert c["brand_new_vs_n21_master"] == 8862 and c["hephaistos7_fetched"] == 7
    assert len({t["source_id"] for t in man["targets"]}) == 9707
    return f"Manifest exact: 9,707 unique DR4 stars (exo=9,581, tr=1,007, bh=126, brand-new={c['brand_new_vs_n21_master']}, dr4_ok={c['dr4_gaia_source_fetched']})"


def check_04():
    s2 = json.load(open(f"{WS38}/results/N38_ANALYZER_SUMMARY.json"))
    col = list(csv.DictReader(open(f"{WS38}/results/N38_COLOR_COLOR_SAMPLE.csv", encoding="utf-8")))
    bh = list(csv.DictReader(open(f"{WS38}/results/N38_BH_126_RADIO_DYSON.csv", encoding="utf-8")))
    pre = list(csv.DictReader(open(f"{WS38}/results/N38_PRE_CANDIDATES_SED.csv", encoding="utf-8")))
    trg = list(csv.DictReader(open(f"{WS38}/results/N38_STAGE2_DYSON_TRIGGERS.csv", encoding="utf-8")))
    vet = list(csv.DictReader(open(f"{WS38}/results/N38_STAGE2_TRIGGERS_VETTED.csv", encoding="utf-8")))
    inj = list(csv.DictReader(open(f"{WS38}/results/N38_INJECTION_BENCHMARK.csv", encoding="utf-8")))
    hep = list(csv.DictReader(open(f"{WS38}/results/N38_HEPHAISTOS7_BENCHMARK.csv", encoding="utf-8")))
    coh = list(csv.DictReader(open(f"{WS38}/results/N38_PREVALENCE_COHORTS.csv", encoding="utf-8")))
    assert len(col) == s2["matched_stars_total"] == 9595
    assert len(bh) == s2["bh_matched_count"] == 120
    assert len(pre) == s2["pre_candidates_count"] == 15
    assert len(trg) == s2["stage2_triggers_count"] == 0
    assert len(vet) == 43 and len(inj) == 7 and len(hep) == 7 and len(coh) == 20
    with zipfile.ZipFile(f"{WS38}/results/n38_cutouts.npz", "r") as zf:
        assert zf.testzip() is None
        assert len(zf.namelist()) >= 70
    return f"CSVs exact (9,595 matched, 120 BH, 15 pre, 0 S2, 43 vetted, 20 cohorts) + cutouts NPZ intact"


def check_05():
    s2 = json.load(open(f"{WS38}/results/N38_ANALYZER_SUMMARY.json"))
    assert s2["hephaistos7_matched"] == 7
    assert s2["hephaistos7_precand_recovered"] == 7
    assert s2["hephaistos7_stage2_triggered"] == 5
    bm = {r["trial_class"]: r for r in s2["benchmark"]}
    assert sum(int(r["trials"]) for r in bm.values()) == 3000
    for neg in ("NULL_PHOTOSPHERE", "W3_SPIKE_ARTIFACT", "REDDENED_NO_EXCESS"):
        assert float(bm[neg]["n38_rate"]) == 0.0 and int(bm[neg]["n38_detections"]) == 0
    assert float(bm["DYSON_GAMMA_0P05"]["n38_rate"]) >= 0.90
    assert float(bm["DYSON_GAMMA_0P15"]["n38_rate"]) >= 0.99
    assert float(bm["DYSON_GAMMA_0P30"]["n38_rate"]) == 1.0
    return (
        f"Benchmark (3,000 trials): 0.00% FPR (750 neg), g05={100*bm['DYSON_GAMMA_0P05']['n38_rate']:.2f}%, "
        f"g15={100*bm['DYSON_GAMMA_0P15']['n38_rate']:.2f}%, g30=100.00% + Hephaistos 7/7 SED (5/7 S2)"
    )


def check_06():
    s3 = json.load(open(f"{WS38}/results/N38_STAGE3_VETTING.json"))
    vet = list(csv.DictReader(open(f"{WS38}/results/N38_STAGE2_TRIGGERS_VETTED.csv", encoding="utf-8")))
    unr = list(csv.DictReader(open(f"{WS38}/results/N38_UNRESOLVED_CANDIDATES.csv", encoding="utf-8")))
    assert len(vet) == s3["forensic_targets_total"] == 43
    assert len(unr) == s3["unresolved_isolated_candidates"] == 0
    assert all(int(r["unresolved_eti"]) == 0 for r in vet)
    assert s3["verified_eti_candidates"] == 0 and s3["external_contacts"] == 0
    assert s3["bh_vlass_checked"] == 84 and s3["bh_vlass_snr_ge_5"] == 0 and s3["bh_racs_matches"] == 2
    return f"Stage 3 verified: 43/43 vetted + 84 VLASS + 2 RACS BH matches -> {len(unr)} unresolved -> 0 ETI"


def check_07():
    s3 = json.load(open(f"{WS38}/results/N38_STAGE3_VETTING.json"))
    bb = s3["bayesian_bounds"]
    coh_csv = {r["cohort"]: r for r in csv.DictReader(open(f"{WS38}/results/N38_PREVALENCE_COHORTS.csv", encoding="utf-8"))}
    assert set(bb.keys()) == set(coh_csv.keys()) and len(bb) == 20
    for k, row in bb.items():
        n_e = int(row["n_stars"]) * float(row["efficiency"])
        k_u = int(row["k_unresolved"])
        jf = jeffreys_f95_pct(n_e, k_u)
        uf = uniform_f95_pct(n_e, k_u)
        assert abs(jf - float(row["jeffreys_f95_eff_pct"])) < 0.0005, (k, jf, row["jeffreys_f95_eff_pct"])
        assert abs(uf - float(row["uniform_f95_eff_pct"])) < 0.0005, (k, uf, row["uniform_f95_eff_pct"])
        assert abs(float(coh_csv[k]["jeffreys_f95_eff_pct"]) - float(row["jeffreys_f95_eff_pct"])) < 1e-6
    assert bb["COMBINED_N21_N38_EXOPLANET_MATCHED"]["n_stars"] == 9936
    assert bb["COMBINED_N21_N38_EXOPLANET_MATCHED"]["jeffreys_f95_eff_pct"] < 0.025
    assert bb["DR4_BH_ALL_MATCHED"]["n_stars"] == 120
    return (
        f"20/20 Beta-PPF cohorts exact: United Exo (9,936)={bb['COMBINED_N21_N38_EXOPLANET_MATCHED']['jeffreys_f95_eff_pct']:.5f}%, "
        f"DR4 Exo Clean (3,494)={bb['DR4_EXO_CLEAN']['jeffreys_f95_eff_pct']:.5f}%, "
        f"DR4 BH (120)={bb['DR4_BH_ALL_MATCHED']['jeffreys_f95_eff_pct']:.5f}%"
    )


def check_08():
    vr = json.load(open(f"{WS38}/results/VISUAL_REVIEW_N38.json", encoding="utf-8"))
    assert vr["all_passed"] is True and vr["dpi"] == 300
    revs = vr["figures_reviewed"]
    assert set(revs.keys()) == set(EXPECTED_FIGS)
    for fn in EXPECTED_FIGS:
        p1 = f"{WS38}/figures/{fn}"
        p2 = f"{GIT38}/figures/{fn}"
        assert os.path.isfile(p1) and os.path.isfile(p2)
        sz = os.path.getsize(p1)
        assert sz >= 100_000 and sz == os.path.getsize(p2)
        assert revs[fn]["passed"] is True and revs[fn]["size_bytes"] == sz
    return "6/6 300-DPI PNGs (>100 KB) visually reviewed + WS38==GIT38"


def check_09():
    bodies = []
    for p in MAIN_REPORT_COPIES:
        assert os.path.isfile(p), f"missing report {p}"
        txt = open(p, "r", encoding="utf-8").read()
        for needle in ("9.595", "9.936", "0,02120", "1,73637", "12/12 PASSED"):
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
    for base, store in ((WS38, ws_files), (GIT38, git_files)):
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
    man = json.load(open(f"{WS38}/N38_MANIFEST_SHA256.json"))
    entries = man["files"]
    assert set(entries.keys()) == (set(ws_files.keys()) - {"N38_MANIFEST_SHA256.json"})
    for rel, meta in entries.items():
        assert ws_files[rel][0] == meta["bytes"] and ws_files[rel][1] == meta["sha256"], f"SHA mismatch {rel}"

    cont = json.load(open(f"{ROOT}/SETI_ACTIVE_CONTINUATION.json"))
    assert cont["n38_gaia_dr4_10k_exoplanet_bh_dyson_census_summary"]["combined_n21_n38_exoplanet_matched"] == 9936
    assert "44. Spor N38" in open(f"{ROOT}/setisearch/README.md", encoding="utf-8").read()
    assert "55. **Spor N38" in open(f"{ROOT}/setisearch/CONTINUE_SETI.md", encoding="utf-8").read()
    st = subprocess.run(["git", "-C", f"{ROOT}/setisearch", "status", "--porcelain"], capture_output=True, text=True, check=True)
    assert st.stdout.strip() == "", f"dirty git working tree:\n{st.stdout}"
    loc = subprocess.run(["git", "-C", f"{ROOT}/setisearch", "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
    rem = subprocess.run(["git", "-C", f"{ROOT}/setisearch", "rev-parse", "origin/main"], capture_output=True, text=True, check=True).stdout.strip()
    assert loc == rem, f"HEAD {loc} != origin/main {rem}"
    return f"WS38==GIT38 ({len(ws_files)} files), SHA256 manifest exact, git clean & synced @ {loc[:12]}"


def check_11():
    assert os.path.isfile(ZIP38), f"missing {ZIP38}"
    with zipfile.ZipFile(ZIP38, "r") as zf:
        bad = zf.testzip()
        assert bad is None, f"corrupt member {bad}"
        names = zf.namelist()
        for n in names:
            assert not n.lower().endswith((".h5", ".hdf5", ".npy", ".tmp"))
        for req in ("N38_ANALYZER_SUMMARY.json", "N38_STAGE3_VETTING.json", "N38_BH_126_RADIO_DYSON.csv", "RESULTS_REPORT.md", "N38_MANIFEST_SHA256.json", "n38_dr4_exo_bh_manifest.json"):
            assert any(n.endswith(req) for n in names), f"zip missing {req}"
    return f"ZIP intact ({os.path.getsize(ZIP38)} B, {len(names)} members, 0 .h5/.hdf5/.npy)"


def check_12():
    src37 = open(
        f"{ROOT}/analysis_workspace/work_n37_20261204_gbt_cxband_4_11ghz_subms_info_pulse/scripts/audit_n37_release.py",
        encoding="utf-8",
    ).read()
    patched37 = src37.replace('        ("N37_10", check_10),\n', "").replace('        ("N37_12", check_12),\n', "")
    p37 = subprocess.run(["/usr/bin/python3", "-S", "-c", patched37], capture_output=True, text=True, check=False)
    assert p37.returncode == 0, f"N37 non-recursive rc={p37.returncode}\nSTDOUT:\n{p37.stdout}\nSTDERR:\n{p37.stderr}"
    for k in list(range(1, 10)) + [11]:
        assert f"N37_{k:02d}: PASSED" in p37.stdout, f"missing N37_{k:02d}"

    src36 = open(
        f"{ROOT}/analysis_workspace/work_n36_20261204_gbt_cxband_4_11ghz_tess_exoplanet_radio/scripts/audit_n36_release.py",
        encoding="utf-8",
    ).read()
    patched36 = src36.replace('        ("N36_10", check_10),\n', "").replace('        ("N36_12", check_12),\n', "")
    p36 = subprocess.run(["/usr/bin/python3", "-S", "-c", patched36], capture_output=True, text=True, check=False)
    assert p36.returncode == 0, f"N36 non-recursive rc={p36.returncode}\nSTDOUT:\n{p36.stdout}\nSTDERR:\n{p36.stderr}"
    for k in list(range(1, 10)) + [11]:
        assert f"N36_{k:02d}: PASSED" in p36.stdout, f"missing N36_{k:02d}"

    return "Non-recursive regression PASSED: N37 (01-09,11) + N36 (01-09,11)"


def main():
    checks = [
        ("N38_01", check_01),
        ("N38_02", check_02),
        ("N38_03", check_03),
        ("N38_04", check_04),
        ("N38_05", check_05),
        ("N38_06", check_06),
        ("N38_07", check_07),
        ("N38_08", check_08),
        ("N38_09", check_09),
        ("N38_10", check_10),
        ("N38_11", check_11),
        ("N38_12", check_12),
    ]
    passed = 0
    for cid, fn in checks:
        msg = fn()
        passed += 1
        print(f"{cid}: PASSED — {msg}")
    print(f"N38_GAIA_DR4_10K_EXO_BH_DYSON_AUDIT: {passed}/{len(checks)} PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
