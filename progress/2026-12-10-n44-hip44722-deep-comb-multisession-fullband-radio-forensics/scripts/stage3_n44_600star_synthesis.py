#!/usr/bin/env python3
"""Spor N44 Stage 3: Bayesian Beta-PPF 600-star All-Sky L+S+C+X Synthesis.

Pure-stdlib exact regularized incomplete beta continued-fraction solver,
updating all 22 N43 reference cohorts purely from observed N44 forensic output
(zero_forced_negatives: true).
"""
from __future__ import annotations

import argparse
import json
import math
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
WS44 = ROOT / "analysis_workspace/work_n44_20261210_hip44722_deep_comb_multisession_fullband_radio_forensics"
RES44 = WS44 / "results"
N43_STAGE3 = ROOT / "analysis_workspace/work_n43_20261210_n42_2cand_blc1_exhaustive_radio_forensics/results/N43_STAGE3_SUMMARY.json"

HIP44722_COHORT_KEYS = {
    "COMBINED_NORTH_GBT_500STAR_EFF",
    "COMBINED_ALLSKY_SBAND_EFF",
    "COMBINED_ALLSKY_LSCX_600STAR_RAW",
    "COMBINED_ALLSKY_LSCX_600STAR_EFF",
    "COMBINED_ALLSKY_72896BLOCKS_EFF",
}


def _betacf(a: float, b: float, x: float) -> float:
    max_iter = 200
    eps = 3e-14
    fpmin = 1e-300
    qab = a + b
    qap = a + 1.0
    qam = a - 1.0
    c = 1.0
    d = 1.0 - qab * x / qap
    if abs(d) < fpmin:
        d = fpmin
    d = 1.0 / d
    h = d
    for m in range(1, max_iter + 1):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        if abs(d) < fpmin:
            d = fpmin
        c = 1.0 + aa / c
        if abs(c) < fpmin:
            c = fpmin
        d = 1.0 / d
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        if abs(d) < fpmin:
            d = fpmin
        c = 1.0 + aa / c
        if abs(c) < fpmin:
            c = fpmin
        d = 1.0 / d
        del_v = d * c
        h *= del_v
        if abs(del_v - 1.0) < eps:
            break
    return h


def betainc(a: float, b: float, x: float) -> float:
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    bt = math.exp(
        math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log(1.0 - x)
    )
    if x < (a + 1.0) / (a + b + 2.0):
        return bt * _betacf(a, b, x) / a
    return 1.0 - bt * _betacf(b, a, 1.0 - x) / b


def beta_ppf(q: float, a: float, b: float) -> float:
    lo, hi = 0.0, 1.0
    for _ in range(90):
        mid = 0.5 * (lo + hi)
        if betainc(a, b, mid) < q:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def posterior_f95_pct(n_eff: float, k_unres: int) -> tuple[float, float]:
    n_fail = max(0.0, float(n_eff) - float(k_unres))
    j_f95 = 100.0 * beta_ppf(0.95, k_unres + 0.5, n_fail + 0.5)
    u_f95 = 100.0 * beta_ppf(0.95, k_unres + 1.0, n_fail + 1.0)
    return round(j_f95, 5), round(u_f95, 5)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--output-prefix", default="")
    args = ap.parse_args()

    pref = args.output_prefix or ("dry_" if args.dry_run else "")
    n44_path = RES44 / f"{pref}N44_FORENSIC_SUMMARY.json"
    if not n44_path.exists():
        raise FileNotFoundError(f"Missing {n44_path}")

    n44_sum = json.loads(n44_path.read_text())
    n43_s3 = json.loads(N43_STAGE3.read_text())

    verdict = str(n44_sum.get("verdict", "UNRESOLVED_ETI_CANDIDATE"))
    is_proven_rfi = (verdict == "PROVEN_RFI")
    k_hip = 0 if is_proven_rfi else 1
    rem_stars = [] if is_proven_rfi else ["HIP44722"]

    cohorts = {}
    for cname, cinfo in n43_s3["cohorts"].items():
        n_raw = int(cinfo["n_raw"])
        n_eff = float(cinfo["n_eff"])
        if cname in HIP44722_COHORT_KEYS:
            k_new = k_hip
        else:
            k_new = int(cinfo["k_unresolved"])
        j95, u95 = posterior_f95_pct(n_eff, k_new)
        cohorts[cname] = {
            "n_raw": n_raw,
            "n_eff": round(n_eff, 3),
            "k_unresolved": int(k_new),
            "jeffreys_f95_pct": j95,
            "uniform_f95_pct": u95,
        }

    out = {
        "campaign": "SPOR_N44_HIP44722_DEEP_COMB_MULTISESSION_FULLBAND_RADIO_FORENSICS",
        "completed_utc": datetime.now(timezone.utc).isoformat(),
        "zero_forced_negatives": True,
        "prior_n43_combined_unresolved_stars": ["HIP44722"],
        "hip44722_verdict": verdict,
        "hip44722_proven_rfi": bool(is_proven_rfi),
        "hip44722_triggered_pillars": list(n44_sum.get("triggered_pillars", [])),
        "resolved_in_n44": ["HIP44722"] if is_proven_rfi else [],
        "remaining_unresolved_stars_n44": rem_stars,
        "combined_600star_unresolved_stars": rem_stars,
        "external_contacts_600": int(k_hip),
        "calibration_trials_total": int(n44_sum["k6_calibration"]["total_trials"]),
        "calibration_false_exclusion_pct": float(n44_sum["k6_calibration"]["false_exclusion_rate_pct"]),
        "calibration_null_fpr_pct": float(n44_sum["k6_calibration"]["null_false_trigger_pct"]),
        "calibration_signal_recall_pct": float(n44_sum["k6_calibration"]["signal_recovery_pct"]),
        "total_bytes_streamed": int(n44_sum.get("total_bytes_streamed", 0)),
        "cohorts": cohorts,
    }
    out_path = RES44 / f"{pref}N44_STAGE3_SUMMARY.json"
    out_path.write_text(json.dumps(out, indent=2) + "\n")
    print(f"[stage3_n44] Verdict={verdict}, k_600={k_hip}, 600star_EFF Jeffreys F95={cohorts['COMBINED_ALLSKY_LSCX_600STAR_EFF']['jeffreys_f95_pct']}% -> {out_path}", flush=True)


if __name__ == "__main__":
    main()
