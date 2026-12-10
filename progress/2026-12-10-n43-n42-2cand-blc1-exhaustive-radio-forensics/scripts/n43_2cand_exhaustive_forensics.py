#!/usr/bin/env python3
"""Spor N43: Exhaustive Six-Pillar BLC1/N41-Grade Radio Forensics of the 2 Unresolved
Spor N42 GBT L-Band Stars (3 Triggers):
  - HIP43726_A (1417.9659686 MHz, block 61, Tier-1 Gaia DR4 exoplanet candidate + NSS)
  - HIP43726_B (1417.9661473 MHz, block 61, Tier-1 Gaia DR4 exoplanet candidate + NSS)
  - HIP108156  (1420.0051108 MHz, block 51, HI 21 cm band, raw OFF = 9.652 sigma)

Runs 100% strictly in RAM (zero .h5/.hdf5/.npy/.tmp written to disk), with
prospectively locked thresholds and zero_forced_negatives: true.
"""
from __future__ import annotations

import argparse
import bisect
import csv
import gc
import http.client
import io
import json
import math
import os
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

WS43 = ROOT / "analysis_workspace/work_n43_20261210_n42_2cand_blc1_exhaustive_radio_forensics"
MANIFEST_PATH = ROOT / "inputs_n43_20261210/n43_2cand_exhaustive_manifest.json"
RES = WS43 / "results"

CHUNK_SIZE = 1048576
COARSE_CENTER_BIN = 524288
EDGE_MASK = 64
DC_MASK_HALF = 16

# Prospectively locked Six-Pillar P1-P5 exclusion thresholds (matching N41/N40)
P1_PEER_SPEC_THRESH = 8.0
P1_PEER_TOP4_THRESH = 9.0
P1_PEER_PIX_THRESH = 9.5
P1_MATCH_HALF_KHZ = 0.5
P1_DRIFT_EXTRAP_MAX_HOURS = 3.0

P2_SUBMS_BURST_THRESH = 8.5
P2_SUBMS_FFT_PAIR_THRESH = 9.0
P2_SUBMS_FFT_TOL_HZ = 0.05

P3_LOOKALIKE_SCORE_THRESH = 8.0
P3_LOOKALIKE_PEARSON_MIN = 0.70
P3_MIN_INDEP_LOOKALIKES = 2
P3_EXCLUSION_RADIUS_KHZ = 100.0
P3_NMS_SEP_BINS = 2048

P4_OFF_TOP4_THRESH = 8.5
P4_NCC_THRESH = 0.78
P4_OFF_DRIFT_TOP4_THRESH = 9.0
P4_OFF_DRIFT_SPEC_THRESH = 8.0

P5_MIDRES_BROADBAND_THRESH = 9.0
P5_MIDRES_PEARSON_MIN = 0.70
P5_MAX_SEP_DEG = 15.0
P5_DRIFT_TOL_HZ_S = 0.005

# Active 2016 JPL Horizons spacecraft IDs verified in N41
SPACECRAFT_LIST = [
    ("SOHO", "-21", False),
    ("STEREO-A", "-234", False),
    ("DSCOVR", "-78", False),
    ("Wind", "-8", False),
    ("ACE", "-92", False),
    ("LRO", "-85", False),
    ("Kepler", "-227", False),
    ("Spitzer", "-79", False),
    ("Juno", "-61", False),
    ("Dawn", "-203", False),
    ("OSIRIS-REx", "-64", False),
    ("MRO", "-74", False),
    ("MAVEN", "-202", False),
    ("MarsOdyssey", "-53", False),
    ("NewHorizons", "-98", False),
    ("Voyager1", "-31", False),
    ("Voyager2", "-32", False),
    ("Cassini", "-82", False),
    ("Gaia", "-139479", False),
    ("Chandra", "-151", False),
    ("Hubble", "-48", False),
    ("Swift", "-208", False),
    ("Fermi", "-207", False),
    ("ISS", "-125544", True),
    ("NuSTAR", "-168", False),
    ("XMM-Newton", "-125989", False),
    ("INTEGRAL", "-198", False),
    ("Rosetta", "-226", False),
    ("Akatsuki", "-5", False),
    ("Hayabusa2", "-37", False),
    ("TraceGasOrbiter", "-143", False),
    ("MMS1", "-95", False),
    ("MMS2", "-96", False),
    ("MMS3", "-97", False),
    ("THEMIS-B", "-192", False),
    ("THEMIS-C", "-193", False),
    ("Geotail", "-142", False),
    ("Cluster-1", "-183", False),
]


class KeepAliveRangeFile(io.RawIOBase):
    def __init__(self, url: str, block_sz: int = 262144) -> None:
        p = urllib.parse.urlparse(url)
        self.scheme = p.scheme or "https"
        self.host = p.netloc
        self.path = p.path + ("?" + p.query if p.query else "")
        self.conn = None
        for att in range(1, 5):
            try:
                self.conn = self._make_conn()
                self.conn.request("HEAD", self.path, headers={"User-Agent": "SETIsearch-N43/1.0"})
                r = self.conn.getresponse()
                r.read()
                if r.status != 200:
                    raise IOError(f"HEAD HTTP {r.status} on {url}")
                self.size = int(r.getheader("Content-Length") or 0)
                break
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
        return (
            http.client.HTTPConnection(self.host, timeout=45)
            if self.scheme == "http"
            else http.client.HTTPSConnection(self.host, timeout=45)
        )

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
                    headers={"Range": f"bytes={lo}-{hi}", "User-Agent": "SETIsearch-N43/1.0"},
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

    def prefetch_exact_ranges(self, ranges: list[tuple[int, int]], workers: int = 8) -> None:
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
                        headers={"Range": f"bytes={lo}-{hi}", "User-Agent": "SETIsearch-N43/1.0"},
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


def stream_slice(url: str, c0: int, c1: int, block_sz: int = 524288) -> tuple[np.ndarray, int]:
    last_err = None
    for att in range(1, 6):
        rf = None
        try:
            rf = KeepAliveRangeFile(url, block_sz=block_sz)
            with h5py.File(rf, "r") as f:
                d = f["data"]
                chunks = d.chunks
                if chunks and len(chunks) == 3 and int(chunks[0]) == 1 and int(d.shape[0]) <= 64:
                    ch_f = int(chunks[2])
                    cs_list = list(range((c0 // ch_f) * ch_f, c1, ch_f))
                    ranges = []
                    for t in range(int(d.shape[0])):
                        for cs in cs_list:
                            ci = d.id.get_chunk_info_by_coord((t, 0, cs))
                            if int(ci.size) > 0:
                                ranges.append((int(ci.byte_offset), int(ci.byte_offset) + int(ci.size) - 1))
                    if ranges:
                        rf.prefetch_exact_ranges(ranges, workers=6)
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


def stream_slice_subms(url: str, c0: int, c1: int, workers: int = 8) -> tuple[np.ndarray, int]:
    """Stream a sub-ms .8.0001.h5 channel window using HDF5 chunk-index Range prefetch in RAM."""
    for att in range(1, 5):
        rf = None
        try:
            rf = KeepAliveRangeFile(url, block_sz=524288)
            with h5py.File(rf, "r") as f:
                d = f["data"]
                chunks = d.chunks or (2048, 1, 512)
                c_f = int(chunks[2])
                nc = d.id.get_num_chunks()
                ranges = []
                for idx in range(nc):
                    ci = d.id.get_chunk_info(idx)
                    ch_f = int(ci.chunk_offset[2])
                    if ch_f + c_f > c0 and ch_f < c1:
                        ranges.append((int(ci.byte_offset), int(ci.byte_offset) + int(ci.size) - 1))
                if ranges:
                    rf.prefetch_exact_ranges(ranges, workers=workers)
                arr = np.asarray(d[:, 0, c0:c1], dtype=np.float32)
            return arr, int(rf.bytes_read)
        except Exception:
            time.sleep(0.5 * att)
        finally:
            if rf is not None:
                try:
                    rf.close()
                except Exception:
                    pass
    return stream_slice(url, c0, c1, block_sz=524288)


def zero_mean_pearson(a: np.ndarray, b: np.ndarray) -> float:
    x = a.astype(np.float64, copy=False) - float(np.mean(a))
    y = b.astype(np.float64, copy=False) - float(np.mean(b))
    dn = float(np.linalg.norm(x) * np.linalg.norm(y))
    return 0.0 if dn <= 1e-12 else float(np.dot(x, y) / dn)


def normalize_scan_preserve_persistent(
    arr: np.ndarray, c0: int, *, fine_mode: bool = True
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Median/MAD robust normalization across clean bins per time step, preserving
    persistent/drifting narrowband features while masking DC/coarse-channel edges."""
    x = arr.astype(np.float32, copy=True)
    x = np.where(np.isfinite(x) & (x > 0), x, np.nan)
    n_t, n_f = x.shape

    if fine_mode:
        g_idx = c0 + np.arange(n_f, dtype=np.int64)
        in_chunk = g_idx % CHUNK_SIZE
        bad = (
            (in_chunk < EDGE_MASK)
            | (in_chunk >= CHUNK_SIZE - EDGE_MASK)
            | (np.abs(in_chunk - COARSE_CENTER_BIN) <= DC_MASK_HALF)
        )
        if np.any(bad):
            med_fill = np.nanmedian(x[:, ~bad], axis=1, keepdims=True)
            med_fill = np.where(np.isfinite(med_fill), med_fill, 1.0)
            x[:, bad] = med_fill

    # Fill remaining NaNs with row median before statistics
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
    if fine_mode:
        z[:, bad] = 0.0

    spec_z = np.mean(z, axis=0) * math.sqrt(float(n_t))
    k_top = min(4, n_t)
    top4_z = np.mean(np.partition(z, -k_top, axis=0)[-k_top:, :], axis=0) * math.sqrt(float(k_top))
    return z.astype(np.float32), spec_z.astype(np.float32), top4_z.astype(np.float32)


def window_bounds(hdr: dict, f_mhz: float, half_bins: int = 16384) -> tuple[int, int, int]:
    fch1 = float(hdr["fch1_mhz"])
    foff = float(hdr["foff_mhz"])
    n_ch = int(hdr["shape"][2])
    cand_idx = int(round((f_mhz - fch1) / foff))
    c0 = max(0, ((cand_idx - half_bins) // 256) * 256)
    c1 = min(n_ch, ((cand_idx + half_bins + 255) // 256) * 256)
    return c0, c1, cand_idx


def _zscore_tile(tile: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    n_t = tile.shape[0]
    med = np.median(tile, axis=1, keepdims=True)
    mad = np.maximum(1e-4, 1.4826 * np.median(np.abs(tile - med), axis=1, keepdims=True))
    z = ((tile - med) / mad).astype(np.float32)
    spec = (np.mean(z, axis=0) * math.sqrt(float(n_t))).astype(np.float32)
    top4 = (np.mean(np.partition(z, -4, axis=0)[-4:, :], axis=0) * 2.0).astype(np.float32)
    return z, spec, top4


def estimate_cand_kinematics(disc_slices: list[tuple[np.ndarray, np.ndarray, np.ndarray]], hdrs: list[dict], scans: list[dict], f_cand: float, c0: int) -> dict:
    """Measure peak channel, frequency, and linear drift rate across ON scans (A1, A2, A3)."""
    fch1 = float(hdrs[0]["fch1_mhz"])
    foff = float(hdrs[0]["foff_mhz"])
    cand_loc = int(round((f_cand - fch1) / foff)) - c0
    on_pts = []
    for si in (0, 2, 4):
        _, sp_s, t4_s = disc_slices[si]
        lo, hi = max(0, cand_loc - 60), min(len(t4_s), cand_loc + 61)
        pk = lo + int(np.argmax(t4_s[lo:hi]))
        f_pk = fch1 + foff * (c0 + pk)
        on_pts.append({
            "role": scans[si]["role"],
            "mjd": float(scans[si]["mjd"]),
            "freq_mhz": round(f_pk, 7),
            "top4_z": round(float(t4_s[pk]), 3),
            "spec_z": round(float(sp_s[pk]), 3),
        })
    ts = np.array([(p["mjd"] - on_pts[0]["mjd"]) * 86400.0 for p in on_pts], dtype=np.float64)
    fs = np.array([(p["freq_mhz"] - f_cand) * 1e6 for p in on_pts], dtype=np.float64)
    if float(np.ptp(ts)) > 10.0:
        slope, intercept = np.polyfit(ts, fs, 1)
    else:
        slope, intercept = 0.0, float(np.mean(fs))
    return {
        "measured_drift_hz_s": round(float(slope), 5),
        "intercept_hz": round(float(intercept), 2),
        "on_peaks": on_pts,
    }


# ---------------- P1 FULL-SESSION + CONTEMP PEER WORKER ----------------
def _p1_peer_worker(task: tuple[dict, list[dict], float, float]) -> dict:
    """Stream one peer around center frequency once and evaluate all targets sharing this star."""
    peer, target_specs, mjd_a1, f_center = task
    hdr = peer["hdf5_header"]
    try:
        c0, c1, _ = window_bounds(hdr, f_center, half_bins=4096)
        arr, nb = stream_slice(peer["url"], c0, c1, block_sz=262144)
        z_mat, spec_z, top4_z = normalize_scan_preserve_persistent(arr, c0, fine_mode=True)

        fch1 = float(hdr["fch1_mhz"])
        foff = float(hdr["foff_mhz"])
        abs_foff = abs(foff)
        dt_h = (float(peer["mjd"]) - mjd_a1) * 24.0

        per_target = {}
        for ts in target_specs:
            tid = ts["trigger_id"]
            f_cand = float(ts["freq_mhz"])
            cand_drift = float(ts["drift_hz_s"])
            f_extrap = f_cand + (cand_drift * dt_h * 3600.0) * 1e-6 if abs(dt_h) <= P1_DRIFT_EXTRAP_MAX_HOURS else f_cand
            half_match_bins = max(32, int(round((P1_MATCH_HALF_KHZ * 1e-3) / abs_foff)))
            half_wide_bins = max(128, int(round((5.0 * 1e-3) / abs_foff)))

            centers = []
            for fc_u in (f_cand, f_extrap):
                loc = int(round((fc_u - fch1) / foff)) - c0
                if 0 <= loc < len(spec_z):
                    centers.append(loc)

            max_sp, max_t4, max_px, best_df_khz = 0.0, 0.0, 0.0, 0.0
            for loc in centers:
                lo, hi = max(0, loc - half_match_bins), min(len(spec_z), loc + half_match_bins + 1)
                if hi > lo:
                    idx_t4 = lo + int(np.argmax(top4_z[lo:hi]))
                    sp_v = float(np.max(spec_z[lo:hi]))
                    t4_v = float(top4_z[idx_t4])
                    px_v = float(np.max(z_mat[:, lo:hi]))
                    if t4_v > max_t4 or sp_v > max_sp:
                        best_df_khz = (fch1 + foff * (c0 + idx_t4) - f_cand) * 1e3
                    max_sp = max(max_sp, sp_v)
                    max_t4 = max(max_t4, t4_v)
                    max_px = max(max_px, px_v)

            loc0 = int(round((f_cand - fch1) / foff)) - c0
            wlo, whi = max(0, loc0 - half_wide_bins), min(len(spec_z), loc0 + half_wide_bins + 1)
            wide_t4 = float(np.max(top4_z[wlo:whi])) if whi > wlo else 0.0
            wide_sp = float(np.max(spec_z[wlo:whi])) if whi > wlo else 0.0

            excl = (
                (max_sp >= P1_PEER_SPEC_THRESH)
                or (max_t4 >= P1_PEER_TOP4_THRESH)
                or (max_px >= P1_PEER_PIX_THRESH)
            )
            per_target[tid] = {
                "filename": peer["filename"],
                "seq_num": peer["seq_num"],
                "source_name": peer["source_name"],
                "relation": peer["relation"],
                "dt_hours_from_a1": round(dt_h, 4),
                "max_spec_z": round(max_sp, 3),
                "max_top4_z": round(max_t4, 3),
                "max_pix_z": round(max_px, 3),
                "best_df_khz": round(best_df_khz, 4),
                "wide_5khz_top4_z": round(wide_t4, 3),
                "wide_5khz_spec_z": round(wide_sp, 3),
                "exceeds_p1_gate": bool(excl),
                "bytes_streamed": int(nb),
            }
        return {"ok": True, "bytes_streamed": int(nb), "per_target": per_target}
    except Exception as exc:
        per_target = {
            ts["trigger_id"]: {
                "filename": peer["filename"],
                "seq_num": peer["seq_num"],
                "source_name": peer["source_name"],
                "relation": peer["relation"],
                "dt_hours_from_a1": peer.get("dt_hours_from_a1", 0.0),
                "max_spec_z": 0.0,
                "max_top4_z": 0.0,
                "max_pix_z": 0.0,
                "best_df_khz": 0.0,
                "wide_5khz_top4_z": 0.0,
                "wide_5khz_spec_z": 0.0,
                "exceeds_p1_gate": False,
                "bytes_streamed": 0,
                "error": str(exc),
            }
            for ts in target_specs
        }
        return {"ok": False, "bytes_streamed": 0, "per_target": per_target, "error": str(exc)}


# ---------------- P2 SUB-MS WORKER ----------------
def _p2_subms_worker(scan: dict) -> dict:
    hdr = scan["hdf5_header"]
    ch_cand = int(scan["ch_cand"])
    n_t = int(hdr["shape"][0])
    n_ch = int(hdr["shape"][2])
    tsamp = float(hdr["tsamp_s"])
    c0 = max(0, ch_cand - 16)
    c1 = min(n_ch, ch_cand + 16)
    cand_rel = ch_cand - c0

    arr, n_bytes = stream_slice_subms(scan["url"], c0, c1, workers=8)
    arr = np.where(np.isfinite(arr) & (arr > 0), arr, 1.0).astype(np.float32)

    blk_sz = 4096
    n_blk = n_t // blk_sz
    n_use = n_blk * blk_sz
    blks = arr[:n_use].reshape(n_blk, blk_sz, c1 - c0)
    mu_b = np.mean(blks, axis=1, keepdims=True)
    sd_b = np.maximum(0.05, np.std(blks, axis=1, keepdims=True))
    z_mat = ((blks - mu_b) / sd_b).reshape(n_use, c1 - c0).astype(np.float32)
    del arr, blks

    ref_cols = [j for j in range(c1 - c0) if abs(j - cand_rel) >= 2]
    ref_mean = np.mean(z_mat[:, ref_cols], axis=1)
    z_diff = (z_mat[:, cand_rel] - ref_mean).astype(np.float32)
    z_sub = ((z_diff - float(np.mean(z_diff))) / max(0.05, float(np.std(z_diff)))).astype(np.float32)
    z_raw = z_mat[:, cand_rel].copy()
    del z_mat, z_diff

    cs = np.empty(n_use + 1, dtype=np.float64)
    cs[0] = 0.0
    np.cumsum(z_sub, out=cs[1:])
    burst_stats = {}
    burst_max_all = 0.0
    for w in (1, 4, 16, 64, 256):
        bx = (cs[w:] - cs[:-w]) / math.sqrt(float(w))
        bm = float(np.mean(bx))
        bs = max(0.5, float(np.std(bx)))
        bz = (bx - bm) / bs
        pk = float(np.max(bz))
        pk_idx = int(np.argmax(bz))
        burst_stats[f"w{w}_max_z"] = round(pk, 3)
        burst_stats[f"w{w}_peak_s"] = round(pk_idx * tsamp, 3)
        if w >= 16 and pk > burst_max_all:
            burst_max_all = pk

    # Welch PSD across 0.1..89.4 Hz and high-freq 50..500 Hz
    n_seg = 65536
    m_segs = n_use // n_seg
    win = np.hanning(n_seg).astype(np.float32)
    win /= float(np.sqrt(np.mean(win**2)))
    segs = z_sub[: m_segs * n_seg].reshape(m_segs, n_seg) * win[None, :]
    psd = np.mean(np.abs(np.fft.rfft(segs, axis=1)) ** 2, axis=0)
    freqs = np.fft.rfftfreq(n_seg, d=tsamp)

    low_m = (freqs >= 0.1) & (freqs <= 89.4)
    low_p = psd[low_m]
    low_f = freqs[low_m]
    lm_med = float(np.median(low_p))
    lm_mad = max(1e-9, 1.4826 * float(np.median(np.abs(low_p - lm_med))))
    low_z = (low_p - lm_med) / lm_mad
    l_idx = int(np.argmax(low_z))

    hi_m = (freqs >= 50.0) & (freqs <= 500.0)
    hi_p = psd[hi_m]
    hi_f = freqs[hi_m]
    hm_med = float(np.median(hi_p))
    hm_mad = max(1e-9, 1.4826 * float(np.median(np.abs(hi_p - hm_med))))
    hi_z = (hi_p - hm_med) / hm_mad
    h_idx = int(np.argmax(hi_z))

    segs_r = z_raw[: m_segs * n_seg].reshape(m_segs, n_seg) * win[None, :]
    psd_r = np.mean(np.abs(np.fft.rfft(segs_r, axis=1)) ** 2, axis=0)
    rm_med = float(np.median(psd_r[low_m]))
    rm_mad = max(1e-9, 1.4826 * float(np.median(np.abs(psd_r[low_m] - rm_med))))
    raw_low_max_z = float(np.max((psd_r[low_m] - rm_med) / rm_mad))

    k_ds = max(1, n_use // 1024)
    env_1024 = np.mean(z_sub[: k_ds * 1024].reshape(1024, k_ds), axis=1).astype(np.float32)

    out_m = (freqs >= 0.08) & (freqs <= 400.0)
    wf = freqs[out_m][::4].astype(np.float32)
    wp = psd[out_m][::4]
    wm = float(np.median(wp))
    wmad = max(1e-9, 1.4826 * float(np.median(np.abs(wp - wm))))
    wz = ((wp - wm) / wmad).astype(np.float32)

    summary = {
        "role": scan["role"],
        "on_off": scan["on_off"],
        "mjd": round(float(scan["mjd"]), 6),
        "n_t_samples": n_use,
        "tsamp_us": round(tsamp * 1e6, 2),
        "zero_dm_burst_max_z": round(burst_max_all, 3),
        **burst_stats,
        "fft_low_max_z": round(float(low_z[l_idx]), 3),
        "fft_low_peak_hz": round(float(low_f[l_idx]), 4),
        "fft_raw_low_max_z": round(raw_low_max_z, 3),
        "fft_hi_max_z": round(float(hi_z[h_idx]), 3),
        "fft_hi_peak_hz": round(float(hi_f[h_idx]), 4),
        "bytes_streamed": int(n_bytes),
    }
    return {"summary": summary, "env_1024": env_1024, "welch_freqs": wf, "welch_z": wz}


# ---------------- P3 WIDEBAND 8-CHUNK & HARMONIC SPOT WORKERS ----------------
def _p3_chunk_worker(task: tuple[list[int], dict, list[dict], int]) -> dict:
    """Stream 1M-bin coarse chunks for discovery A1..D1 once per chunk group and evaluate all triggers."""
    chunk_indices, cand_ref, target_specs, n_t_ref = task
    scans = cand_ref["discovery_fine_scans"]
    hdr0 = scans[0]["hdf5_header"]
    fch1 = float(hdr0["fch1_mhz"])
    foff = float(hdr0["foff_mhz"])
    wb_c0 = int(cand_ref["wb_8chunks"]["wb_c0"])
    bin_per_step = 4096

    bytes_tot = 0
    per_target_qual = {ts["trigger_id"]: [] for ts in target_specs}
    per_target_rfi = {ts["trigger_id"]: 0 for ts in target_specs}
    chunk_rows = []

    handles: dict[str, tuple[KeepAliveRangeFile, object]] = {}
    prev_bytes: dict[str, int] = {}

    def _read_cached_chunk(url: str, g0: int, g1: int) -> tuple[np.ndarray, int]:
        for att in range(1, 5):
            try:
                if url not in handles:
                    rf = KeepAliveRangeFile(url, block_sz=524288)
                    f = h5py.File(rf, "r")
                    handles[url] = (rf, f)
                    prev_bytes[url] = 0
                rf, f = handles[url]
                d = f["data"]
                chunks = d.chunks
                if chunks and len(chunks) == 3 and int(chunks[0]) == 1 and int(d.shape[0]) <= 64:
                    ch_f = int(chunks[2])
                    cs_list = list(range((g0 // ch_f) * ch_f, g1, ch_f))
                    ranges = []
                    for t in range(int(d.shape[0])):
                        for cs in cs_list:
                            ci_inf = d.id.get_chunk_info_by_coord((t, 0, cs))
                            if int(ci_inf.size) > 0:
                                ranges.append((int(ci_inf.byte_offset), int(ci_inf.byte_offset) + int(ci_inf.size) - 1))
                    if ranges:
                        rf.prefetch_exact_ranges(ranges, workers=4)
                arr = np.asarray(d[:, 0, g0:g1], dtype=np.float32)
                delta_b = int(rf.bytes_read) - prev_bytes[url]
                prev_bytes[url] = int(rf.bytes_read)
                return arr, delta_b
            except Exception:
                old = handles.pop(url, None)
                if old is not None:
                    try:
                        old[1].close()
                    except Exception:
                        pass
                    try:
                        old[0].close()
                    except Exception:
                        pass
                prev_bytes.pop(url, None)
                time.sleep(0.4 * att)
        return stream_slice(url, g0, g1, block_sz=524288)

    try:
        for ci in chunk_indices:
            g0 = wb_c0 + ci * CHUNK_SIZE
            g1 = g0 + CHUNK_SIZE
            t4_scans = []
            sp_scans = []
            z_scans = []
            for s in scans:
                arr, nb = _read_cached_chunk(s["url"], g0, g1)
                bytes_tot += nb
                z, sp, t4 = normalize_scan_preserve_persistent(arr, g0, fine_mode=True)
                z_scans.append(z[:n_t_ref])
                sp_scans.append(sp)
                t4_scans.append(t4)
                del arr

            on_t4 = np.stack([t4_scans[0], t4_scans[2], t4_scans[4]], axis=0)
            off_t4 = np.stack([t4_scans[1], t4_scans[3], t4_scans[5]], axis=0)
            on_t4_2nd = np.sort(on_t4, axis=0)[1]
            off_t4_max = np.max(off_t4, axis=0)
            on_sp_2nd = np.sort(np.stack([sp_scans[0], sp_scans[2], sp_scans[4]], axis=0), axis=0)[1]
            off_sp_max = np.max(np.stack([sp_scans[1], sp_scans[3], sp_scans[5]], axis=0), axis=0)

            m_ov = (CHUNK_SIZE // bin_per_step) * bin_per_step
            f_ov = (fch1 + foff * (g0 + np.arange(0, m_ov, bin_per_step) + bin_per_step // 2)).astype(np.float32)
            on_ov = np.max(on_t4_2nd[:m_ov].reshape(-1, bin_per_step), axis=1).astype(np.float32)
            off_ov = np.max(off_t4_max[:m_ov].reshape(-1, bin_per_step), axis=1).astype(np.float32)
            both_ov = np.maximum(on_ov, off_ov).astype(np.float32)
            chunk_rows.append((ci, f_ov, on_ov, off_ov, both_ov))

            comb = np.maximum(on_t4_2nd, off_t4_max)
            pks_raw = np.where(comb >= P3_LOOKALIKE_SCORE_THRESH)[0]
            kept = []
            for p in pks_raw[np.argsort(comb[pks_raw])[::-1]]:
                pi = int(p)
                if all(abs(pi - k) >= P3_NMS_SEP_BINS for k in kept):
                    kept.append(pi)

            for ts in target_specs:
                tid = ts["trigger_id"]
                f_cand = float(ts["freq_mhz"])
                cand_tvec_on = ts["cand_tvec_on"]
                for pi in kept:
                    fpk = fch1 + foff * (g0 + pi)
                    df_khz = (fpk - f_cand) * 1e3
                    if abs(df_khz) < P3_EXCLUSION_RADIUS_KHZ:
                        continue
                    per_target_rfi[tid] += 1
                    segs = []
                    for si in (0, 2, 4):
                        lo_b, hi_b = max(0, pi - 2), min(CHUNK_SIZE, pi + 3)
                        v = np.max(z_scans[si][:, lo_b:hi_b], axis=1)
                        segs.append(v - float(np.mean(v)))
                    tv = np.concatenate(segs, axis=0)
                    r_on = zero_mean_pearson(tv, cand_tvec_on)

                    lo_p, hi_p = max(0, pi - 64), min(CHUNK_SIZE, pi + 65)
                    peaks_on = [lo_p + int(np.argmax(t4_scans[si][lo_p:hi_p])) for si in (0, 2, 4)]
                    dt_a1_a3 = max(10.0, (float(scans[4]["mjd"]) - float(scans[0]["mjd"])) * 86400.0)
                    est_drift = ((peaks_on[2] - peaks_on[0]) * foff * 1e6) / dt_a1_a3

                    z_off_stack = np.stack([z_scans[1], z_scans[3], z_scans[5]], axis=0)
                    off_twin = float(np.max(off_t4_max[max(0, pi - 40) : min(CHUNK_SIZE, pi + 41)])) >= 7.0
                    if not off_twin:
                        off_twin = float(np.max(z_off_stack[:, :, max(0, pi - 24) : min(CHUNK_SIZE, pi + 25)])) >= 8.5

                    if r_on >= P3_LOOKALIKE_PEARSON_MIN:
                        per_target_qual[tid].append({
                            "freq_mhz": round(float(fpk), 7),
                            "delta_khz": round(float(df_khz), 3),
                            "on_top4_2nd": round(float(on_t4_2nd[pi]), 3),
                            "off_top4_max": round(float(off_t4_max[pi]), 3),
                            "on_spec_2nd": round(float(on_sp_2nd[pi]), 3),
                            "off_spec_max": round(float(off_sp_max[pi]), 3),
                            "on_time_pearson_r": round(float(r_on), 4),
                            "est_drift_hz_s": round(float(est_drift), 5),
                            "coarse_alias_rem_mhz": round(float(abs(df_khz * 1e-3) % 2.861023), 6),
                            "comb_1mhz_rem_mhz": round(float(abs(fpk - round(fpk))), 6),
                            "drift_twin_off": bool(off_twin),
                        })
            del z_scans, t4_scans, sp_scans
            gc.collect()
    finally:
        for rf, f in handles.values():
            try:
                f.close()
            except Exception:
                pass
            try:
                rf.close()
            except Exception:
                pass
    return {"bytes": bytes_tot, "chunks": chunk_rows, "per_target_qual": per_target_qual, "per_target_rfi": per_target_rfi}


def generate_harmonic_spots(f_cand: float, hdr0: dict) -> list[dict]:
    """Generate valid L-band harmonic / LO / coarse-alias / comb offsets strictly inside band bounds."""
    fch1 = float(hdr0["fch1_mhz"])
    foff = float(hdr0["foff_mhz"])
    n_ch = int(hdr0["shape"][2])
    f_hi = max(fch1, fch1 + foff * (n_ch - 1)) - 0.1
    f_lo = min(fch1, fch1 + foff * (n_ch - 1)) + 0.1

    coarse_bw = 2.86102294921875
    offsets = [
        ("coarse_alias_-2", -2.0 * coarse_bw),
        ("coarse_alias_-1", -1.0 * coarse_bw),
        ("coarse_alias_+1", +1.0 * coarse_bw),
        ("coarse_alias_+2", +2.0 * coarse_bw),
        ("comb_-1MHz", -1.0),
        ("comb_+1MHz", +1.0),
        ("comb_-2MHz", -2.0),
        ("comb_+2MHz", +2.0),
        ("comb_-5MHz", -5.0),
        ("comb_+5MHz", +5.0),
        ("comb_-10MHz", -10.0),
        ("comb_+10MHz", +10.0),
        ("clk_-10.24MHz", -10.24),
        ("clk_+10.24MHz", +10.24),
        ("clk_-6.25MHz", -6.25),
        ("clk_+6.25MHz", +6.25),
        ("synth_-3.125MHz", -3.125),
        ("synth_+3.125MHz", +3.125),
        ("lo_mirror_1420", 1420.405751768 - f_cand if abs(1420.405751768 - f_cand) > 0.2 else 1419.0 - f_cand),
        ("gps_l3_diff_1417", 1381.05 + 37.0 - f_cand),
    ]
    spots = []
    seen = set()
    for name, df in offsets:
        ft = f_cand + df
        if not (f_lo <= ft <= f_hi) or abs(ft - f_cand) < 0.12:
            continue
        key = round(ft, 4)
        if key in seen:
            continue
        seen.add(key)
        spots.append({"name": name, "target_freq_mhz": round(ft, 7), "delta_mhz": round(ft - f_cand, 6)})
    return spots


def _p3_spots_scan_worker(task: tuple[int, dict, list[dict], int]) -> dict:
    """Open one discovery scan ONCE, prefetch all harmonic spot chunks in RAM, and normalize each spot."""
    scan_idx, scan, spots_use, n_t_ref = task
    hdr = scan["hdf5_header"]
    url = scan["url"]
    spot_bounds = [window_bounds(hdr, float(sp["target_freq_mhz"]), half_bins=4096) for sp in spots_use]
    spot_data = []
    nb_tot = 0

    for att in range(1, 5):
        rf = None
        try:
            rf = KeepAliveRangeFile(url, block_sz=524288)
            with h5py.File(rf, "r") as f:
                d = f["data"]
                chunks = d.chunks
                if chunks and len(chunks) == 3 and int(chunks[0]) == 1 and int(d.shape[0]) <= 64:
                    ch_f = int(chunks[2])
                    range_set: set[tuple[int, int]] = set()
                    for c0, c1, _ in spot_bounds:
                        for cs in range((c0 // ch_f) * ch_f, c1, ch_f):
                            for t in range(int(d.shape[0])):
                                ci_inf = d.id.get_chunk_info_by_coord((t, 0, cs))
                                if int(ci_inf.size) > 0:
                                    range_set.add((int(ci_inf.byte_offset), int(ci_inf.byte_offset) + int(ci_inf.size) - 1))
                    if range_set:
                        rf.prefetch_exact_ranges(sorted(range_set), workers=6)
                spot_data = []
                for c0, c1, _ in spot_bounds:
                    arr = np.asarray(d[:, 0, c0:c1], dtype=np.float32)
                    z, sp, t4 = normalize_scan_preserve_persistent(arr, c0, fine_mode=True)
                    spot_data.append((c0, z[:n_t_ref].astype(np.float32), sp.astype(np.float32), t4.astype(np.float32)))
                    del arr
            nb_tot = int(rf.bytes_read)
            break
        except Exception:
            if att == 4:
                spot_data = []
                nb_tot = 0
                for c0, c1, _ in spot_bounds:
                    arr, nb = stream_slice(url, c0, c1, block_sz=524288)
                    nb_tot += nb
                    z, sp, t4 = normalize_scan_preserve_persistent(arr, c0, fine_mode=True)
                    spot_data.append((c0, z[:n_t_ref].astype(np.float32), sp.astype(np.float32), t4.astype(np.float32)))
                    del arr
            else:
                time.sleep(0.5 * att)
        finally:
            if rf is not None:
                try:
                    rf.close()
                except Exception:
                    pass
    return {"scan_idx": scan_idx, "bytes_streamed": nb_tot, "spot_data": spot_data}


def aggregate_p3_harmonic_spots(scans: list[dict], spots_use: list[dict], target_specs: list[dict], n_t_ref: int) -> tuple[list[dict], int]:
    """Stream all spots across the 6 discovery scans in parallel and compute lookalike metrics identically."""
    hdr0 = scans[0]["hdf5_header"]
    with ProcessPoolExecutor(max_workers=len(scans)) as ex:
        scan_parts = sorted(
            list(ex.map(_p3_spots_scan_worker, [(si, sc, spots_use, n_t_ref) for si, sc in enumerate(scans)])),
            key=lambda d: d["scan_idx"],
        )
    spot_bytes = sum(int(p["bytes_streamed"]) for p in scan_parts)
    spot_rows = []
    for sp_idx, spot in enumerate(spots_use):
        c0 = scan_parts[0]["spot_data"][sp_idx][0]
        z_all = [scan_parts[si]["spot_data"][sp_idx][1] for si in range(len(scans))]
        t4_all = [scan_parts[si]["spot_data"][sp_idx][3] for si in range(len(scans))]
        on_t4_2nd = np.sort(np.stack([t4_all[0], t4_all[2], t4_all[4]], axis=0), axis=0)[1]
        off_t4_max = np.max(np.stack([t4_all[1], t4_all[3], t4_all[5]], axis=0), axis=0)
        comb = np.maximum(on_t4_2nd, off_t4_max)
        pi = int(np.argmax(comb))
        pk_score = float(comb[pi])
        segs = []
        for si in (0, 2, 4):
            v = np.max(z_all[si][:, max(0, pi - 2) : min(z_all[si].shape[1], pi + 3)], axis=1)
            segs.append(v - float(np.mean(v)))
        tv_spot = np.concatenate(segs, axis=0)
        per_t = {}
        for ts in target_specs:
            r_on = zero_mean_pearson(tv_spot, ts["cand_tvec_on"])
            per_t[ts["trigger_id"]] = {
                "on_time_pearson_r": round(float(r_on), 4),
                "qualifies_lookalike": bool((pk_score >= P3_LOOKALIKE_SCORE_THRESH) and (r_on >= P3_LOOKALIKE_PEARSON_MIN)),
            }
        r_max = max(v["on_time_pearson_r"] for v in per_t.values())
        fpk = float(hdr0["fch1_mhz"]) + float(hdr0["foff_mhz"]) * (c0 + pi)
        spot_rows.append({
            "spot_name": spot["name"],
            "target_freq_mhz": spot["target_freq_mhz"],
            "peak_freq_mhz": round(fpk, 7),
            "on_top4_2nd": round(float(on_t4_2nd[pi]), 3),
            "off_top4_max": round(float(off_t4_max[pi]), 3),
            "on_time_pearson_r": round(float(r_max), 4),
            "qualifies_lookalike": any(v["qualifies_lookalike"] for v in per_t.values()),
            "per_target": per_t,
            "bytes_streamed": int(spot_bytes if sp_idx == 0 else 0),
        })
    return spot_rows, spot_bytes


# ---------------- P4 2D NCC (+-25 KHZ) + LINEAR DRIFT OFF ----------------
def run_p4_2d_ncc_and_drift_off(
    cand: dict,
    disc_slices: list[tuple[np.ndarray, np.ndarray, np.ndarray]],
    c0: int,
    n_t_ref: int,
    kinematics: dict,
) -> dict:
    """Vectorized 2D NCC across +-25 kHz (9216 bins) + drift-projected OFF checks across B1..D1."""
    scans = cand["discovery_fine_scans"]
    hdr0 = scans[0]["hdf5_header"]
    fch1 = float(hdr0["fch1_mhz"])
    foff = float(hdr0["foff_mhz"])
    f_cand = float(cand["discovery_freq_mhz"])
    cand_loc = int(round((f_cand - fch1) / foff)) - c0

    z_a1, _, t4_a1 = disc_slices[0]
    lo_a, hi_a = max(0, cand_loc - 30), min(len(t4_a1), cand_loc + 31)
    pk_a1 = lo_a + int(np.argmax(t4_a1[lo_a:hi_a]))

    tpl = z_a1[:n_t_ref, pk_a1 - 4 : pk_a1 + 5].astype(np.float64)
    tpl_zm = tpl - float(np.mean(tpl))
    tpl_norm = max(1e-9, float(np.linalg.norm(tpl_zm)))
    tw = tpl.shape[1]

    half_25 = 9216
    w0 = max(0, pk_a1 - half_25)
    w1 = min(z_a1.shape[1], pk_a1 + half_25 + 1)

    drift_hz_s = float(kinematics["measured_drift_hz_s"])
    mjd_a1 = float(scans[0]["mjd"])
    abs_foff = abs(foff)
    half_proj = max(16, int(round(0.0005 / abs_foff)))  # +-0.5 kHz

    off_results = []
    for si in (1, 3, 5):
        z_off, sp_off, t4_off = disc_slices[si]
        sub = z_off[:n_t_ref, w0:w1].astype(np.float64)
        k_t, n_col = sub.shape
        n_pos = n_col - tw + 1
        sw = np.lib.stride_tricks.sliding_window_view(sub, tw, axis=1)
        sum_w = np.sum(sw, axis=(0, 2))
        sum_w2 = np.sum(sw * sw, axis=(0, 2))
        dot_wt = np.einsum("tc,tkc->k", tpl_zm, sw)
        denom = tpl_norm * np.sqrt(np.maximum(1e-9, sum_w2 - (sum_w * sum_w) / float(k_t * tw)))
        ncc_vec = dot_wt / denom
        best_p = int(np.argmax(ncc_vec))
        best_ncc = float(ncc_vec[best_p])
        best_col = w0 + best_p + tw // 2
        best_f = fch1 + foff * (c0 + best_col)
        best_t4 = float(np.max(t4_off[max(0, best_col - 4) : min(len(t4_off), best_col + 5)]))

        # Same-frequency +-0.5 kHz & linear-drift-projected OFF top4
        t4_same = float(np.max(t4_off[max(0, cand_loc - half_proj) : min(len(t4_off), cand_loc + half_proj + 1)]))
        sp_same = float(np.max(sp_off[max(0, cand_loc - half_proj) : min(len(sp_off), cand_loc + half_proj + 1)]))
        dt_s = (float(scans[si]["mjd"]) - mjd_a1) * 86400.0
        f_proj = f_cand + (drift_hz_s * dt_s) * 1e-6
        proj_loc = int(round((f_proj - fch1) / foff)) - c0
        if 0 <= proj_loc < len(t4_off):
            lo_p, hi_p = max(0, proj_loc - half_proj), min(len(t4_off), proj_loc + half_proj + 1)
            t4_proj = float(np.max(t4_off[lo_p:hi_p]))
            sp_proj = float(np.max(sp_off[lo_p:hi_p]))
            z_proj = float(np.max(z_off[:n_t_ref, lo_p:hi_p]))
        else:
            t4_proj, sp_proj, z_proj = 0.0, 0.0, 0.0

        p4_ncc_hit = (best_ncc >= P4_NCC_THRESH) and (best_t4 >= P4_OFF_TOP4_THRESH)
        p4_drift_hit = (t4_proj >= P4_OFF_DRIFT_TOP4_THRESH) or (sp_proj >= P4_OFF_DRIFT_SPEC_THRESH)
        off_results.append({
            "role": scans[si]["role"],
            "mjd": round(float(scans[si]["mjd"]), 6),
            "dt_s_from_a1": round(dt_s, 1),
            "max_2d_ncc": round(best_ncc, 4),
            "best_freq_mhz": round(best_f, 7),
            "best_df_khz": round((best_f - f_cand) * 1e3, 3),
            "best_top4_z": round(best_t4, 3),
            "same_freq_pm0p5khz_top4_z": round(t4_same, 3),
            "same_freq_pm0p5khz_spec_z": round(sp_same, 3),
            "drift_proj_freq_mhz": round(f_proj, 7),
            "drift_proj_top4_z": round(t4_proj, 3),
            "drift_proj_spec_z": round(sp_proj, 3),
            "drift_proj_pix_z": round(z_proj, 3),
            "exceeds_p4_ncc_gate": bool(p4_ncc_hit),
            "exceeds_p4_drift_gate": bool(p4_drift_hit),
            "exceeds_p4_gate": bool(p4_ncc_hit or p4_drift_hit),
        })

    excl_p4_ncc = any(r["exceeds_p4_ncc_gate"] for r in off_results)
    excl_p4_drift = any(r["exceeds_p4_drift_gate"] for r in off_results)
    excl_p4 = excl_p4_ncc or excl_p4_drift
    return {
        "n_25khz_positions_per_scan": int(w1 - w0 - tw + 1),
        "off_scans_2d_ncc": off_results,
        "max_off_2d_ncc": round(max(r["max_2d_ncc"] for r in off_results), 4),
        "max_off_drift_proj_top4": round(max(r["drift_proj_top4_z"] for r in off_results), 3),
        "max_off_drift_proj_spec": round(max(r["drift_proj_spec_z"] for r in off_results), 3),
        "max_off_same_freq_top4": round(max(r["same_freq_pm0p5khz_top4_z"] for r in off_results), 3),
        "excluded_by_p4_ncc": bool(excl_p4_ncc),
        "excluded_by_p4_drift": bool(excl_p4_drift),
        "excluded_by_p4": bool(excl_p4),
    }


# ---------------- P5A MID-RES (.0002.H5) + P5B JPL HORIZONS ----------------
def run_p5a_midres_1s(cand: dict, dry_run: bool = False) -> dict:
    scans = cand["discovery_mid_scans"][:2] if dry_run else cand["discovery_mid_scans"]
    f_cand = float(cand["discovery_freq_mhz"])
    hdr0 = scans[0]["hdf5_header"]
    ch_mid = max(0, min(int(hdr0["shape"][2]) - 1, int(round((f_cand - float(hdr0["fch1_mhz"])) / float(hdr0["foff_mhz"])))))
    c0 = max(0, ch_mid - 16)
    c1 = min(int(hdr0["shape"][2]), ch_mid + 17)
    rel = ch_mid - c0

    scan_rows = []
    bytes_tot = 0
    on_tvecs = []
    off_tvecs = []
    for s in scans:
        arr, nb = stream_slice(s["url"], c0, c1, block_sz=262144)
        bytes_tot += nb
        x = np.where(np.isfinite(arr) & (arr > 0), arr, np.nan).astype(np.float32)
        col_med = np.nanmedian(x, axis=0, keepdims=True)
        col_mad = np.maximum(1e-4, 1.4826 * np.nanmedian(np.abs(x - col_med), axis=0, keepdims=True))
        z = np.where(np.isfinite(x), (x - col_med) / col_mad, 0.0)
        cand_col = z[:, rel]
        ref_cols = [j for j in range(c1 - c0) if abs(j - rel) >= 2]
        broad_z = np.mean(z[:, ref_cols], axis=1) * math.sqrt(float(len(ref_cols)))
        pk_cand = float(np.max(cand_col))
        pk_broad = float(np.max(broad_z))
        r_bb = zero_mean_pearson(cand_col, broad_z)
        scan_rows.append({
            "role": s["role"],
            "on_off": s["on_off"],
            "ch_mid": ch_mid,
            "cand_1s_max_z": round(pk_cand, 3),
            "broadband_1s_max_z": round(pk_broad, 3),
            "cand_vs_broadband_r": round(r_bb, 4),
            "bytes_streamed": int(nb),
        })
        if s["on_off"] == "ON":
            on_tvecs.append(cand_col)
        else:
            off_tvecs.append(cand_col)

    on_max = max((r["cand_1s_max_z"] for r in scan_rows if r["on_off"] == "ON"), default=0.0)
    off_max = max((r["cand_1s_max_z"] for r in scan_rows if r["on_off"] == "OFF"), default=0.0)
    max_on_off_r = 0.0
    for tv1 in on_tvecs:
        for tv2 in off_tvecs:
            n_m = min(len(tv1), len(tv2))
            if n_m > 16:
                max_on_off_r = max(max_on_off_r, zero_mean_pearson(tv1[:n_m], tv2[:n_m]))
    excl_mid = (on_max >= P5_MIDRES_BROADBAND_THRESH) and (off_max >= P5_MIDRES_BROADBAND_THRESH) and (max_on_off_r >= P5_MIDRES_PEARSON_MIN)
    return {
        "n_scans": len(scan_rows),
        "ch_mid": ch_mid,
        "tsamp_s": round(float(hdr0["tsamp_s"]), 4),
        "on_1s_max_z": round(on_max, 3),
        "off_1s_max_z": round(off_max, 3),
        "max_on_off_1s_pearson_r": round(float(max_on_off_r), 4),
        "excluded_by_midres": bool(excl_mid),
        "bytes_streamed": int(bytes_tot),
        "scans": scan_rows,
    }


def ang_sep_deg(ra1: float, dec1: float, ra2: float, dec2: float) -> float:
    r1, d1, r2, d2 = map(math.radians, (ra1, dec1, ra2, dec2))
    c = math.sin(d1) * math.sin(d2) + math.cos(d1) * math.cos(d2) * math.cos(r1 - r2)
    return math.degrees(math.acos(max(-1.0, min(1.0, c))))


def jd_to_horizons_str(jd: float) -> str:
    unix_s = (jd - 2440587.5) * 86400.0
    return datetime.fromtimestamp(unix_s, tz=timezone.utc).strftime("%Y-%m-%d %H:%M")


def query_horizons_sc(name: str, cmd: str, t_start_jd: float, t_stop_jd: float, step: str = "5m") -> tuple[str, list[tuple[float, float, float, float, float]]]:
    params = {
        "format": "text",
        "COMMAND": f"'{cmd}'",
        "OBJ_DATA": "'NO'",
        "MAKE_EPHEM": "'YES'",
        "EPHEM_TYPE": "'OBSERVER'",
        "CENTER": "'9@399'",
        "START_TIME": f"'{jd_to_horizons_str(t_start_jd)}'",
        "STOP_TIME": f"'{jd_to_horizons_str(t_stop_jd)}'",
        "STEP_SIZE": f"'{step}'",
        "QUANTITIES": "'1,4,20'",
    }
    url = "https://ssd.jpl.nasa.gov/api/horizons.api?" + urllib.parse.urlencode(params)
    for att in range(1, 3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "SETIsearch-N43/1.0"})
            with urllib.request.urlopen(req, timeout=18) as resp:
                txt = resp.read().decode("utf-8", errors="ignore")
            if "$$SOE" not in txt or "$$EOE" not in txt:
                return "NO_EPHEM", []
            block = txt.split("$$SOE", 1)[1].split("$$EOE", 1)[0]
            rows = []
            for line in block.splitlines():
                line = line.strip()
                if not line:
                    continue
                toks = line.split()
                if len(toks) < 9:
                    continue
                try:
                    # YYYY-Mon-DD HH:MM [m/s flags] RA_h RA_m RA_s Dec_d Dec_m Dec_s Az El delta deldot
                    # Look for numeric block from right
                    deldot = float(toks[-1])
                    el = float(toks[-3])
                    # Find RA_h token after HH:MM (optional flag char)
                    idx = 2
                    if not toks[idx][0].isdigit() and toks[idx][0] not in "+-":
                        idx += 1
                    rah, ram, ras = float(toks[idx]), float(toks[idx + 1]), float(toks[idx + 2])
                    decd, decm, decs = float(toks[idx + 3]), float(toks[idx + 4]), float(toks[idx + 5])
                    ra_deg = 15.0 * (rah + ram / 60.0 + ras / 3600.0)
                    sgn = -1.0 if str(toks[idx + 3]).startswith("-") else 1.0
                    dec_deg = sgn * (abs(decd) + decm / 60.0 + decs / 3600.0)
                    rows.append((ra_deg, dec_deg, el, deldot, 0.0))
                except Exception:
                    continue
            return ("OK" if rows else "PARSE_EMPTY"), rows
        except Exception:
            time.sleep(0.4 * att)
    return "ERR", []


def run_p5b_horizons_ephemeris(cand: dict, kinematics: dict, dry_run: bool = False) -> dict:
    scans = cand["discovery_fine_scans"]
    ra_t = float(cand["ra_deg"])
    dec_t = float(cand["dec_deg"])
    f_cand = float(cand["discovery_freq_mhz"])
    cand_drift = float(kinematics["measured_drift_hz_s"])
    jd_start = float(scans[0]["mjd"]) + 2400000.5 - 0.002
    jd_stop = float(scans[-1]["mjd"]) + 2400000.5 + 0.002

    # GBT sidereal rotation drift ceiling: d(v)/dt = -omega^2 * R_E * cos(lat) * cos(dec) * sin(HA)
    # Max radial accel amplitude at GBT lat 38.433 deg: 0.0339 * cos(38.433) ~ 0.02655 m/s^2
    # Max drift_hz_s = f_hz * a_max / c
    a_sid_max = 7.2921159e-5 ** 2 * 6378137.0 * math.cos(math.radians(38.433))
    sid_drift_max_hz_s = (f_cand * 1e6) * (a_sid_max * math.cos(math.radians(dec_t))) / 299792458.0

    sc_list = SPACECRAFT_LIST[:6] if dry_run else SPACECRAFT_LIST
    sc_rows = []
    resolved = 0
    above_hor = 0
    min_sep_above = 180.0
    excl_h5 = False

    for name, cmd, lband_cap in sc_list:
        status, rows = query_horizons_sc(name, cmd, jd_start, jd_stop, step="5m")
        if status == "OK" and rows:
            resolved += 1
            max_el = max(r[2] for r in rows)
            min_sep = min(ang_sep_deg(ra_t, dec_t, r[0], r[1]) for r in rows)
            mid_r = rows[len(rows) // 2]
            v_los = mid_r[3]
            if len(rows) >= 2:
                dv_ms = (rows[-1][3] - rows[0][3]) * 1000.0
                dt_s = max(60.0, (jd_stop - jd_start) * 86400.0)
                pred_drift_hz_s = -(f_cand * 1e6) * (dv_ms / dt_s) / 299792458.0
            else:
                pred_drift_hz_s = 0.0
            if max_el > 0.0:
                above_hor += 1
                min_sep_above = min(min_sep_above, min_sep)
            p5_hit = (
                (max_el > 0.0)
                and (min_sep <= P5_MAX_SEP_DEG)
                and (abs(pred_drift_hz_s - cand_drift) <= P5_DRIFT_TOL_HZ_S)
                and bool(lband_cap)
            )
            if p5_hit:
                excl_h5 = True
            sc_rows.append({
                "spacecraft": name,
                "horizons_id": cmd,
                "status": "OK",
                "lband_capable": bool(lband_cap),
                "ra_deg": round(mid_r[0], 3),
                "dec_deg": round(mid_r[1], 3),
                "el_deg": round(max_el, 2),
                "min_sep_deg": round(min_sep, 2),
                "v_los_km_s": round(v_los, 4),
                "pred_drift_hz_s": round(pred_drift_hz_s, 5),
                "exceeds_p5_gate": bool(p5_hit),
            })
        else:
            sc_rows.append({"spacecraft": name, "horizons_id": cmd, "status": status})

    return {
        "spacecraft_queried": len(sc_list),
        "spacecraft_resolved": resolved,
        "spacecraft_above_horizon": above_hor,
        "min_sep_deg_above_horizon": round(min_sep_above, 2) if above_hor > 0 else 180.0,
        "sidereal_earth_rot_drift_max_hz_s": round(sid_drift_max_hz_s, 5),
        "cand_measured_drift_hz_s": round(cand_drift, 5),
        "excluded_by_p5": bool(excl_h5),
        "spacecraft": sc_rows,
    }


# ---------------- P6 1000-TRIAL CALIBRATION ----------------
def run_p6_calibration(quiet_tile_sets: list[list[np.ndarray]], n_per_class_per_star: int, seed: int) -> tuple[dict, list[dict]]:
    """Run P6 G4 packet injection + null noise calibration across real GBT_L quiet tiles."""
    rng = np.random.default_rng(seed)
    rows = []
    false_excl = 0
    rec_sig = 0
    null_trig = 0
    tot_sig = 0

    for st_idx, quiet_tiles in enumerate(quiet_tile_sets):
        n_t, n_f = quiet_tiles[0].shape[0], quiet_tiles[0].shape[1]
        u = np.linspace(-0.5, 0.5, n_t, dtype=np.float32)
        cols = np.arange(n_f, dtype=np.float32)[None, :]
        win_half = 180

        for cls_name in ("ON_ONLY_SKY_G4", "NULL_QUIET_NOISE"):
            for tr in range(n_per_class_per_star):
                tile = [quiet_tiles[si].copy() for si in range(6)]
                inj_bin = int(rng.integers(250, n_f - 250))
                if cls_name == "ON_ONLY_SKY_G4":
                    d1_inj = float(rng.uniform(-6.0, 6.0))
                    sig_f = float(rng.choice([0.9, 1.8]))
                    amp = float(rng.uniform(5.2, 7.2))
                    fc = (inj_bin + d1_inj * u)[:, None]
                    spatial = amp * np.exp(-0.5 * ((cols - fc) / sig_f) ** 2).astype(np.float32)
                    for si in (0, 2, 4):
                        mask = np.zeros((n_t, 1), dtype=np.float32)
                        slots = rng.choice(n_t, size=4, replace=False)
                        mask[slots, 0] = 1.0
                        tile[si] += spatial * mask

                scored = [_zscore_tile(tile[si]) for si in range(6)]
                lo_s, hi_s = max(0, inj_bin - 20), min(n_f, inj_bin + 21)
                on_t4 = [float(np.max(scored[si][2][lo_s:hi_s])) for si in (0, 2, 4)]
                on_bins = [lo_s + int(np.argmax(scored[si][2][lo_s:hi_s])) for si in (0, 2, 4)]
                off_t4 = [float(np.max(scored[si][2][lo_s:hi_s])) for si in (1, 3, 5)]
                on_2nd = sorted(on_t4)[1]
                max_off_t4 = max(off_t4)
                det = (on_2nd >= 6.8) and (max_off_t4 < 6.0)

                alt_bin = ((inj_bin + 1400) % (n_f - 400)) + 200
                z_alt, sp_alt, t4_alt = scored[1]
                alo, ahi = max(0, alt_bin - win_half), min(n_f, alt_bin + win_half + 1)
                p1_sp, p1_t4, p1_px = float(np.max(sp_alt[alo:ahi])), float(np.max(t4_alt[alo:ahi])), float(np.max(z_alt[:, alo:ahi]))
                p1_excl = (p1_sp >= P1_PEER_SPEC_THRESH) or (p1_t4 >= P1_PEER_TOP4_THRESH) or (p1_px >= P1_PEER_PIX_THRESH)

                cand_segs = [
                    np.max(scored[si][0][:, pb - 2 : pb + 3], axis=1)
                    - float(np.mean(np.max(scored[si][0][:, pb - 2 : pb + 3], axis=1)))
                    for si, pb in zip((0, 2, 4), on_bins)
                ]
                cand_tv = np.concatenate(cand_segs, axis=0)
                n_p3 = 0
                for _ in range(10):
                    rb = int(rng.integers(50, n_f - 50))
                    if abs(rb - inj_bin) < 250:
                        continue
                    rv = np.concatenate(
                        [
                            np.max(scored[si][0][:, rb - 2 : rb + 3], axis=1)
                            - float(np.mean(np.max(scored[si][0][:, rb - 2 : rb + 3], axis=1)))
                            for si in (0, 2, 4)
                        ],
                        axis=0,
                    )
                    if zero_mean_pearson(cand_tv, rv) >= P3_LOOKALIKE_PEARSON_MIN:
                        n_p3 += 1
                p3_excl = n_p3 >= P3_MIN_INDEP_LOOKALIKES

                tpl = scored[0][0][:, on_bins[0] - 4 : on_bins[0] + 5].astype(np.float64)
                tpl_zm = tpl - float(np.mean(tpl))
                tn = max(1e-9, float(np.linalg.norm(tpl_zm)))
                b_seg = scored[1][0][:, inj_bin - 4 : inj_bin + 5].astype(np.float64)
                b_zm = b_seg - float(np.mean(b_seg))
                ncc_v = float(np.sum(tpl_zm * b_zm) / (tn * max(1e-9, float(np.linalg.norm(b_zm)))))
                p4a_excl = (max_off_t4 >= P4_OFF_TOP4_THRESH) and (ncc_v >= P4_NCC_THRESH)
                p4b_excl = (p1_t4 >= P4_OFF_DRIFT_TOP4_THRESH) or (p1_sp >= P4_OFF_DRIFT_SPEC_THRESH)
                p4_excl = p4a_excl or p4b_excl

                any_excl = p1_excl or p3_excl or p4_excl
                if cls_name == "ON_ONLY_SKY_G4":
                    tot_sig += 1
                    if det and not any_excl:
                        rec_sig += 1
                    if any_excl:
                        false_excl += 1
                else:
                    if det:
                        null_trig += 1
                rows.append({
                    "trial_id": f"S{st_idx}_{cls_name}_{tr:03d}",
                    "star_tile_idx": st_idx,
                    "class": cls_name,
                    "on_top4_2nd": round(on_2nd, 3),
                    "off_top4_max": round(max_off_t4, 3),
                    "p1_noise_pix_max": round(p1_px, 3),
                    "p3_noise_matches": n_p3,
                    "p4_ncc": round(ncc_v, 3),
                    "g4_detected": int(det),
                    "falsely_excluded": int(any_excl),
                })

    summary = {
        "trials_total": 2 * tot_sig,
        "signal_trials": tot_sig,
        "null_trials": tot_sig,
        "signal_recovery_pct": round(100.0 * rec_sig / float(tot_sig), 4),
        "false_exclusion_count": false_excl,
        "false_exclusion_rate_pct": round(100.0 * false_excl / float(tot_sig), 4),
        "null_false_trigger_pct": round(100.0 * null_trig / float(tot_sig), 4),
    }
    return summary, rows


def write_csv(path: Path, rows: list[dict], fieldnames: list[str] | None = None) -> None:
    cols = fieldnames or (list(rows[0].keys()) if rows else [])
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for r in rows:
            w.writerow(r)


def main() -> int:
    ap = argparse.ArgumentParser(description="Spor N43: Six-Pillar BLC1/N41-Grade Radio Forensics for HIP43726_A, HIP43726_B, HIP108156")
    ap.add_argument("--dry-run", action="store_true", help="Fast dry-run before prospective blind lock")
    ap.add_argument("--output-prefix", default="", help="Optional output prefix (e.g. dry_)")
    args = ap.parse_args()

    t_start = time.time()
    RES.mkdir(parents=True, exist_ok=True)
    man = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    cands = man["candidates"]
    by_star: dict[str, list[dict]] = {}
    for c in cands:
        by_star.setdefault(c["star"], []).append(c)

    print(f"[N43] Starting exhaustive Six-Pillar radio forensics (mode={'DRY_RUN' if args.dry_run else 'PRODUCTION'}) for {len(cands)} triggers across {len(by_star)} stars...", flush=True)

    all_trigger_summaries = {}
    all_peer_rows = []
    all_subms_rows = []
    all_midres_rows = []
    all_wb_rows = []
    all_spot_rows = []
    all_horizons_rows = []
    npz_bundle = {}
    quiet_tile_sets = []
    total_bytes_streamed = 0

    for star, star_cands in by_star.items():
        rep = star_cands[0]
        scans = rep["discovery_fine_scans"]
        hdr0 = scans[0]["hdf5_header"]
        mjd_a1 = float(scans[0]["mjd"])
        f_mid_target = float(np.mean([float(c["discovery_freq_mhz"]) for c in star_cands]))
        c0, c1, _ = window_bounds(hdr0, f_mid_target, half_bins=16384)

        print(f"\n[N43] === Star {star} ({len(star_cands)} trigger(s), center={f_mid_target:.7f} MHz) ===", flush=True)
        disc_slices = []
        disc_bytes = 0
        for s in scans:
            arr, nb = stream_slice(s["url"], c0, c1, block_sz=262144)
            disc_bytes += nb
            disc_slices.append(normalize_scan_preserve_persistent(arr, c0, fine_mode=True))
            del arr
        n_t_ref = min(z.shape[0] for (z, _, _) in disc_slices)
        quiet_tiles = [z[:n_t_ref, 256:4352].copy() for (z, _, _) in disc_slices]
        quiet_tile_sets.append(quiet_tiles)
        npz_bundle[f"QUIET_TILE_{star}"] = np.stack(quiet_tiles, axis=0).astype(np.float32)

        # Build kinematics + cand_tvec_on + zoom per trigger in this star
        hdrs_all = [s["hdf5_header"] for s in scans]
        trig_specs = []
        kinematics_map = {}
        p4_map = {}
        for c in star_cands:
            tid = c["trigger_id"]
            fc = float(c["discovery_freq_mhz"])
            cand_loc = int(round((fc - float(hdr0["fch1_mhz"])) / float(hdr0["foff_mhz"]))) - c0
            segs = []
            for si in (0, 2, 4):
                z_s, _, t4_s = disc_slices[si]
                pk = cand_loc - 30 + int(np.argmax(t4_s[cand_loc - 30 : cand_loc + 31]))
                v = np.max(z_s[:n_t_ref, pk - 2 : pk + 3], axis=1)
                segs.append(v - float(np.mean(v)))
            cand_tv = np.concatenate(segs, axis=0)
            kin = estimate_cand_kinematics(disc_slices, hdrs_all, scans, fc, c0)
            kinematics_map[tid] = kin
            npz_bundle[f"TRIG_ZOOM_{tid}"] = np.stack(
                [z[:n_t_ref, max(0, cand_loc - 64) : min(z.shape[1], cand_loc + 64)] for (z, _, _) in disc_slices],
                axis=0,
            ).astype(np.float32)
            trig_specs.append({
                "trigger_id": tid,
                "freq_mhz": fc,
                "drift_hz_s": kin["measured_drift_hz_s"],
                "cand_tvec_on": cand_tv,
            })
            # P4 runs directly in RAM on disc_slices
            p4_map[tid] = run_p4_2d_ncc_and_drift_off(c, disc_slices, c0, n_t_ref, kin)
            print(
                f"  [P4 2D NCC {tid}] drift={kin['measured_drift_hz_s']:.5f} Hz/s, max_ncc={p4_map[tid]['max_off_2d_ncc']:.3f}, "
                f"max_off_drift_top4={p4_map[tid]['max_off_drift_proj_top4']:.3f}, excl={p4_map[tid]['excluded_by_p4']}",
                flush=True,
            )

        # P1: Session + contemporaneous peers (shared stream per peer)
        all_peers_comb = rep["session_all_peers"] + rep["contemp_lband_peers"]
        peers_use = all_peers_comb[:4] if args.dry_run else all_peers_comb
        p1_light_specs = [{"trigger_id": t["trigger_id"], "freq_mhz": t["freq_mhz"], "drift_hz_s": t["drift_hz_s"]} for t in trig_specs]
        with ProcessPoolExecutor(max_workers=6) as ex:
            p1_res = list(ex.map(_p1_peer_worker, [(p, p1_light_specs, mjd_a1, f_mid_target) for p in peers_use]))
        p1_bytes = sum(int(r["bytes_streamed"]) for r in p1_res)
        p1_hits_tot = sum(1 for r in p1_res for td in r["per_target"].values() if td["exceeds_p1_gate"])
        print(f"  [P1 Peers {star}] n={len(p1_res)}, hits={p1_hits_tot}, streamed={p1_bytes/1e6:.1f} MB", flush=True)

        # P2: Sub-ms 349.5 us (.8.0001.h5) — shared per star since A & B are inside same 0.366 MHz subms channel
        sub_list = rep["discovery_subms_scans"][:2] if args.dry_run else rep["discovery_subms_scans"]
        with ProcessPoolExecutor(max_workers=6) as ex:
            p2_res = list(ex.map(_p2_subms_worker, sub_list))
        p2_sums = [r["summary"] for r in p2_res]
        p2_bytes = sum(int(r["bytes_streamed"]) for r in p2_sums)
        on_sub = [r for r in p2_sums if r["on_off"] == "ON"]
        off_sub = [r for r in p2_sums if r["on_off"] == "OFF"]
        on_burst_max = max((r["zero_dm_burst_max_z"] for r in on_sub), default=0.0)
        off_burst_max = max((r["zero_dm_burst_max_z"] for r in off_sub), default=0.0)
        fft_pair_hit = False
        for r_on in on_sub:
            for r_off in off_sub:
                if abs(r_on["fft_low_peak_hz"] - r_off["fft_low_peak_hz"]) <= P2_SUBMS_FFT_TOL_HZ and min(r_on["fft_low_max_z"], r_off["fft_low_max_z"]) >= P2_SUBMS_FFT_PAIR_THRESH:
                    fft_pair_hit = True
                if abs(r_on["fft_hi_peak_hz"] - r_off["fft_hi_peak_hz"]) <= 1.0 and min(r_on["fft_hi_max_z"], r_off["fft_hi_max_z"]) >= P2_SUBMS_FFT_PAIR_THRESH:
                    fft_pair_hit = True
        excl_p2 = ((on_burst_max >= P2_SUBMS_BURST_THRESH) and (off_burst_max >= P2_SUBMS_BURST_THRESH)) or fft_pair_hit
        for r in p2_sums:
            all_subms_rows.append({"star": star, **r})
        npz_bundle[f"SUBMS_ENV_1024_{star}"] = np.stack([r["env_1024"] for r in p2_res], axis=0).astype(np.float32)
        npz_bundle[f"SUBMS_WELCH_FREQS_{star}"] = p2_res[0]["welch_freqs"]
        npz_bundle[f"SUBMS_WELCH_Z_{star}"] = np.stack([r["welch_z"] for r in p2_res], axis=0).astype(np.float32)
        print(f"  [P2 Sub-ms {star}] n={len(p2_sums)}, on_burst={on_burst_max:.2f}, off_burst={off_burst_max:.2f}, fft_pair={fft_pair_hit}, excl={excl_p2}", flush=True)

        # P3: Wideband 8 chunks (~23.5 MHz) shared per star
        wb_n = int(rep["wb_8chunks"]["wb_n_chunks"])
        ci_all = [3, 4] if args.dry_run else list(range(wb_n))
        n_w = min(4, len(ci_all))
        groups = [ci_all[i::n_w] for i in range(n_w)]
        with ProcessPoolExecutor(max_workers=n_w) as ex:
            wb_parts = list(ex.map(_p3_chunk_worker, [(g, rep, trig_specs, n_t_ref) for g in groups]))
        wb_bytes = sum(int(p["bytes"]) for p in wb_parts)
        all_chunk_rows = sorted([cr for p in wb_parts for cr in p["chunks"]], key=lambda x: x[0])
        npz_bundle[f"WB_OVERVIEW_{star}"] = np.stack([
            np.concatenate([c[1] for c in all_chunk_rows]),
            np.concatenate([c[2] for c in all_chunk_rows]),
            np.concatenate([c[3] for c in all_chunk_rows]),
            np.concatenate([c[4] for c in all_chunk_rows]),
        ], axis=0).astype(np.float32)

        # Harmonic / LO spots for primary freq of star (shared since A/B differ by 178 Hz)
        spots_raw = generate_harmonic_spots(f_mid_target, hdr0)
        spots_use = spots_raw[:4] if args.dry_run else spots_raw
        spot_rows, spot_bytes = aggregate_p3_harmonic_spots(scans, spots_use, trig_specs, n_t_ref)
        for sr in spot_rows:
            all_spot_rows.append({"star": star, **{k: v for k, v in sr.items() if k != "per_target"}})

        # P5a Mid-res (.0002.h5) + P5b Horizons Ephemeris
        p5a = run_p5a_midres_1s(rep, dry_run=args.dry_run)
        for mr in p5a["scans"]:
            all_midres_rows.append({"star": star, **mr})
        p5b = run_p5b_horizons_ephemeris(rep, kinematics_map[rep["trigger_id"]], dry_run=args.dry_run)
        for hr in p5b["spacecraft"]:
            all_horizons_rows.append({"star": star, **hr})
        print(f"  [P5 MidRes+Horizons {star}] mid_on={p5a['on_1s_max_z']:.2f}, mid_off={p5a['off_1s_max_z']:.2f}, horizons={p5b['spacecraft_resolved']}/{p5b['spacecraft_queried']}, min_sep={p5b['min_sep_deg_above_horizon']} deg", flush=True)

        star_bytes = disc_bytes + p1_bytes + p2_bytes + wb_bytes + spot_bytes + int(p5a["bytes_streamed"])
        total_bytes_streamed += star_bytes

        # Summarize per trigger cleanly (no forced negatives!)
        bw_mhz = round(len(ci_all) * CHUNK_SIZE * abs(float(hdr0["foff_mhz"])), 3)
        for c in star_cands:
            tid = c["trigger_id"]
            p1_rows_t = [r["per_target"][tid] for r in p1_res]
            for pr in p1_rows_t:
                all_peer_rows.append({"trigger_id": tid, "star": star, **pr})
            p1_excl = any(bool(pr["exceeds_p1_gate"]) for pr in p1_rows_t)
            p1_max_t4 = max((float(pr["max_top4_z"]) for pr in p1_rows_t), default=0.0)
            p1_max_sp = max((float(pr["max_spec_z"]) for pr in p1_rows_t), default=0.0)
            p1_max_px = max((float(pr["max_pix_z"]) for pr in p1_rows_t), default=0.0)
            p1_n_hits = sum(1 for pr in p1_rows_t if pr["exceeds_p1_gate"])

            qual_wb = sorted(
                [q for p in wb_parts for q in p["per_target_qual"][tid]],
                key=lambda d: (d["on_time_pearson_r"], max(d["on_top4_2nd"], d["off_top4_max"])),
                reverse=True,
            )
            n_rfi_peaks = sum(int(p["per_target_rfi"][tid]) for p in wb_parts)
            for qw in qual_wb[:50]:
                all_wb_rows.append({"trigger_id": tid, "star": star, **qw})

            spot_qual_t = [sr for sr in spot_rows if sr["per_target"][tid]["qualifies_lookalike"]]
            tot_look = len(qual_wb) + len(spot_qual_t)
            p3_excl = tot_look >= P3_MIN_INDEP_LOOKALIKES
            p4_info = p4_map[tid]
            p4_excl = bool(p4_info["excluded_by_p4"])
            p5_excl = bool(p5a["excluded_by_midres"]) or bool(p5b["excluded_by_p5"])

            excl_reasons = []
            if p1_excl:
                excl_reasons.append(f"P1_PEER_RFI(hits={p1_n_hits},top4={p1_max_t4:.2f},spec={p1_max_sp:.2f},pix={p1_max_px:.2f})")
            if excl_p2:
                excl_reasons.append(f"P2_SUBMS_RFI(on={on_burst_max:.2f},off={off_burst_max:.2f},fft={fft_pair_hit})")
            if p3_excl:
                excl_reasons.append(f"P3_WIDEBAND_HARMONIC_LOOKALIKES(wb={len(qual_wb)},spot={len(spot_qual_t)})")
            if p4_excl:
                excl_reasons.append(f"P4_OFF_NCC_OR_DRIFT_RFI(ncc={p4_info['max_off_2d_ncc']:.3f},drift_top4={p4_info['max_off_drift_proj_top4']:.2f})")
            if p5_excl:
                excl_reasons.append(f"P5_MIDRES_OR_SPACECRAFT(mid={p5a['excluded_by_midres']},sc={p5b['excluded_by_p5']})")

            verdict = "RESOLVED_PROVEN_RFI" if excl_reasons else "UNRESOLVED_ETI_CANDIDATE"
            all_trigger_summaries[tid] = {
                "trigger_id": tid,
                "star": star,
                "band_family": c["band_family"],
                "freq_mhz": float(c["discovery_freq_mhz"]),
                "dist_pc": float(c["dist_pc"]),
                "is_exoplanet_host": bool(c["is_exoplanet_host"]),
                "discovery_block": int(c["discovery_block"]),
                "discovery_global_ch": int(c["discovery_global_ch"]),
                "discovery_snr_on_2nd": float(c["discovery_snr_on_2nd"]),
                "verdict": verdict,
                "unresolved_eti": 0 if excl_reasons else 1,
                "zero_forced_negatives": True,
                "exclusion_reasons": excl_reasons,
                "kinematics": kinematics_map[tid],
                "p1_peers": {
                    "n_peers": len(p1_rows_t),
                    "n_session_peers": sum(1 for pr in p1_rows_t if str(pr["relation"]).startswith("SAME_SESSION")),
                    "n_contemp_peers": sum(1 for pr in p1_rows_t if pr["relation"] == "CONTEMP_GBT_L"),
                    "n_hits": p1_n_hits,
                    "max_top4_z": p1_max_t4,
                    "max_spec_z": p1_max_sp,
                    "max_pix_z": p1_max_px,
                    "excluded_by_p1": p1_excl,
                    "top_peers": sorted(p1_rows_t, key=lambda d: max(d["max_top4_z"], d["max_spec_z"]), reverse=True)[:8],
                },
                "p2_subms_349us": {
                    "n_scans": len(p2_sums),
                    "on_burst_max": round(on_burst_max, 3),
                    "off_burst_max": round(off_burst_max, 3),
                    "fft_pair_match": fft_pair_hit,
                    "excluded_by_p2": excl_p2,
                    "scans": p2_sums,
                },
                "p3_wideband_harmonics": {
                    "wb_bandwidth_mhz": bw_mhz,
                    "n_chunks": len(ci_all),
                    "n_rfi_peaks": n_rfi_peaks,
                    "n_wb_lookalikes": len(qual_wb),
                    "n_spot_lookalikes": len(spot_qual_t),
                    "excluded_by_p3": p3_excl,
                    "top_lookalikes": qual_wb[:10],
                },
                "p4_2d_ncc": p4_info,
                "p5_midres_ephemeris": {
                    "midres": {k: v for k, v in p5a.items() if k != "scans"},
                    "horizons": {k: v for k, v in p5b.items() if k != "spacecraft"},
                    "excluded_by_p5": p5_excl,
                },
            }
            print(f"  => [{tid}] VERDICT={verdict} | excl={excl_reasons or 'NONE'} | P1_hits={p1_n_hits}, P3_look={tot_look}, P4_ncc={p4_info['max_off_2d_ncc']:.3f}", flush=True)

        del disc_slices
        gc.collect()

    # P6: 1,000-trial calibration across both stars' real quiet noise tiles
    n_cal_per_star = 25 if args.dry_run else 250  # 250 * 2 classes * 2 stars = 1,000 trials in production
    p6_sum, p6_rows = run_p6_calibration(quiet_tile_sets, n_per_class_per_star=n_cal_per_star, seed=2026121043)
    print(f"\n  [P6 Calibration] {p6_sum['trials_total']} trials: recall={p6_sum['signal_recovery_pct']:.2f}%, false_excl={p6_sum['false_exclusion_rate_pct']:.2f}% ({p6_sum['false_exclusion_count']}/{p6_sum['signal_trials']}), null_fpr={p6_sum['null_false_trigger_pct']:.2f}%", flush=True)

    n_unres_trig = sum(v["unresolved_eti"] for v in all_trigger_summaries.values())
    unres_stars = sorted({v["star"] for v in all_trigger_summaries.values() if v["unresolved_eti"] == 1})

    out_sum = {
        "campaign": "SPOR_N43_N42_2CAND_BLC1_EXHAUSTIVE_RADIO_FORENSICS",
        "mode": "DRY_RUN" if args.dry_run else "PRODUCTION",
        "completed_utc": datetime.now(timezone.utc).isoformat(),
        "elapsed_s": round(time.time() - t_start, 2),
        "zero_forced_negatives": True,
        "triggers_tested": list(all_trigger_summaries.keys()),
        "unresolved_triggers_n43": n_unres_trig,
        "unresolved_stars_n43": unres_stars,
        "total_bytes_streamed": int(total_bytes_streamed),
        "calibration": p6_sum,
        "triggers": all_trigger_summaries,
    }

    if args.dry_run:
        p = RES / f"{args.output_prefix}N43_DRYRUN_SUMMARY.json"
        p.write_text(json.dumps(out_sum, indent=2) + "\n", encoding="utf-8")
        print(f"[N43 DRY-RUN DONE] {p}", flush=True)
        return 0

    pref = args.output_prefix
    write_csv(RES / f"{pref}N43_SESSION_PEERS.csv", all_peer_rows)
    write_csv(RES / f"{pref}N43_SUBMS_TIME_FORENSICS.csv", all_subms_rows)
    write_csv(RES / f"{pref}N43_MIDRES_1S_FORENSICS.csv", all_midres_rows)
    write_csv(
        RES / f"{pref}N43_WIDEBAND_LOOKALIKES.csv",
        all_wb_rows,
        fieldnames=[
            "trigger_id", "star", "freq_mhz", "delta_khz", "on_top4_2nd", "off_top4_max",
            "on_spec_2nd", "off_spec_max", "on_time_pearson_r", "est_drift_hz_s",
            "coarse_alias_rem_mhz", "comb_1mhz_rem_mhz", "drift_twin_off",
        ],
    )
    write_csv(RES / f"{pref}N43_HARMONIC_SPOTS.csv", all_spot_rows)
    sc_cols = ["star", "spacecraft", "horizons_id", "status", "lband_capable", "ra_deg", "dec_deg", "el_deg", "min_sep_deg", "v_los_km_s", "pred_drift_hz_s", "exceeds_p5_gate"]
    write_csv(RES / f"{pref}N43_HORIZONS_SPACECRAFT.csv", [{c: r.get(c, "") for c in sc_cols} for r in all_horizons_rows], fieldnames=sc_cols)
    write_csv(RES / f"{pref}N43_CALIBRATION_BENCHMARK.csv", p6_rows)

    np.savez_compressed(RES / f"{pref}n43_forensic_arrays.npz", **npz_bundle)
    (RES / f"{pref}N43_FORENSIC_SUMMARY.json").write_text(json.dumps(out_sum, indent=2) + "\n", encoding="utf-8")
    print(f"[N43 PRODUCTION DONE] unres_triggers={n_unres_trig}/3, unres_stars={unres_stars}, streamed={total_bytes_streamed/1e9:.2f} GB", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
