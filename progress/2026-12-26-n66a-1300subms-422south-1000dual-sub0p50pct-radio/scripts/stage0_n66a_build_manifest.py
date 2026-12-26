#!/usr/bin/env python3
"""Stage 0 for Spor N66A: Build & live-verify 100-Star Southern Sky (dec < 0 deg)
Sub-Millisecond (dt = 349.525 us, BW = 375.0 MHz, 32,768 x 1,024) Radio-SETI Manifest.

Goals:
  - 100 beam-independent (>= 300" from all 1,200 prior Sub-ms stars & pairwise),
    strictly Southern celestial hemisphere (dec < 0 deg) stars:
      * TIER1_PARKES_FINAL: LHS288_S (4.832 pc, dec=-61.2102 deg, N47 FINE_ONLY -> DUAL)
        via Parkes _time.h5 (final valid 6-scan cadence in BL archive -> 109 Parkes South).
      * TIER2_SOUTH_DUAL: All valid stars from the 11 remaining dec < 0 deg GBT FINE_ONLY
        stars in N63_UNIFIED_MASTER_CATALOG.csv (pushes Dual-Regime > 1,000!).
      * TIER3_SOUTH_EXO: Untouched dec < 0 deg exoplanet hosts in bldata /pipeline/.
      * TIER4_DEEP_SOUTH_GBT: Untouched dec < 0 deg GBT stars sorted deepest dec first.
  - Cumulative Sub-ms: 1,200 -> 1,300 stars (7,920 sub-ms scans / 15,240 combined scans,
    265,751,101,440 cumulative raw pixels).
  - Southern sky (dec < 0 deg) Sub-ms: 322 -> 422 stars (< 0.50% Jeffreys f95 EFF).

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
from collections import Counter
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

WS66A = ROOT / "analysis_workspace/work_n66a_20261226_1300subms_422south_1000dual_sub0p50pct_radio"
INP66A = ROOT / "inputs_n66a_20261226"
INP66A.mkdir(parents=True, exist_ok=True)

N63_SUBMS_CSV = ROOT / "analysis_workspace/work_n63_20261224_dual_regime_1100x1100_radio_seti_publication_v2/results/N63_SUBMS_1100_CATALOG.csv"
N63_FINE_CSV = ROOT / "analysis_workspace/work_n63_20261224_dual_regime_1100x1100_radio_seti_publication_v2/results/N63_FINE_1100_CATALOG.csv"
N63_UNIFIED_CSV = ROOT / "analysis_workspace/work_n63_20261224_dual_regime_1100x1100_radio_seti_publication_v2/results/N63_UNIFIED_MASTER_CATALOG.csv"
N64_MANIFEST = ROOT / "inputs_n64_20261225/n64_100star_1200fine_dual_exo_cxs_manifest.json"
N65_MANIFEST = ROOT / "inputs_n65_20261225/n65_100star_1200subms_999dual_10pc_manifest.json"
N31_RANKED_CSV = ROOT / "analysis_workspace/work_n31_20261202_gaia_dr4_day0_bl_crossmatch/results/N31_LIVE_DR4_RANKED_TARGETS.csv"
N24_MASTER_CSV = ROOT / "analysis_workspace/work_n24_20261130_gaia_dr4_bl_radio_readiness/results/N24_BL_MASTER_GAIA_CATALOG.csv"

BLDATA_PIPELINE_URL = "https://bldata.berkeley.edu/pipeline/"
OPENDATA_API = "http://seti.berkeley.edu/opendata/api"
NASA_EXO_TAP = (
    "https://exoplanetarchive.ipac.caltech.edu/TAP/sync?"
    "query=select+hostname,tic_id,ra,dec,sy_dist,sy_pnum+from+pscomppars&format=csv"
)

TARGET_STARS = 100
BEAM_EXCLUSION_ARCSEC = 300.0
DUAL_MATCH_ARCSEC = 5.0
SLICE_T = 32768
SLICE_C = 1024
USER_AGENT = "SETIsearch-N66A-Stage0/1.0"

SUBMS_FILE_PAT = re.compile(r".*_(\d{5})_(\d{5})_(.+?)_(\d{4})(?:\.[^/]+)?\.0001\.h5$")
_DIRECT_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def norm_name(s: str) -> str:
    s = str(s or "").upper().strip().replace(" ", "")
    if s.endswith("_S") or s.endswith("_R"):
        s = s[:-2]
    return re.sub(r"[^A-Z0-9.+]", "", s)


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


def fetch_text(url: str, timeout: int = 22) -> str:
    for att in range(1, 4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with _DIRECT_OPENER.open(req, timeout=timeout) as r:
                return r.read().decode("utf-8", "replace")
        except Exception:
            if att == 3:
                return ""
            time.sleep(0.8 * att)
    return ""


def fetch_json(url: str, timeout: int = 28) -> dict:
    txt = fetch_text(url, timeout=timeout)
    if not txt:
        return {"data": []}
    try:
        return json.loads(txt)
    except Exception:
        return {"data": []}


class KeepAliveRangeFile(io.RawIOBase):
    """Streaming HTTP/HTTPS Range reader for remote HDF5 headers."""

    def __init__(self, url: str, timeout: int = 30) -> None:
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
        self._cache: dict[int, bytes] = {}
        self.block_sz = 262144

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
            if chunks == (0, 0, 0) or chunks[0] > 8192 or chunks[2] > 2048:
                return None
            at = dict(ds.attrs)
            tsamp = float(at.get("tsamp", 0.0))
            foff = float(at.get("foff", 0.0))
            fch1 = float(at.get("fch1", 0.0))
            if not (0.00033 <= tsamp <= 0.00037 and 0.35 <= abs(foff) <= 0.38):
                return None
            f_end = fch1 + (shape[2] - 1) * foff
            ra_h = float(at["src_raj"]) * 15.0 if "src_raj" in at else None
            dec_h = float(at["src_dej"]) if "src_dej" in at else None
            return {
                "shape": list(shape),
                "chunks": list(chunks),
                "fch1_mhz": fch1,
                "foff_mhz": foff,
                "tsamp_s": tsamp,
                "f_lo_mhz": round(min(fch1, f_end), 4),
                "f_hi_mhz": round(max(fch1, f_end), 4),
                "ra_deg_hdr": ra_h,
                "dec_deg_hdr": dec_h,
            }
    except Exception:
        return None
    finally:
        if rf is not None:
            try:
                rf.close()
            except Exception:
                pass


def classify_band_from_freq(f_mid_mhz: float, telescope: str) -> tuple[str, float] | None:
    if telescope == "Parkes":
        if 2400.0 <= f_mid_mhz <= 4000.0:
            return "PARKES_S", 40.0
        return None
    if 1050.0 <= f_mid_mhz <= 1950.0:
        return "GBT_L", 10.0
    if 1950.0 < f_mid_mhz <= 3200.0:
        return "GBT_S", 10.0
    if 3800.0 <= f_mid_mhz <= 8350.0:
        return "GBT_C", 10.0
    if 7700.0 <= f_mid_mhz <= 12000.0:
        return "GBT_X", 15.0
    return None


def pick_spliced_slice_1024(hdr: dict, band_family: str) -> tuple[int, int] | None:
    n_ch = int(hdr["shape"][2])
    if n_ch < SLICE_C:
        return None
    fch1, foff = float(hdr["fch1_mhz"]), float(hdr["foff_mhz"])
    if band_family in ("GBT_L", "GBT_S", "PARKES_S") and n_ch >= 1536:
        return 512, 1536
    pref_freqs = {
        "GBT_C": [6668.5192, 4462.0, 5800.0],
        "GBT_X": [10650.0, 8666.0, 9600.0],
        "GBT_S": [2695.0, 2295.0],
        "GBT_L": [1420.4, 1666.0],
    }.get(band_family, [])
    for ftgt in pref_freqs:
        idx = int(round((ftgt - fch1) / foff))
        c0 = max(0, min(n_ch - SLICE_C, idx - SLICE_C // 2))
        return c0, c0 + SLICE_C
    c0 = max(0, (n_ch - SLICE_C) // 2)
    return c0, c0 + SLICE_C


def load_prior_1200_subms() -> tuple[set[str], list[tuple[str, float, float]]]:
    prior_names: set[str] = set()
    prior_coords: list[tuple[str, float, float]] = []
    with N63_SUBMS_CSV.open("r", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            st = norm_name(r["star"])
            cn = norm_name(r.get("common_name") or "")
            if st:
                prior_names.add(st)
            if cn:
                prior_names.add(cn)
            prior_coords.append((st, float(r["ra_deg"]), float(r["dec_deg"])))
    n65 = json.loads(N65_MANIFEST.read_text(encoding="utf-8"))
    for c in n65["cadences"]:
        st = norm_name(c["star"])
        cn = norm_name(c.get("common_name") or "")
        if st:
            prior_names.add(st)
        if cn:
            prior_names.add(cn)
        prior_coords.append((st, float(c["ra_deg"]), float(c["dec_deg"])))
    assert len(prior_coords) == 1200, f"Expected 1200 prior subms, got {len(prior_coords)}"
    return prior_names, prior_coords


def load_prior_1200_fine() -> tuple[dict[str, str], list[tuple[str, str, float, float]]]:
    fine_by_name: dict[str, str] = {}
    fine_coords: list[tuple[str, str, float, float]] = []
    with N63_FINE_CSV.open("r", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            st = norm_name(r["star"])
            cn = norm_name(r.get("common_name") or "")
            camp = str(r["campaign"])
            if st:
                fine_by_name[st] = camp
            if cn and len(cn) >= 4:
                fine_by_name.setdefault(cn, camp)
            fine_coords.append((st, camp, float(r["ra_deg"]), float(r["dec_deg"])))
    n64 = json.loads(N64_MANIFEST.read_text(encoding="utf-8"))
    for c in n64["cadences"]:
        st = norm_name(c["star"])
        cn = norm_name(c.get("common_name") or "")
        if st:
            fine_by_name[st] = "N64"
        if cn and len(cn) >= 4:
            fine_by_name.setdefault(cn, "N64")
        fine_coords.append((st, "N64", float(c["ra_deg"]), float(c["dec_deg"])))
    assert len(fine_coords) == 1200, f"Expected 1200 prior fine, got {len(fine_coords)}"
    return fine_by_name, fine_coords


def match_fine_dual(star: str, common_name: str, ra_deg: float, dec_deg: float,
                    fine_by_name: dict[str, str], fine_coords: list[tuple[str, str, float, float]]) -> tuple[bool, list[str]]:
    hits: set[str] = set()
    for k in (norm_name(star), norm_name(common_name)):
        if k and k in fine_by_name:
            hits.add(fine_by_name[k])
    if not hits:
        for _, camp, fr, fd in fine_coords:
            if abs(fd - dec_deg) <= 0.01 and ang_sep_arcsec(ra_deg, dec_deg, fr, fd) <= DUAL_MATCH_ARCSEC:
                hits.add(camp)
    return bool(hits), sorted(hits)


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


def validate_single_slice_group(
    urls: list[str], grp_meta: list[dict], star_rec: dict,
    source_layout: str, telescope: str, cadence_id: str, priority_tier: str,
) -> dict | None:
    min_b = 600_000_000 if telescope == "Parkes" else 300_000_000
    with ThreadPoolExecutor(max_workers=6) as ex:
        res = list(ex.map(lambda u: head_check(u, min_bytes=min_b), urls))
    if not all(ok for ok, _ in res):
        return None
    sizes = [sz for _, sz in res]

    hdr = read_h5_header(urls[0], min_time=SLICE_T)
    if hdr is None or int(hdr["shape"][2]) < SLICE_C:
        return None
    f_mid = 0.5 * (hdr["f_lo_mhz"] + hdr["f_hi_mhz"])
    bf = classify_band_from_freq(f_mid, telescope)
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
    roles = ["S1", "R1", "S2", "R2", "S3", "R3"] if telescope == "Parkes" else ["A1", "B1", "A2", "C1", "A3", "D1"]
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
        "is_ultra_nearby_le10pc": float(star_rec["dist_pc"]) <= 10.0,
        "priority_tier": priority_tier,
        "hemisphere": "SOUTH",
        "ruwe": round(float(star_rec["ruwe"]), 3),
        "telescope": telescope,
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


def validate_pernode_session(sess: str, star_rec: dict, aliases: set[str], priority_tier: str) -> dict | None:
    dirs = get_session_dirs(sess)
    if not dirs:
        return None
    for sd in [d for d in dirs if d.startswith(("collate", "holding"))]:
        files = get_dir_files(sess, sd)
        for grp in find_abacad_groups(files, aliases):
            urls = [x["url"] for x in grp]
            res = validate_single_slice_group(
                urls, grp, star_rec, f"BLDATA_PIPELINE_{sd.rstrip('/').upper()}", "GBT",
                f"{sess}_{grp[0]['seq']}", priority_tier,
            )
            if res is not None:
                return res

    node_dirs = sorted([d for d in dirs if re.match(r"blc\d+(?:_blp\d+)?/$", d)])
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
        files0 = get_dir_files(sess, bk[0])
        if not find_abacad_groups(files0, aliases):
            continue
        for idx, (nd_a, nd_b) in enumerate(zip(bk[:-1], bk[1:])):
            if idx >= 4:
                break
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
            bf = classify_band_from_freq(0.5 * (f_lo + f_hi), "GBT")
            if bf is None:
                continue
            band_family, sefd_jy = bf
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
                h0_a = read_h5_header(grp_a[0]["url"], min_time=SLICE_T)
                h0_b = read_h5_header(grp_b[0]["url"], min_time=SLICE_T)
                if h0_a is None or h0_b is None:
                    continue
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
                    "is_ultra_nearby_le10pc": float(star_rec["dist_pc"]) <= 10.0,
                    "priority_tier": priority_tier,
                    "hemisphere": "SOUTH",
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


def validate_lhs288_parkes() -> dict | None:
    """Polite sequential validation of final untouched Parkes _time.h5 star LHS288_S."""
    star_rec = {
        "star": "LHS288_S",
        "norm_star": "LHS288",
        "bl_query_target": "LHS288_S",
        "common_name": "LHS 288 (GJ 3618)",
        "ra_deg": 161.0882,
        "dec_deg": -61.2102,
        "dist_pc": 4.832,
        "dist_source": "GAIA_DR3_N47",
        "is_exoplanet_host": False,
        "n_exoplanets": 0,
        "ruwe": 1.0,
    }
    d_on = fetch_json(f"{OPENDATA_API}/query-files?target=LHS288_S&limit=500", timeout=30)
    time.sleep(1.0)
    d_off = fetch_json(f"{OPENDATA_API}/query-files?target=LHS288_R&limit=500", timeout=30)
    on_rows = [x for x in (d_on.get("data") or []) if str(x.get("url", "")).endswith("_time.h5") and str(x.get("telescope", "")).upper() == "PARKES"]
    off_rows = [x for x in (d_off.get("data") or []) if str(x.get("url", "")).endswith("_time.h5") and str(x.get("telescope", "")).upper() == "PARKES"]
    if len(on_rows) < 3 or len(off_rows) < 3:
        print(f"  [LHS288_S] insufficient _time.h5 rows: ON={len(on_rows)}, OFF={len(off_rows)}", flush=True)
        return None
    uniq, seen_u = [], set()
    for x in sorted(on_rows + off_rows, key=lambda r: float(r["mjd"])):
        u = str(x.get("url", ""))
        if u and u not in seen_u:
            seen_u.add(u)
            uniq.append(x)
    for i in range(0, max(0, len(uniq) - 5)):
        win = uniq[i : i + 6]
        raw_tgts = [str(x.get("target", "")).upper().strip() for x in win]
        mjds = [float(x["mjd"]) for x in win]
        if (
            raw_tgts[0] == "LHS288_S" and raw_tgts[2] == "LHS288_S" and raw_tgts[4] == "LHS288_S"
            and raw_tgts[1] == "LHS288_R" and raw_tgts[3] == "LHS288_R" and raw_tgts[5] == "LHS288_R"
            and (mjds[-1] - mjds[0]) <= 0.12
        ):
            res = validate_single_slice_group(
                [x["url"] for x in win], win, star_rec, "OPENDATA_API_PARKES",
                "Parkes", "PKS_TIME_LHS288_S", "TIER1_PARKES_FINAL",
            )
            if res is not None:
                return res
    return None


def main() -> int:
    t0 = time.time()
    prior_names, prior_coords = load_prior_1200_subms()
    fine_by_name, fine_coords = load_prior_1200_fine()
    nasa_by_key, meta_by_key, _ = load_metadata_catalogs()
    print(f"[N66A Stage 0] Loaded {len(prior_coords)} prior Sub-ms stars, {len(fine_coords)} prior Fine stars, {len(meta_by_key)} metadata keys.", flush=True)

    pipe_html = fetch_text(BLDATA_PIPELINE_URL, timeout=25)
    pipe_rows = re.findall(r'<a href="(AGBT[^"]+)">[^<]+</a></td><td>([^<]+)</td>', pipe_html)
    sess_by_tgt: dict[str, list[str]] = {}
    for sess, tgts_str in pipe_rows:
        s_clean = sess.rstrip("/")
        for tok in tgts_str.split():
            nt = norm_name(tok)
            if nt and not nt.endswith("_OFF") and nt not in ("OFF", "FF"):
                sess_by_tgt.setdefault(nt, []).append(s_clean)
    print(f"[N66A Stage 0] Parsed {len(pipe_rows)} pipeline sessions ({len(sess_by_tgt)} unique targets).", flush=True)

    accepted: list[dict] = []
    accepted_names: set[str] = set(prior_names)
    accepted_coords: list[tuple[str, float, float]] = list(prior_coords)
    skipped: list[dict] = []

    def try_add(res: dict | None) -> bool:
        if res is None:
            return False
        if float(res["dec_deg"]) >= 0.0:
            skipped.append({"star": res["star"], "reason": f"DEC_GE_0_{res['dec_deg']}"})
            return False
        sn = norm_name(res["star"])
        cn = norm_name(res["common_name"])
        if sn in accepted_names or (cn and len(cn) >= 4 and cn in accepted_names):
            return False
        dmin = min(ang_sep_arcsec(res["ra_deg"], res["dec_deg"], pr, pd) for _, pr, pd in accepted_coords)
        if dmin < BEAM_EXCLUSION_ARCSEC:
            skipped.append({"star": res["star"], "reason": f"BEAM_LT_300_{dmin:.1f}"})
            return False
        is_dual, dual_srcs = match_fine_dual(res["star"], res["common_name"], res["ra_deg"], res["dec_deg"], fine_by_name, fine_coords)
        res["is_dual_regime_fine_subms"] = is_dual
        res["dual_regime_sources"] = dual_srcs
        accepted.append(res)
        accepted_names.add(sn)
        if cn and len(cn) >= 4:
            accepted_names.add(cn)
        accepted_coords.append((res["star"], float(res["ra_deg"]), float(res["dec_deg"])))
        dual_n = sum(1 for a in accepted if a["is_dual_regime_fine_subms"])
        exo_n = sum(1 for a in accepted if a["is_exoplanet_host"])
        pks_n = sum(1 for a in accepted if a["telescope"] == "Parkes")
        print(
            f"  [{len(accepted):03d}/{TARGET_STARS}] {res['star']:12s} ({res['band_family']:8s}, {res['priority_tier']:18s}, "
            f"dec={res['dec_deg']:+6.2f}, d={res['dist_pc']:5.2f}pc, dual={int(is_dual)}, exo={int(res['is_exoplanet_host'])}) "
            f"| dual={dual_n} exo={exo_n} pks={pks_n}",
            flush=True,
        )
        return True

    # Tier 1: Final valid Parkes _time.h5 star LHS288_S
    print("[N66A Stage 0] Tier 1: Validating LHS288_S (final Parkes _time.h5 cadence)...", flush=True)
    lhs = validate_lhs288_parkes()
    if lhs is not None:
        try_add(lhs)
    else:
        skipped.append({"star": "LHS288_S", "reason": "PARKES_TIME_VALIDATION_FAILED"})

    # Tier 2: All 11 remaining dec < 0 deg GBT FINE_ONLY stars from N63_UNIFIED_MASTER_CATALOG.csv
    print("[N66A Stage 0] Tier 2: Validating 11 remaining dec < 0 deg GBT FINE_ONLY stars...", flush=True)
    t2_cands: list[tuple[dict, list[str]]] = []
    with N63_UNIFIED_CSV.open("r", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            if r["coverage_class"] != "FINE_ONLY" or "GBT" not in r["telescope_union"]:
                continue
            dec = parse_float(r["dec_deg"], 99.0)
            if dec >= 0.0:
                continue
            st = r["canonical_star"].strip()
            sn = norm_name(st)
            if sn in accepted_names:
                continue
            sessions = list(dict.fromkeys(sess_by_tgt.get(sn, [])))
            if not sessions:
                skipped.append({"star": st, "reason": "NO_PIPELINE_SESSION"})
                continue
            rec = meta_by_key.get(sn) or {
                "star": st,
                "norm_star": sn,
                "bl_query_target": st,
                "common_name": r.get("common_name") or st,
                "ra_deg": parse_float(r["ra_deg"]),
                "dec_deg": dec,
                "dist_pc": parse_float(r["dist_pc"], 99.0),
                "dist_source": "N63_UNIFIED",
                "is_exoplanet_host": parse_bool(r.get("is_exoplanet_host")),
                "n_exoplanets": parse_int(r.get("n_exoplanets"), 0),
                "ruwe": 1.0,
            }
            # Preserve exact N63 dec < 0
            rec = {**rec, "star": st, "ra_deg": parse_float(r["ra_deg"], rec["ra_deg"]), "dec_deg": dec}
            t2_cands.append((rec, sessions))

    def _probe_gbt(item: tuple[dict, list[str]], tier: str) -> dict | None:
        rec, sessions = item
        aliases = {norm_name(rec["star"]), norm_name(rec["bl_query_target"]), norm_name(rec["common_name"])}
        for sess in sessions[:8]:
            res = validate_pernode_session(sess, rec, aliases, tier)
            if res is not None:
                return res
        return None

    with ThreadPoolExecutor(max_workers=4) as ex:
        futs = {ex.submit(_probe_gbt, item, "TIER2_SOUTH_DUAL"): item[0]["star"] for item in t2_cands}
        for fut in as_completed(futs):
            st = futs[fut]
            res = fut.result()
            if res is None:
                skipped.append({"star": st, "reason": "TIER2_NO_VALID_0001_CADENCE"})
            else:
                try_add(res)

    # Gather Tier 3 (exoplanet hosts, dec < 0) & Tier 4 (deepest dec < 0 GBT stars)
    t3_cands: list[tuple[dict, list[str]]] = []
    t4_cands: list[tuple[dict, list[str]]] = []
    seen_p: set[str] = set()
    for sn, sessions in sess_by_tgt.items():
        if sn in accepted_names or sn in seen_p:
            continue
        rec = meta_by_key.get(sn)
        if rec is None:
            continue
        dec = float(rec["dec_deg"])
        if dec >= 0.0:
            continue
        if any(ang_sep_arcsec(rec["ra_deg"], dec, pr, pd) < BEAM_EXCLUSION_ARCSEC for _, pr, pd in accepted_coords):
            continue
        seen_p.add(sn)
        u_sess = list(dict.fromkeys(sessions))
        if rec["is_exoplanet_host"]:
            t3_cands.append((rec, u_sess))
        else:
            t4_cands.append((rec, u_sess))

    t3_cands.sort(key=lambda x: (float(x[0]["dec_deg"]), float(x[0]["dist_pc"]), x[0]["star"]))

    def _dec_bucket(d: float) -> int:
        if d < -20.0:
            return 0
        if d < -15.0:
            return 1
        if d < -10.0:
            return 2
        return 3

    t4_cands.sort(key=lambda x: (_dec_bucket(float(x[0]["dec_deg"])), float(x[0]["dist_pc"]), x[0]["star"]))
    print(f"[N66A Stage 0] Candidate pools: Tier3_exo={len(t3_cands)}, Tier4_deep_south={len(t4_cands)}", flush=True)

    # Tier 3: South Exoplanet Hosts
    print("[N66A Stage 0] Tier 3: Validating untouched dec < 0 deg exoplanet hosts...", flush=True)
    for idx in range(0, len(t3_cands), 16):
        if len(accepted) >= TARGET_STARS:
            break
        batch = t3_cands[idx : idx + 16]
        with ThreadPoolExecutor(max_workers=6) as ex:
            futs = [ex.submit(_probe_gbt, item, "TIER3_SOUTH_EXO") for item in batch]
            for fut in as_completed(futs):
                if len(accepted) >= TARGET_STARS:
                    break
                try_add(fut.result())

    # Tier 4: Deepest South GBT Stars
    print("[N66A Stage 0] Tier 4: Validating deepest dec < 0 deg GBT stars...", flush=True)
    for idx in range(0, len(t4_cands), 18):
        if len(accepted) >= TARGET_STARS:
            break
        batch = t4_cands[idx : idx + 18]
        with ThreadPoolExecutor(max_workers=6) as ex:
            futs = [ex.submit(_probe_gbt, item, "TIER4_DEEP_SOUTH_GBT") for item in batch]
            for fut in as_completed(futs):
                if len(accepted) >= TARGET_STARS:
                    break
                try_add(fut.result())

    # Tier 5: Self-contained harvest from already-cached bldata pipeline dirs using exact HDF5 src_raj/src_dej headers
    if len(accepted) < TARGET_STARS:
        print(f"[N66A Stage 0] Tier 5: Harvesting remaining {TARGET_STARS - len(accepted)} Southern stars from cached bldata pipeline dirs (HDF5 headers)...", flush=True)
        with PIPE_LOCK:
            cached_items = list(DIR_FILES_CACHE.items())
        # Prefer collate*/holding* first, then blc*
        cached_single = [(s, d, fs) for (s, d), fs in cached_items if d.startswith(("collate", "holding")) and len(fs) >= 6]
        t5_grps: list[tuple[str, str, list[dict]]] = []
        seen_t5: set[str] = set()
        for sess, sub, files in cached_single:
            ordered = sorted(files, key=lambda x: (float(x["mjd"]), int(x.get("seq", 0))))
            i = 0
            while i <= len(ordered) - 6:
                grp = ordered[i : i + 6]
                raw_tgts = [str(x["target"]).upper().strip() for x in grp]
                ns = [norm_name(x["target"]) for x in grp]
                mjds = [float(x["mjd"]) for x in grp]
                if (
                    ns[0] == ns[2] == ns[4]
                    and ns[0] not in accepted_names
                    and ns[0] not in seen_t5
                    and not raw_tgts[0].endswith("_OFF")
                    and ns[0].startswith(("HIP", "TIC", "GJ", "HD", "LHS"))
                    and all(ns[k] != ns[0] for k in (1, 3, 5))
                    and len(set(round(m, 8) for m in mjds)) == 6
                    and (mjds[-1] - mjds[0]) <= 0.12
                    and len({x["url"] for x in grp}) == 6
                ):
                    seen_t5.add(ns[0])
                    t5_grps.append((sess, sub, grp))
                    i += 6
                else:
                    i += 1
        print(f"[N66A Stage 0] Tier 5 collate/holding candidate groups: {len(t5_grps)}", flush=True)

        def _probe_t5_single(item: tuple[str, str, list[dict]]) -> dict | None:
            sess, sub, grp = item
            hdr = read_h5_header(grp[0]["url"], min_time=SLICE_T)
            if hdr is None:
                return None
            ra_h = hdr.get("ra_deg_hdr")
            dec_h = hdr.get("dec_deg_hdr")
            if ra_h is None or dec_h is None or not (0.0 <= ra_h < 360.0) or not (-90.0 <= dec_h < -0.01):
                return None
            st = str(grp[0]["target"]).strip()
            sn = norm_name(st)
            meta = meta_by_key.get(sn)
            rec = {
                "star": st,
                "norm_star": sn,
                "bl_query_target": st,
                "common_name": meta["common_name"] if meta else st,
                "ra_deg": ra_h,
                "dec_deg": dec_h,
                "dist_pc": meta["dist_pc"] if meta else 99.0,
                "dist_source": meta["dist_source"] if meta else "HDF5_HDR_COORDS",
                "is_exoplanet_host": bool(meta["is_exoplanet_host"]) if meta else False,
                "n_exoplanets": int(meta["n_exoplanets"]) if meta else 0,
                "ruwe": float(meta["ruwe"]) if meta else 1.0,
            }
            return validate_single_slice_group(
                [x["url"] for x in grp], grp, rec,
                f"BLDATA_PIPELINE_{sub.rstrip('/').upper()}", "GBT",
                f"{sess}_{grp[0]['seq']}", "TIER5_PIPELINE_SOUTH_HDF5_HDR",
            )

        for idx in range(0, len(t5_grps), 24):
            if len(accepted) >= TARGET_STARS:
                break
            batch = t5_grps[idx : idx + 24]
            with ThreadPoolExecutor(max_workers=6) as ex:
                futs = [ex.submit(_probe_t5_single, item) for item in batch]
                for fut in as_completed(futs):
                    if len(accepted) >= TARGET_STARS:
                        break
                    try_add(fut.result())

    # Tier 5b: If still short, check blc* per-node pairs in already-cached sessions
    if len(accepted) < TARGET_STARS:
        print(f"[N66A Stage 0] Tier 5b: Harvesting remaining {TARGET_STARS - len(accepted)} from cached blc* sessions...", flush=True)
        with PIPE_LOCK:
            cached_blc_sessions = sorted({s for (s, d), fs in DIR_FILES_CACHE.items() if d.startswith("blc") and len(fs) >= 6})
        t5b_cands: list[tuple[str, str, list[dict]]] = []
        seen_t5b: set[str] = set()
        for sess in cached_blc_sessions:
            with PIPE_LOCK:
                sdirs = list(SESS_DIRS_CACHE.get(sess, []))
                files_map = {d: DIR_FILES_CACHE.get((sess, d), []) for d in sdirs if d.startswith("blc")}
            if not files_map:
                continue
            d0 = next((d for d, fs in files_map.items() if len(fs) >= 6), None)
            if d0 is None:
                continue
            ordered = sorted(files_map[d0], key=lambda x: (float(x["mjd"]), int(x.get("seq", 0))))
            i = 0
            while i <= len(ordered) - 6:
                grp = ordered[i : i + 6]
                raw_tgts = [str(x["target"]).upper().strip() for x in grp]
                ns = [norm_name(x["target"]) for x in grp]
                mjds = [float(x["mjd"]) for x in grp]
                if (
                    ns[0] == ns[2] == ns[4]
                    and ns[0] not in accepted_names
                    and ns[0] not in seen_t5b
                    and not raw_tgts[0].endswith("_OFF")
                    and ns[0].startswith(("HIP", "TIC", "GJ", "HD", "LHS"))
                    and all(ns[k] != ns[0] for k in (1, 3, 5))
                    and len(set(round(m, 8) for m in mjds)) == 6
                    and (mjds[-1] - mjds[0]) <= 0.12
                ):
                    seen_t5b.add(ns[0])
                    t5b_cands.append((sess, d0, grp))
                    i += 6
                else:
                    i += 1
        print(f"[N66A Stage 0] Tier 5b blc* candidate groups: {len(t5b_cands)}", flush=True)

        def _probe_t5b(item: tuple[str, str, list[dict]]) -> dict | None:
            sess, d0, grp = item
            hdr = read_h5_header(grp[0]["url"], min_time=SLICE_T)
            if hdr is None:
                return None
            ra_h, dec_h = hdr.get("ra_deg_hdr"), hdr.get("dec_deg_hdr")
            if ra_h is None or dec_h is None or not (0.0 <= ra_h < 360.0) or not (-90.0 <= dec_h < -0.01):
                return None
            st = str(grp[0]["target"]).strip()
            sn = norm_name(st)
            meta = meta_by_key.get(sn)
            rec = {
                "star": st, "norm_star": sn, "bl_query_target": st,
                "common_name": meta["common_name"] if meta else st,
                "ra_deg": ra_h, "dec_deg": dec_h,
                "dist_pc": meta["dist_pc"] if meta else 99.0,
                "dist_source": meta["dist_source"] if meta else "HDF5_HDR_COORDS",
                "is_exoplanet_host": bool(meta["is_exoplanet_host"]) if meta else False,
                "n_exoplanets": int(meta["n_exoplanets"]) if meta else 0,
                "ruwe": float(meta["ruwe"]) if meta else 1.0,
            }
            return validate_pernode_session(sess, rec, {sn}, "TIER5_PIPELINE_SOUTH_HDF5_HDR")

        for idx in range(0, len(t5b_cands), 24):
            if len(accepted) >= TARGET_STARS:
                break
            batch = t5b_cands[idx : idx + 24]
            with ThreadPoolExecutor(max_workers=6) as ex:
                futs = [ex.submit(_probe_t5b, item) for item in batch]
                for fut in as_completed(futs):
                    if len(accepted) >= TARGET_STARS:
                        break
                    try_add(fut.result())

    if len(accepted) != TARGET_STARS:
        raise RuntimeError(f"Only accepted {len(accepted)}/{TARGET_STARS} Southern stars!")

    # Compute exact metrics & unique URLs
    all_urls: set[str] = set()
    for c in accepted:
        for sc in c["scans"]:
            if sc.get("layout") == "PER_NODE_PAIR_2X512":
                all_urls.add(sc["url_hi"])
                all_urls.add(sc["url_lo"])
            else:
                all_urls.add(sc["url"])

    min_sep_prior = min(
        ang_sep_arcsec(c["ra_deg"], c["dec_deg"], pr, pd)
        for c in accepted
        for _, pr, pd in prior_coords
    )
    min_sep_int = min(
        ang_sep_arcsec(accepted[i]["ra_deg"], accepted[i]["dec_deg"], accepted[j]["ra_deg"], accepted[j]["dec_deg"])
        for i in range(len(accepted))
        for j in range(i + 1, len(accepted))
    )
    assert min_sep_prior >= BEAM_EXCLUSION_ARCSEC
    assert min_sep_int >= BEAM_EXCLUSION_ARCSEC
    assert all(float(c["dec_deg"]) < 0.0 for c in accepted)

    band_counts = dict(Counter(c["band_family"] for c in accepted))
    tier_counts = dict(Counter(c["priority_tier"] for c in accepted))
    layout_counts = dict(Counter(c["layout"] for c in accepted))
    dual_cnt = sum(1 for c in accepted if c["is_dual_regime_fine_subms"])
    exo_cnt = sum(1 for c in accepted if c["is_exoplanet_host"])
    dual_exo_cnt = sum(1 for c in accepted if c["is_dual_regime_fine_subms"] and c["is_exoplanet_host"])
    pks_cnt = sum(1 for c in accepted if c["telescope"] == "Parkes")
    gbt_cnt = sum(1 for c in accepted if c["telescope"] == "GBT")
    cx_cnt = sum(1 for c in accepted if c["band_family"] in ("GBT_C", "GBT_X"))
    le10_cnt = sum(1 for c in accepted if float(c["dist_pc"]) <= 10.0)
    raw_bytes = sum(int(c["remote_bytes_total"]) for c in accepted)
    raw_px_new = len(accepted) * 6 * SLICE_T * SLICE_C

    manifest = {
        "schema": "SPOR_N66A_100STAR_1300SUBMS_422SOUTH_1000DUAL_MANIFEST_V1",
        "campaign": "SPOR_N66A_1300SUBMS_422SOUTH_1000DUAL_SUB0P50PCT_RADIO",
        "acquired_utc": datetime.now(timezone.utc).isoformat(),
        "elapsed_s": round(time.time() - t0, 2),
        "radio_only": True,
        "ram_only_streaming": True,
        "zero_forced_negatives": True,
        "stars_count": len(accepted),
        "scans_count": len(accepted) * 6,
        "unique_urls_count": len(all_urls),
        "parkes_count": pks_cnt,
        "gbt_count": gbt_cnt,
        "south_dec_lt0_count": len(accepted),
        "dual_regime_count": dual_cnt,
        "dual_exo_count": dual_exo_cnt,
        "exoplanet_hosts_count": exo_cnt,
        "cx_stars_count": cx_cnt,
        "ultra_nearby_le10pc_count": le10_cnt,
        "band_counts": band_counts,
        "tier_counts": tier_counts,
        "layout_counts": layout_counts,
        "min_sep_from_prior_1200_arcsec": round(min_sep_prior, 2),
        "min_beam_separation_arcsec": round(min_sep_int, 2),
        "dec_min_deg": round(min(float(c["dec_deg"]) for c in accepted), 4),
        "dec_max_deg": round(max(float(c["dec_deg"]) for c in accepted), 4),
        "raw_pixels_new": raw_px_new,
        "raw_pixels_cumulative_1300star": 245618442240 + raw_px_new,
        "remote_bytes_raw": raw_bytes,
        "remote_gib_raw": round(raw_bytes / (1024.0 ** 3), 3),
        "cadences": accepted,
    }
    out_man = INP66A / "n66a_100star_1300subms_422south_1000dual_manifest.json"
    out_man.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    stage0_log = {
        k: v for k, v in manifest.items() if k != "cadences"
    }
    stage0_log["skipped_count"] = len(skipped)
    stage0_log["skipped"] = skipped[:80]
    (INP66A / "stage0_n66a_log.json").write_text(json.dumps(stage0_log, indent=2) + "\n", encoding="utf-8")

    print(
        f"[N66A Stage 0 DONE] stars={len(accepted)} (Parkes={pks_cnt}, GBT={gbt_cnt}) "
        f"dual={dual_cnt} exo={exo_cnt} (dual_exo={dual_exo_cnt}) <=10pc={le10_cnt} "
        f"bands={band_counts} layouts={layout_counts} dec=[{manifest['dec_min_deg']}, {manifest['dec_max_deg']}] "
        f"min_sep={min_sep_int:.1f}\"/{min_sep_prior:.1f}\" urls={len(all_urls)} raw={manifest['remote_gib_raw']:.2f} GiB in {manifest['elapsed_s']:.1f}s",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
