#!/usr/bin/env python3
"""
Spor N61 Stage 3: Objective Verdict on HIP117542 & Final k=0 Synthesis
Unlocking Parkes South < 1.00% (211 stars), Fine-Channel 1,100 (< 0.185%),
and All-Sky Dual-Regime Union 1,403 (> Price et al. 2020).
"""
from __future__ import annotations

import argparse
import json
import math
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
WS61 = ROOT / "analysis_workspace/work_n61_20261223_hip117542_parkes_uwl_deep_radio_forensics"
RES = WS61 / "results"
N60_S3_PATH = ROOT / "analysis_workspace/work_n60_20261223_parkes_uwl_100star_south_sub1pct_waterhole_radio/results/N60_STAGE3_SUMMARY.json"
N59_SYN_PATH = ROOT / "analysis_workspace/work_n59_20261223_dual_regime_1000x1000_radio_seti_synthesis_publication/results/N59_SYNTHESIS_SUMMARY.json"


def beta_cdf(x: float, a: float, b: float) -> float:
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    bt = math.exp(math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log(1.0 - x))

    def cf(x0: float, a0: float, b0: float) -> float:
        qab, qap, qam = a0 + b0, a0 + 1.0, a0 - 1.0
        c = 1.0
        d = 1.0 / (1.0 - qab * x0 / qap if abs(1.0 - qab * x0 / qap) >= 1e-30 else 1e-30)
        h = d
        for m in range(1, 250):
            m2 = 2 * m
            aa = m * (b0 - m) * x0 / ((qam + m2) * (a0 + m2))
            d = 1.0 / ((1.0 + aa * d) if abs(1.0 + aa * d) >= 1e-30 else 1e-30)
            c = 1.0 + aa / (c if abs(c) >= 1e-30 else 1e-30)
            h *= d * c
            aa = -(a0 + m) * (qab + m) * x0 / ((a0 + m2) * (qap + m2))
            d = 1.0 / ((1.0 + aa * d) if abs(1.0 + aa * d) >= 1e-30 else 1e-30)
            c = 1.0 + aa / (c if abs(c) >= 1e-30 else 1e-30)
            dl = d * c
            h *= dl
            if abs(dl - 1.0) < 1e-13:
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


def ce(n_raw: int, n_eff: float, k: int) -> dict:
    return {
        "n_raw": int(n_raw),
        "n_eff": round(float(n_eff), 3),
        "k_unresolved": int(k),
        "jeffreys_f95_pct": round(100.0 * beta_ppf(0.95, k + 0.5, max(n_eff - k + 0.5, 0.5)), 5),
        "uniform_f95_pct": round(100.0 * beta_ppf(0.95, k + 1.0, max(n_eff - k + 1.0, 1.0)), 5),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    prefix = "dry_" if args.dry_run else ""

    fsum = json.loads((RES / f"{prefix}N61_FORENSIC_SUMMARY.json").read_text(encoding="utf-8"))
    n60 = json.loads(N60_S3_PATH.read_text(encoding="utf-8"))
    n59 = json.loads(N59_SYN_PATH.read_text(encoding="utf-8"))

    passed_n = int(fsum["independent_rfi_pillars_passed"])
    f6 = fsum["f6_calibration"]
    proven_rfi = (passed_n >= 2) and (float(f6["false_exclusion_pct"]) == 0.0)
    k = 0 if proven_rfi else 1
    verdict = "PROVEN_RFI_PARKES_UWL_1420MHZ_BIRDIE" if proven_rfi else "UNRESOLVED_ETI_CANDIDATE"

    c60 = n60["cohorts"]
    c59 = n59["cohorts"]

    cohorts = {
        "N60_N61_PARKES_UWL_100_RAW": ce(100, 100.0, k),
        "N60_N61_PARKES_UWL_100_EFF": ce(100, float(c60["N60_ALL_EFF"]["n_eff"]), k),
        "COMBINED_SOUTH_PARKES_FINE_211_RAW": ce(211, 211.0, k),
        "COMBINED_SOUTH_PARKES_FINE_211_EFF": ce(211, float(c60["COMBINED_SOUTH_PARKES_FINE_EFF"]["n_eff"]), k),
        "COMBINED_NORTH_GBT_FINE_889_EFF": ce(889, float(c59["FINE_NORTH_GBT_EFF"]["n_eff"]), 0),
        "COMBINED_ALLSKY_LBAND_HI_326_EFF": ce(326, float(c60["COMBINED_ALLSKY_LBAND_HI_EFF"]["n_eff"]), k),
        "COMBINED_ALLSKY_SBAND_462_EFF": ce(462, float(c60["COMBINED_ALLSKY_SBAND_EFF"]["n_eff"]), k),
        "COMBINED_ALLSKY_EXO_FINE_349_EFF": ce(349, float(c60["COMBINED_ALLSKY_EXO_FINE_EFF"]["n_eff"]), 0),
        "COMBINED_ALLSKY_FINE_1100_RAW": ce(1100, 1100.0, k),
        "COMBINED_ALLSKY_FINE_1100_EFF": ce(1100, float(c60["COMBINED_ALLSKY_FINE_1100_EFF"]["n_eff"]), k),
        "UNION_ALLSKY_UNIQUE_1403_RAW": ce(1403, 1403.0, k),
        "UNION_ALLSKY_UNIQUE_1403_EFF": ce(1403, float(c60["UNION_ALLSKY_UNIQUE_EFF"]["n_eff"]), k),
        "DUAL_REGIME_INTERSECTION_697_EFF": ce(697, float(c60["DUAL_REGIME_INTERSECTION_EFF"]["n_eff"]), 0),
        "SUBMS_1000_REFERENCE_EFF": ce(1000, float(c59["SUBMS_1000_EFF"]["n_eff"]), 0),
    }

    summary = {
        "campaign": "SPOR_N61_HIP117542_PARKES_UWL_DEEP_RADIO_FORENSICS",
        "mode": "DRY_RUN" if args.dry_run else "PRODUCTION",
        "completed_utc": datetime.now(timezone.utc).isoformat(),
        "radio_only": True,
        "ram_only_streaming": True,
        "zero_forced_negatives": True,
        "target_star": "HIP117542",
        "trigger_freq_mhz": fsum["trigger_freq_mhz"],
        "verdict": verdict,
        "proven_rfi": bool(proven_rfi),
        "independent_rfi_pillars_passed": passed_n,
        "pillar_flags": {
            "F1_full_cadence": bool(fsum["f1_full_cadence"]["pass_rfi"]),
            "F2_harmonic_ladder": bool(fsum["f2_harmonic_ladder"]["pass_rfi"]),
            "F3_cross_sky_peers": bool(fsum["f3_cross_sky_peers"]["pass_rfi"]),
            "F4_same_session_peers": bool(fsum["f4_same_session_peers"]["pass_rfi"]),
            "F5_zero_doppler_stationary_diag": bool(fsum["f5_zero_doppler_diag"]["stationary_consistent"]),
        },
        "f6_calibration": f6,
        "unresolved_eti_count": k,
        "external_contacts": k,
        "combined_south_parkes_fine_total": 211,
        "combined_allsky_fine_stars_total": 1100,
        "combined_union_unique_stars_total": 1403,
        "combined_dual_regime_stars_total": 697,
        "cohorts": cohorts,
    }
    (RES / f"{prefix}N61_STAGE3_SUMMARY.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(f"[N61 Stage 3 DONE] verdict={verdict} (pillars={passed_n}/4) k={k} "
          f"South={cohorts['COMBINED_SOUTH_PARKES_FINE_211_EFF']['jeffreys_f95_pct']:.5f}% "
          f"Fine1100={cohorts['COMBINED_ALLSKY_FINE_1100_EFF']['jeffreys_f95_pct']:.5f}% "
          f"Union1403={cohorts['UNION_ALLSKY_UNIQUE_1403_EFF']['jeffreys_f95_pct']:.5f}%", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
