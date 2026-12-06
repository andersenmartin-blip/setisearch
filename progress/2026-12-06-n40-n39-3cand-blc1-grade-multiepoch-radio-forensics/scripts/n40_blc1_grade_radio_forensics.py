#!/usr/bin/env python3
"""Spor N40: Sheikh et al. (2021) BLC1-Grade Multi-Epoch, Multi-Resolution,
Wideband-Lookalike, & Same-Session Peer Radio Forensics for the 3 Unresolved
Spor N39 G4 Candidates (HIP44722, HIP14445, HIP73184).

Runs strictly in RAM via HTTP/HTTPS KeepAliveRangeFile inside ProcessPoolExecutor
(zero .h5/.hdf5/.npy/.tmp written to disk), with 1,000-trial ON-only sky-signal
false-exclusion calibration and strict zero_forced_negatives: true.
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

WS40 = ROOT / "analysis_workspace/work_n40_20261206_n39_3cand_blc1_grade_multiepoch_radio_forensics"
MANIFEST_PATH = ROOT / "inputs_n40_20261206/n40_3cand_multiepoch_manifest.json"
RES = WS40 / "results"

CHUNK_SIZE = 1048576
COARSE_CENTER_BIN = 524288
EDGE_MASK = 64
DC_MASK_HALF = 16

# Prospectively locked BLC1-grade exclusion thresholds (all strictly symmetric / quantitative):
F1_OFF_SPEC_THRESH = 7.0
F1_OFF_TOP4_THRESH = 8.5
F1_OFF_PIX_THRESH = 8.5
F1_DRIFT_HALF_WIDTH_BINS = 4

F2_PEER_SPEC_THRESH = 8.0
F2_PEER_TOP4_THRESH = 9.0
F2_PEER_PIX_THRESH = 9.5
F2_MATCH_HALF_KHZ = 0.5

F3_LOOKALIKE_TOP4_THRESH = 8.0
F3_LOOKALIKE_SPEC_THRESH = 8.0
F3_LOOKALIKE_PEARSON_MIN = 0.70
F3_MIN_INDEP_LOOKALIKES = 2
F3_EXCLUSION_RADIUS_KHZ = 100.0
F3_NMS_SEP_BINS = 2048

F4_MID_OFF_SPEC_THRESH = 7.5
F4_MID_OFF_PIX_THRESH = 7.5

F5_EPOCH_OFF_THRESH = 8.5
F5_EPOCH_PIX_THRESH = 9.5
F5_EPOCH_ON_REPEAT_THRESH = 8.0


def zero_mean_pearson(v1: np.ndarray, v2: np.ndarray) -> float:
    x = v1.astype(np.float64) - float(np.mean(v1))
    y = v2.astype(np.float64) - float(np.mean(v2))
    nx = float(np.linalg.norm(x))
    ny = float(np.linalg.norm(y))
    if nx <= 1e-12 or ny <= 1e-12:
        return 0.0
    return float(np.dot(x, y) / (nx * ny))


class KeepAliveRangeFile(io.RawIOBase):
    def __init__(self, url: str, block_sz: int = 262144) -> None:
        p = urllib.parse.urlparse(url)
        self.scheme = p.scheme or "https"
        self.host = p.netloc
        self.path = p.path + ("?" + p.query if p.query else "")
        self.conn = self._make_conn()
        self.conn.request("HEAD", self.path, headers={"User-Agent": "SETIsearch-N40/1.0"})
        r = self.conn.getresponse()
        r.read()
        if r.status != 200:
            raise IOError(f"HEAD HTTP {r.status} on {url}")
        self.size = int(r.getheader("Content-Length") or 0)
        self.pos = 0
        self.bytes_read = 0
        self.n_reqs = 0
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
                self.conn.request("GET", self.path, headers={"Range": f"bytes={lo}-{hi}", "User-Agent": "SETIsearch-N40/1.0"})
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


def stream_slice(url: str, c0: int, c1: int, block_sz: int = 262144) -> tuple[np.ndarray, dict, int]:
    for att in range(1, 5):
        rf = KeepAliveRangeFile(url, block_sz=block_sz)
        try:
            with h5py.File(rf, "r") as hf:
                ds = hf["data"]
                at = dict(ds.attrs)
                n_ch_ds = int(ds.shape[-1])
                if ds.ndim == 3:
                    arr = np.asarray(ds[:, 0, c0:c1], dtype=np.float32)
                else:
                    arr = np.asarray(ds[:, c0:c1], dtype=np.float32)
            meta = {"fch1": float(at["fch1"]), "foff": float(at["foff"]), "tsamp": float(at["tsamp"]), "n_ch": n_ch_ds}
            return arr, meta, rf.bytes_read
        except Exception as exc:
            if att == 4:
                raise RuntimeError(f"Stream failed {url} [{c0}:{c1}]: {exc}") from exc
            time.sleep(2 * att)
        finally:
            rf.close()
    raise RuntimeError(f"Unreachable stream failure {url}")


def normalize_scan_preserve_persistent(arr: np.ndarray, c0: int, fine_mode: bool = True) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Flatten smooth PFB bandpass WITHOUT subtracting zero-drift persistent lines!
    Returns (z_2d, spec_z, top4_z, valid_f).
    """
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

    # Robust 2D noise scale from subsampled quiet bulk (never inflated by sparse lines)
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
    return z_2d, spec_z, top4_z, valid_f


def boxcar_1d(arr: np.ndarray, width: int) -> np.ndarray:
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
        out[:, pad_l : pad_l + valid_w] = (cs[:, width:] - cs[:, :valid_w]) / math.sqrt(float(width))
    return out


def window_bounds_around_freq(hdr: dict, f_cand: float, half_bins: int = 16384) -> tuple[int, int, int]:
    fch1 = float(hdr["fch1_mhz"])
    foff = float(hdr["foff_mhz"])
    n_ch = int(hdr["shape"][2])
    c_idx = int(round((f_cand - fch1) / foff))
    c0 = max(0, ((c_idx - half_bins) // 256) * 256)
    c1 = min(n_ch, ((c_idx + half_bins + 255) // 256) * 256)
    return c0, c1, c_idx - c0


def run_f1_drift_off(cand: dict, disc_slices: list[tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]], slice_c0: int, hdr0: dict) -> dict:
    """F1: Exact drift trajectory across A1/A2/A3 projected into B1/C1/D1 (+/-4 bins)."""
    f_cand = float(cand["discovery_freq_mhz"])
    fch1 = float(hdr0["fch1_mhz"])
    foff = float(hdr0["foff_mhz"])
    df_hz = abs(foff) * 1e6
    cand_local = int(round((f_cand - fch1) / foff)) - slice_c0

    scans = cand["discovery_fine_scans"]
    on_mjd_all, on_bin_all, on_t4_all = [], [], []
    lo_s, hi_s = max(0, cand_local - 48), min(disc_slices[0][0].shape[1], cand_local + 49)
    for si in (0, 2, 4):
        _, _, top4_z, _ = disc_slices[si]
        seg = top4_z[lo_s:hi_s]
        pk_local = lo_s + int(np.argmax(seg))
        on_mjd_all.append(float(scans[si]["mjd"]))
        on_bin_all.append(pk_local)
        on_t4_all.append(float(np.max(seg)))

    # Fit linear regression only across strong ON scans (top4_z >= 5.0 if >= 2 qualify)
    fit_idx = [i for i, v in enumerate(on_t4_all) if v >= 5.0]
    if len(fit_idx) < 2:
        fit_idx = [0, 1, 2]
    mjd_ref = on_mjd_all[0]
    t_arr = np.array([on_mjd_all[i] - mjd_ref for i in fit_idx], dtype=np.float64)
    b_arr = np.array([on_bin_all[i] for i in fit_idx], dtype=np.float64)
    if np.std(t_arr) > 0:
        slope_bins_per_day, intercept_bin = np.polyfit(t_arr, b_arr, 1)
    else:
        slope_bins_per_day, intercept_bin = 0.0, float(np.mean(b_arr))
    drift_hz_s = float(slope_bins_per_day * foff * 1e6 / 86400.0)

    off_measurements = []
    excluded = False
    for si in (1, 3, 5):
        z_2d, spec_z, top4_z, _ = disc_slices[si]
        t_rel = float(scans[si]["mjd"]) - mjd_ref
        pred_bin = int(round(intercept_bin + slope_bins_per_day * t_rel))
        p_lo = max(0, pred_bin - F1_DRIFT_HALF_WIDTH_BINS)
        p_hi = min(z_2d.shape[1], pred_bin + F1_DRIFT_HALF_WIDTH_BINS + 1)
        sp_m = float(np.max(spec_z[p_lo:p_hi]))
        t4_m = float(np.max(top4_z[p_lo:p_hi]))
        px_m = float(np.max(z_2d[:, p_lo:p_hi]))
        hit = (sp_m >= F1_OFF_SPEC_THRESH) or (t4_m >= F1_OFF_TOP4_THRESH) or (px_m >= F1_OFF_PIX_THRESH)
        if hit:
            excluded = True
        off_measurements.append({
            "role": scans[si]["role"], "mjd": float(scans[si]["mjd"]),
            "pred_bin_local": pred_bin,
            "pred_freq_mhz": round(fch1 + foff * (slice_c0 + pred_bin), 7),
            "spec_z_max": round(sp_m, 3), "top4_z_max": round(t4_m, 3), "pix_z_max": round(px_m, 3),
            "exceeds_f1_gate": bool(hit),
        })

    return {
        "excluded_by_f1": excluded,
        "on_scan_peaks": [{"role": scans[si]["role"], "bin_local": int(b), "top4_z": round(v, 3)} for si, b, v in zip((0, 2, 4), on_bin_all, on_t4_all)],
        "on_scans_used_in_fit": len(fit_idx),
        "fitted_slope_bins_per_day": round(float(slope_bins_per_day), 3),
        "fitted_drift_hz_per_s": round(drift_hz_s, 5),
        "off_scans_in_drift_tube": off_measurements,
        "max_off_spec_z": max(x["spec_z_max"] for x in off_measurements),
        "max_off_top4_z": max(x["top4_z_max"] for x in off_measurements),
        "max_off_pix_z": max(x["pix_z_max"] for x in off_measurements),
    }


def measure_narrow_window(url: str, hdr: dict, f_cand: float, half_bins: int = 16384, fine_mode: bool = True) -> dict:
    c0, c1, loc = window_bounds_around_freq(hdr, f_cand, half_bins=half_bins)
    arr, _, n_bytes = stream_slice(url, c0, c1)
    z_2d, spec_z, top4_z, _ = normalize_scan_preserve_persistent(arr, c0, fine_mode=fine_mode)
    df_mhz = abs(float(hdr["foff_mhz"]))
    rad_match = max(6, int(round((F2_MATCH_HALF_KHZ / 1000.0) / df_mhz)))
    rad_exact = max(4, min(50, rad_match // 6)) if fine_mode else rad_match
    lo_m, hi_m = max(0, loc - rad_match), min(z_2d.shape[1], loc + rad_match + 1)
    lo_e, hi_e = max(0, loc - rad_exact), min(z_2d.shape[1], loc + rad_exact + 1)

    pk_f_bin = lo_m + int(np.argmax(top4_z[lo_m:hi_m]))
    return {
        "bytes_streamed": n_bytes,
        "match_spec_z": round(float(np.max(spec_z[lo_m:hi_m])), 3),
        "match_top4_z": round(float(np.max(top4_z[lo_m:hi_m])), 3),
        "match_pix_z": round(float(np.max(z_2d[:, lo_m:hi_m])), 3),
        "exact_spec_z": round(float(np.max(spec_z[lo_e:hi_e])), 3),
        "exact_top4_z": round(float(np.max(top4_z[lo_e:hi_e])), 3),
        "exact_pix_z": round(float(np.max(z_2d[:, lo_e:hi_e])), 3),
        "peak_freq_mhz": round(float(hdr["fch1_mhz"]) + float(hdr["foff_mhz"]) * (c0 + pk_f_bin), 7),
        "cutout_64bins": z_2d[:, max(0, loc - 64) : min(z_2d.shape[1], loc + 64)].copy(),
    }


def run_f3_wideband_lookalikes(cand: dict, cand_tvec_on: np.ndarray, n_t_ref: int, dry_run: bool = False) -> tuple[dict, int, np.ndarray]:
    """F3: True Sheikh et al. (2021) BLC1 wideband look-alike test across coarse chunks (~23.4 MHz).
    Streams strictly chunk-by-chunk using persistent KeepAliveRangeFile/h5py handles (low RAM < 450 MB).
    """
    scans = cand["discovery_fine_scans"]
    hdr0 = scans[0]["hdf5_header"]
    wb = scans[0]["wb"]
    wb_c0, wb_c1 = int(wb["wb_c0"]), int(wb["wb_c1"])
    f_cand = float(cand["discovery_freq_mhz"])
    fch1, foff = float(hdr0["fch1_mhz"]), float(hdr0["foff_mhz"])
    df_mhz = abs(foff)
    n_chunks = int(wb["wb_n_chunks"])

    cand_local_wb = int(round((f_cand - fch1) / foff)) - wb_c0
    cand_ci = max(0, min(n_chunks - 1, cand_local_wb // CHUNK_SIZE))
    if dry_run and n_chunks > 2:
        ci_indices = [max(0, min(n_chunks - 2, cand_ci)), max(1, min(n_chunks - 1, cand_ci + 1))]
    else:
        ci_indices = list(range(n_chunks))

    total_bytes = 0
    on_t4_chunks = []
    off_t4_chunks = []
    on_sp_chunks = []
    off_sp_chunks = []
    qualifying_lookalikes: list[dict] = []
    n_wideband_rfi_peaks = 0

    rfs: list[KeepAliveRangeFile] = []
    hfs: list[h5py.File] = []
    dss = []
    try:
        for s in scans:
            rf = KeepAliveRangeFile(s["url"], block_sz=1048576)
            rfs.append(rf)
            hf = h5py.File(rf, "r")
            hfs.append(hf)
            dss.append(hf["data"])

        for ci in ci_indices:
            sub0 = ci * CHUNK_SIZE
            sub1 = sub0 + CHUNK_SIZE
            c_start = wb_c0 + sub0
            c_end = wb_c0 + sub1

            on_t4_list, off_t4_list, on_sp_list, off_sp_list = [], [], [], []
            on_pix_list = []
            for si in range(6):
                ds = dss[si]
                if ds.ndim == 3:
                    raw = np.asarray(ds[:n_t_ref, 0, c_start:c_end], dtype=np.float32)
                else:
                    raw = np.asarray(ds[:n_t_ref, c_start:c_end], dtype=np.float32)
                z_2d, sp_z, t4_z, _ = normalize_scan_preserve_persistent(raw, c_start, fine_mode=True)
                del raw
                if si in (0, 2, 4):
                    on_t4_list.append(t4_z)
                    on_sp_list.append(sp_z)
                    on_pix_list.append(z_2d)
                else:
                    off_t4_list.append(t4_z)
                    off_sp_list.append(sp_z)
                    del z_2d

            on_t4_sec = np.sort(np.stack(on_t4_list, axis=0), axis=0)[1]
            off_t4_max = np.max(np.stack(off_t4_list, axis=0), axis=0)
            on_sp_sec = np.sort(np.stack(on_sp_list, axis=0), axis=0)[1]
            off_sp_max = np.max(np.stack(off_sp_list, axis=0), axis=0)

            on_t4_chunks.append(np.max(on_t4_sec.reshape(256, CHUNK_SIZE // 256), axis=1))
            off_t4_chunks.append(np.max(off_t4_max.reshape(256, CHUNK_SIZE // 256), axis=1))
            on_sp_chunks.append(np.max(on_sp_sec.reshape(256, CHUNK_SIZE // 256), axis=1))
            off_sp_chunks.append(np.max(off_sp_max.reshape(256, CHUNK_SIZE // 256), axis=1))

            hit_score = np.maximum(np.maximum(on_t4_sec, on_sp_sec), off_t4_max)
            cmask = hit_score >= F3_LOOKALIKE_TOP4_THRESH
            if np.any(cmask):
                idxs = np.where(cmask)[0]
                order = idxs[np.argsort(-hit_score[idxs])]
                taken: list[int] = []
                for li in order:
                    li_i = int(li)
                    if any(abs(li_i - t) < F3_NMS_SEP_BINS for t in taken):
                        continue
                    gch_wb = c_start + li_i
                    fq = fch1 + foff * gch_wb
                    df_khz = (fq - f_cand) * 1000.0
                    if abs(df_khz) <= F3_EXCLUSION_RADIUS_KHZ:
                        continue
                    taken.append(li_i)
                    n_wideband_rfi_peaks += 1
                    lo_p = max(0, li_i - 2)
                    hi_p = min(CHUNK_SIZE, li_i + 3)
                    pk_segs = []
                    for oz in on_pix_list:
                        v = np.max(oz[:, lo_p:hi_p], axis=1)
                        pk_segs.append(v - float(np.mean(v)))
                    pk_tvec_on = np.concatenate(pk_segs, axis=0)
                    r_on = zero_mean_pearson(cand_tvec_on, pk_tvec_on)

                    c_mod_mhz = abs(df_khz) / 1000.0
                    coarse_step_rem = min(c_mod_mhz % 2.9296875, 2.9296875 - (c_mod_mhz % 2.9296875))
                    comb_1mhz_rem = min(c_mod_mhz % 1.0, 1.0 - (c_mod_mhz % 1.0))
                    is_lookalike = (
                        (r_on >= F3_LOOKALIKE_PEARSON_MIN)
                        or (coarse_step_rem <= 0.0005)
                        or ((comb_1mhz_rem <= 0.0002) and (r_on >= 0.45))
                    )
                    if is_lookalike:
                        qualifying_lookalikes.append({
                            "freq_mhz": round(fq, 6),
                            "delta_khz": round(df_khz, 2),
                            "on_top4_2nd": round(float(on_t4_sec[li_i]), 3),
                            "off_top4_max": round(float(off_t4_max[li_i]), 3),
                            "on_spec_2nd": round(float(on_sp_sec[li_i]), 3),
                            "off_spec_max": round(float(off_sp_max[li_i]), 3),
                            "on_time_pearson_r": round(r_on, 3),
                            "coarse_alias_rem_mhz": round(coarse_step_rem, 5),
                            "comb_1mhz_rem_mhz": round(comb_1mhz_rem, 5),
                        })
                    if len(taken) >= 32:
                        break

            del on_pix_list, on_t4_list, off_t4_list, on_sp_list, off_sp_list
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

    qualifying_lookalikes.sort(key=lambda d: (d["on_time_pearson_r"], max(d["on_top4_2nd"], d["off_top4_max"])), reverse=True)
    excluded_f3 = len(qualifying_lookalikes) >= F3_MIN_INDEP_LOOKALIKES
    wb_overview = np.stack([
        np.concatenate(on_t4_chunks),
        np.concatenate(off_t4_chunks),
        np.concatenate(on_sp_chunks),
        np.concatenate(off_sp_chunks),
    ], axis=0).astype(np.float32)

    return {
        "wb_bandwidth_mhz": round(len(ci_indices) * CHUNK_SIZE * df_mhz, 3),
        "wb_chunks_scanned": len(ci_indices),
        "n_wideband_rfi_peaks": n_wideband_rfi_peaks,
        "n_lookalikes_found": len(qualifying_lookalikes),
        "excluded_by_f3": excluded_f3,
        "top_lookalikes": qualifying_lookalikes[:15],
    }, total_bytes, wb_overview


def analyze_candidate(args_tuple: tuple[dict, bool]) -> dict:
    cand, dry_run = args_tuple
    star = cand["star"]
    f_cand = float(cand["discovery_freq_mhz"])
    t0 = time.time()
    print(f"[N40 Worker] Starting {star} ({cand['band_family']} @ {f_cand:.6f} MHz)...", flush=True)

    scans = cand["discovery_fine_scans"]
    hdr0 = scans[0]["hdf5_header"]
    c0, c1, _ = window_bounds_around_freq(hdr0, f_cand, half_bins=16384)
    disc_slices = []
    disc_bytes = 0
    for s in scans:
        arr, _, nb = stream_slice(s["url"], c0, c1, block_sz=262144)
        disc_bytes += nb
        disc_slices.append(normalize_scan_preserve_persistent(arr, c0, fine_mode=True))

    n_t_ref = min(z.shape[0] for (z, _, _, _) in disc_slices)

    # F1: Drift-projected OFF verification
    f1 = run_f1_drift_off(cand, disc_slices, c0, hdr0)
    print(f"  [{star} F1] drift={f1['fitted_drift_hz_per_s']:.4f} Hz/s (on_fit={f1['on_scans_used_in_fit']}/3), max_off_top4={f1['max_off_top4_z']:.2f}, excluded={f1['excluded_by_f1']}", flush=True)

    # Zero-mean concatenated ON time profile across A1, A2, A3 for F3 Pearson lookalike match
    cand_segs = []
    for si, pk_info in zip((0, 2, 4), f1["on_scan_peaks"]):
        z_on = disc_slices[si][0][:n_t_ref]
        pk_b = int(pk_info["bin_local"])
        v = np.max(z_on[:, max(0, pk_b - 2) : min(z_on.shape[1], pk_b + 3)], axis=1)
        cand_segs.append(v - float(np.mean(v)))
    cand_tvec_on = np.concatenate(cand_segs, axis=0)

    # Save quiet tile from discovery block away from candidate for calibration
    quiet_tile = [z[:n_t_ref, 256:4352].copy() for (z, _, _, _) in disc_slices]
    # Trigger zoomed 128-bin cutouts for plotting
    cand_loc = int(round((f_cand - float(hdr0["fch1_mhz"])) / float(hdr0["foff_mhz"]))) - c0
    trig_zoom = np.stack([z[:n_t_ref, max(0, cand_loc - 64) : min(z.shape[1], cand_loc + 64)] for (z, _, _, _) in disc_slices], axis=0).astype(np.float32)

    # F2: Same-session / contemporaneous sky-separated peers (parallel ThreadPoolExecutor, deterministic order)
    def _eval_peer(ps: dict) -> tuple[dict, int]:
        try:
            m = measure_narrow_window(ps["url"], ps["hdf5_header"], f_cand, half_bins=16384, fine_mode=True)
            hit = (m["match_spec_z"] >= F2_PEER_SPEC_THRESH) or (m["match_top4_z"] >= F2_PEER_TOP4_THRESH) or (m["match_pix_z"] >= F2_PEER_PIX_THRESH)
            return {
                "star_or_file": ps["star_or_file"], "relation": ps["relation"],
                "mjd": ps["mjd"], "dt_hours": ps["dt_hours"], "sep_arcsec": ps["sep_arcsec"],
                "match_spec_z": m["match_spec_z"], "match_top4_z": m["match_top4_z"], "match_pix_z": m["match_pix_z"],
                "exact_top4_z": m["exact_top4_z"], "peak_freq_mhz": m["peak_freq_mhz"],
                "exceeds_f2_gate": bool(hit),
            }, int(m["bytes_streamed"])
        except Exception as exc:
            return {
                "star_or_file": ps["star_or_file"], "relation": ps["relation"],
                "mjd": ps.get("mjd", 0), "dt_hours": ps.get("dt_hours", 0), "sep_arcsec": ps.get("sep_arcsec", 0),
                "error": str(exc), "match_spec_z": 0.0, "match_top4_z": 0.0, "match_pix_z": 0.0,
                "exceeds_f2_gate": False,
            }, 0

    peer_scans = cand["peer_scans"]
    with ThreadPoolExecutor(max_workers=4) as pex:
        peer_out = list(pex.map(_eval_peer, peer_scans))
    peer_results = [r for r, _ in peer_out]
    peer_bytes = sum(b for _, b in peer_out)
    excluded_f2 = any(bool(p.get("exceeds_f2_gate")) for p in peer_results)
    max_peer_t4 = max((float(p.get("match_top4_z", 0.0)) for p in peer_results), default=0.0)
    print(f"  [{star} F2] {len(peer_results)} peers checked, max_peer_top4={max_peer_t4:.2f}, excluded={excluded_f2}", flush=True)

    # F3: Sheikh et al. (2021) Wideband +-11.7 MHz look-alike & intermodulation search
    f3, wb_bytes, wb_overview = run_f3_wideband_lookalikes(cand, cand_tvec_on, n_t_ref=n_t_ref, dry_run=dry_run)
    print(f"  [{star} F3] {f3['wb_bandwidth_mhz']:.2f} MHz scanned, rfi_peaks={f3['n_wideband_rfi_peaks']}, lookalikes={f3['n_lookalikes_found']}, excluded={f3['excluded_by_f3']}", flush=True)

    # F4: Multi-resolution 0002.h5 (_mid.h5) and 0001.h5 (_time.h5) coincidence
    mid_rows, time_rows = [], []
    f4_bytes = 0
    mid_cutouts = []
    for ms in cand.get("discovery_mid_scans", []):
        try:
            m = measure_narrow_window(ms["url"], ms["hdf5_header"], f_cand, half_bins=256, fine_mode=False)
            f4_bytes += m["bytes_streamed"]
            mid_cutouts.append(m["cutout_64bins"])
            mid_rows.append({"role": ms["role"], "on_off": ms["on_off"], "spec_z": m["match_spec_z"], "top4_z": m["match_top4_z"], "pix_z": m["match_pix_z"]})
        except Exception as exc:
            mid_rows.append({"role": ms["role"], "on_off": ms["on_off"], "error": str(exc), "spec_z": 0.0, "top4_z": 0.0, "pix_z": 0.0})
    for ts in cand.get("discovery_time_scans", []):
        try:
            m = measure_narrow_window(ts["url"], ts["hdf5_header"], f_cand, half_bins=64, fine_mode=False)
            f4_bytes += m["bytes_streamed"]
            time_rows.append({"role": ts["role"], "on_off": ts["on_off"], "spec_z": m["match_spec_z"], "pix_z": m["match_pix_z"]})
        except Exception as exc:
            time_rows.append({"role": ts["role"], "on_off": ts["on_off"], "error": str(exc), "spec_z": 0.0, "pix_z": 0.0})
    mid_off_max = max((max(r.get("spec_z", 0.0), r.get("pix_z", 0.0)) for r in mid_rows if r.get("on_off") == "OFF"), default=0.0)
    mid_on_max = max((max(r.get("spec_z", 0.0), r.get("pix_z", 0.0)) for r in mid_rows if r.get("on_off") == "ON"), default=0.0)
    excluded_f4 = mid_off_max >= F4_MID_OFF_SPEC_THRESH
    print(f"  [{star} F4] mid_on_max={mid_on_max:.2f}, mid_off_max={mid_off_max:.2f}, excluded={excluded_f4}", flush=True)

    # F5: Multi-epoch repeatability & OFF persistence (parallel ThreadPoolExecutor, deterministic order)
    def _eval_epoch(es: dict) -> tuple[dict, int]:
        try:
            m = measure_narrow_window(es["url"], es["hdf5_header"], f_cand, half_bins=16384, fine_mode=True)
            return {
                "epoch_mjd": es["epoch_mjd"], "dt_days": es["dt_days"], "on_off": es["on_off"],
                "target_label": es["target_label"],
                "match_spec_z": m["match_spec_z"], "match_top4_z": m["match_top4_z"], "match_pix_z": m["match_pix_z"],
                "exact_top4_z": m["exact_top4_z"], "peak_freq_mhz": m["peak_freq_mhz"],
            }, int(m["bytes_streamed"])
        except Exception as exc:
            return {
                "epoch_mjd": es["epoch_mjd"], "dt_days": es["dt_days"], "on_off": es["on_off"],
                "target_label": es["target_label"], "error": str(exc),
                "match_spec_z": 0.0, "match_top4_z": 0.0, "match_pix_z": 0.0,
            }, 0

    ep_scans = cand.get("multi_epoch_scans", [])
    if ep_scans:
        with ThreadPoolExecutor(max_workers=4) as eex:
            ep_out = list(eex.map(_eval_epoch, ep_scans))
        epoch_rows = [r for r, _ in ep_out]
        ep_bytes = sum(b for _, b in ep_out)
    else:
        epoch_rows, ep_bytes = [], 0

    ep_off_hit = any(
        (r.get("match_spec_z", 0.0) >= F5_EPOCH_OFF_THRESH)
        or (r.get("match_top4_z", 0.0) >= F5_EPOCH_OFF_THRESH)
        or (r.get("match_pix_z", 0.0) >= F5_EPOCH_PIX_THRESH)
        for r in epoch_rows if r.get("on_off") == "OFF"
    )
    ep_off_max = max((max(r.get("match_spec_z", 0.0), r.get("match_top4_z", 0.0)) for r in epoch_rows if r.get("on_off") == "OFF"), default=0.0)
    ep_off_pix_max = max((r.get("match_pix_z", 0.0) for r in epoch_rows if r.get("on_off") == "OFF"), default=0.0)
    ep_on_max = max((max(r.get("match_spec_z", 0.0), r.get("match_top4_z", 0.0)) for r in epoch_rows if r.get("on_off") == "ON"), default=0.0)
    excluded_f5 = bool(ep_off_hit)
    repeats_on_only = (ep_on_max >= F5_EPOCH_ON_REPEAT_THRESH) and (ep_off_max < 5.0) and not excluded_f5
    print(f"  [{star} F5] {len(epoch_rows)} epoch scans checked, ep_on_max={ep_on_max:.2f}, ep_off_max={ep_off_max:.2f} (pix={ep_off_pix_max:.2f}), excluded={excluded_f5}", flush=True)

    exclusion_reasons = []
    if f1["excluded_by_f1"]:
        exclusion_reasons.append(f"F1_DRIFT_PROJECTED_OFF_RFI(top4={f1['max_off_top4_z']:.2f},spec={f1['max_off_spec_z']:.2f})")
    if excluded_f2:
        exclusion_reasons.append(f"F2_SKY_SEPARATED_PEER_RFI(top4={max_peer_t4:.2f})")
    if f3["excluded_by_f3"]:
        exclusion_reasons.append(f"F3_WIDEBAND_LOOKALIKES(n={f3['n_lookalikes_found']})")
    if excluded_f4:
        exclusion_reasons.append(f"F4_MIDRES_OFF_COUNTERPART({mid_off_max:.2f})")
    if excluded_f5:
        exclusion_reasons.append(f"F5_MULTIEPOCH_OFF_PERSISTENCE(t4={ep_off_max:.2f},pix={ep_off_pix_max:.2f})")

    if exclusion_reasons:
        verdict = "RESOLVED_PROVEN_RFI"
        unresolved = 0
    elif repeats_on_only:
        verdict = "CONFIRMED_MULTIEPOCH_ETI_CANDIDATE"
        unresolved = 1
    else:
        verdict = "UNRESOLVED_ETI_CANDIDATE"
        unresolved = 1

    tot_bytes = disc_bytes + peer_bytes + wb_bytes + f4_bytes + ep_bytes
    res = {
        "star": star,
        "band_family": cand["band_family"],
        "freq_mhz": f_cand,
        "dist_pc": cand["dist_pc"],
        "verdict": verdict,
        "unresolved_eti": unresolved,
        "exclusion_reasons": exclusion_reasons,
        "repeats_on_only": repeats_on_only,
        "elapsed_s": round(time.time() - t0, 2),
        "bytes_streamed": tot_bytes,
        "f1": f1,
        "f2": {"n_peers": len(peer_results), "max_peer_top4_z": max_peer_t4, "excluded_by_f2": excluded_f2, "peers": peer_results},
        "f3": f3,
        "f4": {"mid_scans": mid_rows, "time_scans": time_rows, "mid_on_max": round(mid_on_max, 3), "mid_off_max": round(mid_off_max, 3), "excluded_by_f4": excluded_f4},
        "f5": {"n_epoch_scans": len(epoch_rows), "ep_on_max": round(ep_on_max, 3), "ep_off_max": round(ep_off_max, 3), "ep_off_pix_max": round(ep_off_pix_max, 3), "excluded_by_f5": excluded_f5, "repeats_on_only": repeats_on_only, "epochs": epoch_rows},
    }
    arrays = {
        f"TRIG_ZOOM_{star}": trig_zoom,
        f"WB_OVERVIEW_{star}": wb_overview,
        f"QUIET_TILE_{star}": np.stack(quiet_tile, axis=0).astype(np.float32),
    }
    if mid_cutouts:
        min_t_m = min(c.shape[0] for c in mid_cutouts)
        min_f_m = min(c.shape[1] for c in mid_cutouts)
        arrays[f"MID_ZOOM_{star}"] = np.stack([c[:min_t_m, :min_f_m] for c in mid_cutouts], axis=0).astype(np.float32)
    return {"summary": res, "arrays": arrays}


def _zscore_tile(z_raw: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Apply exact same median/MAD z-scoring as normalize_scan_preserve_persistent across 4096 bins."""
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


def run_false_exclusion_calibration(quiet_tiles: list[tuple[str, np.ndarray]], n_per_class: int, seed: int) -> tuple[dict, list[dict]]:
    """Verify F1/F2/F3/F5 exclusion logic with EXACT median/MAD z-scoring & Pearson r_on."""
    rng = np.random.default_rng(seed)
    n_t, n_f = quiet_tiles[0][1].shape[1], quiet_tiles[0][1].shape[2]
    u = np.linspace(-0.5, 0.5, n_t, dtype=np.float32)
    cols = np.arange(n_f, dtype=np.float32)[None, :]
    win_f2_half = 180  # +/-0.5 kHz in fine channels (~2.79 Hz/bin)

    rows: list[dict] = []
    false_excl_sig = 0
    recovered_sig = 0
    null_false_trig = 0

    for cls_name in ("ON_ONLY_SKY_G4", "NULL_QUIET_NOISE"):
        for tr in range(n_per_class):
            st_nm, qbase = quiet_tiles[(tr * 3 + len(cls_name)) % len(quiet_tiles)]
            tile_raw = [qbase[si].copy() for si in range(6)]
            inj_bin = int(rng.integers(250, n_f - 250))
            d1_inj = 0.0
            if cls_name == "ON_ONLY_SKY_G4":
                d1_inj = float(rng.uniform(-7.0, 7.0))
                sig_f = float(rng.choice([0.9, 1.8]))
                amp = float(rng.uniform(4.8, 6.8))
                fc = (inj_bin + d1_inj * u)[:, None]
                spatial = amp * np.exp(-0.5 * ((cols - fc) / sig_f) ** 2).astype(np.float32)
                for si in (0, 2, 4):
                    mask = np.zeros((n_t, 1), dtype=np.float32)
                    slots = rng.choice(n_t, size=4, replace=False)
                    mask[slots, 0] = 1.0
                    tile_raw[si] += spatial * mask

            scored = [_zscore_tile(tile_raw[si]) for si in range(6)]

            # Fit F1 drift trajectory across ON scans (0, 2, 4)
            lo_s, hi_s = max(0, inj_bin - 24), min(n_f, inj_bin + 25)
            on_bins, on_t4 = [], []
            for si in (0, 2, 4):
                seg = scored[si][2][lo_s:hi_s]
                on_bins.append(lo_s + int(np.argmax(seg)))
                on_t4.append(float(np.max(seg)))
            fit_i = [i for i, v in enumerate(on_t4) if v >= 5.0]
            if len(fit_i) < 2:
                fit_i = [0, 1, 2]
            t_on = np.array([float(i * 2) for i in fit_i], dtype=np.float64)
            b_on = np.array([on_bins[i] for i in fit_i], dtype=np.float64)
            slope_b, inter_b = np.polyfit(t_on, b_on, 1) if np.std(t_on) > 0 else (0.0, float(np.mean(b_on)))

            off_t4_f1, off_sp_f1, off_px_f1 = [], [], []
            for si_idx, si in enumerate((1, 3, 5)):
                z_o, sp_o, t4_o = scored[si]
                pred_b = int(round(inter_b + slope_b * float(si_idx * 2 + 1)))
                p_lo = max(0, pred_b - F1_DRIFT_HALF_WIDTH_BINS)
                p_hi = min(n_f, pred_b + F1_DRIFT_HALF_WIDTH_BINS + 1)
                off_t4_f1.append(float(np.max(t4_o[p_lo:p_hi])))
                off_sp_f1.append(float(np.max(sp_o[p_lo:p_hi])))
                off_px_f1.append(float(np.max(z_o[:, p_lo:p_hi])))

            on_2nd = sorted(on_t4)[1]
            max_off_t4 = max(off_t4_f1)
            max_off_sp = max(off_sp_f1)
            max_off_px = max(off_px_f1)

            det = (on_2nd >= 6.8) and (max_off_t4 < 6.0)
            f1_excl = (max_off_sp >= F1_OFF_SPEC_THRESH) or (max_off_t4 >= F1_OFF_TOP4_THRESH) or (max_off_px >= F1_OFF_PIX_THRESH)

            # Evaluate F2/F5 noise false exclusion in an independent +-0.5 kHz noise window
            alt_bin = ((inj_bin + 1400) % (n_f - 400)) + 200
            alt_lo, alt_hi = max(0, alt_bin - win_f2_half), min(n_f, alt_bin + win_f2_half + 1)
            z_alt, sp_alt, t4_alt = scored[1]
            f2_sp, f2_t4, f2_px = float(np.max(sp_alt[alt_lo:alt_hi])), float(np.max(t4_alt[alt_lo:alt_hi])), float(np.max(z_alt[:, alt_lo:alt_hi]))
            f2_excl = (f2_sp >= F2_PEER_SPEC_THRESH) or (f2_t4 >= F2_PEER_TOP4_THRESH) or (f2_px >= F2_PEER_PIX_THRESH)
            f5_excl = (f2_sp >= F5_EPOCH_OFF_THRESH) or (f2_t4 >= F5_EPOCH_OFF_THRESH) or (f2_px >= F5_EPOCH_PIX_THRESH)

            # Evaluate F3 zero-mean Pearson correlation false-match against independent quiet noise bursts
            cand_segs = []
            for si, pk_b in zip((0, 2, 4), on_bins):
                v = np.max(scored[si][0][:, max(0, pk_b - 2) : min(n_f, pk_b + 3)], axis=1)
                cand_segs.append(v - float(np.mean(v)))
            cand_tvec = np.concatenate(cand_segs, axis=0)
            n_f3_match = 0
            for _k in range(10):
                rb = int(rng.integers(50, n_f - 50))
                if abs(rb - inj_bin) < 250:
                    continue
                r_segs = []
                for si in (0, 2, 4):
                    v = np.max(scored[si][0][:, rb - 2 : rb + 3], axis=1)
                    r_segs.append(v - float(np.mean(v)))
                if zero_mean_pearson(cand_tvec, np.concatenate(r_segs, axis=0)) >= F3_LOOKALIKE_PEARSON_MIN:
                    n_f3_match += 1
            f3_excl = n_f3_match >= F3_MIN_INDEP_LOOKALIKES

            any_excl = f1_excl or f2_excl or f5_excl or f3_excl
            if cls_name == "ON_ONLY_SKY_G4":
                if det and not any_excl:
                    recovered_sig += 1
                if any_excl:
                    false_excl_sig += 1
            else:
                if det:
                    null_false_trig += 1

            rows.append({
                "trial_id": f"{cls_name}_{tr:03d}", "class": cls_name, "host_noise": st_nm,
                "on_top4_2nd": round(on_2nd, 3), "off_top4_max": round(max_off_t4, 3),
                "off_spec_max": round(max_off_sp, 3), "off_pix_max": round(max_off_px, 3),
                "f2_noise_pix_max": round(f2_px, 3), "f3_noise_matches": n_f3_match,
                "g4_detected": int(det), "falsely_excluded": int(any_excl),
            })

    summary = {
        "trials_total": 2 * n_per_class,
        "signal_trials": n_per_class,
        "null_trials": n_per_class,
        "signal_recovery_pct": round(100.0 * recovered_sig / float(n_per_class), 4),
        "false_exclusion_count": false_excl_sig,
        "false_exclusion_rate_pct": round(100.0 * false_excl_sig / float(n_per_class), 4),
        "null_false_trigger_pct": round(100.0 * null_false_trig / float(n_per_class), 4),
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
    ap = argparse.ArgumentParser(description="Spor N40: BLC1-grade multi-epoch forensics for HIP44722, HIP14445, HIP73184")
    ap.add_argument("--dry-run", action="store_true", help="Run fast dry-run (1 peer + 1 epoch per target, 100 calibration trials)")
    ap.add_argument("--output-prefix", default="", help="Optional output prefix (e.g. dry_)")
    args = ap.parse_args()

    t_start = time.time()
    RES.mkdir(parents=True, exist_ok=True)
    man = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    cands = man["candidates"]

    if args.dry_run:
        trimmed = []
        for c in cands:
            c2 = dict(c)
            c2["peer_scans"] = c["peer_scans"][:1]
            c2["multi_epoch_scans"] = [e for e in c["multi_epoch_scans"] if e["on_off"] == "OFF"][:1] or c["multi_epoch_scans"][:1]
            c2["discovery_mid_scans"] = c["discovery_mid_scans"][:2]
            c2["discovery_time_scans"] = []
            trimmed.append(c2)
        cands = trimmed

    with ProcessPoolExecutor(max_workers=len(cands)) as ex:
        results = list(ex.map(analyze_candidate, [(c, args.dry_run) for c in cands]))

    summaries = [r["summary"] for r in results]
    npz_bundle: dict[str, np.ndarray] = {}
    quiet_tiles: list[tuple[str, np.ndarray]] = []
    for r in results:
        npz_bundle.update(r["arrays"])
        st = r["summary"]["star"]
        quiet_tiles.append((st, r["arrays"][f"QUIET_TILE_{st}"]))

    n_per_cls = 50 if args.dry_run else 500
    cal_sum, cal_rows = run_false_exclusion_calibration(quiet_tiles, n_per_class=n_per_cls, seed=2026120640)
    print(f"[N40 Calibration] {cal_sum['trials_total']} trials: recall={cal_sum['signal_recovery_pct']:.2f}%, false_exclusion={cal_sum['false_exclusion_rate_pct']:.2f}% ({cal_sum['false_exclusion_count']}/{n_per_cls}), null_fpr={cal_sum['null_false_trigger_pct']:.2f}%", flush=True)

    tot_bytes = sum(int(s["bytes_streamed"]) for s in summaries)
    out_sum = {
        "campaign": "SPOR_N40_BLC1_GRADE_MULTIEPOCH_FORENSICS_HIP44722_HIP14445_HIP73184",
        "mode": "DRY_RUN" if args.dry_run else "PRODUCTION",
        "completed_utc": datetime.now(timezone.utc).isoformat(),
        "elapsed_s": round(time.time() - t_start, 2),
        "candidates_tested": len(summaries),
        "resolved_proven_rfi": sum(1 for s in summaries if s["verdict"] == "RESOLVED_PROVEN_RFI"),
        "unresolved_eti_count": sum(int(s["unresolved_eti"]) for s in summaries),
        "total_bytes_streamed": tot_bytes,
        "calibration": cal_sum,
        "candidates": summaries,
    }

    if args.dry_run:
        p = RES / f"{args.output_prefix}N40_DRYRUN_SUMMARY.json"
        p.write_text(json.dumps(out_sum, indent=2) + "\n", encoding="utf-8")
        print(f"[N40 DRY-RUN DONE] {p}", flush=True)
        return 0

    pref = args.output_prefix
    test_rows = [
        {
            "star": s["star"], "band_family": s["band_family"], "freq_mhz": s["freq_mhz"], "dist_pc": s["dist_pc"],
            "f1_drift_hz_s": s["f1"]["fitted_drift_hz_per_s"], "f1_off_spec": s["f1"]["max_off_spec_z"], "f1_off_top4": s["f1"]["max_off_top4_z"], "f1_off_pix": s["f1"]["max_off_pix_z"], "f1_excl": int(s["f1"]["excluded_by_f1"]),
            "f2_n_peers": s["f2"]["n_peers"], "f2_max_peer_top4": s["f2"]["max_peer_top4_z"], "f2_excl": int(s["f2"]["excluded_by_f2"]),
            "f3_wb_bw_mhz": s["f3"]["wb_bandwidth_mhz"], "f3_lookalikes": s["f3"]["n_lookalikes_found"], "f3_excl": int(s["f3"]["excluded_by_f3"]),
            "f4_mid_on_max": s["f4"]["mid_on_max"], "f4_mid_off_max": s["f4"]["mid_off_max"], "f4_excl": int(s["f4"]["excluded_by_f4"]),
            "f5_n_epochs": s["f5"]["n_epoch_scans"], "f5_ep_on_max": s["f5"]["ep_on_max"], "f5_ep_off_max": s["f5"]["ep_off_max"], "f5_excl": int(s["f5"]["excluded_by_f5"]),
            "verdict": s["verdict"], "unresolved_eti": s["unresolved_eti"],
            "exclusion_reasons": "; ".join(s["exclusion_reasons"]) if s["exclusion_reasons"] else "NONE",
            "bytes_streamed_mb": round(s["bytes_streamed"] / 1e6, 2),
        }
        for s in summaries
    ]
    write_csv(RES / f"{pref}N40_TEST_MATRIX.csv", test_rows)

    scan_rows = []
    wb_rows = []
    for s in summaries:
        for p in s["f2"]["peers"]:
            scan_rows.append({"candidate": s["star"], "test": "F2_PEER", "label": p.get("star_or_file", ""), "relation": p.get("relation", ""), "on_off": "PEER", "mjd": p.get("mjd", 0), "spec_z": p.get("match_spec_z", 0), "top4_z": p.get("match_top4_z", 0), "pix_z": p.get("match_pix_z", 0), "peak_freq_mhz": p.get("peak_freq_mhz", 0)})
        for e in s["f5"]["epochs"]:
            scan_rows.append({"candidate": s["star"], "test": "F5_EPOCH", "label": e.get("target_label", ""), "relation": f"dt={e.get('dt_days', 0)}d", "on_off": e.get("on_off", ""), "mjd": e.get("epoch_mjd", 0), "spec_z": e.get("match_spec_z", 0), "top4_z": e.get("match_top4_z", 0), "pix_z": e.get("match_pix_z", 0), "peak_freq_mhz": e.get("peak_freq_mhz", 0)})
        for w in s["f3"]["top_lookalikes"]:
            wb_rows.append({"candidate": s["star"], **w})

    write_csv(RES / f"{pref}N40_PEER_AND_EPOCH_SCANS.csv", scan_rows)
    write_csv(RES / f"{pref}N40_WIDEBAND_LOOKALIKES.csv", wb_rows, fieldnames=["candidate", "freq_mhz", "delta_khz", "on_top4_2nd", "off_top4_max", "on_spec_2nd", "off_spec_max", "on_time_pearson_r", "coarse_alias_rem_mhz", "comb_1mhz_rem_mhz"])
    write_csv(RES / f"{pref}N40_CALIBRATION_BENCHMARK.csv", cal_rows)
    np.savez_compressed(RES / f"{pref}n40_forensic_cutouts.npz", **npz_bundle)
    (RES / f"{pref}N40_FORENSIC_SUMMARY.json").write_text(json.dumps(out_sum, indent=2) + "\n", encoding="utf-8")
    print(f"[N40 PRODUCTION DONE] resolved_rfi={out_sum['resolved_proven_rfi']}/3, remaining_unresolved={out_sum['unresolved_eti_count']}, streamed={tot_bytes/1e9:.2f} GB", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
