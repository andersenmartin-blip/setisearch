#!/usr/bin/env python3
"""
Spor N47 Stage 0: Build 100-Star Live Ultra-Nearby + C/X-Band + Exoplanet
Fine-Channel (~2.794 Hz) Radio-SETI Manifest.

Selects 100 untouched, beam-independent (>= 300 arcsec from all 600 prior
fine-channel stars across N11A..N42 and pairwise) stars uniting:
  - Cohort A: Ultra-Nearby Specials (1.30-6.4 pc: PROXCEN_S, ALPHACEN_S,
              LHS292, LHS288_S, LHS138_S; LHS1140 logged as legacy .fil)
  - Cohort B: Untouched Exoplanet Hosts (>= 42 hosts across NASA pscomppars,
              Gaia DR4, bl_tess, KEPLER, Parkes S, GBT C/X/S/L) -> pushes
              All-Sky Exoplanet Hosts (>= 206) below 1.00% Jeffreys f95 EFF
  - Cohort C: High-Frequency GBT C-band (4-8 GHz) & X-band (8-11.6 GHz)
              expansion (>= 30 GBT_C and >= 30 GBT_X in N47 across bldata
              bl_tess, collate*, and per-node blc*_blp*/ sessions), pushing
              the 700-star All-Sky L+S+C+X Census below 0.30% Jeffreys f95 EFF.

100% RAM-only HTTP/HTTPS verification; zero raw HDF5 files written to disk.
"""
from __future__ import annotations

import os

os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")
os.environ.setdefault("NUMEXPR_NUM_THREADS", "1")

import csv
import http.client
import io
import json
import math
import re
import socket
import sys
import threading
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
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

WS47 = ROOT / "analysis_workspace/work_n47_20261211_ultranearby_cxband_exoplanet_sub1pct_radio"
INP47 = ROOT / "inputs_n47_20261211"
WS31 = ROOT / "analysis_workspace/work_n31_20261202_gaia_dr4_day0_bl_crossmatch"
RANKED_CSV = WS31 / "results/N31_LIVE_DR4_RANKED_TARGETS.csv"
DR3_FALLBACK_CSV = ROOT / "analysis_workspace/work_n24_20261130_gaia_dr4_bl_radio_readiness/results/N24_DRYRUN_DR3_RANKED_TARGETS.csv"
N24_MASTER_CSV = ROOT / "analysis_workspace/work_n24_20261130_gaia_dr4_bl_radio_readiness/results/N24_BL_MASTER_GAIA_CATALOG.csv"

BLDATA_PIPELINE_URL = "https://bldata.berkeley.edu/pipeline/"
BL_TESS_BASE = "https://bldata.berkeley.edu/bl_tess/"
OPENDATA_API = "http://seti.berkeley.edu/opendata/api"
NASA_EXO_TAP = (
    "https://exoplanetarchive.ipac.caltech.edu/TAP/sync?"
    "query=select+hostname,tic_id,ra,dec,sy_dist,sy_pnum+from+pscomppars&format=csv"
)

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
]

TARGET_COUNT = 100
TARGET_EXO_MIN = 42
TARGET_GBT_C_MIN = 30
TARGET_GBT_X_MIN = 30
CHUNK_SIZE = 1048576
BEAM_EXCLUSION_ARCSEC = 300.0
USER_AGENT = "SETIsearch-N47-Stage0/1.0"

BAND_SPECS = {
    "GBT_L": ("HI_1420", 1420.4058, "OH_1666", 1666.4000, 10.0),
    "GBT_S": ("S_2295", 2295.0000, "S_2695", 2695.0000, 12.0),
    "GBT_C": ("PI_HI_4462", 4462.3363, "CH3OH_6668", 6668.5192, 10.0),
    "GBT_X": ("HE3_8666", 8665.6499, "RAS_10650", 10650.0000, 15.0),
    "PARKES_S": ("HI2_2841", 2840.8115, "CH_3264", 3263.7940, 40.0),
}

FILE_PAT = re.compile(
    r"^.*?_(\d{5})_(\d{5})_(.+?)_(\d{4})(?:\.(?:gpuspec|rawspec))?\.0000\.h5$"
)
SPLICED_PAT = re.compile(
    r"^spliced_.*?_(\d{5})_(\d{5})_(.+?)_(\d{4})(?:\.(?:gpuspec|rawspec))?\.0000\.h5$"
)

ULTRA_NEARBY_SPECS = [
    {
        "star": "PROXCEN_S",
        "common_name": "Proxima Centauri",
        "bl_query_target": "PROXCEN_S",
        "ra_deg": 217.4289,
        "dec_deg": -62.6795,
        "dist_pc": 1.3020,
        "dist_source": "GAIA_DR3_PARALLAX",
        "sp_type": "M5.5 V",
        "is_exoplanet_host": True,
        "n_exoplanets": 2,
        "dr3_source_id": "5853498713190525696",
        "dr4_source_id": "5853498713190525696",
        "ruwe": 0.96,
    },
    {
        "star": "ALPHACEN_S",
        "common_name": "Alpha Centauri AB",
        "bl_query_target": "ALPHACEN_S",
        "ra_deg": 219.9021,
        "dec_deg": -60.8340,
        "dist_pc": 1.3390,
        "dist_source": "HIPPARCOS_WDS",
        "sp_type": "G2 V",
        "is_exoplanet_host": False,
        "n_exoplanets": 0,
        "dr3_source_id": "",
        "dr4_source_id": "",
        "ruwe": 1.00,
    },
    {
        "star": "LHS292",
        "common_name": "LHS 292 (GJ 3622)",
        "bl_query_target": "LHS292",
        "ra_deg": 162.0525,
        "dec_deg": -11.3358,
        "dist_pc": 4.5570,
        "dist_source": "GAIA_DR3_PARALLAX",
        "sp_type": "M6.5 V",
        "is_exoplanet_host": False,
        "n_exoplanets": 0,
        "dr3_source_id": "3757407493125165440",
        "dr4_source_id": "3757407493125165440",
        "ruwe": 1.07,
    },
    {
        "star": "LHS288_S",
        "common_name": "LHS 288 (GJ 3618)",
        "bl_query_target": "LHS288_S",
        "ra_deg": 161.0882,
        "dec_deg": -61.2102,
        "dist_pc": 4.8320,
        "dist_source": "GAIA_DR3_PARALLAX",
        "sp_type": "M5.5 V",
        "is_exoplanet_host": False,
        "n_exoplanets": 0,
        "dr3_source_id": "5254614933000180992",
        "dr4_source_id": "5254614933000180992",
        "ruwe": 1.08,
    },
    {
        "star": "LHS138_S",
        "common_name": "LHS 138 (GJ 54.1 / YZ Cet)",
        "bl_query_target": "LHS138_S",
        "ra_deg": 18.1277,
        "dec_deg": -16.9989,
        "dist_pc": 3.7120,
        "dist_source": "GAIA_DR3_PARALLAX",
        "sp_type": "M4.5 V",
        "is_exoplanet_host": True,
        "n_exoplanets": 3,
        "dr3_source_id": "2357025466364602624",
        "dr4_source_id": "2357025466364602624",
        "ruwe": 1.01,
    },
]

_DIRECT_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def norm_name(s: str) -> str:
    return re.sub(r"[^A-Z0-9.+]", "", str(s or "").upper())


def strip_s_suffix(s: str) -> str:
    u = norm_name(s)
    return u[:-1] if len(u) > 2 and u.endswith("S") and not u.startswith(("TIC", "KEP", "LHS", "ROSS", "PROX", "ALPH")) else u


def is_true(val: object) -> bool:
    return str(val or "").strip().lower() in ("true", "1", "yes", "t")


def parse_float(val: object, default: float = 0.0) -> float:
    try:
        s = str(val or "").strip()
        return float(s) if s else default
    except Exception:
        return default


def ang_sep_arcsec(ra1: float, dec1: float, ra2: float, dec2: float) -> float:
    r1, d1, r2, d2 = map(math.radians, (ra1, dec1, ra2, dec2))
    ca = math.sin(d1) * math.sin(d2) + math.cos(d1) * math.cos(d2) * math.cos(r1 - r2)
    return math.degrees(math.acos(max(-1.0, min(1.0, ca)))) * 3600.0


def normalize_url(u: str) -> str:
    s = str(u or "").strip()
    if s.startswith("http://bldata.berkeley.edu"):
        return "https://" + s[len("http://"):]
    return s


class KeepAliveRangeFile(io.RawIOBase):
    """Persistent HTTP/HTTPS Keep-Alive reader for zero-disk HDF5 header verification."""

    def __init__(self, url: str, timeout: int = 20) -> None:
        p = urllib.parse.urlparse(url)
        self.scheme = p.scheme or "https"
        self.host = p.netloc
        self.path = p.path + ("?" + p.query if p.query else "")
        self.timeout = timeout
        self.conn = self._make_conn()
        self.conn.request("HEAD", self.path, headers={"User-Agent": USER_AGENT})
        r = self.conn.getresponse()
        r.read()
        if r.status != 200:
            raise IOError(f"HEAD HTTP {r.status} on {url}")
        ar = str(r.getheader("Accept-Ranges") or "").lower()
        if "bytes" not in ar:
            raise IOError(f"Accept-Ranges={ar!r} missing bytes on {url}")
        self.size = int(r.getheader("Content-Length") or 0)
        if self.size < 10_000_000:
            raise IOError(f"Suspicious small size {self.size} on {url}")
        self.pos = 0
        self.bytes_read = 0
        self.n_reqs = 0
        self._cache: dict[int, bytes] = {}
        self.block_sz = 262144

    def _make_conn(self):
        return (
            http.client.HTTPConnection(self.host, timeout=self.timeout)
            if self.scheme == "http"
            else http.client.HTTPSConnection(self.host, timeout=self.timeout)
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
        for att in range(1, 4):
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
                time.sleep(0.4 * att)
        raise IOError(f"Range failed on {self.path}")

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


def fetch_text(url: str, timeout: int = 20) -> str:
    for att in range(1, 4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with _DIRECT_OPENER.open(req, timeout=timeout) as r:
                return r.read().decode("utf-8", "replace")
        except Exception:
            if att == 3:
                return ""
            time.sleep(0.5 * att)
    return ""


def fetch_json(url: str, timeout: int = 25) -> dict | list:
    txt = fetch_text(url, timeout=timeout)
    if not txt:
        return {}
    try:
        return json.loads(txt)
    except Exception:
        return {}


def head_check(url: str, min_bytes: int = 10_000_000) -> tuple[bool, int]:
    p = urllib.parse.urlparse(url)
    path = p.path + ("?" + p.query if p.query else "")
    for att in range(1, 3):
        conn = None
        try:
            conn = (
                http.client.HTTPSConnection(p.netloc, timeout=12)
                if p.scheme == "https"
                else http.client.HTTPConnection(p.netloc, timeout=12)
            )
            conn.request("HEAD", path, headers={"User-Agent": USER_AGENT})
            r = conn.getresponse()
            r.read()
            ok = (r.status == 200) and ("bytes" in str(r.getheader("Accept-Ranges") or "").lower())
            clen = int(r.getheader("Content-Length") or 0)
            return ok and clen >= min_bytes, clen
        except Exception:
            time.sleep(0.3 * att)
        finally:
            if conn is not None:
                try:
                    conn.close()
                except Exception:
                    pass
    return False, 0


def read_h5_header(url: str, min_time: int = 8) -> dict | None:
    rf = None
    try:
        rf = KeepAliveRangeFile(url, timeout=15)
        with h5py.File(rf, "r") as hf:
            ds = hf["data"]
            at = dict(ds.attrs)
            shp = list(ds.shape)
            if len(shp) < 3 or int(shp[0]) < min_time or int(shp[0]) > 256 or int(shp[-1]) < 1_000_000:
                return None
            if min_time >= 8 and ds.chunks and int(ds.chunks[-1]) > 2_097_152:
                return None
            foff = float(at["foff"])
            if not (2.5e-6 <= abs(foff) <= 3.2e-6):
                return None
            fch1 = float(at["fch1"])
            nc = int(shp[-1])
            f2 = fch1 + foff * (nc - 1)
            return {
                "shape": shp,
                "chunks": list(ds.chunks) if ds.chunks else None,
                "fch1_mhz": fch1,
                "foff_mhz": foff,
                "tsamp_s": float(at["tsamp"]),
                "f_lo_mhz": min(fch1, f2),
                "f_hi_mhz": max(fch1, f2),
                "ra_deg_hdr": parse_float(at.get("src_raj"), 0.0) * 15.0 if "src_raj" in at else None,
                "dec_deg_hdr": parse_float(at.get("src_dej"), 0.0) if "src_dej" in at else None,
            }
    except Exception:
        return None
    finally:
        if rf is not None:
            rf.close()


def chunk_bounds(f_target: float, fch1: float, foff: float, n_chans: int) -> tuple[int, int, float, float] | None:
    idx = int(round((f_target - fch1) / foff))
    c0 = (idx // CHUNK_SIZE) * CHUNK_SIZE
    c1 = c0 + CHUNK_SIZE
    if not (0 <= c0 < c1 <= n_chans):
        return None
    fa, fb = fch1 + foff * c0, fch1 + foff * (c1 - 1)
    flo_c, fhi_c = min(fa, fb), max(fa, fb)
    if not (flo_c <= f_target <= fhi_c):
        return None
    return c0, c1, round(flo_c, 6), round(fhi_c, 6)


def classify_spliced_band(hdr: dict, allow_bands: tuple[str, ...] = ("GBT_C", "GBT_X", "GBT_S", "GBT_L")) -> dict | None:
    f_lo, f_hi = hdr["f_lo_mhz"], hdr["f_hi_mhz"]
    fch1, foff, n_chans = hdr["fch1_mhz"], hdr["foff_mhz"], int(hdr["shape"][-1])
    for family in allow_bands:
        sa_nm, sa_tgt, sb_nm, sb_tgt, sefd = BAND_SPECS[family]
        if f_lo <= min(sa_tgt, sb_tgt) - 1.5 and f_hi >= max(sa_tgt, sb_tgt) + 1.5:
            ba = chunk_bounds(sa_tgt, fch1, foff, n_chans)
            bb = chunk_bounds(sb_tgt, fch1, foff, n_chans)
            if ba and bb:
                return {
                    "band_family": family,
                    "sefd_jy": sefd,
                    "slab_a_name": sa_nm,
                    "slab_a_target_mhz": sa_tgt,
                    "slab_a_c0": ba[0],
                    "slab_a_c1": ba[1],
                    "slab_a_f_lo_mhz": ba[2],
                    "slab_a_f_hi_mhz": ba[3],
                    "slab_b_name": sb_nm,
                    "slab_b_target_mhz": sb_tgt,
                    "slab_b_c0": bb[0],
                    "slab_b_c1": bb[1],
                    "slab_b_f_lo_mhz": bb[2],
                    "slab_b_f_hi_mhz": bb[3],
                }
    return None


def is_valid_abacad_group(grp: list[dict], target_aliases: set[str]) -> bool:
    if len(grp) != 6:
        return False
    norms = [norm_name(x["target"]) for x in grp]
    if not (norms[0] in target_aliases and norms[2] in target_aliases and norms[4] in target_aliases):
        return False
    if any(norms[i] in target_aliases for i in (1, 3, 5)):
        return False
    mjds = [float(x["mjd"]) for x in grp]
    if len(set(round(m, 8) for m in mjds)) != 6 or (mjds[-1] - mjds[0]) > 0.12:
        return False
    return True


def find_abacad_groups(files: list[dict], target_aliases: set[str]) -> list[list[dict]]:
    ordered = sorted(files, key=lambda x: (float(x["mjd"]), int(x.get("seq", 0))))
    n = len(ordered)
    out: list[list[dict]] = []
    i = 0
    while i <= n - 6:
        grp = ordered[i : i + 6]
        if is_valid_abacad_group(grp, target_aliases):
            out.append(grp)
            i += 6
        else:
            i += 1
    return out


# Session metadata caches (thread-safe)
PIPE_LOCK = threading.Lock()
SESS_DIRS_CACHE: dict[str, list[str]] = {}
DIR_FILES_CACHE: dict[tuple[str, str], list[dict]] = {}
DIR_HDR_CACHE: dict[tuple[str, str], dict | None] = {}
BL_TESS_CACHE: dict[str, list[dict]] = {}


def parse_dir_h5_files(url_dir: str) -> list[dict]:
    html = fetch_text(url_dir, timeout=15)
    parsed: list[dict] = []
    if not html:
        return parsed
    seen_fn: set[str] = set()
    for href in re.findall(r'href="([^"]+\.0000\.h5)"', html):
        fn_clean = href.split("/")[-1]
        if fn_clean in seen_fn:
            continue
        decoded = urllib.parse.unquote(fn_clean)
        m = FILE_PAT.match(decoded)
        if not m:
            continue
        seen_fn.add(fn_clean)
        mjd_i, sec_i, tgt_s, seq_s = int(m.group(1)), int(m.group(2)), m.group(3), int(m.group(4))
        parsed.append({
            "filename": decoded,
            "url": url_dir + fn_clean,
            "target": tgt_s,
            "norm_target": norm_name(tgt_s),
            "mjd_i": mjd_i,
            "sec_i": sec_i,
            "mjd": float(mjd_i) + float(sec_i) / 86400.0,
            "seq": seq_s,
        })
    parsed.sort(key=lambda x: (x["mjd"], x["seq"]))
    return parsed


def get_session_dirs(sess: str) -> list[str]:
    with PIPE_LOCK:
        if sess in SESS_DIRS_CACHE:
            return SESS_DIRS_CACHE[sess]
    html = fetch_text(f"{BLDATA_PIPELINE_URL}{sess}/", timeout=15)
    dirs = [d for d in re.findall(r'href="([^"]+/)"', html) if d != "../"]
    with PIPE_LOCK:
        SESS_DIRS_CACHE[sess] = dirs
    return dirs


def get_dir_files(sess: str, sub: str) -> list[dict]:
    key = (sess, sub)
    with PIPE_LOCK:
        if key in DIR_FILES_CACHE:
            return DIR_FILES_CACHE[key]
    files = parse_dir_h5_files(f"{BLDATA_PIPELINE_URL}{sess}/{sub}")
    with PIPE_LOCK:
        DIR_FILES_CACHE[key] = files
    return files


def get_dir_sample_hdr(sess: str, sub: str) -> dict | None:
    key = (sess, sub)
    with PIPE_LOCK:
        if key in DIR_HDR_CACHE:
            return DIR_HDR_CACHE[key]
    files = get_dir_files(sess, sub)
    # Use min_time=1 so calibrator files (shape[0]=6) still reveal the node's frequency band
    hdr = read_h5_header(files[0]["url"], min_time=1) if files else None
    with PIPE_LOCK:
        DIR_HDR_CACHE[key] = hdr
    return hdr


def verify_pipeline_session_for_target(
    aliases: set[str],
    sess: str,
    allow_bands: tuple[str, ...],
) -> dict | None:
    dirs = get_session_dirs(sess)
    if not dirs:
        return None

    # 1. Try spliced dirs (holding/, collate*/, collate/) first
    spliced_dirs = [d for d in dirs if d.startswith(("holding", "collate"))]
    for sd in spliced_dirs:
        files = get_dir_files(sess, sd)
        for grp in find_abacad_groups(files, aliases):
            urls = [x["url"] for x in grp]
            if len(set(urls)) != 6:
                continue
            hdr = read_h5_header(urls[0])
            if hdr is None:
                continue
            sl = classify_spliced_band(hdr, allow_bands=allow_bands)
            if sl is None:
                continue
            sizes = []
            ok_all = True
            for u in urls:
                ok_h, sz = head_check(u)
                if not ok_h:
                    ok_all = False
                    break
                sizes.append(sz)
            if not ok_all:
                continue
            roles = ["A1", "B1", "A2", "C1", "A3", "D1"]
            return {
                "source_layout": f"BLDATA_PIPELINE_{sd.rstrip('/').upper()}",
                "cadence_id": f"{sess}_{grp[0]['seq']}",
                "session_id": sess,
                "session_holding_url": f"{BLDATA_PIPELINE_URL}{sess}/{sd}",
                "telescope": "GBT",
                "center_freq_mhz": round(0.5 * (hdr["f_lo_mhz"] + hdr["f_hi_mhz"]), 3),
                "scan0_hdf5_header": {k: hdr[k] for k in ("shape", "chunks", "fch1_mhz", "foff_mhz", "tsamp_s")},
                "hdr_ra_deg": hdr.get("ra_deg_hdr"),
                "hdr_dec_deg": hdr.get("dec_deg_hdr"),
                "slab_info": sl,
                "scans": [
                    {
                        "role": roles[idx],
                        "on_off": "ON" if idx in (0, 2, 4) else "OFF",
                        "api_target": x["target"],
                        "mjd": round(x["mjd"], 6),
                        "remote_bytes": sizes[idx],
                        "slab_a_bytes": sizes[idx],
                        "slab_b_bytes": sizes[idx],
                        "url": x["url"],
                        "slab_a_url": x["url"],
                        "slab_b_url": x["url"],
                        "filename": x["filename"],
                        "seq": x["seq"],
                    }
                    for idx, x in enumerate(grp)
                ],
            }

    # 2. Try per-node blc*_blp*/ or blc*/ (for GBT_C and GBT_X)
    cx_bands = [b for b in allow_bands if b in ("GBT_C", "GBT_X")]
    node_dirs = sorted([d for d in dirs if d.startswith("blc")])
    if not cx_bands or len(node_dirs) < 2:
        return None

    # Split into contiguous receiver banks (<40 vs >=40) and HTML pre-filter each bank
    def _blc_num(nd: str) -> int:
        m_n = re.search(r"(\d+)", nd)
        return int(m_n.group(1)) if m_n else 0

    banks = [
        [nd for nd in node_dirs if _blc_num(nd) < 40],
        [nd for nd in node_dirs if _blc_num(nd) >= 40],
    ]
    active_banks: list[list[str]] = []
    for bk in banks:
        if len(bk) >= 2 and find_abacad_groups(get_dir_files(sess, bk[0]), aliases):
            active_banks.append(bk)
    if not active_banks:
        return None

    def _find_node_for_freq(bk: list[str], h_lo_idx: int, f_first: float, f_last: float, f_tgt: float) -> tuple[str | None, dict | None, tuple | None]:
        # Linear interpolation estimate + nearby offsets, falling back to binary/full scan within bank
        n_bk = len(bk)
        if abs(f_last - f_first) > 1.0:
            idx_est = int(round((f_tgt - f_first) / (f_last - f_first) * (n_bk - 1)))
            idx_est = max(0, min(n_bk - 1, idx_est))
        else:
            idx_est = n_bk // 2
        tried: set[int] = set()
        cand_indices = [idx_est] + [idx_est + off for off in (-1, 1, -2, 2, -3, 3, -4, 4)]
        for ii in cand_indices:
            if 0 <= ii < n_bk and ii not in tried:
                tried.add(ii)
                nd = bk[ii]
                h = get_dir_sample_hdr(sess, nd)
                if h and h["f_lo_mhz"] <= f_tgt <= h["f_hi_mhz"]:
                    cb = chunk_bounds(f_tgt, h["fch1_mhz"], h["foff_mhz"], int(h["shape"][-1]))
                    if cb:
                        return nd, h, cb
        # Check remaining nodes in bank only if missed by linear estimate
        rem = [bk[i] for i in range(n_bk) if i not in tried]
        if rem:
            with ThreadPoolExecutor(max_workers=8) as ex:
                for nd, h in ex.map(lambda x: (x, get_dir_sample_hdr(sess, x)), rem):
                    if h and h["f_lo_mhz"] <= f_tgt <= h["f_hi_mhz"]:
                        cb = chunk_bounds(f_tgt, h["fch1_mhz"], h["foff_mhz"], int(h["shape"][-1]))
                        if cb:
                            return nd, h, cb
        return None, None, None

    for bk in active_banks:
        # Read ONLY the 2 endpoints of the bank first
        h0 = get_dir_sample_hdr(sess, bk[0])
        h1 = get_dir_sample_hdr(sess, bk[-1])
        if not (h0 and h1):
            continue
        f_lo_bk = min(h0["f_lo_mhz"], h1["f_lo_mhz"])
        f_hi_bk = max(h0["f_hi_mhz"], h1["f_hi_mhz"])
        f_first_mid = 0.5 * (h0["f_lo_mhz"] + h0["f_hi_mhz"])
        f_last_mid = 0.5 * (h1["f_lo_mhz"] + h1["f_hi_mhz"])

        for family in cx_bands:
            sa_nm, sa_tgt, sb_nm, sb_tgt, sefd = BAND_SPECS[family]
            if not (f_lo_bk <= sa_tgt <= f_hi_bk and f_lo_bk <= sb_tgt <= f_hi_bk):
                continue

            node_a, hdr_a, ba = _find_node_for_freq(bk, 0, f_first_mid, f_last_mid, sa_tgt)
            node_b, hdr_b, bb = _find_node_for_freq(bk, 0, f_first_mid, f_last_mid, sb_tgt)
            if not (node_a and node_b and ba and bb):
                continue

            files_a = get_dir_files(sess, node_a)
            files_b = get_dir_files(sess, node_b)
            b_idx = {(x["mjd_i"], x["sec_i"], x["norm_target"], x["seq"]): x for x in files_b}
            b_mjd_idx = {(x["mjd_i"], x["sec_i"], x["norm_target"]): x for x in files_b}

            for grp_a in find_abacad_groups(files_a, aliases):
                grp_b = []
                for xa in grp_a:
                    xb = b_idx.get((xa["mjd_i"], xa["sec_i"], xa["norm_target"], xa["seq"]))
                    if xb is None:
                        xb = b_mjd_idx.get((xa["mjd_i"], xa["sec_i"], xa["norm_target"]))
                    if xb is None:
                        grp_b = []
                        break
                    grp_b.append(xb)
                if len(grp_b) != 6:
                    continue

                # Parallel HEAD check all 12 scan files (6 Slab A + 6 Slab B)
                urls_12 = [xa["url"] for xa in grp_a] + [xb["url"] for xb in grp_b]
                with ThreadPoolExecutor(max_workers=6) as ex:
                    res_12 = list(ex.map(head_check, urls_12))
                if not all(ok for ok, _ in res_12):
                    continue
                sizes_a = [sz for _, sz in res_12[:6]]
                sizes_b = [sz for _, sz in res_12[6:]]

                # Verify exact scan0 header of both nodes
                ha0 = read_h5_header(grp_a[0]["url"])
                hb0 = read_h5_header(grp_b[0]["url"])
                if not (ha0 and hb0):
                    continue
                ba0 = chunk_bounds(sa_tgt, ha0["fch1_mhz"], ha0["foff_mhz"], int(ha0["shape"][-1]))
                bb0 = chunk_bounds(sb_tgt, hb0["fch1_mhz"], hb0["foff_mhz"], int(hb0["shape"][-1]))
                if not (ba0 and bb0):
                    continue

                roles = ["A1", "B1", "A2", "C1", "A3", "D1"]
                sl = {
                    "band_family": family,
                    "sefd_jy": sefd,
                    "slab_a_name": sa_nm,
                    "slab_a_target_mhz": sa_tgt,
                    "slab_a_c0": ba0[0],
                    "slab_a_c1": ba0[1],
                    "slab_a_f_lo_mhz": ba0[2],
                    "slab_a_f_hi_mhz": ba0[3],
                    "slab_b_name": sb_nm,
                    "slab_b_target_mhz": sb_tgt,
                    "slab_b_c0": bb0[0],
                    "slab_b_c1": bb0[1],
                    "slab_b_f_lo_mhz": bb0[2],
                    "slab_b_f_hi_mhz": bb0[3],
                }
                return {
                    "source_layout": f"BLDATA_PIPELINE_PERNODE_{node_a.rstrip('/')}+{node_b.rstrip('/')}",
                    "cadence_id": f"{sess}_{grp_a[0]['seq']}",
                    "session_id": sess,
                    "session_holding_url": f"{BLDATA_PIPELINE_URL}{sess}/",
                    "slab_a_dir": node_a,
                    "slab_b_dir": node_b,
                    "telescope": "GBT",
                    "center_freq_mhz": round(0.5 * (sa_tgt + sb_tgt), 3),
                    "scan0_hdf5_header": {k: ha0[k] for k in ("shape", "chunks", "fch1_mhz", "foff_mhz", "tsamp_s")},
                    "scan0_slab_b_header": {k: hb0[k] for k in ("shape", "chunks", "fch1_mhz", "foff_mhz", "tsamp_s")},
                    "hdr_ra_deg": ha0.get("ra_deg_hdr"),
                    "hdr_dec_deg": ha0.get("dec_deg_hdr"),
                    "slab_info": sl,
                    "scans": [
                        {
                            "role": roles[idx],
                            "on_off": "ON" if idx in (0, 2, 4) else "OFF",
                            "api_target": xa["target"],
                            "mjd": round(xa["mjd"], 6),
                            "remote_bytes": sizes_a[idx] + sizes_b[idx],
                            "slab_a_bytes": sizes_a[idx],
                            "slab_b_bytes": sizes_b[idx],
                            "url": xa["url"],
                            "slab_a_url": xa["url"],
                            "slab_b_url": xb["url"],
                            "filename": xa["filename"],
                            "slab_b_filename": xb["filename"],
                            "seq": xa["seq"],
                        }
                        for idx, (xa, xb) in enumerate(zip(grp_a, grp_b))
                    ],
                }
    return None


def get_bl_tess_files(band_dir: str) -> list[dict]:
    with PIPE_LOCK:
        if band_dir in BL_TESS_CACHE:
            return BL_TESS_CACHE[band_dir]
    files = parse_dir_h5_files(f"{BL_TESS_BASE}{band_dir}/")
    with PIPE_LOCK:
        BL_TESS_CACHE[band_dir] = files
    return files


def verify_bl_tess_tic(tic_norm: str, band_dirs: tuple[str, ...] = ("c_band", "x_band", "s_band", "l_band")) -> dict | None:
    aliases = {tic_norm}
    for bd in band_dirs:
        files = get_bl_tess_files(bd)
        cand_files = [f for f in files if f["norm_target"] == tic_norm]
        if len(cand_files) < 3:
            continue
        # Preserve file window around target timestamps
        for i in range(len(files)):
            if files[i]["norm_target"] != tic_norm:
                continue
            win = files[i : i + 6]
            if not is_valid_abacad_group(win, aliases):
                continue
            urls = [x["url"] for x in win]
            if len(set(urls)) != 6:
                continue
            hdr = read_h5_header(urls[0])
            if hdr is None:
                continue
            sl = classify_spliced_band(hdr, allow_bands=("GBT_C", "GBT_X", "GBT_S", "GBT_L"))
            if sl is None:
                continue
            sizes = []
            ok_all = True
            for u in urls:
                ok_h, sz = head_check(u)
                if not ok_h:
                    ok_all = False
                    break
                sizes.append(sz)
            if not ok_all:
                continue
            roles = ["A1", "B1", "A2", "C1", "A3", "D1"]
            return {
                "source_layout": f"BL_TESS_{bd.upper()}",
                "cadence_id": f"BLTESS_{bd}_{win[0]['mjd_i']}_{win[0]['seq']}",
                "session_id": f"bl_tess_{bd}",
                "session_holding_url": f"{BL_TESS_BASE}{bd}/",
                "telescope": "GBT",
                "center_freq_mhz": round(0.5 * (hdr["f_lo_mhz"] + hdr["f_hi_mhz"]), 3),
                "scan0_hdf5_header": {k: hdr[k] for k in ("shape", "chunks", "fch1_mhz", "foff_mhz", "tsamp_s")},
                "hdr_ra_deg": hdr.get("ra_deg_hdr"),
                "hdr_dec_deg": hdr.get("dec_deg_hdr"),
                "slab_info": sl,
                "scans": [
                    {
                        "role": roles[idx],
                        "on_off": "ON" if idx in (0, 2, 4) else "OFF",
                        "api_target": x["target"],
                        "mjd": round(x["mjd"], 6),
                        "remote_bytes": sizes[idx],
                        "slab_a_bytes": sizes[idx],
                        "slab_b_bytes": sizes[idx],
                        "url": x["url"],
                        "slab_a_url": x["url"],
                        "slab_b_url": x["url"],
                        "filename": x["filename"],
                        "seq": x["seq"],
                    }
                    for idx, x in enumerate(win)
                ],
            }
    return None


def verify_opendata_api_cadence(query_targets: list[str], allow_bands: tuple[str, ...] = ("PARKES_S", "GBT_C", "GBT_X", "GBT_S", "GBT_L")) -> dict | None:
    suffixes = (".0000.h5", "_fine.h5")
    aliases = set()
    for qt in query_targets:
        aliases.add(norm_name(qt))
        aliases.add(strip_s_suffix(qt))
        if not qt.upper().endswith("_S"):
            aliases.add(norm_name(qt + "_S"))

    cids: list[str] = []
    for q in query_targets:
        res = fetch_json(f"{OPENDATA_API}/query-files?target={urllib.parse.quote(q)}&cadence=True", timeout=25)
        rows = res.get("data", []) if isinstance(res, dict) else []
        for x in rows:
            u = str(x.get("url") or "").lower()
            cu = str(x.get("cadence_url") or "")
            if u.endswith(suffixes) and cu:
                cid = cu.rstrip("/").split("/")[-1]
                if cid not in cids:
                    cids.append(cid)

    # Prefer non-MJD-57941-blpd8-dl2 URLs or test all cadences cleanly
    for cid in cids:
        cd = fetch_json(f"{OPENDATA_API}/get-cadence/{cid}", timeout=25)
        scans_raw = [x for x in (cd.get("data", []) if isinstance(cd, dict) else []) if str(x.get("url") or "").lower().endswith(suffixes)]
        scans_raw.sort(key=lambda x: float(x.get("mjd", 0.0)))
        if len(scans_raw) != 6:
            continue
        urls = [normalize_url(x["url"]) for x in scans_raw]
        if len(set(urls)) != 6:
            continue
        tgts = [strip_s_suffix(str(x.get("target") or "")) for x in scans_raw]
        if not (tgts[0] in aliases and tgts[2] in aliases and tgts[4] in aliases):
            continue
        if any(tgts[i] in aliases for i in (1, 3, 5)):
            continue
        mjds = [float(x["mjd"]) for x in scans_raw]
        if (mjds[-1] - mjds[0]) > 0.15:
            continue

        sizes = []
        ok_all = True
        for u in urls:
            ok_h, sz = head_check(u)
            if not ok_h:
                ok_all = False
                break
            sizes.append(sz)
        if not ok_all:
            continue

        hdr = read_h5_header(urls[0])
        if hdr is None:
            continue

        tel = str(scans_raw[0].get("telescope") or "").strip()
        f_lo, f_hi = hdr["f_lo_mhz"], hdr["f_hi_mhz"]
        fch1, foff, n_chans = hdr["fch1_mhz"], hdr["foff_mhz"], int(hdr["shape"][-1])

        sl = None
        if tel.lower() == "parkes" or any(u.endswith("_fine.h5") for u in urls):
            if "PARKES_S" in allow_bands and f_lo <= 2839.0 and f_hi >= 3266.0:
                sa_nm, sa_tgt, sb_nm, sb_tgt, sefd = BAND_SPECS["PARKES_S"]
                ba = chunk_bounds(sa_tgt, fch1, foff, n_chans)
                bb = chunk_bounds(sb_tgt, fch1, foff, n_chans)
                if ba and bb:
                    sl = {
                        "band_family": "PARKES_S", "sefd_jy": sefd,
                        "slab_a_name": sa_nm, "slab_a_target_mhz": sa_tgt, "slab_a_c0": ba[0], "slab_a_c1": ba[1], "slab_a_f_lo_mhz": ba[2], "slab_a_f_hi_mhz": ba[3],
                        "slab_b_name": sb_nm, "slab_b_target_mhz": sb_tgt, "slab_b_c0": bb[0], "slab_b_c1": bb[1], "slab_b_f_lo_mhz": bb[2], "slab_b_f_hi_mhz": bb[3],
                    }
            tel_out = "Parkes"
            roles = ["S1", "R1", "S2", "R2", "S3", "R3"]
        else:
            sl = classify_spliced_band(hdr, allow_bands=tuple(b for b in allow_bands if b != "PARKES_S"))
            tel_out = "GBT"
            roles = ["A1", "B1", "A2", "C1", "A3", "D1"]

        if sl is None:
            continue

        return {
            "source_layout": f"OPENDATA_API_{tel_out.upper()}",
            "cadence_id": f"API_{cid}",
            "session_id": f"opendata_{cid}",
            "session_holding_url": f"{OPENDATA_API}/get-cadence/{cid}",
            "telescope": tel_out,
            "center_freq_mhz": round(0.5 * (f_lo + f_hi), 3),
            "scan0_hdf5_header": {k: hdr[k] for k in ("shape", "chunks", "fch1_mhz", "foff_mhz", "tsamp_s")},
            "hdr_ra_deg": parse_float(scans_raw[0].get("ra"), 0.0) or hdr.get("ra_deg_hdr"),
            "hdr_dec_deg": parse_float(scans_raw[0].get("decl"), 0.0) or hdr.get("dec_deg_hdr"),
            "slab_info": sl,
            "scans": [
                {
                    "role": roles[idx],
                    "on_off": "ON" if idx in (0, 2, 4) else "OFF",
                    "api_target": str(x.get("target") or ""),
                    "mjd": round(float(x["mjd"]), 6),
                    "remote_bytes": sizes[idx],
                    "slab_a_bytes": sizes[idx],
                    "slab_b_bytes": sizes[idx],
                    "url": urls[idx],
                    "slab_a_url": urls[idx],
                    "slab_b_url": urls[idx],
                    "filename": urls[idx].split("/")[-1],
                    "seq": idx,
                }
                for idx, x in enumerate(scans_raw)
            ],
        }
    return None


def query_gaia_dist_by_coord(ra: float, dec: float) -> tuple[float | None, str, str]:
    adql = (
        "SELECT TOP 1 source_id, parallax FROM gaiadr3.gaia_source "
        f"WHERE 1=CONTAINS(POINT('ICRS',ra,dec), CIRCLE('ICRS',{ra:.6f},{dec:.6f},0.0025)) "
        "AND parallax > 0.1 ORDER BY phot_g_mean_mag ASC"
    )
    payload = urllib.parse.urlencode({"REQUEST": "doQuery", "LANG": "ADQL", "FORMAT": "csv", "QUERY": adql}).encode("utf-8")
    for url in ("https://gaia.ari.uni-heidelberg.de/tap/sync", "https://gea.esac.esa.int/tap-server/tap/sync"):
        try:
            req = urllib.request.Request(url, data=payload, headers={"User-Agent": USER_AGENT})
            with _DIRECT_OPENER.open(req, timeout=15) as r:
                txt = r.read().decode("utf-8", "replace")
            if txt.lstrip()[:5] == "<":
                continue
            for rr in csv.DictReader(io.StringIO(txt)):
                plx = parse_float(rr.get("parallax"), 0.0)
                if plx > 0.1:
                    return round(1000.0 / plx, 4), "GAIA_DR3_CONE", str(rr.get("source_id") or "")
        except Exception:
            time.sleep(0.3)
    return None, "", ""


def main() -> int:
    t0 = time.time()
    INP47.mkdir(parents=True, exist_ok=True)
    WS47.mkdir(parents=True, exist_ok=True)

    # 1. Exact 600-star prior exclusion
    prior_stars: set[str] = set()
    prior_norm: set[str] = set()
    prior_dr3: set[str] = set()
    prior_coords_map: dict[str, tuple[float, float]] = {}

    for mp in PRIOR_FINE_MANIFESTS:
        d = json.loads(mp.read_text(encoding="utf-8"))
        for c in d.get("cadences", []):
            nm = str(c.get("star") or c.get("target"))
            prior_stars.add(nm)
            prior_norm.add(norm_name(nm))
            prior_norm.add(strip_s_suffix(nm))
            if c.get("bl_query_target"):
                prior_norm.add(norm_name(c["bl_query_target"]))
            if c.get("dr3_source_id"):
                prior_dr3.add(str(c["dr3_source_id"]))
            ra_v = c.get("ra_deg") or c.get("ra_deg_cat")
            dec_v = c.get("dec_deg") or c.get("dec_deg_cat")
            if (ra_v is None or dec_v is None) and c.get("scans"):
                ra_v = c["scans"][0].get("ra_deg")
                dec_v = c["scans"][0].get("dec_deg")
            if ra_v is not None and dec_v is not None and nm not in prior_coords_map:
                prior_coords_map[nm] = (float(ra_v), float(dec_v))

    prior_coords = [(nm, rc[0], rc[1]) for nm, rc in sorted(prior_coords_map.items())]
    assert len(prior_stars) == 600, f"Expected 600 prior fine stars, got {len(prior_stars)}"
    assert len(prior_coords) == 600, f"Expected 600 prior fine coords, got {len(prior_coords)}"
    print(f"[N47 Stage0] Verified 600 prior fine-channel stars + 600 coordinates.", flush=True)

    # 2. Fetch NASA Exoplanet Archive pscomppars authority
    print("[N47 Stage0] Fetching NASA pscomppars confirmed exoplanet hosts...", flush=True)
    nasa_txt = fetch_text(NASA_EXO_TAP, timeout=35)
    nasa_by_tic: dict[str, dict] = {}
    nasa_by_host: dict[str, dict] = {}
    nasa_coords: list[tuple[float, float, dict]] = []
    for r in csv.DictReader(io.StringIO(nasa_txt)):
        hm = str(r.get("hostname") or "").strip()
        tic = str(r.get("tic_id") or "").strip()
        ra = parse_float(r.get("ra"), -999.0)
        dec = parse_float(r.get("dec"), -999.0)
        dist = parse_float(r.get("sy_dist"), 0.0)
        pnum = int(parse_float(r.get("sy_pnum"), 1.0))
        info = {"hostname": hm, "tic_id": tic, "ra": ra, "dec": dec, "dist_pc": dist, "n_exo": pnum}
        if tic:
            nasa_by_tic[norm_name(tic)] = info
        if hm:
            # Map planet name ("Kepler-723 b" -> "Kepler-723" & "Kepler-723b")
            nasa_by_host[norm_name(hm)] = info
        if ra >= -1.0 and dec >= -90.0:
            nasa_coords.append((ra, dec, info))
    print(f"[N47 Stage0] NASA pscomppars loaded: {len(nasa_coords)} rows, {len(nasa_by_tic)} TIC keys.", flush=True)

    # 3. Load N31 DR4 ranked & DR3 fallback
    dr4_by_norm: dict[str, dict] = {}
    dr4_rows: list[dict] = []
    with RANKED_CSV.open("r", encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            dr4_rows.append(r)
            dr4_by_norm[norm_name(r["star"])] = r
            if r.get("bl_query_target"):
                dr4_by_norm[norm_name(r["bl_query_target"])] = r
            if r.get("common_name"):
                dr4_by_norm[norm_name(r["common_name"])] = r

    dr3_dist: dict[str, float] = {}
    if DR3_FALLBACK_CSV.exists():
        with DR3_FALLBACK_CSV.open("r", encoding="utf-8", newline="") as f:
            for r in csv.DictReader(f):
                if r.get("dist_pc"):
                    dr3_dist[norm_name(r["star"])] = round(float(r["dist_pc"]), 4)

    # 4. Parse bldata.berkeley.edu/pipeline/ target-to-session index
    print("[N47 Stage0] Fetching bldata.berkeley.edu/pipeline/ directory index...", flush=True)
    phtml = fetch_text(BLDATA_PIPELINE_URL, timeout=25)
    sess_rows = re.findall(r'<tr><td><a href="([^"]+)">[^<]+</a></td><td>\s*([^<]*)\s*</td></tr>', phtml)
    tgt_to_sessions: dict[str, list[str]] = {}
    all_sessions_desc: list[str] = []
    for sess, tgts in sess_rows:
        all_sessions_desc.append(sess)
        for t in tgts.split():
            tu = norm_name(t)
            if tu and not tu.endswith("OFF"):
                lst = tgt_to_sessions.setdefault(tu, [])
                if sess not in lst:
                    lst.append(sess)
    # Sort sessions descending (AGBT25 -> AGBT18B -> earlier) so modern C/X sessions appear first!
    for tu in tgt_to_sessions:
        tgt_to_sessions[tu].sort(reverse=True)
    print(f"[N47 Stage0] Indexed {len(all_sessions_desc)} sessions, {len(tgt_to_sessions)} unique target keys.", flush=True)

    accepted: list[dict] = []
    accepted_names: set[str] = set()
    accepted_norms: set[str] = set()
    accepted_coords: list[tuple[str, float, float]] = []
    skipped_log: list[dict] = [{"star": "LHS1140", "reason": "LEGACY_FILTERBANK_NOT_H5"}]

    def is_independent(nm: str, ra: float, dec: float, dr3_id: str = "") -> tuple[bool, float, float, str]:
        if nm in accepted_names or norm_name(nm) in accepted_norms or norm_name(nm) in prior_norm or strip_s_suffix(nm) in prior_norm:
            return False, 0.0, 0.0, "ALREADY_OBSERVED"
        if dr3_id and dr3_id in prior_dr3:
            return False, 0.0, 0.0, "DR3_ALREADY_OBSERVED"
        min_p = min(ang_sep_arcsec(ra, dec, pr, pd) for _, pr, pd in prior_coords)
        if min_p < BEAM_EXCLUSION_ARCSEC:
            return False, min_p, 0.0, "BEAM_PRIOR_600_LT_300"
        min_i = min((ang_sep_arcsec(ra, dec, ar, ad) for _, ar, ad in accepted_coords), default=999999.0)
        if min_i < BEAM_EXCLUSION_ARCSEC:
            return False, min_p, min_i, "BEAM_INTERNAL_LT_300"
        return True, min_p, min_i, "OK"

    def record_star(
        star: str,
        common_name: str,
        cohort: str,
        ra: float,
        dec: float,
        dist_pc: float,
        dist_src: str,
        sp_type: str,
        is_exo: bool,
        n_exo: int,
        cad: dict,
        min_p: float,
        min_i: float,
        dr3_sid: str = "",
        dr4_sid: str = "",
        ruwe: float = 1.0,
        nss_any: bool = False,
        gaia_exo: bool = False,
    ) -> None:
        sl = cad["slab_info"]
        bf = sl["band_family"]
        sc_rows = []
        for s in cad["scans"]:
            s_out = dict(s)
            s_out["ra_deg"] = round(ra, 6)
            s_out["dec_deg"] = round(dec, 6)
            sc_rows.append(s_out)
        entry = {
            "star": star,
            "bl_query_target": star,
            "common_name": common_name,
            "dr3_source_id": dr3_sid,
            "dr4_source_id": dr4_sid,
            "sp_type": sp_type,
            "telescope": cad["telescope"],
            "band": bf,
            "band_family": bf,
            "hemisphere": "South" if cad["telescope"] == "Parkes" else "North",
            "sefd_jy": float(sl["sefd_jy"]),
            "source_layout": cad["source_layout"],
            "priority_cohort": cohort,
            "priority_tier": cohort,
            "dist_pc": round(float(dist_pc), 4),
            "dist_source": dist_src,
            "ra_deg": round(float(ra), 6),
            "dec_deg": round(float(dec), 6),
            "ruwe": round(float(ruwe), 3),
            "pre_dr4_exoplanet_host": bool(is_exo and not gaia_exo),
            "gaia_exoplanet_cand": bool(gaia_exo),
            "is_exoplanet_host": bool(is_exo),
            "new_exo_vs_nasa": bool(gaia_exo),
            "nss_any": bool(nss_any),
            "new_vs_dr3_nss": False,
            "etz_now": False,
            "etz_any_5kyr": False,
            "n_exoplanets": int(max(1, n_exo) if is_exo else 0),
            "is_ultra_nearby": bool(cohort == "COHORT_A_ULTRA_NEARBY"),
            "min_sep_prior600_arcsec": round(min_p, 2),
            "cadence_id": cad["cadence_id"],
            "session_id": cad["session_id"],
            "session_holding_url": cad["session_holding_url"],
            "center_freq_mhz": cad["center_freq_mhz"],
            "scan0_hdf5_header": cad["scan0_hdf5_header"],
            "slab_a_name": sl["slab_a_name"],
            "slab_a_target_mhz": sl["slab_a_target_mhz"],
            "slab_a_c0": sl["slab_a_c0"],
            "slab_a_c1": sl["slab_a_c1"],
            "slab_a_f_lo_mhz": sl["slab_a_f_lo_mhz"],
            "slab_a_f_hi_mhz": sl["slab_a_f_hi_mhz"],
            "slab_b_name": sl["slab_b_name"],
            "slab_b_target_mhz": sl["slab_b_target_mhz"],
            "slab_b_c0": sl["slab_b_c0"],
            "slab_b_c1": sl["slab_b_c1"],
            "slab_b_f_lo_mhz": sl["slab_b_f_lo_mhz"],
            "slab_b_f_hi_mhz": sl["slab_b_f_hi_mhz"],
            "scans": sc_rows,
        }
        accepted.append(entry)
        accepted_names.add(star)
        accepted_norms.add(norm_name(star))
        accepted_norms.add(strip_s_suffix(star))
        accepted_coords.append((star, float(ra), float(dec)))
        if dr3_sid:
            prior_dr3.add(dr3_sid)
        print(
            f"  [+{len(accepted):03d}/{TARGET_COUNT}] {star:14s} | {bf:8s} | {cohort:23s} | "
            f"d={dist_pc:7.2f}pc | exo={int(is_exo)} | {cad['source_layout'][:28]}",
            flush=True,
        )

    # =========================================================================
    # PASS 1: Cohort A - Ultra-Nearby Special Targets (1.30 - 6.4 pc)
    # =========================================================================
    print("\n=== PASS 1: Cohort A Ultra-Nearby Specials ===", flush=True)
    for sp in ULTRA_NEARBY_SPECS:
        ok_b, mp, mi, rsn = is_independent(sp["star"], sp["ra_deg"], sp["dec_deg"], sp["dr3_source_id"])
        if not ok_b:
            skipped_log.append({"star": sp["star"], "reason": rsn})
            continue
        cad = None
        if sp["star"].endswith("_S"):
            cad = verify_opendata_api_cadence([sp["star"], sp["star"].replace("_S", "")], allow_bands=("PARKES_S",))
        else:
            # LHS292 on GBT via bldata pipeline + API fallback
            s_list = tgt_to_sessions.get(norm_name(sp["star"]), [])
            for sess in s_list:
                cad = verify_pipeline_session_for_target({norm_name(sp["star"])}, sess, allow_bands=("GBT_S", "GBT_L", "GBT_C", "GBT_X"))
                if cad:
                    break
            if cad is None:
                cad = verify_opendata_api_cadence([sp["star"]], allow_bands=("GBT_S", "GBT_L", "GBT_C", "GBT_X"))
        if cad is None:
            skipped_log.append({"star": sp["star"], "reason": "NO_LIVE_6SCAN_CADENCE"})
            continue
        record_star(
            star=sp["star"], common_name=sp["common_name"], cohort="COHORT_A_ULTRA_NEARBY",
            ra=sp["ra_deg"], dec=sp["dec_deg"], dist_pc=sp["dist_pc"], dist_src=sp["dist_source"],
            sp_type=sp["sp_type"], is_exo=sp["is_exoplanet_host"], n_exo=sp["n_exoplanets"],
            cad=cad, min_p=mp, min_i=mi, dr3_sid=sp["dr3_source_id"], dr4_sid=sp["dr4_source_id"], ruwe=sp["ruwe"],
        )

    # =========================================================================
    # PASS 2: Cohort B - Untouched Exoplanet Hosts (target >= 42 total exo hosts)
    # =========================================================================
    def exo_count() -> int:
        return sum(1 for a in accepted if a["is_exoplanet_host"])

    print(f"\n=== PASS 2: Cohort B Exoplanet Hosts (current={exo_count()}, target>={TARGET_EXO_MIN}) ===", flush=True)

    # 2a. Remaining untouched bl_tess TIC hosts + pipeline TIC NASA exoplanet hosts
    bl_tess_tics: set[str] = set()
    for bd in ("c_band", "x_band", "s_band", "l_band"):
        for f in get_bl_tess_files(bd):
            if f["norm_target"].startswith("TIC") and "OFF" not in f["norm_target"]:
                bl_tess_tics.add(f["norm_target"])

    # Probe remaining bl_tess TICs + pipeline TICs in NASA pscomppars (prioritize bl_tess + nearest!)
    tic_cands = [
        t for t in (bl_tess_tics | {t for t in tgt_to_sessions if t.startswith("TIC")})
        if t in nasa_by_tic and t not in prior_norm and t not in accepted_norms
    ]
    tic_cands.sort(
        key=lambda t: (
            0 if t in bl_tess_tics else 1,
            nasa_by_tic[t]["dist_pc"] if nasa_by_tic[t]["dist_pc"] > 0 else 99999.0,
        )
    )
    print(f"  Pass 2a: {len(tic_cands)} untouched confirmed NASA pscomppars TIC candidates (probing top 180 in parallel batches)...", flush=True)
    # Pre-filter independent candidates deterministically first
    p2a_pool = []
    for tic in tic_cands[:180]:
        ninfo = nasa_by_tic[tic]
        ra, dec, dist_pc = ninfo["ra"], ninfo["dec"], ninfo["dist_pc"]
        if ra < -1.0 or dec < -90.0:
            continue
        p2a_pool.append((tic, ninfo, ra, dec, dist_pc))

    def _probe_tic_2a(item):
        tic, ninfo, ra, dec, dist_pc = item
        cad = verify_bl_tess_tic(tic, band_dirs=("c_band", "x_band", "s_band", "l_band")) if tic in bl_tess_tics else None
        if cad is None:
            # Prefer GBT_C first across sessions if GBT_C < TARGET_GBT_C_MIN
            for sess in tgt_to_sessions.get(tic, []):
                cad = verify_pipeline_session_for_target({tic}, sess, allow_bands=("GBT_C",))
                if cad:
                    break
        if cad is None:
            for sess in tgt_to_sessions.get(tic, []):
                cad = verify_pipeline_session_for_target({tic}, sess, allow_bands=("GBT_X", "GBT_S", "GBT_L"))
                if cad:
                    break
        if cad is None:
            return None
        dr3_sid = ""
        dist_src = "NASA_PSCOMPPARS"
        if dist_pc <= 0.0:
            gd, gsrc, gsid = query_gaia_dist_by_coord(ra, dec)
            if not gd:
                return None
            dist_pc, dist_src, dr3_sid = gd, gsrc, gsid
        return (tic, ninfo, ra, dec, dist_pc, dist_src, dr3_sid, cad)

    batch_sz = 12
    for b0 in range(0, len(p2a_pool), batch_sz):
        if len(accepted) >= TARGET_COUNT or exo_count() >= 32:
            break
        batch = p2a_pool[b0 : b0 + batch_sz]
        with ThreadPoolExecutor(max_workers=6) as ex:
            results = list(ex.map(_probe_tic_2a, batch))
        for res in results:
            if res is None or len(accepted) >= TARGET_COUNT or exo_count() >= 32:
                continue
            tic, ninfo, ra, dec, dist_pc, dist_src, dr3_sid, cad = res
            ok_b, mp, mi, rsn = is_independent(tic, ra, dec)
            if not ok_b:
                skipped_log.append({"star": tic, "reason": rsn})
                continue
            record_star(
                star=tic, common_name=ninfo["hostname"] or tic, cohort="COHORT_B_EXOPLANET_HOST",
                ra=ra, dec=dec, dist_pc=dist_pc, dist_src=dist_src, sp_type="TESS Host",
                is_exo=True, n_exo=ninfo["n_exo"], cad=cad, min_p=mp, min_i=mi, dr3_sid=dr3_sid,
            )

    # 2b. Untouched DR4+NASA HIP exoplanet hosts (prioritize >= AGBT18B C/X sessions first, then S/L/Parkes!)
    hip_exo_rows = [
        r for r in dr4_rows
        if (is_true(r["pre_dr4_exoplanet_host"]) or is_true(r["gaia_exoplanet_cand"]) or is_true(r["has_vari_transit"]))
    ]
    # Sort so targets with >= AGBT18B pipeline sessions come first, then closest dist
    def _hip_sort_key(r: dict):
        s_list = tgt_to_sessions.get(norm_name(r["star"]), [])
        has_late = any(s[:7] >= "AGBT18B" for s in s_list)
        return (0 if has_late else 1, parse_float(r["dist_pc"], 9999.0))

    hip_exo_rows.sort(key=_hip_sort_key)
    print(f"  Pass 2b: Scanning {len(hip_exo_rows)} DR4+NASA HIP exoplanet hosts...", flush=True)
    for r in hip_exo_rows:
        if len(accepted) >= TARGET_COUNT or exo_count() >= max(TARGET_EXO_MIN + 8, 50):
            break
        star = r["star"].strip()
        ra, dec = float(r["ra_deg"]), float(r["dec_deg"])
        dr3_sid = str(r.get("dr3_source_id") or "")
        dr4_sid = str(r.get("target_source_id") or "")
        ok_b, mp, mi, rsn = is_independent(star, ra, dec, dr3_sid)
        if not ok_b:
            continue
        aliases = {norm_name(star)}
        if r.get("bl_query_target"):
            aliases.add(norm_name(r["bl_query_target"]))
        cad = None
        # Check >= AGBT18B C/X sessions first, then any GBT session (C/X/S/L)
        s_list = tgt_to_sessions.get(norm_name(star), [])
        for sess in s_list:
            bands_try = ("GBT_C", "GBT_X", "GBT_S", "GBT_L") if sess[:7] >= "AGBT18B" else ("GBT_C", "GBT_X", "GBT_S", "GBT_L")
            cad = verify_pipeline_session_for_target(aliases, sess, allow_bands=bands_try)
            if cad:
                break
        if cad is None and is_true(r.get("has_parkes_s_name")):
            cad = verify_opendata_api_cadence([r.get("bl_query_target") or star, star + "_S", star], allow_bands=("PARKES_S",))
        if cad is None:
            continue
        dist_pc = parse_float(r.get("dist_pc"), 0.0)
        dist_src = "DR4"
        if dist_pc <= 0.0:
            if norm_name(star) in dr3_dist:
                dist_pc, dist_src = dr3_dist[norm_name(star)], "DR3_FALLBACK"
            else:
                gd, gsrc, _ = query_gaia_dist_by_coord(ra, dec)
                if not gd:
                    continue
                dist_pc, dist_src = gd, gsrc
        n_exo = int(parse_float(r.get("pre_dr4_n_exoplanets"), 1.0))
        record_star(
            star=star, common_name=r.get("common_name") or star, cohort="COHORT_B_EXOPLANET_HOST",
            ra=ra, dec=dec, dist_pc=dist_pc, dist_src=dist_src,
            sp_type=f"RUWE={parse_float(r.get('ruwe'), 1.0):.2f}",
            is_exo=True, n_exo=n_exo, cad=cad, min_p=mp, min_i=mi,
            dr3_sid=dr3_sid, dr4_sid=dr4_sid, ruwe=parse_float(r.get("ruwe"), 1.0),
            nss_any=is_true(r.get("nss_any")), gaia_exo=is_true(r.get("gaia_exoplanet_cand")),
        )

    # 2c. If needed, add untouched KEPLER* or GJ* confirmed exoplanet hosts from NASA + opendata API/pipeline
    if exo_count() < TARGET_EXO_MIN:
        print(f"  Pass 2c: Checking GJ*/KEPLER* NASA exoplanet hosts (current exo={exo_count()})...", flush=True)
        extra_keys = sorted(
            t for t in tgt_to_sessions
            if (t.startswith(("KEPLER", "GJ")) and t not in prior_norm and t not in accepted_norms)
        )
        # Map GJ*/KEPLER* via NASA coords or hostname
        for t in extra_keys:
            if len(accepted) >= TARGET_COUNT or exo_count() >= max(TARGET_EXO_MIN + 4, 46):
                break
            t_base = re.sub(r"([0-9]+)[BCDEF]$", r"\1", t)
            info = nasa_by_host.get(t) or nasa_by_host.get(t_base)
            if info is None:
                continue
            ra, dec, dist_pc = info["ra"], info["dec"], info["dist_pc"]
            if dist_pc <= 0.0:
                continue
            ok_b, mp, mi, rsn = is_independent(t, ra, dec)
            if not ok_b:
                continue
            cad = None
            for sess in tgt_to_sessions.get(t, []):
                cad = verify_pipeline_session_for_target({t, t_base}, sess, allow_bands=("GBT_C", "GBT_X", "GBT_S", "GBT_L"))
                if cad:
                    break
            if cad is None:
                continue
            record_star(
                star=t, common_name=info["hostname"] or t, cohort="COHORT_B_EXOPLANET_HOST",
                ra=ra, dec=dec, dist_pc=dist_pc, dist_src="NASA_PSCOMPPARS", sp_type="ExoHost",
                is_exo=True, n_exo=info["n_exo"], cad=cad, min_p=mp, min_i=mi,
            )

    # =========================================================================
    # PASS 3: Cohort C - High-Frequency GBT C-Band & X-Band Fill to 100 Stars
    # =========================================================================
    def band_cnt(b: str) -> int:
        return sum(1 for a in accepted if a["band_family"] == b)

    print(
        f"\n=== PASS 3: Cohort C GBT_C & GBT_X Fill (accepted={len(accepted)}, "
        f"GBT_C={band_cnt('GBT_C')}, GBT_X={band_cnt('GBT_X')}) ===",
        flush=True,
    )

    # Build candidate pool from DR4 ranked HIP targets that appear in >= AGBT18B sessions!
    # Plus all untouched TIC targets in >= AGBT18B sessions as secondary C/X reserve.
    cx_hip_cands = []
    for r in dr4_rows:
        sn = norm_name(r["star"])
        if sn in prior_norm or sn in accepted_norms:
            continue
        s_list = [s for s in tgt_to_sessions.get(sn, []) if s[:7] >= "AGBT18B" or any(x in s for x in ("18A", "17B"))]
        if s_list:
            cx_hip_cands.append((r, s_list))

    print(f"  Pass 3a: Probing {len(cx_hip_cands)} untouched Gaia DR4 HIP stars in >=AGBT17B/18B+ sessions for GBT_C/GBT_X (parallel)...", flush=True)

    def _probe_hip_cx(item):
        r, s_list, allow_b = item
        star = r["star"].strip()
        ra, dec = float(r["ra_deg"]), float(r["dec_deg"])
        dr3_sid = str(r.get("dr3_source_id") or "")
        dr4_sid = str(r.get("target_source_id") or "")
        aliases = {norm_name(star)}
        if r.get("bl_query_target"):
            aliases.add(norm_name(r["bl_query_target"]))
        cad = None
        for sess in s_list:
            cad = verify_pipeline_session_for_target(aliases, sess, allow_bands=allow_b)
            if cad:
                break
        if cad is None:
            return None
        dist_pc = parse_float(r.get("dist_pc"), 0.0)
        dist_src = "DR4"
        if dist_pc <= 0.0:
            if norm_name(star) in dr3_dist:
                dist_pc, dist_src = dr3_dist[norm_name(star)], "DR3_FALLBACK"
            else:
                gd, gsrc, _ = query_gaia_dist_by_coord(ra, dec)
                if not gd:
                    return None
                dist_pc, dist_src = gd, gsrc
        return (r, star, ra, dec, dr3_sid, dr4_sid, dist_pc, dist_src, cad)

    p3_idx = 0
    while p3_idx < len(cx_hip_cands) and len(accepted) < TARGET_COUNT:
        need_c = band_cnt("GBT_C") < TARGET_GBT_C_MIN
        need_x = band_cnt("GBT_X") < TARGET_GBT_X_MIN
        if need_c and not need_x:
            allow = ("GBT_C",)
        elif need_x and not need_c:
            allow = ("GBT_X",)
        elif band_cnt("GBT_C") <= band_cnt("GBT_X"):
            allow = ("GBT_C", "GBT_X")
        else:
            allow = ("GBT_X", "GBT_C")

        batch_items = []
        while p3_idx < len(cx_hip_cands) and len(batch_items) < 12:
            r, s_list = cx_hip_cands[p3_idx]
            p3_idx += 1
            star = r["star"].strip()
            ra, dec = float(r["ra_deg"]), float(r["dec_deg"])
            dr3_sid = str(r.get("dr3_source_id") or "")
            ok_b, mp, mi, _ = is_independent(star, ra, dec, dr3_sid)
            if ok_b:
                batch_items.append((r, s_list, allow))
        if not batch_items:
            continue
        with ThreadPoolExecutor(max_workers=6) as ex:
            results = list(ex.map(_probe_hip_cx, batch_items))
        for res in results:
            if res is None or len(accepted) >= TARGET_COUNT:
                continue
            r, star, ra, dec, dr3_sid, dr4_sid, dist_pc, dist_src, cad = res
            ok_b, mp, mi, _ = is_independent(star, ra, dec, dr3_sid)
            if not ok_b:
                continue
            is_exo = is_true(r.get("pre_dr4_exoplanet_host")) or is_true(r.get("gaia_exoplanet_cand")) or is_true(r.get("has_vari_transit"))
            n_exo = int(parse_float(r.get("pre_dr4_n_exoplanets"), 1.0 if is_exo else 0.0))
            record_star(
                star=star, common_name=r.get("common_name") or star,
                cohort="COHORT_C_CXBAND_EXPANSION" if not is_exo else "COHORT_B_EXOPLANET_HOST",
                ra=ra, dec=dec, dist_pc=dist_pc, dist_src=dist_src,
                sp_type=f"DR4_RUWE_{parse_float(r.get('ruwe'), 1.0):.2f}",
                is_exo=is_exo, n_exo=n_exo, cad=cad, min_p=mp, min_i=mi,
                dr3_sid=dr3_sid, dr4_sid=dr4_sid, ruwe=parse_float(r.get("ruwe"), 1.0),
                nss_any=is_true(r.get("nss_any")), gaia_exo=is_true(r.get("gaia_exoplanet_cand")),
            )

    # 3b. If still < 100 stars, probe Gaia-resolved TIC targets from bl_tess or >=AGBT19B C/X sessions
    if len(accepted) < TARGET_COUNT:
        print(f"  Pass 3b: Filling remaining {TARGET_COUNT - len(accepted)} slots from >=AGBT19B TIC/HIP C/X targets...", flush=True)
        extra_tics = sorted(
            t for t in tgt_to_sessions
            if t.startswith("TIC") and t not in prior_norm and t not in accepted_norms
        )
        for tic in extra_tics:
            if len(accepted) >= TARGET_COUNT:
                break
            need_c = band_cnt("GBT_C") < TARGET_GBT_C_MIN
            need_x = band_cnt("GBT_X") < TARGET_GBT_X_MIN
            allow = ("GBT_C", "GBT_X") if (need_c or band_cnt("GBT_C") <= band_cnt("GBT_X")) else ("GBT_X", "GBT_C")
            cad = None
            for sess in tgt_to_sessions[tic]:
                if sess[:7] < "AGBT19A":
                    continue
                cad = verify_pipeline_session_for_target({tic}, sess, allow_bands=allow)
                if cad:
                    break
            if cad is None:
                continue
            ra = cad.get("hdr_ra_deg")
            dec = cad.get("hdr_dec_deg")
            if ra is None or dec is None:
                continue
            ok_b, mp, mi, rsn = is_independent(tic, float(ra), float(dec))
            if not ok_b:
                continue
            dist_pc, dist_src, dr3_sid = query_gaia_dist_by_coord(float(ra), float(dec))
            if not dist_pc:
                continue
            is_exo = tic in nasa_by_tic
            n_exo = nasa_by_tic[tic]["n_exo"] if is_exo else 0
            record_star(
                star=tic, common_name=tic, cohort="COHORT_C_CXBAND_EXPANSION",
                ra=float(ra), dec=float(dec), dist_pc=dist_pc, dist_src=dist_src,
                sp_type="TIC (TESS/BL)", is_exo=is_exo, n_exo=n_exo,
                cad=cad, min_p=mp, min_i=mi, dr3_sid=dr3_sid,
            )

    if len(accepted) != TARGET_COUNT:
        raise RuntimeError(
            f"Stage 0 reached only {len(accepted)}/{TARGET_COUNT} stars! "
            f"(exo={exo_count()}, GBT_C={band_cnt('GBT_C')}, GBT_X={band_cnt('GBT_X')})"
        )

    # Final manifest verification & stats
    coords = [(a["ra_deg"], a["dec_deg"]) for a in accepted]
    min_int = min(
        ang_sep_arcsec(coords[i][0], coords[i][1], coords[j][0], coords[j][1])
        for i in range(len(coords))
        for j in range(i + 1, len(coords))
    )
    min_ext = min(
        ang_sep_arcsec(a["ra_deg"], a["dec_deg"], pr, pd)
        for a in accepted
        for _, pr, pd in prior_coords
    )
    assert min_int >= BEAM_EXCLUSION_ARCSEC, f"Internal sep {min_int} < 300"
    assert min_ext >= BEAM_EXCLUSION_ARCSEC, f"External sep {min_ext} < 300"

    band_counts: dict[str, int] = {}
    cohort_counts: dict[str, int] = {}
    tot_remote = 0
    for a in accepted:
        band_counts[a["band_family"]] = band_counts.get(a["band_family"], 0) + 1
        cohort_counts[a["priority_cohort"]] = cohort_counts.get(a["priority_cohort"], 0) + 1
        tot_remote += sum(int(s["remote_bytes"]) for s in a["scans"])

    manifest = {
        "campaign": "SPOR_N47_ULTRANEARBY_CXBAND_EXOPLANET_SUB1PCT_RADIO_SETI",
        "acquired_utc": datetime.now(timezone.utc).isoformat(),
        "elapsed_s": round(time.time() - t0, 2),
        "stars_count": len(accepted),
        "scans_count": sum(len(a["scans"]) for a in accepted),
        "blocks_total": 128 * len(accepted),
        "band_counts": band_counts,
        "cohort_counts": cohort_counts,
        "ultra_nearby_count": cohort_counts.get("COHORT_A_ULTRA_NEARBY", 0),
        "exoplanet_hosts_count": sum(1 for a in accepted if a["is_exoplanet_host"]),
        "gbt_c_count": band_counts.get("GBT_C", 0),
        "gbt_x_count": band_counts.get("GBT_X", 0),
        "min_beam_separation_arcsec": round(min_int, 2),
        "min_sep_from_prior_600_arcsec": round(min_ext, 2),
        "prior_fine_stars_excluded": 600,
        "remote_tib_raw": round(tot_remote / (1024.0 ** 4), 4),
        "remote_bytes_raw": tot_remote,
        "cadences": accepted,
    }

    man_path = INP47 / "n47_100star_ultranearby_cx_exo_manifest.json"
    man_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    log_out = {
        "created_utc": manifest["acquired_utc"],
        "elapsed_s": manifest["elapsed_s"],
        "stars_count": manifest["stars_count"],
        "scans_count": manifest["scans_count"],
        "blocks_total": manifest["blocks_total"],
        "band_counts": band_counts,
        "cohort_counts": cohort_counts,
        "exoplanet_hosts_count": manifest["exoplanet_hosts_count"],
        "ultra_nearby_count": manifest["ultra_nearby_count"],
        "min_beam_separation_arcsec": manifest["min_beam_separation_arcsec"],
        "min_sep_from_prior_600_arcsec": manifest["min_sep_from_prior_600_arcsec"],
        "remote_tib_raw": manifest["remote_tib_raw"],
        "skipped_count": len(skipped_log),
        "skipped": skipped_log[:80],
    }
    (INP47 / "stage0_n47_log.json").write_text(json.dumps(log_out, indent=2) + "\n", encoding="utf-8")
    print(
        f"\n[N47 Stage0 COMPLETE] 100 stars / 600 scans / 12,800 blocks | bands={band_counts} | "
        f"exo={manifest['exoplanet_hosts_count']} | ultra_nearby={manifest['ultra_nearby_count']} | "
        f"min_int={min_int:.1f}\" | min_ext={min_ext:.1f}\" | elapsed={manifest['elapsed_s']:.1f}s",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
