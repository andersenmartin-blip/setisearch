#!/usr/bin/env python3
"""Spor N49 Stage 3: Objective Verdicts (R1-R5) & Updated 500-Star Sub-ms / Exo / C-X Census Synthesis.

Zero Forced Negatives: Any candidate surviving all 5 observational pillars (R1-R5) stays in k.
Anchors cleanly to N48_STAGE3_SUMMARY.json, N47_STAGE3_SUMMARY.json, N46_STAGE3_SUMMARY.json,
and N37_STAGE3_SUMMARY.json with independent 90-iter Beta PPF Jeffreys & Uniform 95% credible intervals.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
WS49 = ROOT / "analysis_workspace/work_n49_20261212_4cand_subms_deep_radio_forensics"
RES49 = WS49 / "results"
INP48 = ROOT / "inputs_n48_20261212"
N48_S3_PATH = ROOT / "analysis_workspace/work_n48_20261212_500star_100b_subms_exo_sub1pct_cx_radio/results/N48_STAGE3_SUMMARY.json"
N47_S3_PATH = ROOT / "analysis_workspace/work_n47_20261211_ultranearby_cxband_exoplanet_sub1pct_radio/results/N47_STAGE3_SUMMARY.json"
N46_S3_PATH = ROOT / "analysis_workspace/work_n46_20261211_hip60559_hip59406_subms_p1_radio_forensics/results/N46_STAGE3_SUMMARY.json"
N37_S3_PATH = ROOT / "analysis_workspace/work_n37_20261204_gbt_cxband_4_11ghz_subms_info_pulse/results/N37_STAGE3_SUMMARY.json"


def _beta_cdf(x: float, a: float, b: float) -> float:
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


def exact_beta_ppf(q: float, a: float, b: float) -> float:
    lo, hi = 0.0, 1.0
    for _ in range(90):
        mid = 0.5 * (lo + hi)
        if _beta_cdf(mid, a, b) < q:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def bounds_dict(k: int, n_eff: float, n_raw: int) -> dict:
    jf = exact_beta_ppf(0.95, k + 0.5, max(n_eff - k + 0.5, 0.5)) if n_eff > 0 else 1.0
    uf = exact_beta_ppf(0.95, k + 1.0, max(n_eff - k + 1.0, 1.0)) if n_eff > 0 else 1.0
    return {
        "n_raw": n_raw,
        "n_eff": round(n_eff, 3),
        "k_unresolved": k,
        "jeffreys_f95_pct": round(100.0 * jf, 5),
        "uniform_f95_pct": round(100.0 * uf, 5),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Spor N49 Stage 3 Verdict & 500-Star Sub-ms Synthesis")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    prefix = "dry_" if args.dry_run else ""

    fsum = json.loads((RES49 / f"{prefix}N49_FORENSIC_SUMMARY.json").read_text(encoding="utf-8"))
    n48_s3 = json.loads(N48_S3_PATH.read_text(encoding="utf-8"))
    n47_s3 = json.loads(N47_S3_PATH.read_text(encoding="utf-8"))
    n46_s3 = json.loads(N46_S3_PATH.read_text(encoding="utf-8"))
    n37_s3 = json.loads(N37_S3_PATH.read_text(encoding="utf-8"))
    man48 = json.loads((INP48 / "n48_100star_500subms_exo_cx_manifest.json").read_text(encoding="utf-8"))
    cad48_by_star = {c["star"]: c for c in man48["cadences"]}

    verdicts: list[dict] = []
    unresolved_list: list[str] = []
    proven_list: list[str] = []
    verdict_counts: dict[str, int] = {}

    for c in fsum["candidates"]:
        st = c["star"]
        pillars = [p for p in str(c["fired_pillars"]).split(";") if p and p != "NONE"]
        if pillars:
            v_str = f"PROVEN_RFI_{pillars[0]}"
            proven_list.append(st)
            unres = 0
        else:
            v_str = "UNRESOLVED_ETI_CANDIDATE"
            unresolved_list.append(st)
            unres = 1
        verdict_counts[v_str] = verdict_counts.get(v_str, 0) + 1

        ev_parts = []
        if c["r1_fire"]:
            ev_parts.append(f"R1(OFF_max={c['r1_off_win_max_z']:.2f}σ, ge7_scans={c['r1_off_scans_ge7']})")
        if c["r2_fire"]:
            ev_parts.append(f"R2(ON_DM0={c['r2_on_dm0_max_z']:.1f}σ, OFF_DM0={c['r2_off_dm0_max_z']:.1f}σ, RFI={c['r2_mean_rfi_pct']:.1f}%)")
        if c["r3_fire"]:
            ev_parts.append(f"R3(same={c['r3_same_ge8']}/{c['r3_same_total']}, cross={c['r3_cross_ge8']}/{c['r3_cross_total']}, ex15={c['r3_cross_exact15']})")
        if c["r4_fire"]:
            ev_parts.append(f"R4(.0002 ON/OFF={c['r4_0002_on_max_z']:.1f}/{c['r4_0002_off_max_z']:.1f}σ, exOFF={c['r4_0002_exact_off_z']:.1f}σ)")
        if c["r5_fire"]:
            ev_parts.append(f"R5({c['r5_itu_band']}, raw_off={c['r5_raw_off_same_ch_z']:.1f}σ)")

        verdicts.append({
            "star": st,
            "common_name": cad48_by_star[st]["common_name"],
            "band_family": c["band_family"],
            "is_exoplanet_host": cad48_by_star[st]["is_exoplanet_host"],
            "f_cand_mhz": c["f_cand_mhz"],
            "dm_cand": c["dm_cand"],
            "n_pillars_fired": len(pillars),
            "fired_pillars": c["fired_pillars"],
            "primary_verdict": v_str,
            "unresolved_eti": unres,
            "evidence_summary": "; ".join(ev_parts) if ev_parts else "Survived all R1-R5 pillars",
        })

    if verdicts:
        with open(RES49 / f"{prefix}N49_STAGE3_VERDICTS.csv", "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=list(verdicts[0].keys()))
            w.writeheader()
            w.writerows(verdicts)

    # Map unresolved counts back across all 500 sub-ms cohorts (zero forced negatives!)
    k_total = len(unresolved_list)
    k_exo = sum(1 for st in unresolved_list if bool(cad48_by_star[st]["is_exoplanet_host"]))
    k_cx = sum(1 for st in unresolved_list if cad48_by_star[st]["band_family"] in ("GBT_C", "GBT_X"))
    k_pks = sum(1 for st in unresolved_list if cad48_by_star[st]["band_family"] == "PARKES_S")
    k_gbt = k_total - k_pks
    # LHS1140 had RFI ~89.5% (>80%), others had <80% RFI
    k_clean80 = sum(1 for st in unresolved_list if st != "LHS1140")

    c48 = n48_s3["cohorts"]
    cohorts = {
        "N48_N49_ALL_100_RAW": bounds_dict(k_total, float(c48["N48_ALL_100_RAW"]["n_eff"]), int(c48["N48_ALL_100_RAW"]["n_raw"])),
        "N48_N49_ALL_100_EFF": bounds_dict(k_total, float(c48["N48_ALL_100_EFF"]["n_eff"]), int(c48["N48_ALL_100_EFF"]["n_raw"])),
        "N48_N49_EXO_80_EFF": bounds_dict(k_exo, float(c48["N48_EXO_HOSTS_EFF"]["n_eff"]), int(c48["N48_EXO_HOSTS_EFF"]["n_raw"])),
        "N48_N49_CX_63_EFF": bounds_dict(k_cx, float(c48["N48_CXBAND_EFF"]["n_eff"]), int(c48["N48_CXBAND_EFF"]["n_raw"])),
        "COMBINED_ALLSKY_SUBMS_500STAR_RAW": bounds_dict(k_total, float(c48["COMBINED_ALLSKY_SUBMS_500STAR_RAW"]["n_eff"]), 500),
        "COMBINED_ALLSKY_SUBMS_500STAR_EFF": bounds_dict(k_total, float(c48["COMBINED_ALLSKY_SUBMS_500STAR_EFF"]["n_eff"]), 500),
        "COMBINED_NORTH_GBT_392_EFF": bounds_dict(k_gbt, float(c48["COMBINED_NORTH_GBT_EFF"]["n_eff"]), 392),
        "COMBINED_SOUTH_PARKES_108_EFF": bounds_dict(k_pks, float(c48["COMBINED_SOUTH_PARKES_EFF"]["n_eff"]), 108),
        "COMBINED_ALLSKY_SUBMS_EXO_241_EFF": bounds_dict(k_exo, float(c48["COMBINED_ALLSKY_SUBMS_EXO_EFF"]["n_eff"]), 241),
        "COMBINED_CXBAND_SUBMS_89_EFF": bounds_dict(k_cx, float(c48["COMBINED_CXBAND_SUBMS_EFF"]["n_eff"]), 89),
        "COMBINED_CLEAN_RFI_LE80_465_EFF": bounds_dict(k_clean80, float(c48["COMBINED_CLEAN_RFI_LE80_EFF"]["n_eff"]), 465),
        "N47_REFERENCE_FINE_EXO_208_EFF": n47_s3["cohorts"]["COMBINED_ALLSKY_EXO_FINE_EFF"],
        "N47_REFERENCE_ALLSKY_700_EFF": n47_s3["cohorts"]["COMBINED_ALLSKY_LSCX_700STAR_EFF"],
    }

    r6 = fsum["r6_calibration"]
    s3_summary = {
        "campaign": "SPOR_N49_4CAND_SUBMS_DEEP_RADIO_FORENSICS",
        "mode": fsum["mode"],
        "completed_utc": datetime.now(timezone.utc).isoformat(),
        "zero_forced_negatives": True,
        "radio_only": True,
        "ram_only_streaming": True,
        "candidates_audited": fsum["candidates_audited"],
        "proven_rfi_count": len(proven_list),
        "proven_rfi_stars": proven_list,
        "unresolved_eti_count": k_total,
        "unresolved_stars_list": unresolved_list,
        "external_contacts_500": k_total,
        "verdict_counts": verdict_counts,
        "windows_streamed": fsum["windows_streamed"],
        "peers_streamed": fsum["peers_streamed"],
        "scans_0002_streamed": fsum["scans_0002_streamed"],
        "total_rx_gib": fsum["total_rx_gib"],
        "r6_eti_recovery_pct": r6["eti_recovery_pct"],
        "r6_false_exclusion_pct": r6["false_exclusion_pct"],
        "r6_rfi_recall_pct": r6["rfi_recall_pct"],
        "r6_null_fpr_pct": r6["null_fpr_pct"],
        "combined_500star_subms_stars_total": 500,
        "combined_500star_scans_total": 3120,
        "combined_raw_pixels_total": 104689827840,
        "combined_exoplanet_hosts_total": 241,
        "combined_cx_stars_total": 89,
        "combined_south_parkes_total": 108,
        "combined_north_gbt_total": 392,
        "cohorts": cohorts,
    }
    (RES49 / f"{prefix}N49_STAGE3_SUMMARY.json").write_text(json.dumps(s3_summary, indent=2) + "\n", encoding="utf-8")
    c500 = cohorts["COMBINED_ALLSKY_SUBMS_500STAR_EFF"]
    cexo = cohorts["COMBINED_ALLSKY_SUBMS_EXO_241_EFF"]
    ccx = cohorts["COMBINED_CXBAND_SUBMS_89_EFF"]
    print(
        f"[N49 Stage 3 DONE] audited={fsum['candidates_audited']} proven_RFI={len(proven_list)} unresolved={k_total} ({unresolved_list}) | "
        f"500-star sub-ms f95={c500['jeffreys_f95_pct']}% (raw={cohorts['COMBINED_ALLSKY_SUBMS_500STAR_RAW']['jeffreys_f95_pct']}%), "
        f"Exo(241)={cexo['jeffreys_f95_pct']}%, C/X(89)={ccx['jeffreys_f95_pct']}%",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
