#!/usr/bin/env python3
"""
Spor N60: 100-Star Southern Hemisphere Parkes/Murriyang 64m Ultra-Wideband Low
(PKSUWL 704-4,032 MHz, Sigproc .fil, 3.8147 Hz: HI 1420.4 + 2xHI 2840.8 MHz)
& 10cm S-band (_fine.h5 fallback) Blind Radio-SETI Analyzer.

Runs the prospectively locked 4-channel Blind-Spot v3 kernel (G1 Gajjar plasma,
G2 parabolic orbital dechirp, G3 fine spectral comb v2, G4 OOK/packet burst)
plus CLASSICAL_1BIN baseline strictly in RAM via HTTP Keep-Alive byte-range
streaming (zero .fil/.h5 files, zero numpy arrays left on disk).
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
from concurrent.futures import ProcessPoolExecutor, as_completed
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

WS60 = ROOT / "analysis_workspace/work_n60_20261223_parkes_uwl_100star_south_sub1pct_waterhole_radio"
MANIFEST_PATH = ROOT / "inputs_n60_20261223/n60_parkes_uwl_100star_manifest.json"
RES = WS60 / "results"
CKPT_DIR = RES / "checkpoints"

CHUNK_SIZE = 1048576
BLOCK_CHANS = 16384
COARSE_CENTER_BIN = 524288
EDGE_MASK = 64
DC_MASK_HALF = 16
PARKES_SEFD_JY = 40.0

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
USER_AGENT = "SETIsearch-N60/1.0"


class KeepAliveRangeFile(io.RawIOBase):
    """Persistent HTTP/HTTPS Keep-Alive reader with OrderedDict LRU-1024 cache (512 KiB blocks)."""

    def __init__(self, url: str) -> None:
        p = urllib.parse.urlparse(url)
        self.scheme = p.scheme or "http"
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
            self.close()
            raise IOError(f"HEAD HTTP {r.status} on {url}")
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
        for att in range(1, 6):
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
                time.sleep(min(15.0, 2.0 * att))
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


def stream_sigproc_fil_slab(url: str, hb: int, nchans_file: int, ch0: int, n_ch: int, n_t_use: int) -> tuple[np.ndarray, int, int]:
    """Stream exact (n_t_use, n_ch) float32 slice from remote Sigproc .fil strictly in RAM."""
    p = urllib.parse.urlparse(url)
    row_bytes = n_ch * 4
    arr = np.empty((n_t_use, n_ch), dtype=np.float32)
    bytes_rx = 0
    n_reqs = 0
    for att in range(1, 6):
        conn = None
        try:
            conn = http.client.HTTPConnection(p.netloc, timeout=60)
            for ti in range(n_t_use):
                lo = hb + (ti * nchans_file + ch0) * 4
                hi = lo + row_bytes - 1
                got = b""
                for r_att in range(1, 5):
                    try:
                        conn.request("GET", p.path, headers={"Range": f"bytes={lo}-{hi}", "User-Agent": USER_AGENT})
                        r = conn.getresponse()
                        buf = r.read()
                        if r.status not in (200, 206) or len(buf) != row_bytes:
                            raise IOError(f"HTTP {r.status} len={len(buf)} != {row_bytes}")
                        got = buf
                        bytes_rx += len(buf)
                        n_reqs += 1
                        break
                    except Exception:
                        try:
                            conn.close()
                        except Exception:
                            pass
                        conn = http.client.HTTPConnection(p.netloc, timeout=60)
                        if r_att == 4:
                            raise
                        time.sleep(min(10.0, 1.5 * r_att))
                arr[ti] = np.frombuffer(got, dtype="<f4")
            return arr, bytes_rx, n_reqs
        except Exception:
            if att == 5:
                raise
            time.sleep(min(20.0, 3.0 * att))
        finally:
            if conn is not None:
                try:
                    conn.close()
                except Exception:
                    pass
    raise RuntimeError(f"Unreachable .fil stream failure: {url}")


def stream_hdf5_slab(url: str, c0: int, c1: int) -> tuple[np.ndarray, int, int]:
    for att in range(1, 6):
        rf = None
        try:
            rf = KeepAliveRangeFile(url)
            with h5py.File(rf, "r") as hf:
                ds = hf["data"]
                arr = np.asarray(ds[:, 0, c0:c1] if ds.ndim == 3 else ds[:, c0:c1], dtype=np.float32)
            return arr, rf.bytes_read, rf.n_reqs
        except Exception:
            if att == 5:
                raise
            time.sleep(min(20.0, 3.0 * att))
        finally:
            if rf is not None:
                rf.close()
    raise RuntimeError(f"Unreachable .h5 stream failure: {url}")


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
    padded = (
        np.pad(arr, ((0, 0), (radius, radius)), mode="constant", constant_values=-1e9)
        if arr.ndim == 2
        else np.pad(arr, (radius, radius), mode="constant", constant_values=-1e9)
    )
    out = padded[..., radius : radius + n].copy()
    for d in range(-radius, radius + 1):
        if d != 0:
            np.maximum(out, padded[..., radius + d : radius + d + n], out=out)
    return out


def normalize_fine_block(
    raw_scans: list[np.ndarray],
    global_start: int,
    n_ch_slab: int,
    mask_coarse_dc: bool,
) -> tuple[list[np.ndarray], np.ndarray]:
    n_t, n_f = raw_scans[0].shape
    idx = global_start + np.arange(n_f, dtype=np.int32)
    valid_f = (idx >= EDGE_MASK) & (idx < (n_ch_slab - EDGE_MASK))
    if mask_coarse_dc:
        valid_f &= np.abs(idx - COARSE_CENTER_BIN) > DC_MASK_HALF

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
            if off_max < G4_OFF_VETO:
                taken.append(idx_i)
                triggers.append({
                    "idx": idx_i,
                    "width_bins": w_pk,
                    "d1_bins": d1_pk,
                    "snr_on_min3": float(min3[idx_i]),
                    "snr_on_2nd": float(sec[idx_i]),
                    "snr_off_max": float(off_max),
                    "mod_contrast_2nd": float(c_sec[idx_i]),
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
        "hit": len(triggers) > 0,
        "triggers": triggers,
        "pk_idx": pk_i,
        "max_gated_on2": float(sec[pk_i]),
        "max_raw_on2": float(sec_raw[pk_i]),
        "peak_contrast": float(c_sec[pk_i]),
        "peak_off_max": round(off_pk, 3),
    }


def evaluate_tile_all(z_tile: list[np.ndarray]) -> dict:
    n_t, n_f = z_tile[0].shape
    g1_hit = g2_hit = cls_hit = False
    g1_best = g2_best = cls_best = 0.0

    for w in G1_WIDTHS:
        sh = G1_SHIFTS_FINE if w <= 4 else G1_SHIFTS_WIDE
        on_s, lin_on = [], []
        for si in (0, 2, 4):
            s, _, _, ls = curved_bank_snr(z_tile[si], w, sh, G1_CURVS)
            on_s.append(s)
            if w == 1:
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
        if w == 1:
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


def process_one_star(args: tuple[dict, bool, bool]) -> dict:
    cad, use_ckpt, save_tiles = args
    star = cad["star"]
    ckpt_path = CKPT_DIR / f"{star}.json"
    if use_ckpt and ckpt_path.exists():
        data = json.loads(ckpt_path.read_text(encoding="utf-8"))
        return data

    t_start = time.time()
    is_h5 = cad["format"] == "HDF5_FINE"
    bytes_rx = 0
    n_reqs = 0
    triggers: list[dict] = []
    diags: list[dict] = []
    tails: list[dict] = []
    quiet_tiles: list[tuple[str, np.ndarray]] = []
    valid_chan_tot = 0
    blocks_clean = 0
    rfi_vals: list[float] = []
    tsamp_ref = 16.777216
    df_ref = 3.8147
    nt_ref = 16

    for slab in cad["slabs"]:
        slabel = slab["label"]
        n_ch_slab = int(slab["n_chans_slab"])
        n_blocks = n_ch_slab // BLOCK_CHANS
        fch1 = float(slab["fch1_mhz"])
        foff = float(slab["foff_mhz"])
        ch0 = int(slab["ch0"])
        ch1 = int(slab["ch1"])
        df_ref = float(slab["df_hz"])
        tsamp_ref = float(slab["tsamp_s"])
        n_t_use = min(16, min(int(s["n_t"]) for s in slab["scans"]))
        nt_ref = n_t_use

        arrs: list[np.ndarray] = []
        for sc in slab["scans"]:
            if is_h5:
                a, br, nr = stream_hdf5_slab(sc["url"], ch0, ch1)
                a = a[:n_t_use]
            else:
                a, br, nr = stream_sigproc_fil_slab(sc["url"], int(slab["header_bytes"]), int(slab["nchans_file"]), ch0, n_ch_slab, n_t_use)
            arrs.append(a)
            bytes_rx += br
            n_reqs += nr

        for blk in range(n_blocks):
            b0 = blk * BLOCK_CHANS
            b1 = b0 + BLOCK_CHANS
            raw = [a[:, b0:b1] for a in arrs]
            z_scans, valid_f = normalize_fine_block(raw, b0, n_ch_slab, mask_coarse_dc=is_h5)
            n_val = int(np.sum(valid_f))
            valid_chan_tot += n_val
            if n_val < 512:
                continue
            blocks_clean += 1
            freqs = fch1 + foff * (ch0 + b0 + np.arange(BLOCK_CHANS, dtype=np.float64))
            fc_mid = float(np.mean(freqs))
            rfi_frac = float(np.mean(np.abs(np.stack(z_scans, axis=0)[:, :, valid_f]) > 5.0))
            rfi_vals.append(rfi_frac)

            # Save up to 2 quiet OFF tiles per star for real-sky benchmark
            if save_tiles and len(quiet_tiles) < 2 and rfi_frac < 0.002:
                q_tile = np.stack([z[:, 2048:6144] for z in z_scans], axis=0).astype(np.float32)
                if float(np.max(np.abs(q_tile))) < 8.0:
                    quiet_tiles.append((slabel, q_tile))

            # G1: Gajjar plasma broadened + linear/curved
            g1_blk_max, g1_blk_off, g1_pk_i = 0.0, 0.0, BLOCK_CHANS // 2
            for w in G1_WIDTHS:
                sh = G1_SHIFTS_FINE if w <= 4 else G1_SHIFTS_WIDE
                on_res = [curved_bank_snr(z_scans[si], w, sh, G1_CURVS) for si in (0, 2, 4)]
                on_st = np.stack([r[0] for r in on_res], axis=0)
                min3 = np.min(on_st, axis=0)
                sec = np.sort(on_st, axis=0)[1]
                v_sc = np.where(valid_f, np.maximum(min3, sec), -1e9)
                pk_b = int(np.argmax(v_sc))
                if float(sec[pk_b]) > g1_blk_max:
                    g1_blk_max = float(sec[pk_b])
                    g1_pk_i = pk_b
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
                        ii = int(idx)
                        if any(abs(ii - t) < sep for t in taken):
                            continue
                        lo, hi = max(0, ii - w - 32), min(BLOCK_CHANS, ii + w + 33)
                        off_m = float(np.max(off_st[:, lo:hi]))
                        if off_m < OFF_VETO:
                            taken.append(ii)
                            triggers.append({
                                "star": star, "band_family": cad["band_family"], "format": cad["format"],
                                "slab": slabel, "blk": blk, "channel": "G1_GAJJAR_PLASMA",
                                "freq_mhz": round(float(freqs[ii]), 8), "ch_in_file": int(ch0 + b0 + ii),
                                "width_bins": int(w), "d1_bins": int(on_res[0][1][ii]), "d2_bins": int(on_res[0][2][ii]),
                                "snr_on_min3": round(float(min3[ii]), 3), "snr_on_2nd": round(float(sec[ii]), 3),
                                "snr_off_max": round(off_m, 3), "rfi_frac_blk": round(rfi_frac, 6),
                            })
            tails.append({"star": star, "slab": slabel, "blk": blk, "channel": "G1", "freq_mhz": round(float(freqs[g1_pk_i]), 7), "snr_on2": round(g1_blk_max, 3), "snr_off_max": round(g1_blk_off, 3)})

            # G2: Curved orbital dechirp
            on_g2 = [curved_bank_snr(z_scans[si], G2_WIDTH, G2_SHIFTS, G2_CURVS) for si in (0, 2, 4)]
            st_g2 = np.stack([r[0] for r in on_g2], axis=0)
            m3_g2 = np.min(st_g2, axis=0)
            s2_g2 = np.sort(st_g2, axis=0)[1]
            pk_g2 = int(np.argmax(np.where(valid_f, np.maximum(m3_g2, s2_g2), -1e9)))
            g2_off_pk = matched_g2_off_max(z_scans, pk_g2, int(on_g2[0][1][pk_g2]), int(on_g2[0][2][pk_g2]), BLOCK_CHANS)
            cm2 = valid_f & ((m3_g2 >= THRESH_ALL3) | (s2_g2 >= THRESH_2OF3))
            if np.any(cm2):
                idxs = np.where(cm2)[0]
                order = idxs[np.argsort(-np.maximum(m3_g2[idxs], s2_g2[idxs]))]
                taken2: list[int] = []
                for idx in order:
                    ii = int(idx)
                    if any(abs(ii - t) < 32 for t in taken2):
                        continue
                    d1p, d2p = int(on_g2[0][1][ii]), int(on_g2[0][2][ii])
                    off_m = matched_g2_off_max(z_scans, ii, d1p, d2p, BLOCK_CHANS)
                    if off_m < G2_OFF_VETO:
                        taken2.append(ii)
                        triggers.append({
                            "star": star, "band_family": cad["band_family"], "format": cad["format"],
                            "slab": slabel, "blk": blk, "channel": "G2_DECHIRP",
                            "freq_mhz": round(float(freqs[ii]), 8), "ch_in_file": int(ch0 + b0 + ii),
                            "width_bins": int(G2_WIDTH), "d1_bins": d1p, "d2_bins": d2p,
                            "snr_on_min3": round(float(m3_g2[ii]), 3), "snr_on_2nd": round(float(s2_g2[ii]), 3),
                            "snr_off_max": round(off_m, 3), "rfi_frac_blk": round(rfi_frac, 6),
                        })
            tails.append({"star": star, "slab": slabel, "blk": blk, "channel": "G2", "freq_mhz": round(float(freqs[pk_g2]), 7), "snr_on2": round(float(s2_g2[pk_g2]), 3), "snr_off_max": round(g2_off_pk, 3)})

            # G3: Fine spectral comb v2
            c_on = [compute_g3_comb_score_v2(z_scans[si])[0] for si in (0, 2, 4)]
            c_off = [compute_g3_comb_score_v2(z_scans[si])[0] for si in (1, 3, 5)]
            c_2nd = float(sorted(c_on)[1])
            c_om = float(max(c_off))
            if (c_2nd >= G3_COMB_ON_THRESH) and (c_om < G3_COMB_OFF_MAX) and (c_2nd / max(c_om, 1.0) >= G3_COMB_RATIO):
                triggers.append({
                    "star": star, "band_family": cad["band_family"], "format": cad["format"],
                    "slab": slabel, "blk": blk, "channel": "G3_COMB",
                    "freq_mhz": round(fc_mid, 8), "ch_in_file": int(ch0 + b0 + BLOCK_CHANS // 2),
                    "width_bins": 3, "d1_bins": 0, "d2_bins": 0,
                    "snr_on_min3": round(float(min(c_on)), 3), "snr_on_2nd": round(c_2nd, 3),
                    "snr_off_max": round(c_om, 3), "rfi_frac_blk": round(rfi_frac, 6),
                })

            # G4: OOK / packet burst
            g4r = evaluate_g4_cadence(z_scans, valid_f)
            for tr in g4r["triggers"]:
                ii = int(tr["idx"])
                triggers.append({
                    "star": star, "band_family": cad["band_family"], "format": cad["format"],
                    "slab": slabel, "blk": blk, "channel": "G4_OOK_PACKET",
                    "freq_mhz": round(float(freqs[ii]), 8), "ch_in_file": int(ch0 + b0 + ii),
                    "width_bins": int(tr["width_bins"]), "d1_bins": int(tr["d1_bins"]), "d2_bins": 0,
                    "snr_on_min3": round(tr["snr_on_min3"], 3), "snr_on_2nd": round(tr["snr_on_2nd"], 3),
                    "snr_off_max": round(tr["snr_off_max"], 3), "rfi_frac_blk": round(rfi_frac, 6),
                })
            tails.append({"star": star, "slab": slabel, "blk": blk, "channel": "G4", "freq_mhz": round(float(freqs[g4r["pk_idx"]]), 7), "snr_on2": round(g4r["max_gated_on2"], 3), "snr_off_max": round(g4r["peak_off_max"], 3)})

            diags.append({
                "star": star, "band_family": cad["band_family"], "slab": slabel, "blk": blk,
                "fc_mhz": round(fc_mid, 5), "n_valid": n_val, "rfi_5sig_pct": round(100.0 * rfi_frac, 5),
                "g1_on2": round(g1_blk_max, 3), "g2_on2": round(float(s2_g2[pk_g2]), 3),
                "g3_on2": round(c_2nd, 3), "g4_on2": round(g4r["max_gated_on2"], 3),
            })

        del arrs
        gc.collect()

    # Sensitivity & EIRP (radiometer equation, SEFD=40 Jy, 2 polarizations)
    t_int = tsamp_ref * nt_ref
    s_min_10sig = 10.0 * PARKES_SEFD_JY / math.sqrt(max(2.0 * df_ref * t_int, 1e-6))
    dist_m = float(cad["dist_pc"]) * 3.0856775814913673e16
    eirp_w1_gw = (4.0 * math.pi * dist_m * dist_m * (s_min_10sig * 1e-26) * df_ref) / 1e9
    eirp_g4_gw = eirp_w1_gw * math.sqrt(nt_ref / 4.0)
    bw_clean_mhz = (valid_chan_tot * df_ref) / 1e6
    mean_rfi_pct = 100.0 * float(np.mean(rfi_vals)) if rfi_vals else 0.0

    # Keep only top 6 sub-threshold tails per star for compactness
    tails.sort(key=lambda x: -x["snr_on2"])
    result = {
        "star": star,
        "common_name": cad["common_name"],
        "band_family": cad["band_family"],
        "format": cad["format"],
        "ra_deg": cad["ra_deg"],
        "dec_deg": cad["dec_deg"],
        "dist_pc": cad["dist_pc"],
        "is_exoplanet_host": bool(cad["is_exoplanet_host"]),
        "n_exoplanets": int(cad["n_exoplanets"]),
        "in_subms_dual_regime": bool(cad["in_subms_dual_regime"]),
        "n_t_use": int(nt_ref),
        "tsamp_s": round(tsamp_ref, 5),
        "df_hz": round(df_ref, 5),
        "blocks_clean": int(blocks_clean),
        "bw_clean_mhz": round(bw_clean_mhz, 5),
        "mean_rfi_5sig_pct": round(mean_rfi_pct, 5),
        "s_min_10sig_jy": round(s_min_10sig, 4),
        "eirp_w1_gw": round(eirp_w1_gw, 4),
        "eirp_g4_gw": round(eirp_g4_gw, 4),
        "bytes_streamed": int(bytes_rx),
        "http_reqs": int(n_reqs),
        "elapsed_s": round(time.time() - t_start, 2),
        "triggers": triggers,
        "top_tails": tails[:6],
        "diags": diags,
    }
    if use_ckpt:
        CKPT_DIR.mkdir(parents=True, exist_ok=True)
        ckpt_path.write_text(json.dumps(result), encoding="utf-8")
    # Attach tiles only in memory return (never serialized into checkpoint JSON)
    if save_tiles and quiet_tiles:
        result["_tiles"] = quiet_tiles
    return result


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--max-stars", type=int, default=0)
    ap.add_argument("--bench-trials", type=int, default=2000)
    ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()

    t0 = time.time()
    man = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    cads = man["cadences"]
    if args.max_stars > 0:
        cads = cads[: args.max_stars]
    prefix = "dry_" if args.dry_run else ""
    use_ckpt = not args.dry_run
    RES.mkdir(parents=True, exist_ok=True)

    print(f"[N60 Analyzer] mode={'DRY_RUN' if args.dry_run else 'PRODUCTION'} stars={len(cads)} workers={args.workers} bench={args.bench_trials}", flush=True)

    # Stream up to 24 quiet OFF tiles directly in RAM for the real-sky benchmark
    tile_pool: list[tuple[str, np.ndarray]] = []
    results: list[dict] = []
    with ProcessPoolExecutor(max_workers=args.workers) as ex:
        futs = {}
        for idx, cad in enumerate(cads):
            save_t = idx < 18 or args.dry_run
            fu = ex.submit(process_one_star, (cad, use_ckpt, save_t))
            futs[fu] = cad["star"]
        done = 0
        for fu in as_completed(futs):
            r = fu.result()
            tiles = r.pop("_tiles", [])
            for t_item in tiles:
                if len(tile_pool) < 24:
                    tile_pool.append(t_item)
            results.append(r)
            done += 1
            if done <= 5 or done % 10 == 0 or done == len(cads):
                print(f"  [{done:3d}/{len(cads)}] {r['star']:10s} {r['band_family']:12s} blks={r['blocks_clean']:3d} "
                      f"bw={r['bw_clean_mhz']:.3f}MHz rfi={r['mean_rfi_5sig_pct']:.4f}% trig={len(r['triggers'])} "
                      f"rx={r['bytes_streamed']/1048576:.1f}MiB ({r['elapsed_s']:.1f}s)", flush=True)

    # Fallback: if checkpoints skipped tile collection on restart, fetch 4 quiet UWL slabs directly
    if len(tile_pool) < 4:
        print(f"[N60 Analyzer] Gathering fresh quiet OFF tiles ({len(tile_pool)} in memory)...", flush=True)
        for cad in cads[:6]:
            for slab in cad["slabs"]:
                if len(tile_pool) >= 8:
                    break
                n_t_use = min(16, min(int(s["n_t"]) for s in slab["scans"]))
                ch0 = int(slab["ch0"])
                arrs = []
                for sc in slab["scans"]:
                    if cad["format"] == "HDF5_FINE":
                        a, _, _ = stream_hdf5_slab(sc["url"], ch0, ch0 + BLOCK_CHANS)
                        a = a[:n_t_use]
                    else:
                        a, _, _ = stream_sigproc_fil_slab(sc["url"], int(slab["header_bytes"]), int(slab["nchans_file"]), ch0, BLOCK_CHANS, n_t_use)
                    arrs.append(a)
                z_s, vf = normalize_fine_block(arrs, 0, int(slab["n_chans_slab"]), mask_coarse_dc=(cad["format"] == "HDF5_FINE"))
                if int(np.sum(vf)) >= 4096:
                    tile_pool.append((slab["label"], np.stack([z[:, 2048:6144] for z in z_s], axis=0).astype(np.float32)))

    results.sort(key=lambda x: x["star"])

    # --- 2,000-trial Real-Sky Blind-Spot v3 Benchmark ---
    print(f"[N60 Analyzer] Running {args.bench_trials}-trial benchmark on {len(tile_pool)} real Parkes tiles...", flush=True)
    rng = np.random.default_rng(60002026)
    kinds = ["GAJJAR_PLASMA_10_350HZ", "FINE_CURVED_ORBITAL", "FINE_HARMONIC_COMB", "TEMPORAL_OOK_PACKET_BURST", "NULL_NOISE_FPR"]
    per_kind = args.bench_trials // len(kinds)
    bench_rows: list[dict] = []
    rec_by_kind: dict[str, list[bool]] = {k: [] for k in kinds}
    cls_hits = 0
    for kind in kinds:
        for t_i in range(per_kind):
            slabel, tile_arr = tile_pool[int(rng.integers(0, len(tile_pool)))]
            base = [tile_arr[s] for s in range(6)]
            inj, eff = inject_fine_signal(base, kind, rng)
            ev = evaluate_tile_all(inj)
            if kind == "GAJJAR_PLASMA_10_350HZ":
                hit = bool(ev["g1_hit"])
            elif kind == "FINE_CURVED_ORBITAL":
                hit = bool(ev["g2_hit"])
            elif kind == "FINE_HARMONIC_COMB":
                hit = bool(ev["g3_hit"])
            elif kind == "TEMPORAL_OOK_PACKET_BURST":
                hit = bool(ev["g4_hit"])
            else:
                hit = bool(ev["g1_hit"] or ev["g2_hit"] or ev["g3_hit"] or ev["g4_hit"])
            rec_by_kind[kind].append(hit)
            if kind != "NULL_NOISE_FPR" and ev["classical_hit"]:
                cls_hits += 1
            bench_rows.append({
                "trial_id": len(bench_rows), "kind": kind, "tile_slab": slabel,
                "injected_eff_snr": round(eff, 3), "detected": int(hit),
                "classical_1bin_hit": int(ev["classical_hit"]),
                "g1_hit": int(ev["g1_hit"]), "g2_hit": int(ev["g2_hit"]),
                "g3_hit": int(ev["g3_hit"]), "g4_hit": int(ev["g4_hit"]),
            })

    g1_rec = 100.0 * sum(rec_by_kind["GAJJAR_PLASMA_10_350HZ"]) / max(1, per_kind)
    g2_rec = 100.0 * sum(rec_by_kind["FINE_CURVED_ORBITAL"]) / max(1, per_kind)
    g3_rec = 100.0 * sum(rec_by_kind["FINE_HARMONIC_COMB"]) / max(1, per_kind)
    g4_rec = 100.0 * sum(rec_by_kind["TEMPORAL_OOK_PACKET_BURST"]) / max(1, per_kind)
    mean_rec = 0.25 * (g1_rec + g2_rec + g3_rec + g4_rec)
    null_fpr = 100.0 * sum(rec_by_kind["NULL_NOISE_FPR"]) / max(1, per_kind)
    cls_rec = 100.0 * cls_hits / max(1, 4 * per_kind)

    all_triggers = [tr for r in results for tr in r["triggers"]]
    all_diags = [d for r in results for d in r["diags"]]
    all_tails = sorted([t for r in results for t in r["top_tails"]], key=lambda x: -x["snr_on2"])[:40]
    tot_rx = sum(r["bytes_streamed"] for r in results)
    tot_reqs = sum(r["http_reqs"] for r in results)
    tot_blks = sum(r["blocks_clean"] for r in results)
    tot_bw = sum(r["bw_clean_mhz"] for r in results)

    # Save CSV outputs
    cad_fields = ["star", "common_name", "band_family", "format", "ra_deg", "dec_deg", "dist_pc",
                  "is_exoplanet_host", "n_exoplanets", "in_subms_dual_regime", "n_t_use", "tsamp_s",
                  "df_hz", "blocks_clean", "bw_clean_mhz", "mean_rfi_5sig_pct", "s_min_10sig_jy",
                  "eirp_w1_gw", "eirp_g4_gw", "triggers_stage2", "bytes_streamed", "elapsed_s"]
    with (RES / f"{prefix}N60_CADENCE_SUMMARY.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cad_fields)
        w.writeheader()
        for r in results:
            row = {k: r[k] for k in cad_fields if k != "triggers_stage2"}
            row["triggers_stage2"] = len(r["triggers"])
            w.writerow(row)

    if all_diags:
        with (RES / f"{prefix}N60_BLOCK_DIAGNOSTICS.csv").open("w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(all_diags[0].keys()))
            w.writeheader()
            w.writerows(all_diags)

    trig_fields = ["star", "band_family", "format", "slab", "blk", "channel", "freq_mhz", "ch_in_file",
                   "width_bins", "d1_bins", "d2_bins", "snr_on_min3", "snr_on_2nd", "snr_off_max", "rfi_frac_blk"]
    with (RES / f"{prefix}N60_STAGE2_TRIGGERS.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=trig_fields)
        w.writeheader()
        w.writerows(all_triggers)

    with (RES / f"{prefix}N60_INJECTION_BENCHMARK.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(bench_rows[0].keys()))
        w.writeheader()
        w.writerows(bench_rows)

    summary = {
        "campaign": "SPOR_N60_PARKES_UWL_100STAR_SOUTH_SUB1PCT_WATERHOLE_RADIO",
        "mode": "DRY_RUN" if args.dry_run else "PRODUCTION",
        "completed_utc": datetime.now(timezone.utc).isoformat(),
        "elapsed_s": round(time.time() - t0, 2),
        "radio_only": True,
        "ram_only_streaming": True,
        "zero_forced_negatives": True,
        "stars_analyzed": len(results),
        "scans_analyzed": len(results) * 6,
        "pksuwl_stars": sum(1 for r in results if r["band_family"] == "PARKES_UWL"),
        "parkes_10cm_h5_stars": sum(1 for r in results if r["band_family"] == "PARKES_10CM_S"),
        "exoplanet_hosts": sum(1 for r in results if r["is_exoplanet_host"]),
        "dual_regime_subms_overlap": sum(1 for r in results if r["in_subms_dual_regime"]),
        "blocks_clean_total": int(tot_blks),
        "bw_clean_mhz_total": round(tot_bw, 4),
        "bytes_streamed_total": int(tot_rx),
        "gib_streamed_total": round(tot_rx / (1024**3), 4),
        "http_reqs_total": int(tot_reqs),
        "stage2_triggers_total": len(all_triggers),
        "bench_trials_total": len(bench_rows),
        "bench_tiles_used": len(tile_pool),
        "g1_recall_pct": round(g1_rec, 3),
        "g2_recall_pct": round(g2_rec, 3),
        "g3_recall_pct": round(g3_rec, 3),
        "g4_recall_pct": round(g4_rec, 3),
        "mean_signal_recall_pct": round(mean_rec, 4),
        "null_noise_fpr_pct": round(null_fpr, 3),
        "classical_1bin_completeness_pct": round(cls_rec, 3),
        "top_subthreshold_tails": all_tails[:20],
        "trigger_counts_by_star": {r["star"]: len(r["triggers"]) for r in results if r["triggers"]},
    }
    (RES / f"{prefix}N60_ANALYZER_SUMMARY.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")

    # Purge checkpoints strictly on production completion
    if use_ckpt and CKPT_DIR.exists():
        shutil.rmtree(CKPT_DIR, ignore_errors=True)

    print(f"[N60 Analyzer DONE] stars={len(results)} blks={tot_blks} bw={tot_bw:.2f}MHz rx={tot_rx/(1024**3):.3f}GiB "
          f"trigs={len(all_triggers)} recall={mean_rec:.3f}% (G1={g1_rec:.2f} G2={g2_rec:.2f} G3={g3_rec:.2f} G4={g4_rec:.2f}) "
          f"nullFPR={null_fpr:.2f}% cls={cls_rec:.2f}% in {summary['elapsed_s']}s", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
