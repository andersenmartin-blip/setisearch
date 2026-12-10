#!/usr/bin/env python3
"""Spor N43 Stage 3: Honest Zero-Forced-Negatives Verdict Synthesis for
HIP43726_A, HIP43726_B & HIP108156 + Updated 600-Star All-Sky L+S+C+X
Bayesian Prevalence Bounds (incorporating N41 HIP44722 prior k=1).
"""
from __future__ import annotations

import csv
import json
import math
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
WS43 = ROOT / "analysis_workspace/work_n43_20261210_n42_2cand_blc1_exhaustive_radio_forensics"
RES = WS43 / "results"
MANIFEST_PATH = ROOT / "inputs_n43_20261210/n43_2cand_exhaustive_manifest.json"
N42_STAGE3_PATH = ROOT / "analysis_workspace/work_n42_20261207_gaia_dr4_600star_allsky_lscx_blc1_info_radio/results/N42_STAGE3_SUMMARY.json"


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
    fsum = json.loads((RES / "N43_FORENSIC_SUMMARY.json").read_text(encoding="utf-8"))
    man = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    n42 = json.loads(N42_STAGE3_PATH.read_text(encoding="utf-8"))
    c42 = n42["cohorts"]
    dec_by_star = {c["star"]: float(c["dec_deg"]) for c in man["candidates"]}
    exo_by_star = {c["star"]: bool(c["is_exoplanet_host"]) for c in man["candidates"]}

    trigs = fsum["triggers"]
    ledger_rows = []
    for tid, td in trigs.items():
        excl = "; ".join(td["exclusion_reasons"]) if td["exclusion_reasons"] else "NONE"
        ledger_rows.append({
            "trigger_id": tid,
            "star": td["star"],
            "band_family": td["band_family"],
            "freq_mhz": td["freq_mhz"],
            "dist_pc": td["dist_pc"],
            "n42_prior_status": "UNRESOLVED_ETI_CANDIDATE",
            "n43_final_verdict": td["verdict"],
            "unresolved_eti": td["unresolved_eti"],
            "exclusion_rules_triggered": excl,
            "p1_n_peers": td["p1_peers"]["n_peers"],
            "p1_n_hits": td["p1_peers"]["n_hits"],
            "p1_max_top4_z": td["p1_peers"]["max_top4_z"],
            "p2_subms_on_burst_max": td["p2_subms_349us"]["on_burst_max"],
            "p2_subms_off_burst_max": td["p2_subms_349us"]["off_burst_max"],
            "p3_wb_bw_mhz": td["p3_wideband_harmonics"]["wb_bandwidth_mhz"],
            "p3_n_lookalikes": td["p3_wideband_harmonics"]["n_wb_lookalikes"] + td["p3_wideband_harmonics"]["n_spot_lookalikes"],
            "p4_max_off_ncc": td["p4_2d_ncc"]["max_off_2d_ncc"],
            "p5_midres_on_max": td["p5_midres_ephemeris"]["midres"]["on_1s_max_z"],
            "p5_horizons_resolved": td["p5_midres_ephemeris"]["horizons"]["spacecraft_resolved"],
            "p5_min_sep_deg_above_hor": td["p5_midres_ephemeris"]["horizons"]["min_sep_deg_above_horizon"],
        })

    with (RES / "N43_2CAND_VERDICT_LEDGER.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(ledger_rows[0].keys()))
        w.writeheader()
        w.writerows(ledger_rows)

    unres_stars_n43 = sorted({td["star"] for td in trigs.values() if int(td["unresolved_eti"]) == 1})
    k_n43_stars = len(unres_stars_n43)
    k_n41_prior = int(n42["prior_n41_k"])  # HIP44722 (GBT_S)
    prior_stars = list(n42["prior_n41_unresolved_stars"])
    combined_unres_stars = prior_stars + [s for s in unres_stars_n43 if s not in prior_stars]
    k_comb_600 = len(combined_unres_stars)

    k_exo_n43 = sum(1 for st in unres_stars_n43 if exo_by_star.get(st, False))
    k_south_n43 = sum(1 for st in unres_stars_n43 if dec_by_star.get(st, 0.0) < 0.0)

    cohorts = {
        "N42_ALL_100_RAW": bounds_dict(k_n43_stars, float(c42["N42_ALL_100_RAW"]["n_eff"]), 100),
        "N42_ALL_100_EFF": bounds_dict(k_n43_stars, float(c42["N42_ALL_100_EFF"]["n_eff"]), 100),
        "N42_GBT_L_EFF": bounds_dict(k_n43_stars, float(c42["N42_GBT_L_EFF"]["n_eff"]), 61),
        "N42_GBT_S_EFF": bounds_dict(0, float(c42["N42_GBT_S_EFF"]["n_eff"]), 38),
        "N42_GBT_C_EFF": bounds_dict(0, float(c42["N42_GBT_C_EFF"]["n_eff"]), 1),
        "N42_EXO_HOSTS_EFF": bounds_dict(k_exo_n43, float(c42["N42_EXO_HOSTS_EFF"]["n_eff"]), 1),
        "N42_SOUTH_DEC_NEG_EFF": bounds_dict(k_south_n43, float(c42["N42_SOUTH_DEC_NEG_EFF"]["n_eff"]), 20),
        "N42_BLOCKS_12800_EFF": bounds_dict(k_n43_stars, float(c42["N42_BLOCKS_12800_EFF"]["n_eff"]), 12800),
        "CH_G1_GAJJAR": bounds_dict(0, float(c42["CH_G1_GAJJAR"]["n_eff"]), 100),
        "CH_G2_DECHIRP": bounds_dict(0, float(c42["CH_G2_DECHIRP"]["n_eff"]), 100),
        "CH_G3_COMB": bounds_dict(0, float(c42["CH_G3_COMB"]["n_eff"]), 100),
        "CH_G4_OOK_PACKET": bounds_dict(k_n43_stars, float(c42["CH_G4_OOK_PACKET"]["n_eff"]), 100),
        "COMBINED_NORTH_GBT_500STAR_EFF": bounds_dict(k_comb_600, float(c42["COMBINED_NORTH_GBT_500STAR_EFF"]["n_eff"]), 500),
        "COMBINED_SOUTH_PARKES_100STAR_EFF": bounds_dict(0, float(c42["COMBINED_SOUTH_PARKES_100STAR_EFF"]["n_eff"]), 100),
        "COMBINED_ALLSKY_LBAND_EFF": bounds_dict(k_n43_stars, float(c42["COMBINED_ALLSKY_LBAND_EFF"]["n_eff"]), 225),
        "COMBINED_ALLSKY_SBAND_EFF": bounds_dict(k_n41_prior, float(c42["COMBINED_ALLSKY_SBAND_EFF"]["n_eff"]), 348),
        "COMBINED_ALLSKY_CBAND_EFF": bounds_dict(0, float(c42["COMBINED_ALLSKY_CBAND_EFF"]["n_eff"]), 22),
        "COMBINED_ALLSKY_XBAND_EFF": bounds_dict(0, float(c42["COMBINED_ALLSKY_XBAND_EFF"]["n_eff"]), 25),
        "COMBINED_ALLSKY_EXO_FINE_EFF": bounds_dict(k_exo_n43, float(c42["COMBINED_ALLSKY_EXO_FINE_EFF"]["n_eff"]), 164),
        "COMBINED_ALLSKY_LSCX_600STAR_RAW": bounds_dict(k_comb_600, 600.0, 600),
        "COMBINED_ALLSKY_LSCX_600STAR_EFF": bounds_dict(k_comb_600, float(c42["COMBINED_ALLSKY_LSCX_600STAR_EFF"]["n_eff"]), 600),
        "COMBINED_ALLSKY_72896BLOCKS_EFF": bounds_dict(k_comb_600, float(c42["COMBINED_ALLSKY_72896BLOCKS_EFF"]["n_eff"]), 72896),
    }

    with (RES / "N43_600STAR_PREVALENCE_COHORTS.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["cohort", "n_raw", "n_eff", "k_unresolved", "jeffreys_f95_pct", "uniform_f95_pct"])
        w.writeheader()
        for ck, cv in cohorts.items():
            w.writerow({"cohort": ck, **cv})

    s3_out = {
        "campaign": "SPOR_N43_N42_2CAND_BLC1_EXHAUSTIVE_RADIO_FORENSICS",
        "completed_utc": datetime.now(timezone.utc).isoformat(),
        "zero_forced_negatives": True,
        "prior_n41_unresolved_stars": prior_stars,
        "prior_n42_unresolved_stars": ["HIP108156", "HIP43726"],
        "triggers_tested": list(trigs.keys()),
        "resolved_proven_rfi_triggers": sum(1 for td in trigs.values() if int(td["unresolved_eti"]) == 0),
        "remaining_unresolved_triggers_n43": sum(int(td["unresolved_eti"]) for td in trigs.values()),
        "remaining_unresolved_stars_n43": unres_stars_n43,
        "combined_600star_unresolved_stars": combined_unres_stars,
        "external_contacts_600": k_comb_600,
        "calibration_trials_total": int(fsum["calibration"]["trials_total"]),
        "calibration_false_exclusion_pct": float(fsum["calibration"]["false_exclusion_rate_pct"]),
        "calibration_null_fpr_pct": float(fsum["calibration"]["null_false_trigger_pct"]),
        "calibration_signal_recall_pct": float(fsum["calibration"]["signal_recovery_pct"]),
        "total_bytes_streamed": int(fsum["total_bytes_streamed"]),
        "cohorts": cohorts,
    }
    (RES / "N43_STAGE3_SUMMARY.json").write_text(json.dumps(s3_out, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(s3_out, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
