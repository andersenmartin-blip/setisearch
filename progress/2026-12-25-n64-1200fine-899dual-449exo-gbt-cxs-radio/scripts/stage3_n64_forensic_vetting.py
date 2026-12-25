#!/usr/bin/env python3
"""
Spor N64 Stage 3: Objective Radio Forensic Vetting (R5/R1/F1/K1/F2)
& Exact General-k 1,200-Star Fine-Channel / 899 Dual-Regime / 449 Fine Exo /
436 Dual Exo / 502 C+X Synthesis.

Zero forced negatives (`zero_forced_negatives: true`): every Stage 2 trigger is
evaluated objectively against raw RAM-streamed HDF5 data (OrderedDict LRU-1024,
512 KiB blocks) with:
  - R5_PFB_DC_SPIKE: coarse-channel DC bin artifact (>= 50 sigma in OFF)
  - R1_FIXED_OFF: raw +/-64-bin OFF scan peak (>= 7.5 sigma)
  - F1_DRIFT_OFF: drift-projected A1/A2/A3 trajectory in B1/C1/D1 (>= 7.0 spec / >= 8.5 top4)
  - K1_SIDEBAND_COMB_OFF: co-drifting +/-5 kHz spectral correlation r(ON, OFF) >= 0.40
    with >= 2 matched >= 5.0 sigma sideband peaks in OFF
  - F2_SAME_SESSION_PEER: same-session / contemporaneous (<= 5 d, >= 300") sky-separated
    peers at trigger frequency +/-2 kHz (>= 2 peers >= 7.0 sigma OR >= 1 peer >= 10.0 sigma)

All baseline cohorts are loaded strictly from the reconciled N63 synthesis + N61/N60/N54
sealed summaries (zero stale hardcoded values).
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

WS64 = ROOT / "analysis_workspace/work_n64_20261225_1200fine_899dual_449exo_gbt_cxs_radio"
RES = WS64 / "results"
MANIFEST_PATH = ROOT / "inputs_n64_20261225/n64_100star_1200fine_dual_exo_cxs_manifest.json"
N63_SYNTH_PATH = ROOT / "analysis_workspace/work_n63_20261224_dual_regime_1100x1100_radio_seti_publication_v2/results/N63_SYNTHESIS_SUMMARY.json"
N61_STAGE3_PATH = ROOT / "analysis_workspace/work_n61_20261223_hip117542_parkes_uwl_deep_radio_forensics/results/N61_STAGE3_SUMMARY.json"
N60_STAGE3_PATH = ROOT / "analysis_workspace/work_n60_20261223_parkes_uwl_100star_south_sub1pct_waterhole_radio/results/N60_STAGE3_SUMMARY.json"
N54_STAGE3_PATH = ROOT / "analysis_workspace/work_n54_20261214_1000star_sub0p20pct_lscx_exo_radio/results/N54_STAGE3_SUMMARY.json"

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
    ROOT / "inputs_n54_20261214/n54_100star_1000lscx_exo_manifest.json",
    ROOT / "inputs_n60_20261223/n60_parkes_uwl_100star_manifest.json",
]

CHUNK_SIZE = 1048576
BLOCK_CHANS = 16384
COARSE_CENTER_BIN = 524288
EDGE_MASK = 64
DC_MASK_HALF = 16
USER_AGENT = "SETIsearch-N64-Stage3/1.0"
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
    for _ in range(90):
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
    s = str(s or "").upper().strip().replace(" ", "")
    if s.endswith("_S") or s.endswith("_R"):
        s = s[:-2]
    return re.sub(r"[^A-Z0-9.+]", "", s)


def normalize_url(u: str) -> str:
    s = str(u or "").strip()
    if s.startswith("http://bldata.berkeley.edu"):
        return "https://" + s[len("http://"):]
    return s


def ang_sep_arcsec(ra1: float, dec1: float, ra2: float, dec2: float) -> float:
    r1, d1, r2, d2 = map(math.radians, (ra1, dec1, ra2, dec2))
    ca = math.sin(d1) * math.sin(d2) + math.cos(d1) * math.cos(d2) * math.cos(r1 - r2)
    return math.degrees(math.acos(max(-1.0, min(1.0, ca)))) * 3600.0


class KeepAliveRangeFile(io.RawIOBase):
    """Persistent HTTP/HTTPS Keep-Alive reader with OrderedDict LRU-1024 cache (512 KiB)."""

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
            req = urllib.request.Request(normalize_url(url), headers={"User-Agent": USER_AGENT})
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
    url = normalize_url(url)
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
    url = normalize_url(url)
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
        u = normalize_url(s.get("slab_a_url") if is_a else s.get("slab_b_url") or s["url"])
        disc_urls.add(u)
        arr, nb = stream_raw_slice(u, c0, c1)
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

    s0_u = normalize_url(scans[0].get("url") or "")
    dir_url = s0_u.rsplit("/", 1)[0] + "/" if s0_u.startswith("https://bldata.berkeley.edu/") else ""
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
    tel_t = str(cad.get("telescope") or "GBT")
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
        pu = normalize_url(ps_list[0].get("slab_a_url") if is_a else ps_list[0].get("slab_b_url") or ps_list[0].get("url") or "")
        if pu.endswith(".0000.h5") and pu not in disc_urls and pu not in seen_p_urls:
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
    ap = argparse.ArgumentParser(description="Spor N64 Stage 3: R5/R1/F1/K1/F2 Forensic Vetting & 1,200-Star Synthesis")
    ap.add_argument("--dry-run", action="store_true", help="Use 'dry_' prefix matching dry-run Stage 2 output")
    ap.add_argument("--output-prefix", default="", help="Optional prefix matching Stage 2 output")
    args = ap.parse_args()
    pref = args.output_prefix or ("dry_" if args.dry_run else "")

    s2 = json.loads((RES / f"{pref}N64_STAGE2_SUMMARY.json").read_text(encoding="utf-8"))
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    n63_syn = json.loads(N63_SYNTH_PATH.read_text(encoding="utf-8"))
    n61_s3 = json.loads(N61_STAGE3_PATH.read_text(encoding="utf-8"))
    n60_s3 = json.loads(N60_STAGE3_PATH.read_text(encoding="utf-8"))
    n54_s3 = json.loads(N54_STAGE3_PATH.read_text(encoding="utf-8"))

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

    cad_rows = list(csv.DictReader((RES / f"{pref}N64_CADENCE_SUMMARY.csv").open("r", encoding="utf-8", newline="")))
    triggers = list(csv.DictReader((RES / f"{pref}N64_STAGE2_TRIGGERS.csv").open("r", encoding="utf-8", newline="")))
    tails = list(csv.DictReader((RES / f"{pref}N64_SUBTHRESHOLD_TOP16.csv").open("r", encoding="utf-8", newline="")))
    bench_rows = list(csv.DictReader((RES / f"{pref}N64_SIGNAL_INJECTION_BENCHMARK.csv").open("r", encoding="utf-8", newline="")))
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
    write_csv(RES / f"{pref}N64_STAGE3_FORENSIC_VERDICTS.csv", vet_rows, fieldnames=vet_cols)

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
    write_csv(RES / f"{pref}N64_TOP16_FORENSIC_VETTING.csv", tail_audit_rows)

    unresolved_triggers = [v for v in vet_rows if int(v["unresolved_eti"]) > 0]
    unresolved_stars_n64 = sorted({v["star"] for v in unresolved_triggers})
    unresolved_blocks_n64 = {(v["star"], v["slab"], int(v["block"])) for v in unresolved_triggers}

    def ch_k(prefix: str) -> int:
        return len({v["star"] for v in unresolved_triggers if v["channel"].startswith(prefix)})

    def rate_of(morph: str) -> float:
        sub = [r for r in bench_rows if r["morphology"] == morph]
        return sum(int(r["n64_detected"]) for r in sub) / float(len(sub)) if sub else 0.0

    mean_comp = float(s2["calibration"]["mean_4ch_recall"])
    rate_g1 = rate_of("GAJJAR_PLASMA_10_350HZ")
    rate_g2 = rate_of("FINE_CURVED_ORBITAL")
    rate_g3 = rate_of("FINE_HARMONIC_COMB")
    rate_g4 = rate_of("TEMPORAL_OOK_PACKET_BURST")

    n_stars = len(cad_rows)
    k_n64_stars = len(unresolved_stars_n64)
    k_n64_blocks = len(unresolved_blocks_n64)

    n_un = sum(1 for r in cad_rows if is_true(r["is_ultra_nearby"]))
    k_un = len({v["star"] for v in unresolved_triggers if any(r["star"] == v["star"] and is_true(r["is_ultra_nearby"]) for r in cad_rows)})
    n_exo = sum(1 for r in cad_rows if is_true(r["is_exoplanet_host"]))
    k_exo = len({v["star"] for v in unresolved_triggers if any(r["star"] == v["star"] and is_true(r["is_exoplanet_host"]) for r in cad_rows)})
    n_dual = sum(1 for r in cad_rows if is_true(r.get("is_dual_regime", True)))
    k_dual = len({v["star"] for v in unresolved_triggers if any(r["star"] == v["star"] and is_true(r.get("is_dual_regime", True)) for r in cad_rows)})

    def band_n(bf: str) -> int:
        return sum(1 for r in cad_rows if r["band_family"] == bf)

    def band_k(bf: str) -> int:
        return len({v["star"] for v in unresolved_triggers if v["band_family"] == bf})

    n_gbtc, k_gbtc = band_n("GBT_C"), band_k("GBT_C")
    n_gbtx, k_gbtx = band_n("GBT_X"), band_k("GBT_X")
    n_gbts, k_gbts = band_n("GBT_S"), band_k("GBT_S")
    n_north_n64 = n_gbtc + n_gbtx + n_gbts
    k_north_n64 = k_gbtc + k_gbtx + k_gbts
    n_blk_all = int(s2["blocks_clean_total"])

    # Exact reconciled N63 + N61/N60 + N54 baselines
    c63 = n63_syn["cohorts"]
    c61 = n61_s3["cohorts"]
    c60 = n60_s3["cohorts"]
    c54 = n54_s3["cohorts"]

    p_fine_1100 = c63["FINE_ALLSKY_1100_EFF"]
    p_fine_1100_raw = c63["FINE_ALLSKY_1100_RAW"]
    p_subms_1100 = c63["SUBMS_ALLSKY_1100_EFF"]
    p_north_889 = c63["NORTH_GBT_FINE_889_EFF"]
    p_south_211 = c63["SOUTH_PARKES_FINE_211_EFF"]
    p_exo_fine_349 = c63["FINE_EXOPLANET_HOSTS_349_EFF"]
    p_dual_799 = c63["DUAL_REGIME_799_EFF"]
    p_dual_exo_336 = c63["DUAL_REGIME_EXO_HOSTS_EFF"]
    p_union_1401 = c63["UNION_ALLSKY_UNIQUE_1401_EFF"]
    p_union_exo_596 = c63["UNION_EXOPLANET_HOSTS_EFF"]

    p_lb_226 = c54["COMBINED_ALLSKY_LBAND_EFF"]
    p_sb_gbt_pks = c54["COMBINED_ALLSKY_SBAND_EFF"]  # 251 GBT_S + 111 Parkes_S = 362
    p_pks_111 = c54["COMBINED_SOUTH_PARKES_EFF"]     # 111 Parkes_S (n_eff=107.540)
    p_gbts_251_neff = float(p_sb_gbt_pks["n_eff"]) - float(p_pks_111["n_eff"])
    p_allsky_s_462 = c61["COMBINED_ALLSKY_SBAND_462_EFF"]
    p_cb_218 = c54["COMBINED_ALLSKY_CBAND_EFF"]
    p_xb_214 = c54["COMBINED_ALLSKY_XBAND_EFF"]
    p_cx_432 = c54["COMBINED_ALLSKY_CXBAND_EFF"]

    prior_blocks_raw = int(c54["COMBINED_BLOCKS_124096_EFF"]["n_raw"]) + int(c60["N60_BLOCKS_EFF"]["n_raw"])
    prior_blocks_neff = float(c54["COMBINED_BLOCKS_124096_EFF"]["n_eff"]) + float(c60["N60_BLOCKS_EFF"]["n_eff"])

    # Exact updated Fine-1200, Dual-Regime-899, Union-1401 efficiencies (N63 formula!)
    fine_tot_raw = int(p_fine_1100["n_raw"]) + n_stars
    fine_tot_neff = float(p_fine_1100["n_eff"]) + float(n_stars) * mean_comp
    subms_tot_raw = int(p_subms_1100["n_raw"])
    subms_tot_neff = float(p_subms_1100["n_eff"])
    eff_fine = fine_tot_neff / float(fine_tot_raw)
    eff_subms = subms_tot_neff / float(subms_tot_raw)
    eff_dual = 0.5 * (eff_fine + eff_subms)

    dual_tot_raw = int(p_dual_799["n_raw"]) + n_dual
    dual_tot_neff = float(dual_tot_raw) * eff_dual
    dual_tot_k = int(p_dual_799["k_unresolved"]) + k_dual

    dual_exo_raw = int(p_dual_exo_336["n_raw"]) + n_dual  # 100/100 are dual-regime exo hosts
    dual_exo_neff = float(dual_exo_raw) * eff_dual
    dual_exo_k = int(p_dual_exo_336["k_unresolved"]) + k_exo

    fine_only_raw = fine_tot_raw - dual_tot_raw
    subms_only_raw = subms_tot_raw - dual_tot_raw
    union_tot_raw = int(p_union_1401["n_raw"])
    assert fine_only_raw + subms_only_raw + dual_tot_raw == union_tot_raw or pref.startswith("dry"), (
        f"Partition mismatch: {dual_tot_raw}+{fine_only_raw}+{subms_only_raw} != {union_tot_raw}"
    )
    union_neff_updated = float(dual_tot_raw) * eff_dual + float(fine_only_raw) * eff_fine + float(subms_only_raw) * eff_subms
    union_k = int(p_union_1401["k_unresolved"]) + k_n64_stars

    # Union exoplanet hosts: 596 remains 596 unique stars, with 100 upgraded SUBMS_ONLY -> DUAL_REGIME
    union_exo_raw = int(p_union_exo_596["n_raw"])
    fine_exo_only_raw = int(p_exo_fine_349["n_raw"]) + n_exo - dual_exo_raw
    subms_exo_only_raw = union_exo_raw - dual_exo_raw - fine_exo_only_raw
    union_exo_neff_updated = (
        float(dual_exo_raw) * eff_dual
        + float(max(0, fine_exo_only_raw)) * eff_fine
        + float(max(0, subms_exo_only_raw)) * eff_subms
    )

    cohorts = {
        "N64_ALL_100_RAW": bounds_dict(k_n64_stars, float(n_stars), n_stars),
        "N64_ALL_100_EFF": bounds_dict(k_n64_stars, float(n_stars) * mean_comp, n_stars),
        "N64_ULTRANEARBY_EFF": bounds_dict(k_un, float(n_un) * mean_comp, n_un),
        "N64_EXO_HOSTS_EFF": bounds_dict(k_exo, float(n_exo) * mean_comp, n_exo),
        "N64_DUAL_REGIME_EFF": bounds_dict(k_dual, float(n_dual) * mean_comp, n_dual),
        "N64_GBT_C_EFF": bounds_dict(k_gbtc, float(n_gbtc) * mean_comp, n_gbtc),
        "N64_GBT_X_EFF": bounds_dict(k_gbtx, float(n_gbtx) * mean_comp, n_gbtx),
        "N64_GBT_S_EFF": bounds_dict(k_gbts, float(n_gbts) * mean_comp, n_gbts),
        "N64_BLOCKS_EFF": bounds_dict(k_n64_blocks, float(n_blk_all) * mean_comp, n_blk_all),
        "CH_G1_GAJJAR": bounds_dict(ch_k("G1"), float(n_stars) * rate_g1, n_stars),
        "CH_G2_DECHIRP": bounds_dict(ch_k("G2"), float(n_stars) * rate_g2, n_stars),
        "CH_G3_COMB": bounds_dict(ch_k("G3"), float(n_stars) * rate_g3, n_stars),
        "CH_G4_OOK_PACKET": bounds_dict(ch_k("G4"), float(n_stars) * rate_g4, n_stars),
        "COMBINED_FINE_ALLSKY_1200_RAW": bounds_dict(int(p_fine_1100_raw["k_unresolved"]) + k_n64_stars, float(fine_tot_raw), fine_tot_raw),
        "COMBINED_FINE_ALLSKY_1200_EFF": bounds_dict(int(p_fine_1100["k_unresolved"]) + k_n64_stars, fine_tot_neff, fine_tot_raw),
        "COMBINED_NORTH_GBT_FINE_989_EFF": bounds_dict(int(p_north_889["k_unresolved"]) + k_north_n64, float(p_north_889["n_eff"]) + float(n_north_n64) * mean_comp, int(p_north_889["n_raw"]) + n_north_n64),
        "COMBINED_SOUTH_PARKES_FINE_211_EFF": bounds_dict(int(p_south_211["k_unresolved"]), float(p_south_211["n_eff"]), int(p_south_211["n_raw"])),
        "COMBINED_ALLSKY_LBAND_226_EFF": bounds_dict(int(p_lb_226["k_unresolved"]), float(p_lb_226["n_eff"]), int(p_lb_226["n_raw"])),
        "COMBINED_GBT_SBAND_FINE_EFF": bounds_dict(k_gbts, p_gbts_251_neff + float(n_gbts) * mean_comp, 251 + n_gbts),
        "COMBINED_ALLSKY_SBAND_EFF": bounds_dict(int(p_allsky_s_462["k_unresolved"]) + k_gbts, float(p_allsky_s_462["n_eff"]) + float(n_gbts) * mean_comp, int(p_allsky_s_462["n_raw"]) + n_gbts),
        "COMBINED_GBT_CBAND_FINE_EFF": bounds_dict(int(p_cb_218["k_unresolved"]) + k_gbtc, float(p_cb_218["n_eff"]) + float(n_gbtc) * mean_comp, int(p_cb_218["n_raw"]) + n_gbtc),
        "COMBINED_GBT_XBAND_FINE_EFF": bounds_dict(int(p_xb_214["k_unresolved"]) + k_gbtx, float(p_xb_214["n_eff"]) + float(n_gbtx) * mean_comp, int(p_xb_214["n_raw"]) + n_gbtx),
        "COMBINED_GBT_CXBAND_FINE_EFF": bounds_dict(int(p_cx_432["k_unresolved"]) + k_gbtc + k_gbtx, float(p_cx_432["n_eff"]) + float(n_gbtc + n_gbtx) * mean_comp, int(p_cx_432["n_raw"]) + n_gbtc + n_gbtx),
        "COMBINED_ALLSKY_EXO_FINE_EFF": bounds_dict(int(p_exo_fine_349["k_unresolved"]) + k_exo, float(p_exo_fine_349["n_eff"]) + float(n_exo) * mean_comp, int(p_exo_fine_349["n_raw"]) + n_exo),
        "COMBINED_FINE_BLOCKS_EFF": bounds_dict(k_n64_blocks, prior_blocks_neff + float(n_blk_all) * mean_comp, prior_blocks_raw + n_blk_all),
        "DUAL_REGIME_899_RAW": bounds_dict(dual_tot_k, float(dual_tot_raw), dual_tot_raw),
        "DUAL_REGIME_899_EFF": bounds_dict(dual_tot_k, dual_tot_neff, dual_tot_raw),
        "DUAL_REGIME_EXO_436_EFF": bounds_dict(dual_exo_k, dual_exo_neff, dual_exo_raw),
        "UNION_ALLSKY_UNIQUE_1401_EFF": bounds_dict(union_k, union_neff_updated, union_tot_raw),
        "UNION_EXOPLANET_HOSTS_596_EFF": bounds_dict(union_k if k_exo > 0 else 0, union_exo_neff_updated, union_exo_raw),
        "SUBMS_ALLSKY_1100_REF_EFF": bounds_dict(int(p_subms_1100["k_unresolved"]), subms_tot_neff, subms_tot_raw),
    }

    s3_sum = {
        "campaign": "SPOR_N64_1200FINE_899DUAL_449EXO_GBT_CXS_RADIO",
        "mode": "DRY_RUN" if pref.startswith("dry") else "PRODUCTION",
        "completed_utc": datetime.now(timezone.utc).isoformat(),
        "zero_forced_negatives": True,
        "prior_1100fine_unresolved_k": int(p_fine_1100["k_unresolved"]),
        "stage2_triggers_total": len(triggers),
        "subthreshold_tails_audited": len(tail_audit_rows),
        "unresolved_eti_count_n64": len(unresolved_triggers),
        "unresolved_eti_stars_n64": len(unresolved_stars_n64),
        "unresolved_stars_n64_list": unresolved_stars_n64,
        "external_contacts_1200_fine": cohorts["COMBINED_FINE_ALLSKY_1200_EFF"]["k_unresolved"],
        "forensics_scans_streamed_in_ram": sum(int(c["scans_streamed"]) for c in raw_cases),
        "forensics_bytes_streamed_in_ram": sum(int(c["bytes_streamed"]) for c in raw_cases),
        "verdict_counts": dict(Counter(v["forensic_verdict"] for v in vet_rows)),
        "stars_analyzed_n64": n_stars,
        "band_counts_n64": {"GBT_C": n_gbtc, "GBT_X": n_gbtx, "GBT_S": n_gbts},
        "ultra_nearby_count_n64": n_un,
        "exoplanet_hosts_n64": n_exo,
        "dual_regime_count_n64": n_dual,
        "mean_signal_recall_pct": s2["calibration"]["mean_4ch_recall_pct"],
        "null_noise_fpr_pct": s2["calibration"]["null_fpr_pct"],
        "classical_1bin_completeness_pct": s2["calibration"]["classical_1bin_completeness_pct"],
        "combined_fine_stars_total": fine_tot_raw,
        "combined_fine_scans_total": int(s2["combined_1200fine_scans_total"]),
        "combined_fine_blocks_total": prior_blocks_raw + n_blk_all,
        "combined_fine_clean_bw_mhz": float(s2["combined_1200fine_clean_bw_mhz"]),
        "combined_dual_regime_stars_total": dual_tot_raw,
        "combined_fine_only_stars_total": fine_only_raw,
        "combined_subms_only_stars_total": subms_only_raw,
        "combined_union_unique_stars_total": union_tot_raw,
        "combined_fine_exo_hosts_total": cohorts["COMBINED_ALLSKY_EXO_FINE_EFF"]["n_raw"],
        "combined_dual_exo_hosts_total": dual_exo_raw,
        "combined_cxband_fine_total": cohorts["COMBINED_GBT_CXBAND_FINE_EFF"]["n_raw"],
        "cohorts": cohorts,
    }
    (RES / f"{pref}N64_STAGE3_SUMMARY.json").write_text(json.dumps(s3_sum, indent=2) + "\n", encoding="utf-8")
    print(
        f"[N64 Stage 3 {'DRY-RUN' if pref.startswith('dry') else 'DONE'}] {len(triggers)} triggers -> "
        f"unresolved={k_n64_stars} ({unresolved_stars_n64}) | "
        f"Fine({fine_tot_raw})={cohorts['COMBINED_FINE_ALLSKY_1200_EFF']['jeffreys_f95_pct']:.5f}% | "
        f"Dual({dual_tot_raw})={cohorts['DUAL_REGIME_899_EFF']['jeffreys_f95_pct']:.5f}% | "
        f"FineExo({cohorts['COMBINED_ALLSKY_EXO_FINE_EFF']['n_raw']})={cohorts['COMBINED_ALLSKY_EXO_FINE_EFF']['jeffreys_f95_pct']:.5f}% | "
        f"DualExo({dual_exo_raw})={cohorts['DUAL_REGIME_EXO_436_EFF']['jeffreys_f95_pct']:.5f}% | "
        f"C+X({cohorts['COMBINED_GBT_CXBAND_FINE_EFF']['n_raw']})={cohorts['COMBINED_GBT_CXBAND_FINE_EFF']['jeffreys_f95_pct']:.5f}%",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
