#!/usr/bin/env python3
"""
Spor N64: 100-Star GBT Fine-Channel (2.794 Hz, .0000.h5) Dual-Regime
Exoplanet-Host Radio-SETI Analyzer (-> 1,200 Fine / 899 Dual-Regime /
449 Fine Exo / 436 Dual Exo / 502 C+X).

Runs the prospectively locked 4-channel Blind-Spot v3 kernel (G1 Gajjar plasma,
G2 parabolic orbital dechirp, G3 fine spectral comb v2, G4 OOK/packet burst)
plus CLASSICAL_1BIN baseline strictly in RAM via OrderedDict LRU-1024
KeepAliveRangeFile (512 KiB blocks), streaming both slab A and slab B over a
SINGLE HTTP/HTTPS connection per scan when slab_a_url == slab_b_url.

Zero raw HDF5 files, zero checkpoints, and zero temporary arrays left on disk.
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
import shutil
import socket
import sys
import time
import urllib.parse
from collections import OrderedDict
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

_orig_getaddrinfo = socket.getaddrinfo


def _ipv4_only(*a, **k):
    res = _orig_getaddrinfo(*a, **k)
    return [r for r in res if r[0] == socket.AF_INET] or res


socket.getaddrinfo = _ipv4_only

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
PYDEPS = ROOT / "analysis_workspace/work_n10_20261127_bl_radio_blindspot_abacad/pydeps"
if PYDEPS.exists():
    sys.path.insert(0, str(PYDEPS))

import h5py  # noqa: E402
import hdf5plugin  # noqa: E402,F401
import numpy as np  # noqa: E402

WS64 = ROOT / "analysis_workspace/work_n64_20261225_1200fine_899dual_449exo_gbt_cxs_radio"
MANIFEST_PATH = ROOT / "inputs_n64_20261225/n64_100star_1200fine_dual_exo_cxs_manifest.json"
N63_SYNTH_PATH = ROOT / "analysis_workspace/work_n63_20261224_dual_regime_1100x1100_radio_seti_publication_v2/results/N63_SYNTHESIS_SUMMARY.json"
RES = WS64 / "results"
CKPT_DIR = RES / "checkpoints"

CHUNK_SIZE = 1048576
BLOCK_CHANS = 16384
N_BLOCKS_PER_SLAB = 64
COARSE_CENTER_BIN = 524288
EDGE_MASK = 64
DC_MASK_HALF = 16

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
USER_AGENT = "SETIsearch-N64/1.0"


def _beta_cf(x: float, a: float, b: float) -> float:
    qab, qap, qam = a + b, a + 1.0, a - 1.0
    c = 1.0
    d = 1.0 - qab * x / qap
    if abs(d) < 1e-30:
        d = 1e-30
    d = 1.0 / d
    h = d
    for m in range(1, 250):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        c = 1.0 + aa / c
        d = 1.0 / (d if abs(d) > 1e-30 else 1e-30)
        h *= d * (c if abs(c) > 1e-30 else 1e-30)
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        c = 1.0 + aa / c
        d = 1.0 / (d if abs(d) > 1e-30 else 1e-30)
        dl = d * (c if abs(c) > 1e-30 else 1e-30)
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
    if x < (a + 1.0) / (a + b + 2.0):
        return bt * _beta_cf(x, a, b) / a
    return 1.0 - bt * _beta_cf(1.0 - x, b, a) / b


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


def normalize_url(u: str) -> str:
    s = str(u or "").strip()
    if s.startswith("http://bldata.berkeley.edu"):
        return "https://" + s[len("http://"):]
    return s


class KeepAliveRangeFile(io.RawIOBase):
    """Persistent HTTP/HTTPS Keep-Alive reader with OrderedDict LRU-1024 cache (512 KiB blocks)."""

    def __init__(self, url: str) -> None:
        url = normalize_url(url)
        p = urllib.parse.urlparse(url)
        self.scheme = p.scheme or "https"
        self.host = p.netloc
        self.path = p.path + ("?" + p.query if p.query else "")
        self.conn = self._make_conn()
        try:
            self.conn.request("HEAD", self.path, headers={"User-Agent": USER_AGENT})
            r = self.conn.getresponse()
            r.read()
        except Exception:
            self.close()
            raise
        if r.status != 200:
            st = r.status
            self.close()
            raise IOError(f"HEAD HTTP {st} on {url}")
        self.size = int(r.getheader("Content-Length") or 0)
        self.pos = 0
        self.bytes_read = 0
        self.n_reqs = 0
        self._cache: OrderedDict[int, bytes] = OrderedDict()
        self.block_sz = 524288
        self.max_cache_blocks = 1024

    def _make_conn(self):
        if self.scheme == "http":
            return http.client.HTTPConnection(self.host, timeout=60)
        return http.client.HTTPSConnection(self.host, timeout=60)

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
                self.conn.request("GET", self.path, headers={"Range": f"bytes={lo}-{hi}", "User-Agent": USER_AGENT})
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
            if bidx in self._cache:
                self._cache.move_to_end(bidx)
            else:
                lo = bidx * self.block_sz
                hi = min(self.size - 1, lo + self.block_sz - 1)
                if len(self._cache) >= self.max_cache_blocks:
                    self._cache.popitem(last=False)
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


def stream_one_scan_dual_slabs(
    url: str,
    filename_label: str,
    c0_a: int,
    c1_a: int,
    c0_b: int,
    c1_b: int,
) -> tuple[np.ndarray, np.ndarray, dict, dict]:
    """Stream BOTH chunk-aligned slabs A and B over a single KeepAlive HTTP/HTTPS connection."""
    for att in range(1, 8):
        rf = None
        try:
            rf = KeepAliveRangeFile(url)
            with h5py.File(rf, "r") as hf:
                ds = hf["data"]
                at = dict(ds.attrs)
                fch1 = float(at["fch1"])
                foff = float(at["foff"])
                tsamp = float(at["tsamp"])
                if ds.ndim == 3:
                    slab_a = np.asarray(ds[:, 0, c0_a:c1_a], dtype=np.float32)
                    slab_b = np.asarray(ds[:, 0, c0_b:c1_b], dtype=np.float32)
                else:
                    slab_a = np.asarray(ds[:, c0_a:c1_a], dtype=np.float32)
                    slab_b = np.asarray(ds[:, c0_b:c1_b], dtype=np.float32)
            fa0, fa1 = fch1 + foff * c0_a, fch1 + foff * (c1_a - 1)
            fb0, fb1 = fch1 + foff * c0_b, fch1 + foff * (c1_b - 1)
            meta_a = {
                "fch1_mhz": fch1,
                "foff_mhz": foff,
                "tsamp_s": tsamp,
                "f_lo_mhz": round(min(fa0, fa1), 6),
                "f_hi_mhz": round(max(fa0, fa1), 6),
                "http_bytes_fetched": rf.bytes_read,
                "http_reqs": rf.n_reqs,
            }
            meta_b = {
                "fch1_mhz": fch1,
                "foff_mhz": foff,
                "tsamp_s": tsamp,
                "f_lo_mhz": round(min(fb0, fb1), 6),
                "f_hi_mhz": round(max(fb0, fb1), 6),
                "http_bytes_fetched": 0,
                "http_reqs": 0,
            }
            return slab_a, slab_b, meta_a, meta_b
        except Exception as exc:
            if att == 7:
                raise RuntimeError(f"Failed dual-slab RAM stream {filename_label}: {exc}") from exc
            time.sleep(min(25.0, 3.0 * att))
        finally:
            if rf is not None:
                rf.close()
    raise RuntimeError(f"Unreachable stream failure {filename_label}")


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
    band_family: str,
    slab_role: str,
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
    quiet_pool: list[tuple[str, str, str, float, list[np.ndarray]]] = []
    cutouts: dict[str, np.ndarray] = {}
    best_tails: dict[str, tuple[float, int, float, float, int, int, np.ndarray]] = {}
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
                        if cut_n < 30:
                            ck = f"TRIG_{star}_{slab_name}_G1_{freqs[idx]:.6f}".replace(".", "_")
                            cutouts[ck] = extract_window_cutout(z_scans, int(idx))
                            cut_n += 1
                        triggers.append({
                            "star": star, "band_family": band_family, "slab_role": slab_role, "slab": slab_name,
                            "block": blk, "dist_pc": dist_pc, "channel": "G1_GAJJAR_PLASMA_BROADENED",
                            "global_ch": c0 + int(idx), "freq_mhz": round(float(freqs[idx]), 7), "width_bins": w,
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
                    if cut_n < 30:
                        ck = f"TRIG_{star}_{slab_name}_G2_{freqs[idx]:.6f}".replace(".", "_")
                        cutouts[ck] = extract_window_cutout(z_scans, int(idx))
                        cut_n += 1
                    triggers.append({
                        "star": star, "band_family": band_family, "slab_role": slab_role, "slab": slab_name,
                        "block": blk, "dist_pc": dist_pc, "channel": "G2_PARABOLIC_DECHIRP",
                        "global_ch": c0 + int(idx), "freq_mhz": round(float(freqs[idx]), 7), "width_bins": G2_WIDTH,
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
            ck = ""
            if cut_n < 30:
                ck = f"TRIG_{star}_{slab_name}_G3_{fc_mid:.5f}".replace(".", "_")
                cutouts[ck] = extract_window_cutout(z_scans, BLOCK_CHANS // 2)
                cut_n += 1
            triggers.append({
                "star": star, "band_family": band_family, "slab_role": slab_role, "slab": slab_name,
                "block": blk, "dist_pc": dist_pc, "channel": "G3_FINE_SPECTRAL_COMB_V2",
                "global_ch": c0 + BLOCK_CHANS // 2, "freq_mhz": round(fc_mid, 6), "width_bins": BLOCK_CHANS,
                "d1_bins": 0, "d2_bins": 0,
                "snr_a1": round(on_c[0], 3), "snr_a2": round(on_c[1], 3), "snr_a3": round(on_c[2], 3),
                "snr_on_min3": round(min(on_c), 3), "snr_on_2nd": round(c_2nd, 3), "snr_off_max": round(c_off, 3),
                "mod_contrast": 0.0, "comb_lag_bins": comb_res[0][1], "cutout_key": ck,
            })

        # G4
        g4_blk = evaluate_g4_cadence(z_scans, valid_f=valid_f)
        for tr4 in g4_blk["triggers"]:
            idx = tr4["idx"]
            ck = ""
            if cut_n < 30:
                ck = f"TRIG_{star}_{slab_name}_G4_{freqs[idx]:.6f}".replace(".", "_")
                cutouts[ck] = extract_window_cutout(z_scans, idx)
                cut_n += 1
            triggers.append({
                "star": star, "band_family": band_family, "slab_role": slab_role, "slab": slab_name,
                "block": blk, "dist_pc": dist_pc, "channel": "G4_TEMPORAL_OOK_PACKET_BURST",
                "global_ch": c0 + idx, "freq_mhz": round(float(freqs[idx]), 7), "width_bins": tr4["width_bins"],
                "d1_bins": tr4["d1_bins"], "d2_bins": 0,
                "snr_a1": round(tr4["snr_a1"], 3), "snr_a2": round(tr4["snr_a2"], 3),
                "snr_a3": round(tr4["snr_a3"], 3), "snr_on_min3": round(tr4["snr_on_min3"], 3),
                "snr_on_2nd": round(tr4["snr_on_2nd"], 3), "snr_off_max": round(tr4["snr_off_max"], 3),
                "mod_contrast": round(tr4["mod_contrast_2nd"], 3), "comb_lag_bins": 0, "cutout_key": ck,
            })

        for ch_name, sc_val, off_val, pk_pos, fq_pos in [
            ("G1", g1_blk_max, g1_blk_off, g1_pk_idx, float(freqs[g1_pk_idx])),
            ("G2", g2_blk_max, g2_blk_off, pk_g2, float(freqs[pk_g2])),
            ("G3", c_2nd, c_off, BLOCK_CHANS // 2, fc_mid),
            ("G4", g4_blk["max_gated_on2"] if g4_blk["max_gated_on2"] > 0 else g4_blk["max_raw_on2"], g4_blk["peak_off_max"], g4_blk["pk_idx"], float(freqs[g4_blk["pk_idx"]])),
        ]:
            prev = best_tails.get(ch_name)
            if prev is None or sc_val > prev[0]:
                best_tails[ch_name] = (
                    float(sc_val), int(blk), round(fq_pos, 6), float(off_val),
                    c0 + int(pk_pos), int(pk_pos), extract_window_cutout(z_scans, pk_pos),
                )

        diags.append({
            "star": star, "band_family": band_family, "slab": slab_name, "block": blk, "freq_center_mhz": round(fc_mid, 5),
            "rfi_5sig_pct": round(100.0 * rfi_frac, 4),
            "g1_on2": round(g1_blk_max, 3), "g1_off": round(g1_blk_off, 3),
            "g2_on2": round(g2_blk_max, 3), "g2_off": round(g2_blk_off, 3),
            "comb_on2": round(c_2nd, 3), "comb_off_max": round(c_off, 3),
            "g4_on2": round(g4_blk["max_gated_on2"], 3), "g4_raw_on2": round(g4_blk["max_raw_on2"], 3),
            "g4_contrast": round(g4_blk["peak_contrast"], 3), "g4_off": round(g4_blk["peak_off_max"], 3),
        })

        if len(quiet_pool) < 2 and blk % 7 == 3 and rfi_frac < 0.002 and c_2nd < 8.5 and c_off < 8.5 and abs(c0 + BLOCK_CHANS // 2 - COARSE_CENTER_BIN) > 16384:
            quiet_pool.append((star, band_family, slab_name, fc_mid, [z[:, 4096:8192].copy() for z in z_scans]))

    tail_rows = []
    for ch_name, (sc_v, blk_i, fq_v, off_v, gch_v, _, arr_c) in best_tails.items():
        tk = f"TAIL_{star}_{slab_name}_{ch_name}_B{blk_i}"
        cutouts[tk] = arr_c
        tail_rows.append({
            "star": star, "band_family": band_family, "slab_role": slab_role, "slab": slab_name,
            "channel": ch_name, "block": blk_i, "global_ch": gch_v, "freq_mhz": fq_v,
            "dist_pc": dist_pc, "snr_on_2nd": round(sc_v, 3), "snr_off_max": round(off_v, 3),
            "cutout_key": tk,
        })
    cutouts[f"BP_FREQ_{star}_{slab_name}"] = np.array(bp_freqs, dtype=np.float32)
    cutouts[f"BP_RFI_{star}_{slab_name}"] = np.array(bp_rfi, dtype=np.float32)

    return {
        "triggers": triggers, "diags": diags, "tails": tail_rows, "quiet": quiet_pool, "cutouts": cutouts,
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
            q_list.append((str(qz[f"st_{qi}"]), str(qz[f"bf_{qi}"]), str(qz[f"sl_{qi}"]), float(qz[f"fq_{qi}"]), [qz[f"arr_{qi}_{si}"].copy() for si in range(6)]))
        cuts = {k: qz[k].copy() for k in qz.files if k.startswith(("BP_", "TRIG_", "TAIL_"))}
        print(f"  [RESUME {star}] loaded in-flight checkpoint ({saved['summary']['bw_clean_mhz']:.3f} MHz)", flush=True)
        return {"summary": saved["summary"], "triggers": saved["triggers"], "diags": saved["diags"], "tails": saved["tails"], "quiet": q_list, "cutouts": cuts}

    dist_pc = float(cad["dist_pc"])
    n_exo = int(cad["n_exoplanets"])
    sefd_jy = float(cad["sefd_jy"])
    bfam = str(cad["band_family"])
    sa_nm = str(cad["slab_a_name"])
    sb_nm = str(cad["slab_b_name"])
    t_s0 = time.time()

    c0_a, c1_a = int(cad["slab_a_c0"]), int(cad["slab_a_c1"])
    c0_b, c1_b = int(cad["slab_b_c0"]), int(cad["slab_b_c1"])

    # Stream both slabs over a single KeepAliveRangeFile connection per scan
    with ThreadPoolExecutor(max_workers=2) as ex:
        dual_list = list(ex.map(
            lambda sc: stream_one_scan_dual_slabs(sc["url"], sc["filename"], c0_a, c1_a, c0_b, c1_b),
            cad["scans"],
        ))
    a_slabs = [x[0] for x in dual_list]
    b_slabs = [x[1] for x in dual_list]
    metas_a = [x[2] for x in dual_list]
    metas_b = [x[3] for x in dual_list]

    n_t = min(min(int(sl.shape[0]) for sl in a_slabs), min(int(sl.shape[0]) for sl in b_slabs))
    foff_a = float(metas_a[0]["foff_mhz"])
    foff_b = float(metas_b[0]["foff_mhz"])
    tsamp = float(metas_a[0]["tsamp_s"])
    df_hz = abs(foff_a) * 1e6
    t_obs_s = float(n_t) * tsamp

    res_a = analyze_one_slab(star, bfam, "SLAB_A", sa_nm, a_slabs, dist_pc, foff_a, metas_a[0]["f_lo_mhz"], metas_a[0]["f_hi_mhz"], n_t)
    del a_slabs
    gc.collect()

    res_b = analyze_one_slab(star, bfam, "SLAB_B", sb_nm, b_slabs, dist_pc, foff_b, metas_b[0]["f_lo_mhz"], metas_b[0]["f_hi_mhz"], n_t)
    del b_slabs
    gc.collect()

    bytes_fetched = sum(int(m["http_bytes_fetched"]) for m in metas_a) + sum(int(m["http_bytes_fetched"]) for m in metas_b)
    reqs_cnt = sum(int(m["http_reqs"]) for m in metas_a) + sum(int(m["http_reqs"]) for m in metas_b)

    triggers = res_a["triggers"] + res_b["triggers"]
    diags = res_a["diags"] + res_b["diags"]
    tails = res_a["tails"] + res_b["tails"]
    quiet_pool = res_a["quiet"] + res_b["quiet"]
    cutouts = {**res_a["cutouts"], **res_b["cutouts"]}

    d_m = dist_pc * 3.0856775814913673e16
    s_w1 = 10.0 * sefd_jy / math.sqrt(2.0 * df_hz * t_obs_s)
    eirp_w1 = 4.0 * math.pi * (d_m ** 2) * (s_w1 * 1e-26) * df_hz
    eirp_w10 = eirp_w1 * math.sqrt(10.0)
    eirp_g4_pkt = eirp_w1 * math.sqrt(float(n_t) / 4.0)
    dt = time.time() - t_s0

    max_g1 = max((d["g1_on2"] for d in diags), default=0.0)
    max_g2 = max((d["g2_on2"] for d in diags), default=0.0)
    max_g3 = max((d["comb_on2"] for d in diags), default=0.0)
    max_g4 = max((max(d["g4_on2"], d["g4_raw_on2"]) for d in diags), default=0.0)

    c_sum = {
        "star": star, "common_name": cad.get("common_name", star),
        "priority_cohort": cad.get("priority_cohort", ""), "source_layout": cad.get("source_layout", ""),
        "source_subms_campaign": cad.get("source_subms_campaign", ""),
        "band_family": bfam, "telescope": cad.get("telescope", "GBT"), "sefd_jy": sefd_jy,
        "slab_a_name": sa_nm, "slab_b_name": sb_nm,
        "is_ultra_nearby": bool(cad.get("is_ultra_nearby")),
        "is_exoplanet_host": bool(cad.get("is_exoplanet_host")),
        "is_dual_regime": bool(cad.get("is_dual_regime", True)),
        "is_crossregime_subms": bool(cad.get("is_crossregime_subms", True)),
        "cadence_id": cad["cadence_id"], "ra_deg": cad["ra_deg"], "dec_deg": cad["dec_deg"],
        "dist_pc": round(dist_pc, 4), "dist_source": cad.get("dist_source", "N63_UNIFIED_MASTER"), "n_exoplanets": n_exo,
        "n_time": n_t, "tsamp_s": round(tsamp, 4), "t_obs_s": round(t_obs_s, 2), "df_hz": round(df_hz, 4),
        "slab_a_bw_mhz": res_a["bw_clean_mhz"], "slab_b_bw_mhz": res_b["bw_clean_mhz"],
        "bw_clean_mhz": round(res_a["bw_clean_mhz"] + res_b["bw_clean_mhz"], 4),
        "blocks_clean": len(diags),
        "slab_a_rfi_5sig_pct": res_a["mean_rfi_pct"], "slab_b_rfi_5sig_pct": res_b["mean_rfi_pct"],
        "mean_rfi_5sig_pct": round(0.5 * (res_a["mean_rfi_pct"] + res_b["mean_rfi_pct"]), 5),
        "http_bytes_fetched": bytes_fetched, "bytes_streamed": bytes_fetched, "http_reqs": reqs_cnt,
        "remote_bytes_total": sum(int(s["remote_bytes"]) for s in cad["scans"]),
        "s_min_10sig_w1_jy": round(s_w1, 4),
        "eirp_w1_gw": round(eirp_w1 / 1e9, 4),
        "eirp_w10_gw": round(eirp_w10 / 1e9, 4),
        "eirp_g4_packet_w1_gw": round(eirp_g4_pkt / 1e9, 4),
        "max_g1_snr": round(max_g1, 3), "max_g2_snr": round(max_g2, 3),
        "max_g3_comb": round(max_g3, 3), "max_g4_snr": round(max_g4, 3),
        "g1_triggers": sum(1 for t in triggers if t["channel"] == "G1_GAJJAR_PLASMA_BROADENED"),
        "g2_triggers": sum(1 for t in triggers if t["channel"] == "G2_PARABOLIC_DECHIRP"),
        "g3_triggers": sum(1 for t in triggers if t["channel"] == "G3_FINE_SPECTRAL_COMB_V2"),
        "g4_triggers": sum(1 for t in triggers if t["channel"] == "G4_TEMPORAL_OOK_PACKET_BURST"),
        "triggers_stage2": len(triggers),
        "total_triggers": len(triggers),
        "elapsed_s": round(dt, 2),
    }

    if ckpt_tag == "prod":
        CKPT_DIR.mkdir(parents=True, exist_ok=True)
        ckpt_json.write_text(json.dumps({"summary": c_sum, "triggers": triggers, "diags": diags, "tails": tails}), encoding="utf-8")
        q_save: dict[str, object] = {"n_q": np.array(len(quiet_pool), dtype=np.int32), **cutouts}
        for qi, (st_q, bf_q, sl_q, fq_q, arrs_q) in enumerate(quiet_pool):
            q_save[f"st_{qi}"] = np.array(st_q)
            q_save[f"bf_{qi}"] = np.array(bf_q)
            q_save[f"sl_{qi}"] = np.array(sl_q)
            q_save[f"fq_{qi}"] = np.array(fq_q, dtype=np.float64)
            for si in range(6):
                q_save[f"arr_{qi}_{si}"] = arrs_q[si]
        np.savez_compressed(ckpt_npz, **q_save)

    print(
        f"  -> {star:14s} ({bfam:8s}, {dist_pc:7.2f}pc, exo={n_exo}): "
        f"BW={c_sum['bw_clean_mhz']:.3f} MHz, RFI=({res_a['mean_rfi_pct']:.4f}%,{res_b['mean_rfi_pct']:.4f}%), "
        f"EIRP_W1={c_sum['eirp_w1_gw']:.2f} GW, trig={len(triggers)} ({dt:.1f}s)",
        flush=True,
    )
    return {"summary": c_sum, "triggers": triggers, "diags": diags, "tails": tails, "quiet": quiet_pool, "cutouts": cutouts}


def _star_worker(args: tuple[dict, str]) -> dict:
    return process_one_star(args[0], ckpt_tag=args[1])


def stratify_quiet_pool(quiet_pool: list, band_counts: dict[str, int], target_n: int = 100) -> list:
    by_bf: dict[str, list] = {}
    for q in quiet_pool:
        by_bf.setdefault(q[1], []).append(q)
    tot_stars = max(1, sum(band_counts.values()))
    chosen: list = []
    for bf in sorted(band_counts):
        quota = max(1, int(round(target_n * band_counts.get(bf, 0) / float(tot_stars)))) if by_bf.get(bf) else 0
        chosen.extend(by_bf.get(bf, [])[:quota])
    if len(chosen) < target_n:
        used = set((q[0], q[2], round(q[3], 4)) for q in chosen)
        for q in quiet_pool:
            if (q[0], q[2], round(q[3], 4)) not in used:
                chosen.append(q)
                if len(chosen) >= target_n:
                    break
    return chosen[:target_n]


def run_bench_worker(args: tuple[str, int, list, int]) -> tuple[str, dict, list[dict], np.ndarray | None]:
    kind, n_trials, pool, seed = args
    rng = np.random.default_rng(seed)
    n_hit = n_cls = g1_h = g2_h = g3_h = g4_h = 0
    rows: list[dict] = []
    rep = None
    for tr in range(n_trials):
        st, bf_nm, sl_nm, fq, base = pool[(tr * 7 + len(kind)) % len(pool)]
        inj, eff = inject_fine_signal(base, kind, rng)
        ev = evaluate_tile_all(inj, include_classical=True)
        hit = bool(ev["g1_hit"] or ev["g2_hit"] or ev["g3_hit"] or ev["g4_hit"])
        if ev["g1_hit"]:
            g1_h += 1
        if ev["g2_hit"]:
            g2_h += 1
        if ev["g3_hit"]:
            g3_h += 1
        if ev["g4_hit"]:
            g4_h += 1
        if hit:
            n_hit += 1
        if ev["classical_hit"]:
            n_cls += 1
        if tr == 5 and kind != "NULL_NOISE_FPR":
            rep = np.stack([s[:, :600] for s in inj], axis=0).astype(np.float32)
        rows.append({
            "trial_id": f"{kind}_{tr:03d}", "morphology": kind, "host_noise": st, "band_family": bf_nm, "slab": sl_nm,
            "freq_mhz": round(fq, 4), "eff_snr_injected": round(eff, 2),
            "n64_detected": int(hit), "classical_1bin_detected": int(ev["classical_hit"]),
            "g1_hit": int(ev["g1_hit"]), "g2_hit": int(ev["g2_hit"]), "g3_hit": int(ev["g3_hit"]), "g4_hit": int(ev["g4_hit"]),
            "g1_snr": ev["g1_snr"], "g2_snr": ev["g2_snr"], "g3_comb": ev["g3_comb_on2"],
            "g4_snr": ev["g4_snr"], "g4_contrast": ev["g4_contrast"], "classical_snr": ev["classical_snr"],
        })
    b_sum = {
        "n_trials": n_trials,
        "n64_detected": n_hit,
        "n64_recall_pct": round(100.0 * n_hit / float(n_trials), 4),
        "classical_1bin_detected": n_cls,
        "classical_1bin_pct": round(100.0 * n_cls / float(n_trials), 4),
        "g1_hits": g1_h, "g2_hits": g2_h, "g3_hits": g3_h, "g4_hits": g4_h,
    }
    return kind, b_sum, rows, rep


def write_csv(path: Path, rows: list[dict], fieldnames: list[str] | None = None) -> None:
    cols = fieldnames or (list(rows[0].keys()) if rows else [])
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for r in rows:
            w.writerow(r)


def main() -> int:
    ap = argparse.ArgumentParser(description="Spor N64: 100-star 1,200 Fine / 899 Dual-Regime / 449 Exo GBT C/X/S Analyzer")
    ap.add_argument("--dry-run", action="store_true", help="Dry-run 2 stars + 40-trial mini-benchmark")
    ap.add_argument("--max-stars", type=int, default=0, help="Limit stars processed")
    ap.add_argument("--workers", type=int, default=6, help="Parallel workers across stars")
    ap.add_argument("--output-prefix", default="", help="Optional prefix (defaults to 'dry_' when --dry-run)")
    args = ap.parse_args()

    t_start = time.time()
    RES.mkdir(parents=True, exist_ok=True)
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    n63_prior = json.loads(N63_SYNTH_PATH.read_text(encoding="utf-8"))
    all_cads = manifest["cadences"]

    dry_n = args.max_stars if args.max_stars > 0 else (2 if args.dry_run else 0)
    is_dry = dry_n > 0 or args.dry_run
    pref = args.output_prefix or ("dry_" if is_dry else "")
    n_w = args.workers

    if is_dry:
        cads: list[dict] = []
        for bf in ("GBT_C", "GBT_X", "GBT_S"):
            match = next((c for c in all_cads if c["band_family"] == bf and c["star"] not in {x["star"] for x in cads}), None)
            if match is not None and len(cads) < dry_n:
                cads.append(match)
        used = {c["star"] for c in cads}
        for c in all_cads:
            if len(cads) >= dry_n:
                break
            if c["star"] not in used:
                cads.append(c)
                used.add(c["star"])
        cads = cads[:dry_n]
    else:
        cads = all_cads

    n_stars = len(cads)
    n_scans = sum(len(c["scans"]) for c in cads)
    print(f"[N64 Analyzer] Starting {'DRY-RUN' if is_dry else 'PRODUCTION'}: {n_stars} stars, {n_scans} scans, workers={n_w}", flush=True)

    ckpt_tag = "dry" if is_dry else "prod"
    star_results: list[dict] = []
    max_w = max(1, min(n_w, n_stars))
    if max_w == 1:
        for cad in cads:
            star_results.append(process_one_star(cad, ckpt_tag=ckpt_tag))
    else:
        with ProcessPoolExecutor(max_workers=max_w) as ex:
            for r in ex.map(_star_worker, [(c, ckpt_tag) for c in cads]):
                star_results.append(r)

    cad_rows = [r["summary"] for r in star_results]
    all_triggers = [t for r in star_results for t in r["triggers"]]
    all_diags = [d for r in star_results for d in r["diags"]]
    all_tails = [tl for r in star_results for tl in r["tails"]]
    all_tails.sort(key=lambda x: -float(x["snr_on_2nd"]))
    top16_tails = all_tails[:16]
    quiet_raw = [q for r in star_results for q in r["quiet"]]

    needed_cut_keys = {t["cutout_key"] for t in all_triggers if t["cutout_key"]} | {tl["cutout_key"] for tl in top16_tails}
    cutout_bundle: dict[str, np.ndarray] = {}
    for r in star_results:
        for k, v in r["cutouts"].items():
            if k.startswith("BP_") or k in needed_cut_keys:
                cutout_bundle[k] = v

    band_counts: dict[str, int] = {}
    for c in cad_rows:
        band_counts[c["band_family"]] = band_counts.get(c["band_family"], 0) + 1

    quiet_pool = stratify_quiet_pool(quiet_raw, band_counts, target_n=100)
    if not quiet_pool:
        raise RuntimeError("Empty quiet_pool — cannot run benchmark")

    n_trials = 8 if is_dry else 400
    morphs = [
        "NULL_NOISE_FPR",
        "GAJJAR_PLASMA_10_350HZ",
        "FINE_CURVED_ORBITAL",
        "FINE_HARMONIC_COMB",
        "TEMPORAL_OOK_PACKET_BURST",
    ]
    base_seed = 2026122564
    print(f"[N64 Benchmark] Running {len(morphs) * n_trials} stratified real-noise trials across {len(quiet_pool)} tiles...", flush=True)

    bench_tasks = [(m, n_trials, quiet_pool, base_seed + idx * 101) for idx, m in enumerate(morphs)]
    bench_summaries: dict[str, dict] = {}
    bench_rows: list[dict] = []
    with ProcessPoolExecutor(max_workers=min(4, len(morphs))) as ex:
        for kind, b_sum, b_rows, rep in ex.map(run_bench_worker, bench_tasks):
            bench_summaries[kind] = b_sum
            bench_rows.extend(b_rows)
            if rep is not None:
                cutout_bundle[f"REP_INJ_{kind}"] = rep

    sig_morphs = [m for m in morphs if m != "NULL_NOISE_FPR"]
    mean_recall = sum(bench_summaries[m]["n64_recall_pct"] for m in sig_morphs) / (100.0 * len(sig_morphs))
    cls_mean = sum(bench_summaries[m]["classical_1bin_pct"] for m in sig_morphs) / (100.0 * len(sig_morphs))
    null_fpr = bench_summaries["NULL_NOISE_FPR"]["n64_recall_pct"]

    tot_bytes = sum(int(c["http_bytes_fetched"]) for c in cad_rows)
    tot_remote = sum(int(c["remote_bytes_total"]) for c in cad_rows)
    tot_bw = round(sum(float(c["bw_clean_mhz"]) for c in cad_rows), 4)
    tot_blk = sum(int(c["blocks_clean"]) for c in cad_rows)
    n_eff = float(n_stars) * mean_recall

    prior_fine_stats = n63_prior["fine_stats"]
    prior_fine_neff = float(n63_prior["cohorts"]["FINE_ALLSKY_1100_EFF"]["n_eff"])

    summary_out = {
        "campaign": "SPOR_N64_1200FINE_899DUAL_449EXO_GBT_CXS_RADIO",
        "mode": "DRY_RUN" if is_dry else "PRODUCTION",
        "completed_utc": datetime.now(timezone.utc).isoformat(),
        "elapsed_s": round(time.time() - t_start, 2),
        "stars_analyzed": n_stars,
        "scans_analyzed": n_scans,
        "band_counts": band_counts,
        "ultra_nearby_analyzed": sum(1 for c in cad_rows if c["is_ultra_nearby"]),
        "exoplanet_hosts_analyzed": sum(1 for c in cad_rows if c["is_exoplanet_host"]),
        "dual_regime_analyzed": sum(1 for c in cad_rows if c["is_dual_regime"]),
        "blocks_clean_total": tot_blk,
        "blocks_by_band": {
            bf: sum(int(c["blocks_clean"]) for c in cad_rows if c["band_family"] == bf)
            for bf in sorted(band_counts)
        },
        "clean_bw_total_mhz": tot_bw,
        "total_bytes_streamed": tot_bytes,
        "http_bytes_streamed": tot_bytes,
        "remote_bytes_catalog_total": tot_remote,
        "ram_streaming_fraction_pct": round(100.0 * tot_bytes / max(1, tot_remote), 3),
        "stage2_triggers_total": len(all_triggers),
        "stage2_triggers_by_channel": {
            "G1": sum(1 for t in all_triggers if t["channel"] == "G1_GAJJAR_PLASMA_BROADENED"),
            "G2": sum(1 for t in all_triggers if t["channel"] == "G2_PARABOLIC_DECHIRP"),
            "G3": sum(1 for t in all_triggers if t["channel"] == "G3_FINE_SPECTRAL_COMB_V2"),
            "G4": sum(1 for t in all_triggers if t["channel"] == "G4_TEMPORAL_OOK_PACKET_BURST"),
        },
        "calibration": {
            "trials_per_morphology": n_trials,
            "total_trials": len(bench_rows),
            "quiet_pool_tiles": len(quiet_pool),
            "mean_4ch_recall": round(mean_recall, 6),
            "mean_4ch_recall_pct": round(100.0 * mean_recall, 4),
            "classical_1bin_completeness": round(cls_mean, 6),
            "classical_1bin_completeness_pct": round(100.0 * cls_mean, 4),
            "null_fpr_pct": round(null_fpr, 4),
            "per_morphology": bench_summaries,
        },
        "n_eff_n64_stars": round(n_eff, 4),
        "jeffreys_f95_n64_prelim_pct": round(100.0 * exact_jeffreys_f95(0, n_eff), 5),
        "prior_1100_fine_eff_n": prior_fine_neff,
        "combined_1200fine_stars_total": int(prior_fine_stats["n_unique_stars"]) + n_stars,
        "combined_1200fine_scans_total": int(prior_fine_stats["n_scans"]) + n_scans,
        "combined_1200fine_blocks_total": int(prior_fine_stats["blocks_clean_total"]) + tot_blk,
        "combined_1200fine_clean_bw_mhz": round(float(prior_fine_stats["bw_clean_mhz_total"]) + tot_bw, 4),
    }

    write_csv(RES / f"{pref}N64_CADENCE_SUMMARY.csv", cad_rows)
    write_csv(RES / f"{pref}N64_BLOCK_DIAGNOSTICS.csv", all_diags)
    trig_cols = [
        "star", "band_family", "slab_role", "slab", "block", "dist_pc", "channel", "global_ch", "freq_mhz",
        "width_bins", "d1_bins", "d2_bins", "snr_a1", "snr_a2", "snr_a3", "snr_on_min3",
        "snr_on_2nd", "snr_off_max", "mod_contrast", "comb_lag_bins", "cutout_key",
    ]
    write_csv(RES / f"{pref}N64_STAGE2_TRIGGERS.csv", all_triggers, fieldnames=trig_cols)
    tail_cols = [
        "star", "band_family", "slab_role", "slab", "channel", "block", "global_ch",
        "freq_mhz", "dist_pc", "snr_on_2nd", "snr_off_max", "cutout_key",
    ]
    write_csv(RES / f"{pref}N64_SUBTHRESHOLD_TOP16.csv", top16_tails, fieldnames=tail_cols)
    write_csv(RES / f"{pref}N64_SIGNAL_INJECTION_BENCHMARK.csv", bench_rows)
    npz_path = RES / f"{pref}N64_CANDIDATE_WATERFALLS.npz"
    np.savez_compressed(npz_path, **cutout_bundle)
    shutil.rmtree(CKPT_DIR, ignore_errors=True)

    npz_sz = npz_path.stat().st_size
    assert npz_sz <= 25 * 1024 * 1024, f"NPZ exceeded 25 MiB cap: {npz_sz}"
    summary_out["npz_bytes"] = npz_sz
    (RES / f"{pref}N64_STAGE2_SUMMARY.json").write_text(json.dumps(summary_out, indent=2) + "\n", encoding="utf-8")
    print(
        f"[N64 {'DRY-RUN' if is_dry else 'PRODUCTION'} DONE] {n_stars} stars ({band_counts}), {tot_blk} blocks, {tot_bw:.2f} MHz clean BW | "
        f"triggers={len(all_triggers)}, recall={summary_out['calibration']['mean_4ch_recall_pct']:.2f}%, "
        f"null_fpr={null_fpr:.2f}%, HTTP={tot_bytes/1e9:.2f} GB ({summary_out['ram_streaming_fraction_pct']:.2f}%), "
        f"NPZ={npz_sz/1e6:.2f} MB",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
