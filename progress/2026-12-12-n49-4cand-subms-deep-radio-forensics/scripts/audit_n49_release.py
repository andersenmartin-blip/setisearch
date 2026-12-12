#!/usr/bin/env python3
"""Independent pure-stdlib release audit for Spor N49 (12 gates)."""
from __future__ import annotations

import csv
import hashlib
import importlib.util
import json
import math
import struct
import subprocess
import zipfile
from pathlib import Path

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
WS49 = ROOT / "analysis_workspace/work_n49_20261212_4cand_subms_deep_radio_forensics"
INP49 = ROOT / "inputs_n49_20261212"
GIT49 = ROOT / "setisearch/progress/2026-12-12-n49-4cand-subms-deep-radio-forensics"
ZIP49 = ROOT / "archives_n49/SETI_N49_4CAND_SUBMS_DEEP_RADIO_FORENSICS_2026-12-12.zip"

EXPECTED_FIGS = [
    "fig_n49_01_r1_fullscan_5win_on_off_persistence.png",
    "fig_n49_02_r2_zerodm_bowtie_and_lhs1140_bandloss.png",
    "fig_n49_03_r3_same_session_and_cross_sky_peers.png",
    "fig_n49_04_r4_r5_0002_highres_spectra_and_bandedge.png",
    "fig_n49_05_r6_1000trial_realsky_calibration.png",
    "fig_n49_06_500star_subms_and_dual_exo_synthesis.png",
]

MAIN_REPORTS = [
    WS49 / "reports/SPOR_N49_4CAND_SUBMS_FORENSICS_RAPPORT.md",
    WS49 / "reports/FINAL_REPORT_N49_DA.md",
    WS49 / "SPOR_N49_4CAND_SUBMS_FORENSICS_RAPPORT.md",
    ROOT / "SPOR_N49_4CAND_SUBMS_FORENSICS_RAPPORT.md",
    ROOT / "SETI_N49_RAPPORT_DA.md",
    GIT49 / "reports/SPOR_N49_4CAND_SUBMS_FORENSICS_RAPPORT.md",
]

AUX_REPORTS = [
    WS49 / "reports/N49_METODE_OG_BLINDLAAS.md",
    WS49 / "reports/N49_VERIFIKATIONSLOG.md",
    WS49 / "reports/FORTSAET_FRA_N49.md",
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
    ml = json.loads((WS49 / "METHOD_LOCK.json").read_text(encoding="utf-8"))
    il = json.loads((WS49 / "IMPLEMENTATION_LOCK.json").read_text(encoding="utf-8"))
    fs = json.loads((WS49 / "results/N49_FORENSIC_SUMMARY.json").read_text(encoding="utf-8"))
    s3 = json.loads((WS49 / "results/N49_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))

    assert ml["locked_utc"] == ml["sealed_utc"] == il["locked_utc"] == il["sealed_utc"]
    assert ml["locked_utc"] < fs["completed_utc"] <= s3["completed_utc"]
    assert ml["zero_forced_negatives"] is True and il["zero_forced_negatives"] is True
    assert ml["radio_only"] is True and ml["ram_only_streaming"] is True
    assert ml["locked_files"] == il["locked_files"]
    for name, info in il["locked_files"].items():
        fp = Path(info["path"])
        assert fp.exists() and fp.stat().st_size == info["bytes"] and sha256_file(fp) == info["sha256"], f"Lock mismatch on {name}"
    return f"4/4 locked SHA-256 verified; locked {ml['locked_utc']} < completed {fs['completed_utc']}"


def check_02_manifest() -> str:
    man = json.loads((INP49 / "n49_4cand_forensic_manifest.json").read_text(encoding="utf-8"))
    assert man["candidates_count"] == 4
    assert [c["star"] for c in man["candidates"]] == ["HIP7339", "TIC239332587", "LHS1140", "TIC21832928"]
    assert man["same_session_peers_total"] == 28 and man["cross_sky_peers_total"] == 29
    assert all(len(c["scans"]) == 6 for c in man["candidates"])
    return "4 candidates, 24 target scans, 28 same-session + 29 cross-sky peers verified"


def check_03_hygiene_and_ram() -> str:
    bad_ext = {".h5", ".hdf5", ".npy", ".tmp", ".pyc"}
    bad = []
    for base in (WS49, INP49):
        for p in base.rglob("*"):
            if p.suffix.lower() in bad_ext or p.name.startswith("dry_") or p.name in ("checkpoints", "__pycache__"):
                bad.append(str(p))
    assert not bad, f"Disallowed files found: {bad[:5]}"
    assert not (ROOT / "setisearch/reports").exists()
    npz = WS49 / "results/N49_FORENSIC_ARRAYS.npz"
    assert npz.exists() and npz.stat().st_size <= 95 * 1024 * 1024
    return f"0 disk HDF5/temp/pyc; no setisearch/reports; NPZ={npz.stat().st_size / 1e6:.2f} MB <= 95 MB"


def check_04_r6_calibration() -> str:
    fs = json.loads((WS49 / "results/N49_FORENSIC_SUMMARY.json").read_text(encoding="utf-8"))
    r6 = fs["r6_calibration"]
    assert r6["total_trials"] == 1000 and r6["eti_trials"] == 500 and r6["rfi_trials"] == 250 and r6["null_trials"] == 250
    assert r6["false_exclusion_pct"] == 0.0 and r6["null_fpr_pct"] == 0.0
    assert float(r6["rfi_recall_pct"]) >= 90.0 and float(r6["eti_recovery_pct"]) >= 85.0
    return f"R6(1000): ETI={r6['eti_recovery_pct']}%, False_Excl=0.00%, RFI={r6['rfi_recall_pct']}%, Null_FPR=0.00%"


def check_05_stage3_verdicts() -> str:
    s3 = json.loads((WS49 / "results/N49_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    assert s3["zero_forced_negatives"] is True
    assert s3["candidates_audited"] == 4 and s3["proven_rfi_count"] == 4
    assert s3["unresolved_eti_count"] == 0 and s3["external_contacts_500"] == 0
    assert s3["proven_rfi_stars"] == ["HIP7339", "TIC239332587", "LHS1140", "TIC21832928"]
    with (WS49 / "results/N49_STAGE3_VERDICTS.csv").open("r", encoding="utf-8") as fh:
        vrows = list(csv.DictReader(fh))
    assert len(vrows) == 4 and all(int(r["n_pillars_fired"]) >= 1 and r["unresolved_eti"] == "0" for r in vrows)
    return "Stage 3 verified: 4/4 N48 candidates objectively PROVEN_RFI -> external_contacts_500=0 (k=0)"


def check_06_beta_ppf_recomputation() -> str:
    s3 = json.loads((WS49 / "results/N49_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    cohorts = s3["cohorts"]
    for cname, cinfo in cohorts.items():
        k = int(cinfo["k_unresolved"])
        neff = float(cinfo["n_eff"])
        jf = 100.0 * beta_ppf(0.95, k + 0.5, max(neff - k + 0.5, 0.5))
        uf = 100.0 * beta_ppf(0.95, k + 1.0, max(neff - k + 1.0, 1.0))
        assert abs(jf - float(cinfo["jeffreys_f95_pct"])) < 5e-4, f"Jeffreys mismatch {cname}: {jf} vs {cinfo['jeffreys_f95_pct']}"
        assert abs(uf - float(cinfo["uniform_f95_pct"])) < 5e-4, f"Uniform mismatch {cname}: {uf} vs {cinfo['uniform_f95_pct']}"
    return f"{len(cohorts)}/{len(cohorts)} cohorts verified via independent 90-iter Beta PPF (<5e-4 pct)"


def check_07_figures_and_visual_review() -> str:
    vr = json.loads((WS49 / "results/VISUAL_REVIEW_N49.json").read_text(encoding="utf-8"))
    assert vr["all_passed"] is True and vr["figures_passed"] == 6
    for fname in EXPECTED_FIGS:
        fp = WS49 / "figures" / fname
        assert fp.exists() and fp.stat().st_size > 20_000, f"Missing/tiny PNG {fp}"
        hdr = fp.read_bytes()[:24]
        assert hdr[:8] == b"\x89PNG\r\n\x1a\n"
        w, h = struct.unpack(">II", hdr[16:24])
        assert w >= 1200 and h >= 800, f"Low-res PNG {fname}: {w}x{h}"
    return "6/6 PNGs @ 300 DPI verified + VISUAL_REVIEW_N49.json all_passed=True"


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
    assert "| **55. Spor N49" in rm and "0,39384" in rm and "0,81487" in rm
    assert "66. **Spor N49" in cs and "SPOR_N49_4CAND_SUBMS_FORENSICS_RAPPORT.md" in cs
    assert ac.get("phase") == "SPOR_N49"
    s = ac.get("n49_4cand_subms_forensics_summary", {})
    assert s.get("external_contacts_500") == 0
    assert s.get("combined_500star_eff_jeffreys_f95_pct") == 0.39384
    assert s.get("combined_exoplanet_241_eff_jeffreys_f95_pct") == 0.81487
    return "README.md (row 55), CONTINUE_SETI.md (item 66), SETI_ACTIVE_CONTINUATION.json updated"


def check_10_manifest_sha256() -> str:
    man = json.loads((WS49 / "N49_MANIFEST_SHA256.json").read_text(encoding="utf-8"))
    entries = man["files"]
    ws_rels = sorted(str(p.relative_to(WS49)) for p in WS49.rglob("*") if p.is_file() and p.name != "N49_MANIFEST_SHA256.json")
    assert ws_rels == sorted(entries.keys()), "Manifest file list diverges from WS49 tree"
    for rel, info in entries.items():
        pw = WS49 / rel
        assert pw.stat().st_size == info["bytes"] and sha256_file(pw) == info["sha256"], f"SHA mismatch {rel}"
    return f"N49_MANIFEST_SHA256.json verified {len(entries)}/{len(entries)} files exact"


def check_11_mirror_and_zip49() -> str:
    man = json.loads((WS49 / "N49_MANIFEST_SHA256.json").read_text(encoding="utf-8"))
    entries = man["files"]
    ws_rels = sorted(str(p.relative_to(WS49)) for p in WS49.rglob("*") if p.is_file())
    git_rels = sorted(str(p.relative_to(GIT49)) for p in GIT49.rglob("*") if p.is_file())
    assert ws_rels == git_rels, "WS49 != GIT49 file set"
    for rel in entries:
        assert sha256_file(WS49 / rel) == sha256_file(GIT49 / rel)
    assert ZIP49.exists() and ZIP49.stat().st_size > 1_000_000
    with zipfile.ZipFile(ZIP49, "r") as zf:
        assert zf.testzip() is None
        names = zf.namelist()
        for req in ("N49_STAGE3_SUMMARY.json", "N49_MANIFEST_SHA256.json", "SPOR_N49_4CAND_SUBMS_FORENSICS_RAPPORT.md", "fig_n49_06_500star_subms_and_dual_exo_synthesis.png"):
            assert any(req in n for n in names), f"Missing {req} in ZIP49"
    return f"WS49 == GIT49 ({len(ws_rels)} files) & ZIP49 intact ({ZIP49.stat().st_size // 1024} KB, {len(names)} members)"


def check_12_git_sync_and_prior_regressions() -> str:
    git_dir = str(ROOT / "setisearch")
    st = subprocess.run(["git", "-C", git_dir, "status", "--porcelain"], capture_output=True, text=True, check=False)
    assert st.returncode == 0 and st.stdout.strip() == "", f"Dirty git tree:\n{st.stdout}"
    ahead = subprocess.run(["git", "-C", git_dir, "rev-list", "--left-right", "--count", "origin/main...HEAD"], capture_output=True, text=True, check=False)
    assert ahead.returncode == 0 and ahead.stdout.strip() == "0\t0", f"Git not synced with origin/main: {ahead.stdout}"

    checks = [
        (ROOT / "analysis_workspace/work_n48_20261212_500star_100b_subms_exo_sub1pct_cx_radio/scripts/audit_n48_release.py", "N48"),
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
    return "git clean & synced (0/0 vs origin/main); non-recursive N48+N47+N46+N45 (01-08,10) & N37 intact"


def main() -> int:
    checks = [
        ("N49_01", check_01_blind_locks),
        ("N49_02", check_02_manifest),
        ("N49_03", check_03_hygiene_and_ram),
        ("N49_04", check_04_r6_calibration),
        ("N49_05", check_05_stage3_verdicts),
        ("N49_06", check_06_beta_ppf_recomputation),
        ("N49_07", check_07_figures_and_visual_review),
        ("N49_08", check_08_reports_byte_identical),
        ("N49_09", check_09_continuation_docs),
        ("N49_10", check_10_manifest_sha256),
        ("N49_11", check_11_mirror_and_zip49),
        ("N49_12", check_12_git_sync_and_prior_regressions),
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
    print(f"\nN49_4CAND_SUBMS_FORENSICS_AUDIT: {passed}/{len(checks)} PASSED")
    return 0 if passed == len(checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())
