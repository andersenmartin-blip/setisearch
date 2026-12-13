#!/usr/bin/env python3
"""Spor N52 Stage 3: Objective Verdicts (R1-R5) & Updated 610-Star Sub-ms / Exo / C-X Census Synthesis.

Zero Forced Negatives: Any candidate surviving all 5 observational pillars (R1-R5) stays in k.
Anchors cleanly to N51_STAGE3_SUMMARY.json and N50_STAGE3_SUMMARY.json with independent 90-iter
Beta PPF Jeffreys & Uniform 95% credible intervals.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
WS52 = ROOT / "analysis_workspace/work_n52_20261213_2cand_subms_deep_radio_forensics"
RES52 = WS52 / "results"
INP51 = ROOT / "inputs_n51_20261213"
WS51 = ROOT / "analysis_workspace/work_n51_20261213_610star_127b_subms_sub1pct_cx_exo_radio"
WS50 = ROOT / "analysis_workspace/work_n50_20261212_800star_sub0p25pct_lscx_exo_radio"
N51_S3_PATH = WS51 / "results/N51_STAGE3_SUMMARY.json"
N50_S3_PATH = WS50 / "results/N50_STAGE3_SUMMARY.json"
N51_PER_STAR_PATH = WS51 / "results/N51_PER_STAR_SUMMARY.csv"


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
    parser = argparse.ArgumentParser(description="Spor N52 Stage 3 Verdict & 610-Star Sub-ms Synthesis")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    prefix = "dry_" if args.dry_run else ""

    fsum = json.loads((RES52 / f"{prefix}N52_FORENSIC_SUMMARY.json").read_text(encoding="utf-8"))
    n51_s3 = json.loads(N51_S3_PATH.read_text(encoding="utf-8"))
    n50_s3 = json.loads(N50_S3_PATH.read_text(encoding="utf-8"))
    man51 = json.loads((INP51 / "n51_110star_610subms_cx_exo_manifest.json").read_text(encoding="utf-8"))
    cad51_by_star = {c["star"]: c for c in man51["cadences"]}
    with N51_PER_STAR_PATH.open("r", encoding="utf-8", newline="") as fh:
        per51_by_star = {r["star"]: r for r in csv.DictReader(fh)}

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
            ev_parts.append(f"R3(same={c['r3_same_ge8']}/{c['r3_same_total']}, cross={c['r3_cross_ge8']}/{c['r3_cross_total']})")
        if c["r4_fire"]:
            ev_parts.append(f"R4(.0002 ON/OFF={c['r4_0002_on_max_z']:.1f}/{c['r4_0002_off_max_z']:.1f}σ, exOFF={c['r4_0002_exact_off_z']:.1f}σ)")
        if c["r5_fire"]:
            ev_parts.append(f"R5({c['r5_itu_band']}, raw_off={c['r5_raw_off_same_ch_z']:.1f}σ)")

        verdicts.append({
            "star": st,
            "common_name": cad51_by_star[st]["common_name"],
            "band_family": c["band_family"],
            "is_exoplanet_host": cad51_by_star[st]["is_exoplanet_host"],
            "f_cand_mhz": c["f_cand_mhz"],
            "dm_cand": c["dm_cand"],
            "n_pillars_fired": len(pillars),
            "fired_pillars": c["fired_pillars"],
            "primary_verdict": v_str,
            "unresolved_eti": unres,
            "evidence_summary": "; ".join(ev_parts) if ev_parts else "Survived all R1-R5 pillars",
        })

    if verdicts:
        with open(RES52 / f"{prefix}N52_STAGE3_VERDICTS.csv", "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=list(verdicts[0].keys()))
            w.writeheader()
            w.writerows(verdicts)

    # Zero-forced-negatives mapping across all 610 cumulative sub-ms stars
    # Prior resolved sub-ms campaigns (N37+N45+N47+N48+N49 = 500 stars) had k=0.
    k_total = len(unresolved_list)
    k_exo = sum(1 for st in unresolved_list if bool(cad51_by_star[st]["is_exoplanet_host"]))
    k_cband = sum(1 for st in unresolved_list if cad51_by_star[st]["band_family"] == "GBT_C")
    k_xband = sum(1 for st in unresolved_list if cad51_by_star[st]["band_family"] == "GBT_X")
    k_cx = sum(1 for st in unresolved_list if cad51_by_star[st]["band_family"] in ("GBT_C", "GBT_X"))
    k_pks = sum(1 for st in unresolved_list if cad51_by_star[st]["band_family"] == "PARKES_S")
    k_gbt = k_total - k_pks
    k_clean80 = sum(1 for st in unresolved_list if float(per51_by_star[st]["mean_rfi_pct"]) <= 80.0)

    c51 = n51_s3["cohorts"]
    cohorts = {
        "N51_N52_ALL_110_RAW": bounds_dict(k_total, float(c51["N51_ALL_110_RAW"]["n_eff"]), int(c51["N51_ALL_110_RAW"]["n_raw"])),
        "N51_N52_ALL_110_EFF": bounds_dict(k_total, float(c51["N51_ALL_110_EFF"]["n_eff"]), int(c51["N51_ALL_110_EFF"]["n_raw"])),
        "N51_N52_EXO_55_EFF": bounds_dict(k_exo, float(c51["N51_EXO_EFF"]["n_eff"]), int(c51["N51_EXO_EFF"]["n_raw"])),
        "N51_N52_CBAND_56_EFF": bounds_dict(k_cband, float(c51["N51_CBAND_EFF"]["n_eff"]), int(c51["N51_CBAND_EFF"]["n_raw"])),
        "N51_N52_XBAND_54_EFF": bounds_dict(k_xband, float(c51["N51_XBAND_EFF"]["n_eff"]), int(c51["N51_XBAND_EFF"]["n_raw"])),
        "COMBINED_ALLSKY_SUBMS_610STAR_RAW": bounds_dict(k_total, float(c51["COMBINED_ALLSKY_SUBMS_610STAR_RAW"]["n_eff"]), 610),
        "COMBINED_ALLSKY_SUBMS_610STAR_EFF": bounds_dict(k_total, float(c51["COMBINED_ALLSKY_SUBMS_610STAR_EFF"]["n_eff"]), 610),
        "COMBINED_NORTH_GBT_502_EFF": bounds_dict(k_gbt, float(c51["COMBINED_NORTH_GBT_502_EFF"]["n_eff"]), 502),
        "COMBINED_SOUTH_PARKES_108_EFF": bounds_dict(k_pks, float(c51["COMBINED_SOUTH_PARKES_108_EFF"]["n_eff"]), 108),
        "COMBINED_ALLSKY_SUBMS_EXO_296_EFF": bounds_dict(k_exo, float(c51["COMBINED_ALLSKY_SUBMS_EXO_EFF"]["n_eff"]), 296),
        "COMBINED_CXBAND_SUBMS_199_EFF": bounds_dict(k_cx, float(c51["COMBINED_CXBAND_SUBMS_199_EFF"]["n_eff"]), 199),
        "COMBINED_CLEAN_RFI_LE80_575_EFF": bounds_dict(k_clean80, float(c51["COMBINED_CLEAN_RFI_LE80_EFF"]["n_eff"]), 575),
        "N50_REFERENCE_ALLSKY_FINE_800_EFF": n50_s3["cohorts"]["COMBINED_ALLSKY_LSCX_800STAR_EFF"],
        "N50_REFERENCE_FINE_EXO_254_EFF": n50_s3["cohorts"]["COMBINED_ALLSKY_EXO_FINE_EFF"],
        "N50_REFERENCE_FINE_CX_232_EFF": n50_s3["cohorts"]["COMBINED_ALLSKY_CXBAND_EFF"],
    }

    r6 = fsum["r6_calibration"]
    s3_summary = {
        "campaign": "SPOR_N52_2CAND_SUBMS_DEEP_RADIO_FORENSICS",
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
        "external_contacts_610": k_total,
        "verdict_counts": verdict_counts,
        "windows_streamed": fsum["windows_streamed"],
        "peers_streamed": fsum["peers_streamed"],
        "scans_0002_streamed": fsum["scans_0002_streamed"],
        "total_rx_gib": fsum["total_rx_gib"],
        "r6_eti_recovery_pct": r6["eti_recovery_pct"],
        "r6_false_exclusion_pct": r6["false_exclusion_pct"],
        "r6_rfi_recall_pct": r6["rfi_recall_pct"],
        "r6_null_fpr_pct": r6["null_fpr_pct"],
        "combined_610star_subms_stars_total": 610,
        "combined_610star_scans_total": 3780,
        "combined_raw_pixels_total": 126835752960,
        "combined_exoplanet_hosts_total": 296,
        "combined_cx_stars_total": 199,
        "combined_south_parkes_total": 108,
        "combined_north_gbt_total": 502,
        "cohorts": cohorts,
    }
    (RES52 / f"{prefix}N52_STAGE3_SUMMARY.json").write_text(json.dumps(s3_summary, indent=2) + "\n", encoding="utf-8")
    c610 = cohorts["COMBINED_ALLSKY_SUBMS_610STAR_EFF"]
    cexo = cohorts["COMBINED_ALLSKY_SUBMS_EXO_296_EFF"]
    ccx = cohorts["COMBINED_CXBAND_SUBMS_199_EFF"]
    print(
        f"[N52 Stage 3 DONE] audited={fsum['candidates_audited']} proven_RFI={len(proven_list)} unresolved={k_total} ({unresolved_list}) | "
        f"610-star sub-ms f95={c610['jeffreys_f95_pct']}% (raw={cohorts['COMBINED_ALLSKY_SUBMS_610STAR_RAW']['jeffreys_f95_pct']}%), "
        f"Exo(296)={cexo['jeffreys_f95_pct']}%, C/X(199)={ccx['jeffreys_f95_pct']}%",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
