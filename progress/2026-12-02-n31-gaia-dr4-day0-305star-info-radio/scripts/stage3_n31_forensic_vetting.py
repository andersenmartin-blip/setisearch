#!/usr/bin/env python3
"""Stage 3 for Spor N31:
Zero-Forced-Negatives Forensic Vetting (50 Untouched Gaia DR4 Day-Zero Stars across
GBT L, GBT S, and Parkes S), 16 Sub-Gate Tail Audit, and 305-Star Sub-0.7% All-Sky
Fine-Channel L+S Synthesis (N22+N25+N26+N28+N30+N31 = 305 stars, 1,830 scans, 32,640 blocks).
"""
from __future__ import annotations

import csv
import json
import math
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
WS31 = ROOT / "analysis_workspace/work_n31_20261202_gaia_dr4_day0_bl_crossmatch"
WS30 = ROOT / "analysis_workspace/work_n30_20261201_255star_etz_sband_info_radio"
WS22 = ROOT / "analysis_workspace/work_n22_20261129_100star_waterhole_info_radio"
RES = WS31 / "results"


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
            d = 1.0 + aa * d
            d = 1.0 / (d if abs(d) >= 1e-30 else 1e-30)
            c = 1.0 + aa / (c if abs(c) >= 1e-30 else 1e-30)
            h *= d * c
            aa = -(a0 + m) * (qab + m) * x0 / ((a0 + m2) * (qap + m2))
            d = 1.0 + aa * d
            d = 1.0 / (d if abs(d) >= 1e-30 else 1e-30)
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
    for _ in range(80):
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


def load_csv(p: Path) -> list[dict[str, str]]:
    with p.open("r", encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def is_true(v) -> bool:
    return str(v or "").strip().lower() in ("true", "1", "yes", "t")


def vet_trigger(
    trig: dict,
    all_trigs: list[dict],
    diag_map: dict[tuple[str, str, int], dict[str, str]],
    cuts: np.lib.npyio.NpzFile,
    stage3b: dict | None = None,
) -> dict:
    st = trig["star"]
    slab = trig["slab"]
    blk = int(trig["block"])
    freq = float(trig["freq_mhz"])
    gch = int(trig["global_ch"])
    ch = trig["channel"]
    off_max = float(trig["snr_off_max"])
    on_2nd = float(trig["snr_on_2nd"])
    ck = trig.get("cutout_key", "")
    diag = diag_map.get((st, slab, blk), {})

    arr = cuts[ck] if (ck and ck in cuts.files) else None
    n_t = arr.shape[1] if arr is not None else 16
    off_cutout_pix_max = float(np.max(arr[[1, 3, 5]])) if arr is not None else 0.0
    off16_local_max = float(np.max(np.mean(arr[[1, 3, 5], :, 110:147], axis=1) * math.sqrt(float(n_t)))) if arr is not None else 0.0
    off48_full_max = float(np.max(np.mean(arr[[1, 3, 5]], axis=(0, 1)) * math.sqrt(float(3 * n_t)))) if arr is not None else 0.0

    if arr is not None and off_cutout_pix_max >= 10.0:
        return {
            **trig, "record_type": "STAGE2_TRIGGER",
            "forensic_verdict": "TERRESTRIAL_DRIFTING_OFF_RFI", "eti_status": "REJECTED_PROVEN_RFI",
            "evidence": f"Fast-drifting terrestrial RFI in OFF cutout (OFF_pix_max={off_cutout_pix_max:.2f}sig, OFF_stack={off48_full_max:.2f}sig).",
        }

    cross_trigs = [t for t in all_trigs if t["star"] != st and abs(float(t["freq_mhz"]) - freq) <= 0.001]
    if cross_trigs and off16_local_max >= 4.0:
        return {
            **trig, "record_type": "STAGE2_TRIGGER",
            "forensic_verdict": "CROSS_STAR_TOPOCENTRIC_RFI", "eti_status": "REJECTED_PROVEN_RFI",
            "evidence": f"Matched {freq:.6f} MHz across star {cross_trigs[0]['star']} with OFF={off16_local_max:.2f}sig.",
        }

    blk_g4_off = float(diag.get("g4_off") or 0.0)
    if ch.startswith("G4") and (blk_g4_off >= 8.0 and off16_local_max >= 4.0):
        return {
            **trig, "record_type": "STAGE2_TRIGGER",
            "forensic_verdict": "MULTIWIDE_OFF_SCAN_RFI_COUNTERPART", "eti_status": "REJECTED_PROVEN_RFI",
            "evidence": f"Full-bank G4 OFF check in blk {blk} ({slab}) g4_off={blk_g4_off:.2f}sig + local OFF={off16_local_max:.2f}sig.",
        }

    mod_ch = gch % 1048576
    if abs(mod_ch - 524288) <= 32 or mod_ch <= 96 or mod_ch >= 1048480:
        return {
            **trig, "record_type": "STAGE2_TRIGGER",
            "forensic_verdict": "INSTRUMENTAL_PFB_DC_EDGE", "eti_status": "REJECTED_PROVEN_ARTIFACT",
            "evidence": f"Channel {mod_ch} inside PFB coarse DC or edge zone.",
        }

    # Rule 3B-1: Raw un-median-subtracted HDF5 birdie across ALL ON+OFF scans + far-field peer star
    for bc in (stage3b or {}).get("raw_birdie_cases", []):
        if (
            st == bc.get("star")
            and slab == bc.get("slab")
            and blk == int(bc.get("block", -1))
            and abs(gch - int(bc.get("birdie_gch", -999999))) <= 128
            and int(bc.get("n_raw_off_scans_ge10sig", 0)) >= 2
            and float(bc.get("peer_angular_sep_deg", 0.0)) >= 10.0
            and float(bc.get("peer_off_spec_max", 0.0)) >= 20.0
        ):
            return {
                **trig, "record_type": "STAGE2_TRIGGER",
                "forensic_verdict": "CROSS_STAR_ZERO_DRIFT_OFF_BIRDIE", "eti_status": "REJECTED_PROVEN_RFI",
                "evidence": (
                    f"Raw un-median-subtracted HDF5 check at gch={bc['birdie_gch']} ({bc['birdie_freq_mhz']:.7f} MHz): "
                    f"{bc['n_raw_off_scans_ge10sig']}/3 {st} OFF scans={bc['raw_off_spec_min']:.2f}..{bc['raw_off_spec_max']:.2f}sig "
                    f"+ peer {bc['peer_star']} ({bc['peer_angular_sep_deg']:.2f}deg away, +{bc['delta_days']:.2f}d) "
                    f"OFF_max={bc['peer_off_spec_max']:.2f}sig."
                ),
            }

    # Rule 3B-2: Instrumental PFB coarse-channel DC saturation ringing into adjacent blocks
    for dc in (stage3b or {}).get("raw_pfb_dc_cases", []):
        if (
            ch.startswith("G3")
            and st == dc.get("star")
            and slab == dc.get("slab")
            and blk in [int(b) for b in dc.get("adjacent_blocks", [])]
            and float(dc.get("dc_on_spec_max", 0.0)) >= 100000.0
            and int(dc.get("n_raw_off_dc_ge10000sig", 0)) >= 3
            and float(dc.get("peer_angular_sep_deg", 0.0)) >= 10.0
            and float(dc.get("peer_dc_off_spec_max", 0.0)) >= 100000.0
        ):
            return {
                **trig, "record_type": "STAGE2_TRIGGER",
                "forensic_verdict": "INSTRUMENTAL_PFB_DC_SATURATION_RINGING", "eti_status": "REJECTED_PROVEN_ARTIFACT",
                "evidence": (
                    f"Block {blk} flanks PFB coarse DC gch={dc['dc_gch']} ({dc['dc_freq_mhz']:.7f} MHz) with "
                    f"ON saturation={dc['dc_on_spec_max']:.0f}sig & 3/3 OFF={dc['dc_off_spec_min']:.0f}..{dc['dc_off_spec_max']:.0f}sig; "
                    f"identical in peer {dc['peer_star']} ({dc['peer_angular_sep_deg']:.2f}deg away, +{dc['delta_minutes']:.1f}m) "
                    f"OFF_max={dc['peer_dc_off_spec_max']:.0f}sig."
                ),
            }

    return {
        **trig, "record_type": "STAGE2_TRIGGER",
        "forensic_verdict": "UNRESOLVED_CANDIDATE_FOLLOWUP_REQUIRED", "eti_status": "UNRESOLVED_CANDIDATE",
        "evidence": f"Persists cleanly in {ch} ({slab}) at {freq:.6f} MHz (on2={on_2nd:.2f}, off={off_max:.2f}, off16={off16_local_max:.2f}).",
    }


def main() -> int:
    s2 = json.loads((RES / "N31_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
    s30 = json.loads((WS30 / "results/N30_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    s22 = json.loads((WS22 / "results/N22_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    s3b_path = RES / "N31_STAGE3B_RAW_FORENSICS.json"
    stage3b = json.loads(s3b_path.read_text(encoding="utf-8")) if s3b_path.exists() else {}
    man31 = json.loads((ROOT / "inputs_n31_20261202/n31_dr4_50star_fine_manifest.json").read_text(encoding="utf-8"))
    man_map = {c["star"]: c for c in man31["cadences"]}

    cad31 = load_csv(RES / "N31_CADENCE_SUMMARY.csv")
    triggers = load_csv(RES / "N31_STAGE2_TRIGGERS.csv")
    diags = load_csv(RES / "N31_BLOCK_DIAGNOSTICS.csv")
    diag_map = {(d["star"], d["slab"], int(d["block"])): d for d in diags}
    cuts = np.load(RES / "n31_cutouts.npz")

    vet_rows: list[dict] = [vet_trigger(t, triggers, diag_map, cuts, stage3b=stage3b) for t in triggers]
    unresolved_triggers = [v for v in vet_rows if v["eti_status"] == "UNRESOLVED_CANDIDATE"]

    tail_rows: list[dict] = []
    tail_specs = [
        ("G1_GAJJAR_PLASMA_BROADENED", "g1_on2", "g1_off", 14.0, 5.0),
        ("G2_PARABOLIC_DECHIRP", "g2_on2", "g2_off", 14.0, 5.5),
        ("G3_FINE_SPECTRAL_COMB_V2", "comb_on2", "comb_off_max", 14.0, 10.0),
        ("G4_TEMPORAL_OOK_PACKET_BURST", "g4_on2", "g4_off", 6.8, 6.0),
    ]
    trig_keys = {(t["star"], t["slab"], int(t["block"]), t["channel"]) for t in triggers}
    for ch_name, col_on, col_off, th_on, th_off in tail_specs:
        cands = [d for d in diags if (d["star"], d["slab"], int(d["block"]), ch_name) not in trig_keys]
        cands.sort(key=lambda r: float(r[col_on]), reverse=True)
        for d in cands[:4]:
            v_on = float(d[col_on])
            v_off = float(d[col_off])
            if v_on >= th_on and v_off >= th_off:
                reason = f"VETOED_BY_OFF_SCAN_RFI (on2={v_on:.2f} >= {th_on}, off={v_off:.2f} >= {th_off})"
            elif v_on < th_on:
                reason = f"SUBTHRESHOLD_NOISE_TAIL (on2={v_on:.2f} < {th_on}, off={v_off:.2f})"
            else:
                reason = f"VETOED_MIN3_OR_CONTRAST_GATE (on2={v_on:.2f}, off={v_off:.2f})"
            tail_rows.append({
                "star": d["star"], "band_family": d["band_family"], "slab": d["slab"], "block": d["block"], "dist_pc": "",
                "channel": ch_name, "global_ch": int(d["block"]) * 16384 + 8192,
                "freq_mhz": d["freq_center_mhz"], "width_bins": 0, "d1_bins": 0, "d2_bins": 0,
                "snr_a1": "", "snr_a2": "", "snr_a3": "", "snr_on_min3": "",
                "snr_on_2nd": d[col_on], "snr_off_max": d[col_off], "mod_contrast": d["g4_contrast"],
                "comb_lag_bins": 0, "cutout_key": f"TAIL_{d['star']}_{d['slab']}_{ch_name[:2]}_B{d['block']}",
                "record_type": "SUB_GATE_TAIL", "forensic_verdict": reason.split()[0],
                "eti_status": "CLEAR_SUBTHRESHOLD_OR_VETOED", "evidence": reason,
            })

    vet_fields = [
        "record_type", "star", "band_family", "slab", "block", "dist_pc", "channel", "global_ch", "freq_mhz", "width_bins",
        "d1_bins", "d2_bins", "snr_a1", "snr_a2", "snr_a3", "snr_on_min3", "snr_on_2nd", "snr_off_max",
        "mod_contrast", "comb_lag_bins", "cutout_key", "forensic_verdict", "eti_status", "evidence",
    ]
    all_vet = vet_rows + tail_rows
    with (RES / "N31_STAGE3_FORENSIC_VETTING.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=vet_fields)
        w.writeheader()
        w.writerows(all_vet)

    inj = s2["injections"]["per_morphology"]
    mean_comp = float(s2["injections"]["n31_mean_completeness"])
    rate_g1 = float(inj["GAJJAR_PLASMA_10_350HZ"]["n31_rate"])
    rate_g2 = float(inj["FINE_CURVED_ORBITAL"]["n31_rate"])
    rate_g3 = float(inj["FINE_HARMONIC_COMB"]["n31_rate"])
    rate_g4 = float(inj["TEMPORAL_OOK_PACKET_BURST"]["n31_rate"])

    unresolved_stars = {v["star"] for v in unresolved_triggers}
    catalog_rows: list[dict] = []
    for c in sorted(cad31, key=lambda r: (0 if is_true(r["gaia_exoplanet_cand"]) else (1 if is_true(r["nss_any"]) else 2), float(r["dist_pc"]))):
        st = c["star"]
        mc = man_map[st]
        catalog_rows.append({
            "star": st,
            "common_name": c["common_name"],
            "priority_tier": c["priority_tier"],
            "priority_cohort": c["priority_cohort"],
            "band_family": c["band_family"],
            "telescope": c["telescope"],
            "sefd_jy": c["sefd_jy"],
            "dr4_source_id": mc["dr4_source_id"],
            "dr3_source_id": mc["dr3_source_id"],
            "gaia_exoplanet_cand": c["gaia_exoplanet_cand"],
            "new_exo_vs_nasa": c["new_exo_vs_nasa"],
            "nss_any": c["nss_any"],
            "new_vs_dr3_nss": c["new_vs_dr3_nss"],
            "etz_now": c["etz_now"],
            "etz_any_5kyr": c["etz_any_5kyr"],
            "ruwe": c["ruwe"],
            "cadence_id": c["cadence_id"],
            "ra_deg": c["ra_deg"],
            "dec_deg": c["dec_deg"],
            "dist_pc": c["dist_pc"],
            "dist_source": c["dist_source"],
            "n_exoplanets": c["n_exoplanets"],
            "blocks_clean": c["blocks_clean"],
            "bw_clean_mhz": c["bw_clean_mhz"],
            "slab_a_name": c["slab_a_name"],
            "slab_b_name": c["slab_b_name"],
            "slab_a_rfi_5sig_pct": c["slab_a_rfi_5sig_pct"],
            "slab_b_rfi_5sig_pct": c["slab_b_rfi_5sig_pct"],
            "mean_rfi_5sig_pct": c["mean_rfi_5sig_pct"],
            "eirp_w1_gw": c["eirp_w1_gw"],
            "eirp_g4_packet_w1_gw": c["eirp_g4_packet_w1_gw"],
            "stage2_triggers": c["total_triggers"],
            "unresolved_eti": 1 if st in unresolved_stars else 0,
            "eff_weight": round(mean_comp, 4),
        })

    with (RES / "N31_50STAR_DR4_CATALOG.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(catalog_rows[0].keys()))
        w.writeheader()
        w.writerows(catalog_rows)

    k_all_stars = len(unresolved_stars)
    k_all_blocks = len({(v["star"], v["slab"], int(v["block"])) for v in unresolved_triggers})
    k_g1_stars = len({v["star"] for v in unresolved_triggers if v["channel"].startswith("G1")})
    k_g2_stars = len({v["star"] for v in unresolved_triggers if v["channel"].startswith("G2")})
    k_g3_stars = len({v["star"] for v in unresolved_triggers if v["channel"].startswith("G3")})
    k_g4_stars = len({v["star"] for v in unresolved_triggers if v["channel"].startswith("G4")})
    k_exo = sum(1 for r in catalog_rows if is_true(r["gaia_exoplanet_cand"]) and r["unresolved_eti"] > 0)
    k_nss = sum(1 for r in catalog_rows if is_true(r["nss_any"]) and r["unresolved_eti"] > 0)
    k_gbtl = sum(1 for r in catalog_rows if r["band_family"] == "GBT_L" and r["unresolved_eti"] > 0)
    k_gbts = sum(1 for r in catalog_rows if r["band_family"] == "GBT_S" and r["unresolved_eti"] > 0)
    k_pks = sum(1 for r in catalog_rows if r["band_family"] == "PARKES_S" and r["unresolved_eti"] > 0)

    n_stars = len(catalog_rows)
    n_exo = sum(1 for r in catalog_rows if is_true(r["gaia_exoplanet_cand"]))
    n_nss = sum(1 for r in catalog_rows if is_true(r["nss_any"]))
    n_gbtl = sum(1 for r in catalog_rows if r["band_family"] == "GBT_L")
    n_gbts = sum(1 for r in catalog_rows if r["band_family"] == "GBT_S")
    n_pks = sum(1 for r in catalog_rows if r["band_family"] == "PARKES_S")
    n_blk_all = int(s2["blocks_clean_total"])

    l100_c = s22["bayesian_bounds"]["UNIFIED_100_EFF"]
    sb155_c = s30["cohorts"]["COMBINED_SBAND_155STAR_EFF"]
    exo128_c = s30["cohorts"]["COMBINED_ALLSKY_EXO_HOSTS_EFF"]
    all255_c = s30["cohorts"]["COMBINED_ALLSKY_LS_255STAR_EFF"]
    blk26240_c = s30["cohorts"]["COMBINED_ALLSKY_LS_26240_BLOCKS_EFF"]

    k_prior_all = int(all255_c["k_unresolved"])
    k_prior_blk = int(blk26240_c["k_unresolved"])
    k_prior_sb = int(sb155_c["k_unresolved"])
    k_prior_lb = int(l100_c["k_unresolved"])
    k_prior_exo = int(exo128_c["k_unresolved"])

    n_sband_n31 = n_gbts + n_pks
    comb_lb_raw = int(l100_c["n_raw"]) + n_gbtl
    comb_lb_eff = float(l100_c["n_eff"]) + float(n_gbtl) * mean_comp
    comb_sb_raw = int(sb155_c["n_raw"]) + n_sband_n31
    comb_sb_eff = float(sb155_c["n_eff"]) + float(n_sband_n31) * mean_comp
    comb_exo_raw = int(exo128_c["n_raw"]) + n_exo
    comb_exo_eff = float(exo128_c["n_eff"]) + float(n_exo) * mean_comp
    comb_all_raw = int(all255_c["n_raw"]) + n_stars
    comb_all_eff = float(all255_c["n_eff"]) + float(n_stars) * mean_comp
    comb_blk_raw = int(blk26240_c["n_raw"]) + n_blk_all
    comb_blk_eff = float(blk26240_c["n_eff"]) + float(n_blk_all) * mean_comp

    cohorts = {
        "N31_ALL_50_RAW": bounds_dict(k_all_stars, float(n_stars), n_stars),
        "N31_ALL_50_EFF": bounds_dict(k_all_stars, float(n_stars) * mean_comp, n_stars),
        "N31_GAIA_DR4_EXO_9STAR_EFF": bounds_dict(k_exo, float(n_exo) * mean_comp, n_exo),
        "N31_GAIA_DR4_NSS_ORBITS_EFF": bounds_dict(k_nss, float(n_nss) * mean_comp, n_nss),
        "N31_GBT_L_EFF": bounds_dict(k_gbtl, float(n_gbtl) * mean_comp, n_gbtl),
        "N31_GBT_S_EFF": bounds_dict(k_gbts, float(n_gbts) * mean_comp, n_gbts),
        "N31_PARKES_S_EFF": bounds_dict(k_pks, float(n_pks) * mean_comp, n_pks),
        "N31_ALL_6400_BLOCKS_EFF": bounds_dict(k_all_blocks, float(n_blk_all) * mean_comp, n_blk_all),
        "CH_G1_GAJJAR": bounds_dict(k_g1_stars, float(n_stars) * rate_g1, n_stars),
        "CH_G2_DECHIRP": bounds_dict(k_g2_stars, float(n_stars) * rate_g2, n_stars),
        "CH_G3_COMB": bounds_dict(k_g3_stars, float(n_stars) * rate_g3, n_stars),
        "CH_G4_OOK_PACKET": bounds_dict(k_g4_stars, float(n_stars) * rate_g4, n_stars),
        "COMBINED_ALLSKY_EXO_HOSTS_EFF": bounds_dict(k_prior_exo + k_exo, comb_exo_eff, comb_exo_raw),
        "COMBINED_ALLSKY_SBAND_EFF": bounds_dict(k_prior_sb + k_gbts + k_pks, comb_sb_eff, comb_sb_raw),
        "COMBINED_ALLSKY_LBAND_EFF": bounds_dict(k_prior_lb + k_gbtl, comb_lb_eff, comb_lb_raw),
        "COMBINED_ALLSKY_LS_305STAR_RAW": bounds_dict(k_prior_all + k_all_stars, float(comb_all_raw), comb_all_raw),
        "COMBINED_ALLSKY_LS_305STAR_EFF": bounds_dict(k_prior_all + k_all_stars, comb_all_eff, comb_all_raw),
        "COMBINED_ALLSKY_LS_32640_BLOCKS_RAW": bounds_dict(k_prior_blk + k_all_blocks, float(comb_blk_raw), comb_blk_raw),
        "COMBINED_ALLSKY_LS_32640_BLOCKS_EFF": bounds_dict(k_prior_blk + k_all_blocks, comb_blk_eff, comb_blk_raw),
    }

    s3b_summary = {
        "birdie_cases": [
            {
                "star": b["star"],
                "slab": b["slab"],
                "block": b["block"],
                "birdie_gch": b["birdie_gch"],
                "birdie_freq_mhz": b["birdie_freq_mhz"],
                "n_raw_off_scans_ge10sig": b["n_raw_off_scans_ge10sig"],
                "raw_off_spec_range": [b["raw_off_spec_min"], b["raw_off_spec_max"]],
                "peer_star": b["peer_star"],
                "peer_angular_sep_deg": b["peer_angular_sep_deg"],
                "delta_days": b["delta_days"],
                "peer_off_spec_max": b["peer_off_spec_max"],
            }
            for b in stage3b.get("raw_birdie_cases", [])
        ],
        "pfb_dc_cases": [
            {
                "star": d["star"],
                "slab": d["slab"],
                "adjacent_blocks": d["adjacent_blocks"],
                "dc_gch": d["dc_gch"],
                "dc_freq_mhz": d["dc_freq_mhz"],
                "dc_on_spec_max": d["dc_on_spec_max"],
                "n_raw_off_dc_ge10000sig": d["n_raw_off_dc_ge10000sig"],
                "dc_off_spec_range": [d["dc_off_spec_min"], d["dc_off_spec_max"]],
                "peer_star": d["peer_star"],
                "peer_angular_sep_deg": d["peer_angular_sep_deg"],
                "delta_minutes": d["delta_minutes"],
                "peer_dc_off_spec_max": d["peer_dc_off_spec_max"],
                "n26_hip56998_crossref": d.get("n26_hip56998_crossref", []),
            }
            for d in stage3b.get("raw_pfb_dc_cases", [])
        ],
    }

    s3_sum = {
        "completed_utc": datetime.now(timezone.utc).isoformat(),
        "stage2_triggers_total": len(triggers),
        "subgate_tails_audited": len(tail_rows),
        "unresolved_eti_count": len(unresolved_triggers),
        "unresolved_eti_stars": len(unresolved_stars),
        "stage3b_raw_forensics_applied": bool(stage3b),
        "stage3b_raw_forensics_summary": s3b_summary,
        "verdict_counts": dict(Counter(v["forensic_verdict"] for v in vet_rows)),
        "stars_analyzed_n31": n_stars,
        "band_counts_n31": {"GBT_L": n_gbtl, "GBT_S": n_gbts, "PARKES_S": n_pks},
        "gaia_dr4_exoplanet_hosts_n31": n_exo,
        "gaia_dr4_nss_orbits_n31": n_nss,
        "combined_exoplanet_hosts_total": comb_exo_raw,
        "combined_lband_stars_total": comb_lb_raw,
        "combined_sband_stars_total": comb_sb_raw,
        "combined_allsky_ls_stars_total": comb_all_raw,
        "combined_allsky_ls_scans_total": comb_all_raw * 6,
        "combined_allsky_ls_blocks_total": comb_blk_raw,
        "combined_allsky_clean_bw_mhz": float(s2["combined_allsky_ls_clean_bw_mhz"]),
        "cohorts": cohorts,
        "external_contacts": int(len(unresolved_triggers)),
    }
    (RES / "N31_STAGE3_SUMMARY.json").write_text(json.dumps(s3_sum, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(s3_sum, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
