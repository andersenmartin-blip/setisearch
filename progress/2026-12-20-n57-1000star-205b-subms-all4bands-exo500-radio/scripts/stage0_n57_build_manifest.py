#!/usr/bin/env python3
"""
Spor N57 Stage 0: Build 170-Star (1,000-Star Cumulative, 205.35B Pixels) Live Sub-Millisecond
(dt = 349.525 us, BW = 375.0 MHz, 32,768 x 1,024) GBT L+S+C+X & Exoplanet Radio-SETI Manifest.

Selects 170 untouched, beam-independent (>= 300 arcsec pairwise and from all 830 prior
sub-ms stars across N23, N27, N29, N32, N33, N35, N37, N45, N48, N51, N55, N56) North GBT
L/S/C/X-band stars:
  - All 4 GBT bands pushed individually < 1.00% EFF (MIN_BANDS: L>=45, S>=65, C>=20, X>=15);
  - >= 76 (target 80) untouched Confirmed Exoplanet Hosts (424 -> 500+, < 0.40% EFF);
  - All-Sky Sub-ms 830 -> 1,000 stars (6,120 scans, 205.35B px, < 0.20% EFF symmetric with N54).

100% RAM-only HTTP/HTTPS Range verification (OrderedDict LRU-1024, block_sz=524288);
zero raw HDF5 files written to disk.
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
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor, as_completed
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

WS57 = ROOT / "analysis_workspace/work_n57_20261220_1000star_205b_subms_all4bands_exo500_radio"
INP57 = ROOT / "inputs_n57_20261220"
INP57.mkdir(parents=True, exist_ok=True)

N31_RANKED_CSV = ROOT / "analysis_workspace/work_n31_20261202_gaia_dr4_day0_bl_crossmatch/results/N31_LIVE_DR4_RANKED_TARGETS.csv"
N24_MASTER_CSV = ROOT / "analysis_workspace/work_n24_20261130_gaia_dr4_bl_radio_readiness/results/N24_BL_MASTER_GAIA_CATALOG.csv"

PRIOR_SUBMS_MANIFESTS = [
    ROOT / "inputs_n23_20261130/n23_subms_manifest.json",
    ROOT / "inputs_n27_20261130/n27_parkes_subms_manifest.json",
    ROOT / "inputs_n29_20261201/n29_gbt_subms_manifest.json",
    ROOT / "inputs_n32_20261203/n32_dr4_50star_subms_manifest.json",
    ROOT / "inputs_n33_20261203/n33_dr4_50star_subms_manifest.json",
    ROOT / "inputs_n35_20261203/n35_dr4_50star_subms_manifest.json",
    ROOT / "inputs_n37_20261204/n37_gbt_cxband_46cadence_subms_manifest.json",
    ROOT / "inputs_n45_20261211/n45_dr4_124star_subms_manifest.json",
    ROOT / "inputs_n48_20261212/n48_100star_500subms_exo_cx_manifest.json",
    ROOT / "inputs_n51_20261213/n51_110star_610subms_cx_exo_manifest.json",
    ROOT / "inputs_n55_20261219/n55_110star_720subms_cx_exo_manifest.json",
    ROOT / "inputs_n56_20261219/n56_110star_830subms_cx_exo_manifest.json",
]

DUAL_SOURCE_FINE_MANIFESTS = [
    ("N54", ROOT / "inputs_n54_20261214/n54_100star_1000lscx_exo_manifest.json"),
    ("N53", ROOT / "inputs_n53_20261213/n53_100star_900lscx_exo_manifest.json"),
    ("N50", ROOT / "inputs_n50_20261212/n50_100star_800lscx_exo_manifest.json"),
    ("N47", ROOT / "inputs_n47_20261211/n47_100star_ultranearby_cx_exo_manifest.json"),
    ("N42", ROOT / "inputs_n42_20261207/n42_dr4_100star_fine_manifest.json"),
    ("N39", ROOT / "inputs_n39_20261204/n39_dr4_69star_fine_manifest.json"),
    ("N36", ROOT / "inputs_n36_20261204/n36_gbt_cxband_46cadence_manifest.json"),
    ("N34", ROOT / "inputs_n34_20261203/n34_dr4_100star_fine_manifest.json"),
]

ALL_FINE_MANIFESTS_FOR_TAGGING = [
    ("N54", ROOT / "inputs_n54_20261214/n54_100star_1000lscx_exo_manifest.json"),
    ("N53", ROOT / "inputs_n53_20261213/n53_100star_900lscx_exo_manifest.json"),
    ("N50", ROOT / "inputs_n50_20261212/n50_100star_800lscx_exo_manifest.json"),
    ("N47", ROOT / "inputs_n47_20261211/n47_100star_ultranearby_cx_exo_manifest.json"),
    ("N42", ROOT / "inputs_n42_20261207/n42_dr4_100star_fine_manifest.json"),
    ("N39", ROOT / "inputs_n39_20261204/n39_dr4_69star_fine_manifest.json"),
    ("N36", ROOT / "inputs_n36_20261204/n36_gbt_cxband_46cadence_manifest.json"),
    ("N34", ROOT / "inputs_n34_20261203/n34_dr4_100star_fine_manifest.json"),
    ("N31", ROOT / "inputs_n31_20261202/n31_dr4_50star_fine_manifest.json"),
    ("N30", ROOT / "inputs_n30_20261201/n30_sband_manifest.json"),
    ("N28", ROOT / "inputs_n28_20261201/n28_sband_manifest.json"),
    ("N25", ROOT / "inputs_n25_20261130/n25_sband_manifest.json"),
    ("N22", ROOT / "inputs_n22_20261129/n22_cadence_manifest.json"),
    ("N13", ROOT / "inputs_n13_20261128/n13_waterhole_manifest.json"),
    ("N11A", ROOT / "inputs_n11a_20261128/n11a_waterhole_manifest.json"),
]

BLDATA_PIPELINE_URL = "https://bldata.berkeley.edu/pipeline/"
NASA_EXO_TAP = (
    "https://exoplanetarchive.ipac.caltech.edu/TAP/sync?"
    "query=select+hostname,tic_id,ra,dec,sy_dist,sy_pnum+from+pscomppars&format=csv"
)

TARGET_STARS = 170
MIN_EXOPLANET_HOSTS = 76
TARGET_EXOPLANET_HOSTS = 80
MIN_BANDS = {
    "GBT_L": 45,
    "GBT_S": 65,
    "GBT_C": 20,
    "GBT_X": 15,
}
ALL_BANDS = ("GBT_L", "GBT_S", "GBT_C", "GBT_X")
BEAM_EXCLUSION_ARCSEC = 300.0
SLICE_T = 32768
SLICE_C = 1024
USER_AGENT = "SETIsearch-N57-Stage0/1.0"

SUBMS_FILE_PAT = re.compile(r".*_(\d{5})_(\d{5})_(.+?)_(\d{4})(?:\.[^.]+)?\.0001\.h5$")

_DIRECT_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def norm_name(s: str) -> str:
    return re.sub(r"[^A-Z0-9.+]", "", str(s or "").upper())


def parse_bool(val: object) -> bool:
    return str(val or "").strip().lower() in ("true", "1", "yes", "t")


def parse_float(val: object, default: float = 0.0) -> float:
    try:
        s = str(val or "").strip()
        return float(s) if s else default
    except Exception:
        return default


def parse_int(val: object, default: int = 0) -> int:
    try:
        s = str(val or "").strip()
        return int(float(s)) if s else default
    except Exception:
        return default


def ang_sep_arcsec(ra1: float, dec1: float, ra2: float, dec2: float) -> float:
    r1, d1, r2, d2 = map(math.radians, (ra1, dec1, ra2, dec2))
    c = math.sin(d1) * math.sin(d2) + math.cos(d1) * math.cos(d2) * math.cos(r1 - r2)
    return math.degrees(math.acos(max(-1.0, min(1.0, c)))) * 3600.0


def normalize_bl_url(u: str) -> str:
    s = str(u or "").strip()
    if s.startswith("http://bldata.berkeley.edu"):
        return "https://" + s[len("http://"):]
    return s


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


class KeepAliveRangeFile(io.RawIOBase):
    """Streaming HTTP/HTTPS Range reader with OrderedDict LRU-1024 for remote HDF5 headers."""

    def __init__(self, url: str, timeout: int = 30, block_sz: int = 524288, max_cache: int = 1024) -> None:
        url = normalize_bl_url(url)
        p = urllib.parse.urlparse(url)
        self.scheme = p.scheme or "https"
        self.host = p.netloc
        self.path = p.path + ("?" + p.query if p.query else "")
        self.timeout = timeout
        self.conn = None
        for att in range(1, 4):
            try:
                self.conn = self._make_conn()
                self.conn.request("HEAD", self.path, headers={"User-Agent": USER_AGENT})
                r = self.conn.getresponse()
                r.read()
                if r.status != 200:
                    raise IOError(f"HEAD HTTP {r.status} on {url}")
                ar = str(r.getheader("Accept-Ranges") or "").lower()
                if "bytes" not in ar:
                    raise IOError(f"Missing Accept-Ranges:bytes on {url}")
                self.size = int(r.getheader("Content-Length") or 0)
                break
            except Exception:
                self._close_conn()
                if att == 3:
                    raise
                time.sleep(0.5 * att)
        self.pos = 0
        self._cache: OrderedDict[int, bytes] = OrderedDict()
        self.block_sz = block_sz
        self.max_cache = max_cache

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
        for att in range(1, 4):
            try:
                if self.conn is None:
                    self.conn = self._make_conn()
                self.conn.request(
                    "GET",
                    self.path,
                    headers={"Range": f"bytes={lo}-{hi}", "User-Agent": USER_AGENT},
                )
                r = self.conn.getresponse()
                buf = r.read()
                if r.status not in (200, 206):
                    raise IOError(f"HTTP {r.status}")
                return buf
            except Exception:
                self._close_conn()
                time.sleep(0.4 * att)
        raise IOError(f"Range read failed {lo}-{hi}")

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
            bi = self.pos // self.block_sz
            boff = self.pos % self.block_sz
            if bi in self._cache:
                self._cache.move_to_end(bi)
            else:
                lo = bi * self.block_sz
                hi = min(self.size - 1, lo + self.block_sz - 1)
                if len(self._cache) >= self.max_cache:
                    self._cache.popitem(last=False)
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


def head_check(url: str, min_bytes: int = 300_000_000) -> tuple[bool, int]:
    url = normalize_bl_url(url)
    p = urllib.parse.urlparse(url)
    path_q = p.path + ("?" + p.query if p.query else "")
    for att in range(1, 4):
        conn = None
        try:
            conn = (
                http.client.HTTPSConnection(p.netloc, timeout=20)
                if p.scheme == "https"
                else http.client.HTTPConnection(p.netloc, timeout=20)
            )
            conn.request("HEAD", path_q, headers={"User-Agent": USER_AGENT})
            r = conn.getresponse()
            r.read()
            ok = (r.status == 200) and ("bytes" in str(r.getheader("Accept-Ranges") or "").lower())
            clen = int(r.getheader("Content-Length") or 0)
            return ok and clen >= min_bytes, clen
        except Exception:
            time.sleep(0.4 * att)
        finally:
            if conn is not None:
                try:
                    conn.close()
                except Exception:
                    pass
    return False, 0


def read_h5_header(url: str, min_time: int = SLICE_T) -> dict | None:
    rf = None
    try:
        rf = KeepAliveRangeFile(url, timeout=25)
        with h5py.File(rf, "r") as hf:
            if "data" not in hf:
                return None
            ds = hf["data"]
            shape = tuple(int(v) for v in ds.shape)
            chunks = tuple(int(v) for v in (ds.chunks or (0, 0, 0)))
            if len(shape) != 3 or shape[0] < min_time or shape[2] < 512:
                return None
            if chunks == (0, 0, 0) or chunks[0] > 4096 or chunks[2] > 2048:
                return None
            at = dict(ds.attrs)
            tsamp = float(at.get("tsamp", 0.0))
            foff = float(at.get("foff", 0.0))
            fch1 = float(at.get("fch1", 0.0))
            if not (0.00030 <= tsamp <= 0.00040 and 0.35 <= abs(foff) <= 0.38):
                return None
            f_end = fch1 + (shape[2] - 1) * foff
            return {
                "shape": list(shape),
                "chunks": list(chunks),
                "fch1_mhz": fch1,
                "foff_mhz": foff,
                "tsamp_s": tsamp,
                "f_lo_mhz": round(min(fch1, f_end), 4),
                "f_hi_mhz": round(max(fch1, f_end), 4),
            }
    except Exception:
        return None
    finally:
        if rf is not None:
            try:
                rf.close()
            except Exception:
                pass


def classify_lscx_band_from_freq(f_mid_mhz: float) -> tuple[str, float] | None:
    if 1050.0 <= f_mid_mhz <= 1950.0:
        return "GBT_L", 10.0
    if 1950.0 < f_mid_mhz <= 3200.0:
        return "GBT_S", 10.0
    if 3800.0 <= f_mid_mhz <= 8350.0:
        return "GBT_C", 10.0
    if 8350.0 < f_mid_mhz <= 12200.0:
        return "GBT_X", 15.0
    return None


def pick_spliced_slice_1024(hdr: dict, band_family: str) -> tuple[int, int] | None:
    n_ch = int(hdr["shape"][2])
    if n_ch < SLICE_C:
        return None
    if band_family in ("GBT_L", "GBT_S") and n_ch >= 1536:
        return 512, 1536
    fch1, foff = float(hdr["fch1_mhz"]), float(hdr["foff_mhz"])
    f_lo_hdr = min(fch1, fch1 + (n_ch - 1) * foff)
    f_hi_hdr = max(fch1, fch1 + (n_ch - 1) * foff)
    pref_freqs = {
        "GBT_C": [6668.5192, 4462.0, 5800.0],
        "GBT_X": [10650.0, 8666.0, 9600.0],
    }.get(band_family, [])
    for ftgt in pref_freqs:
        if f_lo_hdr <= ftgt <= f_hi_hdr:
            idx = int(round((ftgt - fch1) / foff))
            c0 = max(0, min(n_ch - SLICE_C, idx - SLICE_C // 2))
            return c0, c0 + SLICE_C
    c0 = max(0, (n_ch - SLICE_C) // 2)
    return c0, c0 + SLICE_C


def load_prior_830_subms() -> tuple[set[str], list[tuple[str, float, float]]]:
    prior_names: set[str] = set()
    prior_coords: list[tuple[str, float, float]] = []
    seen_coord_keys: set[tuple[str, float, float]] = set()
    for p in PRIOR_SUBMS_MANIFESTS:
        d = json.loads(p.read_text(encoding="utf-8"))
        for it in (d.get("cadences") or d.get("targets") or d.get("stars") or []):
            st = norm_name(it.get("star") or it.get("target") or it.get("name"))
            cn = norm_name(it.get("common_name") or "")
            ra = it.get("ra_deg") if it.get("ra_deg") is not None else it.get("ra", it.get("gaia_ra"))
            dec = it.get("dec_deg") if it.get("dec_deg") is not None else it.get("dec", it.get("gaia_dec"))
            if st:
                prior_names.add(st)
            if cn:
                prior_names.add(cn)
            if ra is not None and dec is not None:
                ck = (st, round(float(ra), 5), round(float(dec), 5))
                if ck not in seen_coord_keys:
                    seen_coord_keys.add(ck)
                    prior_coords.append((st, float(ra), float(dec)))
    return prior_names, prior_coords


def load_fine_regime_index() -> tuple[set[str], dict[str, list[str]], list[tuple[str, float, float]]]:
    """Index fine-channel stars for fast Dual-Regime tagging and session preloading."""
    fine_sessions: set[str] = set()
    fine_tags: dict[str, list[str]] = {}
    fine_coords: list[tuple[str, float, float]] = []
    for tag, mp in ALL_FINE_MANIFESTS_FOR_TAGGING:
        if not mp.exists():
            continue
        d = json.loads(mp.read_text(encoding="utf-8"))
        for it in (d.get("cadences") or d.get("targets") or d.get("stars") or []):
            st = norm_name(it.get("star") or it.get("target") or it.get("name"))
            if st:
                fine_tags.setdefault(st, [])
                if tag not in fine_tags[st]:
                    fine_tags[st].append(tag)
            ra = it.get("ra_deg") if it.get("ra_deg") is not None else it.get("ra")
            dec = it.get("dec_deg") if it.get("dec_deg") is not None else it.get("dec")
            if ra is not None and dec is not None:
                fine_coords.append((tag, float(ra), float(dec)))
            sid = str(it.get("session_id") or "").strip()
            if sid.startswith("AGBT"):
                fine_sessions.add(sid)
            for sc in (it.get("scans") or []):
                u = str(sc.get("url") or "")
                if "/pipeline/AGBT" in u:
                    fine_sessions.add(u.split("/pipeline/")[1].split("/")[0])
    return fine_sessions, fine_tags, fine_coords


def load_metadata_catalogs() -> tuple[dict[str, dict], dict[str, dict], list[dict]]:
    nasa_by_key: dict[str, dict] = {}
    csv_txt = fetch_text(NASA_EXO_TAP, timeout=30)
    if csv_txt and "hostname" in csv_txt.splitlines()[0]:
        for row in csv.DictReader(csv_txt.splitlines()):
            hn = str(row.get("hostname") or "").strip()
            tic = norm_name(row.get("tic_id") or "")
            ra = parse_float(row.get("ra"), float("nan"))
            dec = parse_float(row.get("dec"), float("nan"))
            dist_pc = parse_float(row.get("sy_dist"), 0.0)
            pnum = max(1, parse_int(row.get("sy_pnum"), 1))
            if math.isnan(ra) or math.isnan(dec):
                continue
            rec = {"hostname": hn, "tic": tic, "ra_deg": ra, "dec_deg": dec, "dist_pc": dist_pc, "n_exo": pnum}
            for k in (norm_name(hn), tic):
                if k and len(k) >= 4:
                    nasa_by_key[k] = rec

    meta_by_key: dict[str, dict] = {}
    all_rows: list[dict] = []

    def _reg(key: str, rec: dict) -> None:
        if key and key not in meta_by_key:
            meta_by_key[key] = rec

    for p in (N31_RANKED_CSV, N24_MASTER_CSV):
        if not p.exists():
            continue
        with p.open("r", encoding="utf-8", newline="") as fh:
            for r in csv.DictReader(fh):
                st = str(r.get("star") or "").strip()
                sn = norm_name(st)
                ra = parse_float(r.get("ra_deg"), float("nan"))
                dec = parse_float(r.get("dec_deg"), float("nan"))
                if not sn or math.isnan(ra) or math.isnan(dec):
                    continue
                is_pre = parse_bool(r.get("pre_dr4_exoplanet_host"))
                is_dr4_exo = parse_bool(r.get("gaia_exoplanet_cand"))
                nasa = nasa_by_key.get(sn) or nasa_by_key.get(norm_name(r.get("common_name") or ""))
                is_exo = bool(is_pre or is_dr4_exo or nasa is not None)
                n_exo = max(
                    parse_int(r.get("pre_dr4_n_exoplanets"), 0),
                    nasa["n_exo"] if nasa else 0,
                    1 if is_exo else 0,
                )
                dist_pc = parse_float(r.get("dist_pc"), 0.0)
                if dist_pc <= 0 and nasa and nasa["dist_pc"] > 0:
                    dist_pc = nasa["dist_pc"]
                rec = {
                    "star": st,
                    "norm_star": sn,
                    "bl_query_target": str(r.get("bl_query_target") or st).strip(),
                    "common_name": str(r.get("common_name") or (nasa["hostname"] if nasa else st)).strip(),
                    "ra_deg": ra,
                    "dec_deg": dec,
                    "dist_pc": dist_pc if dist_pc > 0 else 99.0,
                    "dist_source": "GAIA_DR4" if parse_float(r.get("dist_pc"), 0.0) > 0 else "CATALOG",
                    "is_exoplanet_host": is_exo,
                    "gaia_exoplanet_cand": is_dr4_exo,
                    "n_exoplanets": n_exo,
                    "ruwe": parse_float(r.get("ruwe"), 1.0),
                }
                _reg(sn, rec)
                _reg(norm_name(rec["bl_query_target"]), rec)
                all_rows.append(rec)

    for key, nasa in nasa_by_key.items():
        if key not in meta_by_key:
            rec = {
                "star": key,
                "norm_star": key,
                "bl_query_target": key,
                "common_name": nasa["hostname"] or key,
                "ra_deg": nasa["ra_deg"],
                "dec_deg": nasa["dec_deg"],
                "dist_pc": nasa["dist_pc"] if nasa["dist_pc"] > 0 else 99.0,
                "dist_source": "NASA_PSCOMPPARS",
                "is_exoplanet_host": True,
                "gaia_exoplanet_cand": False,
                "n_exoplanets": nasa["n_exo"],
                "ruwe": 1.0,
            }
            _reg(key, rec)
            all_rows.append(rec)

    return nasa_by_key, meta_by_key, all_rows


PIPE_LOCK = threading.Lock()
SESS_DIRS_CACHE: dict[str, list[str]] = {}
DIR_FILES_CACHE: dict[tuple[str, str], list[dict]] = {}
DIR_HDR_CACHE: dict[tuple[str, str], dict | None] = {}


def parse_dir_0001_files(url_dir: str) -> list[dict]:
    html = fetch_text(url_dir, timeout=18)
    parsed: list[dict] = []
    if not html:
        return parsed
    seen_fn: set[str] = set()
    for href in re.findall(r'href="([^"]+\.0001\.h5)"', html):
        fn = href.split("/")[-1]
        if fn in seen_fn:
            continue
        decoded = urllib.parse.unquote(fn)
        m = SUBMS_FILE_PAT.match(decoded)
        if not m:
            continue
        seen_fn.add(fn)
        mjd_i, sec_i, tgt_s, seq_s = int(m.group(1)), int(m.group(2)), m.group(3), int(m.group(4))
        parsed.append({
            "filename": decoded,
            "url": url_dir + fn,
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
    files = parse_dir_0001_files(f"{BLDATA_PIPELINE_URL}{sess}/{sub}")
    with PIPE_LOCK:
        DIR_FILES_CACHE[key] = files
    return files


def get_dir_hdr(sess: str, sub: str) -> dict | None:
    key = (sess, sub)
    with PIPE_LOCK:
        if key in DIR_HDR_CACHE:
            return DIR_HDR_CACHE[key]
    files = get_dir_files(sess, sub)
    hdr = read_h5_header(files[0]["url"], min_time=SLICE_T) if files else None
    with PIPE_LOCK:
        DIR_HDR_CACHE[key] = hdr
    return hdr


def find_abacad_groups(files: list[dict], aliases: set[str]) -> list[list[dict]]:
    ordered = sorted(files, key=lambda x: (float(x["mjd"]), int(x.get("seq", 0))))
    out: list[list[dict]] = []
    i = 0
    while i <= len(ordered) - 6:
        grp = ordered[i : i + 6]
        norms = [norm_name(x["target"]) for x in grp]
        mjds = [float(x["mjd"]) for x in grp]
        if (
            norms[0] in aliases
            and norms[2] in aliases
            and norms[4] in aliases
            and all(norms[k] not in aliases for k in (1, 3, 5))
            and len(set(round(m, 8) for m in mjds)) == 6
            and (mjds[-1] - mjds[0]) <= 0.12
            and len({x["url"] for x in grp}) == 6
        ):
            out.append(grp)
            i += 6
        else:
            i += 1
    return out


def validate_single_slice_group(urls: list[str], grp_meta: list[dict], star_rec: dict, source_layout: str, cadence_id: str) -> dict | None:
    with ThreadPoolExecutor(max_workers=6) as ex:
        res = list(ex.map(lambda u: head_check(u, min_bytes=300_000_000), urls))
    if not all(ok for ok, _ in res):
        return None
    sizes = [sz for _, sz in res]
    with ThreadPoolExecutor(max_workers=6) as ex:
        hdrs = list(ex.map(lambda u: read_h5_header(u, min_time=SLICE_T), urls))
    if any(h is None or int(h["shape"][2]) < SLICE_C or int(h["shape"][0]) < SLICE_T for h in hdrs):
        return None
    hdr = hdrs[0]
    f_mid = 0.5 * (hdr["f_lo_mhz"] + hdr["f_hi_mhz"])
    bf = classify_lscx_band_from_freq(f_mid)
    if bf is None:
        return None
    band_family, sefd_jy = bf
    sl = pick_spliced_slice_1024(hdr, band_family)
    if sl is None:
        return None
    c0, c1 = sl
    fa = hdr["fch1_mhz"] + c0 * hdr["foff_mhz"]
    fb = hdr["fch1_mhz"] + (c1 - 1) * hdr["foff_mhz"]
    f_lo, f_hi = min(fa, fb), max(fa, fb)
    roles = ["A1", "B1", "A2", "C1", "A3", "D1"]
    return {
        "star": star_rec["star"],
        "common_name": star_rec["common_name"],
        "bl_query_target": star_rec["bl_query_target"],
        "ra_deg": round(float(star_rec["ra_deg"]), 6),
        "dec_deg": round(float(star_rec["dec_deg"]), 6),
        "dist_pc": round(float(star_rec["dist_pc"]), 4),
        "dist_source": star_rec["dist_source"],
        "is_exoplanet_host": bool(star_rec["is_exoplanet_host"]),
        "n_exoplanets": int(star_rec["n_exoplanets"]),
        "ruwe": round(float(star_rec["ruwe"]), 3),
        "telescope": "GBT",
        "band_family": band_family,
        "sefd_jy": sefd_jy,
        "source_layout": source_layout,
        "layout": "SINGLE_SLICE_1024",
        "cadence_id": cadence_id,
        "slice_t": SLICE_T,
        "slice_c0": c0,
        "slice_c1": c1,
        "f_lo_mhz": round(f_lo, 4),
        "f_hi_mhz": round(f_hi, 4),
        "center_freq_mhz": round(0.5 * (f_lo + f_hi), 4),
        "tsamp_s": hdr["tsamp_s"],
        "foff_mhz": hdr["foff_mhz"],
        "raw_pixels_per_scan": SLICE_T * SLICE_C,
        "remote_bytes_total": sum(sizes),
        "scans": [
            {
                "role": roles[idx],
                "on_off": "ON" if idx in (0, 2, 4) else "OFF",
                "target": grp_meta[idx]["target"],
                "mjd": round(float(grp_meta[idx]["mjd"]), 6),
                "url": normalize_bl_url(urls[idx]),
                "layout": "SINGLE_SLICE_1024",
                "slice_t": SLICE_T,
                "slice_c0": c0,
                "slice_c1": c1,
                "remote_bytes": sizes[idx],
            }
            for idx in range(6)
        ],
    }


def validate_pernode_session(
    sess: str,
    star_rec: dict,
    aliases: set[str],
    desired_band: str | None = None,
    allowed_bands: set[str] | None = None,
) -> dict | None:
    dirs = get_session_dirs(sess)
    if not dirs:
        return None
    # 1. Collated/holding first
    for sd in [d for d in dirs if d.startswith(("collate", "holding"))]:
        files = get_dir_files(sess, sd)
        for grp in find_abacad_groups(files, aliases):
            urls = [x["url"] for x in grp]
            res = validate_single_slice_group(urls, grp, star_rec, f"BLDATA_PIPELINE_{sd.rstrip('/').upper()}", f"{sess}_{grp[0]['seq']}")
            if res is not None:
                b_ok = (desired_band is None or res["band_family"] == desired_band)
                a_ok = (allowed_bands is None or res["band_family"] in allowed_bands)
                if b_ok and a_ok:
                    return res

    # 2. Per-node blc*_blp* contiguous 512+512 pairing
    node_dirs = sorted([d for d in dirs if re.match(r"blc\d+_blp\d+/$", d)])
    if len(node_dirs) < 2:
        return None

    def _blc_num(nd: str) -> int:
        m = re.search(r"blc(\d+)", nd)
        return int(m.group(1)) if m else 0

    banks = [
        [nd for nd in node_dirs if _blc_num(nd) < 40],
        [nd for nd in node_dirs if _blc_num(nd) >= 40],
    ]
    for bk in banks:
        if len(bk) < 2:
            continue
        probe_nodes = [bk[0]] + ([bk[len(bk) // 2]] if len(bk) > 2 else [])
        has_star = any(find_abacad_groups(get_dir_files(sess, pn), aliases) for pn in probe_nodes)
        if not has_star:
            continue
        for i in range(len(bk) - 1):
            nd_a, nd_b = bk[i], bk[i + 1]
            ha = get_dir_hdr(sess, nd_a)
            if ha is None or int(ha["shape"][2]) != 512:
                continue
            hb = get_dir_hdr(sess, nd_b)
            if hb is None or int(hb["shape"][2]) != 512:
                continue
            f_end_a = ha["fch1_mhz"] + 512 * ha["foff_mhz"]
            if not (abs(f_end_a - hb["fch1_mhz"]) < 0.5 and abs(ha["foff_mhz"] - hb["foff_mhz"]) < 1e-4):
                f_end_b = hb["fch1_mhz"] + 512 * hb["foff_mhz"]
                if abs(f_end_b - ha["fch1_mhz"]) < 0.5 and abs(ha["foff_mhz"] - hb["foff_mhz"]) < 1e-4:
                    nd_a, nd_b, ha, hb = nd_b, nd_a, hb, ha
                else:
                    continue
            fa_edge = ha["fch1_mhz"]
            fb_edge = hb["fch1_mhz"] + 511 * hb["foff_mhz"]
            f_lo, f_hi = min(fa_edge, fb_edge), max(fa_edge, fb_edge)
            bf = classify_lscx_band_from_freq(0.5 * (f_lo + f_hi))
            if bf is None:
                continue
            band_family, sefd_jy = bf
            if desired_band is not None and band_family != desired_band:
                continue
            if allowed_bands is not None and band_family not in allowed_bands:
                continue
            files_a = get_dir_files(sess, nd_a)
            files_b = get_dir_files(sess, nd_b)
            b_by_seq = {(x["mjd_i"], x["sec_i"], x["norm_target"]): x for x in files_b}
            for grp_a in find_abacad_groups(files_a, aliases):
                grp_b = []
                for xa in grp_a:
                    xb = b_by_seq.get((xa["mjd_i"], xa["sec_i"], xa["norm_target"]))
                    if xb is None:
                        grp_b = []
                        break
                    grp_b.append(xb)
                if len(grp_b) != 6:
                    continue
                urls_12 = [x["url"] for x in grp_a] + [x["url"] for x in grp_b]
                with ThreadPoolExecutor(max_workers=6) as ex:
                    hres = list(ex.map(lambda u: head_check(u, min_bytes=150_000_000), urls_12))
                if not all(ok for ok, _ in hres):
                    continue
                sz_a = [s for _, s in hres[:6]]
                sz_b = [s for _, s in hres[6:]]
                with ThreadPoolExecutor(max_workers=6) as ex:
                    hdrs_12 = list(ex.map(lambda u: read_h5_header(u, min_time=SLICE_T), urls_12))
                if any(h is None or int(h["shape"][0]) < SLICE_T for h in hdrs_12):
                    continue
                h0_a, h0_b = hdrs_12[0], hdrs_12[6]
                roles = ["A1", "B1", "A2", "C1", "A3", "D1"]
                return {
                    "star": star_rec["star"],
                    "common_name": star_rec["common_name"],
                    "bl_query_target": star_rec["bl_query_target"],
                    "ra_deg": round(float(star_rec["ra_deg"]), 6),
                    "dec_deg": round(float(star_rec["dec_deg"]), 6),
                    "dist_pc": round(float(star_rec["dist_pc"]), 4),
                    "dist_source": star_rec["dist_source"],
                    "is_exoplanet_host": bool(star_rec["is_exoplanet_host"]),
                    "n_exoplanets": int(star_rec["n_exoplanets"]),
                    "ruwe": round(float(star_rec["ruwe"]), 3),
                    "telescope": "GBT",
                    "band_family": band_family,
                    "sefd_jy": sefd_jy,
                    "source_layout": f"BLDATA_PIPELINE_PAIR_{nd_a.rstrip('/')}+{nd_b.rstrip('/')}",
                    "layout": "PER_NODE_PAIR_2X512",
                    "cadence_id": f"{sess}_{grp_a[0]['seq']}",
                    "slice_t": SLICE_T,
                    "slice_c0": 0,
                    "slice_c1": 512,
                    "f_lo_mhz": round(f_lo, 4),
                    "f_hi_mhz": round(f_hi, 4),
                    "center_freq_mhz": round(0.5 * (f_lo + f_hi), 4),
                    "tsamp_s": h0_a["tsamp_s"],
                    "foff_mhz": h0_a["foff_mhz"],
                    "raw_pixels_per_scan": SLICE_T * SLICE_C,
                    "remote_bytes_total": sum(sz_a) + sum(sz_b),
                    "scans": [
                        {
                            "role": roles[idx],
                            "on_off": "ON" if idx in (0, 2, 4) else "OFF",
                            "target": grp_a[idx]["target"],
                            "mjd": round(float(grp_a[idx]["mjd"]), 6),
                            "url": grp_a[idx]["url"],
                            "url_hi": grp_a[idx]["url"],
                            "url_lo": grp_b[idx]["url"],
                            "layout": "PER_NODE_PAIR_2X512",
                            "slice_t": SLICE_T,
                            "slice_c0": 0,
                            "slice_c1": 512,
                            "remote_bytes": sz_a[idx] + sz_b[idx],
                        }
                        for idx in range(6)
                    ],
                }
    return None


def main() -> int:
    t0 = time.time()
    prior_names, prior_coords = load_prior_830_subms()
    known_cx_sessions, fine_tags_by_star, _ = load_fine_regime_index()
    nasa_by_key, meta_by_key, _ = load_metadata_catalogs()
    print(
        f"[N57 Stage 0] Excluded {len(prior_coords)} prior sub-ms coords ({len(prior_names)} aliases); "
        f"loaded {len(known_cx_sessions)} known pipeline sessions, {len(nasa_by_key)} NASA exo keys, {len(meta_by_key)} metadata keys.",
        flush=True,
    )

    pipe_html = fetch_text(BLDATA_PIPELINE_URL, timeout=25)
    pipe_rows = re.findall(r'<a href="(AGBT[^"]+)">[^<]+</a></td><td>([^<]+)</td>', pipe_html)
    sess_by_tgt: dict[str, list[str]] = {}
    for sess, tgts_str in pipe_rows:
        s_clean = sess.rstrip("/")
        for tok in tgts_str.split():
            nt = norm_name(tok)
            if nt and not nt.endswith("_OFF") and nt not in ("OFF", "FF"):
                sess_by_tgt.setdefault(nt, []).append(s_clean)
    # Sort each target's sessions so KNOWN_CX_SESSIONS come first
    for nt, slist in sess_by_tgt.items():
        uniq = list(dict.fromkeys(slist))
        uniq.sort(key=lambda s: (0 if s in known_cx_sessions else 1, s))
        sess_by_tgt[nt] = uniq
    print(f"[N57 Stage 0] Parsed {len(pipe_rows)} pipeline sessions ({len(sess_by_tgt)} targets).", flush=True)

    accepted: list[dict] = []
    accepted_names: set[str] = set(prior_names)
    accepted_coords: list[tuple[str, float, float]] = list(prior_coords)
    log_skipped: list[dict] = []
    lock = threading.Lock()

    def try_add(res: dict | None, dual_src: str = "") -> bool:
        if res is None:
            return False
        with lock:
            if len(accepted) >= TARGET_STARS:
                return False
            sn = norm_name(res["star"])
            cn = norm_name(res["common_name"])
            if sn in accepted_names or (cn and cn in accepted_names):
                return False
            dmin = min(ang_sep_arcsec(res["ra_deg"], res["dec_deg"], pr, pd) for _, pr, pd in accepted_coords)
            if dmin < BEAM_EXCLUSION_ARCSEC:
                log_skipped.append({"star": res["star"], "reason": f"BEAM_LT_300_{dmin:.1f}"})
                return False
            srcs = list(dict.fromkeys(([dual_src] if dual_src else []) + fine_tags_by_star.get(sn, [])))
            res["is_dual_regime_fine_subms"] = len(srcs) > 0
            res["dual_regime_sources"] = srcs
            accepted.append(res)
            accepted_names.add(sn)
            if cn:
                accepted_names.add(cn)
            accepted_coords.append((res["star"], float(res["ra_deg"]), float(res["dec_deg"])))
            exo_n = sum(1 for a in accepted if a["is_exoplanet_host"])
            bc = {b: sum(1 for a in accepted if a["band_family"] == b) for b in ALL_BANDS}
            dr_n = sum(1 for a in accepted if a["is_dual_regime_fine_subms"])
            print(
                f"  [{len(accepted):03d}/{TARGET_STARS}] {res['star']:14s} ({res['band_family']:5s}, {res['layout']:18s}, "
                f"d={res['dist_pc']:6.2f}pc, exo={res['is_exoplanet_host']}, dual={srcs}) | "
                f"exo={exo_n} L={bc['GBT_L']} S={bc['GBT_S']} C={bc['GBT_C']} X={bc['GBT_X']} dual={dr_n}",
                flush=True,
            )
            return True

    deferred_lscx: list[tuple[dict, str]] = []

    def _current_allowed_bands() -> set[str] | None:
        with lock:
            slots_left = TARGET_STARS - len(accepted)
            if slots_left <= 0:
                return set()
            need = {b: max(0, MIN_BANDS[b] - sum(1 for a in accepted if a["band_family"] == b)) for b in ALL_BANDS}
            total_need = sum(need.values())
            if slots_left <= total_need:
                return {b for b, n in need.items() if n > 0}
            return None

    def _try_add_or_defer(res: dict | None, dual_src: str = "") -> None:
        if res is None:
            return
        bf = res["band_family"]
        if bf not in MIN_BANDS:
            return
        with lock:
            slots_left = TARGET_STARS - len(accepted)
            if slots_left <= 0:
                return
            counts = {b: sum(1 for a in accepted if a["band_family"] == b) for b in ALL_BANDS}
            need = {b: max(0, MIN_BANDS[b] - counts[b]) for b in ALL_BANDS}
            other_need = sum(need[k] for k in ALL_BANDS if k != bf)
            if slots_left <= other_need:
                deferred_lscx.append((res, dual_src))
                return
        try_add(res, dual_src)
        # Drain any deferred entry whose band now fits safely
        while deferred_lscx and len(accepted) < TARGET_STARS:
            picked_idx = None
            with lock:
                slots_left = TARGET_STARS - len(accepted)
                counts = {b: sum(1 for a in accepted if a["band_family"] == b) for b in ALL_BANDS}
                need = {b: max(0, MIN_BANDS[b] - counts[b]) for b in ALL_BANDS}
                for j, (d_res, _) in enumerate(deferred_lscx):
                    dbf = d_res["band_family"]
                    if slots_left > sum(need[k] for k in ALL_BANDS if k != dbf):
                        picked_idx = j
                        break
            if picked_idx is None:
                break
            d_res, d_src = deferred_lscx.pop(picked_idx)
            try_add(d_res, d_src)

    # Build local dual-regime candidate list from N54, N53, N50, N47, N42, N39, N36 & N34 untouched GBT L/S/C/X stars
    local_exo_cands: list[dict] = []
    local_nonexo_cands: list[dict] = []
    seen_local: set[str] = set()
    for src_tag, mp in DUAL_SOURCE_FINE_MANIFESTS:
        d = json.loads(mp.read_text(encoding="utf-8"))
        for it in d["cadences"]:
            bf = str(it.get("band_family") or it.get("band") or "")
            if bf not in MIN_BANDS:
                continue
            st = str(it.get("star") or "").strip()
            sn = norm_name(st)
            if not sn or sn in accepted_names or sn in seen_local:
                continue
            ra = float(it["ra_deg"])
            dec = float(it["dec_deg"])
            if any(ang_sep_arcsec(ra, dec, pr, pd) < BEAM_EXCLUSION_ARCSEC for _, pr, pd in accepted_coords):
                continue
            seen_local.add(sn)
            mrec = meta_by_key.get(sn)
            is_exo = bool(it.get("is_exoplanet_host") or int(it.get("n_exoplanets") or 0) > 0 or (mrec and mrec["is_exoplanet_host"]))
            n_exo = max(int(it.get("n_exoplanets") or 0), mrec["n_exoplanets"] if mrec else 0, 1 if is_exo else 0)
            rec = {
                "star": st,
                "norm_star": sn,
                "bl_query_target": str(it.get("bl_query_target") or st),
                "common_name": str(it.get("common_name") or (mrec["common_name"] if mrec else st)),
                "ra_deg": ra,
                "dec_deg": dec,
                "dist_pc": float(it.get("dist_pc") or (mrec["dist_pc"] if mrec else 99.0)),
                "dist_source": str(it.get("dist_source") or "FINE_MANIFEST"),
                "is_exoplanet_host": is_exo,
                "n_exoplanets": n_exo,
                "ruwe": float(it.get("ruwe") or (mrec["ruwe"] if mrec else 1.0)),
            }
            entry = {"src": src_tag, "rec": rec, "it": it}
            if is_exo:
                local_exo_cands.append(entry)
            else:
                local_nonexo_cands.append(entry)

    local_exo_cands.sort(key=lambda x: (float(x["rec"]["dist_pc"]), x["rec"]["star"]))
    local_nonexo_cands.sort(key=lambda x: (float(x["rec"]["dist_pc"]), x["rec"]["star"]))

    def _validate_local(entry: dict) -> tuple[dict | None, str]:
        src_tag, rec, it = entry["src"], entry["rec"], entry["it"]
        scans = it.get("scans") or []
        if len(scans) != 6:
            return None, src_tag
        aliases = {norm_name(rec["star"]), norm_name(rec["bl_query_target"]), norm_name(rec["common_name"])}
        desired_band = str(it.get("band_family") or it.get("band") or "") or None
        u0 = normalize_bl_url(scans[0].get("slab_a_url") or scans[0].get("url") or "")
        sess = str(it.get("session_id") or "").strip()
        if not sess and "/pipeline/" in u0:
            sess = u0.split("/pipeline/")[1].split("/")[0]
        allowed = _current_allowed_bands()
        if allowed is not None and not allowed:
            return None, src_tag
        # 1. Try direct .0000.h5 -> .0001.h5 sibling if collated/single-file >= 1024ch
        if "/blc" not in u0:
            urls = [normalize_bl_url((s.get("slab_a_url") or s.get("url") or "").replace(".0000.h5", ".0001.h5")) for s in scans]
            if len(urls) == 6 and all(".0001.h5" in u for u in urls):
                grp_meta = [{"target": s.get("api_target") or rec["star"], "mjd": s.get("mjd", 0.0)} for s in scans]
                res = validate_single_slice_group(urls, grp_meta, rec, str(it.get("source_layout") or f"{src_tag}_DIRECT_0001"), str(it.get("cadence_id") or f"{src_tag}_{rec['star']}"))
                if res is not None and (allowed is None or res["band_family"] in allowed):
                    return res, src_tag
        # 2. Validate via session holding/contiguous per-node 512+512 pair
        if sess:
            res = validate_pernode_session(sess, rec, aliases, desired_band=desired_band, allowed_bands=allowed)
            if res is None and desired_band is not None:
                res = validate_pernode_session(sess, rec, aliases, desired_band=None, allowed_bands=allowed)
            if res is not None:
                return res, src_tag
        # 3. Fallback across any other pipeline sessions mentioning this star
        for s_alt in sess_by_tgt.get(rec["norm_star"], [])[:3]:
            if s_alt == sess:
                continue
            res = validate_pernode_session(s_alt, rec, aliases, desired_band=None, allowed_bands=allowed)
            if res is not None:
                return res, src_tag
        return None, src_tag

    # Phase 1: Dual-Regime Exoplanet Hosts from N54..N34
    print(f"[N57 Stage 0] Phase 1: Validating {len(local_exo_cands)} Dual-Regime Exoplanet L/S/C/X candidates...", flush=True)
    with ThreadPoolExecutor(max_workers=10) as ex:
        for res, src_tag in ex.map(_validate_local, local_exo_cands):
            _try_add_or_defer(res, src_tag)

    # Phase 2: Additional Untouched GBT L/S/C/X Exoplanet Hosts from NASA/N31 + bldata pipeline
    exo_now = sum(1 for a in accepted if a["is_exoplanet_host"])
    print(f"[N57 Stage 0] Phase 2: Hunting untouched GBT L/S/C/X Exoplanet Hosts (have {exo_now}, target {TARGET_EXOPLANET_HOSTS})...", flush=True)
    pipe_exo: list[tuple[float, dict, list[str]]] = []
    pipe_nonexo: list[tuple[float, dict, list[str]]] = []
    seen_p: set[str] = set()
    for sn, sessions in sess_by_tgt.items():
        if sn in accepted_names or sn in seen_p:
            continue
        rec = meta_by_key.get(sn)
        if rec is None:
            continue
        if any(ang_sep_arcsec(rec["ra_deg"], rec["dec_deg"], pr, pd) < BEAM_EXCLUSION_ARCSEC for _, pr, pd in accepted_coords):
            continue
        seen_p.add(sn)
        if rec["is_exoplanet_host"]:
            pipe_exo.append((float(rec["dist_pc"]), rec, sessions))
        else:
            pipe_nonexo.append((float(rec["dist_pc"]), rec, sessions))

    pipe_exo.sort(key=lambda x: (0 if x[1]["norm_star"] in fine_tags_by_star else 1, x[0], x[1]["star"]))
    pipe_nonexo.sort(key=lambda x: (0 if x[1]["norm_star"] in fine_tags_by_star else 1, x[0], x[1]["star"]))

    def _probe_pipe(item, desired_band: str | None = None, max_sess: int = 6) -> dict | None:
        _, rec, sessions = item
        allowed = _current_allowed_bands()
        if allowed is not None and not allowed:
            return None
        aliases = {norm_name(rec["star"]), norm_name(rec["bl_query_target"]), norm_name(rec["common_name"])}
        for sess in sessions[:max_sess]:
            res = validate_pernode_session(sess, rec, aliases, desired_band=desired_band, allowed_bands=allowed)
            if res is not None:
                return res
        return None

    for idx in range(0, len(pipe_exo), 20):
        exo_n = sum(1 for a in accepted if a["is_exoplanet_host"])
        if exo_n >= TARGET_EXOPLANET_HOSTS or len(accepted) >= TARGET_STARS:
            break
        batch = pipe_exo[idx : idx + 20]
        with ThreadPoolExecutor(max_workers=10) as ex:
            futs = [ex.submit(_probe_pipe, item, None, 6) for item in batch]
            for fut in as_completed(futs):
                if sum(1 for a in accepted if a["is_exoplanet_host"]) >= TARGET_EXOPLANET_HOSTS or len(accepted) >= TARGET_STARS:
                    break
                res = fut.result()
                if res is not None:
                    _try_add_or_defer(res)

    # Phase 3: Remaining Dual-Regime Non-Exo L/S/C/X Stars from N54..N34
    print(f"[N57 Stage 0] Phase 3: Validating {len(local_nonexo_cands)} Dual-Regime L/S/C/X stars...", flush=True)
    with ThreadPoolExecutor(max_workers=10) as ex:
        futs = [ex.submit(_validate_local, entry) for entry in local_nonexo_cands]
        for fut in as_completed(futs):
            if len(accepted) >= TARGET_STARS:
                break
            res, src_tag = fut.result()
            if res is None:
                continue
            _try_add_or_defer(res, src_tag)

    if len(accepted) < TARGET_STARS:
        print(f"[N57 Stage 0] Phase 4: Top-up to {TARGET_STARS} from untouched pipeline L/S/C/X targets (deferred={len(deferred_lscx)})...", flush=True)
        for idx in range(0, len(pipe_nonexo), 20):
            if len(accepted) >= TARGET_STARS:
                break
            batch = pipe_nonexo[idx : idx + 20]
            with ThreadPoolExecutor(max_workers=10) as ex:
                futs = [ex.submit(_probe_pipe, item, None, 6) for item in batch]
                for fut in as_completed(futs):
                    if len(accepted) >= TARGET_STARS:
                        break
                    res = fut.result()
                    if res is not None:
                        _try_add_or_defer(res)

    # Phase 4b: Fallback top-up from untouched pipe_exo if still < TARGET_STARS
    if len(accepted) < TARGET_STARS:
        print(f"[N57 Stage 0] Phase 4b: Fallback top-up from untouched pipe_exo (have {len(accepted)}/{TARGET_STARS}, deferred={len(deferred_lscx)})...", flush=True)
        for idx in range(0, len(pipe_exo), 20):
            if len(accepted) >= TARGET_STARS:
                break
            batch = [it for it in pipe_exo[idx : idx + 20] if it[1]["norm_star"] not in accepted_names]
            if not batch:
                continue
            with ThreadPoolExecutor(max_workers=10) as ex:
                futs = [ex.submit(_probe_pipe, item, None, 6) for item in batch]
                for fut in as_completed(futs):
                    if len(accepted) >= TARGET_STARS:
                        break
                    res = fut.result()
                    if res is not None:
                        _try_add_or_defer(res)

    exo_n = sum(1 for a in accepted if a["is_exoplanet_host"])
    band_counts = {b: sum(1 for a in accepted if a["band_family"] == b) for b in ALL_BANDS}
    cx_n = band_counts["GBT_C"] + band_counts["GBT_X"]
    dr_n = sum(1 for a in accepted if a["is_dual_regime_fine_subms"])

    unmet = [f"{b}={band_counts[b]}/{MIN_BANDS[b]}" for b in ALL_BANDS if band_counts[b] < MIN_BANDS[b]]
    if len(accepted) != TARGET_STARS or unmet or exo_n < MIN_EXOPLANET_HOSTS:
        raise RuntimeError(f"Quotas unmet: n={len(accepted)}/{TARGET_STARS}, bands={band_counts}, unmet={unmet}, exo={exo_n}/{MIN_EXOPLANET_HOSTS}")

    # Check 0 duplicate URLs and >= 300 arcsec pairwise / prior separation
    all_scan_urls = []
    for a in accepted:
        for sc in a["scans"]:
            all_scan_urls.append(sc.get("url_hi") or sc["url"])
            if sc.get("url_lo"):
                all_scan_urls.append(sc["url_lo"])
    if len(all_scan_urls) != len(set(all_scan_urls)):
        raise RuntimeError("Duplicate scan URLs detected in N57 manifest!")

    min_pair = min(
        ang_sep_arcsec(accepted[i]["ra_deg"], accepted[i]["dec_deg"], accepted[j]["ra_deg"], accepted[j]["dec_deg"])
        for i in range(len(accepted))
        for j in range(i + 1, len(accepted))
    )
    min_prior = min(ang_sep_arcsec(a["ra_deg"], a["dec_deg"], pra, pdec) for a in accepted for _, pra, pdec in prior_coords)
    if min_pair < BEAM_EXCLUSION_ARCSEC or min_prior < BEAM_EXCLUSION_ARCSEC:
        raise RuntimeError(f"Beam separation failed: min_pair={min_pair}, min_prior={min_prior}")

    raw_bytes = sum(int(a["remote_bytes_total"]) for a in accepted)
    raw_pixels_new = len(accepted) * 6 * SLICE_T * SLICE_C

    manifest = {
        "campaign": "SPOR_N57_1000STAR_205B_SUBMS_ALL4BANDS_EXO500_RADIO",
        "acquired_utc": datetime.now(timezone.utc).isoformat(),
        "elapsed_s": round(time.time() - t0, 2),
        "stars_count": len(accepted),
        "scans_count": len(accepted) * 6,
        "raw_pixels_new": raw_pixels_new,
        "raw_pixels_cumulative_1000star": 171127603200 + raw_pixels_new,
        "band_counts": band_counts,
        "exoplanet_hosts_count": exo_n,
        "cx_stars_count": cx_n,
        "dual_regime_count": dr_n,
        "min_beam_separation_arcsec": round(min_pair, 2),
        "min_sep_from_prior_830_arcsec": round(min_prior, 2),
        "prior_subms_coords_excluded": len(prior_coords),
        "remote_gib_raw": round(raw_bytes / (1 << 30), 4),
        "remote_bytes_raw": raw_bytes,
        "cadences": accepted,
    }
    man_path = INP57 / "n57_170star_1000subms_lscx_exo_manifest.json"
    log_path = INP57 / "stage0_n57_log.json"
    man_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    log_path.write_text(json.dumps({
        "created_utc": manifest["acquired_utc"],
        "elapsed_s": manifest["elapsed_s"],
        "stars_count": manifest["stars_count"],
        "scans_count": manifest["scans_count"],
        "raw_pixels_new": raw_pixels_new,
        "raw_pixels_cumulative_1000star": manifest["raw_pixels_cumulative_1000star"],
        "band_counts": band_counts,
        "exoplanet_hosts_count": exo_n,
        "cx_stars_count": cx_n,
        "dual_regime_count": dr_n,
        "min_beam_separation_arcsec": manifest["min_beam_separation_arcsec"],
        "min_sep_from_prior_830_arcsec": manifest["min_sep_from_prior_830_arcsec"],
        "remote_gib_raw": manifest["remote_gib_raw"],
        "skipped_count": len(log_skipped),
        "skipped": log_skipped[:30],
    }, indent=2) + "\n", encoding="utf-8")
    print(
        f"[N57 Stage 0 DONE] stars={len(accepted)}, scans={len(accepted)*6}, bands={band_counts}, "
        f"exo={exo_n}, dual={dr_n}, min_sep={min_pair:.1f}\"/{min_prior:.1f}\", elapsed={time.time()-t0:.1f}s",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
