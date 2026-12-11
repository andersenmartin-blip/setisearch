#!/usr/bin/env python3
"""Stage 3 for Spor N46: Objective Zero-Forced-Negatives Verdict & 400-Star Sub-ms Synthesis."""
from __future__ import annotations

import argparse
import csv
import json
import math
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
WS46 = ROOT / "analysis_workspace/work_n46_20261211_hip60559_hip59406_subms_p1_radio_forensics"
RES46 = WS46 / "results"
N45_STAGE3_PATH = ROOT / "analysis_workspace/work_n45_20261211_gaia_dr4_400star_sub0p5pct_subms_pulse/results/N45_STAGE3_SUMMARY.json"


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


def _beta_ppf(p: float, a: float, b: float) -> float:
    lo, hi = 0.0, 1.0
    for _ in range(90):
        mid = 0.5 * (lo + hi)
        if _beta_cdf(mid, a, b) < p:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def bounds_dict(k: int, n_eff: float, n_raw: int) -> dict:
    n_e = max(float(n_eff), float(k) + 1e-6)
    j = 100.0 * _beta_ppf(0.95, k + 0.5, max(n_e - k, 0.0) + 0.5)
    u = 100.0 * _beta_ppf(0.95, k + 1.0, max(n_e - k, 0.0) + 1.0)
    return {
        "n_raw": int(n_raw),
        "n_eff": round(float(n_eff), 3),
        "k_unresolved": int(k),
        "jeffreys_f95_pct": round(j, 5),
        "uniform_f95_pct": round(u, 5),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--output-prefix", default="")
    args = ap.parse_args()

    pref = args.output_prefix or ("dry_" if args.dry_run else "")
    fsum = json.loads((RES46 / f"{pref}N46_FORENSIC_SUMMARY.json").read_text(encoding="utf-8"))
    n45_s3 = json.loads(N45_STAGE3_PATH.read_text(encoding="utf-8"))
    q6 = fsum["q6_calibration"]
    cal_ok = float(q6["false_exclusion_pct"]) <= 1.0 and float(q6["signal_recall_pct"]) >= 90.0 and float(q6["null_fpr_pct"]) == 0.0

    verdict_rows = []
    remaining_stars = []
    for star in ("HIP60559", "HIP59406"):
        ts = fsum["targets"][star]
        pillars = []
        if ts["q1_triggered"]:
            pillars.append("Q1")
        if ts["q2_triggered"]:
            pillars.append("Q2")
        if ts["q3_triggered"]:
            pillars.append("Q3")
        if ts["q4_triggered"]:
            pillars.append("Q4")

        proven_rfi = cal_ok and (len(pillars) >= 2)
        verdict = "PROVEN_RFI" if proven_rfi else "UNRESOLVED_CANDIDATE_FOLLOWUP_REQUIRED"
        if not proven_rfi:
            remaining_stars.append(star)

        verdict_rows.append({
            "star": star,
            "f0_hz": ts["f0_hz"],
            "q1_triggered": ts["q1_triggered"],
            "q1_off_ge7_count": ts["q1_off_ge7_count"],
            "q2_triggered": ts["q2_triggered"],
            "q2_peak_freq_mhz": ts["q2_peak_freq_mhz"],
            "q2_peak_alloc": ts["q2_peak_alloc"],
            "q2_rfi_excess_frac": ts["q2_rfi_excess_frac"],
            "q3_triggered": ts["q3_triggered"],
            "q3_dm0_z": ts["q3_dm0_z"],
            "q3_max_hi_dm_z": ts["q3_max_hi_dm_z"],
            "q3_clean_astro_z_dm0": ts["q3_clean_astro_z_dm0"],
            "q4_triggered": ts["q4_triggered"],
            "q4_indep_nights_hit": ts["indep_nights_hit"],
            "q4_indep_nights_total": ts["indep_nights_total"],
            "q4_same_session_hits": ts["same_session_hip60866_hits"],
            "q4_max_indep_peer_z": ts["max_indep_peer_z"],
            "pillars_triggered": "+".join(pillars) if pillars else "NONE",
            "pillars_count": len(pillars),
            "q6_cal_ok": cal_ok,
            "verdict": verdict,
            "unresolved_eti": 0 if proven_rfi else 1,
        })

    with (RES46 / f"{pref}N46_STAGE3_VERDICT_TABLE.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(verdict_rows[0].keys()))
        w.writeheader()
        w.writerows(verdict_rows)

    k_rem = len(remaining_stars)
    pco = n45_s3["cohorts"]
    cohort_specs = [
        ("COMBINED_ALLSKY_SUBMS_400STAR_EFF", k_rem, float(pco["COMBINED_ALLSKY_SUBMS_400STAR_EFF"]["n_eff"]), int(pco["COMBINED_ALLSKY_SUBMS_400STAR_EFF"]["n_raw"])),
        ("COMBINED_ALLSKY_SUBMS_400STAR_RAW", k_rem, float(pco["COMBINED_ALLSKY_SUBMS_400STAR_RAW"]["n_eff"]), int(pco["COMBINED_ALLSKY_SUBMS_400STAR_RAW"]["n_raw"])),
        ("COMBINED_NORTH_GBT_300STAR_EFF", k_rem, float(pco["COMBINED_NORTH_GBT_300STAR_EFF"]["n_eff"]), int(pco["COMBINED_NORTH_GBT_300STAR_EFF"]["n_raw"])),
        ("COMBINED_SOUTH_PARKES_100STAR_EFF", 0, float(pco["COMBINED_SOUTH_PARKES_100STAR_EFF"]["n_eff"]), int(pco["COMBINED_SOUTH_PARKES_100STAR_EFF"]["n_raw"])),
        ("COMBINED_ALLSKY_SUBMS_EXO_EFF", 0, float(pco["COMBINED_ALLSKY_SUBMS_EXO_EFF"]["n_eff"]), int(pco["COMBINED_ALLSKY_SUBMS_EXO_EFF"]["n_raw"])),
        ("COMBINED_CLEAN_RFI_LE80_EFF", k_rem, float(pco["COMBINED_CLEAN_RFI_LE80_EFF"]["n_eff"]), int(pco["COMBINED_CLEAN_RFI_LE80_EFF"]["n_raw"])),
        ("N45_ALL_124_EFF", k_rem, float(pco["N45_ALL_124_EFF"]["n_eff"]), int(pco["N45_ALL_124_EFF"]["n_raw"])),
        ("P1_PERIODIC_BEACON_FFT_N45", k_rem, float(pco["P1_PERIODIC_BEACON_FFT"]["n_eff"]), int(pco["P1_PERIODIC_BEACON_FFT"]["n_raw"])),
    ]
    cohorts = {name: {**bounds_dict(k, neff, nraw), "cohort": name} for name, k, neff, nraw in cohort_specs}

    with (RES46 / f"{pref}N46_UPDATED_400STAR_COHORTS.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["cohort", "n_raw", "n_eff", "k_unresolved", "jeffreys_f95_pct", "uniform_f95_pct"])
        w.writeheader()
        w.writerows(cohorts.values())

    stage3_summary = {
        "campaign": fsum["campaign"],
        "mode": fsum["mode"],
        "completed_utc": datetime.now(timezone.utc).isoformat(),
        "zero_forced_negatives": True,
        "radio_only": True,
        "bytes_streamed": fsum["bytes_streamed"],
        "gib_streamed": fsum["gib_streamed"],
        "candidates_audited": ["HIP60559", "HIP59406"],
        "resolved_proven_rfi_count": 2 - k_rem,
        "remaining_unresolved_stars_400": remaining_stars,
        "external_contacts_400": k_rem,
        "q6_calibration": q6,
        "verdicts": verdict_rows,
        "combined_400star_totals": n45_s3["combined_with_prior_276"],
        "cohorts": cohorts,
    }
    (RES46 / f"{pref}N46_STAGE3_SUMMARY.json").write_text(json.dumps(stage3_summary, indent=2) + "\n", encoding="utf-8")
    print(
        f"[N46 Stage 3 DONE] mode={stage3_summary['mode']} resolved_RFI={2 - k_rem}/2 | k_rem={k_rem} | "
        f"400-star EFF Jeffreys f95={cohorts['COMBINED_ALLSKY_SUBMS_400STAR_EFF']['jeffreys_f95_pct']:.5f}% "
        f"(raw={cohorts['COMBINED_ALLSKY_SUBMS_400STAR_RAW']['jeffreys_f95_pct']:.5f}%)",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
