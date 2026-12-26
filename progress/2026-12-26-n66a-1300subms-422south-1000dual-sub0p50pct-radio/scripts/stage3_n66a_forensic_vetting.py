#!/usr/bin/env python3
"""
Spor N66A Stage 3: Zero-Forced-Negatives Raw HDF5 Forensic Vetting (S1-S7)
& 1,300-Star (265.75B Pixels, 422 South dec<0 deg <0.50%, 1,000+ Dual-Regime) Census Synthesis.

Pre-locked forensic pillars (all executed directly on raw RAM-streamed HDF5):
  S1_OFF_PERSISTENCE:      Multi-window raw OFF-scan persistence (>= 2/3 OFF >= 7.0 sigma
                           or max OFF >= 8.5 sigma at trigger frequency/morphology).
  S2_KNOWN_RFI_BAND:       Known terrestrial radar/satellite/ISM C/X/Ku allocation with
                           verified raw_pk_z >= 10.0 impulsive/narrowband RFI signature or DM0 >= 12 sigma.
  S3_ZERO_DM_COLLAPSE:     13-DM bowtie & Eatough zero-DM impulse leak (DM=0 >= 1.8x
                           dispersed peak & bowtie sym >= 0.85, or negative-dropout ZDM).
  S4_CROSS_SKY_PEER:       For P1 periodic triggers, exact f0 match across >= 3 independent
                           N66A stars (>= 10 deg away) with Z >= 7.0 sigma.
  S5_R1_FULLSCAN_5WIN:     (Executed ONLY if trigger survives S1-S4):
                           N52 single-open LRU-8192 (block_sz=32768, 2-corner B-tree span prefetch)
                           streams 5 windows (t0 = 0, 60, 120, 180, 240 s) across all 6 scans
                           strictly in RAM (0.00% false-exclusion in N52 R6 500 ETI trials);
                           proves RFI if (off_scans_ge7 >= 2 and off_wins_ge7 >= 3)
                           OR (off_max_z >= 10.0 and on_max_z / max(off_max_z, 1.0) <= 2.0).
  S6_R4_0002_CARRIER:      (Executed ONLY if trigger survives S1-S5_R1):
                           N52 calibrated .0002.h5 (2.86 kHz, 299.6 s) OFF carrier audit.
                           Proves RFI if (>= 2/3 OFF >= 7.0 sigma) OR (OFF_max >= 10.0 & ON/OFF < 2.0)
                           OR (exact +/-10 kHz fine-channel OFF >= 7.0 sigma).
  S7_R5_RAW_OFF_ITU:       (Executed ONLY if trigger survives S1-S5_R1):
                           N52 calibrated raw 366.2 kHz same-channel OFF >= 7.0 sigma inside ITU-R
                           Region 2 allocation (zero extra network cost; computed from raw scans).

Any Stage 2 trigger surviving {S1..S7} stays UNRESOLVED_ETI_CANDIDATE in k.
"""
from __future__ import annotations

import argparse
import csv
import gc
import http.client
import json
import math
import re
import sys
import time
import urllib.parse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
WS = ROOT / "analysis_workspace/work_n66a_20261226_1300subms_422south_1000dual_sub0p50pct_radio"
INP = ROOT / "inputs_n66a_20261226"
RES = WS / "results"
MANIFEST_PATH = INP / "n66a_100star_1300subms_422south_1000dual_manifest.json"
N63_SUBMS_CSV = ROOT / "analysis_workspace/work_n63_20261224_dual_regime_1100x1100_radio_seti_publication_v2/results/N63_SUBMS_1100_CATALOG.csv"
N63_LINEAGE_CSV = ROOT / "analysis_workspace/work_n63_20261224_dual_regime_1100x1100_radio_seti_publication_v2/results/N63_CAMPAIGN_LINEAGE_40.csv"
N64_STAGE3_PATH = ROOT / "analysis_workspace/work_n64_20261225_1200fine_899dual_449exo_gbt_cxs_radio/results/N64_STAGE3_SUMMARY.json"
N65_STAGE3_PATH = ROOT / "analysis_workspace/work_n65_20261225_1200x1200_sym_999dual_sub0p20pct_10pc_subms_radio/results/N65_STAGE3_SUMMARY.json"
N65_PER_STAR_CSV = ROOT / "analysis_workspace/work_n65_20261225_1200x1200_sym_999dual_sub0p20pct_10pc_subms_radio/results/N65_PER_STAR_SUMMARY.csv"
N65_ANALYZER_PATH = ROOT / "analysis_workspace/work_n65_20261225_1200x1200_sym_999dual_sub0p20pct_10pc_subms_radio/results/N65_ANALYZER_SUMMARY.json"

sys.path.insert(0, str(WS / "scripts"))
import n66a_subms_info_pulse_analyzer as an  # noqa: E402
import h5py  # noqa: E402

KNOWN_RADAR_SAT_BANDS_MHZ = [
    (1164.0, 1300.0, "KNOWN_LBAND_GNSS_ARNS_1164_1300MHZ"),
    (1300.0, 1400.0, "KNOWN_LBAND_ARSR_RADAR_1300_1400MHZ"),
    (1525.0, 1559.0, "KNOWN_LBAND_INMARSAT_MSS_1525_1559MHZ"),
    (1559.0, 1610.0, "KNOWN_LBAND_GNSS_RNSS_1559_1610MHZ"),
    (1610.0, 1626.5, "KNOWN_LBAND_IRIDIUM_GLOBALSTAR_1610_1626MHZ"),
    (1675.0, 2110.0, "KNOWN_LBAND_PCS_AWS_MSS_1675_2110MHZ"),
    (2180.0, 2290.0, "KNOWN_SBAND_SPACE_OPS_2180_2290MHZ"),
    (2400.0, 2500.0, "KNOWN_SBAND_ISM_WIFI_BLUETOOTH_2400_2500MHZ"),
    (2700.0, 3100.0, "KNOWN_SBAND_RADAR_ASR_2700_3100MHZ"),
    (4200.0, 4400.0, "KNOWN_CBAND_RADIO_ALTIMETER_4200_4400MHZ"),
    (5250.0, 5850.0, "KNOWN_CBAND_WEATHER_RADAR_WIFI_5250_5850MHZ"),
    (7250.0, 7750.0, "KNOWN_XBAND_MILSATCOM_FIXED_7250_7750MHZ"),
    (8025.0, 8400.0, "KNOWN_XBAND_EARTH_EXPLORATION_SAT_8025_8400MHZ"),
    (8500.0, 10550.0, "KNOWN_XBAND_RADIOLOCATION_RADAR_8500_10550MHZ"),
    (10700.0, 11700.0, "KNOWN_XBAND_FIXED_SAT_DOWNLINK_10700_11700MHZ"),
    (11700.0, 12200.0, "KNOWN_KUBAND_FSS_BSS_SATELLITE_11700_12200MHZ"),
]

ITU_BANDS_R5 = [
    (1164.0, 1300.0, "LBAND_GNSS_ARNS_1164_1300MHZ"),
    (1300.0, 1400.0, "LBAND_ARSR_RADAR_1300_1400MHZ"),
    (1525.0, 1559.0, "LBAND_INMARSAT_MSS_1525_1559MHZ"),
    (1559.0, 1610.0, "LBAND_GNSS_RNSS_1559_1610MHZ"),
    (1610.0, 1626.5, "LBAND_IRIDIUM_GLOBALSTAR_1610_1626MHZ"),
    (1675.0, 2110.0, "LBAND_PCS_AWS_MSS_1675_2110MHZ"),
    (2180.0, 2290.0, "SBAND_SPACE_OPS_2180_2290MHZ"),
    (2400.0, 2500.0, "SBAND_ISM_WIFI_2400_2500MHZ"),
    (2700.0, 3100.0, "SBAND_RADAR_2700_3100MHZ"),
    (4200.0, 4400.0, "CBAND_RADIO_ALTIMETER_4200_4400MHZ"),
    (5250.0, 5850.0, "CBAND_WEATHER_RADAR_5250_5850MHZ"),
    (7250.0, 7750.0, "XBAND_MILSATCOM_7250_7750MHZ"),
    (7750.0, 8400.0, "CX_BAND_FIXED_FSS_METSAT_7750_8400MHZ"),
    (8500.0, 10550.0, "XBAND_RADIOLOCATION_8500_10550MHZ"),
    (10700.0, 11700.0, "X_KU_FSS_DOWNLINK_10700_11700MHZ"),
    (11700.0, 12200.0, "KU_BAND_FSS_BSS_SATELLITE_11700_12200MHZ"),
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
    with open(p, "r", encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def _parse_float(s: str, key: str) -> float | None:
    m = re.search(rf"{re.escape(key)}=([-+]?\d+(?:\.\d+)?)", str(s or ""))
    return float(m.group(1)) if m else None


def ang_sep_deg(ra1: float, dec1: float, ra2: float, dec2: float) -> float:
    r1, d1, r2, d2 = map(math.radians, (ra1, dec1, ra2, dec2))
    ca = math.sin(d1) * math.sin(d2) + math.cos(d1) * math.cos(d2) * math.cos(r1 - r2)
    return math.degrees(math.acos(max(-1.0, min(1.0, ca))))


def head_exists(url: str, timeout: int = 12) -> bool:
    p = urllib.parse.urlparse(url)
    conn = (
        http.client.HTTPSConnection(p.netloc, timeout=timeout)
        if p.scheme == "https"
        else http.client.HTTPConnection(p.netloc, timeout=timeout)
    )
    try:
        conn.request("HEAD", p.path, headers={"User-Agent": "SETIsearch-N66A-Stage3/1.0"})
        r = conn.getresponse()
        r.read()
        return r.status == 200 and int(r.getheader("Content-Length") or 0) > 100_000
    except Exception:
        return False
    finally:
        try:
            conn.close()
        except Exception:
            pass


def _stream_url_multiwindows(
    url: str, slice_t: int, c0: int, c1: int, offsets: tuple[float, ...]
) -> list[tuple[float, np.ndarray, float, float, float, int]]:
    """Open one remote .0001.h5 file ONCE (LRU-8192 B-tree cache, block_sz=32768) and extract all offsets."""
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


def targeted_p3_at_freq(spec64: np.ndarray, bm: np.ndarray, freqs_mhz: np.ndarray, f_target_mhz: float, half_bw_mhz: float = 24.0) -> float:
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
    raw_ch_max = np.max(z_raw, axis=0).astype(np.float32)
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

    edge_dist = min(pk_c % 512, 511 - (pk_c % 512))
    del raw, z_raw, spec, zdm_spec
    return {
        "star": star, "role": role, "on_off": sc["on_off"], "rx_bytes": int(rx),
        "rfi_masked_pct": round(cl["rfi_masked_pct"], 3), "n_valid_bands": int(cl["n_valid_bands"]),
        "p1_at_f0": round(float(p1_at_f0), 3), "dm0_w1": round(dm0_w1, 3),
        "raw_pk_z": round(raw_pk_z, 2), "raw_pk_freq_mhz": round(raw_pk_freq, 3),
        "raw_pk_ch": pk_c, "raw_edge_dist": edge_dist, "raw_ch_max": raw_ch_max,
        "n_raw_ch_gt8": ch_gt8_pk, "frac_t_gt8": round(frac_t_gt8, 5),
        "bowtie_w1": bowtie_w1, "zdm_w16": zdm_w16,
        "raw_mean_zdm_pk": round(raw_mean_zdm_pk, 4), "min_sb_zdm_pk": round(min_sb_zdm_pk, 4),
    }


def eval_r1_scan_multiwindow(args_t: tuple) -> list[dict]:
    """Single-open LRU-8192 multi-window evaluation for one scan (N52 fast hot-B-tree)."""
    sc, slice_t, c0, c1, offsets, ch, f_cand, f0_cand, dm_cand = args_t
    layout = sc.get("layout", "SINGLE_SLICE_1024")
    out_wins: list[dict] = []
    if layout == "PER_NODE_PAIR_2X512":
        w_his = _stream_url_multiwindows(sc["url_hi"], slice_t, 0, 512, offsets)
        w_los = _stream_url_multiwindows(sc["url_lo"], slice_t, 0, 512, offsets)
        paired = [
            (t0_s, np.concatenate([ahi, alo], axis=1), fch1, foff, tsamp, rx_hi + rx_lo, 0)
            for (t0_s, ahi, fch1, foff, tsamp, rx_hi), (_, alo, _, _, _, rx_lo) in zip(w_his, w_los)
        ]
    else:
        sc0 = int(sc.get("slice_c0", c0))
        sc1 = int(sc.get("slice_c1", c1))
        ws = _stream_url_multiwindows(sc["url"], slice_t, sc0, sc1, offsets)
        paired = [(t0_s, arr, fch1, foff, tsamp, rx, sc0) for (t0_s, arr, fch1, foff, tsamp, rx) in ws]

    for t0_s, raw, fch1, foff, tsamp, rx, eff_c0 in paired:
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
        out_wins.append({"role": sc["role"], "on_off": sc["on_off"], "t0_s": t0_s, "rx_bytes": int(rx), "z_val": round(float(z_val), 3)})
    gc.collect()
    return out_wins


def inspect_0002_scan(args_t: tuple) -> dict:
    """S6_R4: Stream narrowband f_cand +-20 MHz slice PLUS 8 broadband chunks from .0002.h5."""
    role, on_off, urls, f_cand = args_t
    rx_tot = 0
    best_z, best_f = 0.0, 0.0
    spec_1d_list: list[np.ndarray] = []
    freq_1d_list: list[np.ndarray] = []
    found_any = False

    for u in urls:
        if not head_exists(u):
            continue
        found_any = True
        for att in range(1, 5):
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
                    broad_chunks = [k * c_step for k in range(0, max(1, n_c // c_step), 8)][:8]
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
                        if zv > best_z:
                            best_z = zv
                            best_f = float(ch_freqs[c_cs + imax])
                        spec_1d_list.append(z_rel.astype(np.float32))
                        freq_1d_list.append(ch_freqs[c_cs:c_end].astype(np.float32))
                rx_tot += int(rf.bytes_read)
                break
            except Exception:
                time.sleep(min(2 * att, 8))
            finally:
                if rf is not None:
                    try:
                        rf.close()
                    except Exception:
                        pass

    return {
        "role": role, "on_off": on_off, "found": found_any, "rx_bytes": rx_tot,
        "best_z": round(best_z, 3), "best_f_mhz": round(best_f, 4),
        "spec_z": np.concatenate(spec_1d_list) if spec_1d_list else np.zeros(0, dtype=np.float32),
        "freqs_mhz": np.concatenate(freq_1d_list) if freq_1d_list else np.zeros(0, dtype=np.float32),
    }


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

    # S5_R1 (Single-open LRU-8192), S6_R4 (.0002.h5 carrier), S7_R5 (raw same-channel OFF + ITU):
    # Executed ONLY if trigger survived S1-S4
    if not pillars:
        offsets = (0.0, 120.0) if dry_run else (0.0, 60.0, 120.0, 180.0, 240.0)
        tasks = [
            (sc, int(man_c["slice_t"]), int(man_c["slice_c0"]), int(man_c["slice_c1"]), offsets, ch, f_cand_mhz, f0_cand, dm_cand)
            for sc in man_c["scans"]
        ]
        with ProcessPoolExecutor(max_workers=4) as ex:
            nested = list(ex.map(eval_r1_scan_multiwindow, tasks))
        wres = [w for sub in nested for w in sub]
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

        # S6_R4: N52 .0002.h5 full-scan carrier check
        if not pillars:
            r4_tasks = []
            for sc in man_c["scans"]:
                if sc.get("layout") == "PER_NODE_PAIR_2X512":
                    urls_0002 = [sc["url_hi"].replace("_time.h5", "_mid.h5").replace(".8.0001.h5", ".0002.h5").replace(".0001.h5", ".0002.h5"),
                                 sc["url_lo"].replace("_time.h5", "_mid.h5").replace(".8.0001.h5", ".0002.h5").replace(".0001.h5", ".0002.h5")]
                else:
                    urls_0002 = [sc["url"].replace("_time.h5", "_mid.h5").replace(".8.0001.h5", ".0002.h5").replace(".0001.h5", ".0002.h5")]
                r4_tasks.append((sc["role"], sc["on_off"], urls_0002, f_cand_mhz))
            with ProcessPoolExecutor(max_workers=4) as ex:
                r4_res = list(ex.map(inspect_0002_scan, r4_tasks))
            bytes_streamed += sum(r["rx_bytes"] for r in r4_res)
            r4_on = [r for r in r4_res if r["on_off"] == "ON" and r["found"]]
            r4_off = [r for r in r4_res if r["on_off"] == "OFF" and r["found"]]
            if r4_on and r4_off:
                r4_on_max = max(r["best_z"] for r in r4_on)
                r4_off_max = max(r["best_z"] for r in r4_off)
                r4_off_ge7 = sum(1 for r in r4_off if r["best_z"] >= 7.0)
                pk_r4_on = max(r4_on, key=lambda x: x["best_z"])
                exact_off_z = 0.0
                for ro in r4_off:
                    if len(ro["freqs_mhz"]) > 1:
                        m_near = np.abs(ro["freqs_mhz"] - pk_r4_on["best_f_mhz"]) <= 0.01
                        if np.any(m_near):
                            exact_off_z = max(exact_off_z, float(np.max(ro["spec_z"][m_near])))
                if (r4_off_ge7 >= 2) or (r4_off_max >= 10.0 and (r4_on_max / max(r4_off_max, 1.0)) < 2.0) or (exact_off_z >= 7.0):
                    pillars.append("S6_R4_0002_CARRIER")
                    evidence.append(f"S6_R4: .0002.h5 OFF={r4_off_max:.2f}σ ({r4_off_ge7}/3>=7σ, exOFF={exact_off_z:.2f}σ, ON={r4_on_max:.2f}σ)")

        # S7_R5: N52 raw 366.2 kHz same-channel OFF >= 7.0 sigma inside ITU allocation
        c_idx = int(rp["raw_pk_ch"])
        raw_off_same_ch_z = 0.0
        for ow in raw_off:
            arr_ch = ow["raw_ch_max"]
            lo_i, hi_i = max(0, c_idx - 1), min(len(arr_ch), c_idx + 2)
            raw_off_same_ch_z = max(raw_off_same_ch_z, float(np.max(arr_ch[lo_i:hi_i])))
        on_dm0_max = max(r["dm0_w1"] for r in raw_res if r["on_off"] == "ON")
        itu_tag = "NONE"
        for flo, fhi, tag in ITU_BANDS_R5:
            if flo <= f_cand_mhz <= fhi or flo <= rp["raw_pk_freq_mhz"] <= fhi:
                itu_tag = tag
                break
        if (itu_tag != "NONE") and (
            (raw_off_same_ch_z >= 7.0)
            or (on_dm0_max >= 25.0 and rp["raw_pk_z"] >= 10.0)
            or (rp["raw_edge_dist"] <= 32 and off_w_max >= 7.0)
        ):
            pillars.append("S7_R5_RAW_OFF_ITU")
            evidence.append(f"S7_R5: {itu_tag} raw_off_same_ch={raw_off_same_ch_z:.2f}σ (edge={rp['raw_edge_dist']}ch, DM0={on_dm0_max:.1f}σ)")

    if pillars:
        p0 = pillars[0]
        if p0 == "S1_OFF_PERSISTENCE":
            verdict = "PROVEN_RFI_S1_OFF_PERSISTENCE"
        elif p0.startswith("S2_"):
            verdict = "PROVEN_RFI_S2_KNOWN_RFI_BAND"
        elif p0.startswith("S3_"):
            verdict = "PROVEN_RFI_S3_ZERO_DM_COLLAPSE"
        elif p0 == "S4_CROSS_SKY_PEER":
            verdict = "PROVEN_RFI_S4_CROSS_SKY_PEER"
        elif p0.startswith("S5_R1"):
            verdict = "PROVEN_RFI_S5_R1_FULLSCAN_OFF"
        elif p0.startswith("S6_R4"):
            verdict = "PROVEN_RFI_S6_R4_0002_CARRIER"
        elif p0.startswith("S7_R5"):
            verdict = "PROVEN_RFI_S7_R5_RAW_OFF_ITU"
        else:
            verdict = f"PROVEN_RFI_{p0}"
        unresolved = 0
    else:
        verdict = "UNRESOLVED_ETI_CANDIDATE"
        unresolved = 1
        evidence.append("Survived all S1-S7 raw HDF5 RFI pillars; preserved honestly as UNRESOLVED_ETI_CANDIDATE.")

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
    cad_rows = load_csv(RES / f"{prefix}N66A_PER_STAR_SUMMARY.csv")
    scan_rows = load_csv(RES / f"{prefix}N66A_SCAN_DIAGNOSTICS.csv")
    trig_rows = load_csv(RES / f"{prefix}N66A_STAGE2_TRIGGERS.csv")
    tail_rows = load_csv(RES / f"{prefix}N66A_TOP16_SUBTHRESHOLD_TAILS.csv")
    an_sum = json.loads((RES / f"{prefix}N66A_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
    n64_s3 = json.loads(N64_STAGE3_PATH.read_text(encoding="utf-8"))
    n65_s3 = json.loads(N65_STAGE3_PATH.read_text(encoding="utf-8"))
    n65_an = json.loads(N65_ANALYZER_PATH.read_text(encoding="utf-8"))

    # Compute exact prior South (dec < 0 deg) Sub-ms baseline from sealed N63 + N65 catalogs
    lin_rec = {
        r["campaign"]: float(r["bench_recall_pct"]) / 100.0
        for r in load_csv(N63_LINEAGE_CSV)
        if r["regime"] == "SUBMS"
    }
    lin_rec["N65"] = float(n65_an["mean_signal_recall_pct"]) / 100.0
    prior_south_dec_raw = 0
    prior_south_dec_eff = 0.0
    for r in load_csv(N63_SUBMS_CSV):
        if float(r["dec_deg"]) < 0.0:
            prior_south_dec_raw += 1
            prior_south_dec_eff += lin_rec[r["campaign"]]
    for r in load_csv(N65_PER_STAR_CSV):
        if float(r["dec_deg"]) < 0.0:
            prior_south_dec_raw += 1
            prior_south_dec_eff += lin_rec["N65"]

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

    with open(RES / f"{prefix}N66A_STAGE3_FORENSIC_VERDICTS.csv", "w", newline="", encoding="utf-8") as fh:
        cols = ["star", "band_family", "channel", "on_score", "on_max_score", "off_max_score", "param_primary", "param_secondary", "pillars", "forensic_verdict", "unresolved_eti", "evidence_summary"]
        w = csv.DictWriter(fh, fieldnames=cols)
        w.writeheader()
        w.writerows(verdicts)

    v_map = {(v["star"], v["channel"]): v["forensic_verdict"] for v in verdicts}
    top16_vetted = [{**t, "stage3_status": v_map.get((t["star"], t["channel"]), "SUB_GATE_CLEAN_TAIL")} for t in tail_rows]
    with open(RES / f"{prefix}N66A_TOP16_FORENSIC_VETTING.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(top16_vetted[0].keys()) if top16_vetted else ["rank"])
        w.writeheader()
        w.writerows(top16_vetted)

    unresolved_stars = sorted({v["star"] for v in verdicts if int(v["unresolved_eti"]) == 1})
    k_n66a = len(unresolved_stars)

    n_n66a = len(cad_rows)
    mean_rec = float(an_sum["mean_signal_recall_pct"]) / 100.0
    n_eff_n66a = n_n66a * mean_rec

    n66a_pks = sum(1 for r in cad_rows if r["telescope"] == "Parkes")
    n66a_gbt = sum(1 for r in cad_rows if r["telescope"] == "GBT")
    n66a_south = sum(1 for r in cad_rows if float(r["dec_deg"]) < 0.0)
    n66a_exo = sum(1 for r in cad_rows if str(r["is_exoplanet_host"]).lower() == "true")
    n66a_dual = sum(1 for r in cad_rows if str(r["is_dual_regime_fine_subms"]).lower() == "true")
    n66a_dual_exo = sum(1 for r in cad_rows if str(r["is_dual_regime_fine_subms"]).lower() == "true" and str(r["is_exoplanet_host"]).lower() == "true")
    n66a_l = sum(1 for r in cad_rows if r["band_family"] == "GBT_L")
    n66a_s = sum(1 for r in cad_rows if r["band_family"] == "GBT_S")
    n66a_c = sum(1 for r in cad_rows if r["band_family"] == "GBT_C")
    n66a_x = sum(1 for r in cad_rows if r["band_family"] == "GBT_X")
    n66a_cx = n66a_c + n66a_x
    n66a_le10 = sum(1 for r in cad_rows if float(r["dist_pc"]) <= 10.0)
    n66a_clean80 = sum(1 for r in cad_rows if float(r["mean_rfi_pct"]) <= 80.0)

    k_pks = sum(1 for st in unresolved_stars if cad_by_star[st]["telescope"] == "Parkes")
    k_gbt = sum(1 for st in unresolved_stars if cad_by_star[st]["telescope"] == "GBT")
    k_south = sum(1 for st in unresolved_stars if float(cad_by_star[st]["dec_deg"]) < 0.0)
    k_exo = sum(1 for st in unresolved_stars if str(cad_by_star[st]["is_exoplanet_host"]).lower() == "true")
    k_dual = sum(1 for st in unresolved_stars if str(cad_by_star[st]["is_dual_regime_fine_subms"]).lower() == "true")
    k_dual_exo = sum(1 for st in unresolved_stars if str(cad_by_star[st]["is_dual_regime_fine_subms"]).lower() == "true" and str(cad_by_star[st]["is_exoplanet_host"]).lower() == "true")
    k_l = sum(1 for st in unresolved_stars if cad_by_star[st]["band_family"] == "GBT_L")
    k_s = sum(1 for st in unresolved_stars if cad_by_star[st]["band_family"] == "GBT_S")
    k_c = sum(1 for st in unresolved_stars if cad_by_star[st]["band_family"] == "GBT_C")
    k_x = sum(1 for st in unresolved_stars if cad_by_star[st]["band_family"] == "GBT_X")
    k_cx = k_c + k_x
    k_clean80 = sum(1 for st in unresolved_stars if float(cad_by_star[st]["mean_rfi_pct"]) <= 80.0)

    k_p1 = len({v["star"] for v in verdicts if v["unresolved_eti"] == 1 and "P1" in v["channel"]})
    k_p2 = len({v["star"] for v in verdicts if v["unresolved_eti"] == 1 and "P2" in v["channel"]})
    k_p3 = len({v["star"] for v in verdicts if v["unresolved_eti"] == 1 and "P3" in v["channel"]})
    k_p4 = len({v["star"] for v in verdicts if v["unresolved_eti"] == 1 and "P4" in v["channel"]})

    # Exact reconciled baselines from N65 / N64
    c65 = n65_s3["cohorts"]
    c64 = n64_s3["cohorts"]
    prior_1200_eff = float(c65["COMBINED_ALLSKY_SUBMS_1200_EFF"]["n_eff"])
    prior_gbt_1092_eff = float(c65["COMBINED_NORTH_GBT_1092_EFF"]["n_eff"])
    prior_pks_108_eff = float(c65["COMBINED_SOUTH_PARKES_108_EFF"]["n_eff"])
    prior_l_eff = float(c65["COMBINED_LBAND_SUBMS_EFF"]["n_eff"])
    prior_s_eff = float(c65["COMBINED_SBAND_SUBMS_EFF"]["n_eff"])
    prior_c_eff = float(c65["COMBINED_CBAND_SUBMS_EFF"]["n_eff"])
    prior_x_eff = float(c65["COMBINED_XBAND_SUBMS_EFF"]["n_eff"])
    prior_cx_eff = float(c65["COMBINED_CXBAND_SUBMS_EFF"]["n_eff"])
    prior_exo_eff = float(c65["COMBINED_ALLSKY_SUBMS_EXO_EFF"]["n_eff"])
    prior_clean80_eff = float(c65["COMBINED_CLEAN_RFI_LE80_EFF"]["n_eff"])
    prior_clean80_raw = int(c65["COMBINED_CLEAN_RFI_LE80_EFF"]["n_raw"])

    fine_1200_raw = int(c64["COMBINED_FINE_ALLSKY_1200_EFF"]["n_raw"])
    fine_1200_neff = float(c64["COMBINED_FINE_ALLSKY_1200_EFF"]["n_eff"])
    subms_tot_raw = 1200 + n_n66a
    subms_tot_neff = prior_1200_eff + n_eff_n66a

    eff_fine = fine_1200_neff / float(fine_1200_raw)
    eff_subms = subms_tot_neff / float(subms_tot_raw)
    eff_dual = 0.5 * (eff_fine + eff_subms)

    prior_dual_999 = int(n65_s3["combined_dual_regime_stars_total"])
    dual_tot_raw = prior_dual_999 + n66a_dual
    dual_tot_neff = float(dual_tot_raw) * eff_dual

    fine_only_raw = fine_1200_raw - dual_tot_raw
    subms_only_raw = subms_tot_raw - dual_tot_raw
    union_tot_raw = int(n65_s3["combined_union_unique_stars_total"]) + (n_n66a - n66a_dual)
    if not args.dry_run:
        assert dual_tot_raw + fine_only_raw == 1200
        assert dual_tot_raw + subms_only_raw == 1300
        assert dual_tot_raw + fine_only_raw + subms_only_raw == union_tot_raw
        assert prior_south_dec_raw + n66a_south == 422
    union_neff_updated = float(dual_tot_raw) * eff_dual + float(fine_only_raw) * eff_fine + float(subms_only_raw) * eff_subms

    prior_dual_exo = int(n65_s3["combined_dual_exo_hosts_total"])
    dual_exo_raw = prior_dual_exo + n66a_dual_exo
    dual_exo_neff = float(dual_exo_raw) * eff_dual

    cal = an_sum["calibration"]
    cohorts = {
        "N66A_ALL_100_RAW": bounds_dict(k_n66a, float(n_n66a), n_n66a),
        "N66A_ALL_100_EFF": bounds_dict(k_n66a, n_eff_n66a, n_n66a),
        "N66A_PARKES_EFF": bounds_dict(k_pks, n66a_pks * mean_rec, n66a_pks),
        "N66A_GBT_SOUTH_EFF": bounds_dict(k_gbt, n66a_gbt * mean_rec, n66a_gbt),
        "N66A_DUAL_REGIME_EFF": bounds_dict(k_dual, n66a_dual * mean_rec, n66a_dual),
        "N66A_EXO_EFF": bounds_dict(k_exo, n66a_exo * mean_rec, n66a_exo),
        "N66A_LBAND_EFF": bounds_dict(k_l, n66a_l * mean_rec, n66a_l),
        "N66A_SBAND_EFF": bounds_dict(k_s, n66a_s * mean_rec, n66a_s),
        "N66A_CBAND_EFF": bounds_dict(k_c, n66a_c * mean_rec, n66a_c),
        "N66A_XBAND_EFF": bounds_dict(k_x, n66a_x * mean_rec, n66a_x),
        "P1_PERIODIC_FFT_N66A": bounds_dict(k_p1, n_n66a * (float(cal["P1_PERIODIC_BEACON_FFT"]["recall_own_pct"]) / 100.0), n_n66a),
        "P2_DISPERSED_N66A": bounds_dict(k_p2, n_n66a * (float(cal["P2_DISPERSED_ANTIDISPERSED_PULSE"]["recall_own_pct"]) / 100.0), n_n66a),
        "P3_PACKET_N66A": bounds_dict(k_p3, n_n66a * (float(cal["P3_SUBBAND_DIGITAL_PACKET"]["recall_own_pct"]) / 100.0), n_n66a),
        "P4_CODED_PPM_N66A": bounds_dict(k_p4, n_n66a * (float(cal["P4_NONPERIODIC_CODED_PPM_TRAIN"]["recall_own_pct"]) / 100.0), n_n66a),
        "COMBINED_ALLSKY_SUBMS_1300_RAW": bounds_dict(k_n66a, float(subms_tot_raw), subms_tot_raw),
        "COMBINED_ALLSKY_SUBMS_1300_EFF": bounds_dict(k_n66a, subms_tot_neff, subms_tot_raw),
        "COMBINED_SOUTH_SKY_DEC_LT0_422_EFF": bounds_dict(k_south, prior_south_dec_eff + n66a_south * mean_rec, prior_south_dec_raw + n66a_south),
        "COMBINED_SOUTH_PARKES_EFF": bounds_dict(k_pks, prior_pks_108_eff + n66a_pks * mean_rec, 108 + n66a_pks),
        "COMBINED_GBT_SUBMS_EFF": bounds_dict(k_gbt, prior_gbt_1092_eff + n66a_gbt * mean_rec, 1092 + n66a_gbt),
        "COMBINED_LBAND_SUBMS_EFF": bounds_dict(k_l, prior_l_eff + n66a_l * mean_rec, 268 + n66a_l),
        "COMBINED_SBAND_SUBMS_EFF": bounds_dict(k_s, prior_s_eff + n66a_s * mean_rec, 285 + n66a_s),
        "COMBINED_CBAND_SUBMS_EFF": bounds_dict(k_c, prior_c_eff + n66a_c * mean_rec, 264 + n66a_c),
        "COMBINED_XBAND_SUBMS_EFF": bounds_dict(k_x, prior_x_eff + n66a_x * mean_rec, 295 + n66a_x),
        "COMBINED_CXBAND_SUBMS_EFF": bounds_dict(k_cx, prior_cx_eff + n66a_cx * mean_rec, 539 + n66a_cx),
        "COMBINED_ALLSKY_SUBMS_EXO_EFF": bounds_dict(k_exo, prior_exo_eff + n66a_exo * mean_rec, 580 + n66a_exo),
        "COMBINED_CLEAN_RFI_LE80_EFF": bounds_dict(k_clean80, prior_clean80_eff + n66a_clean80 * mean_rec, prior_clean80_raw + n66a_clean80),
        "DUAL_REGIME_1000PLUS_RAW": bounds_dict(k_dual, float(dual_tot_raw), dual_tot_raw),
        "DUAL_REGIME_1000PLUS_EFF": bounds_dict(k_dual, dual_tot_neff, dual_tot_raw),
        "DUAL_REGIME_EXO_EFF": bounds_dict(k_dual_exo, dual_exo_neff, dual_exo_raw),
        "UNION_ALLSKY_UNIQUE_EFF": bounds_dict(k_n66a, union_neff_updated, union_tot_raw),
        "N64_REFERENCE_FINE_1200_EFF": c64["COMBINED_FINE_ALLSKY_1200_EFF"],
        "N64_REFERENCE_FINE_EXO_449_EFF": c64["COMBINED_ALLSKY_EXO_FINE_EFF"],
        "N61_REFERENCE_SOUTH_PARKES_FINE_211_EFF": c64["COMBINED_SOUTH_PARKES_FINE_211_EFF"],
    }

    s3_summary = {
        "campaign": man["campaign"],
        "mode": "dry_run" if args.dry_run else "PRODUCTION",
        "completed_utc": datetime.now(timezone.utc).isoformat(),
        "radio_only": True,
        "ram_only_streaming": True,
        "zero_forced_negatives": True,
        "prior_1200star_subms_unresolved_k": 0,
        "stage2_triggers_total": len(trig_rows),
        "subthreshold_tails_audited": len(top16_vetted),
        "unresolved_eti_stars_n66a": k_n66a,
        "unresolved_stars_n66a_list": unresolved_stars,
        "combined_unresolved_stars_1300": unresolved_stars,
        "external_contacts": k_n66a,
        "forensics_bytes_streamed": forensic_bytes,
        "verdict_counts": dict(Counter(v["forensic_verdict"] for v in verdicts)),
        "stars_analyzed_n66a": n_n66a,
        "scans_analyzed_n66a": len(scan_rows),
        "raw_pixels_new_n66a": int(an_sum["raw_pixels_new"]),
        "raw_pixels_cumulative_1300star": int(an_sum["raw_pixels_cumulative_1300star"]),
        "band_counts_n66a": an_sum["band_counts"],
        "parkes_s_in_n66a": n66a_pks,
        "gbt_in_n66a": n66a_gbt,
        "south_dec_lt0_in_n66a": n66a_south,
        "ultra_nearby_le10pc_n66a": n66a_le10,
        "exoplanet_hosts_n66a": n66a_exo,
        "dual_exo_n66a": n66a_dual_exo,
        "cx_stars_n66a": n66a_cx,
        "dual_regime_n66a": n66a_dual,
        "clean_rfi_le80_n66a": n66a_clean80,
        "mean_signal_recall_pct": float(an_sum["mean_signal_recall_pct"]),
        "null_noise_fpr_pct": float(an_sum["null_fpr_pct"]),
        "classical_18s_recall_pct": float(an_sum["classical_18s_recall_pct"]),
        "combined_1300star_subms_stars_total": subms_tot_raw,
        "combined_1300star_subms_scans_total": 7320 + len(scan_rows),
        "combined_1300x1200_scans_total": 7320 + 7320 + len(scan_rows),
        "combined_south_sky_dec_lt0_total": prior_south_dec_raw + n66a_south,
        "combined_south_parkes_total": 108 + n66a_pks,
        "combined_gbt_total": 1092 + n66a_gbt,
        "combined_exoplanet_hosts_total": 580 + n66a_exo,
        "combined_dual_exo_hosts_total": dual_exo_raw,
        "combined_cx_stars_total": 539 + n66a_cx,
        "combined_dual_regime_stars_total": dual_tot_raw,
        "combined_fine_only_stars_total": fine_only_raw,
        "combined_subms_only_stars_total": subms_only_raw,
        "combined_union_unique_stars_total": union_tot_raw,
        "cohorts": cohorts,
    }
    (RES / f"{prefix}N66A_STAGE3_SUMMARY.json").write_text(json.dumps(s3_summary, indent=2) + "\n", encoding="utf-8")
    print(
        f"[N66A Stage 3 DONE] triggers={len(trig_rows)} -> unresolved={k_n66a} ({unresolved_stars}) | "
        f"Subms({subms_tot_raw})={cohorts['COMBINED_ALLSKY_SUBMS_1300_EFF']['jeffreys_f95_pct']}% | "
        f"South({prior_south_dec_raw+n66a_south})={cohorts['COMBINED_SOUTH_SKY_DEC_LT0_422_EFF']['jeffreys_f95_pct']}% | "
        f"Dual({dual_tot_raw})={cohorts['DUAL_REGIME_1000PLUS_EFF']['jeffreys_f95_pct']}% | "
        f"Parkes({108+n66a_pks})={cohorts['COMBINED_SOUTH_PARKES_EFF']['jeffreys_f95_pct']}% | "
        f"Union({union_tot_raw})={cohorts['UNION_ALLSKY_UNIQUE_EFF']['jeffreys_f95_pct']}%",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
