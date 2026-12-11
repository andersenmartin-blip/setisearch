#!/usr/bin/env python3
"""Spor N46 Core Forensic Analyzer (100% Radio-Only, RAM-Only, Prospective Lock).

Implements Six-Pillar (Q1-Q6) exhaustive sub-ms periodic forensics on HIP60559
(11.176 Hz) and HIP59406 (7.247 Hz) from AGBT16A_999_238 (MJD 57583.95-57584.00):
  Q1: 5-window full-scan (293.5s) targeted exact-frequency & 2x/4x harmonic ON/OFF persistence
  Q2: Full L-band (1024-1926 MHz, 2464 channels) spectral localization vs ITU/FCC RFI bands
  Q3: Fine 13-DM bowtie (DM in [-92.9, +92.9]) & clean astronomical band excision test
  Q4: Same-session (HIP60866, 6 scans) + 36 independent-night (>10 deg) cross-sky peer audit
  Q5: Multi-product .gpuspec.0002.h5 (1.0s) & .gpuspec.0000.h5 (2.79 Hz) carrier activity check
  Q6: 1,000-trial (100 in --dry-run) real-sky GBT L-band calibration (recall, false_excl, null_fpr)
"""
from __future__ import annotations

import os
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")
os.environ.setdefault("HDF5_USE_FILE_LOCKING", "FALSE")

import argparse
import csv
import gc
import http.client
import io
import json
import math
import socket
import sys
import threading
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
WS46 = ROOT / "analysis_workspace/work_n46_20261211_hip60559_hip59406_subms_p1_radio_forensics"
INP46 = ROOT / "inputs_n46_20261211"
RES46 = WS46 / "results"
MANIFEST_PATH = INP46 / "n46_hip60559_hip59406_manifest.json"
PYDEPS_N10 = ROOT / "analysis_workspace/work_n10_20261127_bl_radio_blindspot_abacad/pydeps"
if str(PYDEPS_N10) not in sys.path:
    sys.path.insert(0, str(PYDEPS_N10))

import hdf5plugin  # noqa: E402,F401
import h5py  # noqa: E402
import numpy as np  # noqa: E402

N_TIME = 32768
SLICE_C0 = 512
SLICE_C1 = 1536
DOWNSAMPLE_F = 16
K_DM_COLD = 4148.808
P1_HARMONICS = (1, 2, 4, 8, 16)

# Locked Q1-Q6 forensic gates (prospective, zero_forced_negatives: true)
Q1_WINDOW_OFFSETS_S = (0.0, 60.0, 120.0, 180.0, 240.0)
Q1_OFF_Z_MIN = 7.0
Q1_MIN_OFF_SCANS = 2

Q2_PEAK_Z_MIN = 10.0
Q2_RFI_FRAC_MIN = 0.50
Q2_OFF_BAND_Z_MIN = 6.5

Q3_DM_GRID = (-92.9, -46.45, -23.22, -10.0, -5.0, -2.0, 0.0, 2.0, 5.0, 10.0, 23.22, 46.45, 92.9)
Q3_BOWTIE_SYM_MIN = 0.85
Q3_CLEAN_BAND_Z_MAX = 6.5

Q4_PEER_Z_MIN = 7.0
Q4_MIN_INDEP_NIGHTS = 3

KNOWN_LBAND_RFI_ALLOCATIONS = [
    (1164.0, 1300.0, "GNSS_ARNS_RADAR_1164_1300"),
    (1300.0, 1400.0, "ARSR4_AERO_RADAR_1300_1400"),
    (1525.0, 1559.0, "MSS_INMARSAT_LIGADO_1525_1559"),
    (1559.0, 1610.0, "GNSS_GPS_GLONASS_1559_1610"),
    (1610.0, 1626.5, "IRIDIUM_GLOBALSTAR_TDMA_1610_1626"),
    (1670.0, 1710.0, "MET_GOES_RADIOSONDE_1670_1710"),
]


class KeepAliveRangeFile(io.RawIOBase):
    """Persistent HTTPS Keep-Alive reader with parallel HDF5 chunk range prefetch."""

    def __init__(self, url: str, timeout: int = 45, block_sz: int = 131072) -> None:
        p = urllib.parse.urlparse(url)
        self.scheme = p.scheme or "https"
        self.host = p.netloc
        self.path = p.path + ("?" + p.query if p.query else "")
        self.timeout = timeout
        self.conn = None
        for att in range(1, 5):
            try:
                self.conn = self._make_conn()
                self.conn.request("HEAD", self.path, headers={"User-Agent": "SETIsearch-N46/1.0"})
                r = self.conn.getresponse()
                r.read()
                if r.status != 200:
                    raise IOError(f"HEAD HTTP {r.status} on {url}")
                self.size = int(r.getheader("Content-Length") or 0)
                break
            except Exception:
                self._close_conn()
                if att == 4:
                    raise
                time.sleep(0.5 * att)
        self.pos = 0
        self.bytes_read = 0
        self.n_reqs = 0
        self._cache: dict[int, bytes] = {}
        self.block_sz = int(block_sz)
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
        for att in range(1, 6):
            try:
                if self.conn is None:
                    self.conn = self._make_conn()
                self.conn.request("GET", self.path, headers={"Range": f"bytes={lo}-{hi}", "User-Agent": "SETIsearch-N46/1.0"})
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
            for att in range(1, 6):
                conn = getattr(tls, "conn", None)
                try:
                    if conn is None:
                        conn = self._make_conn()
                        tls.conn = conn
                    conn.request("GET", self.path, headers={"Range": f"bytes={lo}-{hi}", "User-Agent": "SETIsearch-N46/1.0"})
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
                    time.sleep(min(1.5 * att, 8))
            raise IOError(f"Failed prefetch {lo}-{hi}")

        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=min(workers, len(merged))) as ex:
            fetched = list(ex.map(_fetch_span, merged))
        self._pf_spans.extend(fetched)
        self._pf_spans.sort(key=lambda s: s[0])
        self._pf_starts = [s[0] for s in self._pf_spans]

    def _lookup_prefetched(self, lo: int, hi: int) -> bytes | None:
        import bisect
        if not self._pf_starts:
            return None
        idx = bisect.bisect_right(self._pf_starts, lo) - 1
        if idx >= 0:
            s_lo, s_hi, s_data = self._pf_spans[idx]
            if lo >= s_lo and hi <= s_hi:
                return s_data[lo - s_lo : hi - s_lo + 1]
        return None

    def readinto(self, b) -> int:
        n = min(len(b), self.size - self.pos)
        if n <= 0:
            return 0
        hit = self._lookup_prefetched(self.pos, self.pos + n - 1)
        if hit is not None:
            b[:n] = hit
            self.pos += n
            return n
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
        self._close_conn()
        super().close()


def stream_h5_slab(url: str, t0: int, t1: int, c0: int, c1: int) -> tuple[np.ndarray, float, float, float, int]:
    """Stream exact chunk-prefetched 3D/2D HDF5 slab [t0:t1, 0, c0:c1] directly into RAM."""
    last_err = None
    for att in range(1, 5):
        rf = None
        try:
            rf = KeepAliveRangeFile(url, timeout=45, block_sz=131072)
            with h5py.File(rf, "r") as hf:
                ds = hf["data"]
                at = dict(ds.attrs)
                fch1 = float(at["fch1"])
                foff = float(at["foff"])
                tsamp = float(at["tsamp"])
                t1_eff = min(int(t1), int(ds.shape[0]))
                c1_eff = min(int(c1), int(ds.shape[-1]))
                if ds.chunks and hasattr(ds.id, "get_chunk_info_by_coord"):
                    ct = int(ds.chunks[0])
                    cc = int(ds.chunks[-1])
                    tc0, tc1 = (t0 // ct) * ct, ((t1_eff - 1) // ct) * ct
                    cc0, cc1 = (c0 // cc) * cc, ((c1_eff - 1) // cc) * cc
                    ranges = []
                    for t_off in range(tc0, tc1 + 1, ct):
                        for c_off in range(cc0, cc1 + 1, cc):
                            coord = (t_off, 0, c_off) if ds.ndim == 3 else (t_off, c_off)
                            ci = ds.id.get_chunk_info_by_coord(coord)
                            if ci is not None and ci.byte_offset is not None and ci.size > 0:
                                ranges.append((int(ci.byte_offset), int(ci.byte_offset) + int(ci.size) - 1))
                    if ranges:
                        rf.prefetch_exact_ranges(ranges, workers=6)
                arr = np.asarray(ds[t0:t1_eff, 0, c0:c1_eff] if ds.ndim == 3 else ds[t0:t1_eff, c0:c1_eff], dtype=np.float32)
            return arr, fch1, foff, tsamp, int(rf.bytes_read)
        except Exception as exc:
            last_err = exc
            time.sleep(min(2 * att, 8))
        finally:
            if rf is not None:
                rf.close()
    raise RuntimeError(f"Failed streaming {url}: {last_err}")


def sanitize_and_downsample(raw: np.ndarray, fch1: float, foff: float, c0: int) -> dict:
    """Identical N45 raw RFI hygiene + 16-ch averaging -> normalized float32 dynamic spectrum."""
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
    raw_mask &= (np.mean(np.abs(z_sub) > 6.0, axis=0) < 0.03)

    inv_rms = np.where(raw_mask, 1.0 / np.maximum(rms, 1e-9), 0.0).astype(np.float32)
    z_raw = (raw - med) * inv_rms
    z_raw *= raw_mask.astype(np.float32)

    n_bands = c_len // DOWNSAMPLE_F
    z_grp = z_raw.reshape(t_len, n_bands, DOWNSAMPLE_F)
    valid_cnt = raw_mask.reshape(n_bands, DOWNSAMPLE_F).sum(axis=1)
    band_mask = valid_cnt >= 6
    scale_grp = np.where(valid_cnt > 0, 1.0 / np.sqrt(np.maximum(valid_cnt, 1)), 0.0).astype(np.float32)
    spec = z_grp.sum(axis=2) * scale_grp
    spec[:, ~band_mask] = 0.0

    sub_b = spec[::4, :]
    b_med = np.median(sub_b, axis=0).astype(np.float32)
    b_rms = np.median(np.abs(sub_b - b_med), axis=0).astype(np.float32) * np.float32(1.4826022)
    good_b = band_mask & (b_rms > 0.25) & (b_rms < 3.0)
    inv_b = np.where(good_b, 1.0 / np.maximum(b_rms, 1e-9), 0.0).astype(np.float32)
    spec = (spec - b_med) * inv_b
    spec[:, ~good_b] = 0.0

    n_blk = t_len // 1024
    if n_blk >= 1:
        blk_hp = spec[: n_blk * 1024].reshape(n_blk, 1024, n_bands).mean(axis=1, keepdims=True)
        spec[: n_blk * 1024] -= np.repeat(blk_hp, 1024, axis=1).reshape(n_blk * 1024, n_bands)
        spec[:, ~good_b] = 0.0

    ch_centers_raw = fch1 + foff * (c0 + np.arange(c_len, dtype=np.float64))
    band_freqs = ch_centers_raw.reshape(n_bands, DOWNSAMPLE_F).mean(axis=1)
    return {
        "spec": spec.astype(np.float32),
        "band_mask": good_b,
        "band_freqs_mhz": band_freqs,
        "raw_mask": raw_mask,
        "raw_freqs_mhz": ch_centers_raw,
        "n_valid_bands": int(good_b.sum()),
        "rfi_masked_pct": 100.0 * (1.0 - int(raw_mask.sum()) / float(c_len)),
    }


def make_zdm_clean(spec: np.ndarray, band_mask: np.ndarray) -> np.ndarray:
    n_ok = max(1, int(band_mask.sum()))
    cm = np.sum(spec, axis=1, keepdims=True) / np.float32(n_ok)
    sp = np.clip(spec - cm, -5.5, 5.5)
    sp[:, ~band_mask] = 0.0
    return sp.astype(np.float32)


def dedisperse_bands(spec: np.ndarray, band_mask: np.ndarray, band_freqs_mhz: np.ndarray, dm: float, dt_s: float) -> np.ndarray:
    n_t = spec.shape[0]
    cols = np.flatnonzero(band_mask)
    if cols.size == 0:
        return np.zeros(n_t, dtype=np.float32)
    if abs(dm) < 1e-6:
        acc = np.sum(spec[:, cols], axis=1)
    else:
        f_ref = float(np.max(band_freqs_mhz))
        shifts = np.rint((K_DM_COLD * dm * (band_freqs_mhz ** -2 - f_ref ** -2)) / dt_s).astype(np.int32)
        acc = np.zeros(n_t, dtype=np.float32)
        for col in cols:
            sh = int(shifts[col])
            if sh == 0:
                acc += spec[:, col]
            elif 0 < sh < n_t:
                acc[: n_t - sh] += spec[sh:, col]
            elif sh < 0 and (-sh) < n_t:
                k = -sh
                acc[k:] += spec[: n_t - k, col]
    ts = acc / np.float32(math.sqrt(float(cols.size)))
    sub = ts[::8]
    med = float(np.median(sub))
    rms = float(np.median(np.abs(sub - med))) * 1.4826022
    if rms > 1e-6:
        ts = (ts - np.float32(med)) / np.float32(rms)
    return ts


def wh_chi2_to_gauss(sum_exp: np.ndarray | float, H: int) -> np.ndarray | float:
    mean_exp = np.maximum(sum_exp, 0.0) / float(H)
    b = 1.0 - 1.0 / (9.0 * float(H))
    s = math.sqrt(1.0 / (9.0 * float(H)))
    return (np.power(mean_exp, 1.0 / 3.0) - b) / s


def fft_exp_norm(ts: np.ndarray) -> np.ndarray:
    pwr = np.abs(np.fft.rfft(ts - np.median(ts))) ** 2
    blk_sz = 128
    n_blk = len(pwr) // blk_sz
    loc_med = np.median(pwr[: n_blk * blk_sz].reshape(n_blk, blk_sz), axis=1)
    norm_med = np.repeat(np.maximum(loc_med, 1e-12), blk_sz)
    if len(norm_med) < len(pwr):
        norm_med = np.concatenate([norm_med, np.full(len(pwr) - len(norm_med), norm_med[-1])])
    return pwr / (norm_med / math.log(2.0))


def targeted_p1_z(spec: np.ndarray, band_mask: np.ndarray, band_freqs_mhz: np.ndarray, dt_s: float, f0_hz: float, dm: float, tol_hz: float = 0.25) -> tuple[float, float, int]:
    if not np.any(band_mask):
        return 0.0, f0_hz, 1
    sp_use = np.clip(spec, -6.0, 6.0) if abs(dm) < 1e-6 else make_zdm_clean(spec, band_mask)
    sp_use[:, ~band_mask] = 0.0
    ts = dedisperse_bands(sp_use, band_mask, band_freqs_mhz, dm, dt_s)
    p_exp = fft_exp_norm(ts)
    freqs = np.fft.rfftfreq(len(ts), d=dt_s)
    ks = np.flatnonzero(np.abs(freqs - f0_hz) <= tol_hz)
    if ks.size == 0:
        return 0.0, f0_hz, 1
    best_z, best_f, best_h = -1e9, f0_hz, 1
    for H in P1_HARMONICS:
        for k in ks:
            if k * H >= len(p_exp):
                continue
            z = float(wh_chi2_to_gauss(float(np.sum(p_exp[k * np.arange(1, H + 1)])), H))
            if z > best_z:
                best_z, best_f, best_h = z, float(freqs[k]), H
    return float(best_z), float(best_f), int(best_h)


def eval_multi_harmonic_target(spec: np.ndarray, band_mask: np.ndarray, band_freqs_mhz: np.ndarray, dt_s: float, f0_hz: float, dm: float = 0.0) -> dict:
    z1, f1, h1 = targeted_p1_z(spec, band_mask, band_freqs_mhz, dt_s, f0_hz, dm, tol_hz=0.20)
    z2, f2, h2 = targeted_p1_z(spec, band_mask, band_freqs_mhz, dt_s, 2.0 * f0_hz, dm, tol_hz=0.30)
    z4, f4, h4 = targeted_p1_z(spec, band_mask, band_freqs_mhz, dt_s, 4.0 * f0_hz, dm, tol_hz=0.45)
    pairs = [(z1, f1, h1, "1x"), (z2, f2, h2, "2x"), (z4, f4, h4, "4x")]
    best = max(pairs, key=lambda r: r[0])
    return {
        "z_1x": round(z1, 3), "f_1x_hz": round(f1, 4), "h_1x": h1,
        "z_2x": round(z2, 3), "z_4x": round(z4, 3),
        "z_max": round(best[0], 3), "best_freq_hz": round(best[1], 4), "best_h": best[2], "best_mult": best[3],
    }


def match_lband_allocation(freq_mhz: float) -> str:
    for flo, fhi, tag in KNOWN_LBAND_RFI_ALLOCATIONS:
        if flo <= freq_mhz <= fhi:
            return tag
    return "CLEAN_UNALLOCATED"


def process_target_q1_q2_q3_q5(args: tuple[dict, bool]) -> dict:
    t, dry_run = args
    star = t["star"]
    f0 = float(t["f0_hz"])
    q1_rows = []
    q2_subband_rows = []
    q3_rows = []
    q5_rows = []
    rx_bytes = 0

    win_offsets = Q1_WINDOW_OFFSETS_S[:2] if dry_run else Q1_WINDOW_OFFSETS_S
    q1_off_scan_peaks: dict[str, float] = {}
    q1_on_scan_peaks: dict[str, float] = {}

    # Q1: 5 non-overlapping windows across full 293.5s scan
    for s in t["scans"]:
        role = s["role"]
        on_off = s["on_off"]
        scan_max_z = -1e9
        for w_idx, t_sec in enumerate(win_offsets):
            raw, fch1, foff, tsamp, br = stream_h5_slab(s["url_0001"], int(round(t_sec / 0.000349525333)), int(round(t_sec / 0.000349525333)) + N_TIME, SLICE_C0, SLICE_C1)
            rx_bytes += br
            # Pad if slightly short at end
            if raw.shape[0] < N_TIME:
                continue
            san = sanitize_and_downsample(raw, fch1, foff, SLICE_C0)
            res = eval_multi_harmonic_target(san["spec"], san["band_mask"], san["band_freqs_mhz"], tsamp, f0, dm=0.0)
            q1_rows.append({
                "star": star, "target_f0_hz": f0, "role": role, "on_off": on_off,
                "window_idx": w_idx, "t_start_s": t_sec, "rfi_masked_pct": round(san["rfi_masked_pct"], 2),
                **res,
            })
            scan_max_z = max(scan_max_z, float(res["z_max"]))
        if on_off == "OFF":
            q1_off_scan_peaks[role] = scan_max_z
        else:
            q1_on_scan_peaks[role] = scan_max_z

    # Q2: Full L-band (0:2464 channels -> 154 sub-bands of 16 raw ch = 5.86 MHz each, matching N45)
    q2_scans = t["scans"][:2] if dry_run else t["scans"]
    q2_profile_on_max = np.zeros(154, dtype=np.float64)
    q2_profile_off_max = np.zeros(154, dtype=np.float64)
    q2_freqs_mhz = np.zeros(154, dtype=np.float64)
    for s in q2_scans:
        raw_full, fch1, foff, tsamp, br = stream_h5_slab(s["url_0001"], 0, N_TIME, 0, 2464)
        rx_bytes += br
        san_full = sanitize_and_downsample(raw_full, fch1, foff, 0)
        spec_154 = san_full["spec"]
        mask_154 = san_full["band_mask"]
        freqs_154 = san_full["band_freqs_mhz"]
        for sb in range(154):
            sub_sp = spec_154[:, sb : sb + 1]
            sub_mk = mask_154[sb : sb + 1]
            sub_fq = freqs_154[sb : sb + 1]
            sb_freq = float(sub_fq[0])
            q2_freqs_mhz[sb] = sb_freq
            alloc = match_lband_allocation(sb_freq)
            if bool(sub_mk[0]):
                res_sb = eval_multi_harmonic_target(sub_sp, sub_mk, sub_fq, tsamp, f0, dm=0.0)
                z_sb = float(res_sb["z_max"])
            else:
                z_sb = 0.0
            if s["on_off"] == "ON":
                q2_profile_on_max[sb] = max(q2_profile_on_max[sb], z_sb)
            else:
                q2_profile_off_max[sb] = max(q2_profile_off_max[sb], z_sb)
            q2_subband_rows.append({
                "star": star, "target_f0_hz": f0, "role": s["role"], "on_off": s["on_off"],
                "subband_idx": sb, "freq_mhz": round(sb_freq, 3), "allocation": alloc, "z_max": round(z_sb, 3),
            })

    # Q3: 13-DM bowtie + clean-band excision on trigger ON scan (A2 for HIP60559, A1 for HIP59406)
    trig_scan = t["scans"][2] if star == "HIP60559" else t["scans"][0]
    raw_trig, fch1, foff, tsamp, br = stream_h5_slab(trig_scan["url_0001"], 0, N_TIME, SLICE_C0, SLICE_C1)
    rx_bytes += br
    san_trig = sanitize_and_downsample(raw_trig, fch1, foff, SLICE_C0)
    z_clean_band_mask = san_trig["band_mask"].copy()
    for i_b, bf in enumerate(san_trig["band_freqs_mhz"]):
        if match_lband_allocation(float(bf)) != "CLEAN_UNALLOCATED":
            z_clean_band_mask[i_b] = False

    bowtie_map: dict[float, float] = {}
    for dm_val in Q3_DM_GRID:
        res_dm = eval_multi_harmonic_target(san_trig["spec"], san_trig["band_mask"], san_trig["band_freqs_mhz"], tsamp, f0, dm=float(dm_val))
        res_cln = eval_multi_harmonic_target(san_trig["spec"], z_clean_band_mask, san_trig["band_freqs_mhz"], tsamp, f0, dm=float(dm_val))
        bowtie_map[float(dm_val)] = float(res_dm["z_max"])
        q3_rows.append({
            "star": star, "scan_role": trig_scan["role"], "target_f0_hz": f0,
            "dm_pc_cm3": float(dm_val), "z_all_unmasked": res_dm["z_max"],
            "z_clean_astro_only": res_cln["z_max"], "n_clean_astro_bands": int(z_clean_band_mask.sum()),
        })

    # Q5: Multi-product .0002.h5 (1.0s) & .0000.h5 (2.79 Hz) around peak RFI allocation sub-band
    pk_sb = int(np.argmax(q2_profile_on_max))
    pk_freq_mhz = float(q2_freqs_mhz[pk_sb])
    for s in t["scans"][:2] if dry_run else t["scans"]:
        # .0002.h5 header & +/- 10 MHz slab
        rf2 = KeepAliveRangeFile(s["url_0002"], timeout=35)
        with h5py.File(rf2, "r") as hf2:
            ds2 = hf2["data"]
            f1_2, fo_2 = float(ds2.attrs["fch1"]), float(ds2.attrs["foff"])
            c_pk2 = int(round((pk_freq_mhz - f1_2) / fo_2))
            dc2 = max(16, int(round(10.0 / abs(fo_2))))
            c0_2, c1_2 = max(0, c_pk2 - dc2), min(int(ds2.shape[-1]), c_pk2 + dc2)
            arr2 = np.asarray(ds2[:, 0, c0_2:c1_2] if ds2.ndim == 3 else ds2[:, c0_2:c1_2], dtype=np.float32)
            rx_bytes += int(rf2.bytes_read)
        rf2.close()
        med2 = np.median(arr2, axis=0)
        rms2 = np.maximum(np.median(np.abs(arr2 - med2), axis=0) * 1.4826022, 1e-6)
        z2_pk = float(np.max((arr2 - med2) / rms2))
        frac_2 = float(np.mean(np.max((arr2 - med2) / rms2, axis=1) >= 6.0))

        # .0000.h5 +/- 50 kHz slab around pk_freq_mhz
        rf0 = KeepAliveRangeFile(s["url_0000"], timeout=35)
        with h5py.File(rf0, "r") as hf0:
            ds0 = hf0["data"]
            f1_0, fo_0 = float(ds0.attrs["fch1"]), float(ds0.attrs["foff"])
            c_pk0 = int(round((pk_freq_mhz - f1_0) / fo_0))
            dc0 = max(512, int(round(0.05 / abs(fo_0))))
            c0_0, c1_0 = max(0, c_pk0 - dc0), min(int(ds0.shape[-1]), c_pk0 + dc0)
            arr0 = np.asarray(ds0[:8, 0, c0_0:c1_0] if ds0.ndim == 3 else ds0[:8, c0_0:c1_0], dtype=np.float32)
            rx_bytes += int(rf0.bytes_read)
        rf0.close()
        sp0 = np.mean(arr0, axis=0)
        m0 = float(np.median(sp0))
        r0 = max(float(np.median(np.abs(sp0 - m0))) * 1.4826022, 1e-6)
        z0_pk = float(np.max((sp0 - m0) / r0))
        n0_gt10 = int(np.sum(((sp0 - m0) / r0) >= 10.0))

        q5_rows.append({
            "star": star, "role": s["role"], "on_off": s["on_off"], "probe_freq_mhz": round(pk_freq_mhz, 3),
            "med0002_peak_z": round(z2_pk, 2), "med0002_burst_frac": round(frac_2, 4),
            "fine0000_peak_z": round(z0_pk, 2), "fine0000_ch_gt10": n0_gt10,
        })

    # Pillar Q1-Q3 objective evaluations
    n_off_ge7 = sum(1 for v in q1_off_scan_peaks.values() if v >= Q1_OFF_Z_MIN)
    q1_trig = n_off_ge7 >= Q1_MIN_OFF_SCANS

    alloc_on_excess = sum(max(0.0, float(q2_profile_on_max[i]) - 3.0) for i in range(154) if match_lband_allocation(float(q2_freqs_mhz[i])) != "CLEAN_UNALLOCATED")
    tot_on_excess = sum(max(0.0, float(q2_profile_on_max[i]) - 3.0) for i in range(154))
    rfi_frac = alloc_on_excess / max(tot_on_excess, 1e-6)
    pk_alloc = match_lband_allocation(pk_freq_mhz)
    pk_on_z = float(q2_profile_on_max[pk_sb])
    pk_off_z = float(q2_profile_off_max[pk_sb])
    q2_trig = (pk_on_z >= Q2_PEAK_Z_MIN) and (pk_alloc != "CLEAN_UNALLOCATED") and (rfi_frac >= Q2_RFI_FRAC_MIN) and (pk_off_z >= Q2_OFF_BAND_Z_MIN)

    z_dm0 = bowtie_map[0.0]
    z_max_hi_dm = max(v for dm, v in bowtie_map.items() if abs(dm) >= 5.0)
    sym_23 = min(bowtie_map[-23.22], bowtie_map[23.22]) / max(bowtie_map[-23.22], bowtie_map[23.22], 1e-6)
    sym_46 = min(bowtie_map[-46.45], bowtie_map[46.45]) / max(bowtie_map[-46.45], bowtie_map[46.45], 1e-6)
    max_clean_dm0 = max(r["z_clean_astro_only"] for r in q3_rows if abs(r["dm_pc_cm3"]) < 1e-6)
    q3_narrow_collapse = (z_dm0 >= z_max_hi_dm * 0.95) and (max(sym_23, sym_46) >= Q3_BOWTIE_SYM_MIN) and (max_clean_dm0 < Q3_CLEAN_BAND_Z_MAX)
    q3_broadband_dm0_spike = (z_dm0 >= 2.0 * max(z_max_hi_dm, 1.0)) and (max(sym_23, sym_46) >= Q3_BOWTIE_SYM_MIN)
    q3_trig = q3_narrow_collapse or q3_broadband_dm0_spike

    print(
        f"  [Target {star}] f0={f0}Hz | Q1 off>=7={n_off_ge7}/3 ({q1_trig}) | "
        f"Q2 pk={pk_freq_mhz:.1f}MHz({pk_alloc}, ON={pk_on_z:.1f}, OFF={pk_off_z:.1f}, frac={rfi_frac:.2f}) ({q2_trig}) | "
        f"Q3 dm0={z_dm0:.1f} vs hiDM={z_max_hi_dm:.1f} cln={max_clean_dm0:.1f} sym={max(sym_23,sym_46):.2f} ({q3_trig}) | rx={rx_bytes/(1<<20):.1f}MB",
        flush=True,
    )
    return {
        "star": star, "rx_bytes": rx_bytes,
        "q1_rows": q1_rows, "q2_rows": q2_subband_rows, "q3_rows": q3_rows, "q5_rows": q5_rows,
        "q2_profile_on": q2_profile_on_max, "q2_profile_off": q2_profile_off_max, "q2_freqs": q2_freqs_mhz,
        "summary": {
            "star": star, "f0_hz": f0,
            "q1_off_scan_peaks": {k: round(v, 3) for k, v in q1_off_scan_peaks.items()},
            "q1_on_scan_peaks": {k: round(v, 3) for k, v in q1_on_scan_peaks.items()},
            "q1_off_ge7_count": n_off_ge7, "q1_triggered": q1_trig,
            "q2_peak_freq_mhz": round(pk_freq_mhz, 3), "q2_peak_alloc": pk_alloc,
            "q2_peak_on_z": round(pk_on_z, 3), "q2_peak_off_z": round(pk_off_z, 3),
            "q2_rfi_excess_frac": round(rfi_frac, 4), "q2_triggered": q2_trig,
            "q3_dm0_z": round(z_dm0, 3), "q3_max_hi_dm_z": round(z_max_hi_dm, 3),
            "q3_sym_23": round(sym_23, 3), "q3_sym_46": round(sym_46, 3),
            "q3_clean_astro_z_dm0": round(max_clean_dm0, 3), "q3_triggered": q3_trig,
        },
        "clean_template_hint": {"spec": san_trig["spec"], "band_mask": san_trig["band_mask"], "band_freqs_mhz": san_trig["band_freqs_mhz"], "dt_s": tsamp} if star == "HIP59406" else None,
    }


def process_peer_scan(args: tuple[str, dict, float, float]) -> dict:
    peer_type, scan, sep_deg, _ = args
    raw, fch1, foff, tsamp, br = stream_h5_slab(scan["url_0001"], 0, N_TIME, SLICE_C0, SLICE_C1)
    san = sanitize_and_downsample(raw, fch1, foff, SLICE_C0)
    r605 = eval_multi_harmonic_target(san["spec"], san["band_mask"], san["band_freqs_mhz"], tsamp, 11.176, dm=0.0)
    r594 = eval_multi_harmonic_target(san["spec"], san["band_mask"], san["band_freqs_mhz"], tsamp, 7.247, dm=0.0)
    return {
        "row": {
            "peer_type": peer_type, "star": scan["star"], "role": scan["role"], "on_off": scan["on_off"],
            "mjd": float(scan["mjd"]), "mjd_night": int(float(scan["mjd"])), "sep_deg": round(sep_deg, 3),
            "rfi_masked_pct": round(san["rfi_masked_pct"], 2),
            "hip60559_z1x": r605["z_1x"], "hip60559_zmax": r605["z_max"], "hip60559_mult": r605["best_mult"],
            "hip59406_z1x": r594["z_1x"], "hip59406_zmax": r594["z_max"], "hip59406_mult": r594["best_mult"],
        },
        "rx_bytes": br,
        "is_clean_ref": san["rfi_masked_pct"] < 15.0 and scan["on_off"] == "OFF",
        "template": {"spec": san["spec"], "band_mask": san["band_mask"], "band_freqs_mhz": san["band_freqs_mhz"], "dt_s": tsamp, "star": scan["star"], "rfi": san["rfi_masked_pct"]} if san["rfi_masked_pct"] < 15.0 else None,
    }


def _q6_worker(task: tuple[int, str, float, np.ndarray, np.ndarray, np.ndarray, float]) -> dict:
    tid, arm, f0, tmpl_spec, bmask, bfreqs, dt_s = task
    rng = np.random.default_rng(46000 + tid)
    n_t, n_b = tmpl_spec.shape
    # Generate 2 OFF noise slices & 1 ON slice via independent circular shifts + slight Gaussian jitter
    shifts = rng.integers(500, n_t - 500, size=3)
    on_sp = np.roll(tmpl_spec, int(shifts[0]), axis=0).copy()
    off1_sp = np.roll(tmpl_spec, int(shifts[1]), axis=0).copy()
    off2_sp = np.roll(tmpl_spec, int(shifts[2]), axis=0).copy()

    inj_dm = 0.0
    if arm == "SIGNAL_ON_ONLY":
        inj_dm = float(rng.uniform(3.0, 18.0))
        f_ref = float(np.max(bfreqs))
        delays = (K_DM_COLD * inj_dm * (bfreqs ** -2 - f_ref ** -2)) / dt_s
        amp = float(rng.uniform(0.32, 0.52))
        t_axis = np.arange(n_t, dtype=np.float32)
        period_samp = 1.0 / (f0 * dt_s)
        phase0 = float(rng.uniform(0.0, period_samp))
        width = float(rng.uniform(1.8, 3.5))
        cols = np.flatnonzero(bmask)
        for col in cols:
            ph = ((t_axis - phase0 - delays[col]) % period_samp)
            ph = np.minimum(ph, period_samp - ph)
            pulse = amp * np.exp(-0.5 * (ph / width) ** 2)
            on_sp[:, col] += pulse.astype(np.float32)

    on_res = eval_multi_harmonic_target(on_sp, bmask, bfreqs, dt_s, f0, dm=inj_dm if inj_dm > 0 else 0.0)
    off1_res = eval_multi_harmonic_target(off1_sp, bmask, bfreqs, dt_s, f0, dm=0.0)
    off2_res = eval_multi_harmonic_target(off2_sp, bmask, bfreqs, dt_s, f0, dm=0.0)
    # Also test Q3 DM bowtie & clean astro excision (mirroring exact locked Q3 rules)
    z_dm0 = float(eval_multi_harmonic_target(on_sp, bmask, bfreqs, dt_s, f0, dm=0.0)["z_max"])
    z_dm_hi = max(float(eval_multi_harmonic_target(on_sp, bmask, bfreqs, dt_s, f0, dm=d)["z_max"]) for d in (5.0, 10.0, 23.22))
    z_pos46 = float(eval_multi_harmonic_target(on_sp, bmask, bfreqs, dt_s, f0, dm=46.45)["z_max"])
    z_neg46 = float(eval_multi_harmonic_target(on_sp, bmask, bfreqs, dt_s, f0, dm=-46.45)["z_max"])
    sym_46 = min(z_pos46, z_neg46) / max(z_pos46, z_neg46, 1e-6)
    cln_mask = bmask.copy()
    for ib, bf in enumerate(bfreqs):
        if match_lband_allocation(float(bf)) != "CLEAN_UNALLOCATED":
            cln_mask[ib] = False
    z_cln = float(eval_multi_harmonic_target(on_sp, cln_mask, bfreqs, dt_s, f0, dm=0.0)["z_max"])

    q1_false = (float(off1_res["z_max"]) >= Q1_OFF_Z_MIN) and (float(off2_res["z_max"]) >= Q1_OFF_Z_MIN)
    q3_false = ((z_dm0 >= z_dm_hi * 0.95) and (sym_46 >= Q3_BOWTIE_SYM_MIN) and (z_cln < Q3_CLEAN_BAND_Z_MAX)) or (
        (z_dm0 >= 2.0 * max(z_dm_hi, 1.0)) and (sym_46 >= Q3_BOWTIE_SYM_MIN)
    )
    false_excl = 1 if (arm == "SIGNAL_ON_ONLY" and q1_false and q3_false) else 0
    detected = 1 if (float(on_res["z_max"]) >= 7.0) else 0
    null_fp = 1 if (arm == "NULL_NOISE" and float(on_res["z_max"]) >= 7.0 and not q1_false) else 0
    return {
        "trial_id": tid, "arm": arm, "f0_hz": f0, "inj_dm": round(inj_dm, 2),
        "on_z_max": on_res["z_max"], "off1_z": off1_res["z_max"], "off2_z": off2_res["z_max"],
        "z_dm0": round(z_dm0, 3), "z_clean": round(z_cln, 3),
        "detected": detected, "false_exclusion": false_excl, "null_fp": null_fp,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--output-prefix", default="")
    args = ap.parse_args()

    t_start = time.time()
    pref = args.output_prefix or ("dry_" if args.dry_run else "")
    RES46.mkdir(parents=True, exist_ok=True)
    man = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))

    print(f"[N46 Forensics] Mode={'DRY-RUN' if args.dry_run else 'PRODUCTION'} starting...", flush=True)
    total_rx_bytes = 0

    # 1. Targets (Q1, Q2, Q3, Q5) in parallel across 2 target workers
    t_args = [(t, args.dry_run) for t in man["targets"]]
    with ProcessPoolExecutor(max_workers=2) as ex:
        t_results = list(ex.map(process_target_q1_q2_q3_q5, t_args))
    total_rx_bytes += sum(r["rx_bytes"] for r in t_results)

    # 2. Same-session + 36 independent-night peers (Q4)
    peer_tasks = []
    for p in man["same_session_peers"]:
        scans_use = p["scans"][:2] if args.dry_run else p["scans"]
        for s in scans_use:
            peer_tasks.append(("SAME_SESSION_AGBT16A_999_238", {**s, "star": p["star"]}, float(p["sep_from_targets_deg"]), 0.0))
    indep_use = man["independent_night_peers"][:6] if args.dry_run else man["independent_night_peers"]
    for p in indep_use:
        peer_tasks.append(("INDEP_NIGHT_CROSS_SKY", p, float(p["sep_from_targets_deg"]), 0.0))

    print(f"[N46 Q4] Streaming {len(peer_tasks)} peer scans across 4 workers...", flush=True)
    with ProcessPoolExecutor(max_workers=4) as ex:
        peer_out = list(ex.map(process_peer_scan, peer_tasks))
    total_rx_bytes += sum(x["rx_bytes"] for x in peer_out)
    q4_rows = [x["row"] for x in peer_out]

    # Pick cleanest real OFF peer template for Q6 calibration
    clean_tmpls = [x["template"] for x in peer_out if x["template"] is not None]
    if not clean_tmpls:
        # Fallback to lowest-RFI peer scan already downloaded
        best_idx = min(range(len(peer_out)), key=lambda i: peer_out[i]["row"]["rfi_masked_pct"])
        raw_fb, f1_fb, fo_fb, ts_fb, _ = stream_h5_slab(peer_tasks[best_idx][1]["url_0001"], 0, N_TIME, SLICE_C0, SLICE_C1)
        s_fb = sanitize_and_downsample(raw_fb, f1_fb, fo_fb, SLICE_C0)
        ref_tmpl = {"spec": s_fb["spec"], "band_mask": s_fb["band_mask"], "band_freqs_mhz": s_fb["band_freqs_mhz"], "dt_s": ts_fb, "star": peer_tasks[best_idx][1]["star"], "rfi": s_fb["rfi_masked_pct"]}
    else:
        ref_tmpl = min(clean_tmpls, key=lambda x: x["rfi"])
    print(f"[N46 Q6] Using clean GBT_L template {ref_tmpl['star']} (RFI={ref_tmpl['rfi']:.2f}%)", flush=True)

    # 3. Pillar Q6 Calibration (1,000 trials in prod, 100 in dry-run)
    n_sig_per_f0 = 25 if args.dry_run else 250
    n_null = 50 if args.dry_run else 500
    q6_tasks = []
    tid = 1
    for f0_val in (11.176, 7.247):
        for _ in range(n_sig_per_f0):
            q6_tasks.append((tid, "SIGNAL_ON_ONLY", f0_val, ref_tmpl["spec"], ref_tmpl["band_mask"], ref_tmpl["band_freqs_mhz"], ref_tmpl["dt_s"]))
            tid += 1
    for i in range(n_null):
        f0_val = 11.176 if i % 2 == 0 else 7.247
        q6_tasks.append((tid, "NULL_NOISE", f0_val, ref_tmpl["spec"], ref_tmpl["band_mask"], ref_tmpl["band_freqs_mhz"], ref_tmpl["dt_s"]))
        tid += 1
    with ProcessPoolExecutor(max_workers=4) as ex:
        q6_rows = list(ex.map(_q6_worker, q6_tasks))

    sig_rows = [r for r in q6_rows if r["arm"] == "SIGNAL_ON_ONLY"]
    null_rows = [r for r in q6_rows if r["arm"] == "NULL_NOISE"]
    q6_summary = {
        "n_trials_total": len(q6_rows),
        "n_signal_trials": len(sig_rows),
        "n_null_trials": len(null_rows),
        "signal_recall_pct": round(100.0 * sum(r["detected"] for r in sig_rows) / len(sig_rows), 3),
        "false_exclusion_pct": round(100.0 * sum(r["false_exclusion"] for r in sig_rows) / len(sig_rows), 3),
        "null_fpr_pct": round(100.0 * sum(r["null_fp"] for r in null_rows) / len(null_rows), 3),
        "template_star": ref_tmpl["star"],
        "template_rfi_pct": round(ref_tmpl["rfi"], 2),
    }

    # Summarize Q4 per target
    indep_rows = [r for r in q4_rows if r["peer_type"] == "INDEP_NIGHT_CROSS_SKY"]
    sess_rows = [r for r in q4_rows if r["peer_type"] == "SAME_SESSION_AGBT16A_999_238"]
    q4_stats = {}
    for st, key_z in (("HIP60559", "hip60559_zmax"), ("HIP59406", "hip59406_zmax")):
        nights_hit = sorted({r["mjd_night"] for r in indep_rows if float(r[key_z]) >= Q4_PEER_Z_MIN})
        sess_hit = sum(1 for r in sess_rows if float(r[key_z]) >= Q4_PEER_Z_MIN)
        max_indep_z = max((float(r[key_z]) for r in indep_rows), default=0.0)
        q4_stats[st] = {
            "indep_nights_hit": len(nights_hit),
            "indep_nights_total": len({r["mjd_night"] for r in indep_rows}),
            "same_session_hip60866_hits": sess_hit,
            "same_session_scans_total": len(sess_rows),
            "max_indep_peer_z": round(max_indep_z, 3),
            "q4_triggered": len(nights_hit) >= Q4_MIN_INDEP_NIGHTS,
        }

    # Write CSV outputs + NPZ + Summary JSON
    def write_csv(path: Path, rows: list[dict]) -> None:
        if not rows:
            return
        with path.open("w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)

    write_csv(RES46 / f"{pref}N46_Q1_TARGETED_ON_OFF_PERSISTENCE.csv", [r for tr in t_results for r in tr["q1_rows"]])
    write_csv(RES46 / f"{pref}N46_Q2_SPECTRAL_LOCALIZATION.csv", [r for tr in t_results for r in tr["q2_rows"]])
    write_csv(RES46 / f"{pref}N46_Q3_DM_BOWTIE_AND_EXCISION.csv", [r for tr in t_results for r in tr["q3_rows"]])
    write_csv(RES46 / f"{pref}N46_Q4_CROSS_SKY_36NIGHT_PEERS.csv", q4_rows)
    write_csv(RES46 / f"{pref}N46_Q5_MULTIPRODUCT_FINE_MED.csv", [r for tr in t_results for r in tr["q5_rows"]])
    write_csv(RES46 / f"{pref}N46_Q6_CALIBRATION_TRIALS.csv", q6_rows)

    npz_dict = {}
    for tr in t_results:
        st = tr["star"]
        npz_dict[f"{st}_q2_on_max"] = tr["q2_profile_on"].astype(np.float32)
        npz_dict[f"{st}_q2_off_max"] = tr["q2_profile_off"].astype(np.float32)
        npz_dict[f"{st}_q2_freqs"] = tr["q2_freqs"].astype(np.float64)
    np.savez_compressed(RES46 / f"{pref}n46_forensic_arrays.npz", **npz_dict)

    target_summaries = {}
    for tr in t_results:
        st = tr["star"]
        target_summaries[st] = {**tr["summary"], **q4_stats[st]}

    summary = {
        "campaign": man["campaign"],
        "mode": "dry_run" if args.dry_run else "production",
        "completed_utc": datetime.now(timezone.utc).isoformat(),
        "elapsed_s": round(time.time() - t_start, 2),
        "radio_only": True,
        "zero_forced_negatives": True,
        "bytes_streamed": int(total_rx_bytes),
        "gib_streamed": round(total_rx_bytes / (1 << 30), 4),
        "targets": target_summaries,
        "q6_calibration": q6_summary,
    }
    (RES46 / f"{pref}N46_FORENSIC_SUMMARY.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(
        f"[N46 Forensics DONE] mode={summary['mode']} rx={summary['gib_streamed']} GiB in {summary['elapsed_s']}s | "
        f"Q6 recall={q6_summary['signal_recall_pct']}%, false_excl={q6_summary['false_exclusion_pct']}%, null_fpr={q6_summary['null_fpr_pct']}%",
        flush=True,
    )
    gc.collect()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
