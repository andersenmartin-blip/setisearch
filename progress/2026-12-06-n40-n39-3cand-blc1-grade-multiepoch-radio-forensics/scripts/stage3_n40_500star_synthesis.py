#!/usr/bin/env python3
"""Spor N40 Stage 3: Honest Zero-Forced-Negatives Candidate Verdict
& Updated 500-Star All-Sky L+S+C+X Bayesian Prevalence Synthesis.
"""
from __future__ import annotations

import csv
import json
import math
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
WS40 = ROOT / "analysis_workspace/work_n40_20261206_n39_3cand_blc1_grade_multiepoch_radio_forensics"
RES = WS40 / "results"
N39_STAGE3_PATH = ROOT / "analysis_workspace/work_n39_20261204_gaia_dr4_500star_sub0p4pct_lscx_info_radio/results/N39_STAGE3_SUMMARY.json"


def _beta_cf(x: float, a: float, b: float) -> float:
    qab, qap, qam = a + b, a + 1.0, a - 1.0
    c = 1.0
    d = 1.0 - qab * x / qap
    if abs(d) < 1e-30:
        d = 1e-30
    d = 1.0 / d
    h = d
    for m in range(1, 250):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        c = 1.0 + aa / c
        d = 1.0 / (d if abs(d) > 1e-30 else 1e-30)
        h *= d * (c if abs(c) > 1e-30 else 1e-30)
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        c = 1.0 + aa / c
        d = 1.0 / (d if abs(d) > 1e-30 else 1e-30)
        dl = d * (c if abs(c) > 1e-30 else 1e-30)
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
    if x < (a + 1.0) / (a + b + 2.0):
        return bt * _beta_cf(x, a, b) / a
    return 1.0 - bt * _beta_cf(1.0 - x, b, a) / b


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
    if n_eff <= 0.0:
        return {"n_raw": int(n_raw), "n_eff": 0.0, "k_unresolved": int(k), "jeffreys_f95_pct": 100.0, "uniform_f95_pct": 100.0}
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
    fsum = json.loads((RES / "N40_FORENSIC_SUMMARY.json").read_text(encoding="utf-8"))
    n39 = json.loads(N39_STAGE3_PATH.read_text(encoding="utf-8"))
    c39 = n39["cohorts"]

    cands = fsum["candidates"]
    rem_all = [c for c in cands if int(c["unresolved_eti"]) > 0]
    k_all = len(rem_all)
    k_north = sum(1 for c in rem_all if c["band_family"] in ("GBT_L", "GBT_S"))
    k_south = sum(1 for c in rem_all if c["band_family"] == "PARKES_S")
    k_sband = sum(1 for c in rem_all if c["band_family"] in ("GBT_S", "PARKES_S"))
    k_gbtl = sum(1 for c in rem_all if c["band_family"] == "GBT_L")
    k_gbts = sum(1 for c in rem_all if c["band_family"] == "GBT_S")

    verdict_rows = []
    for c in cands:
        verdict_rows.append({
            "star": c["star"], "band_family": c["band_family"], "freq_mhz": c["freq_mhz"], "dist_pc": c["dist_pc"],
            "n39_prior_status": "UNRESOLVED_ETI_CANDIDATE",
            "n40_final_verdict": c["verdict"], "unresolved_eti": int(c["unresolved_eti"]),
            "exclusion_rules_triggered": "; ".join(c["exclusion_reasons"]) if c["exclusion_reasons"] else "NONE",
            "repeats_on_only": int(bool(c.get("repeats_on_only"))),
            "f1_off_top4": c["f1"]["max_off_top4_z"], "f1_off_spec": c["f1"]["max_off_spec_z"],
            "f2_peer_top4": c["f2"]["max_peer_top4_z"], "f3_lookalikes": c["f3"]["n_lookalikes_found"],
            "f4_mid_off_max": c["f4"]["mid_off_max"], "f5_ep_off_max": c["f5"]["ep_off_max"], "f5_ep_on_max": c["f5"]["ep_on_max"],
        })
    with (RES / "N40_CANDIDATE_VERDICTS.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(verdict_rows[0].keys()))
        w.writeheader()
        w.writerows(verdict_rows)

    cohorts = {
        "N39_ALL_69_EFF": bounds_dict(k_all, float(c39["N39_ALL_69_EFF"]["n_eff"]), 69),
        "N39_GBT_L_EFF": bounds_dict(k_gbtl, float(c39["N39_GBT_L_EFF"]["n_eff"]), 15),
        "N39_GBT_S_EFF": bounds_dict(k_gbts, float(c39["N39_GBT_S_EFF"]["n_eff"]), 26),
        "N39_PARKES_S_28_EFF": bounds_dict(k_south, float(c39["N39_PARKES_S_28_EFF"]["n_eff"]), 28),
        "CH_G4_OOK_PACKET_69": bounds_dict(k_all, float(c39["CH_G4_OOK_PACKET"]["n_eff"]), 69),
        "COMBINED_NORTH_GBT_400STAR_EFF": bounds_dict(k_north, float(c39["COMBINED_NORTH_GBT_400STAR_EFF"]["n_eff"]), 400),
        "COMBINED_SOUTH_PARKES_100STAR_EFF": bounds_dict(k_south, float(c39["COMBINED_SOUTH_PARKES_100STAR_EFF"]["n_eff"]), 100),
        "COMBINED_ALLSKY_LBAND_164_EFF": bounds_dict(k_gbtl, float(c39["COMBINED_ALLSKY_LBAND_EFF"]["n_eff"]), 164),
        "COMBINED_ALLSKY_SBAND_310_EFF": bounds_dict(k_sband, float(c39["COMBINED_ALLSKY_SBAND_EFF"]["n_eff"]), 310),
        "COMBINED_ALLSKY_EXO_163_EFF": bounds_dict(0, float(c39["COMBINED_ALLSKY_EXO_FINE_EFF"]["n_eff"]), 163),
        "COMBINED_ALLSKY_LSCX_500STAR_RAW": bounds_dict(k_all, 500.0, 500),
        "COMBINED_ALLSKY_LSCX_500STAR_EFF": bounds_dict(k_all, float(c39["COMBINED_ALLSKY_LSCX_500STAR_EFF"]["n_eff"]), 500),
        "COMBINED_ALLSKY_60096BLOCKS_EFF": bounds_dict(k_all, float(c39["COMBINED_ALLSKY_60096BLOCKS_EFF"]["n_eff"]), 60096),
    }

    with (RES / "N40_500STAR_PREVALENCE_COHORTS.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["cohort", "n_raw", "n_eff", "k_unresolved", "jeffreys_f95_pct", "uniform_f95_pct"])
        w.writeheader()
        for k, v in cohorts.items():
            w.writerow({"cohort": k, **v})

    s3_out = {
        "campaign": "SPOR_N40_BLC1_GRADE_MULTIEPOCH_FORENSICS_HIP44722_HIP14445_HIP73184",
        "completed_utc": datetime.now(timezone.utc).isoformat(),
        "prior_n39_unresolved": 3,
        "candidates_tested": len(cands),
        "resolved_proven_rfi": int(fsum["resolved_proven_rfi"]),
        "remaining_unresolved_eti": k_all,
        "remaining_unresolved_stars": [c["star"] for c in rem_all],
        "external_contacts": k_all,
        "sub0p4pct_milestone_achieved": (k_all == 0) and (cohorts["COMBINED_ALLSKY_LSCX_500STAR_EFF"]["jeffreys_f95_pct"] < 0.40),
        "calibration_false_exclusion_pct": float(fsum["calibration"]["false_exclusion_rate_pct"]),
        "calibration_signal_recall_pct": float(fsum["calibration"]["signal_recovery_pct"]),
        "total_bytes_streamed": int(fsum["total_bytes_streamed"]),
        "verdict_counts": {v: sum(1 for c in cands if c["verdict"] == v) for v in sorted({c["verdict"] for c in cands})},
        "cohorts": cohorts,
    }
    (RES / "N40_STAGE3_SUMMARY.json").write_text(json.dumps(s3_out, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(s3_out, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
