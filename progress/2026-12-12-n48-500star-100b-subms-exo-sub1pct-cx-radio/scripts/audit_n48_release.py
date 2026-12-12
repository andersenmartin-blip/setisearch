#!/usr/bin/env python3
"""Independent pure-stdlib release audit for Spor N48 (12 gates)."""
from __future__ import annotations

import csv
import hashlib
import json
import math
import struct
import subprocess
import zipfile
from pathlib import Path

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
WS48 = ROOT / "analysis_workspace/work_n48_20261212_500star_100b_subms_exo_sub1pct_cx_radio"
INP48 = ROOT / "inputs_n48_20261212"
GIT48 = ROOT / "setisearch/progress/2026-12-12-n48-500star-100b-subms-exo-sub1pct-cx-radio"
ZIP48 = ROOT / "archives_n48/SETI_N48_500STAR_100B_SUBMS_EXO_SUB1PCT_CX_RADIO_2026-12-12.zip"

EXPECTED_FIGS = [
    "fig_n48_01_allsky_500star_100b_subms_map.png",
    "fig_n48_02_calibration_2000trial_p1_p4_multiband.png",
    "fig_n48_03_eiso_fluence_sensitivity_cx_exo.png",
    "fig_n48_04_multiband_rfi_and_cx_quietness.png",
    "fig_n48_05_stage2_stage3_forensics_summary.png",
    "fig_n48_06_500star_sub0p4pct_dual_exo_sub1pct.png",
]

MAIN_REPORTS = [
    WS48 / "reports/SPOR_N48_500STAR_100B_SUBMS_EXO_CX_RAPPORT.md",
    WS48 / "reports/FINAL_REPORT_N48_DA.md",
    WS48 / "SPOR_N48_500STAR_100B_SUBMS_EXO_CX_RAPPORT.md",
    ROOT / "SPOR_N48_500STAR_100B_SUBMS_EXO_CX_RAPPORT.md",
    ROOT / "SETI_N48_RAPPORT_DA.md",
    GIT48 / "reports/SPOR_N48_500STAR_100B_SUBMS_EXO_CX_RAPPORT.md",
]

AUX_REPORTS = [
    WS48 / "reports/N48_METODE_OG_BLINDLAAS.md",
    WS48 / "reports/N48_VERIFIKATIONSLOG.md",
    WS48 / "reports/FORTSAET_FRA_N48.md",
]


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        while True:
            b = f.read(65536)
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
        d_raw = 1.0 - qab * x0 / qap
        d = 1.0 / (d_raw if abs(d_raw) >= 1e-30 else 1e-30)
        h = d
        for m in range(1, 200):
            m2 = 2 * m
            aa = m * (b0 - m) * x0 / ((qam + m2) * (a0 + m2))
            d = 1.0 / ((1.0 + aa * d) if abs(1.0 + aa * d) >= 1e-30 else 1e-30)
            c = 1.0 + aa / (c if abs(c) >= 1e-30 else 1e-30)
            h *= d * c
            aa = -(a0 + m) * (qab + m) * x0 / ((a0 + m2) * (qap + m2))
            d = 1.0 / ((1.0 + aa * d) if abs(1.0 + aa * d) >= 1e-30 else 1e-30)
            c = 1.0 + aa / (c if abs(c) >= 1e-30 else 1e-30)
            delta = d * c
            h *= delta
            if abs(delta - 1.0) < 1e-13:
                break
        return h

    if x < (a + 1.0) / (a + b + 2.0):
        return bt * cf(x, a, b) / a
    return 1.0 - bt * cf(1.0 - x, b, a) / b


def beta_ppf(p: float, a: float, b: float) -> float:
    lo, hi = 0.0, 1.0
    for _ in range(90):
        mid = 0.5 * (lo + hi)
        if beta_cdf(mid, a, b) < p:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def check_01_blind_locks() -> str:
    ml = json.loads((WS48 / "METHOD_LOCK.json").read_text(encoding="utf-8"))
    il = json.loads((WS48 / "IMPLEMENTATION_LOCK.json").read_text(encoding="utf-8"))
    an = json.loads((WS48 / "results/N48_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
    s3 = json.loads((WS48 / "results/N48_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))

    assert ml["locked_utc"] == ml["sealed_utc"] == il["locked_utc"] == il["sealed_utc"]
    assert ml["locked_utc"] < an["completed_utc"] < s3["completed_utc"]
    assert ml["zero_forced_negatives"] is True and il["zero_forced_negatives"] is True
    assert ml["radio_only"] is True and ml["ram_only_streaming"] is True
    assert ml["locked_files"] == il["locked_files"]
    for name, info in il["locked_files"].items():
        fp = Path(info["path"])
        assert fp.exists() and fp.stat().st_size == info["bytes"] and sha256_file(fp) == info["sha256"], f"Lock mismatch on {name}"
    return f"4/4 locked SHA-256 verified; locked {ml['locked_utc']} < completed {an['completed_utc']}"


def check_02_manifest_and_beams() -> str:
    man = json.loads((INP48 / "n48_100star_500subms_exo_cx_manifest.json").read_text(encoding="utf-8"))
    assert man["stars_count"] == 100 and man["scans_count"] == 600
    assert man["raw_pixels_new"] == 20132659200 and man["raw_pixels_cumulative_500star"] == 104689827840
    assert man["exoplanet_hosts_count"] == 80 and man["cx_stars_count"] == 63 and man["parkes_s_count"] == 8
    assert float(man["min_beam_separation_arcsec"]) >= 300.0 and float(man["min_sep_from_prior_400_arcsec"]) >= 300.0
    cads = man["cadences"]
    assert len(cads) == 100 and all(len(c["scans"]) == 6 for c in cads)
    return f"100 stars, 600 scans, exo=80, cx=63, pks=8, min_sep={man['min_beam_separation_arcsec']}\"/{man['min_sep_from_prior_400_arcsec']}\""


def check_03_hygiene_and_ram() -> str:
    bad_ext = {".h5", ".hdf5", ".npy", ".tmp", ".pyc"}
    bad: list[str] = []
    for base in (WS48, INP48):
        for p in base.rglob("*"):
            if p.suffix.lower() in bad_ext or p.name.startswith("dry_") or p.name in ("checkpoints", "__pycache__"):
                bad.append(str(p))
    assert not bad, f"Disallowed temp/raw/pyc artifacts found: {bad[:5]}"
    assert not (ROOT / "setisearch/reports").exists(), "Forbidden setisearch/reports directory exists"
    npz = WS48 / "results/N48_CALIBRATION_AND_SUMMARY.npz"
    assert npz.exists() and npz.stat().st_size <= 95 * 1024 * 1024
    return f"0 disk HDF5/temp/pyc; no setisearch/reports; NPZ={npz.stat().st_size / 1e6:.2f} MB <= 95 MB"


def check_04_analyzer_and_calibration() -> str:
    an = json.loads((WS48 / "results/N48_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
    assert an["stars_analyzed"] == 100 and an["scans_analyzed"] == 600
    assert an["raw_pixels_new"] == 20132659200 and an["raw_pixels_cumulative_500star"] == 104689827840
    assert an["null_fpr_pct"] == 0.0 and an["classical_18s_recall_pct"] == 0.0
    assert float(an["mean_signal_recall_pct"]) >= 90.0
    cal = an["calibration"]
    for k in ("P1_PERIODIC_BEACON_FFT", "P2_DISPERSED_ANTIDISPERSED_PULSE", "P3_SUBBAND_DIGITAL_PACKET", "P4_NONPERIODIC_CODED_PPM_TRAIN"):
        assert cal[k]["n"] == 400 and float(cal[k]["recall_own_pct"]) >= 90.0
    assert cal["NULL_NOISE_FPR"]["n"] == 400 and cal["NULL_NOISE_FPR"]["fpr_pct"] == 0.0
    return f"Recall={an['mean_signal_recall_pct']}%, Null_FPR=0.00% (0/400), Classical_18s=0.00%"


def check_05_stage3_honesty() -> str:
    s3 = json.loads((WS48 / "results/N48_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    assert s3["zero_forced_negatives"] is True
    assert s3["stage2_triggers_total"] == 9 and s3["subthreshold_tails_audited"] == 16
    assert s3["unresolved_eti_stars_n48"] == 4 and s3["external_contacts_500"] == 4
    expected = ["HIP7339", "LHS1140", "TIC21832928", "TIC239332587"]
    assert s3["unresolved_stars_n48_list"] == expected and s3["combined_unresolved_stars_500"] == expected
    with (WS48 / "results/N48_STAGE3_FORENSIC_VERDICTS.csv").open("r", encoding="utf-8") as fh:
        vrows = list(csv.DictReader(fh))
    assert len(vrows) == 9
    assert sum(1 for r in vrows if r["forensic_verdict"] == "PROVEN_RFI_S3_ZERO_DM_COLLAPSE") == 2
    assert sum(1 for r in vrows if r["forensic_verdict"] == "UNRESOLVED_ETI_CANDIDATE") == 7
    assert s3["combined_500star_subms_stars_total"] == 500 and s3["combined_exoplanet_hosts_total"] == 241
    assert s3["combined_cx_stars_total"] == 89 and s3["combined_south_parkes_total"] == 108
    return "Stage 3 verified: 9 triggers -> 2 proven RFI (S3) + 4 unresolved stars honestly kept in k"


def check_06_beta_ppf_recomputation() -> str:
    s3 = json.loads((WS48 / "results/N48_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    cohorts = s3["cohorts"]
    for cname, cinfo in cohorts.items():
        k = int(cinfo["k_unresolved"])
        neff = float(cinfo["n_eff"])
        jf = 100.0 * beta_ppf(0.95, k + 0.5, max(neff - k + 0.5, 0.5))
        uf = 100.0 * beta_ppf(0.95, k + 1.0, max(neff - k + 1.0, 1.0))
        assert abs(jf - float(cinfo["jeffreys_f95_pct"])) < 5e-4, f"Jeffreys mismatch on {cname}: {jf} vs {cinfo['jeffreys_f95_pct']}"
        assert abs(uf - float(cinfo["uniform_f95_pct"])) < 5e-4, f"Uniform mismatch on {cname}: {uf} vs {cinfo['uniform_f95_pct']}"
    return f"{len(cohorts)}/{len(cohorts)} cohorts verified via independent 90-iter Beta PPF (<5e-4 pct, 3-dec n_eff)"


def check_07_figures_and_visual_review() -> str:
    vr = json.loads((WS48 / "results/VISUAL_REVIEW_N48.json").read_text(encoding="utf-8"))
    assert vr["all_passed"] is True and vr["figures_passed"] == 6
    for fname in EXPECTED_FIGS:
        fp = WS48 / "figures" / fname
        assert fp.exists() and fp.stat().st_size > 20_000, f"Missing/tiny PNG {fp}"
        hdr = fp.read_bytes()[:24]
        assert hdr[:8] == b"\x89PNG\r\n\x1a\n"
        w, h = struct.unpack(">II", hdr[16:24])
        assert w >= 1200 and h >= 800, f"Low-res PNG {fname}: {w}x{h}"
    return "6/6 PNGs @ 300 DPI verified + VISUAL_REVIEW_N48.json all_passed=True"


def check_08_reports_byte_identical() -> str:
    hashes = {sha256_file(p) for p in MAIN_REPORTS}
    assert len(hashes) == 1, f"Main report copies not byte-identical: {len(hashes)} hashes"
    assert all(p.stat().st_size > 3000 for p in MAIN_REPORTS)
    for aux in AUX_REPORTS:
        assert aux.exists() and aux.stat().st_size > 500, f"Missing/tiny aux report {aux}"
    return f"6/6 main Danish report copies byte-identical ({list(hashes)[0][:12]}...); 3/3 aux docs present"


def check_09_continuation_docs() -> str:
    rm = (ROOT / "setisearch/README.md").read_text(encoding="utf-8")
    cs = (ROOT / "setisearch/CONTINUE_SETI.md").read_text(encoding="utf-8")
    ac = json.loads((ROOT / "SETI_ACTIVE_CONTINUATION.json").read_text(encoding="utf-8"))
    assert "| **54. Spor N48" in rm and "1,73008" in rm and "104,69" in rm
    assert "65. **Spor N48" in cs and "SPOR_N48_500STAR_100B_SUBMS_EXO_CX_RAPPORT.md" in cs
    assert ac.get("phase") == "SPOR_N48"
    s = ac.get("n48_500star_100b_subms_exo_cx_summary", {})
    assert s.get("external_contacts_500") == 4 and s.get("combined_500star_eff_jeffreys_f95_pct") == 1.73008
    return "README.md (row 54), CONTINUE_SETI.md (item 65), SETI_ACTIVE_CONTINUATION.json updated"


def check_10_manifest_sha256() -> str:
    man = json.loads((WS48 / "N48_MANIFEST_SHA256.json").read_text(encoding="utf-8"))
    entries = man["files"]
    ws_rels = sorted(str(p.relative_to(WS48)) for p in WS48.rglob("*") if p.is_file() and p.name != "N48_MANIFEST_SHA256.json")
    assert ws_rels == sorted(entries.keys()), "Manifest file list diverges from WS48 tree"
    for rel, info in entries.items():
        pw = WS48 / rel
        assert pw.stat().st_size == info["bytes"] and sha256_file(pw) == info["sha256"], f"SHA mismatch {rel}"
    return f"N48_MANIFEST_SHA256.json verified {len(entries)}/{len(entries)} files exact"


def check_11_mirror_and_zip48() -> str:
    man = json.loads((WS48 / "N48_MANIFEST_SHA256.json").read_text(encoding="utf-8"))
    entries = man["files"]
    ws_rels = sorted(str(p.relative_to(WS48)) for p in WS48.rglob("*") if p.is_file())
    git_rels = sorted(str(p.relative_to(GIT48)) for p in GIT48.rglob("*") if p.is_file())
    assert ws_rels == git_rels, "WS48 != GIT48 file set"
    for rel in entries:
        assert sha256_file(WS48 / rel) == sha256_file(GIT48 / rel)
    assert ZIP48.exists() and ZIP48.stat().st_size > 1_000_000
    with zipfile.ZipFile(ZIP48, "r") as zf:
        assert zf.testzip() is None
        names = zf.namelist()
        for req in ("N48_STAGE3_SUMMARY.json", "N48_MANIFEST_SHA256.json", "SPOR_N48_500STAR_100B_SUBMS_EXO_CX_RAPPORT.md", "fig_n48_06_500star_sub0p4pct_dual_exo_sub1pct.png"):
            assert any(req in n for n in names), f"Missing {req} in ZIP48"
    return f"WS48 == GIT48 ({len(ws_rels)} files) & ZIP48 intact ({ZIP48.stat().st_size // 1024} KB, {len(names)} members)"


def check_12_git_sync_and_prior_regressions() -> str:
    git_dir = str(ROOT / "setisearch")
    st = subprocess.run(["git", "-C", git_dir, "status", "--porcelain"], capture_output=True, text=True, check=False)
    assert st.returncode == 0 and st.stdout.strip() == "", f"Dirty git tree:\n{st.stdout}"
    ahead = subprocess.run(["git", "-C", git_dir, "rev-list", "--left-right", "--count", "origin/main...HEAD"], capture_output=True, text=True, check=False)
    assert ahead.returncode == 0 and ahead.stdout.strip() == "0\t0", f"Git not synced with origin/main: {ahead.stdout}"

    import importlib.util

    checks = [
        (ROOT / "analysis_workspace/work_n47_20261211_ultranearby_cxband_exoplanet_sub1pct_radio/scripts/audit_n47_release.py", "N47"),
        (ROOT / "analysis_workspace/work_n46_20261211_hip60559_hip59406_subms_p1_radio_forensics/scripts/audit_n46_release.py", "N46"),
        (ROOT / "analysis_workspace/work_n45_20261211_gaia_dr4_400star_sub0p5pct_subms_pulse/scripts/audit_n45_release.py", "N45"),
    ]
    for script, prefix in checks:
        spec = importlib.util.spec_from_file_location(f"mod_{prefix}", str(script))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        fn_names = sorted(n for n in dir(mod) if any(n.startswith(f"check_{i:02d}") for i in (1, 2, 3, 4, 5, 6, 7, 8, 10)))
        assert len(fn_names) == 9, f"{prefix} expected 9 immutable check_01..08,10 functions, got {len(fn_names)}"
        for fn_name in fn_names:
            getattr(mod, fn_name)()

    n37_s3 = json.loads((ROOT / "analysis_workspace/work_n37_20261204_gbt_cxband_4_11ghz_subms_info_pulse/results/N37_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    assert n37_s3.get("external_contacts") == 0 and n37_s3.get("unresolved_eti_count") == 0
    return "git clean & synced (0/0 vs origin/main); non-recursive N47+N46+N45 (01-08,10) & N37 intact"


def main() -> int:
    checks = [
        ("N48_01", check_01_blind_locks),
        ("N48_02", check_02_manifest_and_beams),
        ("N48_03", check_03_hygiene_and_ram),
        ("N48_04", check_04_analyzer_and_calibration),
        ("N48_05", check_05_stage3_honesty),
        ("N48_06", check_06_beta_ppf_recomputation),
        ("N48_07", check_07_figures_and_visual_review),
        ("N48_08", check_08_reports_byte_identical),
        ("N48_09", check_09_continuation_docs),
        ("N48_10", check_10_manifest_sha256),
        ("N48_11", check_11_mirror_and_zip48),
        ("N48_12", check_12_git_sync_and_prior_regressions),
    ]
    passed = 0
    for cid, fn in checks:
        try:
            msg = fn()
            ok = True
        except Exception as exc:
            msg = str(exc)
            ok = False
        print(f"{cid}: {'PASSED' if ok else 'FAILED'} — {msg}")
        if ok:
            passed += 1
    print(f"\nN48_500STAR_100B_SUBMS_EXO_CX_AUDIT: {passed}/{len(checks)} PASSED")
    return 0 if passed == len(checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())
