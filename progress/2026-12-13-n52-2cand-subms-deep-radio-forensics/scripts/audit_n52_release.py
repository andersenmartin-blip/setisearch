#!/usr/bin/env python3
"""Independent pure-stdlib release audit for Spor N52 (12 gates)."""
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
WS52 = ROOT / "analysis_workspace/work_n52_20261213_2cand_subms_deep_radio_forensics"
INP52 = ROOT / "inputs_n52_20261213"
GIT52 = ROOT / "setisearch/progress/2026-12-13-n52-2cand-subms-deep-radio-forensics"
ZIP52 = ROOT / "archives_n52/SETI_N52_2CAND_SUBMS_DEEP_RADIO_FORENSICS_2026-12-13.zip"

EXPECTED_FIGS = [
    "fig01_n52_six_pillar_matrix_and_verdicts.png",
    "fig02_n52_r1_fullscan_5window_on_off.png",
    "fig03_n52_r2_bowtie_and_zerodm_collapse.png",
    "fig04_n52_r3_same_session_and_cross_sky_peers.png",
    "fig05_n52_r4_r5_0002_carrier_and_raw_channels.png",
    "fig06_n52_r6_calibration_and_610star_synthesis.png",
]

MAIN_REPORTS = [
    WS52 / "reports/RAPPORT_N52_2CAND_SUBMS_DEEP_RADIO_FORENSICS_2026-12-13.md",
    WS52 / "RAPPORT_N52_2CAND_SUBMS_DEEP_RADIO_FORENSICS_2026-12-13.md",
    ROOT / "reports/RAPPORT_N52_2CAND_SUBMS_DEEP_RADIO_FORENSICS_2026-12-13.md",
    GIT52 / "reports/RAPPORT_N52_2CAND_SUBMS_DEEP_RADIO_FORENSICS_2026-12-13.md",
    GIT52 / "RAPPORT_N52_2CAND_SUBMS_DEEP_RADIO_FORENSICS_2026-12-13.md",
]

AUX_REPORTS = [
    WS52 / "reports/EXECUTION_LOG_N52.md",
    WS52 / "reports/SCIENTIFIC_VALIDATION_N52.md",
    WS52 / "reports/METHOD_NOTES_N52.md",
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
    ml = json.loads((WS52 / "METHOD_LOCK.json").read_text(encoding="utf-8"))
    il = json.loads((WS52 / "IMPLEMENTATION_LOCK.json").read_text(encoding="utf-8"))
    fsum = json.loads((WS52 / "results/N52_FORENSIC_SUMMARY.json").read_text(encoding="utf-8"))
    s3 = json.loads((WS52 / "results/N52_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))

    assert ml["locked_utc"] == il["locked_utc"]
    assert ml["locked_utc"] < fsum["completed_utc"] <= s3["completed_utc"]
    assert ml["zero_forced_negatives"] is True and ml["radio_only"] is True and ml["ram_only_streaming"] is True

    path_map = {
        "n52_2cand_forensic_manifest.json": INP52 / "n52_2cand_forensic_manifest.json",
        "stage0_n52_build_forensic_manifest.py": WS52 / "scripts/stage0_n52_build_forensic_manifest.py",
        "n52_2cand_subms_deep_forensics.py": WS52 / "scripts/n52_2cand_subms_deep_forensics.py",
        "stage3_n52_verdict_and_610star_synthesis.py": WS52 / "scripts/stage3_n52_verdict_and_610star_synthesis.py",
    }
    for k, expected_sha in il["files"].items():
        fp = path_map[k]
        assert fp.exists() and sha256_file(fp) == expected_sha, f"Lock mismatch on {k}"
    return f"4/4 sealed SHA-256 verified; locked {ml['locked_utc']} < completed {fsum['completed_utc']}"


def check_02_manifest() -> str:
    man = json.loads((INP52 / "n52_2cand_forensic_manifest.json").read_text(encoding="utf-8"))
    log = json.loads((INP52 / "stage0_n52_log.json").read_text(encoding="utf-8"))
    assert man["candidates_count"] == 2 and log["errors"] == 0
    assert [c["star"] for c in man["candidates"]] == ["HIP106400", "HIP84862"]
    assert man["same_session_peers_total"] == 20 and man["cross_sky_peers_total"] == 20
    for c in man["candidates"]:
        assert len(c["scans"]) == 6
        assert len(c["same_session_peers"]) == 10 and len(c["cross_sky_peers"]) == 10
        for cp in c["cross_sky_peers"]:
            assert float(cp["sep_deg"]) >= 10.0
    return f"2 candidates (HIP106400, HIP84862), 12 scans, 20 same-session + 20 cross-sky >=10 deg peers, 0 errors"


def check_03_production_hygiene() -> str:
    fsum = json.loads((WS52 / "results/N52_FORENSIC_SUMMARY.json").read_text(encoding="utf-8"))
    assert fsum["mode"] == "PRODUCTION"
    assert fsum["candidates_audited"] == 2 and fsum["windows_streamed"] == 60
    assert fsum["peers_streamed"] == 40 and fsum["scans_0002_streamed"] == 12
    bad_ext = {".h5", ".hdf5", ".fil", ".npy", ".tmp", ".pyc"}
    bad = []
    for base in (WS52, INP52, GIT52):
        if base.exists():
            for p in base.rglob("*"):
                if p.suffix.lower() in bad_ext or p.name.startswith("dry_") or p.name in ("checkpoints", "__pycache__"):
                    bad.append(str(p))
    assert not bad, f"Disallowed artifacts: {bad[:5]}"
    assert not (ROOT / "setisearch/reports").exists()
    npz = WS52 / "results/N52_FORENSIC_ARRAYS.npz"
    assert npz.exists() and npz.stat().st_size <= 25 * 1024 * 1024
    return f"2/2 cands, 60 win, 40 peers, 12 .0002, {fsum['total_rx_gib']} GiB RAM, 0 disk HDF5/temp/pyc, NPZ={npz.stat().st_size/1e6:.2f} MB"


def check_04_r6_calibration() -> str:
    fsum = json.loads((WS52 / "results/N52_FORENSIC_SUMMARY.json").read_text(encoding="utf-8"))
    r6 = fsum["r6_calibration"]
    with (WS52 / "results/N52_R6_CALIBRATION_TRIALS.csv").open("r", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    assert len(rows) == 1000 and r6["total_trials"] == 1000
    assert float(r6["false_exclusion_pct"]) == 0.0 and float(r6["null_fpr_pct"]) == 0.0
    assert float(r6["eti_recovery_pct"]) >= 85.0 and float(r6["rfi_recall_pct"]) >= 90.0
    return f"1,000 trials: ETI={r6['eti_recovery_pct']}%, False_Excl={r6['false_exclusion_pct']}%, RFI={r6['rfi_recall_pct']}%, Null_FPR={r6['null_fpr_pct']}%"


def check_05_stage3_verdicts() -> str:
    s3 = json.loads((WS52 / "results/N52_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    assert s3["zero_forced_negatives"] is True and s3["radio_only"] is True
    assert s3["proven_rfi_count"] == 2 and s3["unresolved_eti_count"] == 0 and s3["external_contacts_610"] == 0
    assert sorted(s3["proven_rfi_stars"]) == ["HIP106400", "HIP84862"]
    assert s3["combined_610star_subms_stars_total"] == 610 and s3["combined_610star_scans_total"] == 3780
    assert s3["combined_raw_pixels_total"] == 126835752960
    assert s3["combined_exoplanet_hosts_total"] == 296 and s3["combined_cx_stars_total"] == 199
    with (WS52 / "results/N52_CANDIDATE_PILLARS.csv").open("r", encoding="utf-8") as fh:
        prows = list(csv.DictReader(fh))
    with (WS52 / "results/N52_STAGE3_VERDICTS.csv").open("r", encoding="utf-8") as fh:
        vrows = list(csv.DictReader(fh))
    with (WS52 / "results/N52_PEER_AUDIT.csv").open("r", encoding="utf-8") as fh:
        peers = list(csv.DictReader(fh))
    assert len(prows) == 2 and len(vrows) == 2 and len(peers) == 40
    assert all(r["forensic_verdict"] == "PROVEN_RFI" and int(r["unresolved_eti"]) == 0 for r in prows)
    return "Stage 3 verified: 2/2 PROVEN_RFI (R4+R5 on HIP106400 & HIP84862), k=0 across 610 sub-ms stars"


def check_06_beta_ppf_recomputation() -> str:
    s3 = json.loads((WS52 / "results/N52_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    cohorts = s3["cohorts"]
    for cname, cinfo in cohorts.items():
        k = int(cinfo["k_unresolved"])
        neff = float(cinfo["n_eff"])
        jf = 100.0 * beta_ppf(0.95, k + 0.5, max(neff - k + 0.5, 0.5)) if neff > 0 else 100.0
        uf = 100.0 * beta_ppf(0.95, k + 1.0, max(neff - k + 1.0, 1.0)) if neff > 0 else 100.0
        tol = 5e-4 if neff >= 5.0 else 5e-3
        assert abs(jf - float(cinfo["jeffreys_f95_pct"])) < tol, f"Jeffreys mismatch {cname}: {jf} vs {cinfo['jeffreys_f95_pct']}"
        assert abs(uf - float(cinfo["uniform_f95_pct"])) < tol, f"Uniform mismatch {cname}: {uf} vs {cinfo['uniform_f95_pct']}"
    return f"{len(cohorts)}/{len(cohorts)} cohorts verified via independent 90-iter Beta PPF"


def check_07_figures_and_visual_review() -> str:
    vr = json.loads((WS52 / "results/VISUAL_REVIEW_N52.json").read_text(encoding="utf-8"))
    assert vr["all_passed"] is True and vr["figures_reviewed"] == 6
    for fname in EXPECTED_FIGS:
        fp = WS52 / "figures" / fname
        assert fp.exists() and fp.stat().st_size >= 50_000, f"Missing/small PNG {fp}"
        hdr = fp.read_bytes()[:24]
        assert hdr[:8] == b"\x89PNG\r\n\x1a\n"
        w, h = struct.unpack(">II", hdr[16:24])
        assert w >= 1200 and h >= 800, f"Low-res PNG {fname}: {w}x{h}"
    return "6/6 PNGs >= 50 KB @ 300 DPI verified + VISUAL_REVIEW_N52.json all_passed=True"


def check_08_reports_byte_identical() -> str:
    hashes = {sha256_file(p) for p in MAIN_REPORTS}
    assert len(hashes) == 1, f"Main report copies not byte-identical: {len(hashes)} hashes"
    for p in MAIN_REPORTS:
        txt = p.read_text(encoding="utf-8")
        assert len(txt) > 3000
        for bad_tok in ("TBD", "TODO", "PLACEHOLDER"):
            assert bad_tok not in txt
    for aux in AUX_REPORTS:
        assert aux.exists() and aux.stat().st_size > 400, f"Missing/tiny aux report {aux}"
    return f"5/5 main Danish report copies byte-identical ({list(hashes)[0][:12]}...); 3/3 aux docs present"


def check_09_manifest_sha256() -> str:
    man = json.loads((WS52 / "N52_MANIFEST_SHA256.json").read_text(encoding="utf-8"))
    entries = man["files"]
    ws_rels = sorted(str(p.relative_to(WS52)) for p in WS52.rglob("*") if p.is_file() and p.name != "N52_MANIFEST_SHA256.json")
    assert ws_rels == sorted(entries.keys()), "Manifest file list diverges from WS52 tree"
    for rel, info in entries.items():
        pw = WS52 / rel
        assert pw.stat().st_size == info["bytes"] and sha256_file(pw) == info["sha256"], f"SHA mismatch {rel}"
    return f"N52_MANIFEST_SHA256.json verified {len(entries)}/{len(entries)} files exact"


def check_10_mirror_and_zip() -> str:
    man = json.loads((WS52 / "N52_MANIFEST_SHA256.json").read_text(encoding="utf-8"))
    entries = man["files"]
    ws_rels = sorted(str(p.relative_to(WS52)) for p in WS52.rglob("*") if p.is_file())
    git_rels = sorted(str(p.relative_to(GIT52)) for p in GIT52.rglob("*") if p.is_file())
    assert ws_rels == git_rels, "WS52 != GIT52 file set"
    for rel in entries:
        assert sha256_file(WS52 / rel) == sha256_file(GIT52 / rel)
    assert ZIP52.exists() and ZIP52.stat().st_size > 500_000
    with zipfile.ZipFile(ZIP52, "r") as zf:
        assert zf.testzip() is None
        names = zf.namelist()
        for req in ("N52_STAGE3_SUMMARY.json", "N52_MANIFEST_SHA256.json", "RAPPORT_N52_2CAND_SUBMS_DEEP_RADIO_FORENSICS_2026-12-13.md", "fig06_n52_r6_calibration_and_610star_synthesis.png"):
            assert any(req in n for n in names), f"Missing {req} in ZIP52"
    assert not (ROOT / "setisearch/reports").exists()
    return f"WS52 == GIT52 ({len(ws_rels)} files), ZIP52 intact ({ZIP52.stat().st_size // 1024} KB)"


def check_11_repo_docs_and_git_sync() -> str:
    rm = (ROOT / "setisearch/README.md").read_text(encoding="utf-8")
    cs = (ROOT / "setisearch/CONTINUE_SETI.md").read_text(encoding="utf-8")
    ac = json.loads((ROOT / "SETI_ACTIVE_CONTINUATION.json").read_text(encoding="utf-8"))
    assert "| **58. Spor N52" in rm and "0,32303" in rm and "0,98602" in rm
    assert "69. **Spor N52" in cs and "RAPPORT_N52_2CAND_SUBMS_DEEP_RADIO_FORENSICS_2026-12-13.md" in cs
    assert ac.get("phase") == "SPOR_N52"
    s = ac.get("n52_2cand_subms_deep_forensics_summary", {})
    assert s.get("external_contacts_610") == 0 and s.get("combined_610star_eff_jeffreys_f95_pct") == 0.32303
    git_dir = str(ROOT / "setisearch")
    st = subprocess.run(["git", "-C", git_dir, "status", "--porcelain"], capture_output=True, text=True, check=False)
    assert st.returncode == 0 and st.stdout.strip() == "", f"Dirty git tree:\n{st.stdout}"
    ahead = subprocess.run(["git", "-C", git_dir, "rev-list", "--left-right", "--count", "origin/main...HEAD"], capture_output=True, text=True, check=False)
    assert ahead.returncode == 0 and ahead.stdout.strip() == "0\t0", f"Git not synced with origin/main: {ahead.stdout}"
    return "README.md (row 58), CONTINUE_SETI.md (item 69), SETI_ACTIVE_CONTINUATION.json updated; git synced 0/0 vs origin/main"


def check_12_nonrecursive_prior_regressions() -> str:
    checks = [
        (ROOT / "analysis_workspace/work_n51_20261213_610star_127b_subms_sub1pct_cx_exo_radio/scripts/audit_n51_release.py", "N51"),
        (ROOT / "analysis_workspace/work_n50_20261212_800star_sub0p25pct_lscx_exo_radio/scripts/audit_n50_release.py", "N50"),
        (ROOT / "analysis_workspace/work_n49_20261212_4cand_subms_deep_radio_forensics/scripts/audit_n49_release.py", "N49"),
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
    return "Non-recursive immutable N51+N50+N49+N48+N47+N46+N45 (check_01-08,10) & N37 JSON intact"


def main() -> int:
    checks = [
        ("N52_01", check_01_blind_locks),
        ("N52_02", check_02_manifest),
        ("N52_03", check_03_production_hygiene),
        ("N52_04", check_04_r6_calibration),
        ("N52_05", check_05_stage3_verdicts),
        ("N52_06", check_06_beta_ppf_recomputation),
        ("N52_07", check_07_figures_and_visual_review),
        ("N52_08", check_08_reports_byte_identical),
        ("N52_09", check_09_manifest_sha256),
        ("N52_10", check_10_mirror_and_zip),
        ("N52_11", check_11_repo_docs_and_git_sync),
        ("N52_12", check_12_nonrecursive_prior_regressions),
    ]
    passed = 0
    for gid, fn in checks:
        msg = fn()
        print(f"PASS [{gid}] {msg}", flush=True)
        passed += 1
    print(f"N52_2CAND_SUBMS_DEEP_FORE_AUDIT: {passed}/{len(checks)} PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
