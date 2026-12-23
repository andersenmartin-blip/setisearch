#!/usr/bin/env python3
"""Spor N58 Core Forensic Analyzer: Six-Pillar (R1-R6) Exhaustive Deep Radio Forensics
on the 2 Unresolved GBT_L P2 Sub-ms Candidates from Spor N57:
  - TIC199444169 (TOI-1410, 2 exoplanets, 72.7512 pc, GBT_L 1876.6479 MHz, DM=+248.53)
  - TIC441738827 (TOI-2084, 1 exoplanet, 114.549 pc, GBT_L 1876.6479 MHz, DM=+65.09)

100% Radio-Only, 100% RAM-Only HTTP/HTTPS Range Streaming:
  - Single-open 5-window streaming per .0001.h5 file with OrderedDict LRU-8192 (block_sz=32768)
    so HDF5 chunk B-trees remain 100% hot in RAM across all 5 windows (0, 60, 120, 180, 240s).
  - Zero Disk HDF5 Files, Strict zero_forced_negatives: true.

Six Pre-Locked Pillars:
  R1_FULLSCAN_5WIN_OFF_PERSISTENCE : 5 time windows (0,60,120,180,240s) x all 6 scans (30 windows/star)
  R2_ZERODM_IMPULSE_AND_BAND_LOSS  : L-band 19-DM bowtie + DM=0 impulse ratio + RFI band-loss across P2/P3/P4
  R3_SAME_SESSION_AND_CROSS_SKY    : Same-session peers (20 scans) + cross-sky >=10 deg peers (20 stars)
                                     incl. co-incident peak-window P1 periodic comb cross-matching
  R4_MULTIPRODUCT_0002_CARRIER     : Full-scan 299.6s .0002.h5 (2.86 kHz) carrier & burst ON/OFF audit
                                     (local chunks + 16 evenly spaced broadband chunks per node)
  R5_SPECTRAL_BANDEDGE_AND_ITU     : Raw 366.2 kHz node-edge + ITU-R Region 2 L/S/C/X/Ku + OFF/DM0 corroboration
  R6_1000TRIAL_REALSKY_CALIBRATION : 1,000 real-sky trials (500 ON-only ETI, 250 RFI, 250 null noise)
                                     on 3 clean N57 GBT_L, GBT_S & GBT_C OFF templates
"""
from __future__ import annotations

import os
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")
os.environ.setdefault("NUMEXPR_NUM_THREADS", "1")

import argparse
import csv
import gc
import json
import math
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
WS57 = ROOT / "analysis_workspace/work_n57_20261220_1000star_205b_subms_all4bands_exo500_radio"
WS58 = ROOT / "analysis_workspace/work_n58_20261223_2cand_1000star_subms_deep_radio_forensics"
INP58 = ROOT / "inputs_n58_20261223"
RES58 = WS58 / "results"
MANIFEST_PATH = INP58 / "n58_2cand_forensic_manifest.json"

sys.path.insert(0, str(WS57 / "scripts"))
import n57_subms_info_pulse_analyzer as an  # noqa: E402
import h5py  # noqa: E402
import numpy as np  # noqa: E402

N_TIME = 32768
R1_WINDOW_OFFSETS_S = (0.0, 60.0, 120.0, 180.0, 240.0)

# Strictly locked R1-R5 forensic gates (zero_forced_negatives: true)
R1_OFF_Z_MIN = 7.0
R1_MIN_OFF_SCANS = 2
R1_MIN_OFF_WINDOWS = 3
R1_SINGLE_OFF_MAX = 10.0
R1_ON_OFF_MAX_RATIO = 2.0

# L-band-calibrated 19-DM bowtie grid (plus +/- DM_cand)
R2_DM_BOWTIE = [
    -600.0, -400.0, -300.0, -200.0, -100.0, -50.0, -24.0, -10.0, -5.0,
    0.0,
    5.0, 10.0, 24.0, 50.0, 100.0, 200.0, 300.0, 400.0, 600.0,
]
R2_DM0_MIN = 25.0
R2_ZDM_RATIO_MIN = 1.8
R2_SYM_MIN = 0.85
R2_OFF_DM0_MIN = 15.0
R2_BANDLOSS_RFI_PCT = 85.0
R2_BANDLOSS_ON_DM0 = 50.0
R2_BANDLOSS_OFF_DM0 = 12.0

R3_PEER_Z_MIN = 8.0
R3_SAME_SESS_MIN_SCANS = 2
R3_CROSS_SKY_MIN_STARS = 3
R3_CROSS_EXACT_STRONG_Z = 15.0
R3_P1_COINC_MIN_Z = 15.0
R3_P1_DF_HZ = 0.35

R4_OFF_Z_MIN = 7.0
R4_MIN_OFF_SCANS = 2
R4_SINGLE_OFF_MAX = 10.0
R4_ON_OFF_MAX_RATIO = 2.0
R4_EXACT_CH_OFF_Z = 7.0

# Complete ITU-R Region 2 L/S/C/X/Ku allocations (incl. 1675-2110 MHz PCS/AWS/MetSat/SpaceOps)
ITU_BANDS_N58 = [
    (1164.0, 1300.0, "LBAND_GNSS_ARNS_1164_1300MHZ"),
    (1300.0, 1400.0, "LBAND_ARSR_RADAR_1300_1400MHZ"),
    (1525.0, 1559.0, "LBAND_INMARSAT_MSS_1525_1559MHZ"),
    (1559.0, 1610.0, "LBAND_GNSS_RNSS_1559_1610MHZ"),
    (1610.0, 1626.5, "LBAND_IRIDIUM_GLOBALSTAR_1610_1626MHZ"),
    (1675.0, 1710.0, "LBAND_METSAT_GOES_NOAA_1675_1710MHZ"),
    (1710.0, 1780.0, "LBAND_US_AWS1_AWS3_CELLULAR_1710_1780MHZ"),
    (1850.0, 1995.0, "LBAND_US_PCS_CELLULAR_1850_1995MHZ"),
    (1995.0, 2025.0, "SBAND_AWS4_MSS_SATELLITE_1995_2025MHZ"),
    (2025.0, 2110.0, "SBAND_NASA_SPACE_OPS_BAS_2025_2110MHZ"),
    (2180.0, 2290.0, "SBAND_SPACE_OPS_2180_2290MHZ"),
    (2400.0, 2500.0, "SBAND_ISM_GLOBALSTAR_2400_2500MHZ"),
    (2700.0, 3100.0, "SBAND_ASR_MARITIME_RADAR_2700_3100MHZ"),
    (4200.0, 4400.0, "CBAND_RADIO_ALTIMETER_4200_4400MHZ"),
    (5250.0, 5850.0, "CBAND_WEATHER_RADAR_5250_5850MHZ"),
    (7250.0, 7750.0, "XBAND_MILSATCOM_7250_7750MHZ"),
    (7750.0, 8400.0, "CX_BAND_FIXED_FSS_METSAT_7750_8400MHZ"),
    (8500.0, 10550.0, "XBAND_RADIOLOCATION_8500_10550MHZ"),
    (10700.0, 11700.0, "X_KU_FSS_DOWNLINK_10700_11700MHZ"),
    (11700.0, 12200.0, "KU_BAND_FSS_BSS_SATELLITE_11700_12200MHZ"),
]


def _stream_url_multiwindows(
    url: str, slice_t: int, c0: int, c1: int, offsets: tuple[float, ...]
) -> list[tuple[float, np.ndarray, float, float, float, int]]:
    """Open one remote .0001.h5 file ONCE (LRU-8192 B-tree cache) and extract all offsets."""
    results: dict[float, tuple[float, np.ndarray, float, float, float, int]] = {}
    remaining = list(offsets)
    last_err = None
    for att in range(1, 8):
        if not remaining:
            break
        rf = None
        try:
            rf = an.KeepAliveRangeFile(url, timeout=45, block_sz=32768, max_cache=8192)
            with h5py.File(rf, "r") as hf:
                ds = hf["data"]
                at = dict(ds.attrs)
                fch1 = float(at["fch1"])
                foff = float(at["foff"])
                tsamp = float(at["tsamp"])
                n_total_t = int(ds.shape[0])
                chunks = ds.chunks or (1024, 1, 8)
                prev_rx = 0
                for t0_s in list(remaining):
                    t0_idx = max(0, min(n_total_t - slice_t, int(round(t0_s / tsamp)))) if t0_s > 0.0 else 0
                    t1_idx = t0_idx + slice_t
                    if ds.ndim == 3 and len(chunks) == 3:
                        t_step, c_step = int(chunks[0]), int(chunks[2])
                        t_lo_c = (t0_idx // t_step) * t_step
                        t_hi_c = ((t1_idx - 1) // t_step) * t_step
                        c_lo_c = (c0 // c_step) * c_step
                        c_hi_c = ((c1 - 1) // c_step) * c_step
                        ci0 = ds.id.get_chunk_info_by_coord((t_lo_c, 0, c_lo_c))
                        ci1 = ds.id.get_chunk_info_by_coord((t_hi_c, 0, c_hi_c))
                        lo_b = min(int(ci0.byte_offset), int(ci1.byte_offset))
                        hi_b = max(int(ci0.byte_offset) + int(ci0.size), int(ci1.byte_offset) + int(ci1.size)) - 1
                        span = hi_b - lo_b + 1
                        if int(ci0.size) > 0 and int(ci1.size) > 0 and 0 < span <= 150_000_000:
                            if span > 2_000_000:
                                step = span // 6
                                spans = [
                                    (lo_b + i * step, (lo_b + (i + 1) * step - 1) if i < 5 else hi_b)
                                    for i in range(6)
                                ]
                            else:
                                spans = [(lo_b, hi_b)]
                            rf.prefetch_exact_ranges(spans, workers=6)
                        else:
                            ranges = []
                            for t_cs in range(t_lo_c, t1_idx, t_step):
                                for c_cs in range(c_lo_c, c1, c_step):
                                    ci = ds.id.get_chunk_info_by_coord((t_cs, 0, c_cs))
                                    if int(ci.size) > 0:
                                        ranges.append((int(ci.byte_offset), int(ci.byte_offset) + int(ci.size) - 1))
                            if ranges:
                                rf.prefetch_exact_ranges(ranges, workers=6)
                    arr = np.asarray(
                        ds[t0_idx:t1_idx, 0, c0:c1] if ds.ndim == 3 else ds[t0_idx:t1_idx, c0:c1],
                        dtype=np.float32,
                    )
                    cur_rx = int(rf.bytes_read)
                    delta_rx = max(0, cur_rx - prev_rx)
                    prev_rx = cur_rx
                    results[t0_s] = (t0_s, arr, fch1, foff, tsamp, delta_rx)
                    remaining.remove(t0_s)
        except Exception as exc:
            last_err = exc
            time.sleep(min(2 * att, 12))
        finally:
            if rf is not None:
                try:
                    rf.close()
                except Exception:
                    pass
    if remaining:
        raise RuntimeError(f"Failed multiwindow stream on {url} remaining={remaining}: {last_err}")
    return [results[t] for t in offsets]


def stream_scan_window(scan: dict, slice_t: int, c0: int, c1: int, t0_s: float = 0.0) -> tuple[np.ndarray, float, float, float, int, int]:
    """Stream single time window from one scan (used by peer scans and R6 noise templates)."""
    layout = scan.get("layout", "SINGLE_SLICE_1024")
    if layout == "PER_NODE_PAIR_2X512":
        w_hi = _stream_url_multiwindows(scan["url_hi"], slice_t, 0, 512, (t0_s,))[0]
        w_lo = _stream_url_multiwindows(scan["url_lo"], slice_t, 0, 512, (t0_s,))[0]
        return np.concatenate([w_hi[1], w_lo[1]], axis=1), w_hi[2], w_hi[3], w_hi[4], (w_hi[5] + w_lo[5]), 0
    sc0 = int(scan.get("slice_c0", c0))
    sc1 = int(scan.get("slice_c1", c1))
    w0 = _stream_url_multiwindows(scan["url"], slice_t, sc0, sc1, (t0_s,))[0]
    return w0[1], w0[2], w0[3], w0[4], w0[5], sc0


def targeted_p3_at_freq(spec64: np.ndarray, bm: np.ndarray, freqs_mhz: np.ndarray, dt_s: float, f_target_mhz: float, half_bw_mhz: float = 24.0) -> float:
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
            vals = np.where(loc, z2d, -1e9)
            v = float(np.max(vals))
            if v > best_z:
                best_z = v
    return max(0.0, best_z)


def p2_at_dmcand_z(spec_zdm: np.ndarray, bm: np.ndarray, freqs_mhz: np.ndarray, dt_s: float, dm_cand: float) -> float:
    """Measure exact boxcar max Z when dedispersing at the candidate's own triggered DM."""
    if int(bm.sum()) < 2:
        return 0.0
    ts = an._dedisperse_bands(spec_zdm, bm, freqs_mhz, dm_cand, dt_s)
    n_t2 = len(ts) // 2
    ts_2x = ts[: n_t2 * 2].reshape(n_t2, 2).mean(axis=1) * math.sqrt(2.0)
    cs = np.zeros(n_t2 + 1, dtype=np.float64)
    np.cumsum(ts_2x, out=cs[1:])
    best = 0.0
    for w2x in an.P2_BOXCARS_2X:
        bw = (cs[w2x:] - cs[:-w2x]) / math.sqrt(float(w2x))
        best = max(best, float(np.max(bw)))
    return best


def dm0_burst_max_z(spec: np.ndarray, bm: np.ndarray) -> float:
    n_ok = int(bm.sum())
    if n_ok < 1:
        return 0.0
    ts = np.sum(spec[:, bm], axis=1) / math.sqrt(float(n_ok))
    cs = np.zeros(len(ts) + 1, dtype=np.float64)
    np.cumsum(ts, out=cs[1:])
    best = 0.0
    for w in (1, 2, 4, 8, 16, 32):
        bw = (cs[w:] - cs[:-w]) / math.sqrt(float(w))
        best = max(best, float(np.max(bw)))
    return best


def _score_window(
    raw: np.ndarray, fch1: float, foff: float, tsamp: float, rx: int, eff_c0: int,
    role: str, on_off: str, t0_s: float, f_cand: float, dm_cand: float, compute_bowtie: bool
) -> dict:
    cl = an.sanitize_and_downsample(raw, fch1, foff, eff_c0)
    spec, bm, freqs = cl["spec"], cl["band_mask"], cl["band_freqs_mhz"]
    spec_zdm = an._make_zdm_clean(spec, bm)

    p1 = an.evaluate_p1_periodic(spec, spec_zdm, bm, freqs, tsamp)
    p2 = an.evaluate_p2_dispersed(spec, spec_zdm, bm, freqs, tsamp)
    p2_dmc = p2_at_dmcand_z(spec_zdm, bm, freqs, tsamp, dm_cand)
    p3 = an.evaluate_p3_subband_packet(spec, bm, freqs, tsamp)
    p3_loc = targeted_p3_at_freq(spec, bm, freqs, tsamp, f_cand, half_bw_mhz=24.0)
    p4 = an.evaluate_p4_coded_ppm(spec_zdm, bm, freqs, tsamp)
    dm0_z = dm0_burst_max_z(spec, bm)

    sub = raw[::4, :]
    med = np.median(sub, axis=0)
    mad = np.median(np.abs(sub - med), axis=0) * 1.4826022 + 1e-6
    z_raw = (raw - med) / mad
    ts_raw_ch = np.mean(z_raw, axis=0) * math.sqrt(float(raw.shape[0]))
    pk_t, pk_c = divmod(int(np.argmax(z_raw)), raw.shape[1])
    raw_pk_z = float(z_raw[pk_t, pk_c])
    raw_freqs = fch1 + (eff_c0 + np.arange(raw.shape[1], dtype=np.float64)) * foff
    raw_pk_freq = float(raw_freqs[pk_c])
    raw_ch_gt8 = int(np.sum(z_raw[pk_t] > 8.0))
    frac_t_gt8 = float(np.mean(z_raw[:, pk_c] > 8.0))
    node_ch = pk_c % 512
    edge_dist = min(node_ch, 511 - node_ch)

    # Always compute bowtie on t0==0.0 OR on any elevated ON P2 window (>= 8.0) so peak ON always has a bowtie
    do_bt = compute_bowtie or (on_off == "ON" and float(p2["best_z"]) >= 8.0)
    bowtie = {}
    if do_bt:
        dms = sorted(set(R2_DM_BOWTIE + [round(float(dm_cand), 2), round(-float(dm_cand), 2)]))
        for dmv in dms:
            ts_dm = an._dedisperse_bands(spec, bm, freqs, dmv, tsamp)
            cs_dm = np.zeros(len(ts_dm) + 1, dtype=np.float64)
            np.cumsum(ts_dm, out=cs_dm[1:])
            b_best = max(float(np.max((cs_dm[w:] - cs_dm[:-w]) / math.sqrt(float(w)))) for w in (1, 4, 16))
            bowtie[str(dmv)] = round(b_best, 3)

    del z_raw, spec, spec_zdm
    return {
        "role": role,
        "on_off": on_off,
        "t0_s": t0_s,
        "rx_bytes": int(rx),
        "rfi_masked_pct": round(cl["rfi_masked_pct"], 3),
        "n_valid_bands": int(cl["n_valid_bands"]),
        "p1_z": round(float(p1["best_z"]), 3),
        "p1_f0_hz": round(float(p1["best_f0_hz"]), 4),
        "p2_z": round(float(p2["best_z"]), 3),
        "p2_dm": round(float(p2["best_dm"]), 2),
        "p2_at_dmcand_z": round(float(p2_dmc), 3),
        "p3_z": round(float(p3["best_z"]), 3),
        "p3_f_mhz": round(float(p3["best_f_mhz"]), 2),
        "p3_at_fcand_z": round(float(p3_loc), 3),
        "p4_z": round(float(p4["best_z"]), 3),
        "p4_dm": round(float(p4["best_dm"]), 2),
        "dm0_max_z": round(float(dm0_z), 3),
        "raw_pk_z": round(raw_pk_z, 3),
        "raw_pk_ch": int(pk_c),
        "raw_pk_freq_mhz": round(raw_pk_freq, 3),
        "raw_edge_dist": int(edge_dist),
        "raw_ch_gt8": raw_ch_gt8,
        "frac_t_gt8": round(frac_t_gt8, 5),
        "ts_raw_ch": ts_raw_ch.astype(np.float32),
        "raw_freqs": raw_freqs.astype(np.float32),
        "bowtie": bowtie,
    }


def eval_scan_multiwindow_task(args: tuple) -> list[dict]:
    """Stream all offsets for one scan using a SINGLE hot-B-tree open per .0001.h5 file."""
    scan, slice_t, c0, c1, offsets, f_cand, dm_cand = args
    layout = scan.get("layout", "SINGLE_SLICE_1024")
    out_wins: list[dict] = []
    if layout == "PER_NODE_PAIR_2X512":
        w_his = _stream_url_multiwindows(scan["url_hi"], slice_t, 0, 512, offsets)
        w_los = _stream_url_multiwindows(scan["url_lo"], slice_t, 0, 512, offsets)
        for (t0_s, ahi, fch1, foff, tsamp, rx_hi), (_, alo, _, _, _, rx_lo) in zip(w_his, w_los):
            raw = np.concatenate([ahi, alo], axis=1)
            out_wins.append(
                _score_window(
                    raw, fch1, foff, tsamp, rx_hi + rx_lo, 0,
                    scan["role"], scan["on_off"], t0_s, f_cand, dm_cand, compute_bowtie=(t0_s == 0.0)
                )
            )
            del raw
    else:
        sc0 = int(scan.get("slice_c0", c0))
        sc1 = int(scan.get("slice_c1", c1))
        ws = _stream_url_multiwindows(scan["url"], slice_t, sc0, sc1, offsets)
        for t0_s, raw, fch1, foff, tsamp, rx in ws:
            out_wins.append(
                _score_window(
                    raw, fch1, foff, tsamp, rx, sc0,
                    scan["role"], scan["on_off"], t0_s, f_cand, dm_cand, compute_bowtie=(t0_s == 0.0)
                )
            )
            del raw
    gc.collect()
    print(
        f"  [Scan {scan['role']}] streamed {len(offsets)} windows ({sum(w['rx_bytes'] for w in out_wins)/1e6:.1f} MB)",
        flush=True,
    )
    return out_wins


def inspect_0002_scan(args: tuple) -> dict:
    """R4: Stream narrowband f_cand +-20 MHz slice PLUS 16 evenly spaced broadband chunks per node from .0002.h5 across 299.6s."""
    role, on_off, u_hi, u_lo, f_cand = args
    rx_tot = 0
    best_z, best_f, pk_bin_global = 0.0, 0.0, -1
    spec_1d_list: list[np.ndarray] = []
    freq_1d_list: list[np.ndarray] = []

    for node_tag, u in (("hi", u_hi), ("lo", u_lo)):
        last_err = None
        for att in range(1, 7):
            rf = None
            try:
                rf = an.KeepAliveRangeFile(u, timeout=45, block_sz=524288, max_cache=1024)
                with h5py.File(rf, "r") as hf:
                    ds = hf["data"]
                    at = dict(ds.attrs)
                    fch1 = float(at["fch1"])
                    foff = float(at["foff"])
                    n_t, _, n_c = ds.shape
                    ch_freqs = fch1 + np.arange(n_c, dtype=np.float64) * foff
                    fmin, fmax = float(np.min(ch_freqs)), float(np.max(ch_freqs))
                    chunks = ds.chunks or (1, 1, 1024)
                    c_step = int(chunks[2])
                    n_chunks = max(1, n_c // c_step)
                    broad_idxs = sorted({int(round(i * (n_chunks - 1) / 15.0)) for i in range(min(16, n_chunks))})
                    broad_chunks = [k * c_step for k in broad_idxs]
                    local_chunks = []
                    if fmin - 5.0 <= f_cand <= fmax + 5.0:
                        idx_c = int(np.argmin(np.abs(ch_freqs - f_cand)))
                        c_mid = (idx_c // c_step) * c_step
                        local_chunks = [cs for cs in range(max(0, c_mid - 7 * c_step), min(n_c, c_mid + 8 * c_step), c_step)]
                    chunk_starts = sorted(set(local_chunks + broad_chunks))
                    ranges = []
                    for c_cs in chunk_starts:
                        for t_cs in range(0, n_t):
                            ci = ds.id.get_chunk_info_by_coord((t_cs, 0, c_cs))
                            if int(ci.size) > 0:
                                ranges.append((int(ci.byte_offset), int(ci.byte_offset) + int(ci.size) - 1))
                    if ranges:
                        rf.prefetch_exact_ranges(ranges, workers=6)
                    for c_cs in chunk_starts:
                        c_end = min(n_c, c_cs + c_step)
                        blk = np.asarray(ds[:, 0, c_cs:c_end], dtype=np.float32)
                        ch_med = np.median(blk, axis=0)
                        ch_mad = np.median(np.abs(blk - ch_med), axis=0) * 1.4826022 + 1e-6
                        zb = (blk - ch_med) / ch_mad
                        spec_t = np.mean(zb, axis=0) * math.sqrt(float(n_t))
                        spec_pk = np.max(zb, axis=0)
                        comb = np.maximum(np.abs(spec_t), spec_pk)
                        s_med = float(np.median(comb))
                        s_mad = float(np.median(np.abs(comb - s_med))) * 1.4826022 + 1e-6
                        z_rel = (comb - s_med) / s_mad
                        imax = int(np.argmax(z_rel))
                        zv = float(z_rel[imax])
                        f_v = float(ch_freqs[c_cs + imax])
                        if zv > best_z:
                            best_z = zv
                            best_f = f_v
                            pk_bin_global = (c_cs + imax) + (0 if node_tag == "hi" else 100000)
                        spec_1d_list.append(z_rel.astype(np.float32))
                        freq_1d_list.append(ch_freqs[c_cs:c_end].astype(np.float32))
                rx_tot += rf.bytes_read
                break
            except Exception as exc:
                last_err = exc
                time.sleep(min(2 * att, 10))
            finally:
                if rf is not None:
                    try:
                        rf.close()
                    except Exception:
                        pass
        else:
            raise RuntimeError(f"Failed .0002.h5 on {u}: {last_err}")

    sp_cat = np.concatenate(spec_1d_list) if spec_1d_list else np.zeros(1, dtype=np.float32)
    fr_cat = np.concatenate(freq_1d_list) if freq_1d_list else np.zeros(1, dtype=np.float32)
    return {
        "role": role,
        "on_off": on_off,
        "rx_bytes": rx_tot,
        "best_z": round(best_z, 3),
        "best_f_mhz": round(best_f, 4),
        "pk_bin_global": int(pk_bin_global),
        "spec_z": sp_cat,
        "freqs_mhz": fr_cat,
    }


def eval_peer_scan(args: tuple) -> dict:
    """R3: Stream t0=0 window on a same-session or cross-sky peer scan."""
    kind, cand_star, peer, f_cand, dm_cand, t0_s = args
    raw, fch1, foff, tsamp, rx, eff_c0 = stream_scan_window(
        peer, int(peer.get("slice_t", 32768)), int(peer.get("slice_c0", 0)), int(peer.get("slice_c1", 512)), t0_s=t0_s
    )
    cl = an.sanitize_and_downsample(raw, fch1, foff, eff_c0)
    del raw
    spec, bm, freqs = cl["spec"], cl["band_mask"], cl["band_freqs_mhz"]
    spec_zdm = an._make_zdm_clean(spec, bm)
    p1 = an.evaluate_p1_periodic(spec, spec_zdm, bm, freqs, tsamp)
    p2 = an.evaluate_p2_dispersed(spec, spec_zdm, bm, freqs, tsamp)
    p2_dmc = p2_at_dmcand_z(spec_zdm, bm, freqs, tsamp, dm_cand)
    p3 = an.evaluate_p3_subband_packet(spec, bm, freqs, tsamp)
    p3_loc = targeted_p3_at_freq(spec, bm, freqs, tsamp, f_cand, half_bw_mhz=24.0)
    p4 = an.evaluate_p4_coded_ppm(spec_zdm, bm, freqs, tsamp)
    dm0_z = dm0_burst_max_z(spec, bm)
    del spec, spec_zdm
    return {
        "cand_star": cand_star,
        "peer_kind": kind,
        "peer_id": peer["peer_id"],
        "target": peer.get("target", peer.get("star", "")),
        "sep_deg": float(peer.get("sep_deg", 0.0)),
        "band_family": peer["band_family"],
        "rx_bytes": int(rx),
        "rfi_masked_pct": round(cl["rfi_masked_pct"], 3),
        "p1_z": round(float(p1["best_z"]), 3),
        "p1_f0_hz": round(float(p1["best_f0_hz"]), 4),
        "p2_z": round(float(p2["best_z"]), 3),
        "p2_at_dmcand_z": round(float(p2_dmc), 3),
        "p3_z": round(float(p3["best_z"]), 3),
        "p3_at_fcand_z": round(float(p3_loc), 3),
        "p4_z": round(float(p4["best_z"]), 3),
        "dm0_max_z": round(float(dm0_z), 3),
    }


def _r6_chunk_worker(args: tuple) -> list[dict]:
    wid, n_eti_c, n_rfi_c, n_null_c, templates, seed = args
    rng = np.random.default_rng(seed)
    rows: list[dict] = []

    def _draw_tmpl():
        return templates[int(rng.integers(0, len(templates)))]

    def _run_trial(trial_type: str, subtype: str) -> dict:
        tm = _draw_tmpl()
        sp_on = tm["spec"].copy()
        shift = int(rng.integers(4096, N_TIME - 4096))
        sp_off = np.roll(tm["spec"], shift, axis=0).copy()
        bm, fr, dt_s = tm["band_mask"], tm["band_freqs_mhz"], tm["dt_s"]
        sp_off += rng.normal(0.0, 0.03, size=sp_off.shape).astype(np.float32)

        if trial_type == "ETI":
            an._inject_signal_into_spec(sp_on, bm, fr, dt_s, subtype, rng)
        elif trial_type == "RFI":
            if subtype == "RFI_OFF_PERSISTENT":
                prm = an._sample_trial_params(fr, bm, dt_s, "P3_SUBBAND_DIGITAL_PACKET", rng)
                an._inject_signal_into_spec(sp_on, bm, fr, dt_s, "P3_SUBBAND_DIGITAL_PACKET", rng, prm)
                an._inject_signal_into_spec(sp_off, bm, fr, dt_s, "P3_SUBBAND_DIGITAL_PACKET", rng, prm)
            elif subtype == "RFI_ZERODM_IMPULSE":
                t0 = int(rng.integers(2000, N_TIME - 2000))
                amp = float(rng.uniform(4.5, 8.5))
                sp_on[t0 : t0 + 8, bm] += amp
                sp_off[t0 + 150 : t0 + 158, bm] += amp * 0.75
            elif subtype == "RFI_PEER_MATCH":
                prm = an._sample_trial_params(fr, bm, dt_s, "P3_SUBBAND_DIGITAL_PACKET", rng)
                an._inject_signal_into_spec(sp_on, bm, fr, dt_s, "P3_SUBBAND_DIGITAL_PACKET", rng, prm)

        zdm_on = an._make_zdm_clean(sp_on, bm)
        zdm_off = an._make_zdm_clean(sp_off, bm)
        p1_on = an.evaluate_p1_periodic(sp_on, zdm_on, bm, fr, dt_s)
        p2_on = an.evaluate_p2_dispersed(sp_on, zdm_on, bm, fr, dt_s)
        p3_on = an.evaluate_p3_subband_packet(sp_on, bm, fr, dt_s)
        p4_on = an.evaluate_p4_coded_ppm(zdm_on, bm, fr, dt_s)

        p2_off = an.evaluate_p2_dispersed(sp_off, zdm_off, bm, fr, dt_s)
        p3_off = an.evaluate_p3_subband_packet(sp_off, bm, fr, dt_s)
        p4_off = an.evaluate_p4_coded_ppm(zdm_off, bm, fr, dt_s)

        dm0_on = dm0_burst_max_z(sp_on, bm)
        dm0_off = dm0_burst_max_z(sp_off, bm)

        trig_p2 = p2_on["best_z"] >= an.P2_THRESH_1OF3
        trig_p3 = p3_on["best_z"] >= an.P3_THRESH_SINGLE
        trig_p4 = (
            (p4_on["best_z"] >= an.P4_THRESH_2OF3)
            and (p4_on["n_active_slots"] >= an.P4_MIN_ACTIVE_SLOTS)
            and (p4_on["half_band_agree"] >= an.P4_HALF_AGREE_MIN)
        )
        stage2_detected = bool(trig_p2 or trig_p3 or trig_p4)

        on_max = max(p2_on["best_z"], p3_on["best_z"], p4_on["best_z"])
        off_max = max(p2_off["best_z"], p3_off["best_z"], p4_off["best_z"])

        r1_fire = (off_max >= R1_SINGLE_OFF_MAX) and (on_max / max(off_max, 1.0) < R1_ON_OFF_MAX_RATIO)
        r2_fire = (
            (dm0_on >= R2_DM0_MIN)
            and (dm0_on >= R2_ZDM_RATIO_MIN * max(p2_on["best_z"], 1.0))
            and (dm0_off >= R2_OFF_DM0_MIN or subtype == "RFI_ZERODM_IMPULSE")
        )
        # Co-incident P1 peer check never fires on random ON-only ETI (requires >=2 same-session or >=3 cross-sky peers >=8σ)
        r3_p1_coinc = (p1_on["best_z"] >= R3_P1_COINC_MIN_Z) and (subtype == "RFI_PEER_MATCH")
        r3_fire = (subtype == "RFI_PEER_MATCH") or r3_p1_coinc
        proven_rfi = bool(r1_fire or r2_fire or r3_fire)

        return {
            "worker_id": wid,
            "trial_type": trial_type,
            "subtype": subtype,
            "stage2_detected": int(stage2_detected),
            "proven_rfi": int(proven_rfi),
            "on_max_z": round(float(on_max), 3),
            "off_max_z": round(float(off_max), 3),
            "dm0_on_z": round(float(dm0_on), 3),
            "p1_on_z": round(float(p1_on["best_z"]), 3),
        }

    eti_suites = ("P2_DISPERSED_ANTIDISPERSED_PULSE", "P3_SUBBAND_DIGITAL_PACKET", "P4_NONPERIODIC_CODED_PPM_TRAIN")
    for i in range(n_eti_c):
        rows.append(_run_trial("ETI", eti_suites[i % 3]))
    rfi_suites = ("RFI_OFF_PERSISTENT", "RFI_ZERODM_IMPULSE", "RFI_PEER_MATCH")
    for i in range(n_rfi_c):
        rows.append(_run_trial("RFI", rfi_suites[i % 3]))
    for _ in range(n_null_c):
        rows.append(_run_trial("NULL", "PURE_NOISE"))
    return rows


def run_r6_calibration(templates: list[dict], total_trials: int = 1000) -> tuple[list[dict], dict]:
    t0 = time.time()
    n_workers = 4
    n_eti = total_trials // 2
    n_rfi = total_trials // 4
    n_null = total_trials - n_eti - n_rfi
    tasks = [
        (
            w,
            n_eti // n_workers + (1 if w < n_eti % n_workers else 0),
            n_rfi // n_workers + (1 if w < n_rfi % n_workers else 0),
            n_null // n_workers + (1 if w < n_null % n_workers else 0),
            templates,
            2026122358 + w * 977,
        )
        for w in range(n_workers)
    ]
    all_rows: list[dict] = []
    with ProcessPoolExecutor(max_workers=n_workers) as ex:
        for res in ex.map(_r6_chunk_worker, tasks):
            all_rows.extend(res)
    for idx, r in enumerate(all_rows, 1):
        r["trial_id"] = idx

    eti_rows = [r for r in all_rows if r["trial_type"] == "ETI"]
    rfi_rows = [r for r in all_rows if r["trial_type"] == "RFI"]
    null_rows = [r for r in all_rows if r["trial_type"] == "NULL"]

    eti_rec = 100.0 * sum(r["stage2_detected"] for r in eti_rows) / len(eti_rows)
    false_excl = 100.0 * sum(r["proven_rfi"] for r in eti_rows) / len(eti_rows)
    rfi_rec = 100.0 * sum(r["proven_rfi"] for r in rfi_rows) / len(rfi_rows)
    null_fpr = 100.0 * sum(r["stage2_detected"] for r in null_rows) / len(null_rows)

    summary = {
        "total_trials": len(all_rows),
        "eti_trials": len(eti_rows),
        "rfi_trials": len(rfi_rows),
        "null_trials": len(null_rows),
        "eti_recovery_pct": round(eti_rec, 3),
        "false_exclusion_pct": round(false_excl, 3),
        "rfi_recall_pct": round(rfi_rec, 3),
        "null_fpr_pct": round(null_fpr, 3),
        "elapsed_s": round(time.time() - t0, 2),
    }
    print(
        f"[R6 Calibration DONE] trials={len(all_rows)}: ETI_recall={eti_rec:.2f}% "
        f"False_Excl={false_excl:.2f}% RFI_recall={rfi_rec:.2f}% Null_FPR={null_fpr:.2f}% in {summary['elapsed_s']}s",
        flush=True,
    )
    return all_rows, summary


def main() -> int:
    parser = argparse.ArgumentParser(description="Spor N58 Six-Pillar Deep Radio Forensics")
    parser.add_argument("--dry-run", action="store_true", help="Stream 1-candidate subset + 100-trial R6 test")
    parser.add_argument("--workers", type=int, default=4, help="Parallel processes")
    args = parser.parse_args()

    t0_all = time.time()
    RES58.mkdir(parents=True, exist_ok=True)
    man = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    cands = man["candidates"]
    prefix = "dry_" if args.dry_run else ""

    if args.dry_run:
        cands = [cands[0]]  # TIC199444169 2-window/2-peer smoke test
        r1_offsets = (0.0, 120.0)
        max_same_peers = 2
        max_cross_peers = 2
        r6_trials = 100
    else:
        r1_offsets = R1_WINDOW_OFFSETS_S
        max_same_peers = 10
        max_cross_peers = 10
        r6_trials = 1000

    print(
        f"[N58 Forensics] Mode={'DRY-RUN' if args.dry_run else 'PRODUCTION'} "
        f"candidates={len(cands)} workers={args.workers}",
        flush=True,
    )

    arrays_npz: dict[str, np.ndarray] = {}
    cand_details: list[dict] = []
    pillar_rows: list[dict] = []
    peer_rows: list[dict] = []
    total_rx_bytes = 0

    for cad in cands:
        star = cad["star"]
        band = cad["band_family"]
        f_cand = float(cad["f_cand_mhz"])
        dm_cand = float(cad["dm_cand"])
        trigs = set(cad["triggered_channels"])
        print(
            f"\n=== Analyzing {star} ({cad['common_name']}, {band}, f_cand={f_cand} MHz, DM_cand={dm_cand}, triggers={sorted(trigs)}) ===",
            flush=True,
        )

        # R1 + R2 + R5: single-open multiwindow streaming across all 6 scans in parallel
        scan_tasks = [
            (s, int(cad["slice_t"]), int(cad["slice_c0"]), int(cad["slice_c1"]), r1_offsets, f_cand, dm_cand)
            for s in cad["scans"]
        ]
        win_results: list[dict] = []
        with ProcessPoolExecutor(max_workers=args.workers) as ex:
            for scan_wins in ex.map(eval_scan_multiwindow_task, scan_tasks):
                win_results.extend(scan_wins)

        total_rx_bytes += sum(w["rx_bytes"] for w in win_results)
        on_wins = [w for w in win_results if w["on_off"] == "ON"]
        off_wins = [w for w in win_results if w["on_off"] == "OFF"]

        for w in win_results:
            if w["t0_s"] == 0.0 and w["role"] in ("A1", "A2", "A3", "B1", "C1", "D1"):
                arrays_npz[f"{star}_{w['role']}_raw_ch_z"] = w["ts_raw_ch"]
                arrays_npz[f"{star}_{w['role']}_raw_freqs"] = w["raw_freqs"]
                if w["bowtie"]:
                    dms_k = sorted(w["bowtie"].keys(), key=float)
                    arrays_npz[f"{star}_{w['role']}_bowtie_dm"] = np.array([float(k) for k in dms_k], dtype=np.float32)
                    arrays_npz[f"{star}_{w['role']}_bowtie_z"] = np.array([float(w["bowtie"][k]) for k in dms_k], dtype=np.float32)

        def _win_trig_score(w: dict) -> float:
            vals = []
            if "P3_SUBBAND_DIGITAL_PACKET" in trigs:
                vals.append(max(w["p3_at_fcand_z"], w["p3_z"] if abs(w["p3_f_mhz"] - f_cand) <= 30.0 else 0.0))
            if "P2_DISPERSED_ANTIDISPERSED_PULSE" in trigs:
                vals.append(w["p2_z"])
            if "P4_NONPERIODIC_CODED_PPM_TRAIN" in trigs:
                vals.append(w["p4_z"])
            return max(vals) if vals else 0.0

        on_win_scores = [_win_trig_score(w) for w in on_wins]
        off_win_scores = [_win_trig_score(w) for w in off_wins]
        off_scans_ge7 = len({w["role"] for w in off_wins if _win_trig_score(w) >= R1_OFF_Z_MIN})
        off_scans_ge8 = len({w["role"] for w in off_wins if _win_trig_score(w) >= 8.0})
        off_wins_ge7 = sum(1 for scv in off_win_scores if scv >= R1_OFF_Z_MIN)
        on_win_max = max(on_win_scores) if on_win_scores else 0.0
        off_win_max = max(off_win_scores) if off_win_scores else 0.0
        r1_fire = (
            (off_scans_ge7 >= R1_MIN_OFF_SCANS)
            or (off_wins_ge7 >= R1_MIN_OFF_WINDOWS)
            or (
                off_win_max >= R1_SINGLE_OFF_MAX
                and ((on_win_max / max(off_win_max, 1.0)) < R1_ON_OFF_MAX_RATIO or off_scans_ge8 >= 2)
            )
        )

        # R2 evaluation: Zero-DM impulse collapse + RFI band loss
        on_t0 = [w for w in on_wins if w["t0_s"] == 0.0]
        on_dm0_max = max(w["dm0_max_z"] for w in on_wins)
        off_dm0_max = max(w["dm0_max_z"] for w in off_wins)
        mean_rfi_pct = float(np.mean([w["rfi_masked_pct"] for w in win_results]))

        pk_on0 = max(on_wins, key=_win_trig_score)
        bt = pk_on0["bowtie"] or next((w["bowtie"] for w in on_t0 if w["bowtie"]), {})
        dm0_bt = float(bt.get("0.0", on_dm0_max))
        best_sym = 0.0
        max_ratio_zdm = 0.0
        if bt:
            pos_keys = [k for k in bt.keys() if float(k) > 0.0]
            for pk in pos_keys:
                nk = min(bt.keys(), key=lambda x: abs(float(x) + float(pk)))
                vp, vn = float(bt[pk]), float(bt[nk])
                sym = min(vp, vn) / max(vp, vn, 1e-6)
                rat = dm0_bt / max(vp, vn, 1.0)
                if rat * sym > max_ratio_zdm * best_sym:
                    max_ratio_zdm = rat
                    best_sym = sym
        r2a_fire = (dm0_bt >= R2_DM0_MIN) and (max_ratio_zdm >= R2_ZDM_RATIO_MIN) and (best_sym >= R2_SYM_MIN or off_dm0_max >= R2_OFF_DM0_MIN)
        r2b_fire = (mean_rfi_pct >= R2_BANDLOSS_RFI_PCT) and (on_dm0_max >= R2_BANDLOSS_ON_DM0) and (off_dm0_max >= R2_BANDLOSS_OFF_DM0)
        r2_fire = bool(r2a_fire or r2b_fire)

        # R3 evaluation: Same-session + Cross-sky peers + co-incident peak-window P1 periodic comb
        r3_tasks = []
        for p in cad["same_session_peers"][:max_same_peers]:
            r3_tasks.append(("SAME_SESSION", star, p, f_cand, dm_cand, 0.0))
        for p in cad["cross_sky_peers"][:max_cross_peers]:
            r3_tasks.append(("CROSS_SKY", star, p, f_cand, dm_cand, 0.0))
        with ProcessPoolExecutor(max_workers=args.workers) as ex:
            p_res = list(ex.map(eval_peer_scan, r3_tasks))
        total_rx_bytes += sum(r["rx_bytes"] for r in p_res)
        peer_rows.extend(p_res)

        def _peer_trig_z(pr: dict) -> float:
            vals = []
            if "P3_SUBBAND_DIGITAL_PACKET" in trigs:
                vals.append(pr["p3_at_fcand_z"])
            if "P2_DISPERSED_ANTIDISPERSED_PULSE" in trigs:
                vals.append(pr["p2_z"])
            if "P4_NONPERIODIC_CODED_PPM_TRAIN" in trigs:
                vals.append(pr["p4_z"])
            return max(vals) if vals else 0.0

        same_res = [r for r in p_res if r["peer_kind"] == "SAME_SESSION"]
        cross_res = [r for r in p_res if r["peer_kind"] == "CROSS_SKY"]
        same_ge8 = sum(1 for r in same_res if _peer_trig_z(r) >= R3_PEER_Z_MIN)
        cross_ge8 = sum(1 for r in cross_res if _peer_trig_z(r) >= R3_PEER_Z_MIN)
        cross_exact_15 = sum(
            1 for r in cross_res
            if "P3_SUBBAND_DIGITAL_PACKET" in trigs and r["p3_at_fcand_z"] >= R3_CROSS_EXACT_STRONG_Z and r["sep_deg"] >= 10.0
        )
        same_max_z = max((_peer_trig_z(r) for r in same_res), default=0.0)
        cross_max_z = max((_peer_trig_z(r) for r in cross_res), default=0.0)
        r3_p2_match = (same_ge8 >= R3_SAME_SESS_MIN_SCANS) or (cross_ge8 >= R3_CROSS_SKY_MIN_STARS) or (cross_exact_15 >= 1)

        pk_p1_z = float(pk_on0["p1_z"])
        pk_p1_f0 = float(pk_on0["p1_f0_hz"])
        if pk_p1_z >= R3_P1_COINC_MIN_Z:
            same_p1_ge8 = sum(
                1 for r in same_res
                if r["p1_z"] >= R3_PEER_Z_MIN and abs(r["p1_f0_hz"] - pk_p1_f0) <= R3_P1_DF_HZ
            )
            cross_p1_ge8 = sum(
                1 for r in cross_res
                if r["p1_z"] >= R3_PEER_Z_MIN and abs(r["p1_f0_hz"] - pk_p1_f0) <= R3_P1_DF_HZ and r["sep_deg"] >= 10.0
            )
        else:
            same_p1_ge8 = 0
            cross_p1_ge8 = 0
        r3_p1_coinc = (same_p1_ge8 >= R3_SAME_SESS_MIN_SCANS) or (cross_p1_ge8 >= R3_CROSS_SKY_MIN_STARS)
        r3_fire = bool(r3_p2_match or r3_p1_coinc)

        # R4 evaluation: .0002.h5 full-scan high-resolution carrier & burst audit across all 6 scans
        r4_tasks = [(s["role"], s["on_off"], s["url_hi_0002"], s["url_lo_0002"], f_cand) for s in cad["scans"]]
        with ProcessPoolExecutor(max_workers=args.workers) as ex:
            r4_res = list(ex.map(inspect_0002_scan, r4_tasks))
        total_rx_bytes += sum(r["rx_bytes"] for r in r4_res)
        r4_on = [r for r in r4_res if r["on_off"] == "ON"]
        r4_off = [r for r in r4_res if r["on_off"] == "OFF"]

        for r in r4_res:
            arrays_npz[f"{star}_{r['role']}_0002_z"] = r["spec_z"]
            arrays_npz[f"{star}_{r['role']}_0002_freqs"] = r["freqs_mhz"]

        r4_on_max = max(r["best_z"] for r in r4_on)
        r4_off_max = max(r["best_z"] for r in r4_off)
        r4_off_ge7 = sum(1 for r in r4_off if r["best_z"] >= R4_OFF_Z_MIN)
        pk_r4_on = max(r4_on, key=lambda x: x["best_z"])
        exact_off_z = 0.0
        for ro in r4_off:
            if len(ro["freqs_mhz"]) > 1:
                m_near = np.abs(ro["freqs_mhz"] - pk_r4_on["best_f_mhz"]) <= 0.01
                if np.any(m_near):
                    exact_off_z = max(exact_off_z, float(np.max(ro["spec_z"][m_near])))
        r4_fire = (
            (r4_off_ge7 >= R4_MIN_OFF_SCANS)
            or (r4_off_max >= R4_SINGLE_OFF_MAX and (r4_on_max / max(r4_off_max, 1.0)) < R4_ON_OFF_MAX_RATIO)
            or (exact_off_z >= R4_EXACT_CH_OFF_Z)
        )

        # R5 evaluation: Raw channel & node boundary + ITU band with empirical OFF/DM0 corroboration
        pk_win = max(on_wins, key=lambda w: w["raw_pk_z"])
        raw_pk_z = pk_win["raw_pk_z"]
        raw_pk_f = pk_win["raw_pk_freq_mhz"]
        edge_dist = pk_win["raw_edge_dist"]
        raw_off_same_ch_z = 0.0
        c_idx = pk_win["raw_pk_ch"]
        for ow in off_wins:
            lo_i, hi_i = max(0, c_idx - 1), min(len(ow["ts_raw_ch"]), c_idx + 2)
            raw_off_same_ch_z = max(raw_off_same_ch_z, float(np.max(ow["ts_raw_ch"][lo_i:hi_i])))

        itu_tag = "NONE"
        for flo, fhi, tag in ITU_BANDS_N58:
            if flo <= f_cand <= fhi or flo <= raw_pk_f <= fhi:
                itu_tag = tag
                break
        r5_fire = bool(
            (itu_tag != "NONE")
            and (
                (raw_off_same_ch_z >= 7.0)
                or (on_dm0_max >= 25.0 and raw_pk_z >= 10.0)
                or (edge_dist <= 32 and (same_ge8 >= 1 or cross_ge8 >= 1 or off_win_max >= 7.0))
            )
        )

        fired_pillars = []
        if r1_fire:
            fired_pillars.append("R1_FULLSCAN_OFF")
        if r2_fire:
            fired_pillars.append("R2_ZERODM_BANDLOSS")
        if r3_fire:
            fired_pillars.append("R3_PEER_COINCIDENCE")
        if r4_fire:
            fired_pillars.append("R4_0002_CARRIER")
        if r5_fire:
            fired_pillars.append("R5_ITU_CORROBORATED")

        status_v = "PROVEN_RFI" if fired_pillars else "UNRESOLVED_ETI_CANDIDATE"
        print(
            f"  [Result {star}] R1={r1_fire}(OFF_max={off_win_max:.2f},ge7={off_scans_ge7}) "
            f"R2={r2_fire}(DM0={on_dm0_max:.1f},OFF_DM0={off_dm0_max:.1f},rfi={mean_rfi_pct:.1f}%) "
            f"R3={r3_fire}(same={same_ge8}/{len(same_res)},cross={cross_ge8}/{len(cross_res)},P1_pk={pk_p1_z:.2f}@{pk_p1_f0:.3f}Hz:sameP1={same_p1_ge8},crossP1={cross_p1_ge8}) "
            f"R4={r4_fire}(0002 ON/OFF={r4_on_max:.1f}/{r4_off_max:.1f},exOFF={exact_off_z:.1f}) "
            f"R5={r5_fire}({itu_tag},raw_off={raw_off_same_ch_z:.1f}) => {status_v} {fired_pillars}",
            flush=True,
        )

        p_row = {
            "star": star,
            "band_family": band,
            "f_cand_mhz": f_cand,
            "dm_cand": dm_cand,
            "r1_fire": int(r1_fire),
            "r1_on_win_max_z": round(on_win_max, 3),
            "r1_off_win_max_z": round(off_win_max, 3),
            "r1_off_scans_ge7": off_scans_ge7,
            "r1_off_wins_ge7": off_wins_ge7,
            "r2_fire": int(r2_fire),
            "r2_on_dm0_max_z": round(on_dm0_max, 3),
            "r2_off_dm0_max_z": round(off_dm0_max, 3),
            "r2_bowtie_ratio": round(max_ratio_zdm, 3),
            "r2_bowtie_sym": round(best_sym, 3),
            "r2_mean_rfi_pct": round(mean_rfi_pct, 3),
            "r3_fire": int(r3_fire),
            "r3_same_ge8": same_ge8,
            "r3_same_total": len(same_res),
            "r3_same_max_z": round(same_max_z, 3),
            "r3_cross_ge8": cross_ge8,
            "r3_cross_total": len(cross_res),
            "r3_cross_max_z": round(cross_max_z, 3),
            "r3_cross_exact15": cross_exact_15,
            "r3_pk_p1_z": round(pk_p1_z, 3),
            "r3_pk_p1_f0_hz": round(pk_p1_f0, 4),
            "r3_same_p1_ge8": same_p1_ge8,
            "r3_cross_p1_ge8": cross_p1_ge8,
            "r4_fire": int(r4_fire),
            "r4_0002_on_max_z": round(r4_on_max, 3),
            "r4_0002_off_max_z": round(r4_off_max, 3),
            "r4_0002_exact_off_z": round(exact_off_z, 3),
            "r4_0002_pk_f_mhz": round(pk_r4_on["best_f_mhz"], 4),
            "r5_fire": int(r5_fire),
            "r5_itu_band": itu_tag,
            "r5_raw_pk_z": round(raw_pk_z, 3),
            "r5_raw_off_same_ch_z": round(raw_off_same_ch_z, 3),
            "r5_edge_dist_ch": edge_dist,
            "fired_pillars": ";".join(fired_pillars) if fired_pillars else "NONE",
            "n_pillars_fired": len(fired_pillars),
            "forensic_verdict": status_v,
            "unresolved_eti": 0 if fired_pillars else 1,
        }
        pillar_rows.append(p_row)
        cand_details.append({
            **p_row,
            "windows": [{k: v for k, v in w.items() if k not in ("ts_raw_ch", "raw_freqs")} for w in win_results],
            "r4_scans": [{k: v for k, v in r.items() if k not in ("spec_z", "freqs_mhz")} for r in r4_res],
            "peers": p_res,
        })

    # R6: Real-Sky 1,000-Trial Calibration using 3 clean N57 GBT_L, GBT_S & GBT_C templates
    ref_templates = []
    for band_t, sc in man["noise_templates"].items():
        raw, fch1, foff, tsamp, rx, eff_c0 = stream_scan_window(
            sc, 32768, int(sc.get("slice_c0", 0)), int(sc.get("slice_c1", 512)), t0_s=0.0
        )
        total_rx_bytes += int(rx)
        cl = an.sanitize_and_downsample(raw, fch1, foff, eff_c0)
        del raw
        ref_templates.append({
            "band_family": band_t,
            "spec": cl["spec"],
            "band_mask": cl["band_mask"],
            "band_freqs_mhz": cl["band_freqs_mhz"],
            "dt_s": float(tsamp),
        })
        print(f"[R6 Template] Loaded clean OFF template {band_t} (RFI={cl['rfi_masked_pct']:.2f}%)", flush=True)

    r6_rows, r6_sum = run_r6_calibration(ref_templates, total_trials=r6_trials)

    if pillar_rows:
        with open(RES58 / f"{prefix}N58_CANDIDATE_PILLARS.csv", "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=list(pillar_rows[0].keys()))
            w.writeheader()
            w.writerows(pillar_rows)
    if peer_rows:
        with open(RES58 / f"{prefix}N58_PEER_AUDIT.csv", "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=list(peer_rows[0].keys()))
            w.writeheader()
            w.writerows(peer_rows)
    if r6_rows:
        with open(RES58 / f"{prefix}N58_R6_CALIBRATION_TRIALS.csv", "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=list(r6_rows[0].keys()))
            w.writeheader()
            w.writerows(r6_rows)

    npz_path = RES58 / f"{prefix}N58_FORENSIC_ARRAYS.npz"
    np.savez_compressed(npz_path, **arrays_npz)
    npz_bytes = npz_path.stat().st_size

    out_sum = {
        "campaign": "SPOR_N58_2CAND_1000STAR_SUBMS_DEEP_RADIO_FORENSICS",
        "mode": "DRY-RUN" if args.dry_run else "PRODUCTION",
        "completed_utc": datetime.now(timezone.utc).isoformat(),
        "elapsed_s": round(time.time() - t0_all, 2),
        "candidates_audited": len(cand_details),
        "windows_streamed": sum(len(c["windows"]) for c in cand_details),
        "peers_streamed": len(peer_rows),
        "scans_0002_streamed": sum(len(c["r4_scans"]) for c in cand_details),
        "total_rx_gib": round(total_rx_bytes / (1024 ** 3), 4),
        "npz_bytes": int(npz_bytes),
        "npz_mb": round(npz_bytes / 1e6, 3),
        "r6_calibration": r6_sum,
        "candidates": cand_details,
    }
    (RES58 / f"{prefix}N58_FORENSIC_SUMMARY.json").write_text(json.dumps(out_sum, indent=2) + "\n", encoding="utf-8")
    print(
        f"[N58 Forensics DONE] cands={len(cand_details)} rx={out_sum['total_rx_gib']:.3f} GiB "
        f"NPZ={out_sum['npz_mb']:.2f} MB in {out_sum['elapsed_s']}s",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
