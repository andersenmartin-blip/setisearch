#!/usr/bin/env python3
"""Spor N41 Stage 3: Honest Zero-Forced-Negatives HIP44722 Verdict
& Updated 500-Star All-Sky L+S+C+X Bayesian Prevalence Synthesis.
"""
from __future__ import annotations

import csv
import json
import math
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
WS41 = ROOT / "analysis_workspace/work_n41_20261206_hip44722_exhaustive_archive_subms_ephemeris_radio_forensics"
RES = WS41 / "results"
N40_STAGE3_PATH = ROOT / "analysis_workspace/work_n40_20261206_n39_3cand_blc1_grade_multiepoch_radio_forensics/results/N40_STAGE3_SUMMARY.json"


def _beta_cf(x: float, a: float, b: float) -> float:
    qab, qap, qam = a + b, a + 1.0, a - 1.0
    c = 1.0
    d = 1.0 - qab * x / qap
    d = 1.0 / (d if abs(d) > 1e-30 else 1e-30)
    h = d
    for m in range(1, 250):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 / ((1.0 + aa * d) if abs(1.0 + aa * d) > 1e-30 else 1e-30)
        c = 1.0 + aa / (c if abs(c) > 1e-30 else 1e-30)
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 / ((1.0 + aa * d) if abs(1.0 + aa * d) > 1e-30 else 1e-30)
        c = 1.0 + aa / (c if abs(c) > 1e-30 else 1e-30)
        dl = d * c
        h *= dl
        if abs(dl - 1.0) < 1e-12:
            break
    return h


def _beta_cdf(x: float, a: float, b: float) -> float:
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    bt = math.exp(math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log(1.0 - x))
    return (bt * _beta_cf(x, a, b) / a) if x < (a + 1.0) / (a + b + 2.0) else (1.0 - bt * _beta_cf(1.0 - x, b, a) / b)


def exact_beta_ppf(q: float, a: float, b: float) -> float:
    lo, hi = 0.0, 1.0
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        if _beta_cdf(mid, a, b) < q:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def bounds_dict(k: int, n_eff: float, n_raw: int) -> dict:
    jf = exact_beta_ppf(0.95, k + 0.5, max(n_eff - k + 0.5, 0.5))
    uf = exact_beta_ppf(0.95, k + 1.0, max(n_eff - k + 1.0, 1.0))
    return {
        "n_raw": int(n_raw),
        "n_eff": round(float(n_eff), 3),
        "k_unresolved": int(k),
        "jeffreys_f95_pct": round(100.0 * jf, 5),
        "uniform_f95_pct": round(100.0 * uf, 5),
    }


def main() -> int:
    fsum = json.loads((RES / "N41_FORENSIC_SUMMARY.json").read_text(encoding="utf-8"))
    n40 = json.loads(N40_STAGE3_PATH.read_text(encoding="utf-8"))
    c40 = n40["cohorts"]

    k_rem = int(fsum["unresolved_eti"])
    verdict = fsum["verdict"]
    excl = "; ".join(fsum["exclusion_reasons"]) if fsum["exclusion_reasons"] else "NONE"

    ledger_rows = [{
        "star": "HIP44722",
        "band_family": "GBT_S",
        "freq_mhz": fsum["freq_mhz"],
        "dist_pc": fsum["dist_pc"],
        "n40_prior_status": "UNRESOLVED_ETI_CANDIDATE",
        "n41_final_verdict": verdict,
        "unresolved_eti": k_rem,
        "exclusion_rules_triggered": excl,
        "h1_n_peers": fsum["h1_session_peers"]["n_peers"],
        "h1_max_top4_z": fsum["h1_session_peers"]["max_top4_z"],
        "h2_subms_on_burst_max": fsum["h2_subms_349us"]["on_burst_max"],
        "h2_subms_off_burst_max": fsum["h2_subms_349us"]["off_burst_max"],
        "h3_wb_bw_mhz": fsum["h3_wideband_and_harmonics"]["wb_bandwidth_mhz"],
        "h3_n_lookalikes": fsum["h3_wideband_and_harmonics"]["n_wb_lookalikes"] + fsum["h3_wideband_and_harmonics"]["n_spot_lookalikes"],
        "h4_max_off_ncc": max(r["max_2d_ncc"] for r in fsum["h4_2d_ncc_and_sideband"]["off_scans_2d_ncc"]),
        "h5_spacecraft_resolved": fsum["h5_horizons_spacecraft"]["spacecraft_resolved"],
        "h5_min_sep_deg_above_hor": fsum["h5_horizons_spacecraft"]["min_sep_deg_above_horizon"],
    }]
    with (RES / "N41_HIP44722_VERDICT_LEDGER.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(ledger_rows[0].keys()))
        w.writeheader()
        w.writerows(ledger_rows)

    cohorts = {
        "N39_ALL_69_EFF": bounds_dict(k_rem, float(c40["N39_ALL_69_EFF"]["n_eff"]), 69),
        "N39_GBT_L_EFF": bounds_dict(0, float(c40["N39_GBT_L_EFF"]["n_eff"]), 15),
        "N39_GBT_S_EFF": bounds_dict(k_rem, float(c40["N39_GBT_S_EFF"]["n_eff"]), 26),
        "N39_PARKES_S_28_EFF": bounds_dict(0, float(c40["N39_PARKES_S_28_EFF"]["n_eff"]), 28),
        "CH_G4_OOK_PACKET_69": bounds_dict(k_rem, float(c40["CH_G4_OOK_PACKET_69"]["n_eff"]), 69),
        "COMBINED_NORTH_GBT_400STAR_EFF": bounds_dict(k_rem, float(c40["COMBINED_NORTH_GBT_400STAR_EFF"]["n_eff"]), 400),
        "COMBINED_SOUTH_PARKES_100STAR_EFF": bounds_dict(0, float(c40["COMBINED_SOUTH_PARKES_100STAR_EFF"]["n_eff"]), 100),
        "COMBINED_ALLSKY_LBAND_164_EFF": bounds_dict(0, float(c40["COMBINED_ALLSKY_LBAND_164_EFF"]["n_eff"]), 164),
        "COMBINED_ALLSKY_SBAND_310_EFF": bounds_dict(k_rem, float(c40["COMBINED_ALLSKY_SBAND_310_EFF"]["n_eff"]), 310),
        "COMBINED_ALLSKY_EXO_163_EFF": bounds_dict(0, float(c40["COMBINED_ALLSKY_EXO_163_EFF"]["n_eff"]), 163),
        "COMBINED_ALLSKY_LSCX_500STAR_RAW": bounds_dict(k_rem, 500.0, 500),
        "COMBINED_ALLSKY_LSCX_500STAR_EFF": bounds_dict(k_rem, float(c40["COMBINED_ALLSKY_LSCX_500STAR_EFF"]["n_eff"]), 500),
        "COMBINED_ALLSKY_60096BLOCKS_EFF": bounds_dict(k_rem, float(c40["COMBINED_ALLSKY_60096BLOCKS_EFF"]["n_eff"]), 60096),
    }
    with (RES / "N41_500STAR_PREVALENCE_COHORTS.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["cohort", "n_raw", "n_eff", "k_unresolved", "jeffreys_f95_pct", "uniform_f95_pct"])
        w.writeheader()
        for ck, cv in cohorts.items():
            w.writerow({"cohort": ck, **cv})

    eff_f95 = float(cohorts["COMBINED_ALLSKY_LSCX_500STAR_EFF"]["jeffreys_f95_pct"])
    s3_out = {
        "campaign": "SPOR_N41_HIP44722_EXHAUSTIVE_ARCHIVE_FULLSESSION_SUBMS_EPHEMERIS_FORENSICS",
        "completed_utc": datetime.now(timezone.utc).isoformat(),
        "prior_n40_unresolved": 1,
        "star_tested": "HIP44722",
        "n41_final_verdict": verdict,
        "resolved_proven_rfi": 1 - k_rem,
        "remaining_unresolved_eti": k_rem,
        "remaining_unresolved_stars": [] if k_rem == 0 else ["HIP44722"],
        "external_contacts": k_rem,
        "sub0p4pct_milestone_achieved": (k_rem == 0) and (eff_f95 < 0.40),
        "calibration_false_exclusion_pct": float(fsum["calibration"]["false_exclusion_rate_pct"]),
        "calibration_signal_recall_pct": float(fsum["calibration"]["signal_recovery_pct"]),
        "total_bytes_streamed": int(fsum["total_bytes_streamed"]),
        "cohorts": cohorts,
    }
    (RES / "N41_STAGE3_SUMMARY.json").write_text(json.dumps(s3_out, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(s3_out, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
