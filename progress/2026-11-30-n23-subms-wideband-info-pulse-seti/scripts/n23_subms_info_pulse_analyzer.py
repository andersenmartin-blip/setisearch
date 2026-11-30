#!/usr/bin/env python3
"""Spor N23 — Sub-Millisecond Wideband Information-Bearing & Dispersed Pulse Radio-SETI Analyzer.

Streams 50 beam-independent (300 scans: 3 Parkes S-band _time.h5 + 47 GBT L-band .0001.h5)
cadences strictly in RAM via HTTP/HTTPS Keep-Alive Range requests (chunk-aligned [0:32768, 0, 512:1536]),
opening a 52,000x finer time-resolution frontier (dt = 349.525 us, 375.0 MHz clean wideband).

Unified 64-Subband Architecture (1,024 raw RFI-cleaned channels -> 64 x 5.859375 MHz subbands):
  - P1_PERIODIC_BEACON_FFT: Wilson-Hilferty harmonic-summed wideband FFT (0.5 - 1,000 Hz)
  - P2_DISPERSED_ANTIDISPERSED_PULSE: Eatough Zero-DM cleaned 8x8 subband tree dedispersion (+ & -)
  - P3_SUBBAND_DIGITAL_PACKET: Localized 2D telemetry burst detector (1.4 - 22.4 ms x 5.86 - 46.9 MHz)
  - P4_NONPERIODIC_CODED_PPM_TRAIN: Dispersed aperiodic coded PPM / sparse multi-pulse information train
  - CLASSICAL_18S: Integrated ~18.25 s total spectrum narrowband comparator

Benchmark: 2,000 authentic-OFF-noise trials (400 x {P1, P2, P3, P4, NULL_NOISE_FPR}).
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
import http.client
import io
import json
import math
import socket
import sys
import time
import urllib.parse
from concurrent.futures import ProcessPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

_orig_getaddrinfo = socket.getaddrinfo
def _ipv4_only(*a, **k):
    res = _orig_getaddrinfo(*a, **k)
    return [r for r in res if r[0] == socket.AF_INET] or res
socket.getaddrinfo = _ipv4_only

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
WS = ROOT / "analysis_workspace/work_n23_20261130_subms_wideband_info_pulse_seti"
INP = ROOT / "inputs_n23_20261130"
RES = WS / "results"
CKPT_DIR = RES / "checkpoints"
MANIFEST_PATH = INP / "n23_subms_manifest.json"
PYDEPS_N10 = ROOT / "analysis_workspace/work_n10_20261127_bl_radio_blindspot_abacad/pydeps"
if str(PYDEPS_N10) not in sys.path:
    sys.path.insert(0, str(PYDEPS_N10))

import hdf5plugin  # noqa: E402,F401
import h5py  # noqa: E402
import numpy as np  # noqa: E402

N_TIME = 32768
N_CHANS_RAW = 1024
DOWNSAMPLE_F = 16
N_BANDS = N_CHANS_RAW // DOWNSAMPLE_F  # 64 subbands of 5.859375 MHz
N_SUBBANDS = 8                         # 8 groups of 8 bands = 46.875 MHz each
K_DM_COLD = 4148.808                   # s * MHz^2 / (pc cm^-3)

# Channel thresholds (blind-locked prior to production)
P1_D_SAMPLES = (0.0, 16.0, 48.0)
P1_HARMONICS = (1, 2, 4, 8, 16)
P1_THRESH_3OF3 = 6.0
P1_THRESH_2OF3 = 7.0
P1_OFF_AT_F_VETO = 6.2
P1_ON_OFF_RATIO = 1.40

P2_BOXCARS_2X = (1, 2, 4, 8)  # 0.70, 1.40, 2.80, 5.59 ms
P2_D_COARSE = (-384, -256, -128, 0, 128, 256, 384)
P2_D_FINE = (-56, -48, -40, -32, -24, -16, -8, 0, 8, 16, 24, 32, 40, 48, 56)
P2_MIN_ABS_D = 16
P2_THRESH_2OF3 = 6.8
P2_THRESH_1OF3 = 8.4
P2_OFF_VETO = 6.5
P2_ON_OFF_RATIO = 1.30

P3_T_WIDTHS = (4, 16, 64)
P3_F_WIDTHS = (1, 2, 4, 8)  # in units of 5.859375 MHz subbands (64 total)
P3_THRESH_2OF3 = 7.2
P3_THRESH_SINGLE = 8.8
P3_OFF_VETO = 6.6
P3_ON_OFF_RATIO = 1.30
P3_OUTBAND_MAX_RATIO = 0.35

P4_N_SLOTS = 64
P4_TOP_K = 12
P4_WIDTHS_2X = (1, 2)  # 2x-downsampled widths => 0.70 ms, 1.40 ms
P4_D_SAMPLES = (-64.0, -32.0, -16.0, 16.0, 32.0, 64.0)
P4_THRESH_2OF3 = 6.5
P4_THRESH_3OF3 = 5.6
P4_OFF_VETO = 5.2
P4_MIN_ACTIVE_SLOTS = 5
P4_HALF_AGREE_MIN = 4

CLASSICAL_THRESH = 10.0


# ---------------------------------------------------------------------------
# Pure-stdlib Bayesian Beta Quantiles + Exact Gumbel Order Statistics Table
# ---------------------------------------------------------------------------
def _beta_cdf(x: float, a: float, b: float) -> float:
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    bt = math.exp(math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log(1.0 - x))

    def cf(x0: float, a0: float, b0: float) -> float:
        qab = a0 + b0
        qap = a0 + 1.0
        qam = a0 - 1.0
        c = 1.0
        d = 1.0 - qab * x0 / qap
        if abs(d) < 1e-30:
            d = 1e-30
        d = 1.0 / d
        h = d
        for m in range(1, 200):
            m2 = 2 * m
            aa = m * (b0 - m) * x0 / ((qam + m2) * (a0 + m2))
            d = 1.0 + aa * d
            if abs(d) < 1e-30:
                d = 1e-30
            c = 1.0 + aa / c
            if abs(c) < 1e-30:
                c = 1e-30
            d = 1.0 / d
            h *= d * c
            aa = -(a0 + m) * (qab + m) * x0 / ((a0 + m2) * (qap + m2))
            d = 1.0 + aa * d
            if abs(d) < 1e-30:
                d = 1e-30
            c = 1.0 + aa / c
            if abs(c) < 1e-30:
                c = 1e-30
            d = 1.0 / d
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


def exact_jeffreys_f95(k: int, n_eff: float) -> float:
    if n_eff <= 0:
        return 1.0
    return exact_beta_ppf(0.95, k + 0.5, max(n_eff - k + 0.5, 0.5))


def exact_uniform_f95(k: int, n_eff: float) -> float:
    if n_eff <= 0:
        return 1.0
    return exact_beta_ppf(0.95, k + 1.0, max(n_eff - k + 1.0, 1.0))


def _norm_ppf_approx(p: np.ndarray) -> np.ndarray:
    a = np.array([-3.969683028665376e+01, 2.209460984245205e+02, -2.759285104469687e+02,
                  1.383577518672690e+02, -3.066479806614716e+01, 2.506628277459239e+00])
    b = np.array([-5.447609879822406e+01, 1.615858368580409e+02, -1.556989798598866e+02,
                  6.680131188771972e+01, -1.328068155288572e+01])
    c = np.array([-7.784894002430293e-03, -3.223964580411365e-01, -2.400758277161838e+00,
                  -2.549732539343734e+00, 4.374664141464968e+00, 2.938163982698783e+00])
    d = np.array([7.784695709041462e-03, 3.224671290700398e-01, 2.445134137142996e+00,
                  3.754408661907416e+00])
    p_clip = np.clip(p, 1e-15, 1.0 - 1e-15)
    out = np.empty_like(p_clip)
    lo = p_clip < 0.02425
    hi = p_clip > 1.0 - 0.02425
    mid = (~lo) & (~hi)
    if np.any(lo):
        q = np.sqrt(-2.0 * np.log(p_clip[lo]))
        out[lo] = (((((c[0]*q + c[1])*q + c[2])*q + c[3])*q + c[4])*q + c[5]) / ((((d[0]*q + d[1])*q + d[2])*q + d[3])*q + 1.0)
    if np.any(mid):
        q = p_clip[mid] - 0.5
        r = q * q
        out[mid] = (((((a[0]*r + a[1])*r + a[2])*r + a[3])*r + a[4])*r + a[5]) * q / (((((b[0]*r + b[1])*r + b[2])*r + b[3])*r + b[4])*r + 1.0)
    if np.any(hi):
        q = np.sqrt(-2.0 * np.log(1.0 - p_clip[hi]))
        out[hi] = -(((((c[0]*q + c[1])*q + c[2])*q + c[3])*q + c[4])*q + c[5]) / ((((d[0]*q + d[1])*q + d[2])*q + d[3])*q + 1.0)
    return out


def _build_p4_null_table() -> dict[int, tuple[float, float, float, float]]:
    rng = np.random.default_rng(42)
    table = {}
    slot_len_2x = (N_TIME // 2) // P4_N_SLOTS  # 256 samples per slot at 2x
    for w2x in P4_WIDTHS_2X:
        n_per_slot = slot_len_2x // w2x
        u = rng.uniform(0.0, 1.0, size=(4000, P4_N_SLOTS))
        smax = _norm_ppf_approx(u ** (1.0 / float(n_per_slot)))
        mu_slot = float(np.mean(smax))
        sig_slot = float(np.std(smax))
        topk_means = np.mean(np.sort(smax, axis=1)[:, -P4_TOP_K:], axis=1)
        table[w2x] = (mu_slot, sig_slot, float(np.mean(topk_means)), float(np.std(topk_means)))
    return table


P4_NULL_TABLE = _build_p4_null_table()


# ---------------------------------------------------------------------------
# Streaming HTTP/HTTPS Range Reader (Zero Disk Slabs)
# ---------------------------------------------------------------------------
class KeepAliveRangeFile(io.RawIOBase):
    """Persistent HTTP/HTTPS Keep-Alive file-like reader with 256 KB block cache."""

    def __init__(self, url: str, timeout: int = 60) -> None:
        p = urllib.parse.urlparse(url)
        self.scheme = p.scheme or "https"
        self.host = p.netloc
        self.path = p.path + ("?" + p.query if p.query else "")
        self.timeout = timeout
        self.conn = self._make_conn()
        self.conn.request("HEAD", self.path, headers={"User-Agent": "SETIsearch-N23/1.0"})
        r = self.conn.getresponse()
        r.read()
        if r.status != 200:
            raise IOError(f"HEAD HTTP {r.status} on {url}")
        self.size = int(r.getheader("Content-Length") or 0)
        self.pos = 0
        self.bytes_read = 0
        self.n_reqs = 0
        self._cache: dict[int, bytes] = {}
        self.block_sz = 262144

    def _make_conn(self):
        if self.scheme == "http":
            return http.client.HTTPConnection(self.host, timeout=self.timeout)
        return http.client.HTTPSConnection(self.host, timeout=self.timeout)

    def readable(self) -> bool:
        return True

    def seekable(self) -> bool:
        return True

    def tell(self) -> int:
        return self.pos

    def seek(self, offset: int, whence: int = io.SEEK_SET) -> int:
        if whence == io.SEEK_SET:
            self.pos = offset
        elif whence == io.SEEK_CUR:
            self.pos += offset
        elif whence == io.SEEK_END:
            self.pos = self.size + offset
        return self.pos

    def _get(self, lo: int, hi: int) -> bytes:
        for att in range(1, 5):
            try:
                self.conn.request(
                    "GET",
                    self.path,
                    headers={"Range": f"bytes={lo}-{hi}", "User-Agent": "SETIsearch-N23/1.0"},
                )
                r = self.conn.getresponse()
                buf = r.read()
                if r.status not in (200, 206):
                    raise IOError(f"HTTP {r.status}")
                self.bytes_read += len(buf)
                self.n_reqs += 1
                return buf
            except Exception:
                try:
                    self.conn.close()
                except Exception:
                    pass
                self.conn = self._make_conn()
                time.sleep(0.5 * att)
        raise IOError(f"Failed Range {lo}-{hi} on {self.path}")

    def readinto(self, b) -> int:
        n = min(len(b), self.size - self.pos)
        if n <= 0:
            return 0
        if n >= self.block_sz:
            buf = self._get(self.pos, self.pos + n - 1)
            take = min(n, len(buf))
            b[:take] = buf[:take]
            self.pos += take
            return take
        out_pos = 0
        while out_pos < n:
            bi = self.pos // self.block_sz
            boff = self.pos % self.block_sz
            if bi not in self._cache:
                lo = bi * self.block_sz
                hi = min(self.size - 1, lo + self.block_sz - 1)
                if len(self._cache) > 64:
                    self._cache.pop(next(iter(self._cache)))
                self._cache[bi] = self._get(lo, hi)
            blk = self._cache[bi]
            take = min(n - out_pos, len(blk) - boff)
            b[out_pos : out_pos + take] = blk[boff : boff + take]
            self.pos += take
            out_pos += take
        return out_pos

    def close(self) -> None:
        try:
            self.conn.close()
        except Exception:
            pass
        super().close()


def stream_scan_slice(scan: dict, slice_t: int, c0: int, c1: int) -> tuple[np.ndarray, float, float, float, int]:
    """Stream exact chunk-aligned slice [0:slice_t, 0, c0:c1] into RAM as float32."""
    timeout = 90 if "blpd" in scan["url"] else 45
    rf = KeepAliveRangeFile(scan["url"], timeout=timeout)
    try:
        with h5py.File(rf, "r") as hf:
            ds = hf["data"]
            at = dict(ds.attrs)
            fch1 = float(at["fch1"])
            foff = float(at["foff"])
            tsamp = float(at["tsamp"])
            arr = np.asarray(ds[0:slice_t, 0, c0:c1], dtype=np.float32)
        bytes_rx = rf.bytes_read
    finally:
        rf.close()
    return arr, fch1, foff, tsamp, bytes_rx


# ---------------------------------------------------------------------------
# Fast Array Primitives & RFI Hygiene + Eatough Zero-DM Cleaning
# ---------------------------------------------------------------------------
def _disp_span_s_per_dm(band_freqs_mhz: np.ndarray) -> float:
    f_min = float(np.min(band_freqs_mhz))
    f_max = float(np.max(band_freqs_mhz))
    return K_DM_COLD * (f_min ** -2 - f_max ** -2)


def sanitize_and_downsample(raw: np.ndarray, fch1: float, foff: float, c0: int) -> dict:
    """Raw 1,024-ch RFI hygiene + 16-ch averaging -> normalized (32768, 64) float32 dynamic spectrum."""
    t_len, c_len = raw.shape
    bad = ~np.isfinite(raw)
    if np.any(bad):
        raw = np.where(bad, 0.0, raw)

    sub = raw[::4, :]
    med = np.median(sub, axis=0).astype(np.float32)
    mad = np.median(np.abs(sub - med), axis=0).astype(np.float32)
    rms = np.maximum(mad * np.float32(1.4826022), np.float32(0.0))

    med_rms = float(np.median(rms[rms > 0])) if np.any(rms > 0) else 1.0
    med_med = float(np.median(med)) if med.size else 0.0
    mad_med = float(np.median(np.abs(med - med_med))) * 1.4826 + 1e-6

    raw_mask = (
        (rms > 1e-6)
        & (rms <= 4.0 * med_rms)
        & (rms >= 0.2 * med_rms)
        & (np.abs(med - med_med) <= 8.0 * mad_med)
    )
    z_sub = (sub - med) / np.where(rms > 1e-9, rms, 1.0)
    frac_hi = np.mean(np.abs(z_sub) > 6.0, axis=0)
    raw_mask &= (frac_hi < 0.03)

    inv_rms = np.where(raw_mask, 1.0 / np.maximum(rms, 1e-9), 0.0).astype(np.float32)
    z_raw = (raw - med) * inv_rms
    z_raw *= raw_mask.astype(np.float32)

    n_bands = c_len // DOWNSAMPLE_F
    z_grp = z_raw.reshape(t_len, n_bands, DOWNSAMPLE_F)
    valid_cnt = raw_mask.reshape(n_bands, DOWNSAMPLE_F).sum(axis=1)
    band_mask = valid_cnt >= 6

    scale_grp = np.where(valid_cnt > 0, 1.0 / np.sqrt(np.maximum(valid_cnt, 1)), 0.0).astype(np.float32)
    spec_64 = z_grp.sum(axis=2) * scale_grp
    spec_64[:, ~band_mask] = 0.0

    sub_b = spec_64[::4, :]
    b_med = np.median(sub_b, axis=0).astype(np.float32)
    b_rms = np.median(np.abs(sub_b - b_med), axis=0).astype(np.float32) * np.float32(1.4826022)
    good_b = band_mask & (b_rms > 0.25) & (b_rms < 3.0)
    inv_b = np.where(good_b, 1.0 / np.maximum(b_rms, 1e-9), 0.0).astype(np.float32)
    spec_64 = (spec_64 - b_med) * inv_b
    spec_64[:, ~good_b] = 0.0

    # Measure integrated 18s-equivalent narrowband SNR BEFORE high-pass gain-wander subtraction
    collapsed_pre_hp = np.mean(spec_64, axis=0) * math.sqrt(float(t_len))
    c_vals = collapsed_pre_hp[good_b]
    if c_vals.size >= 16:
        c_med = float(np.median(c_vals))
        c_rms = float(np.median(np.abs(c_vals - c_med))) * 1.4826022
        classical_snr_pre_hp = float(np.max(np.abs((c_vals - c_med) / c_rms))) if c_rms > 1e-6 else 0.0
    else:
        classical_snr_pre_hp = 0.0

    # Remove slow ~0.36s receiver gain wander without hurting <50 ms pulses
    blk_hp = spec_64.reshape(32, 1024, n_bands).mean(axis=1, keepdims=True)
    spec_64 = spec_64 - np.repeat(blk_hp, 1024, axis=1).reshape(t_len, n_bands)
    spec_64[:, ~good_b] = 0.0

    n_valid_b = int(good_b.sum())
    n_valid_raw = int(raw_mask.sum())
    rfi_masked_pct = 100.0 * (1.0 - n_valid_raw / float(c_len))

    ch_centers_raw = fch1 + foff * (c0 + np.arange(c_len, dtype=np.float64))
    band_freqs = ch_centers_raw.reshape(n_bands, DOWNSAMPLE_F).mean(axis=1)

    return {
        "spec": spec_64.astype(np.float32),
        "band_mask": good_b,
        "band_freqs_mhz": band_freqs,
        "n_valid_bands": n_valid_b,
        "n_valid_raw": n_valid_raw,
        "rfi_masked_pct": rfi_masked_pct,
        "classical_snr_pre_hp": classical_snr_pre_hp,
    }


def _make_zdm_clean(spec: np.ndarray, band_mask: np.ndarray) -> np.ndarray:
    """Eatough et al. (2009) Zero-DM subtraction + +-5.5 sigma subband-outlier winsorization."""
    n_ok = max(1, int(band_mask.sum()))
    cm = np.sum(spec, axis=1, keepdims=True) / np.float32(n_ok)
    sp_zdm = spec - cm
    sp_zdm = np.clip(sp_zdm, -5.5, 5.5)
    sp_zdm[:, ~band_mask] = 0.0
    return sp_zdm.astype(np.float32)


def _dedisperse_bands(spec: np.ndarray, band_mask: np.ndarray, band_freqs_mhz: np.ndarray, dm: float, dt_s: float, standardize: bool = True) -> np.ndarray:
    n_t = spec.shape[0]
    f_ref = float(np.max(band_freqs_mhz))
    shifts = np.rint((K_DM_COLD * dm * (band_freqs_mhz ** -2 - f_ref ** -2)) / dt_s).astype(np.int32)
    valid_cols = np.flatnonzero(band_mask)
    if valid_cols.size == 0:
        return np.zeros(n_t, dtype=np.float32)
    acc = np.zeros(n_t, dtype=np.float32)
    for col in valid_cols:
        sh = int(shifts[col])
        if sh == 0:
            acc += spec[:, col]
        elif sh > 0 and sh < n_t:
            acc[: n_t - sh] += spec[sh:, col]
        elif sh < 0 and (-sh) < n_t:
            k = -sh
            acc[k:] += spec[: n_t - k, col]
    ts = acc / np.float32(math.sqrt(float(valid_cols.size)))
    if standardize:
        sub = ts[::8]
        med = float(np.median(sub))
        rms = float(np.median(np.abs(sub - med))) * 1.4826022
        if rms > 1e-6:
            ts = (ts - np.float32(med)) / np.float32(rms)
    return ts


def _fast_shift_add_n(sub_arr: np.ndarray, sub_freqs_mhz: np.ndarray, valid_sub: np.ndarray, dm_full: float, dt_s: float) -> np.ndarray:
    n_t = sub_arr.shape[0]
    f_ref = float(np.max(sub_freqs_mhz))
    shifts = np.rint((K_DM_COLD * dm_full * (sub_freqs_mhz ** -2 - f_ref ** -2)) / dt_s).astype(np.int32)
    acc = np.zeros(n_t, dtype=np.float32)
    n_ok = int(valid_sub.sum())
    if n_ok == 0:
        return acc
    for j in range(sub_arr.shape[1]):
        if not valid_sub[j]:
            continue
        sh = int(shifts[j])
        if sh == 0:
            acc += sub_arr[:, j]
        elif sh > 0 and sh < n_t:
            acc[: n_t - sh] += sub_arr[sh:, j]
        elif sh < 0 and (-sh) < n_t:
            k = -sh
            acc[k:] += sub_arr[: n_t - k, j]
    ts = acc / np.float32(math.sqrt(float(n_ok)))
    rms = float(np.std(ts[::32]))
    if rms > 1.05:
        ts /= np.float32(rms)
    return ts


def _wh_chi2_to_gauss(sum_exp: np.ndarray | float, H: int) -> np.ndarray | float:
    mean_exp = np.maximum(sum_exp, 0.0) / float(H)
    b = 1.0 - 1.0 / (9.0 * float(H))
    s = math.sqrt(1.0 / (9.0 * float(H)))
    return (np.power(mean_exp, 1.0 / 3.0) - b) / s


# ---------------------------------------------------------------------------
# Single-Scan Evaluation across P1, P2, P3, P4, Zero-DM, and Classical 18s
# ---------------------------------------------------------------------------
def evaluate_p1_periodic(spec_raw: np.ndarray, spec_zdm: np.ndarray, band_mask: np.ndarray, band_freqs_mhz: np.ndarray, dt_s: float) -> dict:
    """P1: Wilson-Hilferty harmonic-summed periodic pulse beacon FFT (0.5 - 1000 Hz)."""
    n_t = spec_raw.shape[0]
    df_hz = 1.0 / (n_t * dt_s)
    freqs = np.fft.rfftfreq(n_t, d=dt_s)
    valid_fft = (freqs >= 0.5) & (freqs <= 1000.0)
    for pf in (50.0, 60.0, 100.0, 120.0, 150.0, 180.0, 200.0, 240.0, 300.0):
        valid_fft &= (np.abs(freqs - pf) > 0.35)

    disp_span = _disp_span_s_per_dm(band_freqs_mhz)
    best_z = -1e9
    best_f0 = 0.0
    best_h = 1
    best_dm = 0.0
    spec_clip0 = np.clip(spec_raw, -6.0, 6.0)
    spec_clip0[:, ~band_mask] = 0.0

    for d_samp in P1_D_SAMPLES:
        dm = (d_samp * dt_s) / disp_span if d_samp != 0.0 else 0.0
        sp_use = spec_clip0 if d_samp == 0.0 else spec_zdm
        ts = _dedisperse_bands(sp_use, band_mask, band_freqs_mhz, dm, dt_s)
        ts0 = ts - np.median(ts)
        pwr = np.abs(np.fft.rfft(ts0)) ** 2
        blk_sz = 128
        n_blk = len(pwr) // blk_sz
        loc_med = np.median(pwr[: n_blk * blk_sz].reshape(n_blk, blk_sz), axis=1)
        norm_med = np.repeat(np.maximum(loc_med, 1e-12), blk_sz)
        if len(norm_med) < len(pwr):
            norm_med = np.concatenate([norm_med, np.full(len(pwr) - len(norm_med), norm_med[-1])])
        p_exp = pwr / (norm_med / math.log(2.0))
        p_exp[~valid_fft] = 0.0

        for H in P1_HARMONICS:
            kmax = int((1000.0 / H) / df_hz)
            kmin = max(1, int(0.5 / df_hz))
            if kmax <= kmin:
                continue
            ks = np.arange(kmin, kmax, dtype=np.int32)
            hsum = np.zeros(len(ks), dtype=np.float64)
            ok_mask = np.ones(len(ks), dtype=bool)
            for h in range(1, H + 1):
                idx = ks * h
                ok_mask &= valid_fft[idx]
                hsum += p_exp[idx]
            z_h = _wh_chi2_to_gauss(hsum, H)
            z_h[~ok_mask] = -1e9
            imax = int(np.argmax(z_h))
            zv = float(z_h[imax])
            if zv > best_z:
                best_z = zv
                best_f0 = float(freqs[ks[imax]])
                best_h = H
                best_dm = dm

    return {"best_z": float(best_z), "best_f0_hz": float(best_f0), "best_h": int(best_h), "best_dm": float(best_dm)}


def p1_z_at_frequency(spec_raw: np.ndarray, spec_zdm: np.ndarray, band_mask: np.ndarray, band_freqs_mhz: np.ndarray, dt_s: float, f0_target: float, dm_target: float) -> float:
    n_t = spec_raw.shape[0]
    freqs = np.fft.rfftfreq(n_t, d=dt_s)
    if abs(dm_target) < 1e-6:
        sp_use = np.clip(spec_raw, -6.0, 6.0)
        sp_use[:, ~band_mask] = 0.0
    else:
        sp_use = spec_zdm
    ts = _dedisperse_bands(sp_use, band_mask, band_freqs_mhz, dm_target, dt_s)
    pwr = np.abs(np.fft.rfft(ts - np.median(ts))) ** 2
    blk_sz = 128
    n_blk = len(pwr) // blk_sz
    loc_med = np.median(pwr[: n_blk * blk_sz].reshape(n_blk, blk_sz), axis=1)
    norm_med = np.repeat(np.maximum(loc_med, 1e-12), blk_sz)
    if len(norm_med) < len(pwr):
        norm_med = np.concatenate([norm_med, np.full(len(pwr) - len(norm_med), norm_med[-1])])
    p_exp = pwr / (norm_med / math.log(2.0))
    win = np.flatnonzero(np.abs(freqs - f0_target) <= 0.30)
    if win.size == 0:
        return 0.0
    best = -1e9
    for H in P1_HARMONICS:
        for k in win:
            if k * H >= len(p_exp):
                continue
            s = sum(float(p_exp[k * h]) for h in range(1, H + 1))
            z = float(_wh_chi2_to_gauss(s, H))
            if z > best:
                best = z
    return float(best)


def evaluate_p2_dispersed(spec_raw: np.ndarray, spec_zdm: np.ndarray, band_mask: np.ndarray, band_freqs_mhz: np.ndarray, dt_s: float) -> dict:
    """P2: Eatough Zero-DM cleaned 8x8 subband tree dedispersion on (16384, 8) 2x bins."""
    n_t, n_f = spec_zdm.shape
    bands_per_sub = n_f // N_SUBBANDS  # 8
    disp_span = _disp_span_s_per_dm(band_freqs_mhz)

    sub_freqs = np.array([
        float(np.max(band_freqs_mhz[s * bands_per_sub : (s + 1) * bands_per_sub]))
        for s in range(N_SUBBANDS)
    ])

    ts_dm0_raw = _dedisperse_bands(spec_raw, band_mask, band_freqs_mhz, 0.0, dt_s)
    n_t2 = n_t // 2
    dt_2x = 2.0 * dt_s
    ts_dm0_2x = ts_dm0_raw.reshape(n_t2, 2).mean(axis=1) * np.float32(math.sqrt(2.0))
    cs_dm0 = np.empty(n_t2 + 1, dtype=np.float32)
    cs_dm0[0] = 0.0
    np.cumsum(ts_dm0_2x, dtype=np.float32, out=cs_dm0[1:])
    z_dm0_max = -1e9
    for w2x in P2_BOXCARS_2X:
        bw = (cs_dm0[w2x:] - cs_dm0[:-w2x]) / np.float32(math.sqrt(w2x))
        z_dm0_max = max(z_dm0_max, float(np.max(bw)))

    best_z = -1e9
    best_dm = 0.0
    best_d_samp = 0
    best_t_idx = 0
    best_w = 2
    best_pos_dm_z = -1e9
    best_neg_dm_z = -1e9
    best_pos_dm = 0.0
    best_neg_dm = 0.0

    inv_sqrts = {w: np.float32(1.0 / math.sqrt(w)) for w in P2_BOXCARS_2X}
    cs = np.empty(n_t2 + 1, dtype=np.float32)
    cs[0] = 0.0

    for d_c in P2_D_COARSE:
        dm_c = (float(d_c) * dt_s) / disp_span
        sub8 = np.zeros((n_t2, N_SUBBANDS), dtype=np.float32)
        valid8 = np.zeros(N_SUBBANDS, dtype=bool)
        for s in range(N_SUBBANDS):
            c_lo = s * bands_per_sub
            c_hi = c_lo + bands_per_sub
            m_s = band_mask[c_lo:c_hi]
            if int(m_s.sum()) < 2:
                continue
            valid8[s] = True
            ts_s = _dedisperse_bands(spec_zdm[:, c_lo:c_hi], m_s, band_freqs_mhz[c_lo:c_hi], dm_c, dt_s, standardize=False)
            sub8[:, s] = ts_s.reshape(n_t2, 2).mean(axis=1) * np.float32(math.sqrt(2.0))

        for d_f in P2_D_FINE:
            d_eff = d_c + d_f
            if abs(d_eff) < P2_MIN_ABS_D:
                continue
            dm_eff = (float(d_eff) * dt_s) / disp_span
            ts = _fast_shift_add_n(sub8, sub_freqs, valid8, dm_eff, dt_2x)
            np.cumsum(ts, dtype=np.float32, out=cs[1:])
            for w2x in P2_BOXCARS_2X:
                if w2x == 1:
                    imax = int(np.argmax(ts))
                    zv = float(ts[imax])
                    ti_center = imax * 2
                else:
                    bz = (cs[w2x:] - cs[:-w2x]) * inv_sqrts[w2x]
                    imax = int(np.argmax(bz))
                    zv = float(bz[imax])
                    ti_center = (imax + w2x // 2) * 2
                if dm_eff > 0 and zv > best_pos_dm_z:
                    best_pos_dm_z = zv
                    best_pos_dm = dm_eff
                if dm_eff < 0 and zv > best_neg_dm_z:
                    best_neg_dm_z = zv
                    best_neg_dm = dm_eff
                if zv > best_z:
                    best_z = zv
                    best_dm = dm_eff
                    best_d_samp = d_eff
                    best_t_idx = ti_center
                    best_w = w2x * 2

    return {
        "best_z": float(best_z),
        "best_dm": float(best_dm),
        "best_d_samp": int(best_d_samp),
        "best_t_s": float(best_t_idx * dt_s),
        "best_t_idx": int(best_t_idx),
        "best_w": int(best_w),
        "dm0_max_z": float(z_dm0_max),
        "dm0_ratio": float(best_z / max(1.0, float(np.median(np.abs(ts_dm0_raw[::8]))) * 1.4826)),
        "best_pos_dm_z": float(best_pos_dm_z),
        "best_pos_dm": float(best_pos_dm),
        "best_neg_dm_z": float(best_neg_dm_z),
        "best_neg_dm": float(best_neg_dm),
    }


def evaluate_p3_subband_packet(spec64: np.ndarray, band_mask: np.ndarray, band_freqs_mhz: np.ndarray, dt_s: float) -> dict:
    """P3: Fast 4-sample block localized subband 2D digital packet detector directly on (32768, 64)."""
    n_t, n_f64 = spec64.shape
    n_ok64 = int(band_mask.sum())
    if n_ok64 < 16:
        return {"best_z": 0.0, "best_t_s": 0.0, "best_f_mhz": 0.0, "best_wt": 4, "best_wf_mhz": 5.86, "outband_ratio": 1.0}

    s4 = spec64.reshape(n_t // 4, 4, n_f64).sum(axis=1) / np.float32(2.0)
    tot4 = np.sum(s4, axis=1).astype(np.float32)
    n4 = s4.shape[0]
    cs_t = np.empty((n4 + 1, n_f64), dtype=np.float32)
    cs_t[0] = 0.0
    np.cumsum(s4, axis=0, dtype=np.float32, out=cs_t[1:])
    cs_tot = np.empty(n4 + 1, dtype=np.float32)
    cs_tot[0] = 0.0
    np.cumsum(tot4, dtype=np.float32, out=cs_tot[1:])

    best_z = -1e9
    best_t_idx = 0
    best_f_idx = 0
    best_wt = 4
    best_wf = 2
    best_out_ratio = 1.0

    for wt in P3_T_WIDTHS:
        w4 = max(1, wt // 4)
        step = max(1, w4 // 2)
        t_box = (cs_t[w4::step] - cs_t[:-w4:step]) / np.float32(math.sqrt(float(w4)))
        tot_box = (cs_tot[w4::step] - cs_tot[:-w4:step]) / np.float32(math.sqrt(float(w4)))

        cs_f = np.empty((t_box.shape[0], n_f64 + 1), dtype=np.float32)
        cs_f[:, 0] = 0.0
        np.cumsum(t_box, axis=1, dtype=np.float32, out=cs_f[:, 1:])

        for wf in P3_F_WIDTHS:
            valid_f_cnt = np.convolve(band_mask.astype(np.int32), np.ones(wf, dtype=np.int32), mode="valid")
            f_ok = valid_f_cnt >= max(1, (wf * 3) // 4)
            if not np.any(f_ok):
                continue
            n_in_safe = np.maximum(valid_f_cnt, 1).astype(np.float32)
            n_out_safe = np.maximum(n_ok64 - valid_f_cnt, 1).astype(np.float32)
            sqrt_in = np.sqrt(n_in_safe)
            sqrt_out = np.sqrt(n_out_safe)
            z2d = (cs_f[:, wf:] - cs_f[:, :-wf]) / sqrt_in[None, :]
            z_out = (tot_box[:, None] - z2d * sqrt_in[None, :]) / sqrt_out[None, :]
            loc_mask = (np.abs(z_out) <= P3_OUTBAND_MAX_RATIO * np.maximum(z2d, 0.0)) & f_ok[None, :]
            z_masked = np.where(loc_mask, z2d, -1e9)
            imax_flat = int(np.argmax(z_masked))
            ti_step, fi = divmod(imax_flat, z_masked.shape[1])
            zv = float(z_masked[ti_step, fi])
            if zv > best_z:
                best_z = zv
                best_t_idx = ti_step * step * 4 + wt // 2
                best_f_idx = fi
                best_wt = wt
                best_wf = wf
                best_out_ratio = float(abs(z_out[ti_step, fi]) / max(zv, 1e-6))

    f_center = float(band_freqs_mhz[min(len(band_freqs_mhz) - 1, best_f_idx + best_wf // 2)])
    return {
        "best_z": float(best_z),
        "best_t_s": float(best_t_idx * dt_s),
        "best_f_mhz": f_center,
        "best_wt": int(best_wt),
        "best_wf_mhz": round(best_wf * 5.859375, 2),
        "outband_ratio": round(float(best_out_ratio), 3),
    }


def evaluate_p4_coded_ppm(spec_zdm: np.ndarray, band_mask: np.ndarray, band_freqs_mhz: np.ndarray, dt_s: float) -> dict:
    """P4: Dispersed aperiodic coded PPM train on 2x-downsampled Zero-DM cleaned dynamic spectrum."""
    n_t, n_f = spec_zdm.shape
    n_t2 = n_t // 2
    dt_2x = 2.0 * dt_s
    spec_2x = spec_zdm.reshape(n_t2, 2, n_f).mean(axis=1) * np.float32(math.sqrt(2.0))
    slot_len_2x = n_t2 // P4_N_SLOTS  # 256
    disp_span = _disp_span_s_per_dm(band_freqs_mhz)

    best_z = -1e9
    best_dm = 0.0
    best_w2x = 1
    best_n_active = 0
    best_top_slots: list[int] = []

    for d_samp in P4_D_SAMPLES:
        dm = (d_samp * dt_s) / disp_span
        ts = _dedisperse_bands(spec_2x, band_mask, band_freqs_mhz, dm, dt_2x)
        for w2x in P4_WIDTHS_2X:
            mu_slot, sig_slot, mu_topk, sig_topk = P4_NULL_TABLE[w2x]
            n_per_slot = slot_len_2x // w2x
            ts_blk = ts[: P4_N_SLOTS * n_per_slot * w2x].reshape(P4_N_SLOTS, n_per_slot, w2x).mean(axis=2) * math.sqrt(float(w2x))
            slot_max = np.max(ts_blk, axis=1)
            top_idx = np.argsort(slot_max)[-P4_TOP_K:][::-1]
            z_p4 = (float(np.mean(slot_max[top_idx])) - mu_topk) / sig_topk
            n_active = int(np.sum(slot_max > (mu_slot + 3.0 * sig_slot)))
            if z_p4 > best_z:
                best_z = z_p4
                best_dm = dm
                best_w2x = w2x
                best_n_active = n_active
                best_top_slots = [int(i) for i in top_idx]

    half_agree = 0
    if best_z >= 4.2 and best_top_slots:
        odd_m = band_mask.copy(); odd_m[1::2] = False
        even_m = band_mask.copy(); even_m[::2] = False
        ts_odd = _dedisperse_bands(spec_2x, odd_m, band_freqs_mhz, best_dm, dt_2x)
        ts_even = _dedisperse_bands(spec_2x, even_m, band_freqs_mhz, best_dm, dt_2x)
        n_per_slot = slot_len_2x // best_w2x
        odd_s = np.max(ts_odd[: P4_N_SLOTS * n_per_slot * best_w2x].reshape(P4_N_SLOTS, n_per_slot, best_w2x).mean(axis=2) * math.sqrt(float(best_w2x)), axis=1)
        even_s = np.max(ts_even[: P4_N_SLOTS * n_per_slot * best_w2x].reshape(P4_N_SLOTS, n_per_slot, best_w2x).mean(axis=2) * math.sqrt(float(best_w2x)), axis=1)
        half_agree = int(np.sum((odd_s[best_top_slots] > 2.8) & (even_s[best_top_slots] > 2.8)))

    return {
        "best_z": float(best_z),
        "best_dm": float(best_dm),
        "best_w": int(best_w2x * 2),
        "n_active_slots": int(best_n_active),
        "half_band_agree": int(half_agree),
        "top_slots": best_top_slots[:8],
    }


def evaluate_classical_18s(spec: np.ndarray, band_mask: np.ndarray) -> float:
    collapsed = np.mean(spec, axis=0) * math.sqrt(float(spec.shape[0]))
    vals = collapsed[band_mask]
    if vals.size < 16:
        return 0.0
    med = float(np.median(vals))
    rms = float(np.median(np.abs(vals - med))) * 1.4826022
    if rms <= 1e-6:
        return 0.0
    return float(np.max(np.abs((vals - med) / rms)))


def score_single_scan(spec_raw: np.ndarray, band_mask: np.ndarray, band_freqs_mhz: np.ndarray, dt_s: float) -> dict:
    spec_zdm = _make_zdm_clean(spec_raw, band_mask)
    p1 = evaluate_p1_periodic(spec_raw, spec_zdm, band_mask, band_freqs_mhz, dt_s)
    p2 = evaluate_p2_dispersed(spec_raw, spec_zdm, band_mask, band_freqs_mhz, dt_s)
    p3 = evaluate_p3_subband_packet(spec_raw, band_mask, band_freqs_mhz, dt_s)
    p4 = evaluate_p4_coded_ppm(spec_zdm, band_mask, band_freqs_mhz, dt_s)
    cl = evaluate_classical_18s(spec_raw, band_mask)
    return {"p1": p1, "p2": p2, "p3": p3, "p4": p4, "classical_snr": cl}


# ---------------------------------------------------------------------------
# Cadence-Level ABACAD / SRSRSR Vetting (ON vs OFF across P1..P4)
# ---------------------------------------------------------------------------
def evaluate_cadence_scans(
    star: str,
    specs_raw: list[np.ndarray],
    specs_zdm: list[np.ndarray],
    masks: list[np.ndarray],
    freqs_list: list[np.ndarray],
    dt_s: float,
    scan_scores: list[dict],
) -> tuple[list[dict], dict]:
    on_idx = (0, 2, 4)
    off_idx = (1, 3, 5)
    triggers: list[dict] = []

    p1_on = [scan_scores[i]["p1"] for i in on_idx]
    p1_off = [scan_scores[i]["p1"] for i in off_idx]
    best_on_i = int(np.argmax([x["best_z"] for x in p1_on]))
    f0_cand = p1_on[best_on_i]["best_f0_hz"]
    dm_cand = p1_on[best_on_i]["best_dm"]

    # Gate the 6-scan exact frequency FFT confirmation unless raw P1 exceeds 3-of-3 gate!
    if p1_on[best_on_i]["best_z"] >= P1_THRESH_3OF3:
        p1_on_at_f = [p1_z_at_frequency(specs_raw[i], specs_zdm[i], masks[i], freqs_list[i], dt_s, f0_cand, dm_cand) for i in on_idx]
        p1_off_at_f = [p1_z_at_frequency(specs_raw[i], specs_zdm[i], masks[i], freqs_list[i], dt_s, f0_cand, dm_cand) for i in off_idx]
        p1_on_sorted = sorted(p1_on_at_f, reverse=True)
        p1_off_f_max = max(p1_off_at_f)
        p1_off_glob_max = max(x["best_z"] for x in p1_off)
        p1_off_max = max(p1_off_f_max, p1_off_glob_max)
        p1_max_on = max(p1_on_at_f)
        p1_hit = (
            (p1_on_sorted[2] >= P1_THRESH_3OF3 or p1_on_sorted[1] >= P1_THRESH_2OF3)
            and (p1_off_f_max <= P1_OFF_AT_F_VETO)
            and (p1_max_on >= P1_ON_OFF_RATIO * max(p1_off_max, 1.0))
        )
    else:
        p1_on_sorted = sorted([x["best_z"] for x in p1_on], reverse=True)
        p1_off_max = max(x["best_z"] for x in p1_off)
        p1_max_on = p1_on_sorted[0]
        p1_hit = False

    if p1_hit:
        triggers.append({
            "star": star,
            "channel": "P1_PERIODIC_BEACON_FFT",
            "on_score": round(float(p1_on_sorted[1]), 3),
            "on_max_score": round(float(p1_max_on), 3),
            "off_max_score": round(float(p1_off_max), 3),
            "param_primary": f"f0={f0_cand:.3f} Hz",
            "param_secondary": f"DM={dm_cand:.2f} H={p1_on[best_on_i]['best_h']}",
        })

    p2_on = [scan_scores[i]["p2"] for i in on_idx]
    p2_off = [scan_scores[i]["p2"] for i in off_idx]
    p2_on_sorted = sorted([x["best_z"] for x in p2_on], reverse=True)
    p2_off_max = max(x["best_z"] for x in p2_off)
    p2_best_scan = p2_on[int(np.argmax([x["best_z"] for x in p2_on]))]
    p2_hit = (
        (p2_on_sorted[1] >= P2_THRESH_2OF3 or p2_on_sorted[0] >= P2_THRESH_1OF3)
        and (p2_off_max <= P2_OFF_VETO)
        and (p2_on_sorted[0] >= P2_ON_OFF_RATIO * max(p2_off_max, 1.0))
    )
    if p2_hit:
        triggers.append({
            "star": star,
            "channel": "P2_DISPERSED_ANTIDISPERSED_PULSE",
            "on_score": round(float(p2_on_sorted[0]), 3),
            "on_max_score": round(float(p2_on_sorted[0]), 3),
            "off_max_score": round(float(p2_off_max), 3),
            "param_primary": f"DM={p2_best_scan['best_dm']:+.2f} pc cm^-3",
            "param_secondary": f"W={p2_best_scan['best_w']} t={p2_best_scan['best_t_s']:.3f}s",
        })

    p3_on = [scan_scores[i]["p3"] for i in on_idx]
    p3_off = [scan_scores[i]["p3"] for i in off_idx]
    p3_on_sorted = sorted([x["best_z"] for x in p3_on], reverse=True)
    p3_off_max = max(x["best_z"] for x in p3_off)
    p3_best_scan = p3_on[int(np.argmax([x["best_z"] for x in p3_on]))]
    p3_hit = (
        (p3_on_sorted[1] >= P3_THRESH_2OF3 or p3_on_sorted[0] >= P3_THRESH_SINGLE)
        and (p3_off_max <= P3_OFF_VETO)
        and (p3_on_sorted[0] >= P3_ON_OFF_RATIO * max(p3_off_max, 1.0))
    )
    if p3_hit:
        triggers.append({
            "star": star,
            "channel": "P3_SUBBAND_DIGITAL_PACKET",
            "on_score": round(float(p3_on_sorted[0]), 3),
            "on_max_score": round(float(p3_on_sorted[0]), 3),
            "off_max_score": round(float(p3_off_max), 3),
            "param_primary": f"f={p3_best_scan['best_f_mhz']:.1f} MHz",
            "param_secondary": f"wt={p3_best_scan['best_wt']} wf={p3_best_scan['best_wf_mhz']} MHz",
        })

    p4_on = [scan_scores[i]["p4"] for i in on_idx]
    p4_off = [scan_scores[i]["p4"] for i in off_idx]
    p4_on_sorted = sorted([x["best_z"] for x in p4_on], reverse=True)
    p4_off_max = max(x["best_z"] for x in p4_off)
    p4_best_scan = p4_on[int(np.argmax([x["best_z"] for x in p4_on]))]
    p4_hit = (
        (p4_on_sorted[2] >= P4_THRESH_3OF3 or p4_on_sorted[1] >= P4_THRESH_2OF3)
        and (p4_off_max <= P4_OFF_VETO)
        and (p4_best_scan["n_active_slots"] >= P4_MIN_ACTIVE_SLOTS)
        and (p4_best_scan["half_band_agree"] >= P4_HALF_AGREE_MIN)
    )
    if p4_hit:
        triggers.append({
            "star": star,
            "channel": "P4_NONPERIODIC_CODED_PPM_TRAIN",
            "on_score": round(float(p4_on_sorted[1]), 3),
            "on_max_score": round(float(p4_on_sorted[0]), 3),
            "off_max_score": round(float(p4_off_max), 3),
            "param_primary": f"DM={p4_best_scan['best_dm']:+.2f} active={p4_best_scan['n_active_slots']}",
            "param_secondary": f"W={p4_best_scan['best_w']} half_agree={p4_best_scan['half_band_agree']}",
        })

    cl_on_max = max(scan_scores[i]["classical_snr"] for i in on_idx)
    cl_off_max = max(scan_scores[i]["classical_snr"] for i in off_idx)
    cl_on_2nd = sorted([scan_scores[i]["classical_snr"] for i in on_idx], reverse=True)[1]
    cl_hit = (cl_on_2nd >= CLASSICAL_THRESH) and (cl_off_max <= 6.0)

    summary_dict = {
        "p1_on_2nd": round(float(p1_on_sorted[1]), 3),
        "p1_on_max": round(float(p1_max_on), 3),
        "p1_off_max": round(float(p1_off_max), 3),
        "p1_best_f0_hz": round(float(f0_cand), 4),
        "p2_on_max": round(float(p2_on_sorted[0]), 3),
        "p2_on_2nd": round(float(p2_on_sorted[1]), 3),
        "p2_off_max": round(float(p2_off_max), 3),
        "p2_best_dm": round(float(p2_best_scan["best_dm"]), 2),
        "p3_on_max": round(float(p3_on_sorted[0]), 3),
        "p3_on_2nd": round(float(p3_on_sorted[1]), 3),
        "p3_off_max": round(float(p3_off_max), 3),
        "p3_best_f_mhz": round(float(p3_best_scan["best_f_mhz"]), 2),
        "p4_on_2nd": round(float(p4_on_sorted[1]), 3),
        "p4_on_max": round(float(p4_on_sorted[0]), 3),
        "p4_off_max": round(float(p4_off_max), 3),
        "p4_best_dm": round(float(p4_best_scan["best_dm"]), 2),
        "p4_half_agree": int(p4_best_scan["half_band_agree"]),
        "classical_on_max": round(float(cl_on_max), 3),
        "classical_off_max": round(float(cl_off_max), 3),
        "classical_hit": bool(cl_hit),
        "detected_channels": [t["channel"] for t in triggers],
    }
    return triggers, summary_dict


# ---------------------------------------------------------------------------
# Calibration + Per-Star Execution (Independent Process per Star)
# ---------------------------------------------------------------------------
def process_single_star(cad: dict, dry_run: bool = False) -> dict:
    star = cad["star"]
    ckpt_file = CKPT_DIR / f"{star}.json"
    if (not dry_run) and ckpt_file.exists():
        try:
            cached = json.loads(ckpt_file.read_text(encoding="utf-8"))
            if cached.get("star") == star and len(cached.get("scan_rows", [])) == 6:
                return cached
        except Exception:
            pass

    t0 = time.time()
    scans = cad["scans"]
    c0, c1, slice_t = int(cad["slice_c0"]), int(cad["slice_c1"]), int(cad["slice_t"])

    specs_raw: list[np.ndarray] = []
    specs_zdm: list[np.ndarray] = []
    masks: list[np.ndarray] = []
    freqs_list: list[np.ndarray] = []
    rfi_pcts: list[float] = []
    valid_bands_list: list[int] = []
    cl_pre_hp_list: list[float] = []
    rx_list: list[int] = []
    dt_s = 0.000349525333

    for s in scans:
        t_sc = time.time()
        raw, fch1, foff, tsamp, rx = stream_scan_slice(s, slice_t, c0, c1)
        dt_s = float(tsamp)
        clean = sanitize_and_downsample(raw, fch1, foff, c0)
        del raw
        sp = clean["spec"]
        bm = clean["band_mask"]
        specs_raw.append(sp)
        specs_zdm.append(_make_zdm_clean(sp, bm))
        masks.append(bm)
        freqs_list.append(clean["band_freqs_mhz"])
        rfi_pcts.append(clean["rfi_masked_pct"])
        valid_bands_list.append(clean["n_valid_bands"])
        cl_pre_hp_list.append(clean["classical_snr_pre_hp"])
        rx_list.append(rx)
        if dry_run or cad["telescope"] == "Parkes":
            print(f"    [{star} {s['role']}] streamed {rx/1e6:.1f} MB in {time.time()-t_sc:.1f}s (rfi={clean['rfi_masked_pct']:.2f}%)", flush=True)

    scan_scores = [score_single_scan(specs_raw[i], masks[i], freqs_list[i], dt_s) for i in range(6)]
    for i in range(6):
        scan_scores[i]["classical_snr"] = cl_pre_hp_list[i]
    triggers, cad_scores = evaluate_cadence_scans(star, specs_raw, specs_zdm, masks, freqs_list, dt_s, scan_scores)

    sefd = float(cad["sefd_jy"])
    bw_hz = float(cad["bw_mhz"]) * 1e6
    sigma_jy = sefd / math.sqrt(2.0 * bw_hz * dt_s)
    flux_8p5_jy = 8.5 * sigma_jy
    fluence_1samp_jyms = flux_8p5_jy * (dt_s * 1e3)
    dist_m = float(cad["dist_pc"]) * 3.085677581491367e16
    eirp_peak_gw = (4.0 * math.pi * dist_m * dist_m * flux_8p5_jy * 1e-26 * bw_hz) / 1e9
    e_iso_pulse_j = (eirp_peak_gw * 1e9) * dt_s

    mean_rfi_pct = float(np.mean(rfi_pcts))
    total_rx_mb = sum(rx_list) / 1e6

    scan_rows = []
    for i, s in enumerate(scans):
        sc = scan_scores[i]
        scan_rows.append({
            "star": star,
            "telescope": cad["telescope"],
            "role": s["role"],
            "on_off": s["on_off"],
            "rfi_masked_pct": round(rfi_pcts[i], 3),
            "n_valid_bands": int(valid_bands_list[i]),
            "p1_best_z": round(sc["p1"]["best_z"], 3),
            "p1_best_f0_hz": round(sc["p1"]["best_f0_hz"], 3),
            "p2_best_z": round(sc["p2"]["best_z"], 3),
            "p2_best_dm": round(sc["p2"]["best_dm"], 2),
            "p2_dm0_max_z": round(sc["p2"]["dm0_max_z"], 3),
            "p3_best_z": round(sc["p3"]["best_z"], 3),
            "p4_best_z": round(sc["p4"]["best_z"], 3),
            "p4_active_slots": int(sc["p4"]["n_active_slots"]),
            "classical_snr": round(sc["classical_snr"], 3),
            "rx_mb": round(rx_list[i] / 1e6, 2),
        })

    flagships = {"PROXCEN", "ALPHACEN", "HIP8102", "GJ699", "GJ411", "HIP114622", "HIP43587"}
    cutout = None
    if star in flagships or len(triggers) > 0:
        a1 = specs_raw[0].reshape(256, 128, 64).mean(axis=1).astype(np.float16)
        b1 = specs_raw[1].reshape(256, 128, 64).mean(axis=1).astype(np.float16)
        cutout = {"a1_256x64": a1, "b1_256x64": b1}

    summary_row = {
        "star": star,
        "common_name": cad["common_name"],
        "telescope": cad["telescope"],
        "band": cad["band"],
        "hemisphere": cad["hemisphere"],
        "sp_type": cad["sp_type"],
        "sp_class": cad["sp_class"],
        "cadence_id": cad["cadence_id"],
        "ra_deg": cad["ra_deg"],
        "dec_deg": cad["dec_deg"],
        "dist_pc": cad["dist_pc"],
        "n_exoplanets": cad["n_exoplanets"],
        "bw_mhz": cad["bw_mhz"],
        "dt_us": round(dt_s * 1e6, 3),
        "sefd_jy": sefd,
        "fluence_8p5sig_jyms": round(fluence_1samp_jyms, 5),
        "eirp_peak_gw": round(eirp_peak_gw, 4),
        "e_iso_pulse_j": round(e_iso_pulse_j, 4),
        "mean_rfi_pct": round(mean_rfi_pct, 3),
        "p1_on_2nd": cad_scores["p1_on_2nd"],
        "p1_off_max": cad_scores["p1_off_max"],
        "p2_on_max": cad_scores["p2_on_max"],
        "p2_off_max": cad_scores["p2_off_max"],
        "p2_best_dm": cad_scores["p2_best_dm"],
        "p3_on_max": cad_scores["p3_on_max"],
        "p3_off_max": cad_scores["p3_off_max"],
        "p4_on_2nd": cad_scores["p4_on_2nd"],
        "p4_off_max": cad_scores["p4_off_max"],
        "classical_on_max": cad_scores["classical_on_max"],
        "triggers": len(triggers),
        "detected_channels": ";".join(cad_scores["detected_channels"]),
        "elapsed_s": round(time.time() - t0, 2),
        "rx_mb": round(total_rx_mb, 2),
    }

    out = {"star": star, "summary_row": summary_row, "scan_rows": scan_rows, "triggers": triggers, "cutout": cutout}
    if not dry_run:
        CKPT_DIR.mkdir(parents=True, exist_ok=True)
        ckpt_file.write_text(
            json.dumps({"star": star, "summary_row": summary_row, "scan_rows": scan_rows, "triggers": triggers}, indent=2),
            encoding="utf-8",
        )
    del specs_raw, specs_zdm, masks
    gc.collect()
    return out


# ---------------------------------------------------------------------------
# Injection & Benchmark Suite (2 Physical-Core Workers, 64-Band Footprint)
# ---------------------------------------------------------------------------
def _sample_trial_params(
    band_freqs_mhz: np.ndarray,
    band_mask: np.ndarray,
    dt_s: float,
    suite: str,
    rng: np.random.Generator,
) -> dict:
    """Sample fixed star-locked signal parameters shared across A1/A2/A3 ON scans of one trial."""
    n_f = len(band_freqs_mhz)
    disp_span = _disp_span_s_per_dm(band_freqs_mhz)
    if suite == "P1_PERIODIC_BEACON_FFT":
        f0 = float(rng.uniform(7.5, 195.0))
        while any(abs(f0 - pf) < 1.5 for pf in (50.0, 60.0, 100.0, 120.0, 150.0, 180.0)):
            f0 = float(rng.uniform(7.5, 195.0))
        d_s = float(rng.choice([0.0, 16.0, 48.0]))
        return {
            "f0": f0,
            "dm": (d_s * dt_s) / disp_span if d_s != 0.0 else 0.0,
            "w_samp": int(rng.choice([1, 2])),
            "amp": float(rng.uniform(0.28, 0.42)),
        }
    if suite == "P2_DISPERSED_ANTIDISPERSED_PULSE":
        d_s = float(rng.choice([-1.0, 1.0]) * rng.uniform(24.0, 380.0))
        return {
            "dm": (d_s * dt_s) / disp_span,
            "w_samp": int(rng.choice([2, 4, 8])),
            "snr": float(rng.uniform(14.5, 22.0)),
        }
    if suite == "P3_SUBBAND_DIGITAL_PACKET":
        wf = int(rng.choice([2, 4]))
        b0 = 8
        for _ in range(20):
            cand_b0 = int(rng.integers(2, n_f - wf - 2))
            if int(band_mask[cand_b0 : cand_b0 + wf].sum()) >= wf:
                b0 = cand_b0
                break
        return {
            "wf": wf,
            "wt": int(rng.choice([4, 16, 64])),
            "b0": b0,
            "snr": float(rng.uniform(11.5, 18.0)),
        }
    if suite == "P4_NONPERIODIC_CODED_PPM_TRAIN":
        d_s = float(rng.choice(P4_D_SAMPLES))
        return {
            "dm": (d_s * dt_s) / disp_span,
            "w_samp": int(rng.choice([2, 4])),
            "n_pulses": int(rng.integers(16, 25)),
            "snr_per_pulse": float(rng.uniform(5.8, 7.8)),
        }
    return {}


def _inject_signal_into_spec(
    spec: np.ndarray,
    band_mask: np.ndarray,
    band_freqs_mhz: np.ndarray,
    dt_s: float,
    suite: str,
    rng: np.random.Generator,
    params: dict | None = None,
) -> dict:
    n_t, n_f = spec.shape
    f_ref = float(np.max(band_freqs_mhz))
    meta = {"dm": 0.0, "f0_hz": 0.0, "width_ms": 0.0}
    valid_cols = np.flatnonzero(band_mask)
    if valid_cols.size < 16:
        return meta
    if params is None:
        params = _sample_trial_params(band_freqs_mhz, band_mask, dt_s, suite, rng)

    if suite == "P1_PERIODIC_BEACON_FFT":
        f0 = params["f0"]
        dm = params["dm"]
        w_samp = params["w_samp"]
        amp_per_ch = params["amp"]
        period_samp = 1.0 / (f0 * dt_s)
        phase = float(rng.uniform(0.0, period_samp))
        centers = np.arange(phase, n_t - w_samp, period_samp)
        delays = np.rint((K_DM_COLD * dm * (band_freqs_mhz ** -2 - f_ref ** -2)) / dt_s).astype(np.int32)
        c_idx = np.rint(centers).astype(np.int32)
        for col in valid_cols:
            t_idx = c_idx + int(delays[col])
            t_idx = t_idx[(t_idx >= 0) & (t_idx < n_t - w_samp)]
            for k in range(w_samp):
                spec[t_idx + k, col] += amp_per_ch
        meta = {"dm": round(dm, 2), "f0_hz": round(f0, 3), "width_ms": round(w_samp * dt_s * 1e3, 3)}

    elif suite == "P2_DISPERSED_ANTIDISPERSED_PULSE":
        dm = params["dm"]
        w_samp = params["w_samp"]
        t0_samp = int(rng.integers(int(0.30 * n_t), int(0.70 * n_t)))
        amp_per_ch = params["snr"] / math.sqrt(float(valid_cols.size) * w_samp)
        delays = np.rint((K_DM_COLD * dm * (band_freqs_mhz ** -2 - f_ref ** -2)) / dt_s).astype(np.int32)
        for col in valid_cols:
            t_start = t0_samp + int(delays[col])
            t_end = min(n_t, t_start + w_samp)
            if t_start >= 0 and t_end > t_start:
                spec[max(0, t_start) : t_end, col] += amp_per_ch
        meta = {"dm": round(dm, 2), "f0_hz": 0.0, "width_ms": round(w_samp * dt_s * 1e3, 3)}

    elif suite == "P3_SUBBAND_DIGITAL_PACKET":
        wf = params["wf"]
        wt = params["wt"]
        b0 = params["b0"]
        t0_samp = int(rng.integers(128, n_t - wt - 128))
        amp_per_ch = params["snr"] / math.sqrt(float(wf * wt))
        spec[t0_samp : t0_samp + wt, b0 : b0 + wf] += amp_per_ch
        meta = {"dm": 0.0, "f0_hz": round(float(band_freqs_mhz[b0 + wf // 2]), 2), "width_ms": round(wt * dt_s * 1e3, 3)}

    elif suite == "P4_NONPERIODIC_CODED_PPM_TRAIN":
        dm = params["dm"]
        w_samp = params["w_samp"]
        n_pulses = params["n_pulses"]
        chosen_slots = rng.choice(P4_N_SLOTS - 2, size=n_pulses, replace=False) + 1
        slot_len = n_t // P4_N_SLOTS
        amp_per_ch = params["snr_per_pulse"] / math.sqrt(float(valid_cols.size) * w_samp)
        delays = np.rint((K_DM_COLD * dm * (band_freqs_mhz ** -2 - f_ref ** -2)) / dt_s).astype(np.int32)
        for s_idx in chosen_slots:
            t_local = int(rng.integers(16, slot_len - w_samp - 16))
            t0_p = s_idx * slot_len + t_local
            for col in valid_cols:
                ts_c = t0_p + int(delays[col])
                if 0 <= ts_c < n_t - w_samp:
                    spec[ts_c : ts_c + w_samp, col] += amp_per_ch
        meta = {"dm": round(dm, 2), "f0_hz": 0.0, "width_ms": round(w_samp * dt_s * 1e3, 3)}

    return meta


def _bench_chunk_worker(args_tuple: tuple) -> list[dict]:
    """Run n_chunk trials for ALL 5 suites on ONE homogeneous bootstrapped real-OFF noise pool."""
    worker_id, n_chunk, suites, band_freqs_ref, dt_ref, real_noise_off_template, seed = args_tuple
    rng = np.random.default_rng(seed)
    mask = np.ones(N_BANDS, dtype=bool)
    mask[:2] = False
    mask[-2:] = False

    noise_pool_size = 10
    if real_noise_off_template is not None:
        # Select empirical receiver-noise columns free of >7-sigma satellite bursts, then bootstrap with replacement
        # across time per channel so both heavy tails AND true 1/sqrt(N_TIME) DC noise variance are preserved identically!
        col_max = np.max(np.abs(real_noise_off_template), axis=0)
        clean_cols = np.flatnonzero((col_max > 0.1) & (col_max <= 7.0))
        if clean_cols.size < 16:
            noise_pool = [rng.normal(0.0, 1.0, size=(N_TIME, N_BANDS)).astype(np.float32) for _ in range(noise_pool_size)]
        else:
            noise_pool = []
            for _ in range(noise_pool_size):
                arr = np.empty((N_TIME, N_BANDS), dtype=np.float32)
                src_cols = rng.choice(clean_cols, size=N_BANDS, replace=True)
                for j in range(N_BANDS):
                    t_boot = rng.integers(0, N_TIME, size=N_TIME)
                    arr[:, j] = real_noise_off_template[t_boot, src_cols[j]]
                noise_pool.append(arr)
    else:
        noise_pool = [rng.normal(0.0, 1.0, size=(N_TIME, N_BANDS)).astype(np.float32) for _ in range(noise_pool_size)]

    for arr in noise_pool:
        arr[:, ~mask] = 0.0
    noise_pool_zdm = [_make_zdm_clean(arr, mask) for arr in noise_pool]
    base_scores = [score_single_scan(arr, mask, band_freqs_ref, dt_ref) for arr in noise_pool]

    out_rows: list[dict] = []
    for s_idx, suite in enumerate(suites):
        for t_i in range(n_chunk):
            tid = s_idx * (n_chunk * 2) + worker_id * n_chunk + t_i + 1
            idxs = rng.choice(noise_pool_size, size=6, replace=False)
            specs_raw = [noise_pool[i] for i in idxs]
            specs_zdm = [noise_pool_zdm[i] for i in idxs]
            masks = [mask] * 6
            freqs_l = [band_freqs_ref] * 6
            sc_list = [base_scores[i] for i in idxs]

            meta = {"dm": 0.0, "f0_hz": 0.0, "width_ms": 0.0}
            if suite != "NULL_NOISE_FPR":
                trial_params = _sample_trial_params(band_freqs_ref, mask, dt_ref, suite, rng)
                n_on_inject = 3 if suite in ("P1_PERIODIC_BEACON_FFT", "P4_NONPERIODIC_CODED_PPM_TRAIN") else int(rng.choice([2, 3]))
                inject_slots = rng.choice([0, 2, 4], size=n_on_inject, replace=False)
                for slot in inject_slots:
                    sp_inj = specs_raw[slot].copy()
                    meta = _inject_signal_into_spec(sp_inj, mask, band_freqs_ref, dt_ref, suite, rng, trial_params)
                    specs_raw[slot] = sp_inj
                    specs_zdm[slot] = _make_zdm_clean(sp_inj, mask)
                    sc_list[slot] = score_single_scan(sp_inj, mask, band_freqs_ref, dt_ref)

            triggers, cad_scores = evaluate_cadence_scans("BENCH", specs_raw, specs_zdm, masks, freqs_l, dt_ref, sc_list)
            chans = set(cad_scores["detected_channels"])
            out_rows.append({
                "trial_id": tid,
                "suite": suite,
                "truth_on": 0 if suite == "NULL_NOISE_FPR" else 1,
                "detected_any": 1 if len(triggers) > 0 else 0,
                "detected_own": 1 if (suite != "NULL_NOISE_FPR" and suite in chans) else 0,
                "detected_p1": 1 if "P1_PERIODIC_BEACON_FFT" in chans else 0,
                "detected_p2": 1 if "P2_DISPERSED_ANTIDISPERSED_PULSE" in chans else 0,
                "detected_p3": 1 if "P3_SUBBAND_DIGITAL_PACKET" in chans else 0,
                "detected_p4": 1 if "P4_NONPERIODIC_CODED_PPM_TRAIN" in chans else 0,
                "detected_classical": 1 if cad_scores["classical_hit"] else 0,
                "p1_score": cad_scores["p1_on_2nd"],
                "p2_score": cad_scores["p2_on_max"],
                "p3_score": cad_scores["p3_on_max"],
                "p4_score": cad_scores["p4_on_2nd"],
                "classical_snr": cad_scores["classical_on_max"],
                "injected_dm": meta["dm"],
                "injected_f0_hz": meta["f0_hz"],
                "injected_width_ms": meta["width_ms"],
            })
    return out_rows


def run_benchmark(
    band_freqs_ref: np.ndarray,
    dt_ref: float,
    real_noise_off_template: np.ndarray | None,
    n_per_suite: int = 400,
    seed: int = 20261130,
) -> tuple[list[dict], dict]:
    suites = [
        "P1_PERIODIC_BEACON_FFT",
        "P2_DISPERSED_ANTIDISPERSED_PULSE",
        "P3_SUBBAND_DIGITAL_PACKET",
        "P4_NONPERIODIC_CODED_PPM_TRAIN",
        "NULL_NOISE_FPR",
    ]
    t0_bench = time.time()
    n_workers = 2  # Matches 2 physical CPU cores -> zero L3 cache/DRAM thrashing
    n_chunk = n_per_suite // n_workers
    tasks = [
        (wid, n_chunk, suites, band_freqs_ref, dt_ref, real_noise_off_template, seed + wid * 1009)
        for wid in range(n_workers)
    ]
    trials_out: list[dict] = []
    with ProcessPoolExecutor(max_workers=n_workers) as ex:
        for rows in ex.map(_bench_chunk_worker, tasks):
            trials_out.extend(rows)
    for idx, r in enumerate(trials_out, 1):
        r["trial_id"] = idx
    for suite in suites:
        rows = [r for r in trials_out if r["suite"] == suite]
        if suite == "NULL_NOISE_FPR":
            rate = 100.0 * sum(r["detected_any"] for r in rows) / len(rows)
            print(f"  [Benchmark] {suite:32s}: FPR={rate:.2f}% ({sum(r['detected_any'] for r in rows)}/{len(rows)}) Classical={100*sum(r['detected_classical'] for r in rows)/len(rows):.2f}%", flush=True)
        else:
            rate = 100.0 * sum(r["detected_own"] for r in rows) / len(rows)
            any_rate = 100.0 * sum(r["detected_any"] for r in rows) / len(rows)
            cl_rate = 100.0 * sum(r["detected_classical"] for r in rows) / len(rows)
            print(f"  [Benchmark] {suite:32s}: own={rate:.2f}% any={any_rate:.2f}% Classical_18s={cl_rate:.2f}%", flush=True)

    summary = {}
    for suite in suites:
        sub = [r for r in trials_out if r["suite"] == suite]
        if suite == "NULL_NOISE_FPR":
            summary[suite] = {
                "n": len(sub),
                "fpr_pct": round(100.0 * sum(r["detected_any"] for r in sub) / len(sub), 3),
                "classical_fpr_pct": round(100.0 * sum(r["detected_classical"] for r in sub) / len(sub), 3),
            }
        else:
            summary[suite] = {
                "n": len(sub),
                "recall_own_pct": round(100.0 * sum(r["detected_own"] for r in sub) / len(sub), 3),
                "recall_any_pct": round(100.0 * sum(r["detected_any"] for r in sub) / len(sub), 3),
                "classical_18s_recall_pct": round(100.0 * sum(r["detected_classical"] for r in sub) / len(sub), 3),
            }
    summary["mean_signal_recall_pct"] = round(
        float(np.mean([summary[s]["recall_own_pct"] for s in suites[:-1]])), 3
    )
    summary["elapsed_s"] = round(time.time() - t0_bench, 2)
    return trials_out, summary


def main() -> int:
    parser = argparse.ArgumentParser(description="Spor N23 Sub-Millisecond Wideband Radio-SETI Analyzer")
    parser.add_argument("--dry-run", action="store_true", help="Stream 2 stars (1 Parkes + 1 GBT = 12 scans) + 400 mini benchmark trials")
    parser.add_argument("--star-workers", type=int, default=4, help="Parallel OS processes across stars (default: 4)")
    args = parser.parse_args()

    t_start = time.time()
    RES.mkdir(parents=True, exist_ok=True)
    if not args.dry_run:
        CKPT_DIR.mkdir(parents=True, exist_ok=True)

    man = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    cadences = man["cadences"]
    if args.dry_run:
        parkes_1 = [c for c in cadences if c["telescope"] == "Parkes"][:1]
        gbt_1 = [c for c in cadences if c["telescope"] == "GBT"][:1]
        cadences = parkes_1 + gbt_1
        n_bench = 80
        prefix = "dry_"
    else:
        n_bench = 400
        prefix = ""

    print(
        f"[N23 Analyzer] Mode={'DRY-RUN' if args.dry_run else 'PRODUCTION'} stars={len(cadences)} "
        f"scans={len(cadences)*6} star_workers={args.star_workers} bands={N_BANDS} (process-isolated libhdf5)",
        flush=True,
    )

    all_summaries: list[dict] = []
    all_scans: list[dict] = []
    all_triggers: list[dict] = []
    cutouts_dict: dict[str, np.ndarray] = {}

    star_outs: list[dict] = []
    with ProcessPoolExecutor(max_workers=max(1, min(args.star_workers, len(cadences)))) as ex:
        futs = {ex.submit(process_single_star, c, args.dry_run): idx for idx, c in enumerate(cadences)}
        for done_cnt, fut in enumerate(as_completed(futs), 1):
            out = fut.result()
            star_outs.append(out)
            sr = out["summary_row"]
            print(
                f"  [{done_cnt:02d}/{len(cadences)}] {sr['star']:10s} ({sr['telescope']:6s}) "
                f"rfi={sr['mean_rfi_pct']:.2f}% P1={sr['p1_on_2nd']:.2f}/{sr['p1_off_max']:.2f} "
                f"P2={sr['p2_on_max']:.2f}/{sr['p2_off_max']:.2f} P3={sr['p3_on_max']:.2f}/{sr['p3_off_max']:.2f} "
                f"P4={sr['p4_on_2nd']:.2f}/{sr['p4_off_max']:.2f} cl={sr['classical_on_max']:.2f} "
                f"trig={sr['triggers']} rx={sr['rx_mb']:.1f}MB ({sr['elapsed_s']:.1f}s)",
                flush=True,
            )

    order_map = {c["star"]: i for i, c in enumerate(cadences)}
    star_outs.sort(key=lambda o: order_map[o["star"]])

    for out in star_outs:
        all_summaries.append(out["summary_row"])
        all_scans.extend(out["scan_rows"])
        all_triggers.extend(out["triggers"])
        if out.get("cutout"):
            for k, v in out["cutout"].items():
                cutouts_dict[f"{out['star']}_{k}"] = v

    gbt_ref = next(c for c in cadences if c["telescope"] == "GBT")
    raw_ref, fch1_r, foff_r, dt_r, _ = stream_scan_slice(
        gbt_ref["scans"][5], int(gbt_ref["slice_t"]), int(gbt_ref["slice_c0"]), int(gbt_ref["slice_c1"])
    )
    clean_ref = sanitize_and_downsample(raw_ref, fch1_r, foff_r, int(gbt_ref["slice_c0"]))
    del raw_ref
    print(f"[N23 Benchmark] Running {n_bench*5} real-noise trials ({n_bench} x 5 suites) across 2 physical CPU workers...", flush=True)
    bench_trials, bench_summary = run_benchmark(
        clean_ref["band_freqs_mhz"], dt_r, clean_ref["spec"], n_per_suite=n_bench
    )

    for s_name, suite_tag in [("SYN_P2_DISP", "P2_DISPERSED_ANTIDISPERSED_PULSE"), ("SYN_P4_PPM", "P4_NONPERIODIC_CODED_PPM_TRAIN")]:
        sp_syn = clean_ref["spec"].copy()
        _inject_signal_into_spec(sp_syn, clean_ref["band_mask"], clean_ref["band_freqs_mhz"], dt_r, suite_tag, np.random.default_rng(77))
        cutouts_dict[s_name] = sp_syn.reshape(256, 128, 64).mean(axis=1).astype(np.float16)

    del clean_ref
    gc.collect()

    def write_csv(path: Path, rows: list[dict], fieldnames: list[str]) -> None:
        with open(path, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=fieldnames)
            w.writeheader()
            for r in rows:
                w.writerow(r)

    write_csv(RES / f"{prefix}N23_CADENCE_SUMMARY.csv", all_summaries, list(all_summaries[0].keys()))
    write_csv(RES / f"{prefix}N23_SCAN_DIAGNOSTICS.csv", all_scans, list(all_scans[0].keys()))
    write_csv(
        RES / f"{prefix}N23_TRIGGER_LOG.csv",
        all_triggers,
        ["star", "channel", "on_score", "on_max_score", "off_max_score", "param_primary", "param_secondary"],
    )
    write_csv(RES / f"{prefix}N23_SUBMS_BENCHMARK_TRIALS.csv", bench_trials, list(bench_trials[0].keys()))

    npz_path = RES / f"{prefix}n23_cutouts.npz"
    np.savez_compressed(npz_path, **cutouts_dict)

    summary_json = {
        "campaign": man["campaign"],
        "mode": "dry_run" if args.dry_run else "production",
        "completed_utc": datetime.now(timezone.utc).isoformat(),
        "elapsed_s": round(time.time() - t_start, 2),
        "stars_analyzed": len(all_summaries),
        "scans_analyzed": len(all_scans),
        "raw_pixels_analyzed": len(all_scans) * N_TIME * N_CHANS_RAW,
        "triggers_total": len(all_triggers),
        "classical_triggers_total": sum(
            1
            for r in all_summaries
            if r["classical_on_max"] >= CLASSICAL_THRESH
            and max(x["classical_snr"] for x in all_scans if x["star"] == r["star"] and x["on_off"] == "OFF") <= 6.0
        ),
        "total_rx_gib": round(sum(r["rx_mb"] for r in all_summaries) / 1024.0, 3),
        "cutouts_mb": round(npz_path.stat().st_size / 1e6, 3),
        "benchmark": bench_summary,
    }
    (RES / f"{prefix}N23_SUBMS_SUMMARY.json").write_text(json.dumps(summary_json, indent=2), encoding="utf-8")
    print(
        f"[N23 DONE] mode={summary_json['mode']} stars={summary_json['stars_analyzed']} "
        f"scans={summary_json['scans_analyzed']} triggers={summary_json['triggers_total']} "
        f"mean_recall={bench_summary['mean_signal_recall_pct']:.2f}% NULL_FPR={bench_summary['NULL_NOISE_FPR']['fpr_pct']:.2f}% "
        f"in {summary_json['elapsed_s']:.1f}s.",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
