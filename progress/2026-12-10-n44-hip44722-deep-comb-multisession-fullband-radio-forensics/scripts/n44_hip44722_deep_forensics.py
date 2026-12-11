#!/usr/bin/env python3
"""Spor N44: Exhaustive Six-Pillar (K1-K6) Deep Radio Forensics of HIP44722.

Runs 100% strictly in RAM (zero .h5/.hdf5/.npy/.tmp written to disk), with
prospectively locked quantitative gates and zero_forced_negatives: true.

Pillars:
  K1: De-drifted co-drifting sideband / comb forensics (+-500 Hz & +-1500 Hz)
  K2: Nearby +-50 kHz drifting cluster forensics + 12 AGBT16B_999_32 peers
  K3: Cross-session multi-epoch GBT S-band sweep (48 scans, >=24 sessions, >1 deg)
  K4: Full 2200-2300 MHz ITU S-band (35 chunks) + 2288.438 MHz 2D & +-5.126 MHz comb
  K5: Physical kinematics (GBT Earth rotation, EIRP, 37 DSN ch, 2016 Horizons)
  K6: 1,000-trial empirical injection calibration on quiet HIP44722 S-band tiles
"""
from __future__ import annotations

import argparse
import bisect
import csv
import gc
import hashlib
import http.client
import io
import json
import math
import os
import ssl
import sys
import threading
import time
import urllib.parse
import urllib.request
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")
os.environ.setdefault("NUMEXPR_NUM_THREADS", "1")

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
PYDEPS_N10 = ROOT / "analysis_workspace/work_n10_20261127_bl_radio_blindspot_abacad/pydeps"
if str(PYDEPS_N10) not in sys.path:
    sys.path.insert(0, str(PYDEPS_N10))

import h5py  # noqa: E402
import hdf5plugin  # noqa: E402,F401
import numpy as np  # noqa: E402

WS44 = ROOT / "analysis_workspace/work_n44_20261210_hip44722_deep_comb_multisession_fullband_radio_forensics"
RES44 = WS44 / "results"
MANIFEST_PATH = ROOT / "inputs_n44_20261210/n44_hip44722_deep_manifest.json"

STAR = "HIP44722"
CAND_FREQ_MHZ = 2293.5640373
CAND_DRIFT_HZ_S = -0.01223
CLUSTER_2293_5514_MHZ = 2293.5514139
TWIN_2288_MHZ = 2288.438224

CHUNK_SIZE = 1048576
EDGE_MASK = 24
DC_MASK_HALF = 4
COARSE_CENTER_BIN = CHUNK_SIZE // 2

# Prospectively Locked Pillar Thresholds (zero_forced_negatives: true)
K1_CORE_MASK_HZ = 15.0
K1_ANNULUS_MAX_HZ = 500.0
K1_MATCH_TOL_HZ = 14.0
K1_ON_SB_MIN_T4 = 5.5
K1_OFF_SB_SINGLE_T4 = 7.0
K1_OFF_SB_MULTI_T4 = 5.5
K1_OFF_SB_MULTI_MIN_SCANS = 2
K1_COMB_CORR_MIN = 0.40
K1_COMB_OFF_MIN_T4 = 6.5

K2_PEER_NARROW_KHZ = 2.5
K2_PEER_TIGHT_KHZ = 1.5
K2_PEER_SPEC_THRESH = 6.5
K2_PEER_TOP4_THRESH = 7.5
K2_PEER_MIN_HITS = 2
K2_PEER_SINGLE_T4 = 9.0
K2_PEER_DRIFT_TOL_HZ_S = 0.05
K2_CLUSTER_OFF_MIN_T4 = 8.0
K2_CLUSTER_DRIFT_TOL_HZ_S = 0.010
K2_CLUSTER_PEARSON_MIN = 0.70

K3_MATCH_HALF_KHZ = 1.5
K3_SPEC_THRESH = 6.5
K3_TOP4_THRESH = 7.5
K3_MIN_SCANS = 2
K3_MIN_SESSIONS = 2
K3_SINGLE_TIGHT_HZ = 500.0
K3_SINGLE_T4 = 10.0

K4_EXCLUSION_RADIUS_KHZ = 150.0
K4_LOOKALIKE_MIN_T4 = 7.5
K4_LOOKALIKE_PEARSON_MIN = 0.70
K4_LOOKALIKE_STRONG_T4 = 9.0
K4_DRIFT_TWIN_TOL_HZ_S = 0.0025
K4_DRIFT_TWIN_MIN_T4 = 10.0
K4_DRIFT_TWIN_MIN_SPEC = 7.0
K4_DRIFT_TWIN_MIN_COUNT = 2
K4_HARMONIC_MATCH_KHZ = 2.5
K4_HARMONIC_MIN_T4 = 8.0
K4_HARMONIC_MIN_RUNGS = 2
K4_NMS_SEP_BINS = 500


HORIZONS_SPACECRAFT = [
    ("STEREO-A", "-234"),
    ("STEREO-B", "-235"),
    ("SOHO", "-21"),
    ("ACE", "-92"),
    ("WIND", "-8"),
    ("DSCOVR", "-78"),
    ("SDO", "-136395"),
    ("LRO", "-85"),
    ("Cassini", "-82"),
    ("Juno", "-61"),
    ("New Horizons", "-98"),
    ("Dawn", "-203"),
    ("MRO", "-74"),
    ("MAVEN", "-202"),
    ("OSIRIS-REx", "-64"),
    ("THEMIS-B", "-192"),
    ("THEMIS-C", "-193"),
    ("MMS1", "-136"),
    ("Gaia", "-139479"),
    ("Voyager 1", "-31"),
    ("Voyager 2", "-32"),
]

BLDATA_HOST = "bldata.berkeley.edu"
BLDATA_PINNED_CERT_SHA256 = "0F4C89F18B0A1AC1360F9616B608819DBF3F762FA657FEC12603312304A42199"


class _PinnedBLDataHTTPSConnection(http.client.HTTPSConnection):
    """HTTPSConnection strictly pinned to verified bldata.berkeley.edu SHA-256 cert fingerprint."""

    def connect(self) -> None:
        super().connect()
        der = self.sock.getpeercert(binary_form=True)
        fp = hashlib.sha256(der).hexdigest().upper()
        if fp != BLDATA_PINNED_CERT_SHA256:
            try:
                self.sock.close()
            except Exception:
                pass
            raise ssl.SSLError(f"bldata.berkeley.edu cert fingerprint mismatch: {fp}")


class KeepAliveRangeFile(io.RawIOBase):
    def __init__(self, url: str, block_sz: int = 524288) -> None:
        p = urllib.parse.urlparse(url)
        self.scheme = p.scheme or "https"
        self.host = p.netloc
        self.path = p.path + ("?" + p.query if p.query else "")
        self._use_pinned = False
        self.conn = None
        for att in range(1, 5):
            try:
                self.conn = self._make_conn()
                self.conn.request("HEAD", self.path, headers={"User-Agent": "SETIsearch-N44/1.0"})
                r = self.conn.getresponse()
                r.read()
                if r.status != 200:
                    raise IOError(f"HEAD HTTP {r.status} on {url}")
                self.size = int(r.getheader("Content-Length") or 0)
                break
            except ssl.SSLCertVerificationError:
                try:
                    if self.conn is not None:
                        self.conn.close()
                except Exception:
                    pass
                self.conn = None
                if self.host == BLDATA_HOST and not self._use_pinned:
                    self._use_pinned = True
                    continue
                raise
            except Exception:
                try:
                    if self.conn is not None:
                        self.conn.close()
                except Exception:
                    pass
                self.conn = None
                if att == 4:
                    raise
                time.sleep(0.5 * att)
        self.pos = 0
        self.bytes_read = 0
        self._cache: dict[int, bytes] = {}
        self.block_sz = int(block_sz)
        self._pf_starts: list[int] = []
        self._pf_spans: list[tuple[int, int, bytes]] = []
        self._pf_lock = threading.Lock()

    def _make_conn(self):
        if self.scheme == "http":
            return http.client.HTTPConnection(self.host, timeout=45)
        if self._use_pinned and self.host == BLDATA_HOST:
            ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
            ctx.check_hostname = False
            ctx.verify_mode = ssl.CERT_NONE
            return _PinnedBLDataHTTPSConnection(self.host, timeout=45, context=ctx)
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
        for att in range(1, 6):
            try:
                if self.conn is None:
                    self.conn = self._make_conn()
                self.conn.request(
                    "GET",
                    self.path,
                    headers={"Range": f"bytes={lo}-{hi}", "User-Agent": "SETIsearch-N44/1.0"},
                )
                r = self.conn.getresponse()
                data = r.read()
                if r.status not in (200, 206):
                    raise IOError(f"Range HTTP {r.status}")
                self.bytes_read += len(data)
                return data
            except Exception:
                try:
                    if self.conn is not None:
                        self.conn.close()
                except Exception:
                    pass
                self.conn = None
                time.sleep(0.4 * att)
        raise IOError(f"Range read failed {lo}-{hi} on {self.path}")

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
            for att in range(1, 6):
                conn = getattr(tls, "conn", None)
                try:
                    if conn is None:
                        conn = self._make_conn()
                        tls.conn = conn
                    conn.request(
                        "GET",
                        self.path,
                        headers={"Range": f"bytes={lo}-{hi}", "User-Agent": "SETIsearch-N44/1.0"},
                    )
                    r = conn.getresponse()
                    data = r.read()
                    if r.status not in (200, 206):
                        raise IOError(f"Prefetch HTTP {r.status}")
                    with self._pf_lock:
                        self.bytes_read += len(data)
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
            if blk not in self._cache:
                lo = blk * self.block_sz
                hi = min(self.size - 1, lo + self.block_sz - 1)
                self._cache[blk] = self._get(lo, hi)
                if len(self._cache) > 96:
                    self._cache.pop(next(iter(self._cache)))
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
        try:
            if self.conn is not None:
                self.conn.close()
        except Exception:
            pass
        self.conn = None
        super().close()


def _prefetch_and_read_dset(rf: KeepAliveRangeFile, d, ranges_to_read: list[tuple[int, int]]) -> int:
    chunks = d.chunks
    if chunks and len(chunks) == 3 and int(chunks[0]) == 1 and int(d.shape[0]) <= 64:
        ch_f = int(chunks[2])
        n_t = int(d.shape[0])
        cs_set = set()
        for c0, c1 in ranges_to_read:
            for cs in range((c0 // ch_f) * ch_f, c1, ch_f):
                cs_set.add(cs)
        byte_ranges = []
        for t in range(n_t):
            for cs in sorted(cs_set):
                ci = d.id.get_chunk_info_by_coord((t, 0, cs))
                if int(ci.size) > 0:
                    byte_ranges.append((int(ci.byte_offset), int(ci.byte_offset) + int(ci.size) - 1))
        if byte_ranges:
            rf.prefetch_exact_ranges(byte_ranges, workers=8)
    return int(rf.bytes_read)


def stream_slice(url: str, c0: int, c1: int, block_sz: int = 524288) -> tuple[np.ndarray, int]:
    last_err = None
    for att in range(1, 6):
        rf = None
        try:
            rf = KeepAliveRangeFile(url, block_sz=block_sz)
            with h5py.File(rf, "r") as f:
                d = f["data"]
                _prefetch_and_read_dset(rf, d, [(c0, c1)])
                arr = np.asarray(d[:, 0, c0:c1], dtype=np.float32)
            return arr, int(rf.bytes_read)
        except Exception as exc:
            last_err = exc
            time.sleep(0.5 * att)
        finally:
            if rf is not None:
                try:
                    rf.close()
                except Exception:
                    pass
    raise RuntimeError(f"Failed streaming {url} [{c0}:{c1}]: {last_err}")


def zero_mean_pearson(a: np.ndarray, b: np.ndarray) -> float:
    x = a.astype(np.float64, copy=False) - float(np.mean(a))
    y = b.astype(np.float64, copy=False) - float(np.mean(b))
    dn = float(np.linalg.norm(x) * np.linalg.norm(y))
    return 0.0 if dn <= 1e-12 else float(np.dot(x, y) / dn)


def normalize_scan_preserve_persistent(arr: np.ndarray, c0: int, *, fine_mode: bool = True) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    x = arr.astype(np.float32, copy=True)
    x = np.where(np.isfinite(x) & (x > 0), x, np.nan)
    n_t, n_f = x.shape

    bad = np.zeros(n_f, dtype=bool)
    if fine_mode:
        g_idx = c0 + np.arange(n_f, dtype=np.int64)
        in_chunk = g_idx % CHUNK_SIZE
        bad = (
            (in_chunk < EDGE_MASK)
            | (in_chunk >= CHUNK_SIZE - EDGE_MASK)
            | (np.abs(in_chunk - COARSE_CENTER_BIN) <= DC_MASK_HALF)
        )
        if np.any(bad) and np.any(~bad):
            med_fill = np.nanmedian(x[:, ~bad], axis=1, keepdims=True)
            med_fill = np.where(np.isfinite(med_fill), med_fill, 1.0)
            x[:, bad] = med_fill

    row_med = np.nanmedian(x, axis=1, keepdims=True)
    row_med = np.where(np.isfinite(row_med), row_med, 1.0)
    x = np.where(np.isfinite(x), x, row_med)

    col_med = np.median(x, axis=0)
    bp_base = float(np.median(col_med))
    bp_mad = max(1e-6, 1.4826 * float(np.median(np.abs(col_med - bp_base))))
    clean_cols = np.abs(col_med - bp_base) <= 4.0 * bp_mad
    if int(np.sum(clean_cols)) < max(32, n_f // 4):
        clean_cols = np.ones(n_f, dtype=bool)

    med_t = np.median(x[:, clean_cols], axis=1, keepdims=True)
    mad_t = np.maximum(1e-6, 1.4826 * np.median(np.abs(x[:, clean_cols] - med_t), axis=1, keepdims=True))
    z = (x - med_t) / mad_t
    if fine_mode and np.any(bad):
        z[:, bad] = 0.0

    spec_z = np.mean(z, axis=0) * math.sqrt(float(n_t))
    k_top = min(4, n_t)
    top4_z = np.mean(np.partition(z, -k_top, axis=0)[-k_top:, :], axis=0) * math.sqrt(float(k_top))
    return z.astype(np.float32), spec_z.astype(np.float32), top4_z.astype(np.float32)


def _zscore_tile(tile: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    n_t = tile.shape[0]
    med = np.median(tile, axis=1, keepdims=True)
    mad = np.maximum(1e-4, 1.4826 * np.median(np.abs(tile - med), axis=1, keepdims=True))
    z = ((tile - med) / mad).astype(np.float32)
    spec = (np.mean(z, axis=0) * math.sqrt(float(n_t))).astype(np.float32)
    k_top = min(4, n_t)
    top4 = (np.mean(np.partition(z, -k_top, axis=0)[-k_top:, :], axis=0) * math.sqrt(float(k_top))).astype(np.float32)
    return z, spec, top4


def window_bounds(hdr: dict, f_mhz: float, half_bins: int = 16384) -> tuple[int, int, int]:
    fch1 = float(hdr["fch1_mhz"])
    foff = float(hdr["foff_mhz"])
    n_ch = int(hdr["shape"][2])
    cand_idx = int(round((f_mhz - fch1) / foff))
    c0 = max(0, ((cand_idx - half_bins) // 256) * 256)
    c1 = min(n_ch, ((cand_idx + half_bins + 255) // 256) * 256)
    return c0, c1, cand_idx


def _parabolic_peak_offset(v: np.ndarray, idx: int) -> float:
    if idx <= 0 or idx >= len(v) - 1:
        return float(idx)
    y0, y1, y2 = float(v[idx - 1]), float(v[idx]), float(v[idx + 1])
    denom = 2.0 * (y0 - 2.0 * y1 + y2)
    if abs(denom) < 1e-12:
        return float(idx)
    delta = (y0 - y2) / denom
    return float(idx) + max(-0.5, min(0.5, delta))


def measure_intra_scan_drift(z_slice: np.ndarray, tsamp_s: float, foff_mhz: float) -> float:
    """Measure parabolic split-half linear drift (Hz/s) inside a localized z-slice [n_t, n_f]."""
    n_t = z_slice.shape[0]
    if n_t < 4 or z_slice.shape[1] < 5:
        return 0.0
    h = n_t // 2
    p0 = np.mean(z_slice[:h], axis=0)
    p1 = np.mean(z_slice[h:], axis=0)
    c0 = _parabolic_peak_offset(p0, int(np.argmax(p0)))
    c1 = _parabolic_peak_offset(p1, int(np.argmax(p1)))
    dt = max(1.0, float(n_t - h) * tsamp_s * 0.5 + float(h) * tsamp_s * 0.5)
    return float(((c1 - c0) * foff_mhz * 1e6) / dt)


def dedrift_2d_window(
    z_mat: np.ndarray,
    scan_mjd: float,
    tsamp_s: float,
    mjd_a1: float,
    fch1_mhz: float,
    foff_mhz: float,
    c0: int,
    f_cand_mhz: float,
    drift_hz_s: float,
    df_hz_grid: np.ndarray,
) -> np.ndarray:
    """Resample 2D scan onto signed df_hz_grid (strictly ascending Hz) relative to drifting f_cand(t)."""
    n_t, n_f = z_mat.shape
    out = np.zeros((n_t, len(df_hz_grid)), dtype=np.float32)
    df_ch = df_hz_grid / (foff_mhz * 1e6)
    idx_base = np.arange(n_f, dtype=np.float64)
    for t in range(n_t):
        dt_t = (scan_mjd - mjd_a1) * 86400.0 + (t + 0.5) * tsamp_s
        f_t = f_cand_mhz + drift_hz_s * dt_t * 1e-6
        loc_t = (f_t - fch1_mhz) / foff_mhz - c0
        pos = loc_t + df_ch
        out[t] = np.interp(pos, idx_base, z_mat[t], left=0.0, right=0.0).astype(np.float32)
    return out


def compute_k1_forensics(
    disc_norm: list[tuple[np.ndarray, np.ndarray, np.ndarray]],
    disc_scans: list[dict],
    hdrs: list[dict],
    c0: int,
) -> dict:
    """Pillar K1: De-drifted +-1500 Hz sideband comb & carrier micro-kinematics."""
    fch1 = float(hdrs[0]["fch1_mhz"])
    foff = float(hdrs[0]["foff_mhz"])
    tsamp = float(hdrs[0]["tsamp_s"])
    mjd_a1 = float(disc_scans[0]["mjd"])
    abs_bin_hz = abs(foff) * 1e6
    half_bins = int(round(1500.0 / abs_bin_hz))  # ~537 bins -> [-1500, +1500] Hz
    df_hz = np.linspace(-half_bins * abs_bin_hz, half_bins * abs_bin_hz, 2 * half_bins + 1, dtype=np.float64)

    dd_mats = []
    fx_mats = []
    dd_t4 = []
    dd_sp = []
    fx_t4 = []
    for si in range(6):
        z_m = disc_norm[si][0]
        m_dd = dedrift_2d_window(
            z_m, float(disc_scans[si]["mjd"]), tsamp, mjd_a1, fch1, foff, c0, CAND_FREQ_MHZ, CAND_DRIFT_HZ_S, df_hz
        )
        m_fx = dedrift_2d_window(
            z_m, float(disc_scans[si]["mjd"]), tsamp, mjd_a1, fch1, foff, c0, CAND_FREQ_MHZ, 0.0, df_hz
        )
        dd_mats.append(m_dd)
        fx_mats.append(m_fx)
        n_t = m_dd.shape[0]
        k_top = min(4, n_t)
        dd_t4.append(np.mean(np.partition(m_dd, -k_top, axis=0)[-k_top:, :], axis=0) * math.sqrt(float(k_top)))
        dd_sp.append(np.mean(m_dd, axis=0) * math.sqrt(float(n_t)))
        fx_t4.append(np.mean(np.partition(m_fx, -k_top, axis=0)[-k_top:, :], axis=0) * math.sqrt(float(k_top)))

    dd_t4_arr = np.stack(dd_t4, axis=0)  # (6, n_sb)
    dd_sp_arr = np.stack(dd_sp, axis=0)
    fx_t4_arr = np.stack(fx_t4, axis=0)

    # Carrier trajectory & micro-kinematics across all 48 ON time rows
    core_mask = np.abs(df_hz) <= 35.0
    traj_t = []
    traj_df_hz = []
    traj_z = []
    for si in (0, 2, 4):
        m_fx = fx_mats[si]
        dt0 = (float(disc_scans[si]["mjd"]) - mjd_a1) * 86400.0
        idxs = np.where(core_mask)[0]
        for t in range(m_fx.shape[0]):
            sub = m_fx[t, idxs]
            pk_rel = int(np.argmax(sub))
            if float(sub[pk_rel]) >= 2.2:
                f_sub = _parabolic_peak_offset(sub, pk_rel)
                df_v = float(df_hz[idxs[0]] + f_sub * abs_bin_hz)
                traj_t.append(dt0 + (t + 0.5) * tsamp)
                traj_df_hz.append(df_v)
                traj_z.append(float(sub[pk_rel]))
    if len(traj_t) >= 6:
        slope_fit, int_fit = np.polyfit(np.array(traj_t), np.array(traj_df_hz), 1)
        resid = np.array(traj_df_hz) - (slope_fit * np.array(traj_t) + int_fit)
        rms_resid_hz = float(np.sqrt(np.mean(resid ** 2)))
    else:
        slope_fit, int_fit, rms_resid_hz = CAND_DRIFT_HZ_S, 0.0, 0.0

    # Sideband annulus analysis: 15 Hz <= |df| <= 500 Hz
    ann = (np.abs(df_hz) >= K1_CORE_MASK_HZ) & (np.abs(df_hz) <= K1_ANNULUS_MAX_HZ)
    ann_idx = np.where(ann)[0]
    on_dd_max = np.max(dd_t4_arr[[0, 2, 4]], axis=0)
    on_dd_2nd = np.sort(dd_t4_arr[[0, 2, 4]], axis=0)[1]
    on_dd_mean = np.mean(dd_t4_arr[[0, 2, 4]], axis=0)
    off_dd_max = np.max(dd_t4_arr[[1, 3, 5]], axis=0)
    off_dd_mean = np.mean(dd_t4_arr[[1, 3, 5]], axis=0)

    r_sb_on_off = zero_mean_pearson(on_dd_mean[ann], off_dd_mean[ann])
    r_sb_a1_b1 = zero_mean_pearson(dd_t4_arr[0, ann], dd_t4_arr[1, ann])
    r_sb_a1_c1 = zero_mean_pearson(dd_t4_arr[0, ann], dd_t4_arr[3, ann])
    r_sb_a1_d1 = zero_mean_pearson(dd_t4_arr[0, ann], dd_t4_arr[5, ann])

    # Identify ON de-drifted sidebands & check co-drifting OFF twins within +-14 Hz
    nms_bins = max(3, int(round(14.0 / abs_bin_hz)))
    tol_bins = max(3, int(round(K1_MATCH_TOL_HZ / abs_bin_hz)))
    on_pks_raw = [int(i) for i in ann_idx if float(on_dd_max[i]) >= 4.8]
    on_pks_kept = []
    for i in sorted(on_pks_raw, key=lambda k: float(on_dd_max[k]), reverse=True):
        if all(abs(i - k) >= nms_bins for k in on_pks_kept):
            on_pks_kept.append(i)

    matched_sidebands = []
    any_co_drift_pair = False
    for pi in sorted(on_pks_kept, key=lambda k: df_hz[k]):
        lo = max(0, pi - tol_bins)
        hi = min(len(df_hz), pi + tol_bins + 1)
        b1_v = float(np.max(dd_t4_arr[1, lo:hi]))
        c1_v = float(np.max(dd_t4_arr[3, lo:hi]))
        d1_v = float(np.max(dd_t4_arr[5, lo:hi]))
        off_vals = [b1_v, c1_v, d1_v]
        off_best = max(off_vals)
        n_off_5p5 = sum(1 for v in off_vals if v >= K1_OFF_SB_MULTI_T4)
        on_pk_v = float(on_dd_max[pi])
        co_hit = (on_pk_v >= K1_ON_SB_MIN_T4) and (
            (off_best >= K1_OFF_SB_SINGLE_T4) or (n_off_5p5 >= K1_OFF_SB_MULTI_MIN_SCANS)
        )
        if co_hit:
            any_co_drift_pair = True
        matched_sidebands.append({
            "df_hz": round(float(df_hz[pi]), 2),
            "on_dd_top4_max": round(on_pk_v, 3),
            "on_dd_top4_2nd": round(float(on_dd_2nd[pi]), 3),
            "a1_t4": round(float(dd_t4_arr[0, pi]), 3),
            "a2_t4": round(float(dd_t4_arr[2, pi]), 3),
            "a3_t4": round(float(dd_t4_arr[4, pi]), 3),
            "b1_max_within_14hz": round(b1_v, 3),
            "c1_max_within_14hz": round(c1_v, 3),
            "d1_max_within_14hz": round(d1_v, 3),
            "off_max_within_14hz": round(off_best, 3),
            "n_off_scans_ge_5p5": int(n_off_5p5),
            "co_drifting_rfi_hit": bool(co_hit),
        })

    # Standalone OFF sidebands inside 15..500 Hz
    off_pks_raw = [int(i) for i in ann_idx if float(off_dd_max[i]) >= 5.5]
    off_pks_kept = []
    for i in sorted(off_pks_raw, key=lambda k: float(off_dd_max[k]), reverse=True):
        if all(abs(i - k) >= nms_bins for k in off_pks_kept):
            off_pks_kept.append(i)
    off_sidebands = [
        {
            "df_hz": round(float(df_hz[pi]), 2),
            "off_dd_top4_max": round(float(off_dd_max[pi]), 3),
            "b1_t4": round(float(dd_t4_arr[1, pi]), 3),
            "c1_t4": round(float(dd_t4_arr[3, pi]), 3),
            "d1_t4": round(float(dd_t4_arr[5, pi]), 3),
            "on_dd_top4_max_14hz": round(float(np.max(on_dd_max[max(0, pi - tol_bins) : min(len(df_hz), pi + tol_bins + 1)])), 3),
        }
        for pi in sorted(off_pks_kept, key=lambda k: float(off_dd_max[k]), reverse=True)[:15]
    ]

    on_sb_max = float(np.max(on_dd_max[ann]))
    off_sb_max = float(np.max(off_dd_max[ann]))
    comb_corr_hit = (r_sb_on_off >= K1_COMB_CORR_MIN) and (on_sb_max >= K1_ON_SB_MIN_T4) and (off_sb_max >= K1_COMB_OFF_MIN_T4)
    k1_triggered = bool(any_co_drift_pair or comb_corr_hit)

    # Also check wide annulus 500 < |df| <= 1500 Hz diagnostics
    wide_ann = np.abs(df_hz) > K1_ANNULUS_MAX_HZ
    wide_on_max = float(np.max(on_dd_max[wide_ann]))
    wide_off_max = float(np.max(off_dd_max[wide_ann]))

    return {
        "k1_triggered": k1_triggered,
        "any_co_drift_pair": bool(any_co_drift_pair),
        "comb_corr_hit": bool(comb_corr_hit),
        "measured_48pt_drift_hz_s": round(float(slope_fit), 5),
        "drift_residual_rms_hz": round(float(rms_resid_hz), 3),
        "n_carrier_track_points": len(traj_t),
        "r_sb_on_off_15_500hz": round(float(r_sb_on_off), 4),
        "r_sb_a1_b1_15_500hz": round(float(r_sb_a1_b1), 4),
        "r_sb_a1_c1_15_500hz": round(float(r_sb_a1_c1), 4),
        "r_sb_a1_d1_15_500hz": round(float(r_sb_a1_d1), 4),
        "on_sb_15_500hz_max_t4": round(on_sb_max, 3),
        "off_sb_15_500hz_max_t4": round(off_sb_max, 3),
        "wide_500_1500hz_on_max_t4": round(wide_on_max, 3),
        "wide_500_1500hz_off_max_t4": round(wide_off_max, 3),
        "matched_on_sidebands": matched_sidebands,
        "off_sidebands_top": off_sidebands,
        "arrays": {
            "df_hz": df_hz.astype(np.float32),
            "dd_t4": dd_t4_arr.astype(np.float32),
            "fx_t4": fx_t4_arr.astype(np.float32),
            "dd_matrices": np.stack(dd_mats, axis=0).astype(np.float32),
        },
    }


def _spot_scan_worker(task: tuple[dict, list[float], float, float, float]) -> dict:
    """Read multiple +-4096-bin spots from one scan over a single cached KeepAliveRangeFile handle."""
    scan_meta, spot_freqs, cand_drift, mjd_a1, cand_freq = task
    hdr = scan_meta["hdf5_header"]
    fch1 = float(hdr["fch1_mhz"])
    foff = float(hdr["foff_mhz"])
    tsamp = float(hdr["tsamp_s"])
    n_ch = int(hdr["shape"][2])
    mjd = float(scan_meta.get("mjd", hdr.get("tstart_mjd", 0.0)))
    dt_h = (mjd - mjd_a1) * 24.0

    for att in range(1, 5):
        rf = None
        try:
            rf = KeepAliveRangeFile(scan_meta["url"], block_sz=262144)
            with h5py.File(rf, "r") as f:
                d = f["data"]
                bounds = []
                for fm in spot_freqs:
                    c0, c1, _ = window_bounds(hdr, fm, half_bins=4096)
                    bounds.append((fm, c0, c1))
                _prefetch_and_read_dset(rf, d, [(c0, c1) for _, c0, c1 in bounds])
                per_freq = {}
                for fm, c0, c1 in bounds:
                    arr = np.asarray(d[:, 0, c0:c1], dtype=np.float32)
                    z_mat, spec_z, top4_z = normalize_scan_preserve_persistent(arr, c0, fine_mode=True)
                    half_narrow = max(64, int(round((K3_MATCH_HALF_KHZ * 1e-3) / abs(foff))))
                    half_wide = max(128, int(round((5.0 * 1e-3) / abs(foff))))
                    half_tight = max(32, int(round((K3_SINGLE_TIGHT_HZ * 1e-6) / abs(foff))))
                    loc0 = int(round((fm - fch1) / foff)) - c0
                    # Check both fixed and drift-extrapolated (if within 6h)
                    centers = [loc0]
                    if abs(dt_h) <= 6.0 and abs(fm - cand_freq) < 0.02:
                        f_ext = fm + (cand_drift * dt_h * 3600.0) * 1e-6
                        centers.append(int(round((f_ext - fch1) / foff)) - c0)
                    max_sp, max_t4, max_px, best_df_khz, best_loc = 0.0, 0.0, 0.0, 0.0, loc0
                    for lc in centers:
                        lo, hi = max(0, lc - half_narrow), min(len(spec_z), lc + half_narrow + 1)
                        if hi > lo:
                            idx_t4 = lo + int(np.argmax(top4_z[lo:hi]))
                            sp_v = float(np.max(spec_z[lo:hi]))
                            t4_v = float(top4_z[idx_t4])
                            px_v = float(np.max(z_mat[:, lo:hi]))
                            if t4_v > max_t4:
                                max_t4 = t4_v
                                best_loc = idx_t4
                                best_df_khz = (fch1 + foff * (c0 + idx_t4) - fm) * 1e3
                            max_sp = max(max_sp, sp_v)
                            max_px = max(max_px, px_v)
                    tlo, thi = max(0, loc0 - half_tight), min(len(spec_z), loc0 + half_tight + 1)
                    tight_t4 = float(np.max(top4_z[tlo:thi])) if thi > tlo else 0.0
                    wlo, whi = max(0, loc0 - half_wide), min(len(spec_z), loc0 + half_wide + 1)
                    wide_t4 = float(np.max(top4_z[wlo:whi])) if whi > wlo else 0.0
                    intra_drift = 0.0
                    if max_t4 >= 6.0:
                        slo, shi = max(0, best_loc - 32), min(z_mat.shape[1], best_loc + 33)
                        intra_drift = measure_intra_scan_drift(z_mat[:, slo:shi], tsamp, foff)
                    per_freq[f"{fm:.4f}"] = {
                        "target_mhz": round(fm, 7),
                        "max_top4_z": round(max_t4, 3),
                        "max_spec_z": round(max_sp, 3),
                        "max_pix_z": round(max_px, 3),
                        "best_df_khz": round(best_df_khz, 4),
                        "tight_500hz_top4_z": round(tight_t4, 3),
                        "wide_5khz_top4_z": round(wide_t4, 3),
                        "intra_drift_hz_s": round(intra_drift, 5),
                    }
            return {
                "ok": True,
                "session": scan_meta.get("session", "AGBT16B_999_32"),
                "filename": scan_meta["filename"],
                "source_name": scan_meta.get("source_name", hdr.get("source_name", "")),
                "mjd": round(mjd, 6),
                "dt_hours_from_a1": round(dt_h, 4),
                "ang_sep_deg": scan_meta.get("ang_sep_deg", hdr.get("ang_sep_deg", None)),
                "bytes_streamed": int(rf.bytes_read),
                "spots": per_freq,
            }
        except Exception as exc:
            err = str(exc)
            time.sleep(0.4 * att)
        finally:
            if rf is not None:
                try:
                    rf.close()
                except Exception:
                    pass
    return {
        "ok": False,
        "session": scan_meta.get("session", "AGBT16B_999_32"),
        "filename": scan_meta["filename"],
        "source_name": scan_meta.get("source_name", ""),
        "mjd": round(mjd, 6),
        "dt_hours_from_a1": round(dt_h, 4),
        "ang_sep_deg": scan_meta.get("ang_sep_deg", None),
        "bytes_streamed": 0,
        "error": err,
        "spots": {},
    }


def compute_k2_forensics(
    disc_norm: list[tuple[np.ndarray, np.ndarray, np.ndarray]],
    disc_scans: list[dict],
    hdrs: list[dict],
    c0: int,
    cand_tvec_on: np.ndarray,
    peers_12: list[dict],
    dry_run: bool = False,
) -> tuple[dict, int]:
    """Pillar K2: Nearby +-50 kHz cluster emitter drift & 12 closest session peers."""
    fch1 = float(hdrs[0]["fch1_mhz"])
    foff = float(hdrs[0]["foff_mhz"])
    tsamp = float(hdrs[0]["tsamp_s"])
    n_f = len(disc_norm[0][2])
    freqs = fch1 + foff * (c0 + np.arange(n_f, dtype=np.float64))
    df_khz = (freqs - CAND_FREQ_MHZ) * 1e3

    t4_all = np.stack([d[2] for d in disc_norm], axis=0)  # (6, n_f)
    on_t4_2nd = np.sort(t4_all[[0, 2, 4]], axis=0)[1]
    off_t4_max = np.max(t4_all[[1, 3, 5]], axis=0)
    comb_max = np.max(t4_all, axis=0)

    ann = (np.abs(df_khz) >= 2.0) & (np.abs(df_khz) <= 60.0)
    cand_bins = np.where(ann & (comb_max >= 6.5))[0]
    kept = []
    for bi in cand_bins[np.argsort(comb_max[cand_bins])[::-1]]:
        b = int(bi)
        if all(abs(b - k) >= 25 for k in kept):
            kept.append(b)
        if len(kept) >= 40:
            break

    cluster_peaks = []
    cluster_twin = False
    for b in kept:
        host_si = int(np.argmax(t4_all[:, b]))
        lo_s, hi_s = max(0, b - 40), min(n_f, b + 41)
        intra_dr = measure_intra_scan_drift(disc_norm[host_si][0][:, lo_s:hi_s], tsamp, foff)
        # Pearson r of ON time vector vs candidate
        segs = []
        for si in (0, 2, 4):
            lo_b, hi_b = max(0, b - 2), min(n_f, b + 3)
            v = np.max(disc_norm[si][0][:, lo_b:hi_b], axis=1)
            segs.append(v - float(np.mean(v)))
        r_on = zero_mean_pearson(np.concatenate(segs), cand_tvec_on)

        # Inter-scan OFF drift if multiple OFF scans > 6.0
        off_pts_mjd, off_pts_f = [], []
        for osi in (1, 3, 5):
            lo_o, hi_o = max(0, b - 80), min(n_f, b + 81)
            pk_o = lo_o + int(np.argmax(t4_all[osi, lo_o:hi_o]))
            if float(t4_all[osi, pk_o]) >= 6.0:
                off_pts_mjd.append(float(disc_scans[osi]["mjd"]))
                off_pts_f.append(float(freqs[pk_o]))
        inter_off_dr = None
        if len(off_pts_mjd) >= 2:
            ts_o = np.array([(m - off_pts_mjd[0]) * 86400.0 for m in off_pts_mjd])
            fs_o = np.array([(f - off_pts_f[0]) * 1e6 for f in off_pts_f])
            if float(np.ptp(ts_o)) > 10.0:
                inter_off_dr = round(float(np.polyfit(ts_o, fs_o, 1)[0]), 5)

        dr_chk = inter_off_dr if inter_off_dr is not None else intra_dr
        twin_hit = (
            (float(off_t4_max[b]) >= K2_CLUSTER_OFF_MIN_T4)
            and (abs(float(dr_chk) - CAND_DRIFT_HZ_S) <= K2_CLUSTER_DRIFT_TOL_HZ_S)
            and (r_on >= K2_CLUSTER_PEARSON_MIN)
        )
        if twin_hit:
            cluster_twin = True

        cluster_peaks.append({
            "freq_mhz": round(float(freqs[b]), 7),
            "df_khz": round(float(df_khz[b]), 3),
            "host_scan": disc_scans[host_si]["role"],
            "comb_max_t4": round(float(comb_max[b]), 3),
            "on_t4_2nd": round(float(on_t4_2nd[b]), 3),
            "off_t4_max": round(float(off_t4_max[b]), 3),
            "per_scan_t4": {disc_scans[i]["role"]: round(float(t4_all[i, b]), 2) for i in range(6)},
            "intra_scan_drift_hz_s": round(float(intra_dr), 5),
            "inter_off_drift_hz_s": inter_off_dr,
            "on_time_pearson_r": round(float(r_on), 4),
            "cluster_twin_rfi": bool(twin_hit),
        })

    # Stream 12 closest peers across 3 frequencies
    use_peers = peers_12[:4] if dry_run else peers_12
    spot_freqs = [CAND_FREQ_MHZ, CLUSTER_2293_5514_MHZ, TWIN_2288_MHZ]
    mjd_a1 = float(disc_scans[0]["mjd"])
    tasks = [(p, spot_freqs, CAND_DRIFT_HZ_S, mjd_a1, CAND_FREQ_MHZ) for p in use_peers]
    with ProcessPoolExecutor(max_workers=6) as ex:
        peer_rows = list(ex.map(_spot_scan_worker, tasks))

    bytes_k2 = sum(int(r.get("bytes_streamed", 0)) for r in peer_rows)
    fkey_cand = f"{CAND_FREQ_MHZ:.4f}"
    n_peer_hits_cand = 0
    single_tight_peer_drift_hit = False
    max_peer_t4_cand, max_peer_t4_2293_551, max_peer_t4_2288 = 0.0, 0.0, 0.0
    for r in peer_rows:
        if not r.get("ok"):
            continue
        sc = r["spots"].get(fkey_cand, {})
        t4_c = float(sc.get("max_top4_z", 0.0))
        sp_c = float(sc.get("max_spec_z", 0.0))
        df_c = abs(float(sc.get("best_df_khz", 99.0)))
        max_peer_t4_cand = max(max_peer_t4_cand, t4_c)
        if df_c <= K2_PEER_NARROW_KHZ and (t4_c >= K2_PEER_TOP4_THRESH or sp_c >= K2_PEER_SPEC_THRESH):
            n_peer_hits_cand += 1
        if (
            df_c <= K2_PEER_TIGHT_KHZ
            and t4_c >= K2_PEER_SINGLE_T4
            and abs(float(sc.get("intra_drift_hz_s", 99.0)) - CAND_DRIFT_HZ_S) <= K2_PEER_DRIFT_TOL_HZ_S
        ):
            single_tight_peer_drift_hit = True
        max_peer_t4_2293_551 = max(max_peer_t4_2293_551, float(r["spots"].get(f"{CLUSTER_2293_5514_MHZ:.4f}", {}).get("max_top4_z", 0.0)))
        max_peer_t4_2288 = max(max_peer_t4_2288, float(r["spots"].get(f"{TWIN_2288_MHZ:.4f}", {}).get("max_top4_z", 0.0)))

    peer_rfi_hit = (n_peer_hits_cand >= K2_PEER_MIN_HITS) or single_tight_peer_drift_hit
    k2_triggered = bool(cluster_twin or peer_rfi_hit)

    # Compact 5-kHz binned profile for Fig 2
    step_b = 128  # ~358 Hz/bin across +-60 kHz (~335 pts)
    sel = np.where((np.abs(df_khz) <= 60.0))[0]
    i0, i1 = int(sel[0]), int(sel[-1]) + 1
    m_cov = ((i1 - i0) // step_b) * step_b
    k2_df_prof = np.mean(df_khz[i0 : i0 + m_cov].reshape(-1, step_b), axis=1).astype(np.float32)
    k2_on_prof = np.max(on_t4_2nd[i0 : i0 + m_cov].reshape(-1, step_b), axis=1).astype(np.float32)
    k2_off_prof = np.max(off_t4_max[i0 : i0 + m_cov].reshape(-1, step_b), axis=1).astype(np.float32)

    return {
        "k2_triggered": k2_triggered,
        "cluster_twin_hit": bool(cluster_twin),
        "peer_rfi_hit": bool(peer_rfi_hit),
        "n_cluster_peaks_ge_6p5": len(cluster_peaks),
        "cluster_peaks": cluster_peaks,
        "n_peers_evaluated": len(peer_rows),
        "n_peer_hits_2293_564": int(n_peer_hits_cand),
        "single_tight_peer_drift_hit": bool(single_tight_peer_drift_hit),
        "max_peer_top4_2293_564": round(max_peer_t4_cand, 3),
        "max_peer_top4_2293_5514": round(max_peer_t4_2293_551, 3),
        "max_peer_top4_2288_438": round(max_peer_t4_2288, 3),
        "peer_rows": peer_rows,
        "arrays": {
            "df_khz": k2_df_prof,
            "on_t4_2nd": k2_on_prof,
            "off_t4_max": k2_off_prof,
        },
    }, bytes_k2


def run_k3_cross_session(cross_scans: list[dict], mjd_a1: float, dry_run: bool = False) -> tuple[dict, int]:
    """Pillar K3: 48 cross-session GBT S-band scans across >=24 distinct sessions (>1 deg off target)."""
    use_scans = cross_scans[:6] if dry_run else cross_scans
    spot_freqs = [CAND_FREQ_MHZ, CLUSTER_2293_5514_MHZ, TWIN_2288_MHZ]
    tasks = [(sc, spot_freqs, CAND_DRIFT_HZ_S, mjd_a1, CAND_FREQ_MHZ) for sc in use_scans]
    with ProcessPoolExecutor(max_workers=12) as ex:
        rows = list(ex.map(_spot_scan_worker, tasks))

    bytes_k3 = sum(int(r.get("bytes_streamed", 0)) for r in rows)
    fkey_cand = f"{CAND_FREQ_MHZ:.4f}"
    fkey_2293_55 = f"{CLUSTER_2293_5514_MHZ:.4f}"
    fkey_2288 = f"{TWIN_2288_MHZ:.4f}"

    ok_rows = [r for r in rows if r.get("ok")]
    hits_cand = []
    single_tight_hit = False
    hits_2288 = 0
    hits_2293_55 = 0
    max_cand_t4, max_cand_sp, max_2288_t4, max_2293_55_t4 = 0.0, 0.0, 0.0, 0.0
    for r in ok_rows:
        sc = r["spots"].get(fkey_cand, {})
        t4_c = float(sc.get("max_top4_z", 0.0))
        sp_c = float(sc.get("max_spec_z", 0.0))
        max_cand_t4 = max(max_cand_t4, t4_c)
        max_cand_sp = max(max_cand_sp, sp_c)
        if t4_c >= K3_TOP4_THRESH or sp_c >= K3_SPEC_THRESH:
            hits_cand.append(r)
        if (
            float(sc.get("tight_500hz_top4_z", 0.0)) >= K3_SINGLE_T4
            and (-0.030 <= float(sc.get("intra_drift_hz_s", 99.0)) <= 0.010)
        ):
            single_tight_hit = True

        t4_55 = float(r["spots"].get(fkey_2293_55, {}).get("max_top4_z", 0.0))
        t4_88 = float(r["spots"].get(fkey_2288, {}).get("max_top4_z", 0.0))
        max_2293_55_t4 = max(max_2293_55_t4, t4_55)
        max_2288_t4 = max(max_2288_t4, t4_88)
        if t4_55 >= K3_TOP4_THRESH:
            hits_2293_55 += 1
        if t4_88 >= K3_TOP4_THRESH:
            hits_2288 += 1

    hit_sessions = sorted({r["session"] for r in hits_cand})
    k3_triggered = bool(
        (len(hits_cand) >= K3_MIN_SCANS and len(hit_sessions) >= K3_MIN_SESSIONS)
        or single_tight_hit
    )
    distinct_sessions_ok = sorted({r["session"] for r in ok_rows})

    return {
        "k3_triggered": k3_triggered,
        "scans_requested": len(use_scans),
        "scans_succeeded": len(ok_rows),
        "distinct_sessions_succeeded": len(distinct_sessions_ok),
        "hits_2293_564_count": len(hits_cand),
        "hits_2293_564_sessions": hit_sessions,
        "single_tight_500hz_hit": bool(single_tight_hit),
        "max_2293_564_top4_z": round(max_cand_t4, 3),
        "max_2293_564_spec_z": round(max_cand_sp, 3),
        "hits_2293_5514_ge_7p5": int(hits_2293_55),
        "max_2293_5514_top4_z": round(max_2293_55_t4, 3),
        "hits_2288_438_ge_7p5": int(hits_2288),
        "max_2288_438_top4_z": round(max_2288_t4, 3),
        "rows": rows,
    }, bytes_k3


# ---------------- PILLAR K4 FULL 2200-2300 MHz WORKER ----------------
def _k4_chunk_worker(task: tuple[list[int], dict, np.ndarray, int]) -> dict:
    chunk_indices, manifest, cand_tvec_on, n_t_ref = task
    scans = manifest["discovery_fine_scans"]
    hdr0 = scans[0]["hdf5_header"]
    fch1 = float(hdr0["fch1_mhz"])
    foff = float(hdr0["foff_mhz"])
    tsamp = float(hdr0["tsamp_s"])
    bin_per_step = 4096

    handles: dict[str, tuple[KeepAliveRangeFile, object]] = {}
    prev_bytes: dict[str, int] = {}
    bytes_tot = 0
    chunk_ov = []
    emitters = []
    n_rfi_peaks = 0

    def _read_cached_chunk(url: str, g0: int, g1: int) -> tuple[np.ndarray, int]:
        for att in range(1, 5):
            try:
                if url not in handles:
                    rf = KeepAliveRangeFile(url, block_sz=131072)
                    f = h5py.File(rf, "r")
                    handles[url] = (rf, f)
                    prev_bytes[url] = 0
                rf, f = handles[url]
                d = f["data"]
                _prefetch_and_read_dset(rf, d, [(g0, g1)])
                arr = np.asarray(d[:, 0, g0:g1], dtype=np.float32)
                rf._pf_spans.clear()
                rf._pf_starts.clear()
                db = int(rf.bytes_read) - prev_bytes[url]
                prev_bytes[url] = int(rf.bytes_read)
                return arr, db
            except Exception:
                old = handles.pop(url, None)
                if old is not None:
                    for obj in (old[1], old[0]):
                        try:
                            obj.close()
                        except Exception:
                            pass
                prev_bytes.pop(url, None)
                time.sleep(0.4 * att)
        return stream_slice(url, g0, g1, block_sz=524288)

    in_band_spots: dict[str, dict] = {}
    cutout_2288_pack = None
    spots_all = manifest.get("k4_spot_targets", [])
    half_n_sp = max(64, int(round((K4_HARMONIC_MATCH_KHZ * 1e-3) / abs(foff))))

    try:
        for ci in chunk_indices:
            g0 = ci * CHUNK_SIZE
            g1 = g0 + CHUNK_SIZE
            z_scans, sp_scans, t4_scans = [], [], []
            for s in scans:
                arr, nb = _read_cached_chunk(s["url"], g0, g1)
                bytes_tot += nb
                z, sp, t4 = normalize_scan_preserve_persistent(arr, g0, fine_mode=True)
                z_scans.append(z[:n_t_ref])
                sp_scans.append(sp)
                t4_scans.append(t4)
                del arr

            # Extract any K4 spot target falling inside [g0, g1) directly from RAM!
            for sp_meta in spots_all:
                fm = float(sp_meta["target_freq_mhz"])
                loc_g = int(round((fm - fch1) / foff))
                if g0 + half_n_sp <= loc_g < g1 - half_n_sp:
                    loc0 = loc_g - g0
                    lo, hi = max(0, loc0 - half_n_sp), min(CHUNK_SIZE, loc0 + half_n_sp + 1)
                    per_scan = []
                    for si in range(6):
                        pk = lo + int(np.argmax(t4_scans[si][lo:hi]))
                        fpk = fch1 + foff * (g0 + pk)
                        t4_v = float(t4_scans[si][pk])
                        sp_v = float(sp_scans[si][pk])
                        v_t = np.max(z_scans[si][:, max(0, pk - 2) : min(CHUNK_SIZE, pk + 3)], axis=1)
                        v_t = v_t - float(np.mean(v_t))
                        slo, shi = max(0, pk - 48), min(CHUNK_SIZE, pk + 49)
                        intra_dr = measure_intra_scan_drift(z_scans[si][:, slo:shi], tsamp, foff) if t4_v >= 6.0 else 0.0
                        per_scan.append({
                            "peak_freq_mhz": round(float(fpk), 7),
                            "top4_z": round(t4_v, 3),
                            "spec_z": round(sp_v, 3),
                            "intra_drift_hz_s": round(intra_dr, 5),
                            "tvec": v_t.astype(np.float32),
                        })
                    in_band_spots[sp_meta["name"]] = per_scan
                    if abs(fm - TWIN_2288_MHZ) < 0.05:
                        # Align all 6 cutout slices to strongest scan peak (or nominal loc0)
                        host_si = int(np.argmax([p["top4_z"] for p in per_scan]))
                        if per_scan[host_si]["top4_z"] >= 6.0:
                            pk_ref = int(round((per_scan[host_si]["peak_freq_mhz"] - fch1) / foff)) - g0
                        else:
                            pk_ref = loc0
                        klo = max(0, pk_ref - 256)
                        khi = min(CHUNK_SIZE, pk_ref + 256)
                        cutout_2288_pack = (
                            np.stack([z_scans[i][:n_t_ref, klo:khi] for i in range(6)], axis=0).astype(np.float32),
                            (fch1 + foff * (g0 + np.arange(klo, khi))).astype(np.float64),
                        )

            on_t4_2nd = np.sort(np.stack([t4_scans[0], t4_scans[2], t4_scans[4]], axis=0), axis=0)[1]
            off_t4_max = np.max(np.stack([t4_scans[1], t4_scans[3], t4_scans[5]], axis=0), axis=0)
            on_sp_2nd = np.sort(np.stack([sp_scans[0], sp_scans[2], sp_scans[4]], axis=0), axis=0)[1]
            off_sp_max = np.max(np.stack([sp_scans[1], sp_scans[3], sp_scans[5]], axis=0), axis=0)

            m_ov = (CHUNK_SIZE // bin_per_step) * bin_per_step
            f_ov = (fch1 + foff * (g0 + np.arange(0, m_ov, bin_per_step) + bin_per_step // 2)).astype(np.float32)
            on_ov = np.max(on_t4_2nd[:m_ov].reshape(-1, bin_per_step), axis=1).astype(np.float32)
            off_ov = np.max(off_t4_max[:m_ov].reshape(-1, bin_per_step), axis=1).astype(np.float32)
            both_ov = np.maximum(on_ov, off_ov).astype(np.float32)
            chunk_ov.append((ci, f_ov, on_ov, off_ov, both_ov))

            comb = np.maximum(on_t4_2nd, off_t4_max)
            pks_raw = np.where(comb >= K4_LOOKALIKE_MIN_T4)[0]
            kept = []
            for p in pks_raw[np.argsort(comb[pks_raw])[::-1]]:
                pi = int(p)
                if all(abs(pi - k) >= K4_NMS_SEP_BINS for k in kept):
                    kept.append(pi)

            for pi in kept:
                fpk = fch1 + foff * (g0 + pi)
                df_khz = (fpk - CAND_FREQ_MHZ) * 1e3
                if abs(df_khz) < K4_EXCLUSION_RADIUS_KHZ:
                    continue
                n_rfi_peaks += 1

                segs = []
                for si in (0, 2, 4):
                    lo_b, hi_b = max(0, pi - 2), min(CHUNK_SIZE, pi + 3)
                    v = np.max(z_scans[si][:, lo_b:hi_b], axis=1)
                    segs.append(v - float(np.mean(v)))
                r_on = zero_mean_pearson(np.concatenate(segs), cand_tvec_on)

                lo_p, hi_p = max(0, pi - 64), min(CHUNK_SIZE, pi + 65)
                # Honest drift measurement strictly from scans with real signal >= 6.0 sigma!
                on_idx_p = [si for si in (0, 2, 4) if float(np.max(t4_scans[si][lo_p:hi_p])) >= 6.0]
                off_idx_p = [si for si in (1, 3, 5) if float(np.max(t4_scans[si][lo_p:hi_p])) >= 6.0]

                est_drift_on = None
                if len(on_idx_p) >= 2:
                    ts_m = np.array([float(scans[si]["mjd"]) for si in on_idx_p])
                    ts_s = (ts_m - ts_m[0]) * 86400.0
                    pks_on = [lo_p + int(np.argmax(t4_scans[si][lo_p:hi_p])) for si in on_idx_p]
                    fs_hz = np.array([(pk - pks_on[0]) * foff * 1e6 for pk in pks_on])
                    if float(np.ptp(ts_s)) > 10.0:
                        est_drift_on = float(np.polyfit(ts_s, fs_hz, 1)[0])

                est_drift_off = None
                if len(off_idx_p) >= 2:
                    ts_m = np.array([float(scans[si]["mjd"]) for si in off_idx_p])
                    ts_s = (ts_m - ts_m[0]) * 86400.0
                    pks_off = [lo_p + int(np.argmax(t4_scans[si][lo_p:hi_p])) for si in off_idx_p]
                    fs_hz = np.array([(pk - pks_off[0]) * foff * 1e6 for pk in pks_off])
                    if float(np.ptp(ts_s)) > 10.0:
                        est_drift_off = float(np.polyfit(ts_s, fs_hz, 1)[0])

                # Host scan intra-scan drift across brightest scan among A1..D1
                per_scan_max = [float(np.max(t4_scans[si][lo_p:hi_p])) for si in range(6)]
                host_si = int(np.argmax(per_scan_max))
                intra_drift = measure_intra_scan_drift(z_scans[host_si][:, lo_p:hi_p], tsamp, foff)

                best_valid_drift = (
                    est_drift_on
                    if (est_drift_on is not None and float(on_t4_2nd[pi]) >= 7.0)
                    else (est_drift_off if est_drift_off is not None else intra_drift)
                )

                z_off_stack = np.stack([z_scans[1], z_scans[3], z_scans[5]], axis=0)
                off_twin = float(np.max(off_t4_max[max(0, pi - 40) : min(CHUNK_SIZE, pi + 41)])) >= 7.0
                if not off_twin:
                    off_twin = float(np.max(z_off_stack[:, :, max(0, pi - 24) : min(CHUNK_SIZE, pi + 25)])) >= 8.5

                top_val = float(max(on_t4_2nd[pi], off_t4_max[pi]))
                sp_val = float(max(on_sp_2nd[pi], off_sp_max[pi]))
                r_qual = (r_on >= K4_LOOKALIKE_PEARSON_MIN) and (off_twin or top_val >= K4_LOOKALIKE_STRONG_T4)
                drift_twin = (
                    (abs(float(best_valid_drift) - CAND_DRIFT_HZ_S) <= K4_DRIFT_TWIN_TOL_HZ_S)
                    and (top_val >= K4_DRIFT_TWIN_MIN_T4)
                    and (sp_val >= K4_DRIFT_TWIN_MIN_SPEC)
                )
                emitters.append({
                    "chunk": int(ci),
                    "freq_mhz": round(float(fpk), 7),
                    "delta_khz": round(float(df_khz), 3),
                    "on_top4_2nd": round(float(on_t4_2nd[pi]), 3),
                    "off_top4_max": round(float(off_t4_max[pi]), 3),
                    "on_spec_2nd": round(float(on_sp_2nd[pi]), 3),
                    "off_spec_max": round(float(off_sp_max[pi]), 3),
                    "on_time_pearson_r": round(float(r_on), 4),
                    "est_drift_on_hz_s": None if est_drift_on is None else round(float(est_drift_on), 5),
                    "est_drift_off_hz_s": None if est_drift_off is None else round(float(est_drift_off), 5),
                    "intra_drift_hz_s": round(float(intra_drift), 5),
                    "best_valid_drift_hz_s": round(float(best_valid_drift), 5),
                    "host_scan": scans[host_si]["role"],
                    "drift_twin_off": bool(off_twin),
                    "qualifies_r_twin": bool(r_qual),
                    "qualifies_strict_drift_twin": bool(drift_twin),
                })

            del z_scans, sp_scans, t4_scans
            gc.collect()
    finally:
        for rf, f in handles.values():
            for obj in (f, rf):
                try:
                    obj.close()
                except Exception:
                    pass
    return {
        "bytes": bytes_tot,
        "chunks": chunk_ov,
        "emitters": emitters,
        "n_rfi_peaks": n_rfi_peaks,
        "in_band_spots": in_band_spots,
        "cutout_2288_pack": cutout_2288_pack,
    }


def _k4_scan_spots_worker(task: tuple[dict, list[dict], np.ndarray, int]) -> dict:
    """Inspect all K4 harmonic/comb spots + extract full 2D 2288.438224 MHz slice from one scan."""
    scan_meta, spots, cand_seg_weights, si = task
    hdr = scan_meta["hdf5_header"]
    fch1 = float(hdr["fch1_mhz"])
    foff = float(hdr["foff_mhz"])
    tsamp = float(hdr["tsamp_s"])
    spot_freqs = [float(sp["target_freq_mhz"]) for sp in spots]

    last_err = None
    for att in range(1, 5):
        rf = None
        try:
            rf = KeepAliveRangeFile(scan_meta["url"], block_sz=524288)
            with h5py.File(rf, "r") as f:
                d = f["data"]
                bounds = [window_bounds(hdr, fm, half_bins=2048) for fm in spot_freqs]
                spot_res = {}
                cutout_2288 = None
                cutout_2288_freqs = None
                for sp_meta, (c0, c1, _) in zip(spots, bounds):
                    fm = float(sp_meta["target_freq_mhz"])
                    _prefetch_and_read_dset(rf, d, [(c0, c1)])
                    arr = np.asarray(d[:, 0, c0:c1], dtype=np.float32)
                    rf._pf_spans.clear()
                    rf._pf_starts.clear()
                    z_mat, spec_z, top4_z = normalize_scan_preserve_persistent(arr, c0, fine_mode=True)
                    half_n = max(64, int(round((K4_HARMONIC_MATCH_KHZ * 1e-3) / abs(foff))))
                    loc0 = int(round((fm - fch1) / foff)) - c0
                    lo, hi = max(0, loc0 - half_n), min(len(top4_z), loc0 + half_n + 1)
                    pk = lo + int(np.argmax(top4_z[lo:hi]))
                    fpk = fch1 + foff * (c0 + pk)
                    t4_v = float(top4_z[pk])
                    sp_v = float(spec_z[pk])
                    v_t = np.max(z_mat[:, max(0, pk - 2) : min(len(top4_z), pk + 3)], axis=1)
                    v_t = v_t - float(np.mean(v_t))
                    slo, shi = max(0, pk - 48), min(len(top4_z), pk + 49)
                    intra_dr = measure_intra_scan_drift(z_mat[:, slo:shi], tsamp, foff) if t4_v >= 6.0 else 0.0
                    spot_res[sp_meta["name"]] = {
                        "peak_freq_mhz": round(float(fpk), 7),
                        "top4_z": round(t4_v, 3),
                        "spec_z": round(sp_v, 3),
                        "intra_drift_hz_s": round(intra_dr, 5),
                        "tvec": v_t.astype(np.float32),
                    }
                    if abs(fm - TWIN_2288_MHZ) < 0.05:
                        klo = max(0, pk - 256)
                        khi = min(z_mat.shape[1], pk + 256)
                        # Fallback around loc0 if noise
                        if t4_v < 6.0:
                            klo = max(0, loc0 - 256)
                            khi = min(z_mat.shape[1], loc0 + 256)
                        cutout_2288 = z_mat[:, klo:khi].astype(np.float32)
                        cutout_2288_freqs = (fch1 + foff * (c0 + np.arange(klo, khi))).astype(np.float64)
            return {
                "role": scan_meta["role"],
                "mjd": float(scan_meta["mjd"]),
                "bytes": int(rf.bytes_read),
                "spot_res": spot_res,
                "cutout_2288": cutout_2288,
                "cutout_2288_freqs": cutout_2288_freqs,
            }
        except Exception as exc:
            last_err = exc
            time.sleep(0.4 * att)
        finally:
            if rf is not None:
                try:
                    rf.close()
                except Exception:
                    pass
    raise RuntimeError(f"Failed K4 spot reads on {scan_meta['url']}: {last_err}")


def run_k4_fullband_and_spots(
    manifest: dict,
    cand_tvec_on: np.ndarray,
    n_t_ref: int,
    dry_run: bool = False,
) -> tuple[dict, int]:
    wb = manifest["wb_100mhz_chunks"]
    c0_ch, c1_ch = int(wb["c0_chunk"]), int(wb["c1_chunk_incl"])
    all_chunks = list(range(c0_ch, c1_ch + 1))
    if dry_run:
        # 2 chunks covering 2293.564 MHz (chunk 173) & 2288.438 MHz (chunk 175) cleanly
        hdr0 = manifest["discovery_fine_scans"][0]["hdf5_header"]
        fch1_d, foff_d = float(hdr0["fch1_mhz"]), float(hdr0["foff_mhz"])
        c_cand = int(round((CAND_FREQ_MHZ - fch1_d) / foff_d)) // CHUNK_SIZE
        c_2288 = int(round((TWIN_2288_MHZ - fch1_d) / foff_d)) // CHUNK_SIZE
        use_chunks = sorted({c_cand, c_2288})
    else:
        use_chunks = all_chunks

    n_workers = min(8, len(use_chunks))
    groups = [use_chunks[i::n_workers] for i in range(n_workers)]
    tasks = [(g, manifest, cand_tvec_on, n_t_ref) for g in groups if g]

    with ProcessPoolExecutor(max_workers=len(tasks)) as ex:
        res_list = list(ex.map(_k4_chunk_worker, tasks))

    bytes_wb = sum(int(r["bytes"]) for r in res_list)
    n_rfi_peaks = sum(int(r["n_rfi_peaks"]) for r in res_list)
    chunk_rows = []
    emitters = []
    in_band_spots: dict[str, list[dict]] = {}
    cutout_2288_pack = None
    for r in res_list:
        chunk_rows.extend(r["chunks"])
        emitters.extend(r["emitters"])
        in_band_spots.update(r.get("in_band_spots", {}))
        if r.get("cutout_2288_pack") is not None:
            cutout_2288_pack = r["cutout_2288_pack"]
    chunk_rows.sort(key=lambda x: x[0])

    wb_freqs = np.concatenate([c[1] for c in chunk_rows]).astype(np.float32)
    wb_on_t4 = np.concatenate([c[2] for c in chunk_rows]).astype(np.float32)
    wb_off_t4 = np.concatenate([c[3] for c in chunk_rows]).astype(np.float32)
    wb_both_t4 = np.concatenate([c[4] for c in chunk_rows]).astype(np.float32)

    emitters_sorted = sorted(emitters, key=lambda e: max(e["on_top4_2nd"], e["off_top4_max"]), reverse=True)
    r_twins = [e for e in emitters_sorted if e["qualifies_r_twin"]]
    drift_twins = [e for e in emitters_sorted if e["qualifies_strict_drift_twin"]]

    # Stream ONLY remaining out-of-band spots (zero duplicate reads for spots inside 2200-2300 MHz!)
    spots_all = manifest["k4_spot_targets"]
    missing_spots = [sp for sp in spots_all if sp["name"] not in in_band_spots]
    if dry_run:
        # In dry-run, keep evaluated in-band spots only (0 redundant out-of-band spot fetches)
        missing_spots = []

    bytes_spots = 0
    if missing_spots:
        with ProcessPoolExecutor(max_workers=6) as ex:
            oob_res = list(
                ex.map(_k4_scan_spots_worker, [(sc, missing_spots, cand_tvec_on, si) for si, sc in enumerate(manifest["discovery_fine_scans"])])
            )
        bytes_spots = sum(int(r["bytes"]) for r in oob_res)
        for sp in missing_spots:
            nm = sp["name"]
            in_band_spots[nm] = [oob_res[i]["spot_res"][nm] for i in range(6)]
            if cutout_2288_pack is None and oob_res[0].get("cutout_2288") is not None:
                min_w = min(r["cutout_2288"].shape[1] for r in oob_res)
                cutout_2288_pack = (
                    np.stack([r["cutout_2288"][:n_t_ref, :min_w] for r in oob_res], axis=0).astype(np.float32),
                    oob_res[0]["cutout_2288_freqs"][:min_w],
                )

    disc_scans = manifest["discovery_fine_scans"]
    spots = [sp for sp in spots_all if sp["name"] in in_band_spots]
    spot_summary = []
    harmonic_5p126_hits = 0
    for sp in spots:
        nm = sp["name"]
        vals = in_band_spots[nm]
        on_t4 = sorted([vals[0]["top4_z"], vals[2]["top4_z"], vals[4]["top4_z"]])[1]
        off_t4 = max(vals[1]["top4_z"], vals[3]["top4_z"], vals[5]["top4_z"])
        comb_t4 = max(on_t4, off_t4)
        tv_on = np.concatenate([vals[i]["tvec"][:n_t_ref] for i in (0, 2, 4)])
        r_on = zero_mean_pearson(tv_on, cand_tvec_on)
        host_i = int(np.argmax([v["top4_z"] for v in vals]))
        if nm.startswith(("twin_2288", "comb_5p126")) and comb_t4 >= K4_HARMONIC_MIN_T4:
            harmonic_5p126_hits += 1
        spot_summary.append({
            "name": nm,
            "target_freq_mhz": sp["target_freq_mhz"],
            "delta_mhz": sp["delta_mhz"],
            "on_top4_2nd": round(float(on_t4), 3),
            "off_top4_max": round(float(off_t4), 3),
            "comb_top4": round(float(comb_t4), 3),
            "on_time_pearson_r": round(float(r_on), 4),
            "host_scan": disc_scans[host_i]["role"],
            "host_intra_drift_hz_s": vals[host_i]["intra_drift_hz_s"],
            "per_scan_top4": {disc_scans[i]["role"]: vals[i]["top4_z"] for i in range(6)},
        })

    if cutout_2288_pack is None:
        raise RuntimeError("Missing 2288.438 MHz cutout extraction in K4!")
    cutouts_2288, freqs_2288 = cutout_2288_pack

    # Check exact B1->C1->D1 multi-scan drift of 2288.438 MHz
    vals_2288 = in_band_spots["twin_2288_k-1"]
    off_idxs = [i for i in (1, 3, 5) if vals_2288[i]["top4_z"] >= 6.0]
    drift_2288_off = None
    if len(off_idxs) >= 2:
        ts_2 = np.array([(float(disc_scans[i]["mjd"]) - float(disc_scans[off_idxs[0]]["mjd"])) * 86400.0 for i in off_idxs])
        fs_2 = np.array([(vals_2288[i]["peak_freq_mhz"] - vals_2288[off_idxs[0]]["peak_freq_mhz"]) * 1e6 for i in off_idxs])
        if float(np.ptp(ts_2)) > 10.0:
            drift_2288_off = round(float(np.polyfit(ts_2, fs_2, 1)[0]), 5)

    # Note: K4 harmonic ladder triggers ONLY if >=2 rungs ALSO show coherent morphology (r_on >= 0.50 or drift within +-0.01)
    k4_triggered = bool(
        (len(r_twins) >= 1)
        or (len(drift_twins) >= K4_DRIFT_TWIN_MIN_COUNT)
        or (harmonic_5p126_hits >= K4_HARMONIC_MIN_RUNGS and len(r_twins) >= 1)
    )

    f_lo_cov = float(np.min(wb_freqs))
    f_hi_cov = float(np.max(wb_freqs))

    return {
        "k4_triggered": k4_triggered,
        "chunks_scanned": len(use_chunks),
        "bw_covered_mhz": round(abs(f_hi_cov - f_lo_cov), 3),
        "freq_range_mhz": [round(f_lo_cov, 3), round(f_hi_cov, 3)],
        "total_rfi_peaks_ge_7p5": int(n_rfi_peaks),
        "r_twin_lookalikes_count": len(r_twins),
        "strict_drift_twins_count": len(drift_twins),
        "harmonic_5p126_rungs_ge_8": int(harmonic_5p126_hits),
        "twin_2288_off_drift_hz_s": drift_2288_off,
        "twin_2288_per_scan_top4": {disc_scans[i]["role"]: vals_2288[i]["top4_z"] for i in range(6)},
        "twin_2288_per_scan_freq": {disc_scans[i]["role"]: vals_2288[i]["peak_freq_mhz"] for i in range(6)},
        "top_emitters": emitters_sorted[:60],
        "r_twins": r_twins,
        "drift_twins": drift_twins,
        "spot_targets": spot_summary,
        "arrays": {
            "wb_freqs_mhz": wb_freqs,
            "wb_on_t4": wb_on_t4,
            "wb_off_t4": wb_off_t4,
            "wb_both_t4": wb_both_t4,
            "cutouts_2288": cutouts_2288,
            "freqs_2288": freqs_2288,
        },
    }, (bytes_wb + bytes_spots)


# ---------------- PILLAR K5 PHYSICAL KINEMATICS & HORIZONS ----------------
def _query_horizons_one(item: tuple[str, str]) -> dict:
    name, cmd = item
    # MJD 57660.646528 = 2016-Sep-29 15:31:00 UTC; Green Bank WV ~ 280.1602 E, 38.43312 N, 0.807 km
    params = urllib.parse.urlencode({
        "format": "json",
        "COMMAND": f"'{cmd}'",
        "OBJ_DATA": "'NO'",
        "MAKE_EPHEM": "'YES'",
        "EPHEM_TYPE": "'OBSERVER'",
        "CENTER": "'coord@399'",
        "COORD_TYPE": "'GEODETIC'",
        "SITE_COORD": "'280.1602,38.43312,0.807'",
        "START_TIME": "'2016-09-29 15:25'",
        "STOP_TIME": "'2016-09-29 15:40'",
        "STEP_SIZE": "'15 m'",
        "QUANTITIES": "'1,20'",
    })
    url = f"https://ssd.jpl.nasa.gov/api/horizons.api?{params}"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "SETIsearch-N44/1.0"})
        with urllib.request.urlopen(req, timeout=12) as resp:
            payload = json.loads(resp.read().decode("utf-8", errors="ignore"))
        txt = str(payload.get("result", ""))
        m = False
        in_e = False
        for line in txt.splitlines():
            if "$$SOE" in line:
                in_e = True
                continue
            if "$$EOE" in line:
                break
            if in_e and line.strip():
                parts = line.split()
                if len(parts) >= 8:
                    idx0 = 2
                    while idx0 < len(parts) and not parts[idx0].lstrip("+-").isdigit():
                        idx0 += 1
                    if idx0 + 5 < len(parts):
                        ra_h = float(parts[idx0]) + float(parts[idx0 + 1]) / 60.0 + float(parts[idx0 + 2]) / 3600.0
                        dec_s_sign = -1.0 if parts[idx0 + 3].startswith("-") else 1.0
                        dec_deg = abs(float(parts[idx0 + 3])) + float(parts[idx0 + 4]) / 60.0 + float(parts[idx0 + 5]) / 3600.0
                        dec_deg *= dec_s_sign
                        ra_deg = ra_h * 15.0
                        r1, d1 = math.radians(136.68746), math.radians(-8.805819)
                        r2, d2 = math.radians(ra_deg), math.radians(dec_deg)
                        sep = math.degrees(math.acos(max(-1.0, min(1.0, math.sin(d1)*math.sin(d2) + math.cos(d1)*math.cos(d2)*math.cos(r1 - r2)))))
                        return {"name": name, "ok": True, "ra_deg": round(ra_deg, 3), "dec_deg": round(dec_deg, 3), "sep_deg": round(sep, 2)}
        return {"name": name, "ok": False, "error": "no SOE rows"}
    except Exception as exc:
        return {"name": name, "ok": False, "error": str(exc)}


def run_k5_physics(measured_drift_hz_s: float, peak_on_spec_z: float, dist_pc: float, ra_deg: float, dec_deg: float, dry_run: bool = False) -> dict:
    # Exact GBT Earth-rotation topocentric drift at MJD 57660.646528
    mjd_mid = 57660.646528
    jd = mjd_mid + 2400000.5
    t_ut1 = jd - 2451545.0
    gmst_deg = (280.46061837 + 360.98564736629 * t_ut1) % 360.0
    lon_e = 280.1602
    lat_deg = 38.43312
    lst_deg = (gmst_deg + lon_e) % 360.0
    ha_deg = ((lst_deg - ra_deg + 180.0) % 360.0) - 180.0
    omega_e = 7.292115e-5
    r_earth = 6378137.0
    c_m_s = 299792458.0
    f_hz = CAND_FREQ_MHZ * 1e6
    earth_rot_drift = -(f_hz / c_m_s) * (omega_e ** 2) * r_earth * math.cos(math.radians(lat_deg)) * math.cos(math.radians(dec_deg)) * math.cos(math.radians(ha_deg))
    # Approximate Earth orbital acceleration dot product around Sept 29 (ecliptic lon ~ 6.7 deg -> Sun direction ~ RA 186.2, Dec -2.7)
    r_au = 149597870700.0
    g_sun_au = (2.0 * math.pi / 365.25636 / 86400.0) ** 2 * r_au
    # Sun vector ~ RA 186.2 deg, Dec -2.7 deg -> Earth acceleration points TOWARD Sun (+r_sun)
    cos_sun = (
        math.sin(math.radians(dec_deg)) * math.sin(math.radians(-2.7))
        + math.cos(math.radians(dec_deg)) * math.cos(math.radians(-2.7)) * math.cos(math.radians(ra_deg - 186.2))
    )
    orb_drift = +(f_hz / c_m_s) * g_sun_au * cos_sun
    total_topo_drift = earth_rot_drift + orb_drift

    # Isotropic EIRP at 14.5086 pc assuming GBT S-band SEFD ~ 10 Jy, dnu = 2.794 Hz, T_int = 292 s
    sefd_jy = 10.0
    dnu_hz = 2.7939677
    t_int_s = 292.0578
    sigma_s_jy = sefd_jy / math.sqrt(2.0 * dnu_hz * t_int_s)  # 1 Jy = 1e-26 W m^-2 Hz^-1
    flux_w_m2 = peak_on_spec_z * sigma_s_jy * 1e-26 * dnu_hz
    dist_m = dist_pc * 3.085677581491367e16
    eirp_w = 4.0 * math.pi * (dist_m ** 2) * flux_w_m2
    eirp_dbw = 10.0 * math.log10(max(1.0, eirp_w))

    # 37 NASA DSN Category-B S-band channels spanning 2290.0 - 2300.0 MHz (~0.27027 MHz centers)
    dsn_centers = [2290.0 + (k + 0.5) * (10.0 / 37.0) for k in range(37)]
    dists_khz = [((CAND_FREQ_MHZ - fc) * 1e3, k + 1, fc) for k, fc in enumerate(dsn_centers)]
    best_df_khz, best_ch, best_fc = min(dists_khz, key=lambda x: abs(x[0]))

    sc_list = HORIZONS_SPACECRAFT[:4] if dry_run else HORIZONS_SPACECRAFT
    with ThreadPoolExecutor(max_workers=6) as ex:
        horizons_rows = list(ex.map(_query_horizons_one, sc_list))
    valid_h = [r for r in horizons_rows if r.get("ok")]
    min_sep = min((r["sep_deg"] for r in valid_h), default=None)
    closest_sc = min(valid_h, key=lambda r: r["sep_deg"]) if valid_h else None

    return {
        "k5_triggered": False,  # Non-excluding contextual physics unless exact sub-arcminute DSN probe verified
        "gbt_lst_deg": round(lst_deg, 2),
        "gbt_ha_deg": round(ha_deg, 2),
        "earth_rot_drift_hz_s": round(earth_rot_drift, 5),
        "earth_orbital_drift_hz_s": round(orb_drift, 5),
        "total_barycentric_correction_drift_hz_s": round(total_topo_drift, 5),
        "measured_drift_hz_s": round(measured_drift_hz_s, 5),
        "drift_ratio_topo_over_meas": round(abs(earth_rot_drift) / max(1e-5, abs(measured_drift_hz_s)), 2),
        "eirp_watts": float(f"{eirp_w:.4e}"),
        "eirp_gw": round(eirp_w / 1e9, 3),
        "eirp_dbw": round(eirp_dbw, 2),
        "nearest_dsn_channel": int(best_ch),
        "nearest_dsn_freq_mhz": round(best_fc, 6),
        "offset_from_dsn_ch_khz": round(best_df_khz, 2),
        "horizons_queried": len(horizons_rows),
        "horizons_succeeded": len(valid_h),
        "min_spacecraft_sep_deg": min_sep,
        "closest_spacecraft": closest_sc,
        "horizons_rows": horizons_rows,
    }


# ---------------- PILLAR K6 1000-TRIAL EMPIRICAL CALIBRATION ----------------
def run_k6_calibration(manifest: dict, hdrs: list[dict], n_t_ref: int, dry_run: bool = False) -> tuple[dict, int]:
    """1,000-trial calibration (250 single + 250 modulated-comb ON-only + 500 null) on quiet HIP44722 S-band tiles."""
    scans = manifest["discovery_fine_scans"]
    # Pick clean chunk near 2261 MHz (chunk ~193) away from DC edge and away from satellites
    hdr0 = hdrs[0]
    fch1 = float(hdr0["fch1_mhz"])
    foff = float(hdr0["foff_mhz"])
    tsamp = float(hdr0["tsamp_s"])
    target_quiet_mhz = 2261.20
    c0, c1, _ = window_bounds(hdr0, target_quiet_mhz, half_bins=4096)

    quiet_tiles = []
    bytes_k6 = 0
    with ThreadPoolExecutor(max_workers=6) as ex:
        tile_res = list(ex.map(lambda sc: stream_slice(sc["url"], c0, c1, block_sz=131072), scans))
    for arr, nb in tile_res:
        bytes_k6 += nb
        z_m, _, _ = normalize_scan_preserve_persistent(arr, c0, fine_mode=True)
        quiet_tiles.append(z_m[:n_t_ref, :4096])

    # Find quiet 512-bin sub-slice per scan with min RFI (max(top4) < 5.5 preferred)
    best_off = 0
    best_mx = 1e9
    for off in range(0, quiet_tiles[0].shape[1] - 600, 128):
        mx = 0.0
        for q in quiet_tiles:
            _, _, t4 = _zscore_tile(q[:, off : off + 600])
            mx = max(mx, float(np.max(t4)))
        if mx < best_mx:
            best_mx = mx
            best_off = off

    # Also grab 2 quiet control tiles (representing peers/cross-session) from quiet offsets
    ctrl_off = (best_off + 1200) % (quiet_tiles[0].shape[1] - 600)
    base_tiles = [q[:, best_off : best_off + 600].copy() for q in quiet_tiles]
    ctrl_tiles = [quiet_tiles[1][:, ctrl_off : ctrl_off + 600].copy(), quiet_tiles[3][:, ctrl_off : ctrl_off + 600].copy()]

    n_single = 20 if dry_run else 250
    n_comb = 20 if dry_run else 250
    n_null = 40 if dry_run else 500
    rng = np.random.default_rng(2026121044)

    n_t = n_t_ref
    w_len = 600
    center = w_len // 2
    df_hz_grid = (np.arange(w_len) - center) * abs(foff) * 1e6
    ann = (np.abs(df_hz_grid) >= K1_CORE_MASK_HZ) & (np.abs(df_hz_grid) <= K1_ANNULUS_MAX_HZ)
    mjds = [float(s["mjd"]) for s in scans]

    def _eval_gates(tiles: list[np.ndarray], ctrl: list[np.ndarray], sig_col0: float, drift_hz: float) -> tuple[bool, float]:
        # Recompute de-drifted t4 across all 6 tiles along drift_hz
        dd_t4 = []
        idx_base = np.arange(w_len, dtype=np.float64)
        df_ch = df_hz_grid / (foff * 1e6)
        on_t4_raw = []
        off_t4_raw = []
        for si in range(6):
            z_s, sp_s, t4_s = _zscore_tile(tiles[si])
            if si in (0, 2, 4):
                on_t4_raw.append(t4_s)
            else:
                off_t4_raw.append(t4_s)
            m_dd = np.zeros_like(z_s)
            for t in range(n_t):
                dt_t = (mjds[si] - mjds[0]) * 86400.0 + (t + 0.5) * tsamp
                loc_t = sig_col0 + (drift_hz * dt_t * 1e-6) / foff
                pos = loc_t + df_ch
                m_dd[t] = np.interp(pos, idx_base, z_s[t], left=0.0, right=0.0)
            dd_t4.append(np.mean(np.partition(m_dd, -4, axis=0)[-4:, :], axis=0) * 2.0)

        dd_arr = np.stack(dd_t4, axis=0)
        on_t4_max = np.max(dd_arr[[0, 2, 4]], axis=0)
        on_t4_2nd = np.sort(dd_arr[[0, 2, 4]], axis=0)[1]
        off_t4_max = np.max(dd_arr[[1, 3, 5]], axis=0)

        rec_peak = float(np.max(on_t4_2nd[np.abs(df_hz_grid) <= 45.0]))
        # K1 gate
        r_sb = zero_mean_pearson(np.mean(dd_arr[[0, 2, 4]][:, ann], axis=0), np.mean(dd_arr[[1, 3, 5]][:, ann], axis=0))
        on_sb_mx = float(np.max(on_t4_max[ann]))
        off_sb_mx = float(np.max(off_t4_max[ann]))
        k1_hit = (r_sb >= K1_COMB_CORR_MIN and on_sb_mx >= K1_ON_SB_MIN_T4 and off_sb_mx >= K1_COMB_OFF_MIN_T4)
        if not k1_hit:
            ann_i = np.where(ann)[0]
            for pi in ann_i:
                if float(on_t4_max[pi]) >= K1_ON_SB_MIN_T4:
                    lo, hi = max(0, pi - 5), min(w_len, pi + 6)
                    b, c_, d_ = float(np.max(dd_arr[1, lo:hi])), float(np.max(dd_arr[3, lo:hi])), float(np.max(dd_arr[5, lo:hi]))
                    if max(b, c_, d_) >= K1_OFF_SB_SINGLE_T4 or sum(1 for v in (b, c_, d_) if v >= K1_OFF_SB_MULTI_T4) >= 2:
                        k1_hit = True
                        break
        # K3/Peer ctrl gate
        c_hit = sum(1 for ct in ctrl if float(np.max(_zscore_tile(ct)[2][center - 200 : center + 200])) >= K3_TOP4_THRESH) >= 2
        return bool(k1_hit or c_hit), rec_peak

    def _inject_line(mat: np.ndarray, col0: float, drift_hz: float, dt0_s: float, amp_per_pix: float, sigma_bins: float) -> None:
        cols = np.arange(w_len, dtype=np.float64)[None, :]
        for t in range(n_t):
            dt_t = dt0_s + (t + 0.5) * tsamp
            c_t = col0 + (drift_hz * dt_t * 1e-6) / foff
            mat[t] += amp_per_pix * np.exp(-0.5 * ((cols[0] - c_t) / sigma_bins) ** 2)

    false_excl = 0
    recovered = 0
    single_excl = 0
    comb_excl = 0
    null_fp = 0

    for idx in range(n_single + n_comb):
        is_comb = idx >= n_single
        shs = rng.integers(0, w_len, size=6)
        tiles = [np.roll(base_tiles[i], int(shs[i]), axis=1).copy() for i in range(6)]
        ctrl = [np.roll(ctrl_tiles[j], int(shs[j]), axis=1).copy() for j in range(2)]
        sig_col = float(center + rng.uniform(-30.0, 30.0))
        dr = float(rng.uniform(-0.08, 0.08))
        # Target top4_2nd in [9.0, 20.0] -> per-pixel amplitude ~4.5 to 10.0 sigma
        amp = float(rng.uniform(4.5, 9.5))
        sb_off_hz = float(rng.uniform(45.0, 180.0))
        sb_amp = float(rng.uniform(3.2, 5.5))
        for si in (0, 2, 4):
            dt0 = (mjds[si] - mjds[0]) * 86400.0
            _inject_line(tiles[si], sig_col, dr, dt0, amp, 0.75)
            if is_comb:
                _inject_line(tiles[si], sig_col + sb_off_hz / (foff * 1e6), dr, dt0, sb_amp, 0.75)
                _inject_line(tiles[si], sig_col - sb_off_hz / (foff * 1e6), dr, dt0, sb_amp, 0.75)

        trig, rec_pk = _eval_gates(tiles, ctrl, sig_col, dr)
        if rec_pk >= 6.5:
            recovered += 1
        if trig:
            false_excl += 1
            if is_comb:
                comb_excl += 1
            else:
                single_excl += 1

    # Null trials using random circular column shifts of quiet background tiles
    for _ in range(n_null):
        shs = rng.integers(0, w_len, size=6)
        tiles = [np.roll(base_tiles[i], int(shs[i]), axis=1) for i in range(6)]
        ctrl = [np.roll(ctrl_tiles[j], int(shs[j]), axis=1) for j in range(2)]
        trig, _ = _eval_gates(tiles, ctrl, float(center), CAND_DRIFT_HZ_S)
        if trig:
            null_fp += 1

    n_sky = n_single + n_comb
    tot = n_sky + n_null
    false_excl_pct = round(100.0 * false_excl / n_sky, 2)
    null_fpr_pct = round(100.0 * null_fp / n_null, 2)
    rec_pct = round(100.0 * recovered / n_sky, 2)

    return {
        "total_trials": tot,
        "sky_single_trials": n_single,
        "sky_modulated_comb_trials": n_comb,
        "null_trials": n_null,
        "false_exclusions": int(false_excl),
        "single_false_exclusions": int(single_excl),
        "comb_false_exclusions": int(comb_excl),
        "null_false_triggers": int(null_fp),
        "signals_recovered_ge_6p5": int(recovered),
        "false_exclusion_rate_pct": false_excl_pct,
        "null_false_trigger_pct": null_fpr_pct,
        "signal_recovery_pct": rec_pct,
        "quiet_tile_freq_mhz": round(fch1 + foff * (c0 + best_off + w_len // 2), 4),
        "quiet_tile_baseline_max_t4": round(best_mx, 3),
        "passed": bool(false_excl_pct == 0.0 and null_fpr_pct == 0.0 and rec_pct >= 90.0),
    }, bytes_k6


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--output-prefix", default="")
    args = ap.parse_args()

    t0 = time.time()
    RES44.mkdir(parents=True, exist_ok=True)
    pref = args.output_prefix or ("dry_" if args.dry_run else "")
    manifest = json.loads(MANIFEST_PATH.read_text())

    disc_scans = manifest["discovery_fine_scans"]
    hdrs = [s["hdf5_header"] for s in disc_scans]
    fch1 = float(hdrs[0]["fch1_mhz"])
    foff = float(hdrs[0]["foff_mhz"])
    mjd_a1 = float(disc_scans[0]["mjd"])

    # 1. Stream +-68.67 kHz wide slice around 2293.5640373 MHz for all 6 discovery scans
    print(f"[n44] Streaming wide K1/K2 slices around {CAND_FREQ_MHZ} MHz...", flush=True)
    c0_w, c1_w, cand_idx = window_bounds(hdrs[0], CAND_FREQ_MHZ, half_bins=24576)
    disc_norm = []
    bytes_k1_disc = 0
    for sc in disc_scans:
        arr, nb = stream_slice(sc["url"], c0_w, c1_w, block_sz=524288)
        bytes_k1_disc += nb
        disc_norm.append(normalize_scan_preserve_persistent(arr, c0_w, fine_mode=True))
    n_t_ref = min(int(d[0].shape[0]) for d in disc_norm)
    cand_loc = cand_idx - c0_w

    # Candidate 48-pt ON time template
    segs = []
    on_pks = []
    for si in (0, 2, 4):
        lo_c, hi_c = max(0, cand_loc - 30), min(len(disc_norm[si][2]), cand_loc + 31)
        pk = lo_c + int(np.argmax(disc_norm[si][2][lo_c:hi_c]))
        on_pks.append(float(disc_norm[si][2][pk]))
        v = np.max(disc_norm[si][0][:n_t_ref, max(0, pk - 2) : min(len(disc_norm[si][2]), pk + 3)], axis=1)
        segs.append(v - float(np.mean(v)))
    cand_tvec_on = np.concatenate(segs, axis=0)
    peak_on_t4_2nd = sorted(on_pks)[1]
    peak_on_sp_2nd = sorted([float(np.max(disc_norm[si][1][max(0, cand_loc - 30) : cand_loc + 31])) for si in (0, 2, 4)])[1]

    # 2. Pillar K1
    print("[n44] Running Pillar K1: De-drifted +-1500 Hz sideband comb forensics...", flush=True)
    k1 = compute_k1_forensics(disc_norm, disc_scans, hdrs, c0_w)
    k1_arrays = k1.pop("arrays")

    # 3. Pillar K2
    print("[n44] Running Pillar K2: +-50 kHz drifting cluster & 12 closest session peers...", flush=True)
    k2, bytes_k2 = compute_k2_forensics(disc_norm, disc_scans, hdrs, c0_w, cand_tvec_on, manifest["session_all_peers_12"], dry_run=args.dry_run)
    k2_arrays = k2.pop("arrays")
    del disc_norm
    gc.collect()

    # 4. Pillar K3
    print("[n44] Running Pillar K3: 48 cross-session GBT S-band scans across >=24 sessions...", flush=True)
    k3, bytes_k3 = run_k3_cross_session(manifest["cross_session_sband_scans"], mjd_a1, dry_run=args.dry_run)

    # 5. Pillar K4
    print("[n44] Running Pillar K4: Full 2200-2300 MHz ITU S-band + 2288.438 MHz 2D & +-5.126 MHz comb...", flush=True)
    k4, bytes_k4 = run_k4_fullband_and_spots(manifest, cand_tvec_on, n_t_ref, dry_run=args.dry_run)
    k4_arrays = k4.pop("arrays")

    # 6. Pillar K5
    print("[n44] Running Pillar K5: Physical kinematics, 37 DSN channels & 2016 Horizons ephemerides...", flush=True)
    k5 = run_k5_physics(float(k1["measured_48pt_drift_hz_s"]), peak_on_sp_2nd, float(manifest["dist_pc"]), float(manifest["ra_deg"]), float(manifest["dec_deg"]), dry_run=args.dry_run)

    # 7. Pillar K6
    print("[n44] Running Pillar K6: Empirical injection calibration on quiet HIP44722 S-band tiles...", flush=True)
    k6, bytes_k6 = run_k6_calibration(manifest, hdrs, n_t_ref, dry_run=args.dry_run)

    triggered_pillars = []
    if k1["k1_triggered"]:
        triggered_pillars.append("K1")
    if k2["k2_triggered"]:
        triggered_pillars.append("K2")
    if k3["k3_triggered"]:
        triggered_pillars.append("K3")
    if k4["k4_triggered"]:
        triggered_pillars.append("K4")
    if k5["k5_triggered"]:
        triggered_pillars.append("K5")

    verdict = "PROVEN_RFI" if triggered_pillars else "UNRESOLVED_ETI_CANDIDATE"
    total_bytes = bytes_k1_disc + bytes_k2 + bytes_k3 + bytes_k4 + bytes_k6
    elapsed_s = round(time.time() - t0, 2)

    # Save tabular outputs
    if k2["cluster_peaks"]:
        with (RES44 / f"{pref}N44_K2_CLUSTER_PEAKS.csv").open("w", newline="") as cf:
            w = csv.DictWriter(cf, fieldnames=[k for k in k2["cluster_peaks"][0].keys() if k != "per_scan_t4"])
            w.writeheader()
            for r in k2["cluster_peaks"]:
                w.writerow({k: v for k, v in r.items() if k != "per_scan_t4"})

    if k3["rows"]:
        with (RES44 / f"{pref}N44_CROSS_SESSION_SWEEP.csv").open("w", newline="") as cf:
            cols = ["ok", "session", "filename", "source_name", "mjd", "ang_sep_deg", "t4_2293_564", "sp_2293_564", "df_2293_564_khz", "t4_2293_5514", "t4_2288_438"]
            w = csv.DictWriter(cf, fieldnames=cols)
            w.writeheader()
            for r in k3["rows"]:
                s0 = r.get("spots", {}).get(f"{CAND_FREQ_MHZ:.4f}", {})
                s1 = r.get("spots", {}).get(f"{CLUSTER_2293_5514_MHZ:.4f}", {})
                s2 = r.get("spots", {}).get(f"{TWIN_2288_MHZ:.4f}", {})
                w.writerow({
                    "ok": r.get("ok"),
                    "session": r.get("session"),
                    "filename": r.get("filename"),
                    "source_name": r.get("source_name"),
                    "mjd": r.get("mjd"),
                    "ang_sep_deg": r.get("ang_sep_deg"),
                    "t4_2293_564": s0.get("max_top4_z", 0.0),
                    "sp_2293_564": s0.get("max_spec_z", 0.0),
                    "df_2293_564_khz": s0.get("best_df_khz", 0.0),
                    "t4_2293_5514": s1.get("max_top4_z", 0.0),
                    "t4_2288_438": s2.get("max_top4_z", 0.0),
                })

    if k4["top_emitters"]:
        with (RES44 / f"{pref}N44_K4_100MHZ_LOOKALIKES.csv").open("w", newline="") as cf:
            w = csv.DictWriter(cf, fieldnames=list(k4["top_emitters"][0].keys()))
            w.writeheader()
            w.writerows(k4["top_emitters"])

    if not args.dry_run:
        np.savez_compressed(
            RES44 / "n44_forensic_arrays.npz",
            k1_df_hz=k1_arrays["df_hz"],
            k1_dd_t4=k1_arrays["dd_t4"],
            k1_fx_t4=k1_arrays["fx_t4"],
            k1_dd_matrices=k1_arrays["dd_matrices"],
            k2_df_khz=k2_arrays["df_khz"],
            k2_on_t4=k2_arrays["on_t4_2nd"],
            k2_off_t4=k2_arrays["off_t4_max"],
            k4_wb_freqs_mhz=k4_arrays["wb_freqs_mhz"],
            k4_wb_on_t4=k4_arrays["wb_on_t4"],
            k4_wb_off_t4=k4_arrays["wb_off_t4"],
            k4_wb_both_t4=k4_arrays["wb_both_t4"],
            k4_cutouts_2288=k4_arrays["cutouts_2288"],
            k4_freqs_2288=k4_arrays["freqs_2288"],
        )

    summary = {
        "campaign": manifest["campaign"],
        "mode": "DRY_RUN" if args.dry_run else "PRODUCTION",
        "completed_utc": datetime.now(timezone.utc).isoformat(),
        "elapsed_s": elapsed_s,
        "zero_forced_negatives": True,
        "star": STAR,
        "cand_freq_mhz": CAND_FREQ_MHZ,
        "peak_on_top4_2nd": round(float(peak_on_t4_2nd), 3),
        "peak_on_spec_2nd": round(float(peak_on_sp_2nd), 3),
        "verdict": verdict,
        "triggered_pillars": triggered_pillars,
        "total_bytes_streamed": int(total_bytes),
        "k1_sideband_comb": k1,
        "k2_cluster_and_peers": k2,
        "k3_cross_session_sweep": k3,
        "k4_fullband_and_2288": k4,
        "k5_kinematics_dsn_horizons": k5,
        "k6_calibration": k6,
    }
    sum_path = RES44 / f"{pref}N44_FORENSIC_SUMMARY.json"
    sum_path.write_text(json.dumps(summary, indent=2) + "\n")
    if args.dry_run:
        (RES44 / f"{pref}N44_DRYRUN_SUMMARY.json").write_text(json.dumps(summary, indent=2) + "\n")

    print(f"[n44] DONE in {elapsed_s}s | verdict={verdict} | triggered={triggered_pillars} | K6 passed={k6['passed']} | bytes={total_bytes/1e6:.1f} MB", flush=True)


if __name__ == "__main__":
    main()
