#!/usr/bin/env python3
"""
Spor N60 Stage 3: Zero-Forced-Negatives Objective Radio Forensic Vetting
(R5/R1/F1/K1/F2) & Unified 1,100-Star Fine-Channel + Sub-1.00% Parkes South
+ Updated All-Sky Dual-Regime Union Synthesis.

Evaluates every Stage 2 trigger against raw RAM-streamed .fil / .h5 data with:
  - R5_PFB_DC_SPIKE:      coarse-channel DC artifact (>= 50 sigma in OFF) [HDF5_FINE]
  - R1_FIXED_OFF:         raw +/-64-bin OFF-scan peak (>= 7.5 sigma)
  - F1_DRIFT_OFF:         drift-projected A1/A2/A3 trajectory in B1/B2/B3 (>= 7.0 sigma)
  - K1_SIDEBAND_COMB_OFF: +/-5 kHz co-drifting ON/OFF correlation r >= 0.40 & >= 2 peaks >= 5 sigma
  - F2_SAME_SESSION_PEER: same-day/nearby-MJD sky-separated (>= 300") N60 peer at f +/- 2 kHz

Any trigger not objectively refuted by at least one of {R5, R1, F1, K1, F2}
is strictly preserved as UNRESOLVED_ETI_CANDIDATE (`k_unresolved += 1`).
"""
from __future__ import annotations

import os

os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")

import argparse
import csv
import json
import math
import re
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
WS60 = ROOT / "analysis_workspace/work_n60_20261223_parkes_uwl_100star_south_sub1pct_waterhole_radio"
WS59 = ROOT / "analysis_workspace/work_n59_20261223_dual_regime_1000x1000_radio_seti_synthesis_publication"
RES = WS60 / "results"
MANIFEST_PATH = ROOT / "inputs_n60_20261223/n60_parkes_uwl_100star_manifest.json"
N59_SYN_PATH = WS59 / "results/N59_SYNTHESIS_SUMMARY.json"
N59_MASTER_CSV = WS59 / "results/N59_UNIFIED_MASTER_CATALOG.csv"
N59_FINE_CSV = WS59 / "results/N59_FINE_1000_CATALOG.csv"

sys.path.insert(0, str(WS60 / "scripts"))
import n60_parkes_uwl_radio_analyzer as an  # noqa: E402


def norm_name(s: str) -> str:
    s = str(s or "").upper().strip()
    if s.endswith("_S") or s.endswith("_R"):
        s = s[:-2]
    return re.sub(r"[^A-Z0-9.+]", "", s)


def ang_sep_arcsec(ra1: float, dec1: float, ra2: float, dec2: float) -> float:
    r1, d1, r2, d2 = map(math.radians, (ra1, dec1, ra2, dec2))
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


def cohort_entry(n_raw: int, n_eff: float, k: int) -> dict:
    if n_eff <= 0.0:
        return {"n_raw": int(n_raw), "n_eff": 0.0, "k_unresolved": int(k), "jeffreys_f95_pct": 100.0, "uniform_f95_pct": 100.0}
    j = 100.0 * beta_ppf(0.95, k + 0.5, max(n_eff - k + 0.5, 0.5))
    u = 100.0 * beta_ppf(0.95, k + 1.0, max(n_eff - k + 1.0, 1.0))
    return {
        "n_raw": int(n_raw),
        "n_eff": round(float(n_eff), 3),
        "k_unresolved": int(k),
        "jeffreys_f95_pct": round(j, 5),
        "uniform_f95_pct": round(u, 5),
    }


def _stream_window(cad: dict, slab: dict, scan_idx: int, ch_center: int, half_w: int = 2048) -> tuple[np.ndarray, int]:
    is_h5 = cad["format"] == "HDF5_FINE"
    sc = slab["scans"][scan_idx]
    n_t_use = min(16, min(int(s["n_t"]) for s in slab["scans"]))
    c_lo = max(0, ch_center - half_w)
    c_hi = min(int(slab["nchans_file"]), ch_center + half_w)
    if is_h5:
        arr, br, _ = an.stream_hdf5_slab(sc["url"], c_lo, c_hi)
        arr = arr[:n_t_use]
    else:
        arr, br, _ = an.stream_sigproc_fil_slab(sc["url"], int(slab["header_bytes"]), int(slab["nchans_file"]), c_lo, c_hi - c_lo, n_t_use)
    return arr, br


def vet_trigger(tr: dict, cad: dict, all_cads: list[dict]) -> dict:
    slab = next(s for s in cad["slabs"] if s["label"] == tr["slab"])
    ch_c = int(tr["ch_in_file"])
    freq_mhz = float(tr["freq_mhz"])
    d1 = int(tr.get("d1_bins", 0))
    half_w = 2048
    rx_bytes = 0

    arrs = []
    for si in range(6):
        a, br = _stream_window(cad, slab, si, ch_c, half_w=half_w)
        arrs.append(a)
        rx_bytes += br

    n_t, n_f = arrs[0].shape
    off_stack = np.concatenate([arrs[1], arrs[3], arrs[5]], axis=0)
    med = np.median(off_stack, axis=0)
    mad = 1.4826 * np.median(np.abs(off_stack - med[None, :]), axis=0)
    med_mad = float(np.median(mad[mad > 0])) if np.any(mad > 0) else 1.0
    inv_s = 1.0 / np.maximum(mad, 0.75 * med_mad)
    z_scans = [(a - med[None, :]) * inv_s[None, :] for a in arrs]
    center = n_f // 2

    # R5: PFB coarse DC spike (HDF5_FINE only)
    r5_off = 0.0
    if cad["format"] == "HDF5_FINE":
        dc_dist = abs((ch_c % an.CHUNK_SIZE) - an.COARSE_CENTER_BIN)
        if dc_dist <= 64:
            r5_off = float(np.max(np.mean(np.stack([z_scans[1], z_scans[3], z_scans[5]], axis=0), axis=1)[:, max(0, center - 64) : min(n_f, center + 64)]))
    if r5_off >= 50.0:
        return {**tr, "verdict": "PROVEN_RFI_R5_PFB_DC_SPIKE", "veto_metric": round(r5_off, 3), "rx_bytes": rx_bytes, "resolved": True}

    # R1: Fixed raw +/-64-bin OFF peak
    lo, hi = max(0, center - 64), min(n_f, center + 65)
    off_specs = [np.mean(z_scans[si][:, lo:hi], axis=0) * math.sqrt(n_t) for si in (1, 3, 5)]
    r1_off = max(float(np.max(s)) for s in off_specs)
    if r1_off >= 7.5:
        return {**tr, "verdict": "PROVEN_RFI_R1_FIXED_OFF", "veto_metric": round(r1_off, 3), "rx_bytes": rx_bytes, "resolved": True}

    # F1: Drift-projected OFF trajectory
    u = np.linspace(-0.5, 0.5, n_t, dtype=np.float32)
    f1_vals = []
    for si in (1, 3, 5):
        acc = np.zeros(hi - lo, dtype=np.float32)
        for ti in range(n_t):
            sh = int(round(d1 * u[ti]))
            a_lo = max(0, min(n_f - (hi - lo), lo + sh))
            acc += z_scans[si][ti, a_lo : a_lo + (hi - lo)]
        f1_vals.append(float(np.max(acc / math.sqrt(n_t))))
    f1_off = max(f1_vals)
    if f1_off >= 7.0:
        return {**tr, "verdict": "PROVEN_RFI_F1_DRIFT_OFF", "veto_metric": round(f1_off, 3), "rx_bytes": rx_bytes, "resolved": True}

    # K1: Sideband comb correlation (+/-5 kHz)
    sp_on = np.mean(np.stack([z_scans[0], z_scans[2], z_scans[4]], axis=0), axis=(0, 1)) * math.sqrt(3 * n_t)
    sp_off = np.mean(np.stack([z_scans[1], z_scans[3], z_scans[5]], axis=0), axis=(0, 1)) * math.sqrt(3 * n_t)
    if sp_on.size >= 512 and float(np.std(sp_on)) > 1e-6 and float(np.std(sp_off)) > 1e-6:
        r_corr = float(np.corrcoef(sp_on, sp_off)[0, 1])
        n_match = int(np.sum((sp_on >= 5.0) & (sp_off >= 5.0)))
        if r_corr >= 0.40 and n_match >= 2:
            return {**tr, "verdict": "PROVEN_RFI_K1_SIDEBAND_COMB_OFF", "veto_metric": round(r_corr, 3), "rx_bytes": rx_bytes, "resolved": True}

    # F2: Same-session / nearby-MJD sky-separated (>=300") peer check
    peers = [
        c for c in all_cads
        if c["star"] != cad["star"]
        and c["format"] == cad["format"]
        and ang_sep_arcsec(cad["ra_deg"], cad["dec_deg"], c["ra_deg"], c["dec_deg"]) >= 300.0
    ]
    peers.sort(key=lambda c: abs(float(c["mjd_start"]) - float(cad["mjd_start"])))
    peer_hits7 = 0
    peer_max = 0.0
    for pc in peers[:4]:
        pslab = next((s for s in pc["slabs"] if s["f_lo_mhz"] <= freq_mhz <= s["f_hi_mhz"]), None)
        if pslab is None:
            continue
        p_ch = int(round((freq_mhz - float(pslab["fch1_mhz"])) / float(pslab["foff_mhz"])))
        if p_ch < 256 or p_ch >= int(pslab["nchans_file"]) - 256:
            continue
        pa, br = _stream_window(pc, pslab, 0, p_ch, half_w=512)
        rx_bytes += br
        pm = np.median(pa, axis=0)
        pmad = 1.4826 * np.median(np.abs(pa - pm[None, :])) + 1e-12
        pz = float(np.max(np.mean((pa - pm[None, :]) / pmad, axis=0) * math.sqrt(pa.shape[0])))
        peer_max = max(peer_max, pz)
        if pz >= 7.0:
            peer_hits7 += 1
        if peer_hits7 >= 2 or peer_max >= 10.0:
            return {**tr, "verdict": "PROVEN_RFI_F2_SAME_SESSION_PEER", "veto_metric": round(peer_max, 3), "rx_bytes": rx_bytes, "resolved": True}

    return {**tr, "verdict": "UNRESOLVED_ETI_CANDIDATE", "veto_metric": round(max(r1_off, f1_off, peer_max), 3), "rx_bytes": rx_bytes, "resolved": False}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    prefix = "dry_" if args.dry_run else ""

    man = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    cad_by_star = {c["star"]: c for c in man["cadences"]}
    asum = json.loads((RES / f"{prefix}N60_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
    n59 = json.loads(N59_SYN_PATH.read_text(encoding="utf-8"))

    with (RES / f"{prefix}N60_STAGE2_TRIGGERS.csv").open("r", encoding="utf-8", newline="") as f:
        trigs = list(csv.DictReader(f))
    with (RES / f"{prefix}N60_CADENCE_SUMMARY.csv").open("r", encoding="utf-8", newline="") as f:
        cad_rows = list(csv.DictReader(f))

    vet_rows = []
    tot_forensic_bytes = 0
    for i, tr in enumerate(trigs, 1):
        cad = cad_by_star[tr["star"]]
        vr = vet_trigger(tr, cad, man["cadences"])
        tot_forensic_bytes += int(vr["rx_bytes"])
        vet_rows.append(vr)
        print(f"  [Vet {i}/{len(trigs)}] {vr['star']} {vr['channel']} {vr['freq_mhz']} MHz -> {vr['verdict']} ({vr['veto_metric']})", flush=True)

    v_fields = ["star", "band_family", "format", "slab", "blk", "channel", "freq_mhz", "snr_on_2nd", "snr_off_max", "verdict", "veto_metric", "rx_bytes", "resolved"]
    with (RES / f"{prefix}N60_STAGE3_FORENSIC_VETTING.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=v_fields)
        w.writeheader()
        for r in vet_rows:
            w.writerow({k: r.get(k, "") for k in v_fields})

    unresolved_stars = sorted({r["star"] for r in vet_rows if not r["resolved"]})
    k_n60 = len(unresolved_stars)
    verdict_counts = dict(Counter(r["verdict"] for r in vet_rows))

    # --- N60 + Unified 1,100 Fine-Channel + Updated All-Sky Union Cohorts ---
    n60_n = int(asum["stars_analyzed"])
    rec = float(asum["mean_signal_recall_pct"]) / 100.0
    n60_neff = n60_n * rec
    uwl_n = int(asum["pksuwl_stars"])
    h5_n = int(asum["parkes_10cm_h5_stars"])
    exo_n = int(asum["exoplanet_hosts"])
    dual_n = int(asum["dual_regime_subms_overlap"])
    blks_n = int(asum["blocks_clean_total"])

    # Prior N59 Fine-Channel exact stats (all k=0!)
    p_fine_n = int(n59["fine_stats"]["n_unique_stars"])
    p_fine_neff = float(n59["cohorts"]["FINE_1000_EFF"]["n_eff"])
    p_south_n = int(n59["cohorts"]["FINE_SOUTH_PARKES_EFF"]["n_raw"])
    p_south_neff = float(n59["cohorts"]["FINE_SOUTH_PARKES_EFF"]["n_eff"])
    p_north_n = int(n59["cohorts"]["FINE_NORTH_GBT_EFF"]["n_raw"])
    p_north_neff = float(n59["cohorts"]["FINE_NORTH_GBT_EFF"]["n_eff"])
    p_lband_n = int(n59["cohorts"]["FINE_LBAND_EFF"]["n_raw"])
    p_lband_neff = float(n59["cohorts"]["FINE_LBAND_EFF"]["n_eff"])
    p_sband_n = int(n59["cohorts"]["FINE_SBAND_EFF"]["n_raw"])
    p_sband_neff = float(n59["cohorts"]["FINE_SBAND_EFF"]["n_eff"])
    p_exo_n = int(n59["cohorts"]["FINE_EXO_340_EFF"]["n_raw"])
    p_exo_neff = float(n59["cohorts"]["FINE_EXO_340_EFF"]["n_eff"])
    p_blks_n = int(n59["fine_stats"]["blocks_clean_total"])

    # Exact cross-match of N60 against N59 Unified Master Catalog (1,307 stars)
    with N59_MASTER_CSV.open("r", encoding="utf-8", newline="") as f:
        m59 = list(csv.DictReader(f))
    m59_names = {norm_name(r["star"]) for r in m59}
    m59_coords = [(float(r["ra_deg"]), float(r["dec_deg"])) for r in m59]
    new_unique_union = 0
    for r in cad_rows:
        sn = norm_name(r["star"])
        ra, dec = float(r["ra_deg"]), float(r["dec_deg"])
        if sn not in m59_names and not any(ang_sep_arcsec(ra, dec, cr, cd) < 60.0 for cr, cd in m59_coords):
            new_unique_union += 1

    union_n_new = int(n59["union_meta"]["union_unique_total"]) + new_unique_union
    union_neff_new = float(n59["cohorts"]["UNION_ALLSKY_UNIQUE_EFF"]["n_eff"]) + new_unique_union * rec
    dual_n_new = int(n59["union_meta"]["dual_regime_total"]) + dual_n
    dual_neff_new = float(n59["cohorts"]["DUAL_REGIME_INTERSECTION_EFF"]["n_eff"]) + dual_n * rec

    # Unresolved counts per sub-cohort
    unres_set = set(unresolved_stars)
    k_uwl = sum(1 for r in cad_rows if r["star"] in unres_set and r["band_family"] == "PARKES_UWL")
    k_h5 = sum(1 for r in cad_rows if r["star"] in unres_set and r["band_family"] == "PARKES_10CM_S")
    k_exo = sum(1 for r in cad_rows if r["star"] in unres_set and str(r["is_exoplanet_host"]).lower() == "true")
    k_dual = sum(1 for r in cad_rows if r["star"] in unres_set and str(r["in_subms_dual_regime"]).lower() == "true")

    cohorts = {
        "N60_ALL_RAW": cohort_entry(n60_n, float(n60_n), k_n60),
        "N60_ALL_EFF": cohort_entry(n60_n, n60_neff, k_n60),
        "N60_PKSUWL_EFF": cohort_entry(uwl_n, uwl_n * rec, k_uwl),
        "N60_PARKES_10CM_EFF": cohort_entry(h5_n, h5_n * rec, k_h5),
        "N60_EXO_HOSTS_EFF": cohort_entry(exo_n, exo_n * rec, k_exo),
        "N60_DUAL_REGIME_SUBMS_EFF": cohort_entry(dual_n, dual_n * rec, k_dual),
        "N60_BLOCKS_EFF": cohort_entry(blks_n, blks_n * rec, len([r for r in vet_rows if not r["resolved"]])),
        "CH_G1_GAJJAR": cohort_entry(n60_n, n60_n * float(asum["g1_recall_pct"]) / 100.0, sum(1 for r in vet_rows if not r["resolved"] and "G1" in r["channel"])),
        "CH_G2_DECHIRP": cohort_entry(n60_n, n60_n * float(asum["g2_recall_pct"]) / 100.0, sum(1 for r in vet_rows if not r["resolved"] and "G2" in r["channel"])),
        "CH_G3_COMB": cohort_entry(n60_n, n60_n * float(asum["g3_recall_pct"]) / 100.0, sum(1 for r in vet_rows if not r["resolved"] and "G3" in r["channel"])),
        "CH_G4_OOK_PACKET": cohort_entry(n60_n, n60_n * float(asum["g4_recall_pct"]) / 100.0, sum(1 for r in vet_rows if not r["resolved"] and "G4" in r["channel"])),
        "COMBINED_SOUTH_PARKES_FINE_RAW": cohort_entry(p_south_n + n60_n, float(p_south_n + n60_n), k_n60),
        "COMBINED_SOUTH_PARKES_FINE_EFF": cohort_entry(p_south_n + n60_n, p_south_neff + n60_neff, k_n60),
        "COMBINED_NORTH_GBT_FINE_EFF": cohort_entry(p_north_n, p_north_neff, 0),
        "COMBINED_ALLSKY_LBAND_HI_EFF": cohort_entry(p_lband_n + uwl_n, p_lband_neff + uwl_n * rec, k_uwl),
        "COMBINED_ALLSKY_SBAND_EFF": cohort_entry(p_sband_n + n60_n, p_sband_neff + n60_neff, k_n60),
        "COMBINED_ALLSKY_EXO_FINE_EFF": cohort_entry(p_exo_n + exo_n, p_exo_neff + exo_n * rec, k_exo),
        "COMBINED_ALLSKY_FINE_1100_RAW": cohort_entry(p_fine_n + n60_n, float(p_fine_n + n60_n), k_n60),
        "COMBINED_ALLSKY_FINE_1100_EFF": cohort_entry(p_fine_n + n60_n, p_fine_neff + n60_neff, k_n60),
        "UNION_ALLSKY_UNIQUE_RAW": cohort_entry(union_n_new, float(union_n_new), k_n60),
        "UNION_ALLSKY_UNIQUE_EFF": cohort_entry(union_n_new, union_neff_new, k_n60),
        "DUAL_REGIME_INTERSECTION_EFF": cohort_entry(dual_n_new, dual_neff_new, k_dual),
    }

    summary = {
        "campaign": "SPOR_N60_PARKES_UWL_100STAR_SOUTH_SUB1PCT_WATERHOLE_RADIO",
        "mode": "DRY_RUN" if args.dry_run else "PRODUCTION",
        "completed_utc": datetime.now(timezone.utc).isoformat(),
        "radio_only": True,
        "ram_only_streaming": True,
        "zero_forced_negatives": True,
        "stars_analyzed_n60": n60_n,
        "scans_analyzed_n60": n60_n * 6,
        "pksuwl_stars_n60": uwl_n,
        "parkes_10cm_h5_stars_n60": h5_n,
        "exoplanet_hosts_n60": exo_n,
        "dual_regime_subms_overlap_n60": dual_n,
        "new_unique_union_stars_n60": new_unique_union,
        "blocks_clean_n60": blks_n,
        "bw_clean_mhz_n60": asum["bw_clean_mhz_total"],
        "gib_streamed_n60": asum["gib_streamed_total"],
        "forensics_bytes_streamed": tot_forensic_bytes,
        "mean_signal_recall_pct": asum["mean_signal_recall_pct"],
        "null_noise_fpr_pct": asum["null_noise_fpr_pct"],
        "classical_1bin_completeness_pct": asum["classical_1bin_completeness_pct"],
        "stage2_triggers_total": len(trigs),
        "subthreshold_tails_audited": len(asum.get("top_subthreshold_tails", [])),
        "verdict_counts": verdict_counts,
        "unresolved_eti_count_n60": k_n60,
        "unresolved_stars_list": unresolved_stars,
        "external_contacts": k_n60,
        "combined_allsky_fine_stars_total": p_fine_n + n60_n,
        "combined_allsky_fine_scans_total": int(n59["fine_stats"]["n_scans"]) + n60_n * 6,
        "combined_allsky_fine_blocks_total": p_blks_n + blks_n,
        "combined_allsky_fine_bw_mhz_total": round(float(n59["fine_stats"]["bw_clean_mhz_total"]) + float(asum["bw_clean_mhz_total"]), 4),
        "combined_south_parkes_fine_total": p_south_n + n60_n,
        "combined_union_unique_stars_total": union_n_new,
        "combined_dual_regime_stars_total": dual_n_new,
        "cohorts": cohorts,
    }
    (RES / f"{prefix}N60_STAGE3_SUMMARY.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(f"[N60 Stage 3 DONE] triggers={len(trigs)} k={k_n60} South={p_south_n+n60_n} ({cohorts['COMBINED_SOUTH_PARKES_FINE_EFF']['jeffreys_f95_pct']:.5f}%) "
          f"Fine={p_fine_n+n60_n} ({cohorts['COMBINED_ALLSKY_FINE_1100_EFF']['jeffreys_f95_pct']:.5f}%) "
          f"Union={union_n_new} ({cohorts['UNION_ALLSKY_UNIQUE_EFF']['jeffreys_f95_pct']:.5f}%)", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
