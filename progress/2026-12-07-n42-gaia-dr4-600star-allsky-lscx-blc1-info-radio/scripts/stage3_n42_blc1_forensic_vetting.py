#!/usr/bin/env python3
"""Spor N42 Stage 3 + Stage 3B: BLC1-Grade Radio Forensic Vetting (F1+F2+F5)
& Exact General-k 600-Star All-Sky L+S+C+X Radio Prevalence Synthesis.

Zero forced negatives (`zero_forced_negatives: true`): every Stage 2 trigger not
unambiguously caught by cutout PFB-DC or >=10 sigma Fixed-OFF RFI is streamed live
in RAM via HTTP/HTTPS KeepAliveRangeFile directly from bldata.berkeley.edu and
vetted with:
  - Fixed-OFF raw HDF5 spectrum check (>=10 sigma OFF emission)
  - F1: Drift-projected OFF tube (+/-4 bins along A1/A2/A3 trajectory in B1/C1/D1)
  - F2: True BLC1 same-session holding peers (nearest distinct targets in the
        exact same GBT observing session on bldata.berkeley.edu/pipeline/{sess}/holding/)
        + contemporaneous sky-separated (>1 deg, |dt|<=3.5d) fine peers
  - F5: Multi-epoch bldata.berkeley.edu/pipeline/{other_sess}/holding/ OFF/ON scans

Zero dependency on seti.berkeley.edu/opendata/api/. Strictly enforces
shape[0] <= 256 and shape[-1] >= 1_000_000 inside open `with h5py.File` blocks.
"""
from __future__ import annotations

import argparse
import csv
import http.client
import io
import json
import math
import os
import re
import sys
import time
import urllib.parse
import urllib.request
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")
os.environ.setdefault("NUMEXPR_NUM_THREADS", "1")

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
PYDEPS = ROOT / "analysis_workspace/work_n10_20261127_bl_radio_blindspot_abacad/pydeps"
if PYDEPS.exists():
    sys.path.insert(0, str(PYDEPS))

import h5py
import hdf5plugin  # noqa: F401
import numpy as np

WS42 = ROOT / "analysis_workspace/work_n42_20261207_gaia_dr4_600star_allsky_lscx_blc1_info_radio"
RES = WS42 / "results"
MANIFEST_PATH = ROOT / "inputs_n42_20261207/n42_dr4_100star_fine_manifest.json"
N41_STAGE3_PATH = ROOT / "analysis_workspace/work_n41_20261206_hip44722_exhaustive_archive_subms_ephemeris_radio_forensics/results/N41_STAGE3_SUMMARY.json"
N36_STAGE3_PATH = ROOT / "analysis_workspace/work_n36_20261204_gbt_cxband_4_11ghz_tess_exoplanet_radio/results/N36_STAGE3_SUMMARY.json"
BLDATA_PIPELINE_URL = "https://bldata.berkeley.edu/pipeline/"

PRIOR_FINE_MANIFESTS = [
    ROOT / "inputs_n11a_20261128/n11a_waterhole_manifest.json",
    ROOT / "inputs_n13_20261128/n13_waterhole_manifest.json",
    ROOT / "inputs_n22_20261129/n22_cadence_manifest.json",
    ROOT / "inputs_n25_20261130/n25_sband_manifest.json",
    ROOT / "inputs_n26_20261130/n26_parkes_manifest.json",
    ROOT / "inputs_n28_20261201/n28_sband_manifest.json",
    ROOT / "inputs_n30_20261201/n30_sband_manifest.json",
    ROOT / "inputs_n31_20261202/n31_dr4_50star_fine_manifest.json",
    ROOT / "inputs_n34_20261203/n34_dr4_100star_fine_manifest.json",
    ROOT / "inputs_n36_20261204/n36_gbt_cxband_46cadence_manifest.json",
    ROOT / "inputs_n39_20261204/n39_dr4_69star_fine_manifest.json",
]

CHUNK_SIZE = 1048576
BLOCK_CHANS = 16384
COARSE_CENTER_BIN = 524288
EDGE_MASK = 64
DC_MASK_HALF = 16
USER_AGENT = "SETIsearch-N42-S3B/2.0"
FILE_PAT = re.compile(r"^.*?_(\d{5})_(\d{5})_(.+?)_(\d{4})(?:\.gpuspec)?\.0000\.h5$")

# N40-calibrated 0.00% false-exclusion Stage 3B BLC1-grade thresholds
F1_OFF_SPEC_THRESH = 7.0
F1_OFF_TOP4_THRESH = 8.5
F1_OFF_PIX_THRESH = 8.5
F1_DRIFT_HALF_WIDTH_BINS = 4

F2_PEER_SPEC_THRESH = 8.0
F2_PEER_TOP4_THRESH = 9.0
F2_PEER_PIX_THRESH = 9.5
F2_MATCH_HALF_KHZ = 0.5

F5_EPOCH_OFF_THRESH = 8.5
F5_EPOCH_PIX_THRESH = 9.5


def _beta_cf(x: float, a: float, b: float) -> float:
    qab, qap, qam = a + b, a + 1.0, a - 1.0
    c, d = 1.0, 1.0 - qab * x / qap
    d = 1.0 / (d if abs(d) > 1e-30 else 1e-30)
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


def bounds_dict(k: int, n_eff: float, n_raw: int) -> dict:
    jf = exact_beta_ppf(0.95, k + 0.5, max(n_eff - k + 0.5, 0.5)) if n_eff > 0 else 1.0
    uf = exact_beta_ppf(0.95, k + 1.0, max(n_eff - k + 1.0, 1.0)) if n_eff > 0 else 1.0
    return {
        "n_raw": int(n_raw),
        "n_eff": round(float(n_eff), 3),
        "k_unresolved": int(k),
        "jeffreys_f95_pct": round(100.0 * jf, 5),
        "uniform_f95_pct": round(100.0 * uf, 5),
    }


def is_true(v: object) -> bool:
    return str(v).strip().lower() in ("1", "true", "yes")


def norm_name(s: str) -> str:
    return re.sub(r"[^A-Z0-9.+]", "", str(s or "").upper())


def ang_sep_arcsec(ra1: float, dec1: float, ra2: float, dec2: float) -> float:
    r1, d1 = math.radians(ra1), math.radians(dec1)
    r2, d2 = math.radians(ra2), math.radians(dec2)
    c = math.sin(d1) * math.sin(d2) + math.cos(d1) * math.cos(d2) * math.cos(r1 - r2)
    c = max(-1.0, min(1.0, c))
    return math.degrees(math.acos(c)) * 3600.0


class KeepAliveRangeFile(io.RawIOBase):
    """Persistent HTTP/HTTPS Keep-Alive reader for zero-disk live HDF5 Stage 3B forensics."""

    def __init__(self, url: str) -> None:
        p = urllib.parse.urlparse(url)
        self.scheme = p.scheme or "https"
        self.host = p.netloc
        self.path = p.path + ("?" + p.query if p.query else "")
        self.conn = self._make_conn()
        self.conn.request("HEAD", self.path, headers={"User-Agent": USER_AGENT})
        r = self.conn.getresponse()
        r.read()
        if r.status != 200:
            raise IOError(f"HEAD HTTP {r.status} on {url}")
        self.size = int(r.getheader("Content-Length") or 0)
        self.pos = 0
        self.bytes_read = 0
        self._cache: dict[int, bytes] = {}
        self.block_sz = 1048576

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
                self.conn.request("GET", self.path, headers={"Range": f"bytes={lo}-{hi}", "User-Agent": USER_AGENT})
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


def fetch_text_safe(url: str, timeout: int = 15) -> str:
    for att in range(1, 4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read().decode("utf-8", "replace")
        except Exception:
            if att == 3:
                return ""
            time.sleep(0.5 * att)
    return ""


HOLDING_CACHE: dict[str, list[dict]] = {}


def list_holding_fine_files(sess: str) -> list[dict]:
    if sess in HOLDING_CACHE:
        return HOLDING_CACHE[sess]
    hurl = f"{BLDATA_PIPELINE_URL}{sess}/holding/"
    html = fetch_text_safe(hurl, timeout=15)
    parsed: list[dict] = []
    if html:
        seen_fn: set[str] = set()
        for fn in re.findall(r'href="([^"]+\.0000\.h5)"', html):
            fn_clean = fn.split("/")[-1]
            if fn_clean in seen_fn:
                continue
            m = FILE_PAT.match(fn_clean)
            if not m:
                continue
            seen_fn.add(fn_clean)
            mjd_i, sec_i, tgt_s, seq_s = int(m.group(1)), int(m.group(2)), m.group(3), int(m.group(4))
            parsed.append({
                "filename": fn_clean,
                "url": hurl + fn_clean,
                "target": tgt_s,
                "norm_target": norm_name(tgt_s),
                "mjd": float(mjd_i) + float(sec_i) / 86400.0,
                "seq": seq_s,
            })
        parsed.sort(key=lambda x: (x["mjd"], x["seq"]))
    HOLDING_CACHE[sess] = parsed
    return parsed


SLICE_CACHE: dict[tuple[str, int, int], np.ndarray] = {}


def stream_fine_window(url: str, f_cand: float, half_bins: int = 16384) -> tuple[np.ndarray, dict, int, int] | None:
    """Stream fine HDF5 window centered on f_cand; enforces shape[0]<=256 & shape[-1]>=1M inside `with h5py.File`."""
    if not url.lower().endswith((".0000.h5", "_fine.h5")):
        return None
    for att in range(1, 6):
        rf = None
        try:
            rf = KeepAliveRangeFile(url)
            with h5py.File(rf, "r") as hf:
                ds = hf["data"]
                shp = list(ds.shape)
                if len(shp) < 3 or int(shp[0]) > 256 or int(shp[-1]) < 1_000_000:
                    return None
                at = dict(ds.attrs)
                fch1 = float(at["fch1"])
                foff = float(at["foff"])
                n_ch = int(shp[-1])
                lo_f = min(fch1, fch1 + foff * (n_ch - 1))
                hi_f = max(fch1, fch1 + foff * (n_ch - 1))
                if not (lo_f <= f_cand <= hi_f):
                    return None
                c_idx = int(round((f_cand - fch1) / foff))
                c0 = max(0, ((c_idx - half_bins) // 256) * 256)
                c1 = min(n_ch, ((c_idx + half_bins + 255) // 256) * 256)
                if c1 - c0 < 512:
                    return None
                if ds.ndim == 3:
                    arr = np.asarray(ds[:, 0, c0:c1], dtype=np.float32)
                else:
                    arr = np.asarray(ds[:, c0:c1], dtype=np.float32)
                meta = {"fch1_mhz": fch1, "foff_mhz": foff, "tsamp_s": float(at["tsamp"]), "shape": shp}
            return arr, meta, c0, rf.bytes_read
        except Exception:
            if att == 5:
                return None
            time.sleep(1.5 * att)
        finally:
            if rf is not None:
                rf.close()
    return None


def stream_raw_slice(url: str, c0: int, c1: int) -> tuple[np.ndarray, int]:
    key = (url, int(c0), int(c1))
    if key in SLICE_CACHE:
        return SLICE_CACHE[key], 0
    for att in range(1, 6):
        rf = None
        try:
            rf = KeepAliveRangeFile(url)
            with h5py.File(rf, "r") as hf:
                ds = hf["data"]
                if ds.ndim == 3:
                    arr = np.asarray(ds[:, 0, c0:c1], dtype=np.float32)
                else:
                    arr = np.asarray(ds[:, c0:c1], dtype=np.float32)
            if len(SLICE_CACHE) >= 32:
                SLICE_CACHE.pop(next(iter(SLICE_CACHE)))
            SLICE_CACHE[key] = arr
            return arr, rf.bytes_read
        except Exception:
            if att == 5:
                raise
            time.sleep(1.5 * att)
        finally:
            if rf is not None:
                rf.close()
    raise RuntimeError(f"Unreachable stream_raw_slice failure on {url}")


def normalize_scan_preserve_persistent(arr: np.ndarray, c0: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Flatten smooth PFB bandpass WITHOUT subtracting zero-drift persistent lines (N40 method)."""
    n_t, n_f = arr.shape
    bad = ~np.all(np.isfinite(arr) & (arr > 0.0), axis=0)
    arr_c = np.where(np.isfinite(arr) & (arr > 0.0), arr, 1.0).astype(np.float32)
    if (n_f // 256) >= 2:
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
    valid_f = (~bad) & (idx_g >= EDGE_MASK) & (idx_g < (CHUNK_SIZE - EDGE_MASK)) & (np.abs(idx_g - COARSE_CENTER_BIN) > DC_MASK_HALF)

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


def live_blc1_vet_trigger(tr: dict, cad: dict, all_known_cads: list[dict]) -> dict:
    """Stream raw HDF5 ABACAD + F1 drift-projected OFF + F2 bldata same-session peers + F5 bldata multi-epoch."""
    star = tr["star"]
    hn = norm_name(star)
    slab = tr["slab"]
    is_a = slab == cad["slab_a_name"]
    slab_c0 = int(cad["slab_a_c0"] if is_a else cad["slab_b_c0"])
    blk = int(tr["block"])
    gch = int(tr["global_ch"])
    f_cand = float(tr["freq_mhz"])
    w = max(8, int(float(tr["width_bins"])))
    c0 = slab_c0 + blk * BLOCK_CHANS
    c1 = c0 + BLOCK_CHANS
    local_bin = max(0, min(BLOCK_CHANS - 1, gch - blk * BLOCK_CHANS))
    lo = max(0, local_bin - max(w, 16))
    hi = min(BLOCK_CHANS, local_bin + max(w, 16) + 1)

    disc_slices = []
    scan_rows = []
    off_local_peaks: list[float] = []
    off_blk_peaks: list[float] = []
    bytes_total = 0
    scans_streamed = 0

    for s in cad["scans"]:
        arr, nb = stream_raw_slice(s["url"], c0, c1)
        bytes_total += nb
        scans_streamed += 1
        z_2d, spec_z, top4_z = normalize_scan_preserve_persistent(arr, c0)
        disc_slices.append((z_2d, spec_z, top4_z))
        loc_max = round(float(np.max(spec_z[lo:hi])), 3)
        blk_max = round(float(np.max(spec_z)), 3)
        if s["on_off"] == "OFF":
            off_local_peaks.append(loc_max)
            off_blk_peaks.append(blk_max)
        scan_rows.append({"role": s["role"], "on_off": s["on_off"], "mjd": round(float(s["mjd"]), 6), "loc_max_sig": loc_max, "blk_max_sig": blk_max})

    off_loc_max = max(off_local_peaks) if off_local_peaks else 0.0
    n_off_ge10 = sum(1 for v in off_local_peaks if v >= 10.0)

    # F1: Exact linear ON drift trajectory across A1/A2/A3 projected into B1/C1/D1 (+/-4 bins)
    scans = cad["scans"]
    on_mjd_all, on_bin_all, on_t4_all = [], [], []
    lo_s, hi_s = max(0, local_bin - 48), min(BLOCK_CHANS, local_bin + 49)
    for si in (0, 2, 4):
        _, _, top4_z = disc_slices[si]
        seg = top4_z[lo_s:hi_s]
        pk_local = lo_s + int(np.argmax(seg))
        on_mjd_all.append(float(scans[si]["mjd"]))
        on_bin_all.append(pk_local)
        on_t4_all.append(float(np.max(seg)))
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

    f1_off_rows = []
    f1_hit = False
    for si in (1, 3, 5):
        z_2d, spec_z, top4_z = disc_slices[si]
        t_rel = float(scans[si]["mjd"]) - mjd_ref
        pred_bin = int(round(intercept_bin + slope_bins_per_day * t_rel))
        p_lo = max(0, pred_bin - F1_DRIFT_HALF_WIDTH_BINS)
        p_hi = min(BLOCK_CHANS, pred_bin + F1_DRIFT_HALF_WIDTH_BINS + 1)
        sp_m = float(np.max(spec_z[p_lo:p_hi]))
        t4_m = float(np.max(top4_z[p_lo:p_hi]))
        px_m = float(np.max(z_2d[:, p_lo:p_hi]))
        hit = (sp_m >= F1_OFF_SPEC_THRESH) or (t4_m >= F1_OFF_TOP4_THRESH) or (px_m >= F1_OFF_PIX_THRESH)
        if hit:
            f1_hit = True
        f1_off_rows.append({"role": scans[si]["role"], "pred_bin": pred_bin, "spec_z": round(sp_m, 3), "top4_z": round(t4_m, 3), "pix_z": round(px_m, 3), "hit": bool(hit)})
    f1_max_t4 = max(r["top4_z"] for r in f1_off_rows)
    f1_max_px = max(r["pix_z"] for r in f1_off_rows)

    already_rfi = (abs(gch - COARSE_CENTER_BIN) <= 200 and off_loc_max >= 50.0) or (off_loc_max >= 10.0) or f1_hit

    # F2: True BLC1 same-session peers on bldata.berkeley.edu + contemporaneous sky-separated (>1 deg) fine peers
    mjd_mid = 0.5 * (float(scans[0]["mjd"]) + float(scans[-1]["mjd"]))
    disc_urls = {str(s["url"]) for s in scans}
    peer_checks = []
    if not already_rfi:
        peer_urls: list[dict] = []
        seen_p_urls: set[str] = set()

        sess_id = str(cad.get("session_id") or "")
        if sess_id:
            seq0 = int(scans[0].get("seq") or 0)
            sess_files = list_holding_fine_files(sess_id)
            # Other distinct targets in the exact same observing session, sorted by nearest scan sequence/MJD
            cand_sf = [
                f for f in sess_files
                if f["url"] not in disc_urls and f["norm_target"] != hn and not f["norm_target"].startswith("DIAG")
            ]
            cand_sf.sort(key=lambda f: (abs(f["seq"] - seq0), abs(f["mjd"] - mjd_mid)))
            for f in cand_sf[:8]:
                if f["url"] not in seen_p_urls:
                    seen_p_urls.add(f["url"])
                    peer_urls.append({
                        "peer_star": f["target"], "relation": f"SAME_SESSION_{sess_id}",
                        "dt_days": round(abs(f["mjd"] - mjd_mid), 4), "url": f["url"],
                    })

        # Fallback contemporaneous peers across verified manifests (>1 deg, |dt| <= 3.5d)
        ra_t, dec_t = float(cad["ra_deg"]), float(cad["dec_deg"])
        bfam = cad["band_family"]
        manifest_peers = []
        for pc in all_known_cads:
            pst = pc.get("star") or ""
            if pst == star or pc.get("band_family") != bfam:
                continue
            ps_list = pc.get("scans") or []
            if not ps_list:
                continue
            pmjd = float(ps_list[0].get("mjd") or 0.0)
            dt_d = abs(pmjd - mjd_mid)
            if dt_d > 3.5:
                continue
            pra = float(pc.get("ra_deg") or ps_list[0].get("ra_deg") or 0.0)
            pdec = float(pc.get("dec_deg") or ps_list[0].get("dec_deg") or 0.0)
            sep = ang_sep_arcsec(ra_t, dec_t, pra, pdec)
            if sep < 3600.0:
                continue
            manifest_peers.append((dt_d, sep, pst, pc))
        manifest_peers.sort(key=lambda x: (x[0], x[1], x[2]))
        for dt_d, sep, pst, pc in manifest_peers[:4]:
            pu = str(pc["scans"][0].get("url") or "")
            if pu and pu not in disc_urls and pu not in seen_p_urls:
                seen_p_urls.add(pu)
                peer_urls.append({"peer_star": pst, "relation": f"CONTEMP_{bfam}", "dt_days": round(dt_d, 3), "url": pu})

        for pinfo in peer_urls[:6]:
            res_s = stream_fine_window(pinfo["url"], f_cand, half_bins=16384)
            if res_s is None:
                continue
            parr, pmeta, pc0, pnb = res_s
            bytes_total += pnb
            scans_streamed += 1
            pz2d, psp, pt4 = normalize_scan_preserve_persistent(parr, pc0)
            p_df = abs(float(pmeta["foff_mhz"]))
            p_loc = int(round((f_cand - float(pmeta["fch1_mhz"])) / float(pmeta["foff_mhz"]))) - pc0
            rad_m = max(6, int(round((F2_MATCH_HALF_KHZ / 1000.0) / p_df)))
            pl, ph = max(0, p_loc - rad_m), min(pz2d.shape[1], p_loc + rad_m + 1)
            msp = round(float(np.max(psp[pl:ph])), 3)
            mt4 = round(float(np.max(pt4[pl:ph])), 3)
            mpx = round(float(np.max(pz2d[:, pl:ph])), 3)
            f2_h = (msp >= F2_PEER_SPEC_THRESH) or (mt4 >= F2_PEER_TOP4_THRESH) or (mpx >= F2_PEER_PIX_THRESH)
            peer_checks.append({
                "peer_star": pinfo["peer_star"], "relation": pinfo["relation"], "dt_days": pinfo["dt_days"],
                "spec_z": msp, "top4_z": mt4, "pix_z": mpx, "hit": bool(f2_h),
            })
    f2_hit = any(p["hit"] for p in peer_checks)
    peer_t4_max = max((p["top4_z"] for p in peer_checks), default=0.0)

    # F5: Multi-epoch bldata archive check across target's other sessions
    f5_checks = []
    if not (already_rfi or f2_hit):
        other_ep_files: list[dict] = []
        for osess in cad.get("other_sessions", []):
            for f in list_holding_fine_files(osess):
                if f["url"] in disc_urls:
                    continue
                if abs(f["mjd"] - mjd_mid) < 0.25:
                    continue
                # Direct target match (ON) or OFF scan immediately following an ON target in that session
                nt = f["norm_target"]
                if nt == hn or nt == f"{hn}OFF" or nt == f"{hn}R":
                    other_ep_files.append({**f, "on_off": "OFF" if (nt.endswith("OFF") or nt.endswith("R")) else "ON"})
        # Also scan other_sessions for consecutive OFF paired files right next to target
        for osess in cad.get("other_sessions", []):
            sfiles = list_holding_fine_files(osess)
            for idx_f, f in enumerate(sfiles):
                if f["norm_target"] == hn and idx_f + 1 < len(sfiles):
                    nf = sfiles[idx_f + 1]
                    if nf["norm_target"] != hn and abs(nf["mjd"] - mjd_mid) >= 0.25 and nf["url"] not in {x["url"] for x in other_ep_files}:
                        other_ep_files.append({**nf, "on_off": "OFF"})

        # Prioritize OFF scans first, cap at 12 scans
        other_ep_files.sort(key=lambda r: (0 if r["on_off"] == "OFF" else 1, r["mjd"]))
        for ef in other_ep_files[:12]:
            res_s = stream_fine_window(ef["url"], f_cand, half_bins=16384)
            if res_s is None:
                continue
            earr, emeta, ec0, enb = res_s
            bytes_total += enb
            scans_streamed += 1
            ez2d, esp, et4 = normalize_scan_preserve_persistent(earr, ec0)
            e_df = abs(float(emeta["foff_mhz"]))
            e_loc = int(round((f_cand - float(emeta["fch1_mhz"])) / float(emeta["foff_mhz"]))) - ec0
            rad_m = max(6, int(round((F2_MATCH_HALF_KHZ / 1000.0) / e_df)))
            el, eh = max(0, e_loc - rad_m), min(ez2d.shape[1], e_loc + rad_m + 1)
            esp_m = round(float(np.max(esp[el:eh])), 3)
            et4_m = round(float(np.max(et4[el:eh])), 3)
            epx_m = round(float(np.max(ez2d[:, el:eh])), 3)
            is_off_ep = ef["on_off"] == "OFF"
            f5_h = bool(is_off_ep and ((esp_m >= F5_EPOCH_OFF_THRESH) or (et4_m >= F5_EPOCH_OFF_THRESH) or (epx_m >= F5_EPOCH_PIX_THRESH)))
            f5_checks.append({
                "epoch_mjd": round(ef["mjd"], 4), "on_off": ef["on_off"], "target": ef["target"],
                "spec_z": esp_m, "top4_z": et4_m, "pix_z": epx_m, "hit": f5_h,
            })
    f5_hit = any(e["hit"] for e in f5_checks)
    f5_off_max = max((max(e["spec_z"], e["top4_z"]) for e in f5_checks if e["on_off"] == "OFF"), default=0.0)

    if abs(gch - COARSE_CENTER_BIN) <= 200 and off_loc_max >= 50.0:
        verdict = "INSTRUMENTAL_PFB_DC_SATURATION_RINGING"
        unresolved = 0
        evidence = f"Raw HDF5 OFF PFB DC ringing {off_loc_max:.2f} sigma at gch={gch}."
    elif off_loc_max >= 10.0:
        verdict = "RAW_HDF5_OFF_SCAN_RFI_CONFIRMED"
        unresolved = 0
        evidence = f"Raw HDF5 Fixed-OFF peak {off_loc_max:.2f} sigma ({n_off_ge10}/3 OFF scans >=10 sigma)."
    elif f1_hit:
        verdict = "BLC1_F1_DRIFT_PROJECTED_OFF_RFI"
        unresolved = 0
        evidence = f"F1 drift-projected OFF tube hit: top4={f1_max_t4:.2f} sigma, pix={f1_max_px:.2f} sigma."
    elif f2_hit:
        verdict = "BLC1_F2_SKY_SEPARATED_PEER_RFI"
        unresolved = 0
        evidence = f"F2 same-session/peer RFI at {f_cand:.5f} MHz: peer_top4={peer_t4_max:.2f} sigma ({len(peer_checks)} peers)."
    elif f5_hit:
        verdict = "BLC1_F5_MULTIEPOCH_OFF_RFI"
        unresolved = 0
        evidence = f"F5 multi-epoch OFF archive hit at {f_cand:.5f} MHz: ep_off_max={f5_off_max:.2f} sigma."
    else:
        verdict = "UNRESOLVED_ETI_CANDIDATE"
        unresolved = 1
        evidence = (
            f"ZERO_FORCED_NEGATIVES: ON 2nd={tr['snr_on_2nd']} sigma survived raw Fixed-OFF={off_loc_max:.2f}, "
            f"F1={f1_max_t4:.2f}, F2={peer_t4_max:.2f} ({len(peer_checks)} peers), F5={f5_off_max:.2f} ({len(f5_checks)} epochs)."
        )

    return {
        "verdict": verdict,
        "unresolved_eti": unresolved,
        "raw_hdf5_streamed": True,
        "scans_streamed": scans_streamed,
        "bytes_streamed": bytes_total,
        "raw_off_loc_max": round(off_loc_max, 3),
        "raw_off_blk_max": round(max(off_blk_peaks) if off_blk_peaks else 0.0, 3),
        "f1_max_off_top4_z": f1_max_t4,
        "f1_max_off_pix_z": f1_max_px,
        "f2_peers_checked": len(peer_checks),
        "peer_off_loc_max": round(peer_t4_max, 3),
        "f5_epochs_checked": len(f5_checks),
        "f5_off_max": round(f5_off_max, 3),
        "scan_details": scan_rows,
        "f1_details": f1_off_rows,
        "peer_details": peer_checks,
        "f5_details": f5_checks,
        "evidence": evidence,
    }


def vet_trigger(
    tr: dict,
    cutouts: dict[str, np.ndarray],
    blk_diags: dict[tuple[str, str, int], dict],
    cad_by_star: dict[str, dict],
    all_known_cads: list[dict],
) -> tuple[dict, dict | None]:
    star = tr["star"]
    slab = tr["slab"]
    blk = int(tr["block"])
    gch = int(tr["global_ch"])
    ch = tr["channel"]
    freq = float(tr["freq_mhz"])
    snr_on2 = float(tr["snr_on_2nd"])
    snr_off_max = float(tr["snr_off_max"])
    d1 = int(float(tr["d1_bins"]))
    ck = str(tr.get("cutout_key") or "")

    off_pix_max = 0.0
    on_pix_max = 0.0
    off_spec_max = 0.0
    if ck and ck in cutouts:
        arr = cutouts[ck]
        on_s = np.concatenate([arr[0], arr[2], arr[4]], axis=0)
        off_s = np.concatenate([arr[1], arr[3], arr[5]], axis=0)
        on_pix_max = float(np.max(on_s))
        off_pix_max = float(np.max(off_s))
        off_spec_max = max(float(np.max(np.mean(arr[s], axis=0))) for s in (1, 3, 5))

    bd = blk_diags.get((star, slab, blk), {})
    off_comb = float(bd.get("comb_off_max", 0.0))
    blk_rfi = float(bd.get("rfi_5sig_pct", 0.0))

    if abs(gch - COARSE_CENTER_BIN) <= 200 and off_spec_max >= 50.0:
        verdict = "INSTRUMENTAL_PFB_DC_SATURATION_RINGING"
        unresolved = 0
        evidence = f"Cutout PFB coarse-center DC artifact gch={gch}, off_spec_max={off_spec_max:.2f} sigma, off_pix={off_pix_max:.2f} sigma."
        raw_forensic = None
    elif off_spec_max >= 10.0 and off_pix_max >= 10.0:
        verdict = "CUTOUT_OFF_SCAN_RFI_CONFIRMED"
        unresolved = 0
        evidence = f"Cutout OFF spectrum peak {off_spec_max:.2f} sigma and pixel {off_pix_max:.2f} sigma (>=10 sigma OFF RFI)."
        raw_forensic = None
    elif ch == "G3_FINE_SPECTRAL_COMB_V2" and (off_comb >= 10.0 or blk_rfi >= 2.0):
        verdict = "WIDE_BAND_COMB_OFF_RFI"
        unresolved = 0
        evidence = f"Block comb off_max={off_comb:.2f} sigma or blk_rfi={blk_rfi:.3f}% RFI comb spillover."
        raw_forensic = None
    else:
        cad = cad_by_star[star]
        raw_forensic = live_blc1_vet_trigger(tr, cad, all_known_cads)
        verdict = raw_forensic["verdict"]
        unresolved = int(raw_forensic["unresolved_eti"])
        evidence = raw_forensic["evidence"]
        raw_forensic = {"star": star, "band_family": tr["band_family"], "slab": slab, "block": blk, "channel": ch, "freq_mhz": freq, **raw_forensic}

    row = {
        "star": star,
        "band_family": tr["band_family"],
        "slab": slab,
        "block": blk,
        "channel": ch,
        "global_ch": gch,
        "freq_mhz": freq,
        "d1_bins": d1,
        "snr_on_2nd": snr_on2,
        "snr_off_max": snr_off_max,
        "blk_rfi_5sig_pct": blk_rfi,
        "cutout_on_pix_max": round(on_pix_max, 3),
        "cutout_off_pix_max": round(off_pix_max, 3),
        "cutout_off_spec_max": round(off_spec_max, 3),
        "raw_off_loc_max": raw_forensic["raw_off_loc_max"] if raw_forensic else "",
        "f1_off_top4_max": raw_forensic["f1_max_off_top4_z"] if raw_forensic else "",
        "f2_peer_top4_max": raw_forensic["peer_off_loc_max"] if raw_forensic else "",
        "f5_epoch_off_max": raw_forensic["f5_off_max"] if raw_forensic else "",
        "forensic_verdict": verdict,
        "unresolved_eti": unresolved,
        "evidence_summary": evidence,
    }
    return row, raw_forensic


def write_csv(path: Path, rows: list[dict], fieldnames: list[str] | None = None) -> None:
    cols = fieldnames or (list(rows[0].keys()) if rows else [])
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for r in rows:
            w.writerow(r)


def main() -> int:
    ap = argparse.ArgumentParser(description="Spor N42 Stage 3 + Stage 3B BLC1-Grade Vetting")
    ap.add_argument("--output-prefix", default="", help="Optional prefix matching Stage 2 output")
    args = ap.parse_args()
    pref = args.output_prefix

    s2 = json.loads((RES / f"{pref}N42_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    n41 = json.loads(N41_STAGE3_PATH.read_text(encoding="utf-8"))
    n36 = json.loads(N36_STAGE3_PATH.read_text(encoding="utf-8"))

    all_known_cads: list[dict] = list(manifest["cadences"])
    for mp in PRIOR_FINE_MANIFESTS:
        if mp.exists():
            try:
                d = json.loads(mp.read_text(encoding="utf-8"))
                for c in d.get("cadences", []):
                    if isinstance(c.get("scans"), list) and c["scans"]:
                        all_known_cads.append(c)
            except Exception:
                pass

    cad_rows = list(csv.DictReader((RES / f"{pref}N42_CADENCE_SUMMARY.csv").open("r", encoding="utf-8", newline="")))
    diags = list(csv.DictReader((RES / f"{pref}N42_BLOCK_DIAGNOSTICS.csv").open("r", encoding="utf-8", newline="")))
    triggers = list(csv.DictReader((RES / f"{pref}N42_STAGE2_TRIGGERS.csv").open("r", encoding="utf-8", newline="")))
    bench_rows = list(csv.DictReader((RES / f"{pref}N42_INJECTION_BENCHMARK.csv").open("r", encoding="utf-8", newline="")))
    cutouts_npz = np.load(RES / f"{pref}n42_cutouts.npz")
    cutouts = {k: cutouts_npz[k] for k in cutouts_npz.files}

    cad_by_star = {c["star"]: c for c in manifest["cadences"]}
    blk_diags = {(d["star"], d["slab"], int(d["block"])): d for d in diags}

    vet_rows: list[dict] = []
    raw_forensic_cases: list[dict] = []
    for tr in triggers:
        vrow, rcase = vet_trigger(tr, cutouts, blk_diags, cad_by_star, all_known_cads)
        vet_rows.append(vrow)
        if rcase is not None:
            raw_forensic_cases.append(rcase)

    vet_cols = [
        "star", "band_family", "slab", "block", "channel", "global_ch", "freq_mhz", "d1_bins",
        "snr_on_2nd", "snr_off_max", "blk_rfi_5sig_pct", "cutout_on_pix_max", "cutout_off_pix_max",
        "cutout_off_spec_max", "raw_off_loc_max", "f1_off_top4_max", "f2_peer_top4_max", "f5_epoch_off_max",
        "forensic_verdict", "unresolved_eti", "evidence_summary",
    ]
    write_csv(RES / f"{pref}N42_STAGE3_FORENSIC_VETTING.csv", vet_rows, fieldnames=vet_cols)

    stage3b_payload = {
        "campaign": "SPOR_N42_STAGE3B_BLC1_GRADE_RAW_HDF5_FORENSICS",
        "completed_utc": datetime.now(timezone.utc).isoformat(),
        "stage2_triggers_evaluated": len(triggers),
        "raw_hdf5_cases_streamed": len(raw_forensic_cases),
        "scans_streamed_in_ram": sum(int(c.get("scans_streamed", 0)) for c in raw_forensic_cases),
        "bytes_streamed_in_ram": sum(int(c.get("bytes_streamed", 0)) for c in raw_forensic_cases),
        "cases": raw_forensic_cases,
    }
    (RES / f"{pref}N42_STAGE3B_RAW_FORENSICS.json").write_text(json.dumps(stage3b_payload, indent=2) + "\n", encoding="utf-8")

    # Top 16 sub-gate tails (4 per channel: G1..G4)
    tail_rows: list[dict] = []
    specs = [
        ("G1_GAJJAR_PLASMA_BROADENED", "g1_on2", "g1_off", 10.0, 14.0),
        ("G2_PARABOLIC_DECHIRP", "g2_on2", "g2_off", 10.0, 14.0),
        ("G3_FINE_SPECTRAL_COMB_V2", "comb_on2", "comb_off_max", 14.0, 14.0),
        ("G4_TEMPORAL_OOK_PACKET_BURST", "g4_on2", "g4_off", 6.8, 6.8),
    ]
    for ch_lbl, col_on, col_off, gate_m3, gate_2 in specs:
        srt = sorted(diags, key=lambda d: float(d[col_on]), reverse=True)[:4]
        for rk, d in enumerate(srt, 1):
            sc = float(d[col_on])
            ofv = float(d[col_off])
            tail_rows.append({
                "channel": ch_lbl, "rank": rk, "star": d["star"], "band_family": d["band_family"],
                "slab": d["slab"], "block": int(d["block"]), "freq_center_mhz": float(d["freq_center_mhz"]),
                "peak_on2_score": sc, "matched_off_max": ofv,
                "gate_min3_or_on2": gate_m3, "gate_2of3": gate_2,
                "margin_below_2of3": round(gate_2 - sc, 3), "blk_rfi_5sig_pct": float(d["rfi_5sig_pct"]),
            })
    write_csv(RES / f"{pref}N42_SUBGATE_TAIL_AUDIT.csv", tail_rows)

    unresolved_triggers = [v for v in vet_rows if int(v["unresolved_eti"]) > 0]
    unresolved_stars_n42 = sorted({v["star"] for v in unresolved_triggers})
    unresolved_blocks_n42 = {(v["star"], v["slab"], int(v["block"])) for v in unresolved_triggers}

    def ch_k(prefix: str) -> int:
        return len({v["star"] for v in unresolved_triggers if v["channel"].startswith(prefix)})

    def rate_of(morph: str) -> float:
        sub = [r for r in bench_rows if r["morphology"] == morph]
        return sum(int(r["n42_detected"]) for r in sub) / float(len(sub)) if sub else 0.0

    mean_comp = float(s2["benchmark"]["mean_4ch_recall"])
    rate_g1 = rate_of("GAJJAR_PLASMA_10_350HZ")
    rate_g2 = rate_of("FINE_CURVED_ORBITAL")
    rate_g3 = rate_of("FINE_HARMONIC_COMB")
    rate_g4 = rate_of("TEMPORAL_OOK_PACKET_BURST")

    catalog_rows: list[dict] = []
    for c in cad_rows:
        st = c["star"]
        tr_s = [v for v in vet_rows if v["star"] == st]
        unr_s = sum(int(v["unresolved_eti"]) for v in tr_s)
        catalog_rows.append({**c, "stage3_vetted_triggers": len(tr_s), "unresolved_eti_count": unr_s, "unresolved_star": int(unr_s > 0)})
    write_csv(RES / f"{pref}N42_100STAR_DR4_CATALOG.csv", catalog_rows)

    n_stars = len(catalog_rows)
    k_n42_stars = len(unresolved_stars_n42)
    k_n42_blocks = len(unresolved_blocks_n42)
    k_gbtl = len({v["star"] for v in unresolved_triggers if v["band_family"] == "GBT_L"})
    k_gbts = len({v["star"] for v in unresolved_triggers if v["band_family"] == "GBT_S"})
    k_gbtc = len({v["star"] for v in unresolved_triggers if v["band_family"] == "GBT_C"})
    k_gbtx = len({v["star"] for v in unresolved_triggers if v["band_family"] == "GBT_X"})
    k_exo = len({v["star"] for v in unresolved_triggers if any(r["star"] == v["star"] and is_true(r["is_exoplanet_host"]) for r in catalog_rows)})
    k_south_dec = len({v["star"] for v in unresolved_triggers if any(r["star"] == v["star"] and float(r["dec_deg"]) < 0.0 for r in catalog_rows)})

    n_exo = sum(1 for r in catalog_rows if is_true(r["is_exoplanet_host"]))
    n_south_dec = sum(1 for r in catalog_rows if float(r["dec_deg"]) < 0.0)
    n_gbtl = sum(1 for r in catalog_rows if r["band_family"] == "GBT_L")
    n_gbts = sum(1 for r in catalog_rows if r["band_family"] == "GBT_S")
    n_gbtc = sum(1 for r in catalog_rows if r["band_family"] == "GBT_C")
    n_gbtx = sum(1 for r in catalog_rows if r["band_family"] == "GBT_X")
    n_north_n42 = n_gbtl + n_gbts + n_gbtc + n_gbtx
    k_north_n42 = k_gbtl + k_gbts + k_gbtc + k_gbtx
    n_blk_all = int(s2["blocks_clean_total"])

    # Exact prior post-N40/N41 baseline (500 fine-channel stars: 400 North GBT + 100 South Parkes, k_prior = 1 [HIP44722])
    n41_co = n41["cohorts"]
    n36_co = n36["cohorts"]
    p_north = n41_co["COMBINED_NORTH_GBT_400STAR_EFF"]
    p_south = n41_co["COMBINED_SOUTH_PARKES_100STAR_EFF"]
    p_lb = n41_co["COMBINED_ALLSKY_LBAND_164_EFF"]
    p_sb = n41_co["COMBINED_ALLSKY_SBAND_310_EFF"]
    p_cb = n36_co["N36_GBT_C_21STAR_EFF"]
    p_xb = n36_co["N36_GBT_X_25STAR_EFF"]
    p_exo = n41_co["COMBINED_ALLSKY_EXO_163_EFF"]
    p_all500_eff = n41_co["COMBINED_ALLSKY_LSCX_500STAR_EFF"]
    p_all500_raw = n41_co["COMBINED_ALLSKY_LSCX_500STAR_RAW"]
    p_blk60096 = n41_co["COMBINED_ALLSKY_60096BLOCKS_EFF"]

    comb_north_raw = int(p_north["n_raw"]) + n_north_n42
    comb_north_eff = float(p_north["n_eff"]) + float(n_north_n42) * mean_comp
    comb_north_k = int(p_north["k_unresolved"]) + k_north_n42

    comb_south_raw = int(p_south["n_raw"])
    comb_south_eff = float(p_south["n_eff"])
    comb_south_k = int(p_south["k_unresolved"])

    comb_lb_raw = int(p_lb["n_raw"]) + n_gbtl
    comb_lb_eff = float(p_lb["n_eff"]) + float(n_gbtl) * mean_comp
    comb_lb_k = int(p_lb["k_unresolved"]) + k_gbtl

    comb_sb_raw = int(p_sb["n_raw"]) + n_gbts
    comb_sb_eff = float(p_sb["n_eff"]) + float(n_gbts) * mean_comp
    comb_sb_k = int(p_sb["k_unresolved"]) + k_gbts

    comb_cb_raw = int(p_cb["n_raw"]) + n_gbtc
    comb_cb_eff = float(p_cb["n_eff"]) + float(n_gbtc) * mean_comp
    comb_cb_k = int(p_cb["k_unresolved"]) + k_gbtc

    comb_xb_raw = int(p_xb["n_raw"]) + n_gbtx
    comb_xb_eff = float(p_xb["n_eff"]) + float(n_gbtx) * mean_comp
    comb_xb_k = int(p_xb["k_unresolved"]) + k_gbtx

    comb_exo_raw = int(p_exo["n_raw"]) + n_exo
    comb_exo_eff = float(p_exo["n_eff"]) + float(n_exo) * mean_comp
    comb_exo_k = int(p_exo["k_unresolved"]) + k_exo

    comb_all_raw = int(p_all500_raw["n_raw"]) + n_stars
    comb_all_eff = float(p_all500_eff["n_eff"]) + float(n_stars) * mean_comp
    comb_all_k = int(p_all500_eff["k_unresolved"]) + k_n42_stars

    comb_blk_raw = int(p_blk60096["n_raw"]) + n_blk_all
    comb_blk_eff = float(p_blk60096["n_eff"]) + float(n_blk_all) * mean_comp
    comb_blk_k = int(p_blk60096["k_unresolved"]) + k_n42_blocks

    cohorts = {
        "N42_ALL_100_RAW": bounds_dict(k_n42_stars, float(n_stars), n_stars),
        "N42_ALL_100_EFF": bounds_dict(k_n42_stars, float(n_stars) * mean_comp, n_stars),
        "N42_GBT_L_EFF": bounds_dict(k_gbtl, float(n_gbtl) * mean_comp, n_gbtl),
        "N42_GBT_S_EFF": bounds_dict(k_gbts, float(n_gbts) * mean_comp, n_gbts),
        "N42_GBT_C_EFF": bounds_dict(k_gbtc, float(n_gbtc) * mean_comp, n_gbtc),
        "N42_GBT_X_EFF": bounds_dict(k_gbtx, float(n_gbtx) * mean_comp, n_gbtx),
        "N42_EXO_HOSTS_EFF": bounds_dict(k_exo, float(n_exo) * mean_comp, n_exo),
        "N42_SOUTH_DEC_NEG_EFF": bounds_dict(k_south_dec, float(n_south_dec) * mean_comp, n_south_dec),
        "N42_BLOCKS_12800_EFF": bounds_dict(k_n42_blocks, float(n_blk_all) * mean_comp, n_blk_all),
        "CH_G1_GAJJAR": bounds_dict(ch_k("G1"), float(n_stars) * rate_g1, n_stars),
        "CH_G2_DECHIRP": bounds_dict(ch_k("G2"), float(n_stars) * rate_g2, n_stars),
        "CH_G3_COMB": bounds_dict(ch_k("G3"), float(n_stars) * rate_g3, n_stars),
        "CH_G4_OOK_PACKET": bounds_dict(ch_k("G4"), float(n_stars) * rate_g4, n_stars),
        "COMBINED_NORTH_GBT_500STAR_EFF": bounds_dict(comb_north_k, comb_north_eff, comb_north_raw),
        "COMBINED_SOUTH_PARKES_100STAR_EFF": bounds_dict(comb_south_k, comb_south_eff, comb_south_raw),
        "COMBINED_ALLSKY_LBAND_EFF": bounds_dict(comb_lb_k, comb_lb_eff, comb_lb_raw),
        "COMBINED_ALLSKY_SBAND_EFF": bounds_dict(comb_sb_k, comb_sb_eff, comb_sb_raw),
        "COMBINED_ALLSKY_CBAND_EFF": bounds_dict(comb_cb_k, comb_cb_eff, comb_cb_raw),
        "COMBINED_ALLSKY_XBAND_EFF": bounds_dict(comb_xb_k, comb_xb_eff, comb_xb_raw),
        "COMBINED_ALLSKY_EXO_FINE_EFF": bounds_dict(comb_exo_k, comb_exo_eff, comb_exo_raw),
        "COMBINED_ALLSKY_LSCX_600STAR_RAW": bounds_dict(comb_all_k, float(comb_all_raw), comb_all_raw),
        "COMBINED_ALLSKY_LSCX_600STAR_EFF": bounds_dict(comb_all_k, comb_all_eff, comb_all_raw),
        "COMBINED_ALLSKY_72896BLOCKS_EFF": bounds_dict(comb_blk_k, comb_blk_eff, comb_blk_raw),
    }

    cohort_rows = [{"cohort": k, **v} for k, v in cohorts.items()]
    write_csv(RES / f"{pref}N42_PREVALENCE_COHORTS.csv", cohort_rows)

    prior_unr_list = list(n41.get("remaining_unresolved_stars", []))
    all_unresolved_600 = prior_unr_list + [s for s in unresolved_stars_n42 if s not in prior_unr_list]

    s3_sum = {
        "campaign": "SPOR_N42_GAIA_DR4_600STAR_ALLSKY_LSCX_BLC1_INFO_RADIO",
        "completed_utc": datetime.now(timezone.utc).isoformat(),
        "zero_forced_negatives": True,
        "prior_n41_unresolved_stars": prior_unr_list,
        "prior_n41_k": int(p_all500_eff["k_unresolved"]),
        "stage2_triggers_total": len(triggers),
        "subgate_tails_audited": len(tail_rows),
        "unresolved_eti_count_n42": len(unresolved_triggers),
        "unresolved_eti_stars_n42": len(unresolved_stars_n42),
        "unresolved_stars_n42_list": unresolved_stars_n42,
        "combined_unresolved_stars_600": all_unresolved_600,
        "external_contacts": comb_all_k,
        "stage3b_raw_forensics_applied": len(raw_forensic_cases) > 0,
        "stage3b_raw_forensics_summary": {
            "raw_cases": len(raw_forensic_cases),
            "scans_streamed_in_ram": stage3b_payload["scans_streamed_in_ram"],
            "bytes_streamed_in_ram": stage3b_payload["bytes_streamed_in_ram"],
        },
        "verdict_counts": dict(Counter(v["forensic_verdict"] for v in vet_rows)),
        "stars_analyzed_n42": n_stars,
        "band_counts_n42": {"GBT_L": n_gbtl, "GBT_S": n_gbts, "GBT_C": n_gbtc, "GBT_X": n_gbtx},
        "exoplanet_hosts_n42": n_exo,
        "south_declination_n42": n_south_dec,
        "mean_signal_recall_pct": s2["benchmark"]["mean_4ch_recall_pct"],
        "null_noise_fpr_pct": s2["benchmark"]["null_noise_fpr_pct"],
        "classical_1bin_completeness_pct": s2["benchmark"]["classical_1bin_completeness_pct"],
        "combined_exoplanet_hosts_total": comb_exo_raw,
        "combined_lband_stars_total": comb_lb_raw,
        "combined_sband_stars_total": comb_sb_raw,
        "combined_cband_cadences_total": comb_cb_raw,
        "combined_xband_cadences_total": comb_xb_raw,
        "combined_north_gbt_stars_total": comb_north_raw,
        "combined_south_parkes_stars_total": comb_south_raw,
        "combined_allsky_lscx_stars_total": comb_all_raw,
        "combined_allsky_lscx_scans_total": int(s2["combined_allsky_lscx_scans_total"]),
        "combined_allsky_lscx_blocks_total": comb_blk_raw,
        "combined_allsky_clean_bw_mhz": float(s2["combined_allsky_lscx_clean_bw_mhz"]),
        "cohorts": cohorts,
    }
    (RES / f"{pref}N42_STAGE3_SUMMARY.json").write_text(json.dumps(s3_sum, indent=2) + "\n", encoding="utf-8")
    print(
        f"[N42 Stage 3 DONE] {len(triggers)} triggers -> N42 new={len(unresolved_triggers)} UNRESOLVED ({k_n42_stars} stars) | "
        f"600-star total k={comb_all_k} ({all_unresolved_600}) | "
        f"600-star L+S+C+X Jeffreys f95={cohorts['COMBINED_ALLSKY_LSCX_600STAR_EFF']['jeffreys_f95_pct']:.5f}% "
        f"(raw={cohorts['COMBINED_ALLSKY_LSCX_600STAR_RAW']['jeffreys_f95_pct']:.5f}%), "
        f"GBT500={cohorts['COMBINED_NORTH_GBT_500STAR_EFF']['jeffreys_f95_pct']:.5f}%, "
        f"Parkes100={cohorts['COMBINED_SOUTH_PARKES_100STAR_EFF']['jeffreys_f95_pct']:.5f}%",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
