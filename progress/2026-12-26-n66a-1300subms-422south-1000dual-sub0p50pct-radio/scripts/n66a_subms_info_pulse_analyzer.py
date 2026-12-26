#!/usr/bin/env python3
"""Spor N66A — 1,300-Star (265.75B Pixels, 422 South dec<0 deg, 1,000+ Dual-Regime) Sub-Millisecond Information-Bearing Pulse &
Periodic Beacon Radio-SETI Analyzer (110 Untouched GBT C/X Stars -> Sub-0.25% All-Sky, 400+ Exo & 400+ C/X).

Streams 110 sub-ms-untouched North GBT C/X stars (660 ABACAD scans, dt = 349.525 us,
BW = 375.0 MHz = 22,145,925,120 new raw pixels -> 171,127,603,200 cumulative raw pixels across
830 stars / 5,100 scans) strictly in RAM via chunk-prefetched HTTP/HTTPS Range requests
(OrderedDict LRU-1024, block_sz=524288; zero HDF5 disk files).

Unified 64-Subband Architecture identical to Spor N23 / N27 / N29 / N32 / N33 / N35 / N37 / N45 / N48:
  - P1_PERIODIC_BEACON_FFT: Wilson-Hilferty harmonic-summed wideband FFT (0.5 - 1,000 Hz)
  - P2_DISPERSED_ANTIDISPERSED_PULSE: Eatough Zero-DM cleaned 8x8 subband tree dedispersion (+ & -)
  - P3_SUBBAND_DIGITAL_PACKET: Localized 2D telemetry burst detector (1.4 - 22.4 ms x 5.86 - 46.9 MHz)
  - P4_NONPERIODIC_CODED_PPM_TRAIN: Dispersed aperiodic coded PPM / sparse multi-pulse information train
  - CLASSICAL_18S: Integrated ~11.45 s total spectrum narrowband comparator

Benchmark: 2,000 authentic multi-band OFF-noise trials (400 x {P1, P2, P3, P4, NULL_NOISE_FPR}).
"""
from __future__ import annotations

import os

os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")
os.environ.setdefault("NUMEXPR_NUM_THREADS", "1")

import argparse
import bisect
import csv
import gc
import http.client
import io
import json
import math
import shutil
import socket
import sys
import threading
import time
import urllib.parse
from collections import Counter, OrderedDict
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

_orig_getaddrinfo = socket.getaddrinfo


def _ipv4_only(*a, **k):
    res = _orig_getaddrinfo(*a, **k)
    return [r for r in res if r[0] == socket.AF_INET] or res


socket.getaddrinfo = _ipv4_only

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
WS = ROOT / "analysis_workspace/work_n66a_20261226_1300subms_422south_1000dual_sub0p50pct_radio"
INP = ROOT / "inputs_n66a_20261226"
RES = WS / "results"
MANIFEST_PATH = INP / "n66a_100star_1300subms_422south_1000dual_manifest.json"
PYDEPS_N10 = ROOT / "analysis_workspace/work_n10_20261127_bl_radio_blindspot_abacad/pydeps"
if str(PYDEPS_N10) not in sys.path:
    sys.path.insert(0, str(PYDEPS_N10))

import hdf5plugin  # noqa: E402,F401
import h5py  # noqa: E402
import numpy as np  # noqa: E402

N_TIME = 32768
N_CHANS_RAW = 1024
DOWNSAMPLE_F = 16
N_BANDS = N_CHANS_RAW // DOWNSAMPLE_F
N_SUBBANDS = 8
K_DM_COLD = 4148.808

# Blind-locked thresholds identical to Spor N23 - N48
P1_D_SAMPLES = (0.0, 16.0, 48.0)
P1_HARMONICS = (1, 2, 4, 8, 16)
P1_THRESH_3OF3 = 6.0
P1_THRESH_2OF3 = 7.0
P1_OFF_AT_F_VETO = 6.2
P1_ON_OFF_RATIO = 1.40

P2_BOXCARS_2X = (1, 2, 4, 8)
P2_D_COARSE = (-384, -256, -128, 0, 128, 256, 384)
P2_D_FINE = (-56, -48, -40, -32, -24, -16, -8, 0, 8, 16, 24, 32, 40, 48, 56)
P2_MIN_ABS_D = 16
P2_THRESH_2OF3 = 6.8
P2_THRESH_1OF3 = 8.4
P2_OFF_VETO = 6.5
P2_ON_OFF_RATIO = 1.30

P3_T_WIDTHS = (4, 16, 64)
P3_F_WIDTHS = (1, 2, 4, 8)
P3_THRESH_2OF3 = 7.2
P3_THRESH_SINGLE = 8.8
P3_OFF_VETO = 6.6
P3_ON_OFF_RATIO = 1.30
P3_OUTBAND_MAX_RATIO = 0.35

P4_N_SLOTS = 64
P4_TOP_K = 12
P4_WIDTHS_2X = (1, 2)
P4_D_SAMPLES = (-64.0, -32.0, -16.0, 16.0, 32.0, 64.0)
P4_THRESH_2OF3 = 6.5
P4_THRESH_3OF3 = 5.6
P4_OFF_VETO = 5.2
P4_MIN_ACTIVE_SLOTS = 5
P4_HALF_AGREE_MIN = 4

CLASSICAL_THRESH = 10.0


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
    rng = np.random.default_rng(20261213)
    n_mc = 4000
    slot_len_2x = (N_TIME // 2) // P4_N_SLOTS
    table = {}
    for w2x in P4_WIDTHS_2X:
        n_per_slot = slot_len_2x // w2x
        smax = _norm_ppf_approx(np.clip(rng.random((n_mc, P4_N_SLOTS)) ** (1.0 / float(n_per_slot)), 1e-12, 1.0 - 1e-12))
        mu_slot = float(np.mean(smax))
        sig_slot = max(0.05, float(np.std(smax)))
        topk_means = np.mean(np.sort(smax, axis=1)[:, -P4_TOP_K:], axis=1)
        table[w2x] = (mu_slot, sig_slot, float(np.mean(topk_means)), float(np.std(topk_means)))
    return table


P4_NULL_TABLE = _build_p4_null_table()


def normalize_bl_url(u: str) -> str:
    s = str(u or "").strip()
    if s.startswith("http://bldata.berkeley.edu"):
        return "https://" + s[len("http://"):]
    return s


class KeepAliveRangeFile(io.RawIOBase):
    """Persistent HTTP/HTTPS Keep-Alive reader with chunk prefetch & OrderedDict LRU-1024."""

    def __init__(self, url: str, timeout: int = 45, block_sz: int = 524288, max_cache: int = 1024) -> None:
        url = normalize_bl_url(url)
        p = urllib.parse.urlparse(url)
        self.scheme = p.scheme or "https"
        self.host = p.netloc
        self.path = p.path + ("?" + p.query if p.query else "")
        self.timeout = timeout
        self.conn = None
        for att in range(1, 8):
            try:
                self.conn = self._make_conn()
                self.conn.request("HEAD", self.path, headers={"User-Agent": "SETIsearch-N66A/1.0"})
                r = self.conn.getresponse()
                r.read()
                if r.status != 200:
                    raise IOError(f"HEAD HTTP {r.status} on {url}")
                self.size = int(r.getheader("Content-Length") or 0)
                break
            except Exception:
                self._close_conn()
                if att == 7:
                    raise
                time.sleep(min(2 * att, 10))
        self.pos = 0
        self.bytes_read = 0
        self.n_reqs = 0
        self._cache: OrderedDict[int, bytes] = OrderedDict()
        self.block_sz = int(block_sz)
        self.max_cache = int(max_cache)
        self._pf_starts: list[int] = []
        self._pf_spans: list[tuple[int, int, bytes]] = []
        self._pf_lock = threading.Lock()

    def _make_conn(self):
        if self.scheme == "http":
            return http.client.HTTPConnection(self.host, timeout=self.timeout)
        return http.client.HTTPSConnection(self.host, timeout=self.timeout)

    def _close_conn(self) -> None:
        try:
            if self.conn is not None:
                self.conn.close()
        except Exception:
            pass
        self.conn = None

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
        for att in range(1, 8):
            try:
                if self.conn is None:
                    self.conn = self._make_conn()
                self.conn.request(
                    "GET",
                    self.path,
                    headers={"Range": f"bytes={lo}-{hi}", "User-Agent": "SETIsearch-N66A/1.0"},
                )
                r = self.conn.getresponse()
                buf = r.read()
                if r.status not in (200, 206):
                    raise IOError(f"HTTP {r.status}")
                self.bytes_read += len(buf)
                self.n_reqs += 1
                return buf
            except Exception:
                self._close_conn()
                time.sleep(min(2 * att, 10))
        raise IOError(f"Failed Range {lo}-{hi} on {self.path}")

    def prefetch_exact_ranges(self, ranges: list[tuple[int, int]], workers: int = 6) -> None:
        if not ranges:
            return
        sr = sorted((max(0, int(lo)), min(self.size - 1, int(hi))) for lo, hi in ranges if hi >= lo)
        merged: list[tuple[int, int]] = []
        for lo, hi in sr:
            if merged and lo <= merged[-1][1] + 16384:
                merged[-1] = (merged[-1][0], max(merged[-1][1], hi))
            else:
                merged.append((lo, hi))

        tls = threading.local()

        def _fetch_span(span: tuple[int, int]) -> tuple[int, int, bytes]:
            lo, hi = span
            for att in range(1, 8):
                conn = getattr(tls, "conn", None)
                try:
                    if conn is None:
                        conn = self._make_conn()
                        tls.conn = conn
                    conn.request(
                        "GET",
                        self.path,
                        headers={"Range": f"bytes={lo}-{hi}", "User-Agent": "SETIsearch-N66A/1.0"},
                    )
                    r = conn.getresponse()
                    data = r.read()
                    if r.status not in (200, 206):
                        raise IOError(f"Prefetch HTTP {r.status}")
                    with self._pf_lock:
                        self.bytes_read += len(data)
                        self.n_reqs += 1
                    return (lo, hi, data)
                except Exception:
                    try:
                        if conn is not None:
                            conn.close()
                    except Exception:
                        pass
                    tls.conn = None
                    time.sleep(0.4 * att)
            raise IOError(f"Prefetch failed {lo}-{hi} on {self.path}")

        with ThreadPoolExecutor(max_workers=workers) as ex:
            spans = list(ex.map(_fetch_span, merged))
        self._pf_spans = sorted(spans, key=lambda s: s[0])
        self._pf_starts = [s[0] for s in self._pf_spans]

    def read(self, size: int = -1) -> bytes:
        if size is None or size < 0:
            size = max(0, self.size - self.pos)
        if self.pos >= self.size or size == 0:
            return b""
        end = min(self.size, self.pos + size)
        out = bytearray()
        cur = self.pos
        while cur < end:
            if self._pf_starts:
                idx = bisect.bisect_right(self._pf_starts, cur) - 1
                if idx >= 0:
                    p_lo, p_hi, p_data = self._pf_spans[idx]
                    if p_lo <= cur <= p_hi:
                        off = cur - p_lo
                        take = min(p_hi - cur + 1, end - cur)
                        if take > 0:
                            out.extend(p_data[off : off + take])
                            cur += take
                            continue
            blk = cur // self.block_sz
            if blk in self._cache:
                self._cache.move_to_end(blk)
            else:
                lo = blk * self.block_sz
                hi = min(self.size - 1, lo + self.block_sz - 1)
                if len(self._cache) >= self.max_cache:
                    self._cache.popitem(last=False)
                self._cache[blk] = self._get(lo, hi)
            bdata = self._cache[blk]
            off = cur - blk * self.block_sz
            take = min(len(bdata) - off, end - cur)
            if take <= 0:
                break
            out.extend(bdata[off : off + take])
            cur += take
        self.pos = cur
        return bytes(out)

    def readinto(self, b) -> int:
        d = self.read(len(b))
        n = len(d)
        b[:n] = d
        return n

    def close(self) -> None:
        self._pf_spans.clear()
        self._pf_starts.clear()
        self._close_conn()
        super().close()


def stream_scan_window(scan: dict, slice_t: int, c0: int, c1: int, t0_s: float = 0.0) -> tuple[np.ndarray, float, float, float, int, int]:
    """Stream any 32768-sample window starting at ~t0_s (SINGLE_SLICE_1024 or PER_NODE_PAIR_2X512)."""
    def _stream_single(url: str, t_sz: int, ch0: int, ch1: int) -> tuple[np.ndarray, float, float, float, int]:
        last_err = None
        for att in range(1, 8):
            rf = None
            try:
                rf = KeepAliveRangeFile(url, timeout=45, block_sz=524288)
                with h5py.File(rf, "r") as hf:
                    ds = hf["data"]
                    at = dict(ds.attrs)
                    fch1 = float(at["fch1"])
                    foff = float(at["foff"])
                    tsamp = float(at["tsamp"])
                    n_tot_t = int(ds.shape[0])
                    t0_idx = max(0, min(n_tot_t - t_sz, int(round(t0_s / tsamp)))) if t0_s > 0.0 else 0
                    t1_idx = t0_idx + t_sz
                    chunks = ds.chunks or (2048, 1, 512)
                    if ds.ndim == 3 and len(chunks) == 3:
                        t_step, c_step = int(chunks[0]), int(chunks[2])
                        t_lo_c = (t0_idx // t_step) * t_step
                        ranges = []
                        for t_cs in range(t_lo_c, t1_idx, t_step):
                            for c_cs in range((ch0 // c_step) * c_step, ch1, c_step):
                                ci = ds.id.get_chunk_info_by_coord((t_cs, 0, c_cs))
                                if int(ci.size) > 0:
                                    ranges.append((int(ci.byte_offset), int(ci.byte_offset) + int(ci.size) - 1))
                        if ranges:
                            rf.prefetch_exact_ranges(ranges, workers=6)
                    arr = np.asarray(ds[t0_idx:t1_idx, 0, ch0:ch1] if ds.ndim == 3 else ds[t0_idx:t1_idx, ch0:ch1], dtype=np.float32)
                return arr, fch1, foff, tsamp, rf.bytes_read
            except Exception as exc:
                last_err = exc
                time.sleep(min(2 * att, 12))
            finally:
                if rf is not None:
                    try:
                        rf.close()
                    except Exception:
                        pass
        raise RuntimeError(f"Failed streaming {url}: {last_err}")

    layout = scan.get("layout", "SINGLE_SLICE_1024")
    if layout == "PER_NODE_PAIR_2X512":
        arr_hi, fch1_hi, foff_hi, tsamp_hi, rx_hi = _stream_single(scan["url_hi"], slice_t, 0, 512)
        arr_lo, _, _, _, rx_lo = _stream_single(scan["url_lo"], slice_t, 0, 512)
        arr = np.concatenate([arr_hi, arr_lo], axis=1)
        return arr, fch1_hi, foff_hi, tsamp_hi, (rx_hi + rx_lo), 0
    sc0 = int(scan.get("slice_c0", c0))
    sc1 = int(scan.get("slice_c1", c1))
    arr, fch1, foff, tsamp, rx = _stream_single(scan["url"], slice_t, sc0, sc1)
    return arr, fch1, foff, tsamp, rx, sc0


def stream_scan_slice(scan: dict, slice_t: int, c0: int, c1: int) -> tuple[np.ndarray, float, float, float, int, int]:
    return stream_scan_window(scan, slice_t, c0, c1, t0_s=0.0)


def _disp_span_s_per_dm(band_freqs_mhz: np.ndarray) -> float:
    f_min = float(np.min(band_freqs_mhz))
    f_max = float(np.max(band_freqs_mhz))
    return K_DM_COLD * (f_min ** -2 - f_max ** -2)


def sanitize_and_downsample(raw: np.ndarray, fch1: float, foff: float, c0: int) -> dict:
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

    collapsed_pre_hp = np.mean(spec_64, axis=0) * math.sqrt(float(t_len))
    c_vals = collapsed_pre_hp[good_b]
    if c_vals.size >= 16:
        c_med = float(np.median(c_vals))
        c_rms = float(np.median(np.abs(c_vals - c_med))) * 1.4826022
        classical_snr_pre_hp = float(np.max(np.abs((c_vals - c_med) / c_rms))) if c_rms > 1e-6 else 0.0
    else:
        classical_snr_pre_hp = 0.0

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
    n_ok = max(1, int(band_mask.sum()))
    cm = np.sum(spec, axis=1, keepdims=True) / np.float32(n_ok)
    sp_zdm = np.clip(spec - cm, -5.5, 5.5)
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
        elif 0 < sh < n_t:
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
        elif 0 < sh < n_t:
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


def evaluate_p1_periodic(spec_raw: np.ndarray, spec_zdm: np.ndarray, band_mask: np.ndarray, band_freqs_mhz: np.ndarray, dt_s: float) -> dict:
    n_t = spec_raw.shape[0]
    df_hz = 1.0 / (n_t * dt_s)
    freqs = np.fft.rfftfreq(n_t, d=dt_s)
    valid_fft = (freqs >= 0.5) & (freqs <= 1000.0)
    for pf in (50.0, 60.0, 100.0, 120.0, 150.0, 180.0, 200.0, 240.0, 300.0):
        valid_fft &= (np.abs(freqs - pf) > 0.35)

    disp_span = _disp_span_s_per_dm(band_freqs_mhz)
    best_z, best_f0, best_h, best_dm = -1e9, 0.0, 1, 0.0
    spec_clip0 = np.clip(spec_raw, -6.0, 6.0)
    spec_clip0[:, ~band_mask] = 0.0

    for d_samp in P1_D_SAMPLES:
        dm = (d_samp * dt_s) / disp_span if d_samp != 0.0 else 0.0
        sp_use = spec_clip0 if d_samp == 0.0 else spec_zdm
        ts = _dedisperse_bands(sp_use, band_mask, band_freqs_mhz, dm, dt_s)
        pwr = np.abs(np.fft.rfft(ts - np.median(ts))) ** 2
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
                best_z, best_f0, best_h, best_dm = zv, float(freqs[ks[imax]]), H, dm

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
    n_t, n_f = spec_zdm.shape
    bands_per_sub = n_f // N_SUBBANDS
    disp_span = _disp_span_s_per_dm(band_freqs_mhz)
    sub_freqs = np.array([float(np.max(band_freqs_mhz[s * bands_per_sub : (s + 1) * bands_per_sub])) for s in range(N_SUBBANDS)])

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

    best_z, best_dm, best_d_samp, best_t_idx, best_w = -1e9, 0.0, 0, 0, 2
    inv_sqrts = {w: np.float32(1.0 / math.sqrt(w)) for w in P2_BOXCARS_2X}
    cs = np.empty(n_t2 + 1, dtype=np.float32)
    cs[0] = 0.0

    for d_c in P2_D_COARSE:
        dm_c = (float(d_c) * dt_s) / disp_span
        sub8 = np.zeros((n_t2, N_SUBBANDS), dtype=np.float32)
        valid8 = np.zeros(N_SUBBANDS, dtype=bool)
        for s in range(N_SUBBANDS):
            c_lo, c_hi = s * bands_per_sub, (s + 1) * bands_per_sub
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
                if zv > best_z:
                    best_z, best_dm, best_d_samp, best_t_idx, best_w = zv, dm_eff, d_eff, ti_center, w2x * 2

    return {
        "best_z": float(best_z), "best_dm": float(best_dm), "best_d_samp": int(best_d_samp),
        "best_t_s": float(best_t_idx * dt_s), "best_t_idx": int(best_t_idx), "best_w": int(best_w),
        "dm0_max_z": float(z_dm0_max),
    }


def evaluate_p3_subband_packet(spec64: np.ndarray, band_mask: np.ndarray, band_freqs_mhz: np.ndarray, dt_s: float) -> dict:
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

    best_z, best_t_idx, best_f_idx, best_wt, best_wf, best_out_ratio = -1e9, 0, 0, 4, 2, 1.0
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
            sqrt_in, sqrt_out = np.sqrt(n_in_safe), np.sqrt(n_out_safe)
            z2d = (cs_f[:, wf:] - cs_f[:, :-wf]) / sqrt_in[None, :]
            z_out = (tot_box[:, None] - z2d * sqrt_in[None, :]) / sqrt_out[None, :]
            loc_mask = (np.abs(z_out) <= P3_OUTBAND_MAX_RATIO * np.maximum(z2d, 0.0)) & f_ok[None, :]
            z_masked = np.where(loc_mask, z2d, -1e9)
            imax_flat = int(np.argmax(z_masked))
            ti_step, fi = divmod(imax_flat, z_masked.shape[1])
            zv = float(z_masked[ti_step, fi])
            if zv > best_z:
                best_z, best_t_idx, best_f_idx, best_wt, best_wf = zv, ti_step * step * 4 + wt // 2, fi, wt, wf
                best_out_ratio = float(abs(z_out[ti_step, fi]) / max(zv, 1e-6))

    f_center = float(band_freqs_mhz[min(len(band_freqs_mhz) - 1, best_f_idx + best_wf // 2)])
    return {
        "best_z": float(best_z), "best_t_s": float(best_t_idx * dt_s), "best_f_mhz": f_center,
        "best_wt": int(best_wt), "best_wf_mhz": round(best_wf * 5.859375, 2), "outband_ratio": round(float(best_out_ratio), 3),
    }


def evaluate_p4_coded_ppm(spec_zdm: np.ndarray, band_mask: np.ndarray, band_freqs_mhz: np.ndarray, dt_s: float) -> dict:
    n_t, n_f = spec_zdm.shape
    n_t2 = n_t // 2
    dt_2x = 2.0 * dt_s
    spec_2x = spec_zdm.reshape(n_t2, 2, n_f).mean(axis=1) * np.float32(math.sqrt(2.0))
    slot_len_2x = n_t2 // P4_N_SLOTS
    disp_span = _disp_span_s_per_dm(band_freqs_mhz)

    best_z, best_dm, best_w2x, best_n_active, best_top_slots = -1e9, 0.0, 1, 0, []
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
                best_z, best_dm, best_w2x, best_n_active = z_p4, dm, w2x, n_active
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

    return {"best_z": float(best_z), "best_dm": float(best_dm), "best_w": int(best_w2x * 2), "n_active_slots": int(best_n_active), "half_band_agree": int(half_agree), "top_slots": best_top_slots[:8]}


def evaluate_classical_18s(spec: np.ndarray, band_mask: np.ndarray) -> float:
    collapsed = np.mean(spec, axis=0) * math.sqrt(float(spec.shape[0]))
    vals = collapsed[band_mask]
    if vals.size < 16:
        return 0.0
    med = float(np.median(vals))
    rms = float(np.median(np.abs(vals - med))) * 1.4826022
    return float(np.max(np.abs((vals - med) / rms))) if rms > 1e-6 else 0.0


def score_single_scan(spec_raw: np.ndarray, band_mask: np.ndarray, band_freqs_mhz: np.ndarray, dt_s: float) -> dict:
    spec_zdm = _make_zdm_clean(spec_raw, band_mask)
    return {
        "p1": evaluate_p1_periodic(spec_raw, spec_zdm, band_mask, band_freqs_mhz, dt_s),
        "p2": evaluate_p2_dispersed(spec_raw, spec_zdm, band_mask, band_freqs_mhz, dt_s),
        "p3": evaluate_p3_subband_packet(spec_raw, band_mask, band_freqs_mhz, dt_s),
        "p4": evaluate_p4_coded_ppm(spec_zdm, band_mask, band_freqs_mhz, dt_s),
        "classical_snr": evaluate_classical_18s(spec_raw, band_mask),
    }


def evaluate_cadence_scans(star: str, specs_raw: list[np.ndarray], specs_zdm: list[np.ndarray], masks: list[np.ndarray], freqs_list: list[np.ndarray], dt_s: float, scan_scores: list[dict]) -> tuple[list[dict], dict]:
    on_idx, off_idx = (0, 2, 4), (1, 3, 5)
    triggers: list[dict] = []

    p1_on = [scan_scores[i]["p1"] for i in on_idx]
    p1_off = [scan_scores[i]["p1"] for i in off_idx]
    best_on_i = int(np.argmax([x["best_z"] for x in p1_on]))
    f0_cand, dm_cand = p1_on[best_on_i]["best_f0_hz"], p1_on[best_on_i]["best_dm"]

    if p1_on[best_on_i]["best_z"] >= P1_THRESH_3OF3:
        p1_on_at_f = [p1_z_at_frequency(specs_raw[i], specs_zdm[i], masks[i], freqs_list[i], dt_s, f0_cand, dm_cand) for i in on_idx]
        p1_off_at_f = [p1_z_at_frequency(specs_raw[i], specs_zdm[i], masks[i], freqs_list[i], dt_s, f0_cand, dm_cand) for i in off_idx]
        p1_on_sorted = sorted(p1_on_at_f, reverse=True)
        p1_off_f_max = max(p1_off_at_f)
        p1_off_max = max(p1_off_f_max, max(x["best_z"] for x in p1_off))
        p1_max_on = max(p1_on_at_f)
        p1_hit = (p1_on_sorted[2] >= P1_THRESH_3OF3 or p1_on_sorted[1] >= P1_THRESH_2OF3) and (p1_off_f_max <= P1_OFF_AT_F_VETO) and (p1_max_on >= P1_ON_OFF_RATIO * max(p1_off_max, 1.0))
    else:
        p1_on_sorted = sorted([x["best_z"] for x in p1_on], reverse=True)
        p1_off_max = max(x["best_z"] for x in p1_off)
        p1_max_on = p1_on_sorted[0]
        p1_hit = False

    if p1_hit:
        triggers.append({"star": star, "channel": "P1_PERIODIC_BEACON_FFT", "on_score": round(float(p1_on_sorted[1]), 3), "on_max_score": round(float(p1_max_on), 3), "off_max_score": round(float(p1_off_max), 3), "param_primary": f"f0={f0_cand:.3f} Hz", "param_secondary": f"DM={dm_cand:.2f} H={p1_on[best_on_i]['best_h']}"})

    p2_on, p2_off = [scan_scores[i]["p2"] for i in on_idx], [scan_scores[i]["p2"] for i in off_idx]
    p2_on_sorted = sorted([x["best_z"] for x in p2_on], reverse=True)
    p2_off_max = max(x["best_z"] for x in p2_off)
    p2_best_scan = p2_on[int(np.argmax([x["best_z"] for x in p2_on]))]
    if (p2_on_sorted[1] >= P2_THRESH_2OF3 or p2_on_sorted[0] >= P2_THRESH_1OF3) and (p2_off_max <= P2_OFF_VETO) and (p2_on_sorted[0] >= P2_ON_OFF_RATIO * max(p2_off_max, 1.0)):
        triggers.append({"star": star, "channel": "P2_DISPERSED_ANTIDISPERSED_PULSE", "on_score": round(float(p2_on_sorted[0]), 3), "on_max_score": round(float(p2_on_sorted[0]), 3), "off_max_score": round(float(p2_off_max), 3), "param_primary": f"DM={p2_best_scan['best_dm']:+.2f} pc cm^-3", "param_secondary": f"W={p2_best_scan['best_w']} t={p2_best_scan['best_t_s']:.3f}s"})

    p3_on, p3_off = [scan_scores[i]["p3"] for i in on_idx], [scan_scores[i]["p3"] for i in off_idx]
    p3_on_sorted = sorted([x["best_z"] for x in p3_on], reverse=True)
    p3_off_max = max(x["best_z"] for x in p3_off)
    p3_best_scan = p3_on[int(np.argmax([x["best_z"] for x in p3_on]))]
    if (p3_on_sorted[1] >= P3_THRESH_2OF3 or p3_on_sorted[0] >= P3_THRESH_SINGLE) and (p3_off_max <= P3_OFF_VETO) and (p3_on_sorted[0] >= P3_ON_OFF_RATIO * max(p3_off_max, 1.0)):
        triggers.append({"star": star, "channel": "P3_SUBBAND_DIGITAL_PACKET", "on_score": round(float(p3_on_sorted[0]), 3), "on_max_score": round(float(p3_on_sorted[0]), 3), "off_max_score": round(float(p3_off_max), 3), "param_primary": f"f={p3_best_scan['best_f_mhz']:.1f} MHz", "param_secondary": f"wt={p3_best_scan['best_wt']} wf={p3_best_scan['best_wf_mhz']} MHz"})

    p4_on, p4_off = [scan_scores[i]["p4"] for i in on_idx], [scan_scores[i]["p4"] for i in off_idx]
    p4_on_sorted = sorted([x["best_z"] for x in p4_on], reverse=True)
    p4_off_max = max(x["best_z"] for x in p4_off)
    p4_best_scan = p4_on[int(np.argmax([x["best_z"] for x in p4_on]))]
    if (p4_on_sorted[2] >= P4_THRESH_3OF3 or p4_on_sorted[1] >= P4_THRESH_2OF3) and (p4_off_max <= P4_OFF_VETO) and (p4_best_scan["n_active_slots"] >= P4_MIN_ACTIVE_SLOTS) and (p4_best_scan["half_band_agree"] >= P4_HALF_AGREE_MIN):
        triggers.append({"star": star, "channel": "P4_NONPERIODIC_CODED_PPM_TRAIN", "on_score": round(float(p4_on_sorted[1]), 3), "on_max_score": round(float(p4_on_sorted[0]), 3), "off_max_score": round(float(p4_off_max), 3), "param_primary": f"DM={p4_best_scan['best_dm']:+.2f} active={p4_best_scan['n_active_slots']}", "param_secondary": f"W={p4_best_scan['best_w']} half_agree={p4_best_scan['half_band_agree']}"})

    cl_on_max = max(scan_scores[i]["classical_snr"] for i in on_idx)
    cl_off_max = max(scan_scores[i]["classical_snr"] for i in off_idx)
    cl_on_2nd = sorted([scan_scores[i]["classical_snr"] for i in on_idx], reverse=True)[1]
    cl_hit = (cl_on_2nd >= CLASSICAL_THRESH) and (cl_off_max <= 6.0)

    return triggers, {
        "p1_on_2nd": round(float(p1_on_sorted[1]), 3), "p1_on_max": round(float(p1_max_on), 3), "p1_off_max": round(float(p1_off_max), 3), "p1_best_f0_hz": round(float(f0_cand), 4),
        "p2_on_max": round(float(p2_on_sorted[0]), 3), "p2_on_2nd": round(float(p2_on_sorted[1]), 3), "p2_off_max": round(float(p2_off_max), 3), "p2_best_dm": round(float(p2_best_scan["best_dm"]), 2),
        "p3_on_max": round(float(p3_on_sorted[0]), 3), "p3_on_2nd": round(float(p3_on_sorted[1]), 3), "p3_off_max": round(float(p3_off_max), 3), "p3_best_f_mhz": round(float(p3_best_scan["best_f_mhz"]), 2),
        "p4_on_2nd": round(float(p4_on_sorted[1]), 3), "p4_on_max": round(float(p4_on_sorted[0]), 3), "p4_off_max": round(float(p4_off_max), 3), "p4_best_dm": round(float(p4_best_scan["best_dm"]), 2), "p4_half_agree": int(p4_best_scan["half_band_agree"]),
        "classical_on_max": round(float(cl_on_max), 3), "classical_off_max": round(float(cl_off_max), 3),
        "classical_hit": bool(cl_hit), "detected_channels": [t["channel"] for t in triggers],
    }


def process_single_star(cad: dict, ckpt_dir: Path | None = None) -> dict:
    star = cad["star"]
    t0 = time.time()
    scans = cad["scans"]
    c0, c1, slice_t = int(cad["slice_c0"]), int(cad["slice_c1"]), int(cad["slice_t"])
    specs_raw, specs_zdm, masks, freqs_list, rfi_pcts, valid_bands_list, cl_pre_hp_list, rx_list = [], [], [], [], [], [], [], []
    dt_s = 0.000349525333

    for s in scans:
        raw, fch1, foff, tsamp, rx, eff_c0 = stream_scan_slice(s, slice_t, c0, c1)
        dt_s = float(tsamp)
        clean = sanitize_and_downsample(raw, fch1, foff, eff_c0)
        del raw
        sp, bm = clean["spec"], clean["band_mask"]
        specs_raw.append(sp)
        specs_zdm.append(_make_zdm_clean(sp, bm))
        masks.append(bm)
        freqs_list.append(clean["band_freqs_mhz"])
        rfi_pcts.append(clean["rfi_masked_pct"])
        valid_bands_list.append(clean["n_valid_bands"])
        cl_pre_hp_list.append(clean["classical_snr_pre_hp"])
        rx_list.append(rx)

    scan_scores = [score_single_scan(specs_raw[i], masks[i], freqs_list[i], dt_s) for i in range(6)]
    for i in range(6):
        scan_scores[i]["classical_snr"] = cl_pre_hp_list[i]
    triggers, cad_scores = evaluate_cadence_scans(star, specs_raw, specs_zdm, masks, freqs_list, dt_s, scan_scores)

    sefd = float(cad["sefd_jy"])
    bw_mhz = 375.0
    bw_hz = bw_mhz * 1e6
    sigma_jy = sefd / math.sqrt(2.0 * bw_hz * dt_s)
    flux_8p5_jy = 8.5 * sigma_jy
    fluence_1samp_jyms = flux_8p5_jy * (dt_s * 1e3)
    dist_pc = float(cad["dist_pc"])
    dist_m = dist_pc * 3.085677581491367e16 if 0.0 < dist_pc < 9000.0 else 0.0
    eirp_peak_gw = ((4.0 * math.pi * dist_m * dist_m * flux_8p5_jy * 1e-26 * bw_hz) / 1e9) if dist_m > 0 else 0.0
    e_iso_pulse_tj = ((eirp_peak_gw * 1e9) * dt_s) / 1e12

    mean_rfi_pct = float(np.mean(rfi_pcts))
    total_rx_mb = sum(rx_list) / 1e6

    scan_rows = []
    for i, s in enumerate(scans):
        sc = scan_scores[i]
        scan_rows.append({
            "star": star, "telescope": cad["telescope"], "band_family": cad["band_family"], "role": s["role"], "on_off": s["on_off"],
            "rfi_masked_pct": round(rfi_pcts[i], 3), "n_valid_bands": int(valid_bands_list[i]),
            "p1_best_z": round(sc["p1"]["best_z"], 3), "p1_best_f0_hz": round(sc["p1"]["best_f0_hz"], 3),
            "p2_best_z": round(sc["p2"]["best_z"], 3), "p2_best_dm": round(sc["p2"]["best_dm"], 2),
            "p2_dm0_max_z": round(sc["p2"]["dm0_max_z"], 3), "p3_best_z": round(sc["p3"]["best_z"], 3),
            "p4_best_z": round(sc["p4"]["best_z"], 3), "p4_active_slots": int(sc["p4"]["n_active_slots"]),
            "classical_snr": round(sc["classical_snr"], 3), "rx_mb": round(rx_list[i] / 1e6, 2),
        })

    max_sc = max(cad_scores["p1_on_2nd"], cad_scores["p2_on_max"], cad_scores["p3_on_max"], cad_scores["p4_on_2nd"])
    cutout = None
    if bool(cad.get("is_exoplanet_host")) or len(triggers) > 0 or max_sc >= 5.8:
        a1 = specs_raw[0].reshape(256, 128, 64).mean(axis=1).astype(np.float16)
        b1 = specs_raw[1].reshape(256, 128, 64).mean(axis=1).astype(np.float16)
        cutout = {"a1_256x64": a1, "b1_256x64": b1}

    summary_row = {
        "star": star, "common_name": cad["common_name"], "telescope": cad["telescope"],
        "band_family": cad["band_family"], "layout": cad["layout"], "source_layout": cad["source_layout"],
        "hemisphere": "North", "is_exoplanet_host": bool(cad["is_exoplanet_host"]),
        "is_dual_regime_fine_subms": bool(cad.get("is_dual_regime_fine_subms", False)),
        "dual_regime_sources": ";".join(cad.get("dual_regime_sources") or []),
        "n_exoplanets": int(cad["n_exoplanets"]), "ruwe": cad["ruwe"],
        "cadence_id": cad["cadence_id"], "ra_deg": cad["ra_deg"], "dec_deg": cad["dec_deg"],
        "dist_pc": cad["dist_pc"], "dist_source": cad["dist_source"], "bw_mhz": bw_mhz,
        "dt_us": round(dt_s * 1e6, 3), "sefd_jy": sefd, "fluence_8p5sig_jyms": round(fluence_1samp_jyms, 5),
        "eirp_peak_gw": round(eirp_peak_gw, 4), "e_iso_pulse_tj": round(e_iso_pulse_tj, 4),
        "mean_rfi_pct": round(mean_rfi_pct, 3),
        "p1_on_2nd": cad_scores["p1_on_2nd"], "p1_off_max": cad_scores["p1_off_max"], "p1_best_f0_hz": cad_scores["p1_best_f0_hz"],
        "p2_on_max": cad_scores["p2_on_max"], "p2_off_max": cad_scores["p2_off_max"], "p2_best_dm": cad_scores["p2_best_dm"],
        "p3_on_max": cad_scores["p3_on_max"], "p3_off_max": cad_scores["p3_off_max"], "p3_best_f_mhz": cad_scores["p3_best_f_mhz"],
        "p4_on_2nd": cad_scores["p4_on_2nd"], "p4_off_max": cad_scores["p4_off_max"], "p4_best_dm": cad_scores["p4_best_dm"],
        "classical_on_max": cad_scores["classical_on_max"], "triggers": len(triggers),
        "detected_channels": ";".join(cad_scores["detected_channels"]),
        "elapsed_s": round(time.time() - t0, 2), "rx_mb": round(total_rx_mb, 2),
    }

    out = {"star": star, "summary_row": summary_row, "scan_rows": scan_rows, "triggers": triggers}
    if ckpt_dir is not None:
        ckpt_dir.mkdir(parents=True, exist_ok=True)
        (ckpt_dir / f"prod_{star}.json").write_text(json.dumps(out), encoding="utf-8")
        if cutout is not None:
            np.savez_compressed(ckpt_dir / f"prod_{star}_cut.npz", **cutout)
    else:
        out["cutout"] = cutout
    del specs_raw, specs_zdm, masks
    gc.collect()
    return out


def _sample_trial_params(band_freqs_mhz: np.ndarray, band_mask: np.ndarray, dt_s: float, suite: str, rng: np.random.Generator) -> dict:
    n_f = len(band_freqs_mhz)
    disp_span = _disp_span_s_per_dm(band_freqs_mhz)
    if suite == "P1_PERIODIC_BEACON_FFT":
        f0 = float(rng.uniform(7.5, 195.0))
        while any(abs(f0 - pf) < 1.5 for pf in (50.0, 60.0, 100.0, 120.0, 150.0, 180.0)):
            f0 = float(rng.uniform(7.5, 195.0))
        d_s = float(rng.choice([0.0, 16.0, 48.0]))
        return {"f0": f0, "dm": (d_s * dt_s) / disp_span if d_s != 0.0 else 0.0, "w_samp": int(rng.choice([1, 2])), "amp": float(rng.uniform(0.28, 0.42))}
    if suite == "P2_DISPERSED_ANTIDISPERSED_PULSE":
        d_s = float(rng.choice([-1.0, 1.0]) * rng.uniform(24.0, 380.0))
        return {"dm": (d_s * dt_s) / disp_span, "w_samp": int(rng.choice([2, 4, 8])), "snr": float(rng.uniform(14.5, 22.0))}
    if suite == "P3_SUBBAND_DIGITAL_PACKET":
        wf = int(rng.choice([2, 4]))
        b0 = 8
        for _ in range(20):
            cand_b0 = int(rng.integers(2, n_f - wf - 2))
            if int(band_mask[cand_b0 : cand_b0 + wf].sum()) >= wf:
                b0 = cand_b0
                break
        return {"wf": wf, "wt": int(rng.choice([4, 16, 64])), "b0": b0, "snr": float(rng.uniform(11.5, 18.0))}
    if suite == "P4_NONPERIODIC_CODED_PPM_TRAIN":
        d_s = float(rng.choice(P4_D_SAMPLES))
        return {"dm": (d_s * dt_s) / disp_span, "w_samp": int(rng.choice([2, 4])), "n_pulses": int(rng.integers(16, 25)), "snr_per_pulse": float(rng.uniform(5.8, 7.8))}
    return {}


def _inject_signal_into_spec(spec: np.ndarray, band_mask: np.ndarray, band_freqs_mhz: np.ndarray, dt_s: float, suite: str, rng: np.random.Generator, params: dict | None = None) -> dict:
    n_t, _ = spec.shape
    f_ref = float(np.max(band_freqs_mhz))
    meta = {"dm": 0.0, "f0_hz": 0.0, "width_ms": 0.0}
    valid_cols = np.flatnonzero(band_mask)
    if valid_cols.size < 16:
        return meta
    if params is None:
        params = _sample_trial_params(band_freqs_mhz, band_mask, dt_s, suite, rng)

    if suite == "P1_PERIODIC_BEACON_FFT":
        f0, dm, w_samp, amp_per_ch = params["f0"], params["dm"], params["w_samp"], params["amp"]
        period_samp = 1.0 / (f0 * dt_s)
        phase = float(rng.uniform(0.0, period_samp))
        c_idx = np.rint(np.arange(phase, n_t - w_samp, period_samp)).astype(np.int32)
        delays = np.rint((K_DM_COLD * dm * (band_freqs_mhz ** -2 - f_ref ** -2)) / dt_s).astype(np.int32)
        for col in valid_cols:
            t_idx = c_idx + int(delays[col])
            t_idx = t_idx[(t_idx >= 0) & (t_idx < n_t - w_samp)]
            for k in range(w_samp):
                spec[t_idx + k, col] += amp_per_ch
        meta = {"dm": round(dm, 2), "f0_hz": round(f0, 3), "width_ms": round(w_samp * dt_s * 1e3, 3)}
    elif suite == "P2_DISPERSED_ANTIDISPERSED_PULSE":
        dm, w_samp = params["dm"], params["w_samp"]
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
        wf, wt, b0 = params["wf"], params["wt"], params["b0"]
        t0_samp = int(rng.integers(128, n_t - wt - 128))
        amp_per_ch = params["snr"] / math.sqrt(float(wf * wt))
        spec[t0_samp : t0_samp + wt, b0 : b0 + wf] += amp_per_ch
        meta = {"dm": 0.0, "f0_hz": round(float(band_freqs_mhz[b0 + wf // 2]), 2), "width_ms": round(wt * dt_s * 1e3, 3)}
    elif suite == "P4_NONPERIODIC_CODED_PPM_TRAIN":
        dm, w_samp, n_pulses = params["dm"], params["w_samp"], params["n_pulses"]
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
    worker_id, n_chunk, n_workers, suites, ref_templates, seed = args_tuple
    rng = np.random.default_rng(seed)
    mask = np.ones(N_BANDS, dtype=bool)
    mask[:2] = False
    mask[-2:] = False

    noise_pool_size = 8
    pools: list[dict] = []
    for tmpl in ref_templates:
        raw_tmpl = tmpl["spec"]
        col_max = np.max(np.abs(raw_tmpl), axis=0)
        clean_cols = np.flatnonzero((col_max > 0.1) & (col_max <= 7.0))
        npool = []
        if clean_cols.size < 16:
            npool = [rng.normal(0.0, 1.0, size=(N_TIME, N_BANDS)).astype(np.float32) for _ in range(noise_pool_size)]
        else:
            for _ in range(noise_pool_size):
                arr = np.empty((N_TIME, N_BANDS), dtype=np.float32)
                src_cols = rng.choice(clean_cols, size=N_BANDS, replace=True)
                for j in range(N_BANDS):
                    t_boot = rng.integers(0, N_TIME, size=N_TIME)
                    arr[:, j] = raw_tmpl[t_boot, src_cols[j]]
                npool.append(arr)
        for arr in npool:
            arr[:, ~mask] = 0.0
        zpool = [_make_zdm_clean(arr, mask) for arr in npool]
        sc_pool = [score_single_scan(arr, mask, tmpl["band_freqs_mhz"], tmpl["dt_s"]) for arr in npool]
        pools.append({"bfam": tmpl["band_family"], "freqs": tmpl["band_freqs_mhz"], "dt_s": tmpl["dt_s"], "raw": npool, "zdm": zpool, "scores": sc_pool})

    out_rows: list[dict] = []
    n_p = len(pools)
    for s_idx, suite in enumerate(suites):
        for t_i in range(n_chunk):
            tid = s_idx * (n_chunk * n_workers) + worker_id * n_chunk + t_i + 1
            pl = pools[(worker_id + t_i) % n_p]
            idxs = rng.choice(noise_pool_size, size=6, replace=False)
            specs_raw = [pl["raw"][i] for i in idxs]
            specs_zdm = [pl["zdm"][i] for i in idxs]
            masks = [mask] * 6
            freqs_l = [pl["freqs"]] * 6
            sc_list = [pl["scores"][i] for i in idxs]

            meta = {"dm": 0.0, "f0_hz": 0.0, "width_ms": 0.0}
            if suite != "NULL_NOISE_FPR":
                trial_params = _sample_trial_params(pl["freqs"], mask, pl["dt_s"], suite, rng)
                n_on_inject = 3 if suite in ("P1_PERIODIC_BEACON_FFT", "P4_NONPERIODIC_CODED_PPM_TRAIN") else int(rng.choice([2, 3]))
                inject_slots = rng.choice([0, 2, 4], size=n_on_inject, replace=False)
                for slot in inject_slots:
                    sp_inj = specs_raw[slot].copy()
                    meta = _inject_signal_into_spec(sp_inj, mask, pl["freqs"], pl["dt_s"], suite, rng, trial_params)
                    specs_raw[slot] = sp_inj
                    specs_zdm[slot] = _make_zdm_clean(sp_inj, mask)
                    sc_list[slot] = score_single_scan(sp_inj, mask, pl["freqs"], pl["dt_s"])

            triggers, cad_scores = evaluate_cadence_scans("BENCH", specs_raw, specs_zdm, masks, freqs_l, pl["dt_s"], sc_list)
            chans = set(cad_scores["detected_channels"])
            out_rows.append({
                "trial_id": tid, "band_family": pl["bfam"], "suite": suite, "truth_on": 0 if suite == "NULL_NOISE_FPR" else 1,
                "detected_any": 1 if len(triggers) > 0 else 0,
                "detected_own": 1 if (suite != "NULL_NOISE_FPR" and suite in chans) else 0,
                "detected_p1": 1 if "P1_PERIODIC_BEACON_FFT" in chans else 0,
                "detected_p2": 1 if "P2_DISPERSED_ANTIDISPERSED_PULSE" in chans else 0,
                "detected_p3": 1 if "P3_SUBBAND_DIGITAL_PACKET" in chans else 0,
                "detected_p4": 1 if "P4_NONPERIODIC_CODED_PPM_TRAIN" in chans else 0,
                "detected_classical": 1 if cad_scores["classical_hit"] else 0,
                "p1_score": cad_scores["p1_on_2nd"], "p2_score": cad_scores["p2_on_max"],
                "p3_score": cad_scores["p3_on_max"], "p4_score": cad_scores["p4_on_2nd"],
                "classical_snr": cad_scores["classical_on_max"],
                "injected_dm": meta["dm"], "injected_f0_hz": meta["f0_hz"], "injected_width_ms": meta["width_ms"],
            })
    return out_rows


def run_benchmark(ref_templates: list[dict], n_per_suite: int = 400, seed: int = 2026122666) -> tuple[list[dict], dict]:
    suites = ["P1_PERIODIC_BEACON_FFT", "P2_DISPERSED_ANTIDISPERSED_PULSE", "P3_SUBBAND_DIGITAL_PACKET", "P4_NONPERIODIC_CODED_PPM_TRAIN", "NULL_NOISE_FPR"]
    t0_bench = time.time()
    n_workers = 4
    n_chunk = n_per_suite // n_workers
    tasks = [(wid, n_chunk, n_workers, suites, ref_templates, seed + wid * 1009) for wid in range(n_workers)]
    trials_out: list[dict] = []
    with ProcessPoolExecutor(max_workers=n_workers) as ex:
        for rows in ex.map(_bench_chunk_worker, tasks):
            trials_out.extend(rows)
    for idx, r in enumerate(trials_out, 1):
        r["trial_id"] = idx
    summary = {}
    for suite in suites:
        sub = [r for r in trials_out if r["suite"] == suite]
        if suite == "NULL_NOISE_FPR":
            rate = 100.0 * sum(r["detected_any"] for r in sub) / len(sub)
            summary[suite] = {"n": len(sub), "fpr_pct": round(rate, 3), "classical_fpr_pct": round(100.0 * sum(r["detected_classical"] for r in sub) / len(sub), 3)}
            print(f"  [Benchmark] {suite:32s}: FPR={rate:.2f}% ({sum(r['detected_any'] for r in sub)}/{len(sub)}) Classical={summary[suite]['classical_fpr_pct']:.2f}%", flush=True)
        else:
            own_r = 100.0 * sum(r["detected_own"] for r in sub) / len(sub)
            any_r = 100.0 * sum(r["detected_any"] for r in sub) / len(sub)
            cl_r = 100.0 * sum(r["detected_classical"] for r in sub) / len(sub)
            summary[suite] = {"n": len(sub), "recall_own_pct": round(own_r, 3), "recall_any_pct": round(any_r, 3), "classical_18s_recall_pct": round(cl_r, 3)}
            print(f"  [Benchmark] {suite:32s}: own={own_r:.2f}% any={any_r:.2f}% Classical_18s={cl_r:.2f}%", flush=True)
    summary["mean_signal_recall_pct"] = round(float(np.mean([summary[s]["recall_own_pct"] for s in suites[:-1]])), 3)
    summary["elapsed_s"] = round(time.time() - t0_bench, 2)
    return trials_out, summary


def main() -> int:
    parser = argparse.ArgumentParser(description="Spor N66A 1,300-Star Southern Sky (dec<0, 422 South, 1,000+ Dual-Regime) Sub-ms Analyzer")
    parser.add_argument("--dry-run", action="store_true", help="Stream diverse 4-star subset + 100-trial mini benchmark")
    parser.add_argument("--max-stars", type=int, default=4, help="Max stars for --dry-run (default 4)")
    parser.add_argument("--workers", type=int, default=4, help="Parallel OS processes across stars")
    args = parser.parse_args()

    t_start = time.time()
    RES.mkdir(parents=True, exist_ok=True)
    man = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    cadences = man["cadences"]
    prefix = "dry_" if args.dry_run else ""

    if args.dry_run:
        picks: list[dict] = []
        seen_picks: set[str] = set()
        for pred in (
            lambda c: c["band_family"] == "PARKES_S",
            lambda c: c.get("layout") == "PER_NODE_PAIR_2X512",
            lambda c: c.get("layout") == "SINGLE_SLICE_1024" and c["telescope"] == "GBT",
            lambda c: c["band_family"] in ("GBT_C", "GBT_X", "GBT_L", "GBT_S"),
        ):
            hit = next((c for c in cadences if c["star"] not in seen_picks and pred(c)), None)
            if hit is not None:
                picks.append(hit)
                seen_picks.add(hit["star"])
        for c in cadences:
            if len(picks) >= args.max_stars:
                break
            if c["star"] not in seen_picks:
                picks.append(c)
                seen_picks.add(c["star"])
        cadences = picks[: args.max_stars]
        n_bench = 20
        ckpt_dir = None
    else:
        n_bench = 400
        ckpt_dir = RES / "checkpoints"
        ckpt_dir.mkdir(parents=True, exist_ok=True)

    print(f"[N66A Analyzer] Mode={'DRY-RUN' if args.dry_run else 'PRODUCTION'} stars={len(cadences)} scans={len(cadences)*6} workers={args.workers}", flush=True)

    star_outs_by_name: dict[str, dict] = {}
    todo: list[dict] = []
    for c in cadences:
        if ckpt_dir is not None and (ckpt_dir / f"prod_{c['star']}.json").exists():
            star_outs_by_name[c["star"]] = json.loads((ckpt_dir / f"prod_{c['star']}.json").read_text(encoding="utf-8"))
        else:
            todo.append(c)

    if todo:
        with ProcessPoolExecutor(max_workers=max(1, min(args.workers, len(todo)))) as ex:
            futs = {ex.submit(process_single_star, c, ckpt_dir): c["star"] for c in todo}
            for fut in as_completed(futs):
                out = fut.result()
                star_outs_by_name[out["star"]] = out
                sr = out["summary_row"]
                done_cnt = len(star_outs_by_name)
                print(
                    f"  [{done_cnt:03d}/{len(cadences):03d}] {sr['star']:14s} ({sr['band_family']:5s}, {sr['layout'][:11]:11s}) "
                    f"rfi={sr['mean_rfi_pct']:.2f}% P1={sr['p1_on_2nd']:.2f}/{sr['p1_off_max']:.2f} "
                    f"P2={sr['p2_on_max']:.2f}/{sr['p2_off_max']:.2f} P3={sr['p3_on_max']:.2f}/{sr['p3_off_max']:.2f} "
                    f"P4={sr['p4_on_2nd']:.2f}/{sr['p4_off_max']:.2f} cl={sr['classical_on_max']:.2f} "
                    f"trig={sr['triggers']} rx={sr['rx_mb']:.1f}MB ({sr['elapsed_s']:.1f}s)",
                    flush=True,
                )

    star_outs = [star_outs_by_name[c["star"]] for c in cadences]
    all_summaries, all_scans, all_triggers = [], [], []
    cutouts_dict: dict[str, np.ndarray] = {}
    for out in star_outs:
        all_summaries.append(out["summary_row"])
        all_scans.extend(out["scan_rows"])
        all_triggers.extend(out["triggers"])
        if ckpt_dir is not None:
            cp = ckpt_dir / f"prod_{out['star']}_cut.npz"
            if cp.exists():
                with np.load(cp) as npz:
                    for k in npz.files:
                        cutouts_dict[f"{out['star']}_{k}"] = npz[k]
        elif out.get("cutout"):
            for k, v in out["cutout"].items():
                cutouts_dict[f"{out['star']}_{k}"] = v

    cand_tails: list[dict] = []
    for sr in all_summaries:
        specs = [
            ("P1_PERIODIC_BEACON_FFT", float(sr["p1_on_2nd"]), float(sr["p1_off_max"]), 7.0, f"f0={sr['p1_best_f0_hz']} Hz"),
            ("P2_DISPERSED_ANTIDISPERSED_PULSE", float(sr["p2_on_max"]), float(sr["p2_off_max"]), 8.4, f"DM={sr['p2_best_dm']}"),
            ("P3_SUBBAND_DIGITAL_PACKET", float(sr["p3_on_max"]), float(sr["p3_off_max"]), 8.8, f"f={sr['p3_best_f_mhz']} MHz"),
            ("P4_NONPERIODIC_CODED_PPM_TRAIN", float(sr["p4_on_2nd"]), float(sr["p4_off_max"]), 6.5, f"DM={sr['p4_best_dm']}"),
        ]
        for ch, on_s, off_s, gate, pm in specs:
            cand_tails.append({
                "star": sr["star"], "band_family": sr["band_family"], "channel": ch,
                "on_score": round(on_s, 3), "off_max_score": round(off_s, 3),
                "gate_ref": gate, "margin_below_gate": round(on_s - gate, 3),
                "param_primary": pm, "status": "TRIGGERED" if (on_s >= gate and off_s <= 6.6) else "SUB_GATE_TAIL",
            })
    cand_tails.sort(key=lambda r: r["on_score"], reverse=True)
    top16_tails = [{**{"rank": idx + 1}, **row} for idx, row in enumerate(cand_tails[:16])]

    ref_templates: list[dict] = []
    for bf in ("PARKES_S", "GBT_L", "GBT_S", "GBT_C", "GBT_X"):
        rows_bf = [r for r in all_summaries if r["band_family"] == bf]
        if not rows_bf:
            continue
        cleanest_star = sorted(rows_bf, key=lambda r: float(r["mean_rfi_pct"]))[0]["star"]
        cad_ref = next(c for c in cadences if c["star"] == cleanest_star)
        raw_ref, fch1_r, foff_r, dt_r, _, eff_c0 = stream_scan_slice(cad_ref["scans"][5], int(cad_ref["slice_t"]), int(cad_ref["slice_c0"]), int(cad_ref["slice_c1"]))
        clean_ref = sanitize_and_downsample(raw_ref, fch1_r, foff_r, eff_c0)
        del raw_ref
        ref_templates.append({
            "band_family": bf, "star": cleanest_star, "band_freqs_mhz": clean_ref["band_freqs_mhz"],
            "band_mask": clean_ref["band_mask"], "dt_s": dt_r, "spec": clean_ref["spec"], "rfi_pct": clean_ref["rfi_masked_pct"],
        })
        print(f"[N66A Benchmark] Loaded {bf} noise template ({cleanest_star} OFF, RFI={clean_ref['rfi_masked_pct']:.2f}%)", flush=True)

    bench_trials, bench_summary = run_benchmark(ref_templates, n_per_suite=n_bench)
    syn_ref = ref_templates[0]
    for s_name, suite_tag in [("SYN_P2_DISP", "P2_DISPERSED_ANTIDISPERSED_PULSE"), ("SYN_P4_PPM", "P4_NONPERIODIC_CODED_PPM_TRAIN")]:
        sp_syn = syn_ref["spec"].copy()
        _inject_signal_into_spec(sp_syn, syn_ref["band_mask"], syn_ref["band_freqs_mhz"], syn_ref["dt_s"], suite_tag, np.random.default_rng(2026122666))
        cutouts_dict[s_name] = sp_syn.reshape(256, 128, 64).mean(axis=1).astype(np.float16)

    del ref_templates
    gc.collect()

    def write_csv(path: Path, rows: list[dict], fieldnames: list[str]) -> None:
        with open(path, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=fieldnames)
            w.writeheader()
            w.writerows(rows)

    write_csv(RES / f"{prefix}N66A_PER_STAR_SUMMARY.csv", all_summaries, list(all_summaries[0].keys()))
    write_csv(RES / f"{prefix}N66A_SCAN_DIAGNOSTICS.csv", all_scans, list(all_scans[0].keys()))
    write_csv(RES / f"{prefix}N66A_STAGE2_TRIGGERS.csv", all_triggers, ["star", "channel", "on_score", "on_max_score", "off_max_score", "param_primary", "param_secondary"])
    write_csv(RES / f"{prefix}N66A_TOP16_SUBTHRESHOLD_TAILS.csv", top16_tails, list(top16_tails[0].keys()))
    write_csv(RES / f"{prefix}N66A_INJECTION_BENCHMARK.csv", bench_trials, list(bench_trials[0].keys()))

    npz_path = RES / f"{prefix}N66A_CALIBRATION_AND_SUMMARY.npz"
    np.savez_compressed(npz_path, **cutouts_dict)

    if ckpt_dir is not None and ckpt_dir.exists():
        shutil.rmtree(ckpt_dir)

    summary_json = {
        "campaign": man["campaign"],
        "mode": "dry_run" if args.dry_run else "PRODUCTION",
        "completed_utc": datetime.now(timezone.utc).isoformat(),
        "elapsed_s": round(time.time() - t_start, 2),
        "stars_analyzed": len(all_summaries),
        "scans_analyzed": len(all_scans),
        "raw_pixels_new": len(all_scans) * N_TIME * N_CHANS_RAW,
        "raw_pixels_cumulative_1300star": 245618442240 + (len(all_scans) * N_TIME * N_CHANS_RAW),
        "band_counts": dict(Counter(r["band_family"] for r in all_summaries)),
        "parkes_s_in_n66a": sum(1 for r in all_summaries if r["telescope"] == "Parkes"),
        "gbt_in_n66a": sum(1 for r in all_summaries if r["telescope"] == "GBT"),
        "south_dec_lt0_in_n66a": sum(1 for r in all_summaries if float(r["dec_deg"]) < 0.0),
        "exoplanet_hosts_in_n66a": sum(1 for r in all_summaries if str(r["is_exoplanet_host"]).lower() == "true"),
        "dual_exo_in_n66a": sum(1 for r in all_summaries if str(r["is_dual_regime_fine_subms"]).lower() == "true" and str(r["is_exoplanet_host"]).lower() == "true"),
        "cx_stars_in_n66a": sum(1 for r in all_summaries if r["band_family"] in ("GBT_C", "GBT_X")),
        "gbt_c_in_n66a": sum(1 for r in all_summaries if r["band_family"] == "GBT_C"),
        "gbt_x_in_n66a": sum(1 for r in all_summaries if r["band_family"] == "GBT_X"),
        "gbt_s_in_n66a": sum(1 for r in all_summaries if r["band_family"] == "GBT_S"),
        "gbt_l_in_n66a": sum(1 for r in all_summaries if r["band_family"] == "GBT_L"),
        "dual_regime_in_n66a": sum(1 for r in all_summaries if str(r["is_dual_regime_fine_subms"]).lower() == "true"),
        "ultra_nearby_le10pc_in_n66a": sum(1 for r in all_summaries if float(r["dist_pc"]) <= 10.0),
        "stage2_triggers_total": len(all_triggers),
        "total_rx_gib": round(sum(r["rx_mb"] for r in all_summaries) / 1024.0, 3),
        "npz_bytes": npz_path.stat().st_size,
        "npz_mb": round(npz_path.stat().st_size / 1e6, 3),
        "mean_signal_recall_pct": bench_summary["mean_signal_recall_pct"],
        "null_fpr_pct": bench_summary["NULL_NOISE_FPR"]["fpr_pct"],
        "classical_18s_recall_pct": round(float(np.mean([bench_summary[s]["classical_18s_recall_pct"] for s in ("P1_PERIODIC_BEACON_FFT", "P2_DISPERSED_ANTIDISPERSED_PULSE", "P3_SUBBAND_DIGITAL_PACKET", "P4_NONPERIODIC_CODED_PPM_TRAIN")])), 3),
        "calibration": bench_summary,
    }
    (RES / f"{prefix}N66A_ANALYZER_SUMMARY.json").write_text(json.dumps(summary_json, indent=2) + "\n", encoding="utf-8")
    print(
        f"[N66A {'DRY-RUN' if args.dry_run else 'PRODUCTION'} DONE] stars={summary_json['stars_analyzed']} "
        f"scans={summary_json['scans_analyzed']} triggers={summary_json['stage2_triggers_total']} "
        f"recall={summary_json['mean_signal_recall_pct']:.2f}% NULL_FPR={summary_json['null_fpr_pct']:.2f}% "
        f"NPZ={summary_json['npz_mb']:.2f}MB in {summary_json['elapsed_s']:.1f}s.",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
