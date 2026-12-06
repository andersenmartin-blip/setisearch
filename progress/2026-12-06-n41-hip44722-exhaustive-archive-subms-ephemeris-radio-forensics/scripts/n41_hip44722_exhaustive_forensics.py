#!/usr/bin/env python3
"""Spor N41: Exhaustive BLC1-Grade, Full-Session (53 Peers), Sub-ms (349.5 us),
Wideband (46.88 MHz + 24 Harmonic Spots), 2D NCC Matched-Filter, & JPL Horizons
Spacecraft Radio Forensics of HIP44722 (2293.5640373 MHz, GBT_S, 14.51 pc).

Runs 100% strictly in RAM (zero .h5/.hdf5/.npy/.tmp written to disk), with
prospectively locked thresholds and zero_forced_negatives: true.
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
import sys
import time
import urllib.parse
import urllib.request
from concurrent.futures import ProcessPoolExecutor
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

WS41 = ROOT / "analysis_workspace/work_n41_20261206_hip44722_exhaustive_archive_subms_ephemeris_radio_forensics"
MANIFEST_PATH = ROOT / "inputs_n41_20261206/n41_hip44722_exhaustive_manifest.json"
RES = WS41 / "results"

CHUNK_SIZE = 1048576
COARSE_CENTER_BIN = 524288
EDGE_MASK = 64
DC_MASK_HALF = 16

# Prospectively locked H1-H6 exclusion thresholds
H1_PEER_SPEC_THRESH = 8.0
H1_PEER_TOP4_THRESH = 9.0
H1_PEER_PIX_THRESH = 9.5
H1_MATCH_HALF_KHZ = 0.5
H1_DRIFT_EXTRAP_MAX_HOURS = 3.0
HIP44722_DRIFT_HZ_S = -0.01223

H2_SUBMS_BURST_THRESH = 8.5
H2_SUBMS_FFT_PAIR_THRESH = 9.0
H2_SUBMS_FFT_TOL_HZ = 0.05

H3_LOOKALIKE_SCORE_THRESH = 8.0
H3_LOOKALIKE_PEARSON_MIN = 0.70
H3_MIN_INDEP_LOOKALIKES = 2
H3_EXCLUSION_RADIUS_KHZ = 100.0
H3_NMS_SEP_BINS = 2048

H4_OFF_TOP4_THRESH = 8.5
H4_NCC_THRESH = 0.78

H5_MAX_SEP_DEG = 15.0
H5_DRIFT_TOL_HZ_S = 0.005

# Active 2016 JPL Horizons spacecraft IDs for exhaustive S-band/DSN/telemetry cross-check
SPACECRAFT_LIST = [
    ("SOHO", "-21", True),
    ("STEREO-A", "-234", True),
    ("DSCOVR", "-78", True),
    ("Wind", "-8", True),
    ("ACE", "-92", True),
    ("LRO", "-85", True),
    ("Kepler", "-227", True),
    ("Spitzer", "-79", True),
    ("Juno", "-61", True),
    ("Dawn", "-203", True),
    ("OSIRIS-REx", "-64", True),
    ("MRO", "-74", True),
    ("MAVEN", "-202", True),
    ("MarsOdyssey", "-53", True),
    ("NewHorizons", "-98", True),
    ("Voyager1", "-31", True),
    ("Voyager2", "-32", True),
    ("Cassini", "-82", True),
    ("Gaia", "-139479", True),
    ("Chandra", "-151", True),
    ("Hubble", "-48", True),
    ("Swift", "-208", True),
    ("Fermi", "-207", True),
    ("ISS", "-125544", True),
    ("NuSTAR", "-168", True),
    ("XMM-Newton", "-125989", True),
    ("INTEGRAL", "-198", True),
    ("Rosetta", "-226", True),
    ("Akatsuki", "-5", True),
    ("Hayabusa2", "-37", True),
    ("TraceGasOrbiter", "-143", True),
    ("MMS1", "-95", True),
    ("MMS2", "-96", True),
    ("MMS3", "-97", True),
    ("THEMIS-B", "-192", True),
    ("THEMIS-C", "-193", True),
    ("Geotail", "-142", True),
    ("Cluster-1", "-183", True),
]


class KeepAliveRangeFile(io.RawIOBase):
    def __init__(self, url: str, block_sz: int = 262144) -> None:
        p = urllib.parse.urlparse(url)
        self.scheme = p.scheme or "https"
        self.host = p.netloc
        self.path = p.path + ("?" + p.query if p.query else "")
        self.conn = self._make_conn()
        self.conn.request("HEAD", self.path, headers={"User-Agent": "SETIsearch-N41/1.0"})
        r = self.conn.getresponse()
        r.read()
        if r.status != 200:
            raise IOError(f"HEAD HTTP {r.status} on {url}")
        self.size = int(r.getheader("Content-Length") or 0)
        self.pos = 0
        self.bytes_read = 0
        self._cache: dict[int, bytes] = {}
        self.block_sz = int(block_sz)

    def _make_conn(self):
        return http.client.HTTPConnection(self.host, timeout=45) if self.scheme == "http" else http.client.HTTPSConnection(self.host, timeout=45)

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
                self.conn.request("GET", self.path, headers={"Range": f"bytes={lo}-{hi}", "User-Agent": "SETIsearch-N41/1.0"})
                r = self.conn.getresponse()
                buf = r.read()
                if r.status not in (200, 206):
                    raise IOError(f"HTTP {r.status}")
                self.bytes_read += len(buf)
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
                if len(self._cache) > 48:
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


def zero_mean_pearson(v1: np.ndarray, v2: np.ndarray) -> float:
    x = v1.astype(np.float64) - float(np.mean(v1))
    y = v2.astype(np.float64) - float(np.mean(v2))
    nx, ny = float(np.linalg.norm(x)), float(np.linalg.norm(y))
    if nx <= 1e-12 or ny <= 1e-12:
        return 0.0
    return float(np.dot(x, y) / (nx * ny))


def stream_slice(url: str, c0: int, c1: int, block_sz: int = 262144) -> tuple[np.ndarray, int]:
    for att in range(1, 5):
        rf = KeepAliveRangeFile(url, block_sz=block_sz)
        try:
            with h5py.File(rf, "r") as hf:
                ds = hf["data"]
                if ds.ndim == 3:
                    arr = np.asarray(ds[:, 0, c0:c1], dtype=np.float32)
                else:
                    arr = np.asarray(ds[:, c0:c1], dtype=np.float32)
            return arr, rf.bytes_read
        except Exception as exc:
            if att == 4:
                raise RuntimeError(f"Stream failed {url} [{c0}:{c1}]: {exc}") from exc
            time.sleep(2 * att)
        finally:
            rf.close()
    raise RuntimeError(f"Unreachable stream failure {url}")


def normalize_scan_preserve_persistent(arr: np.ndarray, c0: int, fine_mode: bool = True) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    n_t, n_f = arr.shape
    bad = ~np.all(np.isfinite(arr) & (arr > 0.0), axis=0)
    arr_c = np.where(np.isfinite(arr) & (arr > 0.0), arr, 1.0).astype(np.float32)

    if fine_mode and (n_f // 256) >= 2:
        n_coarse = n_f // 256
        cm = np.median(arr_c[:, : n_coarse * 256].reshape(n_t, n_coarse, 256), axis=2)
        rm = np.median(cm, axis=1, keepdims=True)
        cm = np.where(cm > 0, cm, np.where(rm > 0, rm, 1.0))
        x_fine = np.arange(n_f, dtype=np.float32)
        pos = (x_fine - 127.5) / 256.0
        i0 = np.clip(np.floor(pos).astype(np.int32), 0, n_coarse - 2)
        frac = np.clip(pos - i0, 0.0, 1.0).astype(np.float32)[None, :]
        bp = cm[:, i0] * (1.0 - frac) + cm[:, i0 + 1] * frac
        rel = arr_c / np.where(bp > 0, bp, 1.0) - 1.0
    else:
        mt = np.median(arr_c, axis=1, keepdims=True)
        rel = arr_c / np.where(mt > 0, mt, 1.0) - 1.0

    rel -= np.median(rel, axis=1, keepdims=True)
    if np.any(bad):
        rel[:, bad] = 0.0

    sub_2d = rel[:, :: max(1, n_f // 2048)]
    med_2d = float(np.median(sub_2d))
    sig_2d = max(1e-5, 1.4826 * float(np.median(np.abs(sub_2d - med_2d))))
    z_2d = ((rel - med_2d) / sig_2d).astype(np.float32)
    if np.any(bad):
        z_2d[:, bad] = 0.0

    idx_g = (c0 + np.arange(n_f, dtype=np.int64)) % CHUNK_SIZE
    valid_f = ~bad
    if fine_mode:
        valid_f &= (idx_g >= EDGE_MASK) & (idx_g < (CHUNK_SIZE - EDGE_MASK)) & (np.abs(idx_g - COARSE_CENTER_BIN) > DC_MASK_HALF)

    spec_raw = np.mean(z_2d, axis=0)
    sub_sp = spec_raw[valid_f][:: max(1, int(np.sum(valid_f)) // 1024)] if np.any(valid_f) else spec_raw
    sp_med = float(np.median(sub_sp))
    sp_mad = max(0.05, 1.4826 * float(np.median(np.abs(sub_sp - sp_med))))
    spec_z = np.where(valid_f, (spec_raw - sp_med) / sp_mad, 0.0).astype(np.float32)

    k_top = min(4, max(1, n_t // 4))
    part = np.partition(z_2d, -k_top, axis=0)[-k_top:, :]
    t4_raw = np.sum(part, axis=0) / math.sqrt(float(k_top))
    sub_t4 = t4_raw[valid_f][:: max(1, int(np.sum(valid_f)) // 1024)] if np.any(valid_f) else t4_raw
    t4_med = float(np.median(sub_t4))
    t4_mad = max(0.25, 1.4826 * float(np.median(np.abs(sub_t4 - t4_med))))
    top4_z = np.where(valid_f, (t4_raw - t4_med) / t4_mad, 0.0).astype(np.float32)
    return z_2d, spec_z, top4_z


def window_bounds(hdr: dict, f_mhz: float, half_bins: int) -> tuple[int, int, int]:
    fch1, foff = float(hdr["fch1_mhz"]), float(hdr["foff_mhz"])
    n_ch = int(hdr["shape"][2])
    c_idx = int(round((f_mhz - fch1) / foff))
    c0 = max(0, ((c_idx - half_bins) // 256) * 256)
    c1 = min(n_ch, ((c_idx + half_bins + 255) // 256) * 256)
    return c0, c1, c_idx - c0


# ---------------- H1 WORKER ----------------
def _h1_peer_worker(task: tuple[dict, float, float]) -> dict:
    peer, f_cand, mjd_a1 = task
    hdr = peer["hdf5_header"]
    c0, c1, loc_fix = window_bounds(hdr, f_cand, half_bins=4096)
    try:
        arr, n_bytes = stream_slice(peer["url"], c0, c1, block_sz=262144)
        z_2d, spec_z, top4_z = normalize_scan_preserve_persistent(arr, c0, fine_mode=True)
        df_mhz = abs(float(hdr["foff_mhz"]))
        rad = max(6, int(round((H1_MATCH_HALF_KHZ / 1000.0) / df_mhz)))

        def _meas(loc_b: int) -> tuple[float, float, float]:
            lo = max(0, loc_b - rad)
            hi = min(z_2d.shape[1], loc_b + rad + 1)
            if hi <= lo:
                return 0.0, 0.0, 0.0
            return round(float(np.max(spec_z[lo:hi])), 3), round(float(np.max(top4_z[lo:hi])), 3), round(float(np.max(z_2d[:, lo:hi])), 3)

        f_sp, f_t4, f_px = _meas(loc_fix)
        dt_h = (float(peer["mjd"]) - mjd_a1) * 24.0
        if abs(dt_h) <= H1_DRIFT_EXTRAP_MAX_HOURS:
            f_drift = f_cand + (HIP44722_DRIFT_HZ_S * dt_h * 3600.0) / 1e6
            loc_dr = int(round((f_drift - float(hdr["fch1_mhz"])) / float(hdr["foff_mhz"]))) - c0
            d_sp, d_t4, d_px = _meas(loc_dr)
        else:
            f_drift = f_cand
            d_sp, d_t4, d_px = f_sp, f_t4, f_px

        m_sp = max(f_sp, d_sp)
        m_t4 = max(f_t4, d_t4)
        m_px = max(f_px, d_px)
        excl = (m_sp >= H1_PEER_SPEC_THRESH) or (m_t4 >= H1_PEER_TOP4_THRESH) or (m_px >= H1_PEER_PIX_THRESH)
        return {
            "seq_num": peer["seq_num"],
            "filename": peer["filename"],
            "source_name": peer["source_name"],
            "mjd": round(float(peer["mjd"]), 6),
            "dt_hours": round(dt_h, 3),
            "fixed_spec_z": f_sp,
            "fixed_top4_z": f_t4,
            "fixed_pix_z": f_px,
            "drift_pred_mhz": round(f_drift, 7),
            "drift_top4_z": d_t4,
            "max_spec_z": m_sp,
            "max_top4_z": m_t4,
            "max_pix_z": m_px,
            "exceeds_h1_gate": bool(excl),
            "bytes_streamed": n_bytes,
        }
    except Exception as exc:
        return {
            "seq_num": peer["seq_num"],
            "filename": peer["filename"],
            "source_name": peer["source_name"],
            "mjd": round(float(peer["mjd"]), 6),
            "dt_hours": peer["dt_hours_from_a1"],
            "fixed_spec_z": 0.0,
            "fixed_top4_z": 0.0,
            "fixed_pix_z": 0.0,
            "drift_pred_mhz": f_cand,
            "drift_top4_z": 0.0,
            "max_spec_z": 0.0,
            "max_top4_z": 0.0,
            "max_pix_z": 0.0,
            "exceeds_h1_gate": False,
            "bytes_streamed": 0,
            "error": str(exc),
        }


# ---------------- H2 SUB-MS WORKER ----------------
def _h2_subms_worker(scan: dict) -> dict:
    hdr = scan["hdf5_header"]
    ch_cand = int(scan["ch_cand"])
    n_t = int(hdr["shape"][0])
    n_ch = int(hdr["shape"][2])
    tsamp = float(hdr["tsamp_s"])
    c0 = max(0, ch_cand - 16)
    c1 = min(n_ch, ch_cand + 16)
    cand_rel = ch_cand - c0

    arr, n_bytes = stream_slice(scan["url"], c0, c1, block_sz=524288)
    arr = np.where(np.isfinite(arr) & (arr > 0), arr, 1.0).astype(np.float32)

    # Normalize each channel per 4096-sample block using mean & std
    # (critical: .8.0001.h5 is low-bit quantized integers {1..4} where MAD == 0!)
    blk_sz = 4096
    n_blk = n_t // blk_sz
    n_use = n_blk * blk_sz
    blks = arr[:n_use].reshape(n_blk, blk_sz, c1 - c0)
    mu_b = np.mean(blks, axis=1, keepdims=True)
    sd_b = np.maximum(0.05, np.std(blks, axis=1, keepdims=True))
    z_mat = ((blks - mu_b) / sd_b).reshape(n_use, c1 - c0).astype(np.float32)
    del arr, blks

    # Reference zero-DM broadband template excluding target +/-1 coarse channel
    ref_cols = [j for j in range(c1 - c0) if abs(j - cand_rel) >= 2]
    ref_mean = np.mean(z_mat[:, ref_cols], axis=1)
    z_diff = (z_mat[:, cand_rel] - ref_mean).astype(np.float32)
    z_sub = ((z_diff - float(np.mean(z_diff))) / max(0.05, float(np.std(z_diff)))).astype(np.float32)
    z_raw = z_mat[:, cand_rel].copy()
    del z_mat, z_diff

    # Boxcar matched filter across w in (16, 64, 256) = 5.59..89.5 ms (+ w=1,4 diagnostics)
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

    # Coherent 0.1..89.4 Hz FFT periodicity on 16-sample decimated (5.59 ms) zero-DM subtracted series
    dec = 16
    n_dec = n_use // dec
    ts_dec = z_sub[: n_dec * dec].reshape(n_dec, dec).mean(axis=1)
    ts_dec -= float(np.mean(ts_dec))
    sp_low = np.abs(np.fft.rfft(ts_dec)) ** 2
    freqs_low = np.fft.rfftfreq(n_dec, d=tsamp * dec)
    mask_l = freqs_low >= 0.10
    sp_v = sp_low[mask_l]
    fv = freqs_low[mask_l]
    # Exponential null mean ~= median / ln(2); convert exponential Z-equivalent cleanly
    p_med = max(1e-12, float(np.median(sp_v)))
    lam = math.log(2.0) / p_med
    # Normal equivalent Z from survival prob exp(-lam * p): Z ≈ sqrt(2 * lam * p - ln(2*pi*...))
    ratio_l = sp_v * lam
    pk_l_idx = int(np.argmax(ratio_l))
    r_max_l = float(ratio_l[pk_l_idx])
    fft_low_z = math.sqrt(max(0.0, 2.0 * max(0.0, r_max_l - 0.5))) if r_max_l > 1.0 else 0.0
    fft_low_hz = float(fv[pk_l_idx])

    # High-freq 50..500 Hz segment-averaged Welch PSD (4096 samples = 1.43 s/seg)
    seg_len = 4096
    n_seg = n_use // seg_len
    segs = z_sub[: n_seg * seg_len].reshape(n_seg, seg_len)
    segs = segs - np.mean(segs, axis=1, keepdims=True)
    psd_hi = np.mean(np.abs(np.fft.rfft(segs, axis=1)) ** 2, axis=0)
    f_hi = np.fft.rfftfreq(seg_len, d=tsamp)
    mask_h = (f_hi >= 50.0) & (f_hi <= 500.0)
    ph_v = psd_hi[mask_h]
    fh_v = f_hi[mask_h]
    hm = float(np.median(ph_v))
    hs = max(1e-6, 1.4826 * float(np.median(np.abs(ph_v - hm))))
    zh = (ph_v - hm) / hs
    pk_h_idx = int(np.argmax(zh))
    fft_hi_z = float(zh[pk_h_idx])
    fft_hi_hz = float(fh_v[pk_h_idx])

    # Downsampled 1024-pt zero-DM time envelope & Welch 50..500 Hz trace for plotting
    d_n = 1024
    st_blk = n_use // d_n
    env_max = np.max(z_sub[: d_n * st_blk].reshape(d_n, st_blk), axis=1).astype(np.float32)

    if fft_low_z >= fft_hi_z:
        best_fft_z, best_fft_hz = fft_low_z, fft_low_hz
    else:
        best_fft_z, best_fft_hz = fft_hi_z, fft_hi_hz

    return {
        "summary": {
            "role": scan["role"],
            "on_off": scan["on_off"],
            "mjd": round(float(scan["mjd"]), 6),
            "bytes_streamed": n_bytes,
            "n_samples": n_use,
            "raw_cand_max_z": round(float(np.max(z_raw)), 3),
            "zero_dm_burst_max_z": round(burst_max_all, 3),
            **burst_stats,
            "fft_low_max_z": round(fft_low_z, 3),
            "fft_low_peak_hz": round(fft_low_hz, 4),
            "fft_hi_max_z": round(fft_hi_z, 3),
            "fft_hi_peak_hz": round(fft_hi_hz, 3),
            "best_fft_z": round(best_fft_z, 3),
            "best_fft_hz": round(best_fft_hz, 4),
        },
        "env_1024": env_max,
        "welch_freqs": fh_v.astype(np.float32),
        "welch_z": zh.astype(np.float32),
    }


# ---------------- H3 WIDEBAND CHUNK WORKER ----------------
def _h3_chunk_worker(task: tuple[list[int], dict, np.ndarray, int]) -> dict:
    ci_list, manifest, cand_tvec_on, n_t_ref = task
    scans = manifest["discovery_fine_scans"]
    hdr0 = scans[0]["hdf5_header"]
    fch1, foff = float(hdr0["fch1_mhz"]), float(hdr0["foff_mhz"])
    f_cand = float(manifest["discovery_freq_mhz"])
    wb = manifest["wb_16chunks"]
    wb_c0 = int(wb["wb_c0"])
    mjds = [float(s["mjd"]) for s in scans]

    total_bytes = 0
    chunk_rows = []
    qualifying = []
    n_rfi_peaks = 0

    rfs, hfs, dss = [], [], []
    try:
        for s in scans:
            rf = KeepAliveRangeFile(s["url"], block_sz=1048576)
            rfs.append(rf)
            hf = h5py.File(rf, "r")
            hfs.append(hf)
            dss.append(hf["data"])

        for ci in ci_list:
            sub0 = ci * CHUNK_SIZE
            c_start = wb_c0 + sub0
            c_end = c_start + CHUNK_SIZE
            on_t4_l, off_t4_l, on_sp_l, off_sp_l = [], [], [], []
            on_pix_l, off_pix_l = [], []
            for si in range(6):
                ds = dss[si]
                raw = np.asarray(ds[:n_t_ref, 0, c_start:c_end], dtype=np.float32) if ds.ndim == 3 else np.asarray(ds[:n_t_ref, c_start:c_end], dtype=np.float32)
                z_2d, sp_z, t4_z = normalize_scan_preserve_persistent(raw, c_start, fine_mode=True)
                del raw
                if si in (0, 2, 4):
                    on_t4_l.append(t4_z)
                    on_sp_l.append(sp_z)
                    on_pix_l.append(z_2d)
                else:
                    off_t4_l.append(t4_z)
                    off_sp_l.append(sp_z)
                    off_pix_l.append(z_2d)

            on_t4_sec = np.sort(np.stack(on_t4_l, axis=0), axis=0)[1]
            off_t4_max = np.max(np.stack(off_t4_l, axis=0), axis=0)
            on_sp_sec = np.sort(np.stack(on_sp_l, axis=0), axis=0)[1]
            off_sp_max = np.max(np.stack(off_sp_l, axis=0), axis=0)

            chunk_rows.append((
                ci,
                np.max(on_t4_sec.reshape(256, CHUNK_SIZE // 256), axis=1).astype(np.float32),
                np.max(off_t4_max.reshape(256, CHUNK_SIZE // 256), axis=1).astype(np.float32),
                np.max(on_sp_sec.reshape(256, CHUNK_SIZE // 256), axis=1).astype(np.float32),
                np.max(off_sp_max.reshape(256, CHUNK_SIZE // 256), axis=1).astype(np.float32),
            ))

            hit_score = np.maximum(np.maximum(on_t4_sec, on_sp_sec), off_t4_max)
            cmask = hit_score >= H3_LOOKALIKE_SCORE_THRESH
            if np.any(cmask):
                idxs = np.where(cmask)[0]
                order = idxs[np.argsort(-hit_score[idxs])]
                taken: list[int] = []
                for li in order:
                    li_i = int(li)
                    if any(abs(li_i - t) < H3_NMS_SEP_BINS for t in taken):
                        continue
                    fq = fch1 + foff * (c_start + li_i)
                    df_khz = (fq - f_cand) * 1000.0
                    if abs(df_khz) <= H3_EXCLUSION_RADIUS_KHZ:
                        continue
                    taken.append(li_i)
                    n_rfi_peaks += 1
                    lo_p, hi_p = max(0, li_i - 2), min(CHUNK_SIZE, li_i + 3)
                    pk_segs = [np.max(oz[:, lo_p:hi_p], axis=1) - float(np.mean(np.max(oz[:, lo_p:hi_p], axis=1))) for oz in on_pix_l]
                    r_on = zero_mean_pearson(cand_tvec_on, np.concatenate(pk_segs, axis=0))

                    c_mod_mhz = abs(df_khz) / 1000.0
                    coarse_rem = min(c_mod_mhz % 2.9296875, 2.9296875 - (c_mod_mhz % 2.9296875))
                    comb_rem = min(c_mod_mhz % 1.0, 1.0 - (c_mod_mhz % 1.0))

                    # Check drift rate if strong peak present
                    w_drift = 0.0
                    if float(off_t4_max[li_i]) >= 8.5 or float(on_t4_sec[li_i]) >= 8.5:
                        lo_d, hi_d = max(0, li_i - 48), min(CHUNK_SIZE, li_i + 49)
                        all_t, all_b = [], []
                        for si_i, si_arr_idx in zip((0, 2, 4), (0, 1, 2)):
                            # use 1D max across time
                            prof = np.sum(np.partition(on_pix_l[si_arr_idx][:, lo_d:hi_d], -4, axis=0)[-4:, :], axis=0) / 2.0
                            all_t.append(mjds[si_i] - mjds[0])
                            all_b.append(lo_d + int(np.argmax(prof)))
                        if np.std(all_t) > 0:
                            sl_b, _ = np.polyfit(np.array(all_t), np.array(all_b, dtype=np.float64), 1)
                            w_drift = float(sl_b * foff * 1e6 / 86400.0)

                    drift_twin = (float(off_t4_max[li_i]) >= 8.5) and (abs(w_drift - HIP44722_DRIFT_HZ_S) <= 0.003)
                    is_look = (
                        (r_on >= H3_LOOKALIKE_PEARSON_MIN)
                        or (coarse_rem <= 0.0005)
                        or ((comb_rem <= 0.0002) and (r_on >= 0.45))
                        or drift_twin
                    )
                    if is_look:
                        qualifying.append({
                            "freq_mhz": round(fq, 6),
                            "delta_khz": round(df_khz, 2),
                            "on_top4_2nd": round(float(on_t4_sec[li_i]), 3),
                            "off_top4_max": round(float(off_t4_max[li_i]), 3),
                            "on_spec_2nd": round(float(on_sp_sec[li_i]), 3),
                            "off_spec_max": round(float(off_sp_max[li_i]), 3),
                            "on_time_pearson_r": round(r_on, 3),
                            "est_drift_hz_s": round(w_drift, 5),
                            "coarse_alias_rem_mhz": round(coarse_rem, 5),
                            "comb_1mhz_rem_mhz": round(comb_rem, 5),
                            "drift_twin_off": bool(drift_twin),
                        })
                    if len(taken) >= 32:
                        break
            del on_pix_l, off_pix_l, on_t4_l, off_t4_l, on_sp_l, off_sp_l
            gc.collect()
    finally:
        for hf in hfs:
            try:
                hf.close()
            except Exception:
                pass
        for rf in rfs:
            total_bytes += rf.bytes_read
            try:
                rf.close()
            except Exception:
                pass

    return {"chunks": chunk_rows, "qualifying": qualifying, "n_rfi_peaks": n_rfi_peaks, "bytes": total_bytes}


def _h3_harmonic_spot_worker(task: tuple[dict, list[dict], np.ndarray, int]) -> dict:
    spot, scans, cand_tvec_on, n_t_ref = task
    f_sp = float(spot["freq_mhz"])
    hdr0 = scans[0]["hdf5_header"]
    c0, c1, _ = window_bounds(hdr0, f_sp, half_bins=16384)
    on_t4_l, off_t4_l, on_pix_l = [], [], []
    n_bytes = 0
    try:
        for si, s in enumerate(scans):
            arr, nb = stream_slice(s["url"], c0, c1, block_sz=262144)
            n_bytes += nb
            z_2d, _, t4_z = normalize_scan_preserve_persistent(arr[:n_t_ref], c0, fine_mode=True)
            if si in (0, 2, 4):
                on_t4_l.append(t4_z)
                on_pix_l.append(z_2d)
            else:
                off_t4_l.append(t4_z)
        on_t4_sec = np.sort(np.stack(on_t4_l, axis=0), axis=0)[1]
        off_t4_max = np.max(np.stack(off_t4_l, axis=0), axis=0)
        pk_bin = int(np.argmax(np.maximum(on_t4_sec, off_t4_max)))
        lo_p, hi_p = max(0, pk_bin - 2), min(on_t4_sec.shape[0], pk_bin + 3)
        pk_segs = [np.max(oz[:, lo_p:hi_p], axis=1) - float(np.mean(np.max(oz[:, lo_p:hi_p], axis=1))) for oz in on_pix_l]
        r_on = zero_mean_pearson(cand_tvec_on, np.concatenate(pk_segs, axis=0))
        on_pk = float(np.max(on_t4_sec))
        off_pk = float(np.max(off_t4_max))
        is_match = (max(on_pk, off_pk) >= H3_LOOKALIKE_SCORE_THRESH) and (r_on >= H3_LOOKALIKE_PEARSON_MIN)
        return {
            "label": spot["label"],
            "target_freq_mhz": f_sp,
            "on_top4_2nd_max": round(on_pk, 3),
            "off_top4_max": round(off_pk, 3),
            "on_time_pearson_r": round(r_on, 3),
            "qualifies_lookalike": bool(is_match),
            "bytes_streamed": n_bytes,
        }
    except Exception as exc:
        return {
            "label": spot["label"],
            "target_freq_mhz": f_sp,
            "on_top4_2nd_max": 0.0,
            "off_top4_max": 0.0,
            "on_time_pearson_r": 0.0,
            "qualifies_lookalike": False,
            "bytes_streamed": n_bytes,
            "error": str(exc),
        }


# ---------------- H4 2D NCC & SIDEBAND ----------------
def run_h4_2d_ncc_and_sideband(manifest: dict, disc_slices: list[tuple[np.ndarray, np.ndarray, np.ndarray]], slice_c0: int, n_t_ref: int) -> dict:
    scans = manifest["discovery_fine_scans"]
    hdr0 = scans[0]["hdf5_header"]
    fch1, foff = float(hdr0["fch1_mhz"]), float(hdr0["foff_mhz"])
    f_cand = float(manifest["discovery_freq_mhz"])
    cand_loc = int(round((f_cand - fch1) / foff)) - slice_c0

    # Extract 16x9 template from A1 around candidate peak (lo_s..hi_s)
    z_a1, sp_a1, t4_a1 = disc_slices[0]
    a1_pk = cand_loc - 30 + int(np.argmax(t4_a1[cand_loc - 30 : cand_loc + 31]))
    tpl = z_a1[:n_t_ref, a1_pk - 4 : a1_pk + 5].astype(np.float64)
    tpl_zm = tpl - float(np.mean(tpl))
    tpl_norm = float(np.linalg.norm(tpl_zm))

    # Sliding 2D NCC across +-25 kHz (9216 bins half-width) in B1, C1, D1
    # disc_slices covers +-16384 bins (~+-45.8 kHz), so +-9216 bins fits cleanly inside!
    half_25 = 9216
    w_lo = max(4, cand_loc - half_25)
    w_hi = min(z_a1.shape[1] - 4, cand_loc + half_25)
    tw = 9
    hw = 4
    n_pix = n_t_ref * tw
    mean_tpl = float(np.mean(tpl_zm))  # ~0

    off_ncc_rows = []
    excluded_h4 = False
    for si in (1, 3, 5):
        z_off, _, t4_off = disc_slices[si]
        sub = z_off[:n_t_ref, w_lo - hw : w_hi + hw].astype(np.float64)
        n_pos = w_hi - w_lo
        best_ncc = -1.0
        best_pos = 0
        # Vectorized sliding dot-product & window norm using column cumulative sums
        s1 = np.zeros(sub.shape[1] + 1, dtype=np.float64)
        s2 = np.zeros(sub.shape[1] + 1, dtype=np.float64)
        s1[1:] = np.cumsum(np.sum(sub, axis=0))
        s2[1:] = np.cumsum(np.sum(sub * sub, axis=0))
        win_sum = s1[tw : tw + n_pos] - s1[:n_pos]
        win_sq = s2[tw : tw + n_pos] - s2[:n_pos]
        # Cross-correlation dot product across 9 columns: sum_{c=0..8} np.sum(sub[:, i+c] * tpl_zm[:, c])
        dot = np.zeros(n_pos, dtype=np.float64)
        for col_i in range(tw):
            dot += tpl_zm[:, col_i] @ sub[:, col_i : col_i + n_pos]
        var = np.maximum(1e-9, win_sq - (win_sum * win_sum) / float(n_pix))
        ncc_arr = dot / (tpl_norm * np.sqrt(var))
        best_idx = int(np.argmax(ncc_arr))
        best_ncc = float(ncc_arr[best_idx])
        best_pos = w_lo + best_idx
        t4_at_ncc = float(t4_off[best_pos])
        max_t4_25 = float(np.max(t4_off[w_lo:w_hi]))
        # Check whether ANY bin in +-25 kHz passes BOTH top4 >= 8.5 and NCC >= 0.78
        t4_seg = t4_off[w_lo:w_hi]
        joint_hit = bool(np.any((t4_seg >= H4_OFF_TOP4_THRESH) & (ncc_arr >= H4_NCC_THRESH)))
        if joint_hit:
            excluded_h4 = True
        off_ncc_rows.append({
            "role": scans[si]["role"],
            "max_2d_ncc": round(best_ncc, 3),
            "ncc_peak_freq_mhz": round(fch1 + foff * (slice_c0 + best_pos), 7),
            "top4_at_max_ncc": round(t4_at_ncc, 3),
            "max_top4_within_25khz": round(max_t4_25, 3),
            "joint_exceeds_h4": joint_hit,
        })

    # Also measure the secondary +13 Hz feature visible in A1 (bins corresponding to +8..+18 Hz relative to f_cand)
    # Note foff < 0: +13 Hz means df_hz in [+8, +18] -> bin offset -(8..18)/2.794 = [-6, -2] bins
    df_hz = abs(foff) * 1e6
    b_lo_13 = cand_loc - int(round(18.0 / df_hz))
    b_hi_13 = cand_loc - int(round(8.0 / df_hz)) + 1
    sb_rows = []
    for si, s in enumerate(scans):
        z_s, sp_s, t4_s = disc_slices[si]
        sb_rows.append({
            "role": s["role"],
            "on_off": s["on_off"],
            "sideband_13hz_top4_z": round(float(np.max(t4_s[b_lo_13:b_hi_13])), 3),
            "sideband_13hz_spec_z": round(float(np.max(sp_s[b_lo_13:b_hi_13])), 3),
            "sideband_13hz_pix_z": round(float(np.max(z_s[:n_t_ref, b_lo_13:b_hi_13])), 3),
        })

    return {
        "window_khz": 50.0,
        "excluded_by_h4": excluded_h4,
        "off_scans_2d_ncc": off_ncc_rows,
        "sideband_plus13hz": sb_rows,
    }


# ---------------- H5 JPL HORIZONS EPHEMERIS & EARTH DRIFT ----------------
def run_h5_horizons_ephemeris(manifest: dict, dry_run: bool = False) -> dict:
    ra_t = float(manifest["ra_deg"])
    dec_t = float(manifest["dec_deg"])
    f0_hz = float(manifest["discovery_freq_mhz"]) * 1e6
    c_ms = 299792458.0

    # Sidereal Earth rotational Doppler drift at GBT (lat=38.43312 deg) targeting HIP44722 (MJD 57660.6386)
    # Using standard topocentric max & exact hour angle rotation at A1 UTC=2016-09-29 15:19:35
    lat_rad = math.radians(38.43312)
    lon_deg = -79.83983
    omega_e = 7.2921150e-5
    r_e = 6371000.0
    # GMST on MJD 57660.6386
    d_ut = 57660.6386 - 51544.5
    gmst_deg = (280.46061837 + 360.98564736629 * d_ut) % 360.0
    lst_deg = (gmst_deg + lon_deg) % 360.0
    ha_rad = math.radians(lst_deg - ra_t)
    # v_rot_los = -omega_E * R_E * cos(lat) * cos(dec) * sin(HA)
    # dv_rot_los/dt = -omega_E^2 * R_E * cos(lat) * cos(dec) * cos(HA)
    # For Earth/geo drift relative to tracked star:
    acc_los = -(omega_e ** 2) * r_e * math.cos(lat_rad) * math.cos(math.radians(dec_t)) * math.cos(ha_rad)
    sidereal_drift_hz_s = -(f0_hz / c_ms) * acc_los

    #OFF targets B1/C1/D1 approx coords from discovery_fine_scans
    off_coords = []
    for s in manifest["discovery_fine_scans"]:
        if s["on_off"] == "OFF":
            off_coords.append((s["role"], float(s.get("ra_deg", ra_t)), float(s.get("dec_deg", dec_t))))

    def _ang_sep(ra1_d: float, dec1_d: float, ra2_d: float, dec2_d: float) -> float:
        r1, d1, r2, d2 = map(math.radians, (ra1_d, dec1_d, ra2_d, dec2_d))
        cs = max(-1.0, min(1.0, math.sin(d1) * math.sin(d2) + math.cos(d1) * math.cos(d2) * math.cos(r1 - r2)))
        return math.degrees(math.acos(cs))

    sc_list = SPACECRAFT_LIST[:10] if dry_run else SPACECRAFT_LIST
    rows = []
    excluded_h5 = False
    for name, cmd, sband_cap in sc_list:
        params = {
            "format": "json",
            "COMMAND": f"'{cmd}'",
            "OBJ_DATA": "NO",
            "MAKE_EPHEM": "YES",
            "EPHEM_TYPE": "OBSERVER",
            "CENTER": "'coord@399'",
            "COORD_TYPE": "GEODETIC",
            "SITE_COORD": "'-79.83983,38.43312,0.8074'",
            "START_TIME": "'2016-09-29 15:15'",
            "STOP_TIME": "'2016-09-29 15:50'",
            "STEP_SIZE": "'5m'",
            "QUANTITIES": "'1,4,20'",
            "ANG_FORMAT": "DEG",
        }
        url = "https://ssd.jpl.nasa.gov/api/horizons.api?" + urllib.parse.urlencode(params)
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "SETIsearch-N41/1.0"})
            with urllib.request.urlopen(req, timeout=18) as r:
                res = json.loads(r.read().decode("utf-8")).get("result", "")
            in_ep = False
            ep_rows = []
            for line in res.splitlines():
                if line.startswith("$$SOE"):
                    in_ep = True
                    continue
                if line.startswith("$$EOE"):
                    break
                if in_ep and line.strip():
                    ep_rows.append(line.strip())
            if not ep_rows:
                rows.append({"spacecraft": name, "horizons_id": cmd, "status": "NO_EPHEM"})
                continue
            p0, p1 = ep_rows[0].split(), ep_rows[-1].split()
            ra_sc, dec_sc = float(p0[-6]), float(p0[-5])
            el_deg = float(p0[-3])
            v0, v1 = float(p0[-1]), float(p1[-1])
            df_dt = -(f0_hz / c_ms) * ((v1 - v0) * 1000.0 / 2100.0)
            sep_h44 = _ang_sep(ra_t, dec_t, ra_sc, dec_sc)
            sep_offs = [_ang_sep(ox, oy, ra_sc, dec_sc) for _, ox, oy in off_coords]
            min_off_sep = min(sep_offs) if sep_offs else 180.0
            hit = sband_cap and (el_deg > 0.0) and (sep_h44 <= H5_MAX_SEP_DEG) and (sep_h44 < min_off_sep) and (abs(df_dt - HIP44722_DRIFT_HZ_S) <= H5_DRIFT_TOL_HZ_S)
            if hit:
                excluded_h5 = True
            rows.append({
                "spacecraft": name,
                "horizons_id": cmd,
                "status": "OK",
                "sband_capable": sband_cap,
                "ra_deg": round(ra_sc, 3),
                "dec_deg": round(dec_sc, 3),
                "el_deg": round(el_deg, 2),
                "sep_hip44722_deg": round(sep_h44, 2),
                "min_sep_off_deg": round(min_off_sep, 2),
                "v_los_km_s": round(v0, 3),
                "pred_drift_hz_s": round(df_dt, 5),
                "exceeds_h5_gate": bool(hit),
            })
        except Exception as exc:
            rows.append({"spacecraft": name, "horizons_id": cmd, "status": "ERR", "error": str(exc)})

    ok_rows = [r for r in rows if r.get("status") == "OK"]
    above_hor = [r for r in ok_rows if r.get("el_deg", -90.0) > 0.0]
    min_sep_above = min((r["sep_hip44722_deg"] for r in above_hor), default=180.0)
    return {
        "spacecraft_queried": len(rows),
        "spacecraft_resolved": len(ok_rows),
        "spacecraft_above_horizon": len(above_hor),
        "min_sep_deg_above_horizon": round(min_sep_above, 2),
        "sidereal_earth_rot_drift_hz_s": round(sidereal_drift_hz_s, 5),
        "excluded_by_h5": excluded_h5,
        "spacecraft": rows,
    }


# ---------------- H6 CALIBRATION ----------------
def _zscore_tile(z_raw: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    n_t, n_f = z_raw.shape
    sub_2d = z_raw[:, :: max(1, n_f // 512)]
    med_2d = float(np.median(sub_2d))
    sig_2d = max(1e-5, 1.4826 * float(np.median(np.abs(sub_2d - med_2d))))
    z_2d = ((z_raw - med_2d) / sig_2d).astype(np.float32)

    spec_raw = np.mean(z_2d, axis=0)
    sub_sp = spec_raw[:: max(1, n_f // 512)]
    sp_med = float(np.median(sub_sp))
    sp_mad = max(0.05, 1.4826 * float(np.median(np.abs(sub_sp - sp_med))))
    spec_z = ((spec_raw - sp_med) / sp_mad).astype(np.float32)

    k_top = min(4, max(1, n_t // 4))
    t4_raw = np.sum(np.partition(z_2d, -k_top, axis=0)[-k_top:, :], axis=0) / math.sqrt(float(k_top))
    sub_t4 = t4_raw[:: max(1, n_f // 512)]
    t4_med = float(np.median(sub_t4))
    t4_mad = max(0.25, 1.4826 * float(np.median(np.abs(sub_t4 - t4_med))))
    top4_z = ((t4_raw - t4_med) / t4_mad).astype(np.float32)
    return z_2d, spec_z, top4_z


def run_h6_calibration(quiet_tiles: list[np.ndarray], n_per_class: int, seed: int) -> tuple[dict, list[dict]]:
    rng = np.random.default_rng(seed)
    n_t, n_f = quiet_tiles[0].shape[0], quiet_tiles[0].shape[1]
    u = np.linspace(-0.5, 0.5, n_t, dtype=np.float32)
    cols = np.arange(n_f, dtype=np.float32)[None, :]
    win_f2_half = 180

    rows = []
    false_excl = 0
    rec_sig = 0
    null_trig = 0

    for cls_name in ("ON_ONLY_SKY_G4", "NULL_QUIET_NOISE"):
        for tr in range(n_per_class):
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

            # Check H1 noise max across random window + H3 Pearson false lookalike + H4 NCC false match
            alt_bin = ((inj_bin + 1400) % (n_f - 400)) + 200
            z_alt, sp_alt, t4_alt = scored[1]
            alo, ahi = max(0, alt_bin - win_f2_half), min(n_f, alt_bin + win_f2_half + 1)
            h1_sp, h1_t4, h1_px = float(np.max(sp_alt[alo:ahi])), float(np.max(t4_alt[alo:ahi])), float(np.max(z_alt[:, alo:ahi]))
            h1_excl = (h1_sp >= H1_PEER_SPEC_THRESH) or (h1_t4 >= H1_PEER_TOP4_THRESH) or (h1_px >= H1_PEER_PIX_THRESH)

            cand_segs = [np.max(scored[si][0][:, pb - 2 : pb + 3], axis=1) - float(np.mean(np.max(scored[si][0][:, pb - 2 : pb + 3], axis=1))) for si, pb in zip((0, 2, 4), on_bins)]
            cand_tv = np.concatenate(cand_segs, axis=0)
            n_f3 = 0
            for _ in range(10):
                rb = int(rng.integers(50, n_f - 50))
                if abs(rb - inj_bin) < 250:
                    continue
                rv = np.concatenate([np.max(scored[si][0][:, rb - 2 : rb + 3], axis=1) - float(np.mean(np.max(scored[si][0][:, rb - 2 : rb + 3], axis=1))) for si in (0, 2, 4)], axis=0)
                if zero_mean_pearson(cand_tv, rv) >= H3_LOOKALIKE_PEARSON_MIN:
                    n_f3 += 1
            h3_excl = n_f3 >= H3_MIN_INDEP_LOOKALIKES

            # H4 2D NCC false-exclusion test between A1 injected template and B1 off window
            tpl = scored[0][0][:, on_bins[0] - 4 : on_bins[0] + 5].astype(np.float64)
            tpl_zm = tpl - float(np.mean(tpl))
            tn = max(1e-9, float(np.linalg.norm(tpl_zm)))
            b_seg = scored[1][0][:, inj_bin - 4 : inj_bin + 5].astype(np.float64)
            b_zm = b_seg - float(np.mean(b_seg))
            ncc_v = float(np.sum(tpl_zm * b_zm) / (tn * max(1e-9, float(np.linalg.norm(b_zm)))))
            h4_excl = (max_off_t4 >= H4_OFF_TOP4_THRESH) and (ncc_v >= H4_NCC_THRESH)

            any_excl = h1_excl or h3_excl or h4_excl
            if cls_name == "ON_ONLY_SKY_G4":
                if det and not any_excl:
                    rec_sig += 1
                if any_excl:
                    false_excl += 1
            else:
                if det:
                    null_trig += 1
            rows.append({
                "trial_id": f"{cls_name}_{tr:03d}", "class": cls_name,
                "on_top4_2nd": round(on_2nd, 3), "off_top4_max": round(max_off_t4, 3),
                "h1_noise_pix_max": round(h1_px, 3), "h3_noise_matches": n_f3, "h4_ncc": round(ncc_v, 3),
                "g4_detected": int(det), "falsely_excluded": int(any_excl),
            })

    summary = {
        "trials_total": 2 * n_per_class,
        "signal_trials": n_per_class,
        "null_trials": n_per_class,
        "signal_recovery_pct": round(100.0 * rec_sig / float(n_per_class), 4),
        "false_exclusion_count": false_excl,
        "false_exclusion_rate_pct": round(100.0 * false_excl / float(n_per_class), 4),
        "null_false_trigger_pct": round(100.0 * null_trig / float(n_per_class), 4),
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
    ap = argparse.ArgumentParser(description="Spor N41: Exhaustive forensics of HIP44722 (2293.564 MHz)")
    ap.add_argument("--dry-run", action="store_true", help="Fast dry-run before blind lock")
    ap.add_argument("--output-prefix", default="", help="Optional output prefix (e.g. dry_)")
    args = ap.parse_args()

    t_start = time.time()
    RES.mkdir(parents=True, exist_ok=True)
    man = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    f_cand = float(man["discovery_freq_mhz"])
    scans = man["discovery_fine_scans"]
    hdr0 = scans[0]["hdf5_header"]
    mjd_a1 = float(scans[0]["mjd"])

    print(f"[N41] Starting exhaustive HIP44722 ({f_cand:.7f} MHz) mode={'DRY_RUN' if args.dry_run else 'PRODUCTION'}...", flush=True)

    # 0. Stream discovery fine slices (+-45.8 kHz, covering +-25 kHz H4 & quiet calibration tiles)
    c0, c1, _ = window_bounds(hdr0, f_cand, half_bins=16384)
    disc_slices = []
    disc_bytes = 0
    for s in scans:
        arr, nb = stream_slice(s["url"], c0, c1, block_sz=262144)
        disc_bytes += nb
        disc_slices.append(normalize_scan_preserve_persistent(arr, c0, fine_mode=True))
    n_t_ref = min(z.shape[0] for (z, _, _) in disc_slices)
    cand_loc = int(round((f_cand - float(hdr0["fch1_mhz"])) / float(hdr0["foff_mhz"]))) - c0

    cand_segs = []
    for si in (0, 2, 4):
        z_s, _, t4_s = disc_slices[si]
        pk = cand_loc - 30 + int(np.argmax(t4_s[cand_loc - 30 : cand_loc + 31]))
        v = np.max(z_s[:n_t_ref, pk - 2 : pk + 3], axis=1)
        cand_segs.append(v - float(np.mean(v)))
    cand_tvec_on = np.concatenate(cand_segs, axis=0)
    quiet_tiles = [z[:n_t_ref, 256:4352].copy() for (z, _, _) in disc_slices]
    trig_zoom = np.stack([z[:n_t_ref, max(0, cand_loc - 64) : min(z.shape[1], cand_loc + 64)] for (z, _, _) in disc_slices], axis=0).astype(np.float32)

    # H1: Full session sweep (all 53 non-HIP44722 peers; 5 in dry-run)
    peers = man["session_all_peers"][:5] if args.dry_run else man["session_all_peers"]
    with ProcessPoolExecutor(max_workers=4) as ex:
        h1_rows = list(ex.map(_h1_peer_worker, [(p, f_cand, mjd_a1) for p in peers]))
    h1_bytes = sum(int(r.get("bytes_streamed", 0)) for r in h1_rows)
    h1_excl = any(bool(r["exceeds_h1_gate"]) for r in h1_rows)
    h1_max_t4 = max((float(r["max_top4_z"]) for r in h1_rows), default=0.0)
    h1_max_sp = max((float(r["max_spec_z"]) for r in h1_rows), default=0.0)
    print(f"  [H1 Session Peers] n={len(h1_rows)}, max_top4={h1_max_t4:.3f}, max_spec={h1_max_sp:.3f}, excluded={h1_excl}", flush=True)

    # H2: Sub-ms 349.5 us (.8.0001.h5) forensics across A1..D1 (2 in dry-run, 6 in production)
    subms_list = man["subms_8_0001_scans"][:2] if args.dry_run else man["subms_8_0001_scans"]
    with ProcessPoolExecutor(max_workers=3) as ex:
        h2_res = list(ex.map(_h2_subms_worker, subms_list))
    h2_rows = [r["summary"] for r in h2_res]
    h2_bytes = sum(int(r["bytes_streamed"]) for r in h2_rows)
    on_sub = [r for r in h2_rows if r["on_off"] == "ON"]
    off_sub = [r for r in h2_rows if r["on_off"] == "OFF"]
    on_burst_max = max((r["zero_dm_burst_max_z"] for r in on_sub), default=0.0)
    off_burst_max = max((r["zero_dm_burst_max_z"] for r in off_sub), default=0.0)
    # Check ON+OFF FFT coincidence within tol
    fft_pair_hit = False
    for r_on in on_sub:
        for r_off in off_sub:
            if abs(r_on["fft_low_peak_hz"] - r_off["fft_low_peak_hz"]) <= H2_SUBMS_FFT_TOL_HZ and min(r_on["fft_low_max_z"], r_off["fft_low_max_z"]) >= H2_SUBMS_FFT_PAIR_THRESH:
                fft_pair_hit = True
            if abs(r_on["fft_hi_peak_hz"] - r_off["fft_hi_peak_hz"]) <= 1.0 and min(r_on["fft_hi_max_z"], r_off["fft_hi_max_z"]) >= H2_SUBMS_FFT_PAIR_THRESH:
                fft_pair_hit = True
    excluded_h2 = ((on_burst_max >= H2_SUBMS_BURST_THRESH) and (off_burst_max >= H2_SUBMS_BURST_THRESH)) or fft_pair_hit
    print(f"  [H2 Sub-ms 349.5us] n={len(h2_rows)}, on_burst_max={on_burst_max:.2f}, off_burst_max={off_burst_max:.2f}, fft_pair={fft_pair_hit}, excluded={excluded_h2}", flush=True)

    # H3: Extended 46.88 MHz (16 coarse chunks) + 24 harmonic/LO spots + L-band 57515 check
    wb_n = int(man["wb_16chunks"]["wb_n_chunks"])
    ci_all = [7, 8] if args.dry_run else list(range(wb_n))
    n_w = min(4, len(ci_all))
    groups = [ci_all[i::n_w] for i in range(n_w)]
    with ProcessPoolExecutor(max_workers=n_w) as ex:
        wb_parts = list(ex.map(_h3_chunk_worker, [(g, man, cand_tvec_on, n_t_ref) for g in groups]))
    all_chunk_rows = sorted([cr for p in wb_parts for cr in p["chunks"]], key=lambda x: x[0])
    wb_overview = np.stack([
        np.concatenate([c[1] for c in all_chunk_rows]),
        np.concatenate([c[2] for c in all_chunk_rows]),
        np.concatenate([c[3] for c in all_chunk_rows]),
        np.concatenate([c[4] for c in all_chunk_rows]),
    ], axis=0).astype(np.float32)
    qualifying_wb = sorted([q for p in wb_parts for q in p["qualifying"]], key=lambda d: (d["on_time_pearson_r"], max(d["on_top4_2nd"], d["off_top4_max"])), reverse=True)
    n_rfi_peaks = sum(int(p["n_rfi_peaks"]) for p in wb_parts)
    wb_bytes = sum(int(p["bytes"]) for p in wb_parts)

    spots = man["harmonic_spots"][:4] if args.dry_run else man["harmonic_spots"]
    with ProcessPoolExecutor(max_workers=4) as ex:
        spot_rows = list(ex.map(_h3_harmonic_spot_worker, [(sp, scans, cand_tvec_on, n_t_ref) for sp in spots]))
    spot_bytes = sum(int(r.get("bytes_streamed", 0)) for r in spot_rows)
    spot_qual = [r for r in spot_rows if r.get("qualifies_lookalike")]

    # Cross-band L-band 57515 IF channel check (exact same global_ch index ~182.27M in AGBT16A L-band)
    lband_check = {"checked": False}
    if man.get("lband_epoch_scans"):
        lb = man["lband_epoch_scans"][0]
        lb_hdr = lb["hdf5_header"]
        cand_gch = int(man["wb_16chunks"]["cand_global_idx"])
        if cand_gch + 16384 < int(lb_hdr["shape"][2]):
            try:
                lc0 = max(0, ((cand_gch - 8192) // 256) * 256)
                lc1 = min(int(lb_hdr["shape"][2]), ((cand_gch + 8192 + 255) // 256) * 256)
                larr, lnb = stream_slice(lb["url"], lc0, lc1, block_sz=262144)
                lz, lsp, lt4 = normalize_scan_preserve_persistent(larr, lc0, fine_mode=True)
                l_loc = cand_gch - lc0
                lband_check = {
                    "checked": True,
                    "mjd": round(float(lb["mjd"]), 6),
                    "if_global_ch": cand_gch,
                    "lband_freq_at_same_if_mhz": round(float(lb_hdr["fch1_mhz"]) + float(lb_hdr["foff_mhz"]) * cand_gch, 6),
                    "if_top4_z": round(float(np.max(lt4[max(0, l_loc - 32) : l_loc + 33])), 3),
                    "if_spec_z": round(float(np.max(lsp[max(0, l_loc - 32) : l_loc + 33])), 3),
                    "bytes_streamed": lnb,
                }
            except Exception as exc:
                lband_check = {"checked": False, "error": str(exc)}

    tot_lookalikes = len(qualifying_wb) + len(spot_qual)
    excluded_h3 = tot_lookalikes >= H3_MIN_INDEP_LOOKALIKES
    bw_mhz = round(len(ci_all) * CHUNK_SIZE * abs(float(hdr0["foff_mhz"])), 3)
    print(f"  [H3 Wideband & Harmonics] {bw_mhz:.2f} MHz, rfi_peaks={n_rfi_peaks}, wb_lookalikes={len(qualifying_wb)}, spot_lookalikes={len(spot_qual)}, excluded={excluded_h3}", flush=True)

    # H4: 2D NCC across +-25 kHz + +13 Hz sideband
    h4 = run_h4_2d_ncc_and_sideband(man, disc_slices, c0, n_t_ref)
    print(f"  [H4 2D NCC +-25kHz] max_off_ncc={max(r['max_2d_ncc'] for r in h4['off_scans_2d_ncc']):.3f}, excluded={h4['excluded_by_h4']}", flush=True)

    # H5: JPL Horizons active 2016 spacecraft ephemerides
    h5 = run_h5_horizons_ephemeris(man, dry_run=args.dry_run)
    print(f"  [H5 JPL Horizons] resolved={h5['spacecraft_resolved']}/{h5['spacecraft_queried']}, above_hor={h5['spacecraft_above_horizon']}, min_sep={h5['min_sep_deg_above_horizon']} deg, sidereal={h5['sidereal_earth_rot_drift_hz_s']} Hz/s, excluded={h5['excluded_by_h5']}", flush=True)

    # H6: 1,000-trial median/MAD calibration
    n_cal = 50 if args.dry_run else 500
    h6_sum, h6_rows = run_h6_calibration(quiet_tiles, n_per_class=n_cal, seed=2026120641)
    print(f"  [H6 Calibration] {h6_sum['trials_total']} trials: recall={h6_sum['signal_recovery_pct']:.2f}%, false_excl={h6_sum['false_exclusion_rate_pct']:.2f}% ({h6_sum['false_exclusion_count']}/{n_cal}), null_fpr={h6_sum['null_false_trigger_pct']:.2f}%", flush=True)

    exclusion_reasons = []
    if h1_excl:
        exclusion_reasons.append(f"H1_FULL_SESSION_PEER_RFI(top4={h1_max_t4:.2f},spec={h1_max_sp:.2f})")
    if excluded_h2:
        exclusion_reasons.append(f"H2_SUBMS_PERIODIC_OR_BURST_RFI(on={on_burst_max:.2f},off={off_burst_max:.2f},fft={fft_pair_hit})")
    if excluded_h3:
        exclusion_reasons.append(f"H3_WIDEBAND_OR_HARMONIC_LOOKALIKES(n={tot_lookalikes})")
    if h4["excluded_by_h4"]:
        exclusion_reasons.append("H4_2D_NCC_FREQUENCY_HOP_OFF_RFI")
    if h5["excluded_by_h5"]:
        exclusion_reasons.append("H5_JPL_HORIZONS_SPACECRAFT_MATCH")

    if exclusion_reasons:
        verdict = "RESOLVED_PROVEN_RFI"
        unresolved = 0
    else:
        verdict = "UNRESOLVED_ETI_CANDIDATE"
        unresolved = 1

    tot_bytes = disc_bytes + h1_bytes + h2_bytes + wb_bytes + spot_bytes + int(lband_check.get("bytes_streamed", 0))
    out_sum = {
        "campaign": "SPOR_N41_HIP44722_EXHAUSTIVE_ARCHIVE_FULLSESSION_SUBMS_EPHEMERIS_FORENSICS",
        "mode": "DRY_RUN" if args.dry_run else "PRODUCTION",
        "completed_utc": datetime.now(timezone.utc).isoformat(),
        "elapsed_s": round(time.time() - t_start, 2),
        "star": "HIP44722",
        "band_family": "GBT_S",
        "freq_mhz": f_cand,
        "dist_pc": float(man["dist_pc"]),
        "verdict": verdict,
        "unresolved_eti": unresolved,
        "zero_forced_negatives": True,
        "exclusion_reasons": exclusion_reasons,
        "total_bytes_streamed": tot_bytes,
        "h1_session_peers": {"n_peers": len(h1_rows), "max_top4_z": h1_max_t4, "max_spec_z": h1_max_sp, "excluded_by_h1": h1_excl, "peers": h1_rows},
        "h2_subms_349us": {"n_scans": len(h2_rows), "on_burst_max": round(on_burst_max, 3), "off_burst_max": round(off_burst_max, 3), "fft_pair_match": fft_pair_hit, "excluded_by_h2": excluded_h2, "scans": h2_rows},
        "h3_wideband_and_harmonics": {"wb_bandwidth_mhz": bw_mhz, "n_chunks": len(ci_all), "n_rfi_peaks": n_rfi_peaks, "n_wb_lookalikes": len(qualifying_wb), "n_spot_lookalikes": len(spot_qual), "excluded_by_h3": excluded_h3, "top_lookalikes": qualifying_wb[:15], "harmonic_spots": spot_rows, "lband_if_check": lband_check},
        "h4_2d_ncc_and_sideband": h4,
        "h5_horizons_spacecraft": h5,
        "calibration": h6_sum,
    }

    if args.dry_run:
        p = RES / f"{args.output_prefix}N41_DRYRUN_SUMMARY.json"
        p.write_text(json.dumps(out_sum, indent=2) + "\n", encoding="utf-8")
        print(f"[N41 DRY-RUN DONE] {p}", flush=True)
        return 0

    pref = args.output_prefix
    write_csv(RES / f"{pref}N41_SESSION53_PEERS.csv", h1_rows)
    write_csv(RES / f"{pref}N41_SUBMS_TIME_FORENSICS.csv", h2_rows)
    write_csv(RES / f"{pref}N41_WIDEBAND_LOOKALIKES.csv", qualifying_wb, fieldnames=["freq_mhz", "delta_khz", "on_top4_2nd", "off_top4_max", "on_spec_2nd", "off_spec_max", "on_time_pearson_r", "est_drift_hz_s", "coarse_alias_rem_mhz", "comb_1mhz_rem_mhz", "drift_twin_off"])
    write_csv(RES / f"{pref}N41_HARMONIC_SPOTS.csv", spot_rows)
    sc_cols = ["spacecraft", "horizons_id", "status", "sband_capable", "ra_deg", "dec_deg", "el_deg", "sep_hip44722_deg", "min_sep_off_deg", "v_los_km_s", "pred_drift_hz_s", "exceeds_h5_gate"]
    write_csv(RES / f"{pref}N41_HORIZONS_SPACECRAFT.csv", [{c: r.get(c, "") for c in sc_cols} for r in h5["spacecraft"]], fieldnames=sc_cols)
    write_csv(RES / f"{pref}N41_CALIBRATION_BENCHMARK.csv", h6_rows)

    npz_bundle = {
        "TRIG_ZOOM_HIP44722": trig_zoom,
        "WB_OVERVIEW_HIP44722": wb_overview,
        "QUIET_TILE_HIP44722": np.stack(quiet_tiles, axis=0).astype(np.float32),
        "SUBMS_ENV_1024": np.stack([r["env_1024"] for r in h2_res], axis=0).astype(np.float32),
        "SUBMS_WELCH_FREQS": h2_res[0]["welch_freqs"],
        "SUBMS_WELCH_Z": np.stack([r["welch_z"] for r in h2_res], axis=0).astype(np.float32),
    }
    np.savez_compressed(RES / f"{pref}n41_forensic_cutouts.npz", **npz_bundle)
    (RES / f"{pref}N41_FORENSIC_SUMMARY.json").write_text(json.dumps(out_sum, indent=2) + "\n", encoding="utf-8")
    print(f"[N41 PRODUCTION DONE] verdict={verdict}, k={unresolved}, streamed={tot_bytes/1e9:.2f} GB", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
