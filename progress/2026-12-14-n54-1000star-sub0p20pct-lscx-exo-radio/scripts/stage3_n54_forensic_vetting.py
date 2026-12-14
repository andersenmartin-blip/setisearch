#!/usr/bin/env python3
"""
Spor N54 Stage 3: Objective Radio Forensic Vetting (R5/R1/F1/K1/F2)
& Exact General-k 1,000-Star All-Sky L+S+C+X + Sub-0.60% Exoplanet Synthesis.

Zero forced negatives (`zero_forced_negatives: true`): every Stage 2 trigger is
evaluated objectively against raw RAM-streamed HDF5 data (OrderedDict LRU-1024,
512 KiB blocks; supporting spliced holding/collate, per-node blc*_blp*/, bl_tess,
and Parkes _fine.h5) with:
  - R5_PFB_DC_SPIKE: coarse-channel DC bin artifact (>= 50 sigma in OFF)
  - R1_FIXED_OFF: raw +/-64-bin OFF scan peak (>= 7.5 sigma)
  - F1_DRIFT_OFF: drift-projected A1/A2/A3 trajectory in B1/C1/D1 (>= 7.0 spec / >= 8.5 top4)
  - K1_SIDEBAND_COMB_OFF: co-drifting +/-5 kHz spectral correlation r(ON, OFF) >= 0.40
    with >= 2 matched >= 5.0 sigma sideband peaks in OFF
  - F2_SAME_SESSION_PEER: same-session / same-night sky-separated (>= 300") peers
    at trigger frequency +/-2 kHz (>= 2 peers >= 7.0 sigma OR >= 1 peer >= 10.0 sigma)

Any trigger not objectively proven RFI by at least one of {R5, R1, F1, K1, F2}
is strictly preserved as UNRESOLVED_ETI_CANDIDATE (`k_unresolved += 1`).
"""
from __future__ import annotations

import os

os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")
os.environ.setdefault("NUMEXPR_NUM_THREADS", "1")

import argparse
import csv
import http.client
import io
import json
import math
import re
import socket
import sys
import time
import urllib.parse
import urllib.request
from collections import Counter, OrderedDict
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

WS54 = ROOT / "analysis_workspace/work_n54_20261214_1000star_sub0p20pct_lscx_exo_radio"
RES = WS54 / "results"
MANIFEST_PATH = ROOT / "inputs_n54_20261214/n54_100star_1000lscx_exo_manifest.json"
N53_STAGE3_PATH = ROOT / "analysis_workspace/work_n53_20261213_900star_sub0p22pct_lscx_exo_radio/results/N53_STAGE3_SUMMARY.json"
N52_STAGE3_PATH = ROOT / "analysis_workspace/work_n52_20261213_2cand_subms_deep_radio_forensics/results/N52_STAGE3_SUMMARY.json"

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
    ROOT / "inputs_n42_20261207/n42_dr4_100star_fine_manifest.json",
    ROOT / "inputs_n47_20261211/n47_100star_ultranearby_cx_exo_manifest.json",
    ROOT / "inputs_n50_20261212/n50_100star_800lscx_exo_manifest.json",
    ROOT / "inputs_n53_20261213/n53_100star_900lscx_exo_manifest.json",
]

CHUNK_SIZE = 1048576
BLOCK_CHANS = 16384
COARSE_CENTER_BIN = 524288
EDGE_MASK = 64
DC_MASK_HALF = 16
USER_AGENT = "SETIsearch-N54-Stage3/1.0"
FILE_PAT = re.compile(r"^.*?_(\d{5})_(\d{5})_(.+?)_(\d{4})(?:\.(?:gpuspec|rawspec))?\.0000\.h5$")

R1_FIXED_OFF_THRESH = 7.5
F1_OFF_SPEC_THRESH = 7.0
F1_OFF_TOP4_THRESH = 8.5
F1_OFF_PIX_THRESH = 8.5
F1_DRIFT_HALF_WIDTH_BINS = 4
K1_CORR_MIN = 0.40
K1_SIDEBAND_SIGMA = 5.0
K1_SIDEBAND_MIN_COUNT = 2
F2_MATCH_HALF_KHZ = 2.0
F2_PEER_7SIG = 7.0
F2_PEER_10SIG = 10.0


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
    r1, d1, r2, d2 = map(math.radians, (ra1, dec1, ra2, dec2))
    ca = math.sin(d1) * math.sin(d2) + math.cos(d1) * math.cos(d2) * math.cos(r1 - r2)
    return math.degrees(math.acos(max(-1.0, min(1.0, ca)))) * 3600.0


class KeepAliveRangeFile(io.RawIOBase):
    """Persistent HTTP/HTTPS Keep-Alive reader with OrderedDict LRU-1024 cache (512 KiB)."""

    def __init__(self, url: str) -> None:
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
            self.close()
            raise IOError(f"HEAD HTTP {r.status} on {url}")
        self.size = int(r.getheader("Content-Length") or 0)
        self.pos = 0
        self.bytes_read = 0
        self._cache: OrderedDict[int, bytes] = OrderedDict()
        self.block_sz = 524288
        self.max_cache_blocks = 1024

    def _make_conn(self):
        return http.client.HTTPConnection(self.host, timeout=30) if self.scheme == "http" else http.client.HTTPSConnection(self.host, timeout=30)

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
                time.sleep(0.5 * att)
        raise IOError(f"Range read failed on {self.path}")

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


DIR_FILES_CACHE: dict[str, list[dict]] = {}
SLICE_CACHE: OrderedDict[tuple[str, int, int], np.ndarray] = OrderedDict()


def fetch_text(url: str, timeout: int = 15) -> str:
    for att in range(1, 3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read().decode("utf-8", "replace")
        except Exception:
            time.sleep(0.4 * att)
    return ""


def list_dir_fine_files(dir_url: str) -> list[dict]:
    if dir_url in DIR_FILES_CACHE:
        return DIR_FILES_CACHE[dir_url]
    html = fetch_text(dir_url, timeout=15)
    parsed: list[dict] = []
    if html:
        seen: set[str] = set()
        for href in re.findall(r'href="([^"]+\.0000\.h5)"', html):
            fn = href.split("/")[-1]
            if fn in seen:
                continue
            decoded = urllib.parse.unquote(fn)
            m = FILE_PAT.match(decoded)
            if not m:
                continue
            seen.add(fn)
            mjd_i, sec_i, tgt_s, seq_s = int(m.group(1)), int(m.group(2)), m.group(3), int(m.group(4))
            parsed.append({
                "filename": decoded,
                "url": dir_url + fn,
                "target": tgt_s,
                "norm_target": norm_name(tgt_s),
                "mjd": float(mjd_i) + float(sec_i) / 86400.0,
                "seq": seq_s,
            })
        parsed.sort(key=lambda x: (x["mjd"], x["seq"]))
    DIR_FILES_CACHE[dir_url] = parsed
    return parsed


def stream_fine_window(url: str, f_cand: float, half_bins: int = 16384) -> tuple[np.ndarray, dict, int, int] | None:
    for att in range(1, 4):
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
                arr = np.asarray(ds[:, 0, c0:c1] if ds.ndim == 3 else ds[:, c0:c1], dtype=np.float32)
                meta = {"fch1_mhz": fch1, "foff_mhz": foff, "tsamp_s": float(at["tsamp"]), "shape": shp}
            return arr, meta, c0, rf.bytes_read
        except Exception:
            if att == 3:
                return None
            time.sleep(0.8 * att)
        finally:
            if rf is not None:
                rf.close()
    return None


def stream_raw_slice(url: str, c0: int, c1: int) -> tuple[np.ndarray, int]:
    key = (url, int(c0), int(c1))
    if key in SLICE_CACHE:
        SLICE_CACHE.move_to_end(key)
        return SLICE_CACHE[key], 0
    for att in range(1, 5):
        rf = None
        try:
            rf = KeepAliveRangeFile(url)
            with h5py.File(rf, "r") as hf:
                ds = hf["data"]
                arr = np.asarray(ds[:, 0, c0:c1] if ds.ndim == 3 else ds[:, c0:c1], dtype=np.float32)
            if len(SLICE_CACHE) >= 36:
                SLICE_CACHE.popitem(last=False)
            SLICE_CACHE[key] = arr
            return arr, rf.bytes_read
        except Exception:
            if att == 4:
                raise
            time.sleep(1.0 * att)
        finally:
            if rf is not None:
                rf.close()
    raise RuntimeError(f"Unreachable stream failure on {url}")


def normalize_scan_preserve_persistent(arr: np.ndarray, c0: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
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


def live_forensic_vet_trigger(tr: dict, cad: dict, all_known_cads: list[dict]) -> dict:
    star = tr["star"]
    hn = norm_name(star)
    slab = tr["slab"]
    is_a = (tr.get("slab_role") == "SLAB_A") or (slab == cad["slab_a_name"])
    slab_c0 = int(cad["slab_a_c0"] if is_a else cad["slab_b_c0"])
    blk = int(tr["block"])
    gch = int(tr["global_ch"])
    f_cand = float(tr["freq_mhz"])
    w = max(8, int(float(tr["width_bins"])))
    c0 = slab_c0 + blk * BLOCK_CHANS
    c1 = c0 + BLOCK_CHANS
    local_bin = max(0, min(BLOCK_CHANS - 1, gch - blk * BLOCK_CHANS))
    lo = max(0, local_bin - max(w, 64))
    hi = min(BLOCK_CHANS, local_bin + max(w, 64) + 1)

    scans = cad["scans"]
    disc_slices = []
    off_local_peaks: list[float] = []
    disc_urls = set()
    bytes_total = 0
    scans_streamed = 0

    for s in scans:
        u = s.get("slab_a_url") if is_a else s.get("slab_b_url")
        if not u:
            u = s["url"]
        disc_urls.add(str(u))
        arr, nb = stream_raw_slice(str(u), c0, c1)
        bytes_total += nb
        scans_streamed += 1
        z_2d, spec_z, top4_z = normalize_scan_preserve_persistent(arr, c0)
        disc_slices.append((z_2d, spec_z, top4_z))
        if s["on_off"] == "OFF":
            off_local_peaks.append(round(float(np.max(spec_z[lo:hi])), 3))

    r1_off_max = max(off_local_peaks) if off_local_peaks else 0.0
    r5_pfb_dc = (abs((gch % CHUNK_SIZE) - COARSE_CENTER_BIN) <= 200) and (r1_off_max >= 50.0)
    r1_hit = r1_off_max >= R1_FIXED_OFF_THRESH

    # F1: Linear drift-projected OFF tube
    on_mjd, on_bin, on_t4 = [], [], []
    lo_s, hi_s = max(0, local_bin - 48), min(BLOCK_CHANS, local_bin + 49)
    for si in (0, 2, 4):
        _, _, t4z = disc_slices[si]
        seg = t4z[lo_s:hi_s]
        on_mjd.append(float(scans[si]["mjd"]))
        on_bin.append(lo_s + int(np.argmax(seg)))
        on_t4.append(float(np.max(seg)))
    fit_idx = [i for i, v in enumerate(on_t4) if v >= 5.0]
    if len(fit_idx) < 2:
        fit_idx = [0, 1, 2]
    t_arr = np.array([on_mjd[i] - on_mjd[0] for i in fit_idx], dtype=np.float64)
    b_arr = np.array([on_bin[i] for i in fit_idx], dtype=np.float64)
    if np.std(t_arr) > 0:
        slope, intercept = np.polyfit(t_arr, b_arr, 1)
    else:
        slope, intercept = 0.0, float(np.mean(b_arr))

    f1_sp_max = f1_t4_max = f1_px_max = 0.0
    for si in (1, 3, 5):
        z_2d, spec_z, top4_z = disc_slices[si]
        pred_bin = int(round(intercept + slope * (float(scans[si]["mjd"]) - on_mjd[0])))
        p_lo, p_hi = max(0, pred_bin - F1_DRIFT_HALF_WIDTH_BINS), min(BLOCK_CHANS, pred_bin + F1_DRIFT_HALF_WIDTH_BINS + 1)
        f1_sp_max = max(f1_sp_max, float(np.max(spec_z[p_lo:p_hi])))
        f1_t4_max = max(f1_t4_max, float(np.max(top4_z[p_lo:p_hi])))
        f1_px_max = max(f1_px_max, float(np.max(z_2d[:, p_lo:p_hi])))
    f1_hit = (f1_sp_max >= F1_OFF_SPEC_THRESH) or (f1_t4_max >= F1_OFF_TOP4_THRESH) or (f1_px_max >= F1_OFF_PIX_THRESH)

    # K1: Co-drifting +/-5 kHz sideband comb correlation
    df_mhz = abs(float(cad["scan0_hdf5_header"]["foff_mhz"]))
    half_5khz = max(64, int(round(0.005 / df_mhz)))
    k_lo, k_hi = max(0, local_bin - half_5khz), min(BLOCK_CHANS, local_bin + half_5khz + 1)
    best_on_sp = disc_slices[0][1][k_lo:k_hi]
    for si in (2, 4):
        if float(np.max(disc_slices[si][1][k_lo:k_hi])) > float(np.max(best_on_sp)):
            best_on_sp = disc_slices[si][1][k_lo:k_hi]
    k1_r_max = -1.0
    k1_matched_off = 0
    for si in (1, 3, 5):
        osp = disc_slices[si][1][k_lo:k_hi]
        if osp.size >= 32 and float(np.std(best_on_sp)) > 1e-6 and float(np.std(osp)) > 1e-6:
            r_val = float(np.corrcoef(best_on_sp, osp)[0, 1])
            if np.isfinite(r_val) and r_val > k1_r_max:
                k1_r_max = r_val
                on_peaks = set()
                for idx_k in np.where((best_on_sp >= K1_SIDEBAND_SIGMA) & (osp >= K1_SIDEBAND_SIGMA))[0]:
                    on_peaks.add(int(idx_k) // 16)
                k1_matched_off = max(k1_matched_off, len(on_peaks))
    k1_hit = (k1_r_max >= K1_CORR_MIN) and (k1_matched_off >= K1_SIDEBAND_MIN_COUNT)

    # F2: Same-session / contemporaneous sky-separated (>=300") matching-band peer checks
    mjd_mid = 0.5 * (float(scans[0]["mjd"]) + float(scans[-1]["mjd"]))
    peer_urls: list[dict] = []
    seen_p_urls: set[str] = set()

    dir_url = ""
    s0_u = str((scans[0].get("slab_a_url") if is_a else scans[0].get("slab_b_url")) or scans[0]["url"])
    if s0_u.startswith("https://bldata.berkeley.edu/"):
        dir_url = s0_u.rsplit("/", 1)[0] + "/"
    if dir_url:
        seq0 = int(scans[0].get("seq") or 0)
        cand_sf = [
            f for f in list_dir_fine_files(dir_url)
            if f["url"] not in disc_urls and f["norm_target"] != hn and not f["norm_target"].startswith("DIAG")
        ]
        cand_sf.sort(key=lambda f: (abs(f["seq"] - seq0), abs(f["mjd"] - mjd_mid)))
        for f in cand_sf[:8]:
            if f["url"] not in seen_p_urls:
                seen_p_urls.add(f["url"])
                peer_urls.append({"peer_star": f["target"], "relation": "SAME_SESSION", "dt_days": round(abs(f["mjd"] - mjd_mid), 4), "url": f["url"]})

    ra_t, dec_t = float(cad["ra_deg"]), float(cad["dec_deg"])
    bfam = cad["band_family"]
    tel_t = str(cad.get("telescope") or "")
    man_peers = []
    for pc in all_known_cads:
        pst = pc.get("star") or ""
        if pst == star or pc.get("band_family") != bfam:
            continue
        if tel_t and str(pc.get("telescope") or "") and str(pc.get("telescope") or "") != tel_t:
            continue
        ps_list = pc.get("scans") or []
        if not ps_list:
            continue
        pmjd = float(ps_list[0].get("mjd") or 0.0)
        dt_d = abs(pmjd - mjd_mid)
        if dt_d > 5.0:
            continue
        pra = float(pc.get("ra_deg") or ps_list[0].get("ra_deg") or 0.0)
        pdec = float(pc.get("dec_deg") or ps_list[0].get("dec_deg") or 0.0)
        sep = ang_sep_arcsec(ra_t, dec_t, pra, pdec)
        if sep < 300.0:
            continue
        pu = str((ps_list[0].get("slab_a_url") if is_a else ps_list[0].get("slab_b_url")) or ps_list[0].get("url") or "")
        if pu and pu not in disc_urls and pu not in seen_p_urls:
            man_peers.append((dt_d, sep, pst, pu))
    man_peers.sort(key=lambda x: (x[0], x[1], x[2]))
    for dt_d, sep, pst, pu in man_peers[:6]:
        if pu not in seen_p_urls:
            seen_p_urls.add(pu)
            peer_urls.append({"peer_star": pst, "relation": f"CONTEMP_{bfam}", "dt_days": round(dt_d, 3), "url": pu})

    peer_checks = []
    if not (r5_pfb_dc or r1_hit or f1_hit or k1_hit):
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
            pk = max(msp, mt4)
            peer_checks.append({"peer_star": pinfo["peer_star"], "relation": pinfo["relation"], "peak_sig": round(pk, 3)})

    n_peers_7 = sum(1 for p in peer_checks if p["peak_sig"] >= F2_PEER_7SIG)
    peer_max = max((p["peak_sig"] for p in peer_checks), default=0.0)
    f2_hit = (n_peers_7 >= 2) or (peer_max >= F2_PEER_10SIG)

    pillars = []
    if r5_pfb_dc:
        pillars.append("R5_PFB_DC_SPIKE")
    if r1_hit:
        pillars.append("R1_FIXED_OFF")
    if f1_hit:
        pillars.append("F1_DRIFT_OFF")
    if k1_hit:
        pillars.append("K1_SIDEBAND_COMB_OFF")
    if f2_hit:
        pillars.append("F2_SAME_SESSION_PEER")

    if pillars:
        verdict = f"PROVEN_RFI_{pillars[0]}"
        unresolved = 0
        evidence = f"Proven RFI via {'+'.join(pillars)}: OFF={r1_off_max:.2f}σ, F1={f1_t4_max:.2f}σ, K1_r={k1_r_max:.2f} (n={k1_matched_off}), F2_max={peer_max:.2f}σ."
    else:
        verdict = "UNRESOLVED_ETI_CANDIDATE"
        unresolved = 1
        evidence = (
            f"ZERO_FORCED_NEGATIVES: survived R1_OFF={r1_off_max:.2f}σ, F1={f1_t4_max:.2f}σ, "
            f"K1_r={k1_r_max:.2f} (n={k1_matched_off}), F2={peer_max:.2f}σ ({len(peer_checks)} peers)."
        )

    return {
        "verdict": verdict,
        "unresolved_eti": unresolved,
        "pillars": pillars,
        "scans_streamed": scans_streamed,
        "bytes_streamed": bytes_total,
        "r1_off_max": round(r1_off_max, 3),
        "f1_off_top4_max": round(f1_t4_max, 3),
        "k1_corr_max": round(k1_r_max, 4),
        "k1_sidebands": int(k1_matched_off),
        "f2_peers_checked": len(peer_checks),
        "f2_peer_max": round(peer_max, 3),
        "evidence": evidence,
    }


def write_csv(path: Path, rows: list[dict], fieldnames: list[str] | None = None) -> None:
    cols = fieldnames or (list(rows[0].keys()) if rows else [])
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for r in rows:
            w.writerow(r)


def main() -> int:
    ap = argparse.ArgumentParser(description="Spor N54 Stage 3: R5/R1/F1/K1/F2 Forensic Vetting & 1,000-Star Synthesis")
    ap.add_argument("--dry-run", action="store_true", help="Use 'dry_' prefix matching dry-run Stage 2 output")
    ap.add_argument("--output-prefix", default="", help="Optional prefix matching Stage 2 output")
    args = ap.parse_args()
    pref = args.output_prefix or ("dry_" if args.dry_run else "")

    s2 = json.loads((RES / f"{pref}N54_STAGE2_SUMMARY.json").read_text(encoding="utf-8"))
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    n53_prior = json.loads(N53_STAGE3_PATH.read_text(encoding="utf-8"))
    n52_ref = json.loads(N52_STAGE3_PATH.read_text(encoding="utf-8"))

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

    cad_rows = list(csv.DictReader((RES / f"{pref}N54_CADENCE_SUMMARY.csv").open("r", encoding="utf-8", newline="")))
    triggers = list(csv.DictReader((RES / f"{pref}N54_BLINDSPOT_V3_TRIGGERS.csv").open("r", encoding="utf-8", newline="")))
    tails = list(csv.DictReader((RES / f"{pref}N54_TOP16_SUBTHRESHOLD_TAILS.csv").open("r", encoding="utf-8", newline="")))
    bench_rows = list(csv.DictReader((RES / f"{pref}N54_SIGNAL_INJECTION_BENCHMARK.csv").open("r", encoding="utf-8", newline="")))
    cad_by_star = {c["star"]: c for c in manifest["cadences"]}

    vet_rows: list[dict] = []
    raw_cases: list[dict] = []
    for tr in triggers:
        cad = cad_by_star[tr["star"]]
        res = live_forensic_vet_trigger(tr, cad, all_known_cads)
        raw_cases.append({"star": tr["star"], "channel": tr["channel"], "freq_mhz": tr["freq_mhz"], **res})
        vet_rows.append({
            "star": tr["star"],
            "band_family": tr["band_family"],
            "slab_role": tr.get("slab_role", ""),
            "slab": tr["slab"],
            "block": tr["block"],
            "channel": tr["channel"],
            "global_ch": tr["global_ch"],
            "freq_mhz": tr["freq_mhz"],
            "snr_on_2nd": tr["snr_on_2nd"],
            "snr_off_max": tr["snr_off_max"],
            "r1_off_max": res["r1_off_max"],
            "f1_off_top4_max": res["f1_off_top4_max"],
            "k1_corr_max": res["k1_corr_max"],
            "k1_sidebands": res["k1_sidebands"],
            "f2_peers_checked": res["f2_peers_checked"],
            "f2_peer_max": res["f2_peer_max"],
            "pillars": "+".join(res["pillars"]),
            "forensic_verdict": res["verdict"],
            "unresolved_eti": res["unresolved_eti"],
            "evidence_summary": res["evidence"],
        })

    vet_cols = [
        "star", "band_family", "slab_role", "slab", "block", "channel", "global_ch", "freq_mhz",
        "snr_on_2nd", "snr_off_max", "r1_off_max", "f1_off_top4_max", "k1_corr_max", "k1_sidebands",
        "f2_peers_checked", "f2_peer_max", "pillars", "forensic_verdict", "unresolved_eti", "evidence_summary",
    ]
    write_csv(RES / f"{pref}N54_STAGE3_FORENSIC_VERDICTS.csv", vet_rows, fieldnames=vet_cols)

    tail_audit_rows: list[dict] = []
    for rk, tl in enumerate(tails, 1):
        ch_t = tl["channel"]
        gate = 6.8 if ch_t == "G4" else 14.0
        sc_on = float(tl["snr_on_2nd"])
        sc_off = float(tl["snr_off_max"])
        tail_audit_rows.append({
            "rank": rk,
            "star": tl["star"],
            "band_family": tl["band_family"],
            "slab": tl["slab"],
            "channel": ch_t,
            "block": tl["block"],
            "freq_mhz": tl["freq_mhz"],
            "dist_pc": tl["dist_pc"],
            "snr_on_2nd": sc_on,
            "snr_off_max": sc_off,
            "gate_2of3": gate,
            "margin_below_gate": round(gate - sc_on, 3),
            "status": "SUB_GATE_NOISE_TAIL",
        })
    write_csv(RES / f"{pref}N54_TOP16_FORENSIC_VETTING.csv", tail_audit_rows)

    unresolved_triggers = [v for v in vet_rows if int(v["unresolved_eti"]) > 0]
    unresolved_stars_n54 = sorted({v["star"] for v in unresolved_triggers})
    unresolved_blocks_n54 = {(v["star"], v["slab"], int(v["block"])) for v in unresolved_triggers}

    def ch_k(prefix: str) -> int:
        return len({v["star"] for v in unresolved_triggers if v["channel"].startswith(prefix)})

    def rate_of(morph: str) -> float:
        sub = [r for r in bench_rows if r["morphology"] == morph]
        return sum(int(r["n54_detected"]) for r in sub) / float(len(sub)) if sub else 0.0

    mean_comp = float(s2["calibration"]["mean_4ch_recall"])
    rate_g1 = rate_of("GAJJAR_PLASMA_10_350HZ")
    rate_g2 = rate_of("FINE_CURVED_ORBITAL")
    rate_g3 = rate_of("FINE_HARMONIC_COMB")
    rate_g4 = rate_of("TEMPORAL_OOK_PACKET_BURST")

    n_stars = len(cad_rows)
    k_n54_stars = len(unresolved_stars_n54)
    k_n54_blocks = len(unresolved_blocks_n54)

    n_un = sum(1 for r in cad_rows if is_true(r["is_ultra_nearby"]))
    k_un = len({v["star"] for v in unresolved_triggers if any(r["star"] == v["star"] and is_true(r["is_ultra_nearby"]) for r in cad_rows)})
    n_exo = sum(1 for r in cad_rows if is_true(r["is_exoplanet_host"]))
    k_exo = len({v["star"] for v in unresolved_triggers if any(r["star"] == v["star"] and is_true(r["is_exoplanet_host"]) for r in cad_rows)})
    n_xreg = sum(1 for r in cad_rows if is_true(r.get("is_crossregime_subms")))
    k_xreg = len({v["star"] for v in unresolved_triggers if any(r["star"] == v["star"] and is_true(r.get("is_crossregime_subms")) for r in cad_rows)})

    def band_n(bf: str) -> int:
        return sum(1 for r in cad_rows if r["band_family"] == bf)

    def band_k(bf: str) -> int:
        return len({v["star"] for v in unresolved_triggers if v["band_family"] == bf})

    n_gbtc, k_gbtc = band_n("GBT_C"), band_k("GBT_C")
    n_gbtx, k_gbtx = band_n("GBT_X"), band_k("GBT_X")
    n_gbts, k_gbts = band_n("GBT_S"), band_k("GBT_S")
    n_gbtl, k_gbtl = band_n("GBT_L"), band_k("GBT_L")
    n_pkss, k_pkss = band_n("PARKES_S"), band_k("PARKES_S")
    n_north_n54 = n_gbtc + n_gbtx + n_gbts + n_gbtl
    k_north_n54 = k_gbtc + k_gbtx + k_gbts + k_gbtl
    n_blk_all = int(s2["blocks_clean_total"])

    # Exact post-N53 900-star k=0 baseline
    c50 = n53_prior["cohorts"]
    p_north = c50["COMBINED_NORTH_GBT_EFF"]
    p_south = c50["COMBINED_SOUTH_PARKES_EFF"]
    p_lb = c50["COMBINED_ALLSKY_LBAND_EFF"]
    p_sb = c50["COMBINED_ALLSKY_SBAND_EFF"]
    p_cb = c50["COMBINED_ALLSKY_CBAND_EFF"]
    p_xb = c50["COMBINED_ALLSKY_XBAND_EFF"]
    p_exo = c50["COMBINED_ALLSKY_EXO_FINE_EFF"]
    p_900_eff = c50["COMBINED_ALLSKY_LSCX_900STAR_EFF"]
    p_900_raw = c50["COMBINED_ALLSKY_LSCX_900STAR_RAW"]
    p_blk = c50["COMBINED_BLOCKS_111296_EFF"]

    prior_900_unres = list(n53_prior.get("combined_unresolved_stars_900", []))
    combined_unres_1000 = prior_900_unres + [s for s in unresolved_stars_n54 if s not in prior_900_unres]

    cohorts = {
        "N54_ALL_100_RAW": bounds_dict(k_n54_stars, float(n_stars), n_stars),
        "N54_ALL_100_EFF": bounds_dict(k_n54_stars, float(n_stars) * mean_comp, n_stars),
        "N54_ULTRANEARBY_EFF": bounds_dict(k_un, float(n_un) * mean_comp, n_un),
        "N54_EXO_HOSTS_EFF": bounds_dict(k_exo, float(n_exo) * mean_comp, n_exo),
        "N54_CROSSREGIME_EFF": bounds_dict(k_xreg, float(n_xreg) * mean_comp, n_xreg),
        "N54_GBT_C_EFF": bounds_dict(k_gbtc, float(n_gbtc) * mean_comp, n_gbtc),
        "N54_GBT_X_EFF": bounds_dict(k_gbtx, float(n_gbtx) * mean_comp, n_gbtx),
        "N54_GBT_S_EFF": bounds_dict(k_gbts, float(n_gbts) * mean_comp, n_gbts),
        "N54_GBT_L_EFF": bounds_dict(k_gbtl, float(n_gbtl) * mean_comp, n_gbtl),
        "N54_PARKES_S_EFF": bounds_dict(k_pkss, float(n_pkss) * mean_comp, n_pkss),
        "N54_BLOCKS_12800_EFF": bounds_dict(k_n54_blocks, float(n_blk_all) * mean_comp, n_blk_all),
        "CH_G1_GAJJAR": bounds_dict(ch_k("G1"), float(n_stars) * rate_g1, n_stars),
        "CH_G2_DECHIRP": bounds_dict(ch_k("G2"), float(n_stars) * rate_g2, n_stars),
        "CH_G3_COMB": bounds_dict(ch_k("G3"), float(n_stars) * rate_g3, n_stars),
        "CH_G4_OOK_PACKET": bounds_dict(ch_k("G4"), float(n_stars) * rate_g4, n_stars),
        "COMBINED_NORTH_GBT_EFF": bounds_dict(
            int(p_north["k_unresolved"]) + k_north_n54,
            float(p_north["n_eff"]) + float(n_north_n54) * mean_comp,
            int(p_north["n_raw"]) + n_north_n54,
        ),
        "COMBINED_SOUTH_PARKES_EFF": bounds_dict(
            int(p_south["k_unresolved"]) + k_pkss,
            float(p_south["n_eff"]) + float(n_pkss) * mean_comp,
            int(p_south["n_raw"]) + n_pkss,
        ),
        "COMBINED_ALLSKY_LBAND_EFF": bounds_dict(
            int(p_lb["k_unresolved"]) + k_gbtl,
            float(p_lb["n_eff"]) + float(n_gbtl) * mean_comp,
            int(p_lb["n_raw"]) + n_gbtl,
        ),
        "COMBINED_ALLSKY_SBAND_EFF": bounds_dict(
            int(p_sb["k_unresolved"]) + k_gbts + k_pkss,
            float(p_sb["n_eff"]) + float(n_gbts + n_pkss) * mean_comp,
            int(p_sb["n_raw"]) + n_gbts + n_pkss,
        ),
        "COMBINED_ALLSKY_CBAND_EFF": bounds_dict(
            int(p_cb["k_unresolved"]) + k_gbtc,
            float(p_cb["n_eff"]) + float(n_gbtc) * mean_comp,
            int(p_cb["n_raw"]) + n_gbtc,
        ),
        "COMBINED_ALLSKY_XBAND_EFF": bounds_dict(
            int(p_xb["k_unresolved"]) + k_gbtx,
            float(p_xb["n_eff"]) + float(n_gbtx) * mean_comp,
            int(p_xb["n_raw"]) + n_gbtx,
        ),
        "COMBINED_ALLSKY_CXBAND_EFF": bounds_dict(
            int(p_cb["k_unresolved"]) + int(p_xb["k_unresolved"]) + k_gbtc + k_gbtx,
            float(p_cb["n_eff"]) + float(p_xb["n_eff"]) + float(n_gbtc + n_gbtx) * mean_comp,
            int(p_cb["n_raw"]) + int(p_xb["n_raw"]) + n_gbtc + n_gbtx,
        ),
        "COMBINED_ALLSKY_EXO_FINE_EFF": bounds_dict(
            int(p_exo["k_unresolved"]) + k_exo,
            float(p_exo["n_eff"]) + float(n_exo) * mean_comp,
            int(p_exo["n_raw"]) + n_exo,
        ),
        "COMBINED_ALLSKY_LSCX_1000STAR_RAW": bounds_dict(
            int(p_900_raw["k_unresolved"]) + k_n54_stars,
            float(int(p_900_raw["n_raw"]) + n_stars),
            int(p_900_raw["n_raw"]) + n_stars,
        ),
        "COMBINED_ALLSKY_LSCX_1000STAR_EFF": bounds_dict(
            int(p_900_eff["k_unresolved"]) + k_n54_stars,
            float(p_900_eff["n_eff"]) + float(n_stars) * mean_comp,
            int(p_900_eff["n_raw"]) + n_stars,
        ),
        "COMBINED_BLOCKS_124096_EFF": bounds_dict(
            int(p_blk["k_unresolved"]) + k_n54_blocks,
            float(p_blk["n_eff"]) + float(n_blk_all) * mean_comp,
            int(p_blk["n_raw"]) + n_blk_all,
        ),
        "N52_REFERENCE_SUBMS_610_EFF": n52_ref["cohorts"]["COMBINED_ALLSKY_SUBMS_610STAR_EFF"],
        "N52_REFERENCE_SUBMS_EXO_296_EFF": n52_ref["cohorts"]["COMBINED_ALLSKY_SUBMS_EXO_296_EFF"],
        "N52_REFERENCE_SUBMS_CX_199_EFF": n52_ref["cohorts"]["COMBINED_CXBAND_SUBMS_199_EFF"],
    }

    s3_sum = {
        "campaign": "SPOR_N54_1000STAR_SUB0P20PCT_LSCX_EXO_RADIO",
        "mode": "DRY_RUN" if pref.startswith("dry") else "PRODUCTION",
        "completed_utc": datetime.now(timezone.utc).isoformat(),
        "zero_forced_negatives": True,
        "prior_900star_unresolved_k": int(p_900_eff["k_unresolved"]),
        "stage2_triggers_total": len(triggers),
        "subthreshold_tails_audited": len(tail_audit_rows),
        "unresolved_eti_count_n54": len(unresolved_triggers),
        "unresolved_eti_stars_n54": len(unresolved_stars_n54),
        "unresolved_stars_n54_list": unresolved_stars_n54,
        "combined_unresolved_stars_1000": combined_unres_1000,
        "external_contacts_1000": cohorts["COMBINED_ALLSKY_LSCX_1000STAR_EFF"]["k_unresolved"],
        "forensics_scans_streamed_in_ram": sum(int(c["scans_streamed"]) for c in raw_cases),
        "forensics_bytes_streamed_in_ram": sum(int(c["bytes_streamed"]) for c in raw_cases),
        "verdict_counts": dict(Counter(v["forensic_verdict"] for v in vet_rows)),
        "stars_analyzed_n54": n_stars,
        "band_counts_n54": {"GBT_C": n_gbtc, "GBT_X": n_gbtx, "GBT_S": n_gbts, "GBT_L": n_gbtl, "PARKES_S": n_pkss},
        "ultra_nearby_count_n54": n_un,
        "exoplanet_hosts_n54": n_exo,
        "crossregime_subms_count_n54": n_xreg,
        "mean_signal_recall_pct": s2["calibration"]["mean_4ch_recall_pct"],
        "null_noise_fpr_pct": s2["calibration"]["null_fpr_pct"],
        "classical_1bin_completeness_pct": s2["calibration"]["classical_1bin_completeness_pct"],
        "combined_allsky_lscx_stars_total": cohorts["COMBINED_ALLSKY_LSCX_1000STAR_EFF"]["n_raw"],
        "combined_allsky_lscx_scans_total": int(s2["combined_1000star_scans_total"]),
        "combined_allsky_lscx_blocks_total": cohorts["COMBINED_BLOCKS_124096_EFF"]["n_raw"],
        "combined_allsky_clean_bw_mhz": float(s2["combined_1000star_clean_bw_mhz"]),
        "combined_exoplanet_hosts_total": cohorts["COMBINED_ALLSKY_EXO_FINE_EFF"]["n_raw"],
        "combined_cband_cadences_total": cohorts["COMBINED_ALLSKY_CBAND_EFF"]["n_raw"],
        "combined_xband_cadences_total": cohorts["COMBINED_ALLSKY_XBAND_EFF"]["n_raw"],
        "combined_cxband_cadences_total": cohorts["COMBINED_ALLSKY_CXBAND_EFF"]["n_raw"],
        "cohorts": cohorts,
    }
    (RES / f"{pref}N54_STAGE3_SUMMARY.json").write_text(json.dumps(s3_sum, indent=2) + "\n", encoding="utf-8")
    print(
        f"[N54 Stage 3 {'DRY-RUN' if pref.startswith('dry') else 'DONE'}] {len(triggers)} triggers -> "
        f"unresolved={k_n54_stars} ({unresolved_stars_n54}) | "
        f"1000-star L+S+C+X f95={cohorts['COMBINED_ALLSKY_LSCX_1000STAR_EFF']['jeffreys_f95_pct']:.5f}% "
        f"(raw={cohorts['COMBINED_ALLSKY_LSCX_1000STAR_RAW']['jeffreys_f95_pct']:.5f}%), "
        f"Exo({cohorts['COMBINED_ALLSKY_EXO_FINE_EFF']['n_raw']})={cohorts['COMBINED_ALLSKY_EXO_FINE_EFF']['jeffreys_f95_pct']:.5f}%, "
        f"C({cohorts['COMBINED_ALLSKY_CBAND_EFF']['n_raw']})={cohorts['COMBINED_ALLSKY_CBAND_EFF']['jeffreys_f95_pct']:.5f}%, "
        f"X({cohorts['COMBINED_ALLSKY_XBAND_EFF']['n_raw']})={cohorts['COMBINED_ALLSKY_XBAND_EFF']['jeffreys_f95_pct']:.5f}%, "
        f"C+X({cohorts['COMBINED_ALLSKY_CXBAND_EFF']['n_raw']})={cohorts['COMBINED_ALLSKY_CXBAND_EFF']['jeffreys_f95_pct']:.5f}%",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
