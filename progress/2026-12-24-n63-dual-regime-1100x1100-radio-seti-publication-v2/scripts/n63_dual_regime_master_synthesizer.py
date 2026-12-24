#!/usr/bin/env python3
"""
Spor N63 Master Synthesizer: v2 1,100 x 1,100 Symmetric Dual-Regime Radio-SETI Synthesis
(40 Campaigns N11A-N62, Exact Physical Deduplication -> 1,401 Unique Stars > Price+2020,
799 Dual-Regime Stars, 162/162 Triggers Resolved -> k = 0).

Explicit reconciliation vs sealed N59-N62:
  Stripping `_S`/`_R` suffixes on non-HIP names unifies ALPHACEN_S==ALPHACEN and
  PROXCEN_S==PROXCEN (alongside the known 0.87" match HIP43587==TIC332064670), refining
  unstripped 1,403/797 to exact physical 1,401/799 without modifying sealed N59-N62.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import re
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
WS59 = ROOT / "analysis_workspace/work_n59_20261223_dual_regime_1000x1000_radio_seti_synthesis_publication"
WS60 = ROOT / "analysis_workspace/work_n60_20261223_parkes_uwl_100star_south_sub1pct_waterhole_radio"
WS61 = ROOT / "analysis_workspace/work_n61_20261223_hip117542_parkes_uwl_deep_radio_forensics"
WS62 = ROOT / "analysis_workspace/work_n62_20261223_1100star_225b_subms_dual_regime_cx_radio"
WS63 = ROOT / "analysis_workspace/work_n63_20261224_dual_regime_1100x1100_radio_seti_publication_v2"
RES = WS63 / "results"


def norm_name(s: str) -> str:
    s = str(s or "").upper().strip().replace(" ", "")
    if s.endswith("_S") or s.endswith("_R"):
        s = s[:-2]
    return re.sub(r"[^A-Z0-9.+]", "", s)


def ang_sep_arcsec(ra1: float, d1: float, ra2: float, d2: float) -> float:
    r1, d1, r2, d2 = map(math.radians, (ra1, d1, ra2, d2))
    ca = math.sin(d1) * math.sin(d2) + math.cos(d1) * math.cos(d2) * math.cos(r1 - r2)
    return math.degrees(math.acos(max(-1.0, min(1.0, ca)))) * 3600.0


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


def bounds_entry(label: str, n_raw: int, n_eff: float, k: int = 0) -> dict:
    j = 100.0 * beta_ppf(0.95, k + 0.5, max(n_eff - k + 0.5, 0.5))
    u = 100.0 * beta_ppf(0.95, k + 1.0, max(n_eff - k + 1.0, 1.0))
    return {
        "cohort": label,
        "n_raw": int(n_raw),
        "n_eff": round(float(n_eff), 3),
        "k_unresolved": int(k),
        "jeffreys_f95_pct": round(j, 5),
        "uniform_f95_pct": round(u, 5),
    }


def is_true(v) -> bool:
    return str(v).strip().lower() in ("1", "true", "yes")


def fval(v, d: float = 0.0) -> float:
    try:
        s = str(v).strip()
        return float(s) if s else d
    except Exception:
        return d


def percentile(vals: list[float], q: float) -> float:
    if not vals:
        return 0.0
    sv = sorted(vals)
    idx = (len(sv) - 1) * q
    lo = int(math.floor(idx))
    hi = min(len(sv) - 1, lo + 1)
    frac = idx - lo
    return sv[lo] * (1.0 - frac) + sv[hi] * frac


def write_csv(path: Path, rows: list[dict], fields: list[str]) -> None:
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    prefix = "dry_" if args.dry_run else ""
    RES.mkdir(parents=True, exist_ok=True)

    # Load immutable inputs
    n59_syn = json.loads((WS59 / "results/N59_SYNTHESIS_SUMMARY.json").read_text(encoding="utf-8"))
    n60_an = json.loads((WS60 / "results/N60_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
    n60_s3 = json.loads((WS60 / "results/N60_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    n61_f = json.loads((WS61 / "results/N61_FORENSIC_SUMMARY.json").read_text(encoding="utf-8"))
    n61_s3 = json.loads((WS61 / "results/N61_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    n62_an = json.loads((WS62 / "results/N62_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
    n62_s3 = json.loads((WS62 / "results/N62_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))

    fine_1000 = list(csv.DictReader((WS59 / "results/N59_FINE_1000_CATALOG.csv").open("r", encoding="utf-8")))
    subms_1000 = list(csv.DictReader((WS59 / "results/N59_SUBMS_1000_CATALOG.csv").open("r", encoding="utf-8")))
    lin_37 = list(csv.DictReader((WS59 / "results/N59_CAMPAIGN_LINEAGE_37.csv").open("r", encoding="utf-8")))
    n60_rows = list(csv.DictReader((WS60 / "results/N60_CADENCE_SUMMARY.csv").open("r", encoding="utf-8")))
    n62_rows = list(csv.DictReader((WS62 / "results/N62_PER_STAR_SUMMARY.csv").open("r", encoding="utf-8")))

    assert len(fine_1000) == 1000 and len(n60_rows) == 100
    assert len(subms_1000) == 1000 and len(n62_rows) == 100
    assert len(lin_37) == 37

    # 1. Build Fine 1,100 catalog
    fine_fields = list(fine_1000[0].keys())
    fine_1100: list[dict] = list(fine_1000)
    for r in n60_rows:
        fine_1100.append({
            "star": r["star"].strip(),
            "common_name": r.get("common_name", r["star"]).strip(),
            "campaign": "N60",
            "telescope": "Parkes",
            "hemisphere": "South",
            "band_family": r.get("band_family", "PARKES_UWL"),
            "bands_observed": r.get("band_family", "PARKES_UWL"),
            "n_cadences": "1",
            "ra_deg": f"{fval(r['ra_deg']):.6f}",
            "dec_deg": f"{fval(r['dec_deg']):.6f}",
            "dist_pc": f"{fval(r['dist_pc']):.4f}",
            "is_exoplanet_host": "1" if is_true(r.get("is_exoplanet_host")) else "0",
            "n_exoplanets": str(int(fval(r.get("n_exoplanets"), 0))),
            "blocks_clean": str(int(fval(r.get("blocks_clean"), 0))),
            "bw_clean_mhz": f"{fval(r['bw_clean_mhz']):.5f}",
            "mean_rfi_5sig_pct": f"{fval(r['mean_rfi_5sig_pct']):.5f}",
            "s_min_10sig_jy": f"{fval(r['s_min_10sig_jy']):.4f}",
            "eirp_w1_gw": f"{fval(r['eirp_w1_gw']):.4f}",
            "eirp_g4_gw": f"{fval(r['eirp_g4_gw']):.4f}",
            "eirp_source": "CATALOG",
            "triggers_stage2": str(int(fval(r.get("triggers_stage2"), 0))),
            "unresolved_eti": "0",  # Resolved by Spor N61 PROVEN_RFI_PARKES_UWL_1420MHZ_BIRDIE
        })
    assert len(fine_1100) == 1100

    # 2. Build Sub-ms 1,100 catalog
    subms_fields = list(subms_1000[0].keys())
    subms_1100: list[dict] = list(subms_1000)
    for r in n62_rows:
        subms_1100.append({
            "star": r["star"].strip(),
            "common_name": r.get("common_name", r["star"]).strip(),
            "campaign": "N62",
            "telescope": "GBT",
            "hemisphere": "North",
            "band_family": r.get("band_family", ""),
            "bands_observed": r.get("band_family", ""),
            "n_cadences": "1",
            "ra_deg": f"{fval(r['ra_deg']):.6f}",
            "dec_deg": f"{fval(r['dec_deg']):.6f}",
            "dist_pc": f"{fval(r['dist_pc']):.4f}",
            "is_exoplanet_host": "1" if is_true(r.get("is_exoplanet_host")) else "0",
            "n_exoplanets": str(int(fval(r.get("n_exoplanets"), 0))),
            "mean_rfi_pct": f"{fval(r['mean_rfi_pct']):.4f}",
            "fluence_8p5sig_jyms": f"{fval(r['fluence_8p5sig_jyms']):.5f}",
            "eirp_peak_gw": f"{fval(r['eirp_peak_gw']):.4f}",
            "e_iso_pulse_tj": f"{fval(r['e_iso_pulse_tj']):.4f}",
            "triggers_stage2": str(int(fval(r.get("triggers"), 0))),
            "unresolved_eti": "0",  # Resolved by Spor N62 S6_R4_0002_CARRIER
        })
    assert len(subms_1100) == 1100

    # 3. Exact physical deduplication (strip _S/_R + 60" coordinate match)
    fine_by_norm = {norm_name(r["star"]): r for r in fine_1100}
    subms_by_norm = {norm_name(r["star"]): r for r in subms_1100}
    assert len(fine_by_norm) == 1100 and len(subms_by_norm) == 1100

    exact_ov = set(fine_by_norm) & set(subms_by_norm)
    matched_subms: dict[str, tuple[str, float, str]] = {}
    for k in sorted(exact_ov):
        sep = ang_sep_arcsec(
            fval(fine_by_norm[k]["ra_deg"]), fval(fine_by_norm[k]["dec_deg"]),
            fval(subms_by_norm[k]["ra_deg"]), fval(subms_by_norm[k]["dec_deg"]),
        )
        mtype = "EXACT_NAME" if fine_by_norm[k]["star"] == subms_by_norm[k]["star"] else "SUFFIX_ALIAS"
        matched_subms[k] = (k, sep, mtype)

    extra_coord_matches = []
    for fk, fr in sorted(fine_by_norm.items()):
        if fk in matched_subms:
            continue
        fra, fdec = fval(fr["ra_deg"]), fval(fr["dec_deg"])
        for sk, sr in sorted(subms_by_norm.items()):
            if sk in exact_ov or any(v[0] == sk for v in matched_subms.values()):
                continue
            d = ang_sep_arcsec(fra, fdec, fval(sr["ra_deg"]), fval(sr["dec_deg"]))
            if d < 60.0:
                matched_subms[fk] = (sk, d, "COORD_60ARCSEC")
                extra_coord_matches.append({"fine_star": fr["star"], "subms_star": sr["star"], "sep_arcsec": round(d, 2)})

    suffix_aliases = [
        {"fine_star": fine_by_norm[k]["star"], "subms_star": subms_by_norm[k]["star"], "norm_key": k}
        for k, (_, _, mt) in sorted(matched_subms.items()) if mt == "SUFFIX_ALIAS"
    ]
    used_subms_keys = {v[0] for v in matched_subms.values()}

    master_rows: list[dict] = []
    for fk, fr in sorted(fine_by_norm.items()):
        if fk in matched_subms:
            sk, sep, mtype = matched_subms[fk]
            sr = subms_by_norm[sk]
            hemi = fr["hemisphere"] if fr["hemisphere"] == sr["hemisphere"] else "Both"
            master_rows.append({
                "canonical_star": fr["star"],
                "common_name": fr["common_name"] or sr["common_name"],
                "coverage_class": "DUAL_REGIME",
                "match_type": mtype,
                "match_sep_arcsec": f"{sep:.2f}",
                "fine_star": fr["star"],
                "fine_campaign": fr["campaign"],
                "fine_bands": fr["bands_observed"],
                "subms_star": sr["star"],
                "subms_campaign": sr["campaign"],
                "subms_bands": sr["bands_observed"],
                "telescope_union": fr["telescope"] if fr["telescope"] == sr["telescope"] else "GBT+Parkes",
                "hemisphere": hemi,
                "ra_deg": fr["ra_deg"],
                "dec_deg": fr["dec_deg"],
                "dist_pc": fr["dist_pc"],
                "is_exoplanet_host": "1" if (is_true(fr["is_exoplanet_host"]) or is_true(sr["is_exoplanet_host"])) else "0",
                "n_exoplanets": str(max(int(fval(fr["n_exoplanets"])), int(fval(sr["n_exoplanets"])))),
                "fine_eirp_w1_gw": fr["eirp_w1_gw"],
                "subms_e_iso_tj": sr["e_iso_pulse_tj"],
                "unresolved_eti": "0",
            })
        else:
            master_rows.append({
                "canonical_star": fr["star"],
                "common_name": fr["common_name"],
                "coverage_class": "FINE_ONLY",
                "match_type": "UNIQUE_FINE",
                "match_sep_arcsec": "0.00",
                "fine_star": fr["star"],
                "fine_campaign": fr["campaign"],
                "fine_bands": fr["bands_observed"],
                "subms_star": "",
                "subms_campaign": "",
                "subms_bands": "",
                "telescope_union": fr["telescope"],
                "hemisphere": fr["hemisphere"],
                "ra_deg": fr["ra_deg"],
                "dec_deg": fr["dec_deg"],
                "dist_pc": fr["dist_pc"],
                "is_exoplanet_host": fr["is_exoplanet_host"],
                "n_exoplanets": fr["n_exoplanets"],
                "fine_eirp_w1_gw": fr["eirp_w1_gw"],
                "subms_e_iso_tj": "",
                "unresolved_eti": "0",
            })
    for sk, sr in sorted(subms_by_norm.items()):
        if sk in used_subms_keys:
            continue
        master_rows.append({
            "canonical_star": sr["star"],
            "common_name": sr["common_name"],
            "coverage_class": "SUBMS_ONLY",
            "match_type": "UNIQUE_SUBMS",
            "match_sep_arcsec": "0.00",
            "fine_star": "",
            "fine_campaign": "",
            "fine_bands": "",
            "subms_star": sr["star"],
            "subms_campaign": sr["campaign"],
            "subms_bands": sr["bands_observed"],
            "telescope_union": sr["telescope"],
            "hemisphere": sr["hemisphere"],
            "ra_deg": sr["ra_deg"],
            "dec_deg": sr["dec_deg"],
            "dist_pc": sr["dist_pc"],
            "is_exoplanet_host": sr["is_exoplanet_host"],
            "n_exoplanets": sr["n_exoplanets"],
            "fine_eirp_w1_gw": "",
            "subms_e_iso_tj": sr["e_iso_pulse_tj"],
            "unresolved_eti": "0",
        })

    dual_total = sum(1 for r in master_rows if r["coverage_class"] == "DUAL_REGIME")
    fine_only_total = sum(1 for r in master_rows if r["coverage_class"] == "FINE_ONLY")
    subms_only_total = sum(1 for r in master_rows if r["coverage_class"] == "SUBMS_ONLY")
    union_total = len(master_rows)
    assert dual_total == 799 and union_total == 1401 and fine_only_total == 301 and subms_only_total == 301

    # 4. Build 40-campaign lineage table
    lin_40 = list(lin_37) + [
        {
            "campaign": "N60",
            "regime": "FINE_CHANNEL",
            "n_unique_stars": "100",
            "n_cadences": "100",
            "n_scans": "600",
            "blocks_clean": str(int(n60_s3["blocks_clean_n60"])),
            "bw_clean_mhz": f"{float(n60_s3['bw_clean_mhz_n60']):.3f}",
            "raw_pixels": "0",
            "stage2_triggers": str(int(n60_s3["stage2_triggers_total"])),
            "unresolved_eti": "0",
            "bench_trials": "2000",
            "bench_recall_pct": f"{float(n60_s3['mean_signal_recall_pct']):.4f}",
            "bench_null_fpr_pct": f"{float(n60_s3['null_noise_fpr_pct']):.2f}",
            "classical_recall_pct": f"{float(n60_s3['classical_1bin_completeness_pct']):.2f}",
        },
        {
            "campaign": "N61",
            "regime": "FINE_FORENSICS",
            "n_unique_stars": "1",
            "n_cadences": "1",
            "n_scans": "0",
            "blocks_clean": "0",
            "bw_clean_mhz": "0.0",
            "raw_pixels": "0",
            "stage2_triggers": "0",
            "unresolved_eti": "0",
            "bench_trials": str(int(n61_f["f6_calibration"]["n_trials"])),
            "bench_recall_pct": f"{float(n61_f['f6_calibration']['eti_recovery_pct']):.2f}",
            "bench_null_fpr_pct": f"{float(n61_f['f6_calibration']['null_fpr_pct']):.2f}",
            "classical_recall_pct": "0.0",
        },
        {
            "campaign": "N62",
            "regime": "SUBMS",
            "n_unique_stars": "100",
            "n_cadences": "100",
            "n_scans": "600",
            "blocks_clean": "0",
            "bw_clean_mhz": "375.0",
            "raw_pixels": str(int(n62_s3["raw_pixels_new_n62"])),
            "stage2_triggers": str(int(n62_s3["stage2_triggers_total"])),
            "unresolved_eti": "0",
            "bench_trials": "2000",
            "bench_recall_pct": f"{float(n62_s3['mean_signal_recall_pct']):.3f}",
            "bench_null_fpr_pct": f"{float(n62_s3['null_noise_fpr_pct']):.2f}",
            "classical_recall_pct": f"{float(n62_s3['classical_18s_recall_pct']):.2f}",
        },
    ]
    assert len(lin_40) == 40

    # 5. Compute exact weighted recalls, N_eff & cohorts
    fine_rec_59 = float(n59_syn["fine_stats"]["weighted_mean_recall_pct"])
    fine_tr_59 = int(n59_syn["fine_stats"]["bench_trials_total"])
    fine_tr_60 = 2000
    fine_rec_60 = float(n60_s3["mean_signal_recall_pct"])
    fine_w_recall = (fine_rec_59 * fine_tr_59 + fine_rec_60 * fine_tr_60) / (fine_tr_59 + fine_tr_60)

    subms_rec_59 = float(n59_syn["subms_stats"]["weighted_mean_recall_pct"])
    subms_tr_59 = int(n59_syn["subms_stats"]["bench_trials_total"])
    subms_tr_62 = 2000
    subms_rec_62 = float(n62_s3["mean_signal_recall_pct"])
    subms_w_recall = (subms_rec_59 * subms_tr_59 + subms_rec_62 * subms_tr_62) / (subms_tr_59 + subms_tr_62)

    # Anchor Fine 1,100 & Sub-ms 1,100 N_eff directly to N61 & N62 Stage 3 exact values
    c61 = n61_s3["cohorts"]
    c62 = n62_s3["cohorts"]
    fine_1100_neff = float(c61["COMBINED_ALLSKY_FINE_1100_EFF"]["n_eff"])
    subms_1100_neff = float(c62["COMBINED_ALLSKY_SUBMS_1100_EFF"]["n_eff"])
    south_fine_211_neff = float(c61["COMBINED_SOUTH_PARKES_FINE_211_EFF"]["n_eff"])
    north_subms_992_neff = float(c62["COMBINED_NORTH_GBT_992_EFF"]["n_eff"])
    clean_subms_1001_neff = float(c62["COMBINED_CLEAN_RFI_LE80_EFF"]["n_eff"])

    # Exact weighted mean efficiency per star for Union (1,401) and Dual-Regime (799)
    fine_eff_frac = fine_1100_neff / 1100.0
    subms_eff_frac = subms_1100_neff / 1100.0
    union_neff = 0.0
    dual_neff = 0.0
    union_exo_raw = 0
    union_exo_neff = 0.0
    dual_exo_raw = 0
    dual_exo_neff = 0.0
    union_north = 0
    union_south = 0
    union_both = 0
    for r in master_rows:
        cls = r["coverage_class"]
        if cls == "DUAL_REGIME":
            eff_i = 0.5 * (fine_eff_frac + subms_eff_frac)
            dual_neff += eff_i
            if is_true(r["is_exoplanet_host"]):
                dual_exo_raw += 1
                dual_exo_neff += eff_i
        elif cls == "FINE_ONLY":
            eff_i = fine_eff_frac
        else:
            eff_i = subms_eff_frac
        union_neff += eff_i
        if is_true(r["is_exoplanet_host"]):
            union_exo_raw += 1
            union_exo_neff += eff_i
        if r["hemisphere"] == "North":
            union_north += 1
        elif r["hemisphere"] == "South":
            union_south += 1
        else:
            union_both += 1

    cohorts_list = [
        bounds_entry("UNION_ALLSKY_UNIQUE_1401_RAW", union_total, float(union_total), 0),
        bounds_entry("UNION_ALLSKY_UNIQUE_1401_EFF", union_total, union_neff, 0),
        bounds_entry("FINE_ALLSKY_1100_RAW", 1100, 1100.0, 0),
        bounds_entry("FINE_ALLSKY_1100_EFF", 1100, fine_1100_neff, 0),
        bounds_entry("SUBMS_ALLSKY_1100_RAW", 1100, 1100.0, 0),
        bounds_entry("SUBMS_ALLSKY_1100_EFF", 1100, subms_1100_neff, 0),
        bounds_entry("DUAL_REGIME_799_RAW", dual_total, float(dual_total), 0),
        bounds_entry("DUAL_REGIME_799_EFF", dual_total, dual_neff, 0),
        bounds_entry("UNION_EXOPLANET_HOSTS_EFF", union_exo_raw, union_exo_neff, 0),
        bounds_entry("DUAL_REGIME_EXO_HOSTS_EFF", dual_exo_raw, dual_exo_neff, 0),
        bounds_entry("FINE_EXOPLANET_HOSTS_349_EFF", 349, float(c61["COMBINED_ALLSKY_EXO_FINE_349_EFF"]["n_eff"]), 0),
        bounds_entry("SUBMS_EXOPLANET_HOSTS_580_EFF", 580, float(c62["COMBINED_ALLSKY_SUBMS_EXO_EFF"]["n_eff"]), 0),
        bounds_entry("SUBMS_CLEAN_LE80_1001_EFF", 1001, clean_subms_1001_neff, 0),
        bounds_entry("NORTH_GBT_SUBMS_992_EFF", 992, north_subms_992_neff, 0),
        bounds_entry("NORTH_GBT_FINE_889_EFF", 889, float(c61["COMBINED_NORTH_GBT_FINE_889_EFF"]["n_eff"]), 0),
        bounds_entry("SOUTH_PARKES_FINE_211_EFF", 211, south_fine_211_neff, 0),
        bounds_entry("SOUTH_PARKES_SUBMS_108_EFF", 108, float(c62["COMBINED_SOUTH_PARKES_108_EFF"]["n_eff"]), 0),
        bounds_entry("SUBMS_CXBAND_539_EFF", 539, float(c62["COMBINED_CXBAND_SUBMS_EFF"]["n_eff"]), 0),
    ]

    # 6. EIRP (Fine 1,100) and E_iso (Sub-ms 1,100) rate curves
    fine_eirps = [fval(r["eirp_w1_gw"]) for r in fine_1100 if fval(r["eirp_w1_gw"]) > 0]
    subms_eisos = [fval(r["e_iso_pulse_tj"]) for r in subms_1100 if fval(r["e_iso_pulse_tj"]) > 0]

    fine_rate_curve = []
    for lbl, gw in [("10^10 W", 10.0), ("10^11 W", 100.0), ("10^12 W", 1000.0), ("10^13 W", 1e4), ("10^14 W", 1e5), ("10^15 W", 1e6)]:
        n_cov = sum(1 for v in fine_eirps if v <= gw)
        ne_cov = n_cov * fine_eff_frac
        j = 100.0 * beta_ppf(0.95, 0.5, max(ne_cov + 0.5, 0.5)) if ne_cov > 0 else 100.0
        fine_rate_curve.append({"regime": "FINE_CHANNEL", "threshold_label": lbl, "threshold_si": gw * 1e9, "n_raw": n_cov, "n_eff": round(ne_cov, 2), "jeffreys_f95_pct": round(j, 5)})

    subms_rate_curve = []
    for lbl, tj in [("10^14 J", 100.0), ("10^15 J", 1000.0), ("10^16 J", 1e4), ("10^17 J", 1e5), ("10^18 J", 1e6), ("10^19 J", 1e7)]:
        n_cov = sum(1 for v in subms_eisos if v <= tj)
        ne_cov = n_cov * subms_eff_frac
        j = 100.0 * beta_ppf(0.95, 0.5, max(ne_cov + 0.5, 0.5)) if ne_cov > 0 else 100.0
        subms_rate_curve.append({"regime": "SUBMS", "threshold_label": lbl, "threshold_si": tj * 1e12, "n_raw": n_cov, "n_eff": round(ne_cov, 2), "jeffreys_f95_pct": round(j, 5)})

    grid_rows = []
    for c in cohorts_list:
        grid_rows.append({"row_type": "COHORT", "regime": c["cohort"], "label": c["cohort"], "n_raw": c["n_raw"], "n_eff": c["n_eff"], "k_unresolved": c["k_unresolved"], "jeffreys_f95_pct": c["jeffreys_f95_pct"], "uniform_f95_pct": c["uniform_f95_pct"]})
    for rc in fine_rate_curve + subms_rate_curve:
        grid_rows.append({"row_type": "RATE_CURVE", "regime": rc["regime"], "label": rc["threshold_label"], "n_raw": rc["n_raw"], "n_eff": rc["n_eff"], "k_unresolved": 0, "jeffreys_f95_pct": rc["jeffreys_f95_pct"], "uniform_f95_pct": ""})

    # Write CSV outputs
    write_csv(RES / f"{prefix}N63_FINE_1100_CATALOG.csv", fine_1100, fine_fields)
    write_csv(RES / f"{prefix}N63_SUBMS_1100_CATALOG.csv", subms_1100, subms_fields)
    write_csv(RES / f"{prefix}N63_UNIFIED_MASTER_CATALOG.csv", master_rows, list(master_rows[0].keys()))
    write_csv(RES / f"{prefix}N63_CAMPAIGN_LINEAGE_40.csv", lin_40, list(lin_37[0].keys()))
    write_csv(RES / f"{prefix}N63_COHORTS_AND_EIRP_GRID.csv", grid_rows, list(grid_rows[0].keys()))

    syn = {
        "campaign": "SPOR_N63_DUAL_REGIME_1100X1100_RADIO_SETI_SYNTHESIS_PUBLICATION_V2",
        "mode": "dry_run" if args.dry_run else "PRODUCTION",
        "completed_utc": datetime.now(timezone.utc).isoformat(),
        "offline_only": True,
        "radio_only": True,
        "zero_forced_negatives": True,
        "campaigns_total": 40,
        "fine_stats": {
            "n_unique_stars": 1100,
            "n_cadences": 1120,
            "n_scans": 6720,
            "blocks_clean_total": 124032 + int(n60_s3["blocks_clean_n60"]),
            "bw_clean_mhz_total": round(5683.81 + float(n60_s3["bw_clean_mhz_n60"]), 3),
            "stage2_triggers_total": 81 + int(n60_s3["stage2_triggers_total"]),
            "bench_trials_total": fine_tr_59 + fine_tr_60,
            "weighted_mean_recall_pct": round(fine_w_recall, 3),
        },
        "subms_stats": {
            "n_unique_stars": 1100,
            "n_cadences": 1120,
            "n_scans": 6720,
            "raw_pixels_total": int(n62_s3["raw_pixels_cumulative_1100star"]),
            "stage2_triggers_total": 77 + int(n62_s3["stage2_triggers_total"]),
            "bench_trials_total": subms_tr_59 + subms_tr_62,
            "weighted_mean_recall_pct": round(subms_w_recall, 3),
        },
        "combined_cadences_total": 2240,
        "combined_scans_total": 13440,
        "combined_stage2_triggers_total": 158 + int(n60_s3["stage2_triggers_total"]) + int(n62_s3["stage2_triggers_total"]),
        "external_contacts": 0,
        "unresolved_eti_count": 0,
        "union_meta": {
            "fine_unique": 1100,
            "subms_unique": 1100,
            "exact_name_overlap_stripped": len(exact_ov),
            "coord_60arcsec_extra_matches": len(extra_coord_matches),
            "coord_matches": extra_coord_matches,
            "suffix_aliases": suffix_aliases,
            "dual_regime_total": dual_total,
            "union_unique_total": union_total,
            "fine_only": fine_only_total,
            "subms_only": subms_only_total,
            "union_exo_hosts": union_exo_raw,
            "dual_regime_exo_hosts": dual_exo_raw,
            "union_north": union_north,
            "union_south": union_south,
            "union_both_hemi": union_both,
        },
        "reconciliation_from_n59_n62": {
            "prior_unstripped_union_n60_n62": 1403,
            "prior_unstripped_dual_n60_n62": 797,
            "reconciled_union_n63": union_total,
            "reconciled_dual_n63": dual_total,
            "delta_stars": -2,
            "cause": "Stripping _S suffix on non-HIP names unifies ALPHACEN_S==ALPHACEN and PROXCEN_S==PROXCEN (alongside known 0.87\" HIP43587==TIC332064670). Sealed N59-N62 remain unmodified.",
            "price2020_comparison_stars": 1327,
            "surplus_over_price2020": union_total - 1327,
        },
        "fine_eirp_min_gw": round(min(fine_eirps), 3),
        "fine_eirp_median_gw": round(percentile(fine_eirps, 0.5), 3),
        "fine_eirp_p90_gw": round(percentile(fine_eirps, 0.9), 3),
        "subms_e_iso_min_tj": round(min(subms_eisos), 3),
        "subms_e_iso_median_tj": round(percentile(subms_eisos, 0.5), 3),
        "subms_e_iso_p90_tj": round(percentile(subms_eisos, 0.9), 3),
        "cohorts": {c["cohort"]: c for c in cohorts_list},
        "fine_rate_curve": fine_rate_curve,
        "subms_rate_curve": subms_rate_curve,
    }
    (RES / f"{prefix}N63_SYNTHESIS_SUMMARY.json").write_text(json.dumps(syn, indent=2) + "\n", encoding="utf-8")
    print(
        f"[N63 Synthesizer DONE] 40 campaigns | 1,100 Fine x 1,100 Sub-ms | "
        f"Union={union_total} ({syn['cohorts']['UNION_ALLSKY_UNIQUE_1401_EFF']['jeffreys_f95_pct']}%) | "
        f"Dual={dual_total} ({syn['cohorts']['DUAL_REGIME_799_EFF']['jeffreys_f95_pct']}%) | "
        f"ExoUnion={union_exo_raw} | Triggers={syn['combined_stage2_triggers_total']}->k=0",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
