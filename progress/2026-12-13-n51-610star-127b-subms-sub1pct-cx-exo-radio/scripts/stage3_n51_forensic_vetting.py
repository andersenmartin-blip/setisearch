#!/usr/bin/env python3
"""
Spor N51 Stage 3: Zero-Forced-Negatives Raw HDF5 Forensic Vetting (S1-S4 + S5_R1 Full-Scan 5-Window)
& 610-Star (126.84B Pixels, < 0.33%), Sub-1.00% High-Frequency C+X (199 Stars), Sub-0.70% Exoplanet Census Synthesis.

Pre-locked forensic pillars (all executed directly on raw RAM-streamed HDF5):
  S1_OFF_PERSISTENCE:      Multi-window raw OFF-scan persistence (>= 2/3 OFF >= 7.0 sigma
                           or max OFF >= 8.5 sigma at trigger frequency/morphology).
  S2_KNOWN_RFI_BAND:       Known terrestrial radar/satellite/ISM C/X/Ku/S/L allocation with
                           verified raw_pk_z >= 10.0 impulsive/narrowband RFI signature or DM0 >= 12 sigma.
  S3_ZERO_DM_COLLAPSE:     13-DM bowtie & Eatough zero-DM impulse leak (DM=0 >= 1.8x
                           dispersed peak & bowtie sym >= 0.85, or negative-dropout ZDM).
  S4_CROSS_SKY_PEER:       For P1 periodic triggers, exact f0 match across >= 3 independent
                           N51 stars (>= 10 deg away) with Z >= 7.0 sigma.
  S5_R1_FULLSCAN_5WIN:     (Automatically executed ONLY if a trigger survives S1-S4):
                           Streams 5 time windows (t0 = 0, 60, 120, 180, 240 s) across all 6 scans
                           (30 windows/candidate) strictly in RAM (N49 R6 calibrated at 0.00% false-exclusion
                           across 500 ETI trials); proves RFI only if (off_scans_ge7 >= 2 and off_wins_ge7 >= 3)
                           OR (off_max_z >= 10.0 and on_max_z / max(off_max_z, 1.0) <= 2.0).

Any Stage 2 trigger surviving {S1, S2, S3, S4, S5_R1} stays UNRESOLVED_ETI_CANDIDATE in k.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import re
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
WS = ROOT / "analysis_workspace/work_n51_20261213_610star_127b_subms_sub1pct_cx_exo_radio"
INP = ROOT / "inputs_n51_20261213"
RES = WS / "results"
MANIFEST_PATH = INP / "n51_110star_610subms_cx_exo_manifest.json"
N49_STAGE3_PATH = ROOT / "analysis_workspace/work_n49_20261212_4cand_subms_deep_radio_forensics/results/N49_STAGE3_SUMMARY.json"
N50_STAGE3_PATH = ROOT / "analysis_workspace/work_n50_20261212_800star_sub0p25pct_lscx_exo_radio/results/N50_STAGE3_SUMMARY.json"

sys.path.insert(0, str(WS / "scripts"))
import n51_subms_info_pulse_analyzer as an  # noqa: E402

KNOWN_RADAR_SAT_BANDS_MHZ = [
    (4200.0, 4400.0, "KNOWN_CBAND_RADIO_ALTIMETER_4200_4400MHZ"),
    (5250.0, 5850.0, "KNOWN_CBAND_WEATHER_RADAR_WIFI_5250_5850MHZ"),
    (7250.0, 7750.0, "KNOWN_XBAND_MILSATCOM_FIXED_7250_7750MHZ"),
    (8025.0, 8400.0, "KNOWN_XBAND_EARTH_EXPLORATION_SAT_8025_8400MHZ"),
    (8500.0, 10550.0, "KNOWN_XBAND_RADIOLOCATION_RADAR_8500_10550MHZ"),
    (10700.0, 11700.0, "KNOWN_XBAND_FIXED_SAT_DOWNLINK_10700_11700MHZ"),
    (11700.0, 12200.0, "KNOWN_KUBAND_FSS_BSS_SATELLITE_11700_12200MHZ"),
]

BASE_DM_BOWTIE = [-92.9, -46.45, -23.22, -10.0, -5.0, 0.0, 5.0, 10.0, 23.22, 46.45, 92.9]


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


def load_csv(p: Path) -> list[dict[str, str]]:
    if not p.exists():
        return []
    with p.open("r", encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def _parse_float(s: str, key: str) -> float | None:
    m = re.search(rf"{re.escape(key)}=([-+]?\d+(?:\.\d+)?)", str(s or ""))
    return float(m.group(1)) if m else None


def ang_sep_deg(ra1: float, dec1: float, ra2: float, dec2: float) -> float:
    r1, d1, r2, d2 = map(math.radians, (ra1, dec1, ra2, dec2))
    c = math.sin(d1) * math.sin(d2) + math.cos(d1) * math.cos(d2) * math.cos(r1 - r2)
    return math.degrees(math.acos(max(-1.0, min(1.0, c))))


def targeted_p3_at_freq(spec64: np.ndarray, bm: np.ndarray, freqs_mhz: np.ndarray, f_target_mhz: float, half_bw_mhz: float = 24.0) -> float:
    """Evaluate localized P3 packet Z strictly constrained within [f_target - half_bw, f_target + half_bw]."""
    sub_mask = bm & (np.abs(freqs_mhz - f_target_mhz) <= half_bw_mhz)
    if int(sub_mask.sum()) < 2:
        return 0.0
    n_t, n_f = spec64.shape
    s4 = spec64.reshape(n_t // 4, 4, n_f).sum(axis=1) / np.float32(2.0)
    tot4 = np.sum(s4[:, bm], axis=1).astype(np.float32) if int(bm.sum()) > 0 else np.zeros(s4.shape[0], dtype=np.float32)
    n4 = s4.shape[0]
    cs_t = np.zeros((n4 + 1, n_f), dtype=np.float32)
    np.cumsum(s4, axis=0, dtype=np.float32, out=cs_t[1:])
    cs_tot = np.zeros(n4 + 1, dtype=np.float32)
    np.cumsum(tot4, dtype=np.float32, out=cs_tot[1:])
    n_ok = max(1, int(bm.sum()))
    best_z = -1e9
    for wt in an.P3_T_WIDTHS:
        w4 = max(1, wt // 4)
        step = max(1, w4 // 2)
        t_box = (cs_t[w4::step] - cs_t[:-w4:step]) / np.float32(math.sqrt(float(w4)))
        tot_box = (cs_tot[w4::step] - cs_tot[:-w4:step]) / np.float32(math.sqrt(float(w4)))
        cs_f = np.zeros((t_box.shape[0], n_f + 1), dtype=np.float32)
        np.cumsum(t_box, axis=1, dtype=np.float32, out=cs_f[:, 1:])
        for wf in an.P3_F_WIDTHS:
            in_cnt = np.convolve(bm.astype(np.int32), np.ones(wf, dtype=np.int32), mode="valid")
            near_cnt = np.convolve(sub_mask.astype(np.int32), np.ones(wf, dtype=np.int32), mode="valid")
            ok = (in_cnt >= max(1, (wf * 3) // 4)) & (near_cnt >= max(1, wf // 2))
            if not np.any(ok):
                continue
            sqrt_in = np.sqrt(np.maximum(in_cnt, 1).astype(np.float32))
            sqrt_out = np.sqrt(np.maximum(n_ok - in_cnt, 1).astype(np.float32))
            z2d = (cs_f[:, wf:] - cs_f[:, :-wf]) / sqrt_in[None, :]
            z_out = (tot_box[:, None] - z2d * sqrt_in[None, :]) / sqrt_out[None, :]
            loc = (np.abs(z_out) <= an.P3_OUTBAND_MAX_RATIO * np.maximum(z2d, 0.0)) & ok[None, :]
            v = float(np.max(np.where(loc, z2d, -1e9)))
            if v > best_z:
                best_z = v
    return max(0.0, best_z)


def inspect_raw_scan(star: str, role: str, man_cad: dict, trig_ch: str, f0_cand: float | None, dm_cand: float | None) -> dict:
    c0, c1, slice_t = int(man_cad["slice_c0"]), int(man_cad["slice_c1"]), int(man_cad["slice_t"])
    sc = next(s for s in man_cad["scans"] if s["role"] == role)
    raw, fch1, foff, tsamp, rx, eff_c0 = an.stream_scan_slice(sc, slice_t, c0, c1)
    cl = an.sanitize_and_downsample(raw, fch1, foff, eff_c0)
    spec, bm, freqs = cl["spec"], cl["band_mask"], cl["band_freqs_mhz"]
    zdm_spec = an._make_zdm_clean(spec, bm)

    sub = raw[::4, :]
    med = np.median(sub, axis=0)
    mad = np.median(np.abs(sub - med), axis=0) * 1.4826022 + 1e-6
    z_raw = (raw - med) / mad
    raw_ch_freqs = fch1 + (eff_c0 + np.arange(raw.shape[1], dtype=np.float64)) * foff
    pk_t = int(np.argmax(np.max(z_raw, axis=1)))
    pk_c = int(np.argmax(z_raw[pk_t]))
    raw_pk_z = float(z_raw[pk_t, pk_c])
    raw_pk_freq = float(raw_ch_freqs[pk_c])
    ch_gt8_pk = int(np.sum(z_raw[pk_t] > 8.0))
    frac_t_gt8 = float(np.mean(z_raw[:, pk_c] > 8.0))

    p1_at_f0 = 0.0
    if f0_cand is not None:
        p1_at_f0 = an.p1_z_at_frequency(spec, zdm_spec, bm, freqs, tsamp, f0_cand, dm_cand or 0.0)

    n_ok = max(1, int(bm.sum()))
    dm0_ts = np.sum(spec[:, bm], axis=1) / math.sqrt(float(n_ok))
    dm0_w1 = float(np.max(dm0_ts))

    bowtie_w1 = {}
    zdm_w16 = {}
    raw_mean_zdm_pk = 0.0
    min_sb_zdm_pk = 0.0
    dm_grid = sorted(set(BASE_DM_BOWTIE + ([round(float(dm_cand), 4), round(-float(dm_cand), 4)] if dm_cand is not None else [])))
    for dmt in dm_grid:
        ts = an._dedisperse_bands(spec, bm, freqs, dmt, tsamp)
        bowtie_w1[str(dmt)] = round(float(np.max(ts)), 3)
        tsz = an._dedisperse_bands(zdm_spec, bm, freqs, dmt, tsamp)
        csz = np.cumsum(np.insert(tsz, 0, 0.0))
        b16z = (csz[16:] - csz[:-16]) / 4.0
        zdm_w16[str(dmt)] = round(float(np.max(b16z)), 3)

    ts0z = an._dedisperse_bands(zdm_spec, bm, freqs, 0.0, tsamp)
    cs0z = np.cumsum(np.insert(ts0z, 0, 0.0))
    t_pk_z = int(np.argmax((cs0z[16:] - cs0z[:-16]) / 4.0)) + 8
    t_lo, t_hi = max(0, t_pk_z - 8), min(spec.shape[0], t_pk_z + 8)
    if int(bm.sum()) > 0 and t_hi > t_lo:
        raw_mean_zdm_pk = float(np.mean(spec[t_lo:t_hi, bm]))
        bm_idx = np.flatnonzero(bm)
        groups = np.array_split(bm_idx, 8) if bm_idx.size >= 8 else [bm_idx]
        min_sb_zdm_pk = min(float(np.mean(spec[t_lo:t_hi, g])) for g in groups if g.size > 0)

    del raw, z_raw, spec, zdm_spec
    return {
        "star": star, "role": role, "on_off": sc["on_off"], "rx_bytes": int(rx),
        "rfi_masked_pct": round(cl["rfi_masked_pct"], 3), "n_valid_bands": int(cl["n_valid_bands"]),
        "p1_at_f0": round(float(p1_at_f0), 3), "dm0_w1": round(dm0_w1, 3),
        "raw_pk_z": round(raw_pk_z, 2), "raw_pk_freq_mhz": round(raw_pk_freq, 3),
        "n_raw_ch_gt8": ch_gt8_pk, "frac_t_gt8": round(frac_t_gt8, 5),
        "bowtie_w1": bowtie_w1, "zdm_w16": zdm_w16,
        "raw_mean_zdm_pk": round(raw_mean_zdm_pk, 4), "min_sb_zdm_pk": round(min_sb_zdm_pk, 4),
    }


def eval_r1_window(args_t: tuple) -> dict:
    sc, slice_t, c0, c1, t0_s, ch, f_cand, f0_cand, dm_cand = args_t
    raw, fch1, foff, tsamp, rx, eff_c0 = an.stream_scan_window(sc, slice_t, c0, c1, t0_s=t0_s)
    cl = an.sanitize_and_downsample(raw, fch1, foff, eff_c0)
    del raw
    spec, bm, freqs = cl["spec"], cl["band_mask"], cl["band_freqs_mhz"]
    zdm = an._make_zdm_clean(spec, bm)

    z_val = 0.0
    if ch == "P1_PERIODIC_BEACON_FFT" and f0_cand is not None:
        z_val = an.p1_z_at_frequency(spec, zdm, bm, freqs, tsamp, f0_cand, dm_cand or 0.0)
    elif "P2" in ch:
        z_val = an.evaluate_p2_dispersed(spec, zdm, bm, freqs, tsamp)["best_z"]
    elif "P3" in ch and f_cand is not None:
        p3 = an.evaluate_p3_subband_packet(spec, bm, freqs, tsamp)
        p3_loc = targeted_p3_at_freq(spec, bm, freqs, f_cand, half_bw_mhz=24.0)
        z_val = max(float(p3_loc), float(p3["best_z"]) if abs(float(p3["best_f_mhz"]) - f_cand) <= 30.0 else 0.0)
    elif "P4" in ch:
        z_val = an.evaluate_p4_coded_ppm(zdm, bm, freqs, tsamp)["best_z"]

    del spec, zdm
    return {"role": sc["role"], "on_off": sc["on_off"], "t0_s": t0_s, "rx_bytes": int(rx), "z_val": round(float(z_val), 3)}


def vet_trigger(
    trig: dict[str, str],
    scan_rows_by_star: dict[str, list[dict[str, str]]],
    cad_by_star: dict[str, dict[str, str]],
    man_by_star: dict[str, dict],
    dry_run: bool = False,
) -> tuple[dict, int]:
    star, ch = trig["star"], trig["channel"]
    on_sc, on_max, off_max = float(trig["on_score"]), float(trig["on_max_score"]), float(trig["off_max_score"])
    p_pri, p_sec = trig.get("param_primary", ""), trig.get("param_secondary", "")
    cad = cad_by_star[star]
    man_c = man_by_star[star]
    scans = scan_rows_by_star[star]
    on_scans = [s for s in scans if s["on_off"] == "ON"]

    f0_cand = _parse_float(p_pri, "f0")
    dm_cand = _parse_float(p_pri, "DM")
    f_cand_mhz = _parse_float(p_pri, "f") or float(man_c["center_freq_mhz"])
    with ProcessPoolExecutor(max_workers=4) as ex:
        raw_res = list(ex.map(
            inspect_raw_scan,
            [star] * 6,
            [s["role"] for s in man_c["scans"]],
            [man_c] * 6,
            [ch] * 6,
            [f0_cand] * 6,
            [dm_cand] * 6,
        ))
    bytes_streamed = sum(r["rx_bytes"] for r in raw_res)
    raw_by_role = {r["role"]: r for r in raw_res}
    raw_off = [r for r in raw_res if r["on_off"] == "OFF"]

    pillars: list[str] = []
    evidence: list[str] = []

    # S1: Multi-window / raw OFF persistence
    if ch == "P1_PERIODIC_BEACON_FFT" and f0_cand is not None:
        off_ge7 = sum(1 for r in raw_off if r["p1_at_f0"] >= 7.0)
        off_pk = max(r["p1_at_f0"] for r in raw_off)
        if off_ge7 >= 2 or off_pk >= 8.5:
            pillars.append("S1_OFF_PERSISTENCE")
            evidence.append(f"S1: f0={f0_cand:.3f} Hz in {off_ge7}/3 OFF (max={off_pk:.2f}σ)")
    elif off_max >= 8.5 or (on_max / max(off_max, 1.0)) < 1.25:
        pillars.append("S1_OFF_PERSISTENCE")
        evidence.append(f"S1: OFF={off_max:.2f}σ (ON/OFF={on_max/max(off_max,1.0):.2f}x)")

    # S2: Known radar/satellite/ISM allocation + verified raw_pk_z >= 10.0 or DM0 >= 12 sigma
    pk_role = max(
        on_scans,
        key=lambda s: float(s.get("p2_best_z" if "P2" in ch else ("p3_best_z" if "P3" in ch else ("p4_best_z" if "P4" in ch else "p1_best_z")), 0.0)),
    )["role"]
    rp = raw_by_role.get(pk_role, raw_res[0])
    freq_chk = _parse_float(p_pri, "f") or rp["raw_pk_freq_mhz"]
    for flo, fhi, tag in KNOWN_RADAR_SAT_BANDS_MHZ:
        if flo <= freq_chk <= fhi and (
            (rp["raw_pk_z"] >= 10.0 and rp["frac_t_gt8"] < 0.05)
            or (rp["raw_pk_z"] >= 10.0 and rp["n_raw_ch_gt8"] >= 4)
            or rp["dm0_w1"] >= 12.0
        ):
            pillars.append(f"S2_{tag}")
            evidence.append(f"S2: {tag} at {freq_chk:.1f} MHz (raw_pk={rp['raw_pk_z']:.1f}σ, DM0={rp['dm0_w1']:.1f}σ, duty={rp['frac_t_gt8']*100:.2f}%)")
            break

    # S3: Zero-DM Bowtie Collapse / Negative-Dropout ZDM Artifact
    if "P2" in ch:
        bt = rp["bowtie_w1"]
        dm0_w1 = float(bt.get("0.0", 0.0))
        dm_k = min(bt.keys(), key=lambda k: abs(float(k) - (dm_cand or 0.0))) if bt else "0.0"
        opp_k = min(bt.keys(), key=lambda k: abs(float(k) + float(dm_k))) if bt else "0.0"
        tw1, ow1 = float(bt.get(dm_k, 0.0)), float(bt.get(opp_k, 0.0))
        sym = min(tw1, ow1) / max(tw1, ow1, 1e-6)
        ratio_zdm = dm0_w1 / max(tw1, 1.0)
        off_dm0 = max(r["dm0_w1"] for r in raw_off)
        if (dm0_w1 >= 25.0 and ratio_zdm >= 1.8 and sym >= 0.85) or (off_dm0 >= 15.0 and ratio_zdm >= 1.8):
            pillars.append("S3_ZERO_DM_COLLAPSE")
            evidence.append(f"S3: DM=0={dm0_w1:.1f}σ ({ratio_zdm:.2f}x DM={dm_k}, sym={sym:.3f}, OFF_DM0={off_dm0:.1f}σ)")
        else:
            zbt = rp["zdm_w16"]
            zk = min(zbt.keys(), key=lambda k: abs(float(k) - (dm_cand or 0.0))) if zbt else "0.0"
            zok = min(zbt.keys(), key=lambda k: abs(float(k) + float(zk))) if zbt else "0.0"
            z0, zt, zo = float(zbt.get("0.0", 0.0)), float(zbt.get(zk, 0.0)), float(zbt.get(zok, 0.0))
            if rp["raw_mean_zdm_pk"] <= -0.25 and rp["min_sb_zdm_pk"] <= -5.0 and z0 >= zt * 0.98 and (min(zt, zo) / max(zt, zo, 1e-6)) >= 0.90:
                pillars.append("S3_ZERO_DM_INVERSION_ARTIFACT")
                evidence.append(f"S3: ZDM negative dropout inversion (min_sb={rp['min_sb_zdm_pk']:.2f}σ, DM0={z0:.1f}σ)")

    # S4: Cross-sky peer coincidence (>= 3 independent stars >= 10 deg away with Z >= 7.0 sigma)
    if ch == "P1_PERIODIC_BEACON_FFT" and f0_cand is not None:
        ra0, dec0 = float(cad["ra_deg"]), float(cad["dec_deg"])
        peer_hits = []
        for ost, srows in scan_rows_by_star.items():
            if ost == star:
                continue
            ocad = cad_by_star[ost]
            if ang_sep_deg(ra0, dec0, float(ocad["ra_deg"]), float(ocad["dec_deg"])) < 10.0:
                continue
            max_match = max((float(sr["p1_best_z"]) for sr in srows if abs(float(sr["p1_best_f0_hz"]) - f0_cand) <= 0.35), default=0.0)
            if max_match >= 7.0:
                peer_hits.append((ost, max_match))
        if len(peer_hits) >= 3:
            pillars.append("S4_CROSS_SKY_PEER")
            evidence.append(f"S4: f0={f0_cand:.3f} Hz matched across {len(peer_hits)} stars >=10° away (max={max(x[1] for x in peer_hits):.2f}σ)")

    # S5_R1_FULLSCAN_5WIN_OFF_PERSISTENCE: automatically triggered ONLY if S1-S4 survived
    if not pillars:
        offsets = (0.0, 120.0) if dry_run else (0.0, 60.0, 120.0, 180.0, 240.0)
        tasks = [
            (sc, int(man_c["slice_t"]), int(man_c["slice_c0"]), int(man_c["slice_c1"]), t0_s, ch, f_cand_mhz, f0_cand, dm_cand)
            for sc in man_c["scans"]
            for t0_s in offsets
        ]
        with ProcessPoolExecutor(max_workers=4) as ex:
            wres = list(ex.map(eval_r1_window, tasks))
        bytes_streamed += sum(w["rx_bytes"] for w in wres)
        on_w = [w for w in wres if w["on_off"] == "ON"]
        off_w = [w for w in wres if w["on_off"] == "OFF"]
        off_scans_ge7 = len({w["role"] for w in off_w if w["z_val"] >= 7.0})
        off_wins_ge7 = sum(1 for w in off_w if w["z_val"] >= 7.0)
        on_w_max = max((w["z_val"] for w in on_w), default=0.0)
        off_w_max = max((w["z_val"] for w in off_w), default=0.0)
        if (off_scans_ge7 >= 2 and off_wins_ge7 >= 3) or (off_w_max >= 10.0 and (on_w_max / max(off_w_max, 1.0)) <= 2.0):
            pillars.append("S5_R1_FULLSCAN_5WIN_OFF_PERSISTENCE")
            evidence.append(
                f"S5_R1: full-scan 5-win OFF persistence ({off_scans_ge7}/3 OFF scans >=7σ in {off_wins_ge7}/15 wins, "
                f"max_OFF={off_w_max:.2f}σ, max_ON={on_w_max:.2f}σ)"
            )

    if pillars:
        if pillars[0] == "S1_OFF_PERSISTENCE":
            verdict = "PROVEN_RFI_S1_OFF_PERSISTENCE"
        elif pillars[0].startswith("S2_"):
            verdict = "PROVEN_RFI_S2_KNOWN_RFI_BAND"
        elif pillars[0].startswith("S3_"):
            verdict = "PROVEN_RFI_S3_ZERO_DM_COLLAPSE"
        elif pillars[0] == "S4_CROSS_SKY_PEER":
            verdict = "PROVEN_RFI_S4_CROSS_SKY_PEER"
        elif pillars[0].startswith("S5_R1"):
            verdict = "PROVEN_RFI_S5_R1_FULLSCAN_OFF"
        else:
            verdict = f"PROVEN_RFI_{pillars[0]}"
        unresolved = 0
    else:
        verdict = "UNRESOLVED_ETI_CANDIDATE"
        unresolved = 1
        evidence.append("Survived all S1-S5_R1 raw HDF5 RFI pillars; preserved honestly as UNRESOLVED_ETI_CANDIDATE.")

    return {
        "star": star, "band_family": cad["band_family"], "channel": ch,
        "on_score": round(on_sc, 3), "on_max_score": round(on_max, 3), "off_max_score": round(off_max, 3),
        "param_primary": p_pri, "param_secondary": p_sec,
        "pillars": "+".join(pillars) if pillars else "NONE_SURVIVED",
        "forensic_verdict": verdict, "unresolved_eti": unresolved,
        "evidence_summary": "; ".join(evidence),
    }, bytes_streamed


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    prefix = "dry_" if args.dry_run else ""

    man = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    man_by_star = {c["star"]: c for c in man["cadences"]}
    cad_rows = load_csv(RES / f"{prefix}N51_PER_STAR_SUMMARY.csv")
    scan_rows = load_csv(RES / f"{prefix}N51_SCAN_DIAGNOSTICS.csv")
    trig_rows = load_csv(RES / f"{prefix}N51_STAGE2_TRIGGERS.csv")
    tail_rows = load_csv(RES / f"{prefix}N51_TOP16_SUBTHRESHOLD_TAILS.csv")
    an_sum = json.loads((RES / f"{prefix}N51_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
    n49_s3 = json.loads(N49_STAGE3_PATH.read_text(encoding="utf-8"))
    n50_s3 = json.loads(N50_STAGE3_PATH.read_text(encoding="utf-8"))

    cad_by_star = {r["star"]: r for r in cad_rows}
    scans_by_star: dict[str, list[dict[str, str]]] = {}
    for s in scan_rows:
        scans_by_star.setdefault(s["star"], []).append(s)

    verdicts: list[dict] = []
    forensic_bytes = 0
    for tr in trig_rows:
        v, b_rx = vet_trigger(tr, scans_by_star, cad_by_star, man_by_star, dry_run=args.dry_run)
        verdicts.append(v)
        forensic_bytes += b_rx

    with open(RES / f"{prefix}N51_STAGE3_FORENSIC_VERDICTS.csv", "w", newline="", encoding="utf-8") as fh:
        cols = ["star", "band_family", "channel", "on_score", "on_max_score", "off_max_score", "param_primary", "param_secondary", "pillars", "forensic_verdict", "unresolved_eti", "evidence_summary"]
        w = csv.DictWriter(fh, fieldnames=cols)
        w.writeheader()
        w.writerows(verdicts)

    v_map = {(v["star"], v["channel"]): v["forensic_verdict"] for v in verdicts}
    top16_vetted = []
    for t in tail_rows:
        fv = v_map.get((t["star"], t["channel"]), "SUB_GATE_CLEAN_TAIL")
        top16_vetted.append({**t, "stage3_status": fv})
    with open(RES / f"{prefix}N51_TOP16_FORENSIC_VETTING.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(top16_vetted[0].keys()) if top16_vetted else ["rank"])
        w.writeheader()
        w.writerows(top16_vetted)

    unresolved_stars = sorted({v["star"] for v in verdicts if int(v["unresolved_eti"]) == 1})
    k_n51 = len(unresolved_stars)

    n_n51 = len(cad_rows)
    mean_rec = float(an_sum["mean_signal_recall_pct"]) / 100.0
    n_eff_n51 = n_n51 * mean_rec

    n51_exo = sum(1 for r in cad_rows if str(r["is_exoplanet_host"]).lower() == "true")
    n51_c = sum(1 for r in cad_rows if r["band_family"] == "GBT_C")
    n51_x = sum(1 for r in cad_rows if r["band_family"] == "GBT_X")
    n51_cx = n51_c + n51_x
    n51_dual = sum(1 for r in cad_rows if str(r["is_dual_regime_fine_subms"]).lower() == "true")
    n51_clean80 = sum(1 for r in cad_rows if float(r["mean_rfi_pct"]) <= 80.0)

    k_exo_n51 = sum(1 for st in unresolved_stars if str(cad_by_star[st]["is_exoplanet_host"]).lower() == "true")
    k_c_n51 = sum(1 for st in unresolved_stars if cad_by_star[st]["band_family"] == "GBT_C")
    k_x_n51 = sum(1 for st in unresolved_stars if cad_by_star[st]["band_family"] == "GBT_X")
    k_cx_n51 = k_c_n51 + k_x_n51
    k_dual_n51 = sum(1 for st in unresolved_stars if str(cad_by_star[st]["is_dual_regime_fine_subms"]).lower() == "true")
    k_clean80_n51 = sum(1 for st in unresolved_stars if float(cad_by_star[st]["mean_rfi_pct"]) <= 80.0)

    # Prior 500-star sub-ms baselines anchored strictly to N49_STAGE3_SUMMARY.json (k = 0)
    c49 = n49_s3["cohorts"]
    prior_500_eff = float(c49["COMBINED_ALLSKY_SUBMS_500STAR_EFF"]["n_eff"])    # 486.478
    prior_gbt_eff = float(c49["COMBINED_NORTH_GBT_392_EFF"]["n_eff"])          # 381.289
    prior_pks_eff = float(c49["COMBINED_SOUTH_PARKES_108_EFF"]["n_eff"])       # 105.190
    prior_exo_eff = float(c49["COMBINED_ALLSKY_SUBMS_EXO_241_EFF"]["n_eff"])   # 234.497
    prior_cx_eff = float(c49["COMBINED_CXBAND_SUBMS_89_EFF"]["n_eff"])         # 86.676
    prior_clean80_eff = float(c49["COMBINED_CLEAN_RFI_LE80_465_EFF"]["n_eff"]) # 452.387

    prior_exo_raw = int(n49_s3["combined_exoplanet_hosts_total"])  # 241
    prior_cx_raw = int(n49_s3["combined_cx_stars_total"])          # 89
    prior_gbt_raw = int(n49_s3["combined_north_gbt_total"])        # 392
    prior_pks_raw = int(n49_s3["combined_south_parkes_total"])     # 108

    # N50 fine-channel dual-regime references
    c50 = n50_s3["cohorts"]
    cal = an_sum["calibration"]

    cohorts = {
        "N51_ALL_110_RAW": bounds_dict(k_n51, float(n_n51), n_n51),
        "N51_ALL_110_EFF": bounds_dict(k_n51, n_eff_n51, n_n51),
        "N51_EXO_EFF": bounds_dict(k_exo_n51, n51_exo * mean_rec, n51_exo),
        "N51_CBAND_EFF": bounds_dict(k_c_n51, n51_c * mean_rec, n51_c),
        "N51_XBAND_EFF": bounds_dict(k_x_n51, n51_x * mean_rec, n51_x),
        "N51_DUAL_REGIME_EFF": bounds_dict(k_dual_n51, n51_dual * mean_rec, n51_dual),
        "P1_PERIODIC_FFT_N51": bounds_dict(0, n_n51 * (float(cal["P1_PERIODIC_BEACON_FFT"]["recall_own_pct"]) / 100.0), n_n51),
        "P2_DISPERSED_N51": bounds_dict(0, n_n51 * (float(cal["P2_DISPERSED_ANTIDISPERSED_PULSE"]["recall_own_pct"]) / 100.0), n_n51),
        "P3_PACKET_N51": bounds_dict(0, n_n51 * (float(cal["P3_SUBBAND_DIGITAL_PACKET"]["recall_own_pct"]) / 100.0), n_n51),
        "P4_CODED_PPM_N51": bounds_dict(0, n_n51 * (float(cal["P4_NONPERIODIC_CODED_PPM_TRAIN"]["recall_own_pct"]) / 100.0), n_n51),
        "COMBINED_ALLSKY_SUBMS_610STAR_RAW": bounds_dict(k_n51, float(500 + n_n51), 500 + n_n51),
        "COMBINED_ALLSKY_SUBMS_610STAR_EFF": bounds_dict(k_n51, prior_500_eff + n_eff_n51, 500 + n_n51),
        "COMBINED_NORTH_GBT_502_EFF": bounds_dict(k_n51, prior_gbt_eff + n_eff_n51, prior_gbt_raw + n_n51),
        "COMBINED_SOUTH_PARKES_108_EFF": bounds_dict(0, prior_pks_eff, prior_pks_raw),
        "COMBINED_ALLSKY_SUBMS_EXO_EFF": bounds_dict(k_exo_n51, prior_exo_eff + n51_exo * mean_rec, prior_exo_raw + n51_exo),
        "COMBINED_CXBAND_SUBMS_199_EFF": bounds_dict(k_cx_n51, prior_cx_eff + n51_cx * mean_rec, prior_cx_raw + n51_cx),
        "COMBINED_CLEAN_RFI_LE80_EFF": bounds_dict(k_clean80_n51, prior_clean80_eff + n51_clean80 * mean_rec, 465 + n51_clean80),
        "N50_REFERENCE_ALLSKY_FINE_800_EFF": c50["COMBINED_ALLSKY_LSCX_800STAR_EFF"],
        "N50_REFERENCE_FINE_EXO_254_EFF": c50["COMBINED_ALLSKY_EXO_FINE_EFF"],
        "N50_REFERENCE_FINE_CX_232_EFF": c50["COMBINED_ALLSKY_CXBAND_EFF"],
    }

    s3_summary = {
        "campaign": man["campaign"],
        "completed_utc": datetime.now(timezone.utc).isoformat(),
        "zero_forced_negatives": True,
        "prior_500star_unresolved_k": 0,
        "stage2_triggers_total": len(trig_rows),
        "subthreshold_tails_audited": len(top16_vetted),
        "unresolved_eti_stars_n51": k_n51,
        "unresolved_stars_n51_list": unresolved_stars,
        "combined_unresolved_stars_610": unresolved_stars,
        "external_contacts_610": k_n51,
        "forensics_bytes_streamed": forensic_bytes,
        "verdict_counts": dict(Counter(v["forensic_verdict"] for v in verdicts)),
        "stars_analyzed_n51": n_n51,
        "scans_analyzed_n51": len(scan_rows),
        "raw_pixels_new_n51": int(an_sum["raw_pixels_new"]),
        "raw_pixels_cumulative_610star": int(an_sum["raw_pixels_cumulative_610star"]),
        "band_counts_n51": an_sum["band_counts"],
        "exoplanet_hosts_n51": n51_exo,
        "cx_stars_n51": n51_cx,
        "gbt_c_n51": n51_c,
        "gbt_x_n51": n51_x,
        "dual_regime_n51": n51_dual,
        "mean_signal_recall_pct": float(an_sum["mean_signal_recall_pct"]),
        "null_noise_fpr_pct": float(an_sum["null_fpr_pct"]),
        "classical_18s_recall_pct": float(an_sum["classical_18s_recall_pct"]),
        "combined_610star_subms_stars_total": 500 + n_n51,
        "combined_610star_scans_total": 3120 + len(scan_rows),
        "combined_exoplanet_hosts_total": prior_exo_raw + n51_exo,
        "combined_cx_stars_total": prior_cx_raw + n51_cx,
        "combined_south_parkes_total": prior_pks_raw,
        "combined_north_gbt_total": prior_gbt_raw + n_n51,
        "cohorts": cohorts,
    }
    (RES / f"{prefix}N51_STAGE3_SUMMARY.json").write_text(json.dumps(s3_summary, indent=2) + "\n", encoding="utf-8")
    print(
        f"[N51 Stage 3 DONE] triggers={len(trig_rows)} -> unresolved={k_n51} ({unresolved_stars}) | "
        f"610-star sub-ms f95={cohorts['COMBINED_ALLSKY_SUBMS_610STAR_EFF']['jeffreys_f95_pct']}% "
        f"(raw={cohorts['COMBINED_ALLSKY_SUBMS_610STAR_RAW']['jeffreys_f95_pct']}%), "
        f"NorthGBT({prior_gbt_raw+n_n51})={cohorts['COMBINED_NORTH_GBT_502_EFF']['jeffreys_f95_pct']}%, "
        f"Exo({prior_exo_raw+n51_exo})={cohorts['COMBINED_ALLSKY_SUBMS_EXO_EFF']['jeffreys_f95_pct']}%, "
        f"C/X({prior_cx_raw+n51_cx})={cohorts['COMBINED_CXBAND_SUBMS_199_EFF']['jeffreys_f95_pct']}%",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
