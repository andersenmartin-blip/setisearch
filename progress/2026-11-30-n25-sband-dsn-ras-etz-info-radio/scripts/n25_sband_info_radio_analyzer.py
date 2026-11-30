#!/usr/bin/env python3
"""Spor N25 — 30-Star Dual-Window S-Band (DSN 2295 MHz + RAS 2695 MHz, 2.794 Hz)
4-Channel Information-Bearing Radio-SETI Analyzer Focused on Earth Transit Zone.

Streams 180 remote ~17.3 GB .0000.h5 scans strictly in RAM via single-threaded
Keep-Alive HTTPS Range inside isolated worker processes (zero libhdf5 mutex
contention, zero .h5/.npy slabs stored on disk). For each scan, reads BOTH:
  - Slab A (DSN_2295): 1,048,576 channels (~2.93 MHz around 2295.0 MHz ITU DSN)
  - Slab B (RAS_2695): 1,048,576 channels (~2.93 MHz around 2695.0 MHz ITU RAS)
= 128 blocks/star = 3,840 blocks total across 30 untouched Milky Way stars.

Pre-locked Detectors (G1-G4 vs Classical 1-bin turboSETI):
  G1: Gajjar plasma-broadened / modulated bandwidth (W in {1,4,16,64,128} bins)
  G2: Parabolic accelerating-orbit de-chirp v2 (W=3 bins, matched-trajectory OFF veto)
  G3: Fine spectral OFDM / harmonic comb v2 (3-bin smoothed overlapping 4,096-ch FFT)
  G4: Temporal OOK / Digital Packet-Burst modulation detector (top-4 bit-slot
      coherence gated by 3rd-brightest-frame modulation contrast over median)

2,000-trial authentic S-band noise benchmark: 400 x {G1, G2, G3, G4, NULL_NOISE_FPR}.
"""
from __future__ import annotations

import argparse
import csv
import gc
import http.client
import io
import json
import math
import os
import resource
import socket
import sys
import time
import urllib.parse
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

_orig_getaddrinfo = socket.getaddrinfo


def _ipv4_only(*a, **k):
    res = _orig_getaddrinfo(*a, **k)
    return [r for r in res if r[0] == socket.AF_INET] or res


socket.getaddrinfo = _ipv4_only

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
WS25 = ROOT / "analysis_workspace/work_n25_20261130_sband_dsn_ras_etz_info_radio"
WS22 = ROOT / "analysis_workspace/work_n22_20261129_100star_waterhole_info_radio"
INP25 = ROOT / "inputs_n25_20261130"
RES = WS25 / "results"
CKPT_DIR = RES / "checkpoints"
MANIFEST_PATH = INP25 / "n25_sband_manifest.json"
PYDEPS_N10 = ROOT / "analysis_workspace/work_n10_20261127_bl_radio_blindspot_abacad/pydeps"
if str(PYDEPS_N10) not in sys.path:
    sys.path.insert(0, str(PYDEPS_N10))

import hdf5plugin  # noqa: E402,F401
import h5py  # noqa: E402
import numpy as np  # noqa: E402

CHUNK_SIZE = 1048576
BLOCK_CHANS = 16384
N_BLOCKS_PER_SLAB = 64
COARSE_CENTER_BIN = 524288
EDGE_MASK = 64
DC_MASK_HALF = 16
GBT_SEFD_JY = 10.0

G1_WIDTHS = (1, 4, 16, 64, 128)
G1_SHIFTS_FINE = (-48, -40, -32, -24, -16, -8, 0, 8, 16, 24, 32, 40, 48)
G1_SHIFTS_WIDE = (-48, -24, 0, 24, 48)
G1_CURVS = (-12, 0, 12)

G2_WIDTH = 3
G2_SHIFTS = tuple(range(-27, 28, 3))
G2_CURVS = (-48, -42, -36, -30, -24, 24, 30, 36, 42, 48)
G2_OFF_VETO = 5.5

THRESH_ALL3 = 10.0
THRESH_2OF3 = 14.0
OFF_VETO = 5.0

G3_COMB_ON_THRESH = 14.0
G3_COMB_OFF_MAX = 10.0
G3_COMB_RATIO = 2.0

G4_WIDTHS = (1, 4, 16)
G4_SHIFTS = (-8, -4, -2, 0, 2, 4, 8)
G4_MOD_CONTRAST_MIN = 2.8
G4_ON_2ND_THRESH = 6.8
G4_ON_MIN3_THRESH = 4.5
G4_OFF_VETO = 6.0

CLASSICAL_THRESH = 10.0


def _beta_cdf(x: float, a: float, b: float) -> float:
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    bt = math.exp(math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log(1.0 - x))

    def cf(x0: float, a0: float, b0: float) -> float:
        qab, qap, qam = a0 + b0, a0 + 1.0, a0 - 1.0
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
            d = 1e-30 if abs(d) < 1e-30 else d
            c = 1.0 + aa / c
            c = 1e-30 if abs(c) < 1e-30 else c
            d = 1.0 / d
            h *= d * c
            aa = -(a0 + m) * (qab + m) * x0 / ((a0 + m2) * (qap + m2))
            d = 1.0 + aa * d
            d = 1e-30 if abs(d) < 1e-30 else d
            c = 1.0 + aa / c
            c = 1e-30 if abs(c) < 1e-30 else c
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
    return exact_beta_ppf(0.95, k + 0.5, max(n_eff - k + 0.5, 0.5)) if n_eff > 0 else 1.0


def exact_uniform_f95(k: int, n_eff: float) -> float:
    return exact_beta_ppf(0.95, k + 1.0, max(n_eff - k + 1.0, 1.0)) if n_eff > 0 else 1.0


class KeepAliveRangeFile(io.RawIOBase):
    """Persistent HTTPS Keep-Alive reader for zero-disk HDF5 dual-slab reads in RAM."""

    def __init__(self, url: str) -> None:
        p = urllib.parse.urlparse(url)
        self.scheme = p.scheme or "https"
        self.host = p.netloc
        self.path = p.path + ("?" + p.query if p.query else "")
        self.conn = self._make_conn()
        self.conn.request("HEAD", self.path, headers={"User-Agent": "SETIsearch-N25/1.0"})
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
            return http.client.HTTPConnection(self.host, timeout=45)
        return http.client.HTTPSConnection(self.host, timeout=45)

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
                self.conn.request("GET", self.path, headers={"Range": f"bytes={lo}-{hi}", "User-Agent": "SETIsearch-N25/1.0"})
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
                time.sleep(att)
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
            bidx = self.pos // self.block_sz
            boff = self.pos % self.block_sz
            if bidx not in self._cache:
                lo = bidx * self.block_sz
                hi = min(self.size - 1, lo + self.block_sz - 1)
                if len(self._cache) > 64:
                    self._cache.pop(next(iter(self._cache)))
                self._cache[bidx] = self._get(lo, hi)
            blk = self._cache[bidx]
            take = min(n - out_pos, len(blk) - boff)
            b[out_pos : out_pos + take] = blk[boff : boff + take]
            self.pos += take
            out_pos += take
        return n

    def close(self) -> None:
        try:
            self.conn.close()
        except Exception:
            pass
        super().close()


def stream_one_scan_dual_slabs(scan: dict) -> tuple[np.ndarray, np.ndarray, dict]:
    """Stream BOTH DSN_2295 and RAS_2695 1,048,576-ch chunks over ONE KeepAlive HTTP-Range connection."""
    for att in range(1, 5):
        rf = KeepAliveRangeFile(scan["url"])
        try:
            with h5py.File(rf, "r") as hf:
                ds = hf["data"]
                at = dict(ds.attrs)
                fch1 = float(at["fch1"])
                foff = float(at["foff"])
                tsamp = float(at["tsamp"])
                idx_dsn = int(round((2295.0 - fch1) / foff))
                c0_dsn = (idx_dsn // CHUNK_SIZE) * CHUNK_SIZE
                c1_dsn = c0_dsn + CHUNK_SIZE
                idx_ras = int(round((2695.0 - fch1) / foff))
                c0_ras = (idx_ras // CHUNK_SIZE) * CHUNK_SIZE
                c1_ras = c0_ras + CHUNK_SIZE
                if ds.ndim == 3:
                    slab_dsn = np.asarray(ds[:, 0, c0_dsn:c1_dsn], dtype=np.float32)
                    slab_ras = np.asarray(ds[:, 0, c0_ras:c1_ras], dtype=np.float32)
                else:
                    slab_dsn = np.asarray(ds[:, c0_dsn:c1_dsn], dtype=np.float32)
                    slab_ras = np.asarray(ds[:, c0_ras:c1_ras], dtype=np.float32)
            dsn_a, dsn_b = fch1 + foff * c0_dsn, fch1 + foff * (c1_dsn - 1)
            ras_a, ras_b = fch1 + foff * c0_ras, fch1 + foff * (c1_ras - 1)
            meta = {
                "fch1_mhz": fch1,
                "foff_mhz": foff,
                "tsamp_s": tsamp,
                "dsn_f_lo_mhz": round(min(dsn_a, dsn_b), 6),
                "dsn_f_hi_mhz": round(max(dsn_a, dsn_b), 6),
                "ras_f_lo_mhz": round(min(ras_a, ras_b), 6),
                "ras_f_hi_mhz": round(max(ras_a, ras_b), 6),
                "http_bytes_fetched": rf.bytes_read,
                "http_reqs": rf.n_reqs,
            }
            return slab_dsn, slab_ras, meta
        except Exception as exc:
            if att == 4:
                raise RuntimeError(f"Failed RAM stream {scan['filename']}: {exc}") from exc
            time.sleep(2 * att)
        finally:
            rf.close()
    raise RuntimeError(f"Unreachable stream failure {scan['filename']}")


def boxcar_1d_axis1(arr: np.ndarray, width: int) -> np.ndarray:
    if width <= 1:
        return arr
    n_t, n_f = arr.shape
    cs = np.empty((n_t, n_f + 1), dtype=np.float32)
    cs[:, 0] = 0.0
    np.cumsum(arr, axis=1, out=cs[:, 1:])
    pad_l = width // 2
    out = np.zeros_like(arr, dtype=np.float32)
    valid_w = n_f - width + 1
    if valid_w > 0:
        out[:, pad_l : pad_l + valid_w] = cs[:, width:] - cs[:, :valid_w]
    return out


def max_pool_1d(arr: np.ndarray, radius: int) -> np.ndarray:
    if radius <= 0:
        return arr
    n = arr.shape[-1]
    padded = np.pad(arr, ((0, 0), (radius, radius)), mode="constant", constant_values=-1e9) if arr.ndim == 2 else np.pad(arr, (radius, radius), mode="constant", constant_values=-1e9)
    out = padded[..., radius : radius + n].copy()
    for d in range(-radius, radius + 1):
        if d != 0:
            np.maximum(out, padded[..., radius + d : radius + d + n], out=out)
    return out


def normalize_fine_block(raw_scans: list[np.ndarray], global_start: int) -> tuple[list[np.ndarray], np.ndarray]:
    n_t, n_f = raw_scans[0].shape
    idx = global_start + np.arange(n_f, dtype=np.int32)
    valid_f = (idx >= EDGE_MASK) & (idx < (CHUNK_SIZE - EDGE_MASK)) & (np.abs(idx - COARSE_CENTER_BIN) > DC_MASK_HALF)

    n_coarse = n_f // 256
    x_fine = np.arange(n_f, dtype=np.float32)
    flat_scans: list[np.ndarray] = []
    for arr in raw_scans:
        bad_chan = ~np.all(np.isfinite(arr) & (arr > 0.0), axis=0)
        arr_c = np.where(np.isfinite(arr) & (arr > 0.0), arr, 1.0).astype(np.float32)
        if n_coarse >= 2:
            cm = np.median(arr_c[:, : n_coarse * 256].reshape(n_t, n_coarse, 256), axis=2)
            rm = np.median(cm, axis=1, keepdims=True)
            cm = np.where(cm > 0, cm, np.where(rm > 0, rm, 1.0))
            pos = (x_fine - 127.5) / 256.0
            i0 = np.clip(np.floor(pos).astype(np.int32), 0, n_coarse - 2)
            frac = np.clip(pos - i0, 0.0, 1.0).astype(np.float32)[None, :]
            bp = cm[:, i0] * (1.0 - frac) + cm[:, i0 + 1] * frac
            rel = arr_c / np.where(bp > 0, bp, 1.0) - 1.0
        else:
            mt = np.median(arr_c, axis=1, keepdims=True)
            rel = arr_c / np.where(mt > 0, mt, 1.0) - 1.0
        if np.any(bad_chan):
            rel[:, bad_chan] = 0.0
            valid_f &= ~bad_chan
        flat_scans.append(rel)

    off_stack = np.concatenate([flat_scans[1], flat_scans[3], flat_scans[5]], axis=0)
    off_t = np.ascontiguousarray(off_stack.T)
    off_med = np.median(off_t, axis=1)
    off_mad = 1.4826 * np.median(np.abs(off_t - off_med[:, None]), axis=1)

    fin_mads = off_mad[valid_f & np.isfinite(off_mad) & (off_mad > 0)]
    if fin_mads.size < 64:
        return [np.zeros((n_t, n_f), dtype=np.float32) for _ in range(6)], np.zeros(n_f, dtype=bool)
    med_mad_blk = float(np.median(fin_mads))
    valid_f &= np.isfinite(off_med) & np.isfinite(off_mad) & (off_mad > 0.25 * med_mad_blk) & (off_mad < 6.0 * med_mad_blk)
    inv_sig = np.where(valid_f, 1.0 / np.maximum(off_mad, 0.75 * med_mad_blk), 0.0).astype(np.float32)

    z_scans: list[np.ndarray] = []
    for rel in flat_scans:
        z = (rel - off_med[None, :]) * inv_sig[None, :]
        z = np.where(np.isfinite(z) & valid_f[None, :], z, 0.0).astype(np.float32)
        if np.any(valid_f):
            z -= np.median(z[:, valid_f], axis=1, keepdims=True)
            z[:, ~valid_f] = 0.0
        z_scans.append(z)
    return z_scans, valid_f


def curved_bank_snr(
    z_scan: np.ndarray,
    width: int,
    shifts: tuple[int, ...],
    curvs: tuple[int, ...],
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    n_t, n_f = z_scan.shape
    bx = boxcar_1d_axis1(z_scan, width)
    pad = 80
    bx_pad = np.pad(bx, ((0, 0), (pad, pad)), mode="constant")
    u = np.linspace(-0.5, 0.5, n_t, dtype=np.float32)
    u2 = (u * u) - (1.0 / 12.0)
    norm_fac = math.sqrt(float(n_t) * float(max(width, 1)))

    acc0 = np.sum(bx_pad[:, pad : pad + n_f], axis=0) / norm_fac
    sub0 = acc0[:: max(1, n_f // 512)]
    med0 = float(np.median(sub0))
    mad0 = 1.4826 * float(np.median(np.abs(sub0 - med0)))
    inv_mad0 = (1.0 / mad0) if mad0 > 0.05 else 1.0

    best_snr = np.full(n_f, -1e9, dtype=np.float32)
    best_d1 = np.zeros(n_f, dtype=np.int16)
    best_d2 = np.zeros(n_f, dtype=np.int16)
    lin_only_snr = np.full(n_f, -1e9, dtype=np.float32)

    for d2 in curvs:
        for d1 in shifts:
            df_vec = np.rint(d1 * u + d2 * 4.0 * u2).astype(np.int32)
            acc = bx_pad[0, pad + int(df_vec[0]) : pad + int(df_vec[0]) + n_f].copy()
            for t in range(1, n_t):
                k = int(df_vec[t])
                acc += bx_pad[t, pad + k : pad + k + n_f]
            snr_map = ((acc / norm_fac) - med0) * inv_mad0
            if d2 == 0:
                lin_only_snr = np.where(snr_map > lin_only_snr, snr_map, lin_only_snr)
            better = snr_map > best_snr
            if np.any(better):
                best_snr = np.where(better, snr_map, best_snr)
                best_d1 = np.where(better, d1, best_d1)
                best_d2 = np.where(better, d2, best_d2)
    return best_snr, best_d1, best_d2, lin_only_snr


def compute_g3_comb_score_v2(z_scan: np.ndarray) -> tuple[float, int]:
    spec0 = np.mean(z_scan, axis=0).astype(np.float64)
    if spec0.size < 512:
        return 0.0, 0
    spec = (spec0[:-2] + spec0[1:-1] + spec0[2:]) / math.sqrt(3.0)
    n_f = spec.size
    win = min(4096, n_f)
    stride = max(512, win // 2)
    starts = list(range(0, max(1, n_f - win + 1), stride))
    if starts[-1] + win < n_f and n_f >= win:
        starts.append(n_f - win)

    best_sc, best_lag = 0.0, 0
    for st in starts:
        seg_s = spec[st : st + win].copy()
        seg_s -= float(np.mean(seg_s))
        var = float(np.mean(seg_s * seg_s))
        if var <= 1e-6:
            continue
        f1 = np.fft.rfft(seg_s)
        ac = np.fft.irfft(f1 * np.conj(f1), n=win) / (float(win) * var)
        max_lag = min(1000, win // 3)
        seg = np.abs(ac[30:max_lag])
        if seg.size < 64:
            continue
        med = float(np.median(seg))
        mad = 1.4826 * float(np.median(np.abs(seg - med))) + 1e-6
        pk_i = int(np.argmax(seg))
        sc = (float(seg[pk_i]) - med) / mad
        if sc > best_sc:
            best_sc, best_lag = sc, 30 + pk_i
    return float(best_sc), int(best_lag)


def matched_g2_off_max(z_tile: list[np.ndarray], idx: int, d1_pk: int, d2_pk: int, n_f: int) -> float:
    lo, hi = max(0, idx - 32), min(n_f, idx + 33)
    peak_vals: list[float] = []
    for si in (1, 3, 5):
        s_tr = curved_bank_snr(z_tile[si], G2_WIDTH, (d1_pk,), (d2_pk,))[0][lo:hi]
        s_st = curved_bank_snr(z_tile[si], G2_WIDTH, (0,), (0,))[0][lo:hi]
        peak_vals.append(max(float(np.max(s_tr)), float(np.max(s_st))))
    return max(peak_vals)


def g4_ook_bank_snr(
    z_scan: np.ndarray,
    widths: tuple[int, ...] = G4_WIDTHS,
    shifts: tuple[int, ...] = G4_SHIFTS,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    n_t, n_f = z_scan.shape
    pad = 16
    u = np.linspace(-0.5, 0.5, n_t, dtype=np.float32)

    best_gated = np.zeros(n_f, dtype=np.float32)
    best_raw = np.zeros(n_f, dtype=np.float32)
    best_contrast = np.zeros(n_f, dtype=np.float32)
    best_w = np.ones(n_f, dtype=np.int16)
    best_d1 = np.zeros(n_f, dtype=np.int16)

    for w in widths:
        bx = boxcar_1d_axis1(z_scan, w) / math.sqrt(float(max(w, 1)))
        s0_part = np.partition(bx, -4, axis=0)[-4:, :]
        s0_top4 = np.sum(s0_part, axis=0) / 2.0
        sub0 = s0_top4[:: max(1, n_f // 512)]
        med0 = float(np.median(sub0))
        mad0 = 1.4826 * float(np.median(np.abs(sub0 - med0)))
        inv_mad0 = 1.0 / max(mad0, 0.45)

        bx_pad = np.pad(bx, ((0, 0), (pad, pad)), mode="constant")
        x_shift = np.empty((n_t, n_f), dtype=np.float32)
        for d1 in shifts:
            df_vec = np.rint(d1 * u).astype(np.int32)
            for t in range(n_t):
                k = int(df_vec[t])
                x_shift[t, :] = bx_pad[t, pad + k : pad + k + n_f]
            part4 = np.partition(x_shift, -4, axis=0)[-4:, :]
            part4_sorted = np.sort(part4, axis=0)
            f3 = part4_sorted[1, :]
            med_t = np.median(x_shift, axis=0)
            contrast = f3 - med_t
            s_top4 = np.sum(part4_sorted, axis=0) / 2.0
            z_g4 = (s_top4 - med0) * inv_mad0
            z_gated = np.where(contrast >= G4_MOD_CONTRAST_MIN, z_g4, 0.0)

            better_raw = z_g4 > best_raw
            if np.any(better_raw):
                best_raw = np.where(better_raw, z_g4, best_raw)
                best_contrast = np.where(better_raw, contrast, best_contrast)

            better_g = z_gated > best_gated
            if np.any(better_g):
                best_gated = np.where(better_g, z_gated, best_gated)
                best_w = np.where(better_g, w, best_w)
                best_d1 = np.where(better_g, d1, best_d1)
                best_contrast = np.where(better_g, contrast, best_contrast)

    return best_gated, best_raw, best_contrast, best_w, best_d1


def matched_g4_off_max(z_tile: list[np.ndarray], idx_i: int, w_pk: int, d1_pk: int, n_f: int) -> float:
    lo, hi = max(0, idx_i - max(w_pk, 16)), min(n_f, idx_i + max(w_pk, 16) + 1)
    peak_val = 0.0
    for si in (1, 3, 5):
        r_m = g4_ook_bank_snr(z_tile[si], widths=(w_pk,), shifts=(d1_pk, 0))
        peak_val = max(peak_val, float(np.max(r_m[1][lo:hi])))
    return peak_val


def evaluate_g4_cadence(z_scans: list[np.ndarray], valid_f: np.ndarray | None = None) -> dict:
    n_f = z_scans[0].shape[1]
    if valid_f is None:
        valid_f = np.ones(n_f, dtype=bool)
    on_res = [g4_ook_bank_snr(z_scans[si]) for si in (0, 2, 4)]
    on_gated_pool = np.stack([max_pool_1d(r[0], 4) for r in on_res], axis=0)
    on_raw_pool = np.stack([max_pool_1d(r[1], 4) for r in on_res], axis=0)
    on_contrast_pool = np.stack([max_pool_1d(r[2], 4) for r in on_res], axis=0)

    min3 = np.min(on_gated_pool, axis=0)
    sec = np.sort(on_gated_pool, axis=0)[1]
    sec_raw = np.sort(on_raw_pool, axis=0)[1]
    c_sec = np.sort(on_contrast_pool, axis=0)[1]

    cmask = valid_f & (sec >= G4_ON_2ND_THRESH) & (min3 >= G4_ON_MIN3_THRESH) & (c_sec >= G4_MOD_CONTRAST_MIN)
    triggers = []
    if np.any(cmask):
        idxs = np.where(cmask)[0]
        order = idxs[np.argsort(-sec[idxs])]
        taken: list[int] = []
        for idx in order:
            idx_i = int(idx)
            w_pk = int(on_res[0][3][idx_i])
            d1_pk = int(on_res[0][4][idx_i])
            sep = max(w_pk, 32)
            if any(abs(idx_i - t) < sep for t in taken):
                continue
            off_max = matched_g4_off_max(z_scans, idx_i, w_pk, d1_pk, n_f)
            s_sec = float(sec[idx_i])
            if off_max < G4_OFF_VETO:
                taken.append(idx_i)
                triggers.append({
                    "idx": idx_i, "width_bins": w_pk, "d1_bins": d1_pk,
                    "snr_a1": float(on_gated_pool[0, idx_i]), "snr_a2": float(on_gated_pool[1, idx_i]),
                    "snr_a3": float(on_gated_pool[2, idx_i]), "snr_on_min3": float(min3[idx_i]),
                    "snr_on_2nd": s_sec, "snr_off_max": off_max, "mod_contrast_2nd": float(c_sec[idx_i]),
                })

    v_gated = np.where(valid_f, sec, 0.0)
    pk_i = int(np.argmax(v_gated))
    if float(v_gated[pk_i]) <= 0.0:
        v_raw = np.where(valid_f, sec_raw, 0.0)
        pk_i = int(np.argmax(v_raw))
    w_d = int(on_res[0][3][pk_i])
    d1_d = int(on_res[0][4][pk_i])
    off_pk = matched_g4_off_max(z_scans, pk_i, w_d, d1_d, n_f)
    return {
        "hit": len(triggers) > 0, "triggers": triggers, "pk_idx": pk_i,
        "max_gated_on2": float(sec[pk_i]), "max_raw_on2": float(sec_raw[pk_i]),
        "peak_contrast": float(c_sec[pk_i]), "peak_off_max": round(off_pk, 3),
    }


def evaluate_tile_all(z_tile: list[np.ndarray], include_classical: bool = True) -> dict:
    n_t, n_f = z_tile[0].shape
    g1_hit = g2_hit = cls_hit = False
    g1_best = g2_best = cls_best = 0.0

    for w in G1_WIDTHS:
        sh = G1_SHIFTS_FINE if w <= 4 else G1_SHIFTS_WIDE
        on_s, lin_on = [], []
        for si in (0, 2, 4):
            s, _, _, ls = curved_bank_snr(z_tile[si], w, sh, G1_CURVS)
            on_s.append(s)
            if w == 1 and include_classical:
                lin_on.append(ls)
        on_st = np.stack(on_s, axis=0)
        min3 = np.min(on_st, axis=0)
        sec = np.sort(on_st, axis=0)[1]
        pk = int(np.argmax(np.maximum(min3, sec * 0.72)))
        s_min3, s_sec = float(min3[pk]), float(sec[pk])
        g1_best = max(g1_best, s_min3, s_sec)
        if s_min3 >= THRESH_ALL3 or s_sec >= THRESH_2OF3:
            off_s = [curved_bank_snr(z_tile[si], w, sh, G1_CURVS)[0] for si in (1, 3, 5)]
            lo, hi = max(0, pk - w - 32), min(n_f, pk + w + 33)
            if float(np.max(np.stack(off_s, axis=0)[:, lo:hi])) < OFF_VETO:
                g1_hit = True
        if w == 1 and include_classical:
            c_st = np.stack(lin_on, axis=0)
            c_min3 = np.min(c_st, axis=0)
            c_sec = np.sort(c_st, axis=0)[1]
            cpk = int(np.argmax(c_min3))
            cls_best = max(cls_best, float(c_min3[cpk]))
            if float(c_min3[cpk]) >= CLASSICAL_THRESH or float(c_sec[cpk]) >= THRESH_2OF3:
                off_c = [curved_bank_snr(z_tile[si], 1, sh, (0,))[0] for si in (1, 3, 5)]
                lo, hi = max(0, cpk - 32), min(n_f, cpk + 33)
                if float(np.max(np.stack(off_c, axis=0)[:, lo:hi])) < OFF_VETO:
                    cls_hit = True

    on_res_g2 = [curved_bank_snr(z_tile[si], G2_WIDTH, G2_SHIFTS, G2_CURVS) for si in (0, 2, 4)]
    on_st_g2 = np.stack([r[0] for r in on_res_g2], axis=0)
    min3_g2 = np.min(on_st_g2, axis=0)
    sec_g2 = np.sort(on_st_g2, axis=0)[1]
    pk_g2 = int(np.argmax(np.maximum(min3_g2, sec_g2 * 0.72)))
    g2_min3, g2_sec = float(min3_g2[pk_g2]), float(sec_g2[pk_g2])
    g2_best = max(g2_min3, g2_sec)
    if g2_min3 >= THRESH_ALL3 or g2_sec >= THRESH_2OF3:
        d1_pk, d2_pk = int(on_res_g2[0][1][pk_g2]), int(on_res_g2[0][2][pk_g2])
        if matched_g2_off_max(z_tile, pk_g2, d1_pk, d2_pk, n_f) < G2_OFF_VETO:
            g2_hit = True

    comb_on = [compute_g3_comb_score_v2(z_tile[si])[0] for si in (0, 2, 4)]
    comb_off = [compute_g3_comb_score_v2(z_tile[si])[0] for si in (1, 3, 5)]
    c_2nd = float(sorted(comb_on)[1])
    c_off_max = float(max(comb_off))
    g3_hit = (c_2nd >= G3_COMB_ON_THRESH) and (c_off_max < G3_COMB_OFF_MAX) and (c_2nd / max(c_off_max, 1.0) >= G3_COMB_RATIO)

    g4_res = evaluate_g4_cadence(z_tile)
    return {
        "g1_hit": g1_hit, "g1_snr": round(g1_best, 3),
        "g2_hit": g2_hit, "g2_snr": round(g2_best, 3),
        "g3_hit": g3_hit, "g3_comb_on2": round(c_2nd, 3), "g3_comb_off": round(c_off_max, 3),
        "g4_hit": bool(g4_res["hit"]), "g4_snr": round(g4_res["max_gated_on2"], 3),
        "g4_contrast": round(g4_res["peak_contrast"], 3),
        "classical_hit": cls_hit, "classical_snr": round(cls_best, 3),
    }


def inject_fine_signal(base: list[np.ndarray], kind: str, rng: np.random.Generator) -> tuple[list[np.ndarray], float]:
    out = [z.copy() for z in base]
    n_t, n_f = out[0].shape
    u = np.linspace(-0.5, 0.5, n_t, dtype=np.float32)
    u2 = (u * u) - (1.0 / 12.0)
    cols = np.arange(n_f, dtype=np.float32)[None, :]

    if kind == "GAJJAR_PLASMA_10_350HZ":
        f0 = float(rng.integers(250, n_f - 250))
        sig_f = float(rng.uniform(6.0, 45.0))
        d1 = float(rng.uniform(-24.0, 24.0))
        amp = float(rng.uniform(0.75, 1.25))
        fc = (f0 + d1 * u)[:, None]
        prof = amp * np.exp(-0.5 * ((cols - fc) / sig_f) ** 2).astype(np.float32)
        for si in (0, 2, 4):
            out[si] += prof
        eff = amp * math.sqrt(n_t * math.sqrt(math.pi) * sig_f)
    elif kind == "FINE_CURVED_ORBITAL":
        f0 = float(rng.integers(250, n_f - 250))
        d1 = float(rng.uniform(-24.0, 24.0))
        d2 = float(rng.choice([-1.0, 1.0]) * rng.uniform(24.0, 46.0))
        sig_f = float(rng.uniform(0.8, 1.2))
        amp = float(rng.uniform(3.8, 5.0))
        fc = (f0 + d1 * u + d2 * 4.0 * u2)[:, None]
        prof = amp * np.exp(-0.5 * ((cols - fc) / sig_f) ** 2).astype(np.float32)
        for si in (0, 2, 4):
            out[si] += prof
        eff = amp * math.sqrt(n_t * max(1.0, sig_f * 1.8))
    elif kind == "FINE_HARMONIC_COMB":
        f0 = float(rng.integers(200, n_f - 2600))
        spacing = int(rng.integers(80, 260))
        n_teeth, sig_f = 10, 1.4
        amp = float(rng.uniform(1.6, 2.2))
        prof = np.zeros((1, n_f), dtype=np.float32)
        for k in range(n_teeth):
            prof += amp * np.exp(-0.5 * ((cols - (f0 + k * spacing)) / sig_f) ** 2).astype(np.float32)
        for si in (0, 2, 4):
            out[si] += prof
        eff = amp * math.sqrt(n_t * n_teeth * 2.0 * sig_f)
    elif kind == "TEMPORAL_OOK_PACKET_BURST":
        f0 = float(rng.integers(250, n_f - 250))
        d1 = float(rng.uniform(-7.0, 7.0))
        sig_f = float(rng.choice([0.9, 1.8, 5.5]))
        base_amp = float(rng.uniform(4.8, 6.2)) if sig_f < 1.2 else (float(rng.uniform(2.6, 3.6)) if sig_f < 3.0 else float(rng.uniform(1.55, 2.25)))
        n_active = 4
        fc = (f0 + d1 * u)[:, None]
        spatial = base_amp * np.exp(-0.5 * ((cols - fc) / sig_f) ** 2).astype(np.float32)
        is_ook = bool(rng.random() < 0.5)
        for si in (0, 2, 4):
            mask = np.zeros((n_t, 1), dtype=np.float32)
            if is_ook:
                slots = rng.choice(n_t, size=n_active, replace=False)
                mask[slots, 0] = 1.0
            else:
                t_start = int(rng.integers(0, n_t - n_active + 1))
                mask[t_start : t_start + n_active, 0] = 1.0
            out[si] += spatial * mask
        eff = base_amp * math.sqrt(n_active * math.sqrt(math.pi) * sig_f)
    elif kind == "NULL_NOISE_FPR":
        eff = 0.0
    else:
        raise ValueError(kind)
    return out, float(eff)


def extract_window_cutout(z_scans: list[np.ndarray], center_idx: int) -> np.ndarray:
    plo = max(0, int(center_idx) - 128)
    phi = min(BLOCK_CHANS, plo + 256)
    plo = phi - 256
    return np.stack([z[:, plo:phi] for z in z_scans], axis=0).astype(np.float32)


def analyze_one_slab(
    star: str,
    slab_name: str,
    slabs: list[np.ndarray],
    dist_pc: float,
    foff: float,
    f_lo: float,
    f_hi: float,
    n_t: int,
) -> dict:
    f_start = f_hi if foff < 0 else f_lo
    triggers: list[dict] = []
    diags: list[dict] = []
    quiet_pool: list[tuple[str, str, float, list[np.ndarray]]] = []
    cutouts: dict[str, np.ndarray] = {}
    best_tails: dict[str, tuple[float, int, float, np.ndarray]] = {}
    bp_freqs: list[float] = []
    bp_rfi: list[float] = []
    valid_tot = 0
    cut_n = 0

    for blk in range(N_BLOCKS_PER_SLAB):
        c0 = blk * BLOCK_CHANS
        c1 = c0 + BLOCK_CHANS
        raw = [np.asarray(sl[:n_t, c0:c1], dtype=np.float32) for sl in slabs]
        z_scans, valid_f = normalize_fine_block(raw, c0)
        n_val = int(np.sum(valid_f))
        valid_tot += n_val
        if n_val < 512:
            continue
        freqs = f_start + foff * (c0 + np.arange(BLOCK_CHANS, dtype=np.float64))
        fc_mid = float(np.mean(freqs))
        rfi_frac = float(np.mean(np.abs(np.stack(z_scans, axis=0)[:, :, valid_f]) > 5.0))
        bp_freqs.append(fc_mid)
        bp_rfi.append(rfi_frac)

        # G1
        g1_blk_max, g1_blk_off, g1_pk_idx = 0.0, 0.0, BLOCK_CHANS // 2
        for w in G1_WIDTHS:
            sh = G1_SHIFTS_FINE if w <= 4 else G1_SHIFTS_WIDE
            on_res = [curved_bank_snr(z_scans[si], w, sh, G1_CURVS) for si in (0, 2, 4)]
            on_st = np.stack([r[0] for r in on_res], axis=0)
            min3 = np.min(on_st, axis=0)
            sec = np.sort(on_st, axis=0)[1]
            v_score = np.where(valid_f, np.maximum(min3, sec), -1e9)
            pk_b = int(np.argmax(v_score))
            if float(sec[pk_b]) > g1_blk_max:
                g1_blk_max = float(sec[pk_b])
                g1_pk_idx = pk_b
            cmask = valid_f & ((min3 >= THRESH_ALL3) | (sec >= THRESH_2OF3))
            if np.any(cmask):
                off_st = np.stack([curved_bank_snr(z_scans[si], w, sh, G1_CURVS)[0] for si in (1, 3, 5)], axis=0)
                lo_b, hi_b = max(0, pk_b - w - 32), min(BLOCK_CHANS, pk_b + w + 33)
                g1_blk_off = max(g1_blk_off, float(np.max(off_st[:, lo_b:hi_b])))
                idxs = np.where(cmask)[0]
                order = idxs[np.argsort(-np.maximum(min3[idxs], sec[idxs]))]
                taken: list[int] = []
                sep = max(w, 32)
                for idx in order:
                    if any(abs(int(idx) - t) < sep for t in taken):
                        continue
                    lo, hi = max(0, int(idx) - w - 32), min(BLOCK_CHANS, int(idx) + w + 33)
                    off_max = float(np.max(off_st[:, lo:hi]))
                    if off_max < OFF_VETO:
                        taken.append(int(idx))
                        ck = ""
                        if cut_n < 10:
                            ck = f"TRIG_{star}_{slab_name}_G1_{freqs[idx]:.6f}".replace(".", "_")
                            cutouts[ck] = extract_window_cutout(z_scans, int(idx))
                            cut_n += 1
                        triggers.append({
                            "star": star, "slab": slab_name, "block": blk, "dist_pc": dist_pc,
                            "channel": "G1_GAJJAR_PLASMA_BROADENED", "global_ch": c0 + int(idx),
                            "freq_mhz": round(float(freqs[idx]), 7), "width_bins": w,
                            "d1_bins": int(on_res[0][1][idx]), "d2_bins": int(on_res[0][2][idx]),
                            "snr_a1": round(float(on_st[0, idx]), 3), "snr_a2": round(float(on_st[1, idx]), 3),
                            "snr_a3": round(float(on_st[2, idx]), 3), "snr_on_min3": round(float(min3[idx]), 3),
                            "snr_on_2nd": round(float(sec[idx]), 3), "snr_off_max": round(off_max, 3),
                            "mod_contrast": 0.0, "comb_lag_bins": 0, "cutout_key": ck,
                        })

        # G2
        on_res_g2 = [curved_bank_snr(z_scans[si], G2_WIDTH, G2_SHIFTS, G2_CURVS) for si in (0, 2, 4)]
        on_st_g2 = np.stack([r[0] for r in on_res_g2], axis=0)
        min3_g2 = np.min(on_st_g2, axis=0)
        sec_g2 = np.sort(on_st_g2, axis=0)[1]
        v_g2 = np.where(valid_f, np.maximum(min3_g2, sec_g2), -1e9)
        pk_g2 = int(np.argmax(v_g2))
        g2_blk_max = float(sec_g2[pk_g2])
        g2_blk_off = 0.0
        cmask_g2 = valid_f & ((min3_g2 >= THRESH_ALL3) | (sec_g2 >= THRESH_2OF3))
        if np.any(cmask_g2):
            idxs = np.where(cmask_g2)[0]
            order = idxs[np.argsort(-np.maximum(min3_g2[idxs], sec_g2[idxs]))]
            taken_g2: list[int] = []
            for idx in order:
                if any(abs(int(idx) - t) < 32 for t in taken_g2):
                    continue
                d1_pk, d2_pk = int(on_res_g2[0][1][idx]), int(on_res_g2[0][2][idx])
                off_max = matched_g2_off_max(z_scans, int(idx), d1_pk, d2_pk, BLOCK_CHANS)
                g2_blk_off = max(g2_blk_off, off_max)
                if off_max < G2_OFF_VETO:
                    taken_g2.append(int(idx))
                    ck = ""
                    if cut_n < 10:
                        ck = f"TRIG_{star}_{slab_name}_G2_{freqs[idx]:.6f}".replace(".", "_")
                        cutouts[ck] = extract_window_cutout(z_scans, int(idx))
                        cut_n += 1
                    triggers.append({
                        "star": star, "slab": slab_name, "block": blk, "dist_pc": dist_pc,
                        "channel": "G2_PARABOLIC_DECHIRP", "global_ch": c0 + int(idx),
                        "freq_mhz": round(float(freqs[idx]), 7), "width_bins": G2_WIDTH,
                        "d1_bins": d1_pk, "d2_bins": d2_pk,
                        "snr_a1": round(float(on_st_g2[0, idx]), 3), "snr_a2": round(float(on_st_g2[1, idx]), 3),
                        "snr_a3": round(float(on_st_g2[2, idx]), 3), "snr_on_min3": round(float(min3_g2[idx]), 3),
                        "snr_on_2nd": round(float(sec_g2[idx]), 3), "snr_off_max": round(off_max, 3),
                        "mod_contrast": 0.0, "comb_lag_bins": 0, "cutout_key": ck,
                    })

        # G3
        comb_res = [compute_g3_comb_score_v2(z_scans[si]) for si in range(6)]
        on_c = [comb_res[si][0] for si in (0, 2, 4)]
        off_c = [comb_res[si][0] for si in (1, 3, 5)]
        c_2nd = float(sorted(on_c)[1])
        c_off = float(max(off_c))
        if c_2nd >= G3_COMB_ON_THRESH and c_off < G3_COMB_OFF_MAX and (c_2nd / max(c_off, 1.0) >= G3_COMB_RATIO):
            ck = f"TRIG_{star}_{slab_name}_G3_{fc_mid:.5f}".replace(".", "_")
            if cut_n < 10:
                cutouts[ck] = extract_window_cutout(z_scans, BLOCK_CHANS // 2)
                cut_n += 1
            triggers.append({
                "star": star, "slab": slab_name, "block": blk, "dist_pc": dist_pc,
                "channel": "G3_FINE_SPECTRAL_COMB_V2", "global_ch": c0 + BLOCK_CHANS // 2,
                "freq_mhz": round(fc_mid, 6), "width_bins": BLOCK_CHANS, "d1_bins": 0, "d2_bins": 0,
                "snr_a1": round(on_c[0], 3), "snr_a2": round(on_c[1], 3), "snr_a3": round(on_c[2], 3),
                "snr_on_min3": round(min(on_c), 3), "snr_on_2nd": round(c_2nd, 3), "snr_off_max": round(c_off, 3),
                "mod_contrast": 0.0, "comb_lag_bins": comb_res[0][1], "cutout_key": ck,
            })

        # G4
        g4_blk = evaluate_g4_cadence(z_scans, valid_f=valid_f)
        for tr4 in g4_blk["triggers"]:
            idx = tr4["idx"]
            ck = ""
            if cut_n < 10:
                ck = f"TRIG_{star}_{slab_name}_G4_{freqs[idx]:.6f}".replace(".", "_")
                cutouts[ck] = extract_window_cutout(z_scans, idx)
                cut_n += 1
            triggers.append({
                "star": star, "slab": slab_name, "block": blk, "dist_pc": dist_pc,
                "channel": "G4_TEMPORAL_OOK_PACKET_BURST", "global_ch": c0 + idx,
                "freq_mhz": round(float(freqs[idx]), 7), "width_bins": tr4["width_bins"],
                "d1_bins": tr4["d1_bins"], "d2_bins": 0,
                "snr_a1": round(tr4["snr_a1"], 3), "snr_a2": round(tr4["snr_a2"], 3),
                "snr_a3": round(tr4["snr_a3"], 3), "snr_on_min3": round(tr4["snr_on_min3"], 3),
                "snr_on_2nd": round(tr4["snr_on_2nd"], 3), "snr_off_max": round(tr4["snr_off_max"], 3),
                "mod_contrast": round(tr4["mod_contrast_2nd"], 3), "comb_lag_bins": 0, "cutout_key": ck,
            })

        # Track top sub-gate tail per channel on this slab for compact Stage 3 inspection
        for ch_name, sc_val, pk_pos, fq_pos in [
            ("G1", g1_blk_max, g1_pk_idx, float(freqs[g1_pk_idx])),
            ("G2", g2_blk_max, pk_g2, float(freqs[pk_g2])),
            ("G3", c_2nd, BLOCK_CHANS // 2, fc_mid),
            ("G4", g4_blk["max_gated_on2"] if g4_blk["max_gated_on2"] > 0 else g4_blk["max_raw_on2"], g4_blk["pk_idx"], float(freqs[g4_blk["pk_idx"]])),
        ]:
            prev = best_tails.get(ch_name)
            if prev is None or sc_val > prev[0]:
                best_tails[ch_name] = (float(sc_val), int(blk), round(fq_pos, 6), extract_window_cutout(z_scans, pk_pos))

        diags.append({
            "star": star, "slab": slab_name, "block": blk, "freq_center_mhz": round(fc_mid, 5),
            "rfi_5sig_pct": round(100.0 * rfi_frac, 4),
            "g1_on2": round(g1_blk_max, 3), "g1_off": round(g1_blk_off, 3),
            "g2_on2": round(g2_blk_max, 3), "g2_off": round(g2_blk_off, 3),
            "comb_on2": round(c_2nd, 3), "comb_off_max": round(c_off, 3),
            "g4_on2": round(g4_blk["max_gated_on2"], 3), "g4_raw_on2": round(g4_blk["max_raw_on2"], 3),
            "g4_contrast": round(g4_blk["peak_contrast"], 3), "g4_off": round(g4_blk["peak_off_max"], 3),
        })

        if len(quiet_pool) < 2 and blk % 7 == 3 and rfi_frac < 0.002 and c_2nd < 8.5 and c_off < 8.5 and abs(c0 + BLOCK_CHANS // 2 - COARSE_CENTER_BIN) > 16384:
            quiet_pool.append((star, slab_name, fc_mid, [z[:, 4096:8192].copy() for z in z_scans]))

    for ch_name, (sc_v, blk_i, fq_v, arr_c) in best_tails.items():
        cutouts[f"TAIL_{star}_{slab_name}_{ch_name}_B{blk_i}"] = arr_c
    cutouts[f"BP_FREQ_{star}_{slab_name}"] = np.array(bp_freqs, dtype=np.float32)
    cutouts[f"BP_RFI_{star}_{slab_name}"] = np.array(bp_rfi, dtype=np.float32)
    if bp_freqs and len(quiet_pool) > 0:
        cutouts[f"FLAG_{star}_{slab_name}_REF"] = np.stack([a[:, :256] for a in quiet_pool[0][3]], axis=0).astype(np.float32)

    return {
        "triggers": triggers, "diags": diags, "quiet": quiet_pool, "cutouts": cutouts,
        "valid_tot": valid_tot, "mean_rfi_pct": round(100.0 * float(np.mean(bp_rfi)), 5) if bp_rfi else 0.0,
        "bw_clean_mhz": round(float(valid_tot) * abs(foff), 4),
    }


def process_one_star(cad: dict, ckpt_tag: str = "prod") -> dict:
    star = cad["star"]
    ckpt_json = CKPT_DIR / f"{ckpt_tag}_{star}.json"
    ckpt_npz = CKPT_DIR / f"{ckpt_tag}_{star}_arrays.npz"
    if ckpt_tag == "prod" and ckpt_json.exists() and ckpt_npz.exists():
        saved = json.loads(ckpt_json.read_text(encoding="utf-8"))
        qz = np.load(ckpt_npz)
        q_list = []
        for qi in range(int(qz["n_q"])):
            q_list.append((str(qz[f"st_{qi}"]), str(qz[f"sl_{qi}"]), float(qz[f"fq_{qi}"]), [qz[f"arr_{qi}_{si}"].copy() for si in range(6)]))
        cuts = {k: qz[k].copy() for k in qz.files if k.startswith(("BP_", "TRIG_", "TAIL_", "FLAG_"))}
        print(f"  [RESUME {star}] loaded checkpoint ({saved['summary']['bw_clean_mhz']:.3f} MHz)", flush=True)
        return {"summary": saved["summary"], "triggers": saved["triggers"], "diags": saved["diags"], "quiet": q_list, "cutouts": cuts}

    dist_pc = float(cad["dist_pc"])
    n_exo = int(cad["n_exoplanets"])
    t_s0 = time.time()

    # Sequential single-thread HDF5 reads inside worker process -> zero libhdf5 thread contention!
    dsn_slabs, ras_slabs, metas = [], [], []
    for scan in cad["scans"]:
        sd, sr, m = stream_one_scan_dual_slabs(scan)
        dsn_slabs.append(sd)
        ras_slabs.append(sr)
        metas.append(m)

    bytes_fetched = sum(int(m["http_bytes_fetched"]) for m in metas)
    reqs_cnt = sum(int(m["http_reqs"]) for m in metas)
    n_t = min(min(int(sl.shape[0]) for sl in dsn_slabs), min(int(sl.shape[0]) for sl in ras_slabs))
    foff = float(metas[0]["foff_mhz"])
    tsamp = float(metas[0]["tsamp_s"])
    df_hz = abs(foff) * 1e6
    t_obs_s = float(n_t) * tsamp

    res_dsn = analyze_one_slab(star, "DSN_2295", dsn_slabs, dist_pc, foff, metas[0]["dsn_f_lo_mhz"], metas[0]["dsn_f_hi_mhz"], n_t)
    del dsn_slabs
    gc.collect()

    res_ras = analyze_one_slab(star, "RAS_2695", ras_slabs, dist_pc, foff, metas[0]["ras_f_lo_mhz"], metas[0]["ras_f_hi_mhz"], n_t)
    del ras_slabs
    gc.collect()

    triggers = res_dsn["triggers"] + res_ras["triggers"]
    diags = res_dsn["diags"] + res_ras["diags"]
    quiet_pool = res_dsn["quiet"] + res_ras["quiet"]
    cutouts = {**res_dsn["cutouts"], **res_ras["cutouts"]}

    d_m = dist_pc * 3.0856775814913673e16
    s_w1 = 10.0 * GBT_SEFD_JY / math.sqrt(2.0 * df_hz * t_obs_s)
    eirp_w1 = 4.0 * math.pi * (d_m ** 2) * (s_w1 * 1e-26) * df_hz
    eirp_g4_pkt = eirp_w1 * math.sqrt(float(n_t) / 4.0)

    c_sum = {
        "star": star, "common_name": cad.get("common_name", star), "sp_type": cad.get("sp_type", ""),
        "priority_cohort": cad.get("priority_cohort", ""), "etz_now": bool(cad.get("etz_now")),
        "etz_any_5kyr": bool(cad.get("etz_any_5kyr")), "ruwe": float(cad.get("ruwe", 1.0)),
        "cadence_id": cad["cadence_id"], "ra_deg": cad["ra_deg"], "dec_deg": cad["dec_deg"],
        "dist_pc": round(dist_pc, 4), "n_exoplanets": n_exo,
        "n_time": n_t, "tsamp_s": round(tsamp, 4), "t_obs_s": round(t_obs_s, 2), "df_hz": round(df_hz, 4),
        "dsn_bw_mhz": res_dsn["bw_clean_mhz"], "ras_bw_mhz": res_ras["bw_clean_mhz"],
        "bw_clean_mhz": round(res_dsn["bw_clean_mhz"] + res_ras["bw_clean_mhz"], 4),
        "blocks_clean": len(diags),
        "dsn_rfi_5sig_pct": res_dsn["mean_rfi_pct"], "ras_rfi_5sig_pct": res_ras["mean_rfi_pct"],
        "mean_rfi_5sig_pct": round(0.5 * (res_dsn["mean_rfi_pct"] + res_ras["mean_rfi_pct"]), 5),
        "http_bytes_fetched": bytes_fetched, "http_reqs": reqs_cnt,
        "remote_bytes_total": sum(int(s["remote_bytes"]) for s in cad["scans"]),
        "s_min_10sig_w1_jy": round(s_w1, 4), "eirp_w1_gw": round(eirp_w1 / 1e9, 4),
        "eirp_g4_packet_w1_gw": round(eirp_g4_pkt / 1e9, 4),
        "g1_triggers": sum(1 for t in triggers if t["channel"] == "G1_GAJJAR_PLASMA_BROADENED"),
        "g2_triggers": sum(1 for t in triggers if t["channel"] == "G2_PARABOLIC_DECHIRP"),
        "g3_triggers": sum(1 for t in triggers if t["channel"] == "G3_FINE_SPECTRAL_COMB_V2"),
        "g4_triggers": sum(1 for t in triggers if t["channel"] == "G4_TEMPORAL_OOK_PACKET_BURST"),
        "total_triggers": len(triggers),
    }

    CKPT_DIR.mkdir(parents=True, exist_ok=True)
    ckpt_json.write_text(json.dumps({"summary": c_sum, "triggers": triggers, "diags": diags}), encoding="utf-8")
    q_save: dict[str, object] = {"n_q": np.array(len(quiet_pool), dtype=np.int32), **cutouts}
    for qi, (st_q, sl_q, fq_q, arrs_q) in enumerate(quiet_pool):
        q_save[f"st_{qi}"] = np.array(st_q)
        q_save[f"sl_{qi}"] = np.array(sl_q)
        q_save[f"fq_{qi}"] = np.array(fq_q, dtype=np.float64)
        for si in range(6):
            q_save[f"arr_{qi}_{si}"] = arrs_q[si]
    np.savez_compressed(ckpt_npz, **q_save)

    dt = time.time() - t_s0
    print(
        f"  -> {star} ({c_sum['priority_cohort'][:8]}, {dist_pc:.2f}pc, etz={cad.get('etz_any_5kyr')}): "
        f"BW={c_sum['bw_clean_mhz']:.3f} MHz, DSN_RFI={res_dsn['mean_rfi_pct']:.3f}% RAS_RFI={res_ras['mean_rfi_pct']:.3f}%, "
        f"HTTP={bytes_fetched/1e6:.1f} MB in {dt:.1f}s, trig={len(triggers)}",
        flush=True,
    )
    return {"summary": c_sum, "triggers": triggers, "diags": diags, "quiet": quiet_pool, "cutouts": cutouts}


def _star_worker(args: tuple[dict, str]) -> dict:
    return process_one_star(args[0], ckpt_tag=args[1])


def run_bench_worker(args: tuple[str, int, list, int]) -> tuple[str, dict, list[dict], np.ndarray | None]:
    kind, n_trials, pool, seed = args
    rng = np.random.default_rng(seed)
    n_hit = n_cls = g1_h = g2_h = g3_h = g4_h = 0
    rows: list[dict] = []
    rep = None
    for tr in range(n_trials):
        st, sl_nm, fq, base = pool[(tr * 7 + len(kind)) % len(pool)]
        inj, eff = inject_fine_signal(base, kind, rng)
        ev = evaluate_tile_all(inj, include_classical=True)
        hit = bool(ev["g1_hit"] or ev["g2_hit"] or ev["g3_hit"] or ev["g4_hit"])
        if ev["g1_hit"]: g1_h += 1
        if ev["g2_hit"]: g2_h += 1
        if ev["g3_hit"]: g3_h += 1
        if ev["g4_hit"]: g4_h += 1
        if hit: n_hit += 1
        if ev["classical_hit"]: n_cls += 1
        if tr == 5 and kind != "NULL_NOISE_FPR":
            rep = np.stack([s[:, :600] for s in inj], axis=0).astype(np.float32)
        rows.append({
            "trial_id": f"{kind}_{tr:03d}", "morphology": kind, "host_noise": st, "slab": sl_nm,
            "freq_mhz": round(fq, 4), "eff_snr_injected": round(eff, 2),
            "n25_detected": int(hit), "classical_1bin_detected": int(ev["classical_hit"]),
            "g1_hit": int(ev["g1_hit"]), "g2_hit": int(ev["g2_hit"]), "g3_hit": int(ev["g3_hit"]), "g4_hit": int(ev["g4_hit"]),
            "g1_snr": ev["g1_snr"], "g2_snr": ev["g2_snr"], "g3_comb": ev["g3_comb_on2"],
            "g4_snr": ev["g4_snr"], "g4_contrast": ev["g4_contrast"], "classical_snr": ev["classical_snr"],
        })
    b_sum = {
        "trials": n_trials, "n25_positive": n_hit, "n25_rate": round(n_hit / float(n_trials), 4),
        "classical_1bin_positive": n_cls, "classical_1bin_rate": round(n_cls / float(n_trials), 4),
        "g1_hits": g1_h, "g2_hits": g2_h, "g3_hits": g3_h, "g4_hits": g4_h,
    }
    print(f"  [BENCH {kind:26s}] N25={n_hit}/{n_trials} ({100*n_hit/n_trials:5.2f}%) vs Classical={n_cls}/{n_trials} ({100*n_cls/n_trials:5.2f}%)", flush=True)
    return kind, b_sum, rows, rep


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true", help="Run 2 stars + 100-trial mini-benchmark")
    ap.add_argument("--star-workers", type=int, default=2, help="Isolated worker processes (safe against libhdf5 mutex)")
    args = ap.parse_args()

    t0 = time.time()
    RES.mkdir(parents=True, exist_ok=True)
    CKPT_DIR.mkdir(parents=True, exist_ok=True)
    man = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    cads = man["cadences"][:2] if args.dry_run else man["cadences"]
    ckpt_tag = "dry" if args.dry_run else "prod"
    trials_per_morph = 20 if args.dry_run else 400

    print(f"[N25 {'DRY-RUN' if args.dry_run else 'PRODUCTION'}] Starting {len(cads)} stars ({len(cads)*6} remote scans, 2 slabs/star) with ProcessPool={args.star_workers} ...", flush=True)
    cad_sums, triggers, diags, quiet_pool = [], [], [], []
    cutouts: dict[str, np.ndarray] = {}

    if args.star_workers <= 1:
        for cad in cads:
            res = process_one_star(cad, ckpt_tag=ckpt_tag)
            cad_sums.append(res["summary"]); triggers.extend(res["triggers"]); diags.extend(res["diags"]); quiet_pool.extend(res["quiet"]); cutouts.update(res["cutouts"])
    else:
        with ProcessPoolExecutor(max_workers=args.star_workers) as ex:
            for res in ex.map(_star_worker, [(c, ckpt_tag) for c in cads]):
                cad_sums.append(res["summary"]); triggers.extend(res["triggers"]); diags.extend(res["diags"]); quiet_pool.extend(res["quiet"]); cutouts.update(res["cutouts"])

    print(f"[N25] Running {trials_per_morph * 5}-trial 4-channel S-band real-noise benchmark (pool={len(quiet_pool)} tiles) ...", flush=True)
    if len(quiet_pool) < 4:
        raise RuntimeError(f"Too few quiet tiles: {len(quiet_pool)}")
    specs = [
        ("GAJJAR_PLASMA_10_350HZ", trials_per_morph, 2026113011),
        ("FINE_CURVED_ORBITAL", trials_per_morph, 2026113012),
        ("FINE_HARMONIC_COMB", trials_per_morph, 2026113013),
        ("TEMPORAL_OOK_PACKET_BURST", trials_per_morph, 2026113014),
        ("NULL_NOISE_FPR", trials_per_morph, 2026113015),
    ]
    bench_summary: dict[str, dict] = {}
    inj_rows: list[dict] = []
    with ProcessPoolExecutor(max_workers=min(5, os.cpu_count() or 4)) as ex:
        for kind, b_sum, rows, rep in ex.map(run_bench_worker, [(k, nt, quiet_pool, sd) for k, nt, sd in specs]):
            bench_summary[kind] = b_sum
            inj_rows.extend(rows)
            if rep is not None:
                cutouts[f"INJ_{kind}"] = rep

    sig_classes = ("GAJJAR_PLASMA_10_350HZ", "FINE_CURVED_ORBITAL", "FINE_HARMONIC_COMB", "TEMPORAL_OOK_PACKET_BURST")
    mean_n25 = sum(bench_summary[k]["n25_rate"] for k in sig_classes) / 4.0
    mean_cls = sum(bench_summary[k]["classical_1bin_rate"] for k in sig_classes) / 4.0
    null_fpr = bench_summary["NULL_NOISE_FPR"]["n25_rate"]
    max_rss_kb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss

    if args.dry_run:
        dry_rep = {
            "elapsed_s": round(time.time() - t0, 2),
            "stars_tested": len(cad_sums),
            "blocks_clean": sum(c["blocks_clean"] for c in cad_sums),
            "trials_total": len(inj_rows),
            "mean_4ch_completeness": round(mean_n25, 4),
            "classical_1bin_completeness": round(mean_cls, 4),
            "null_fpr": round(null_fpr, 4),
            "max_rss_kb": max_rss_kb,
            "triggers_in_dry_run": len(triggers),
            "per_morphology": bench_summary,
            "http_bytes_fetched": sum(c["http_bytes_fetched"] for c in cad_sums),
        }
        (RES / "dry_run_summary.json").write_text(json.dumps(dry_rep, indent=2), encoding="utf-8")
        print(f"[N25 DRY-RUN] Done in {dry_rep['elapsed_s']}s. RSS={max_rss_kb} KB, Mean 4ch={100*mean_n25:.2f}% vs Cls={100*mean_cls:.2f}%, Null FPR={100*null_fpr:.2f}%", flush=True)
        return 0

    with (RES / "N25_CADENCE_SUMMARY.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(cad_sums[0].keys())); w.writeheader(); w.writerows(cad_sums)

    tfields = [
        "star", "slab", "block", "dist_pc", "channel", "global_ch", "freq_mhz", "width_bins", "d1_bins", "d2_bins",
        "snr_a1", "snr_a2", "snr_a3", "snr_on_min3", "snr_on_2nd", "snr_off_max", "mod_contrast", "comb_lag_bins", "cutout_key",
    ]
    with (RES / "N25_STAGE2_TRIGGERS.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=tfields); w.writeheader(); w.writerows(triggers)

    with (RES / "N25_INJECTION_BENCHMARK.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(inj_rows[0].keys())); w.writeheader(); w.writerows(inj_rows)

    with (RES / "N25_BLOCK_DIAGNOSTICS.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(diags[0].keys())); w.writeheader(); w.writerows(diags)

    # Keep only top 4 TAIL_* per channel across the survey + all TRIG_*, BP_*, INJ_*, and first 4 FLAG_* cutouts (<20 MB)
    keep_cuts: dict[str, np.ndarray] = {}
    for k, arr in cutouts.items():
        if k.startswith(("TRIG_", "BP_", "INJ_")):
            keep_cuts[k] = arr
    flag_keys = sorted(k for k in cutouts if k.startswith("FLAG_"))[:4]
    for fk in flag_keys:
        keep_cuts[fk] = cutouts[fk]

    # Match top 4 tail blocks per channel from diags
    tail_defs = [
        ("G1", "g1_on2"),
        ("G2", "g2_on2"),
        ("G3", "comb_on2"),
        ("G4", "g4_on2"),
    ]
    for ch_s, col_nm in tail_defs:
        top4 = sorted(diags, key=lambda d: -float(d[col_nm]))[:4]
        for d in top4:
            tk = f"TAIL_{d['star']}_{d['slab']}_{ch_s}_B{d['block']}"
            if tk in cutouts:
                keep_cuts[tk] = cutouts[tk]

    np.savez_compressed(RES / "n25_cutouts.npz", **keep_cuts)

    s22 = json.loads((WS22 / "results/N22_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
    n_stars = len(cad_sums)
    n_eff_n25 = float(n_stars) * mean_n25
    n_blk_n25 = sum(c["blocks_clean"] for c in cad_sums)
    n_eff_blk_n25 = float(n_blk_n25) * mean_n25

    n22_stars = int(s22["unified_stars_total"])
    n22_eff_stars = float(s22["provisional_zero_eti_bayesian_bounds"]["unified_100stars_eff"]["n_eff"])
    n22_blks = int(s22["unified_blocks_clean_total"])
    n22_eff_blks = float(s22["provisional_zero_eti_bayesian_bounds"]["unified_6400blocks_eff"]["n_eff"])

    comb_stars_raw = n22_stars + n_stars
    comb_stars_eff = n22_eff_stars + n_eff_n25
    comb_blks_raw = n22_blks + n_blk_n25
    comb_blks_eff = n22_eff_blks + n_eff_blk_n25

    def bounds_dict(n_eff: float) -> dict:
        return {
            "n_eff": round(n_eff, 3),
            "jeffreys_f95_pct": round(100.0 * exact_jeffreys_f95(0, n_eff), 4),
            "uniform_f95_pct": round(100.0 * exact_uniform_f95(0, n_eff), 4),
        }

    total_http_bytes = sum(int(c["http_bytes_fetched"]) for c in cad_sums)
    total_remote_bytes = sum(int(c["remote_bytes_total"]) for c in cad_sums)
    etz_stars = [c for c in cad_sums if c["etz_any_5kyr"]]

    summary = {
        "campaign": "SPOR_N25_SBAND_DSN_RAS_ETZ_INFO_RADIO_SETI",
        "completed_utc": datetime.now(timezone.utc).isoformat(),
        "elapsed_s": round(time.time() - t0, 2),
        "stars_analyzed": n_stars,
        "remote_hdf5_scans_streamed": n_stars * 6,
        "combined_ls_stars_total": comb_stars_raw,
        "combined_ls_scans_total": comb_stars_raw * 6,
        "etz_any_5kyr_stars_analyzed": len(etz_stars),
        "etz_now_stars_analyzed": sum(1 for c in cad_sums if c["etz_now"]),
        "high_ruwe_ge_1p4_analyzed": sum(1 for c in cad_sums if float(c["ruwe"]) >= 1.4),
        "exoplanet_hosts_in_n25": sum(1 for c in cad_sums if int(c["n_exoplanets"]) > 0),
        "remote_tib_raw": round(total_remote_bytes / (1 << 40), 4),
        "http_gib_streamed": round(total_http_bytes / (1 << 30), 4),
        "bandwidth_saved_factor": round(total_remote_bytes / max(total_http_bytes, 1), 2),
        "windows_mhz": {"DSN_2295": [round(min(c["dsn_f_lo_mhz"] for c in man["cadences"]), 4), round(max(c["dsn_f_hi_mhz"] for c in man["cadences"]), 4)], "RAS_2695": [round(min(c["ras_f_lo_mhz"] for c in man["cadences"]), 4), round(max(c["ras_f_hi_mhz"] for c in man["cadences"]), 4)]},
        "blocks_clean_total": n_blk_n25,
        "dsn_blocks_clean": sum(1 for d in diags if d["slab"] == "DSN_2295"),
        "ras_blocks_clean": sum(1 for d in diags if d["slab"] == "RAS_2695"),
        "combined_ls_blocks_total": comb_blks_raw,
        "total_clean_bw_mhz": round(sum(c["bw_clean_mhz"] for c in cad_sums), 4),
        "combined_ls_clean_bw_mhz": round(sum(c["bw_clean_mhz"] for c in cad_sums) + float(s22["unified_clean_bw_mhz"]), 4),
        "mean_dsn_rfi_5sig_pct": round(float(np.mean([c["dsn_rfi_5sig_pct"] for c in cad_sums])), 5),
        "mean_ras_rfi_5sig_pct": round(float(np.mean([c["ras_rfi_5sig_pct"] for c in cad_sums])), 5),
        "min_eirp_w1_gw": round(float(min(c["eirp_w1_gw"] for c in cad_sums)), 4),
        "median_eirp_w1_gw": round(float(np.median([c["eirp_w1_gw"] for c in cad_sums])), 3),
        "median_eirp_g4_packet_w1_gw": round(float(np.median([c["eirp_g4_packet_w1_gw"] for c in cad_sums])), 3),
        "stage2_triggers_total": len(triggers),
        "stage2_by_channel": {k: sum(1 for t in triggers if t["channel"] == k) for k in ("G1_GAJJAR_PLASMA_BROADENED", "G2_PARABOLIC_DECHIRP", "G3_FINE_SPECTRAL_COMB_V2", "G4_TEMPORAL_OOK_PACKET_BURST")},
        "injections": {
            "trials_total": len(inj_rows), "signal_trials": trials_per_morph * 4, "null_fpr_trials": trials_per_morph,
            "n25_mean_completeness": round(mean_n25, 4), "classical_1bin_completeness": round(mean_cls, 4),
            "null_fpr": round(null_fpr, 4), "per_morphology": bench_summary,
        },
        "provisional_zero_eti_bayesian_bounds": {
            "n25_stars_raw_30": bounds_dict(float(n_stars)),
            "n25_stars_eff": bounds_dict(n_eff_n25),
            "n25_etz_eff": bounds_dict(float(len(etz_stars)) * mean_n25),
            "n25_blocks_eff": bounds_dict(n_eff_blk_n25),
            "combined_ls_130stars_raw": bounds_dict(float(comb_stars_raw)),
            "combined_ls_130stars_eff": bounds_dict(comb_stars_eff),
            "combined_ls_10240blocks_raw": bounds_dict(float(comb_blks_raw)),
            "combined_ls_10240blocks_eff": bounds_dict(comb_blks_eff),
        },
        "external_contacts": 0,
    }
    (RES / "N25_ANALYZER_SUMMARY.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"[N25 PRODUCTION] Done in {summary['elapsed_s']}s. Triggers={len(triggers)}, 4ch Mean={100*mean_n25:.2f}% vs Cls={100*mean_cls:.2f}%, Null FPR={100*null_fpr:.2f}%", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
