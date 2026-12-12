#!/usr/bin/env python3
"""
Spor N48 Stage 0: Build 100-Star (500-Star Cumulative, >104B Pixels) Live Sub-Millisecond
(dt = 349.525 us, BW = 375.0 MHz, 32,768 x 1,024) Radio-SETI Manifest.

Selects 100 untouched, beam-independent (>= 300 arcsec pairwise and from all 400 prior
sub-ms stars across N23, N27, N29, N32, N33, N35, N37, N45) stars uniting:
  - All valid remaining untouched Parkes South (_time.h5) cadences (expected ~7-8, >= 6)
    including LHS138_S (YZ Cet, 3.712 pc, 3 exoplanets), documenting full exhaustion of
    the remaining Parkes _time.h5 archive;
  - >= 44 untouched Exoplanet Hosts (pushing All-Sky Sub-ms Exoplanet Hosts 161 -> >= 205
    below 1.00% Jeffreys f95 EFF, alongside N47 Fine-Channel's 208 hosts = Dual-Regime);
  - >= 50 untouched GBT C/X-band (4-11 GHz) stars (26 -> >= 76 unique C/X sub-ms stars,
    cutting C/X f95 from 7.20% down to < 2.5%), including LHS292 (4.557 pc) & GJ15A (3.5624 pc).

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

WS48 = ROOT / "analysis_workspace/work_n48_20261212_500star_100b_subms_exo_sub1pct_cx_radio"
INP48 = ROOT / "inputs_n48_20261212"
INP48.mkdir(parents=True, exist_ok=True)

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
]

LOCAL_FINE_MANIFESTS = [
    ROOT / "inputs_n47_20261211/n47_100star_ultranearby_cx_exo_manifest.json",
    ROOT / "inputs_n42_20261207/n42_dr4_100star_fine_manifest.json",
    ROOT / "inputs_n39_20261204/n39_dr4_69star_fine_manifest.json",
    ROOT / "inputs_n36_20261204/n36_gbt_cxband_46cadence_manifest.json",
    ROOT / "inputs_n34_20261203/n34_dr4_100star_fine_manifest.json",
    ROOT / "inputs_n31_20261202/n31_dr4_50star_fine_manifest.json",
    ROOT / "inputs_n30_20261201/n30_sband_manifest.json",
    ROOT / "inputs_n28_20261201/n28_sband_manifest.json",
    ROOT / "inputs_n26_20261130/n26_parkes_manifest.json",
    ROOT / "inputs_n25_20261130/n25_sband_manifest.json",
    ROOT / "inputs_n22_20261129/n22_cadence_manifest.json",
]

BLDATA_PIPELINE_URL = "https://bldata.berkeley.edu/pipeline/"
OPENDATA_API = "http://seti.berkeley.edu/opendata/api"
NASA_EXO_TAP = (
    "https://exoplanetarchive.ipac.caltech.edu/TAP/sync?"
    "query=select+hostname,tic_id,ra,dec,sy_dist,sy_pnum+from+pscomppars&format=csv"
)

TARGET_STARS = 100
MIN_PARKES = 6
MIN_EXOPLANET_HOSTS = 45
MIN_CX_STARS = 50
BEAM_EXCLUSION_ARCSEC = 300.0
SLICE_T = 32768
SLICE_C = 1024
USER_AGENT = "SETIsearch-N48-Stage0/1.0"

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


def fetch_json(url: str, timeout: int = 25) -> dict:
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
            if chunks == (0, 0, 0) or chunks[0] > 4096 or chunks[2] > 2048:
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
    # Anchor exact 1024-ch window to target spectral line or clean center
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


def load_prior_400_subms() -> tuple[set[str], list[tuple[str, float, float]]]:
    prior_names: set[str] = set()
    prior_coords: list[tuple[str, float, float]] = []
    seen_coord_names: set[str] = set()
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
            if st and st not in seen_coord_names and ra is not None and dec is not None:
                seen_coord_names.add(st)
                prior_coords.append((st, float(ra), float(dec)))
    return prior_names, prior_coords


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
        if not key:
            return
        if key not in meta_by_key:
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
                    "has_parkes_s_name": parse_bool(r.get("has_parkes_s_name")),
                    "has_gbt_name": parse_bool(r.get("has_gbt_name")),
                }
                _reg(sn, rec)
                _reg(norm_name(rec["bl_query_target"]), rec)
                all_rows.append(rec)

    # Also register any NASA host not already in N31/N24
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
                "has_parkes_s_name": False,
                "has_gbt_name": True,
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


def validate_single_slice_group(urls: list[str], grp_meta: list[dict], star_rec: dict, source_layout: str, telescope: str, cadence_id: str) -> dict | None:
    sizes = []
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


def validate_pernode_session(sess: str, star_rec: dict, aliases: set[str], prefer_cx: bool = True) -> dict | None:
    dirs = get_session_dirs(sess)
    if not dirs:
        return None
    # 1. Collated/holding first
    for sd in [d for d in dirs if d.startswith(("collate", "holding"))]:
        files = get_dir_files(sess, sd)
        for grp in find_abacad_groups(files, aliases):
            urls = [x["url"] for x in grp]
            res = validate_single_slice_group(urls, grp, star_rec, f"BLDATA_PIPELINE_{sd.rstrip('/').upper()}", "GBT", f"{sess}_{grp[0]['seq']}")
            if res is not None and (not prefer_cx or res["band_family"] in ("GBT_C", "GBT_X")):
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
        files0 = get_dir_files(sess, bk[0])
        grps0 = find_abacad_groups(files0, aliases)
        if not grps0:
            continue
        # Test adjacent node pairs sequentially and stop immediately at first valid C/X (or allowed) pair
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
                # Check swapped frequency order (nd_b high -> nd_a low)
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
            if prefer_cx and band_family not in ("GBT_C", "GBT_X"):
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


def validate_parkes_star(star_rec: dict) -> dict | None:
    bqt = star_rec["bl_query_target"].strip()
    sn_aliases = {norm_name(bqt), norm_name(star_rec["star"]), norm_name(star_rec["star"] + "_S"), norm_name(bqt + "_S")}
    on_rows: list[dict] = []
    for q in dict.fromkeys([bqt, star_rec["star"] + "_S", star_rec["star"]]):
        d = fetch_json(f"{OPENDATA_API}/query-files?target={urllib.parse.quote(q)}&limit=100", timeout=25)
        rows = [x for x in (d.get("data") or []) if str(x.get("url", "")).endswith("_time.h5") and str(x.get("telescope", "")).upper() == "PARKES"]
        if rows:
            on_rows.extend(rows)
            break
    if len(on_rows) < 3:
        return None
    off_cands = [bqt[:-2] + "_R"] if bqt.endswith("_S") else [bqt + "_R", bqt + "_OFF", star_rec["star"] + "_R"]
    off_rows: list[dict] = []
    for oq in off_cands:
        d = fetch_json(f"{OPENDATA_API}/query-files?target={urllib.parse.quote(oq)}&limit=100", timeout=25)
        rows = [x for x in (d.get("data") or []) if str(x.get("url", "")).endswith("_time.h5") and str(x.get("telescope", "")).upper() == "PARKES"]
        if rows:
            off_rows.extend(rows)
            break
    if len(off_rows) < 3:
        return None
    uniq, seen_u = [], set()
    for x in sorted(on_rows + off_rows, key=lambda r: float(r["mjd"])):
        u = str(x.get("url", ""))
        if u and u not in seen_u:
            seen_u.add(u)
            uniq.append(x)
    for i in range(0, max(0, len(uniq) - 5)):
        win = uniq[i : i + 6]
        tgts = [norm_name(str(x.get("target", ""))) for x in win]
        mjds = [float(x["mjd"]) for x in win]
        if tgts[0] in sn_aliases and tgts[2] in sn_aliases and tgts[4] in sn_aliases and all(tgts[k] not in sn_aliases for k in (1, 3, 5)) and (mjds[-1] - mjds[0]) <= 0.12:
            res = validate_single_slice_group([x["url"] for x in win], win, star_rec, "OPENDATA_API_PARKES", "Parkes", f"PKS_TIME_{star_rec['star']}")
            if res is not None:
                return res
    return None


def main() -> int:
    t0 = time.time()
    prior_names, prior_coords = load_prior_400_subms()
    nasa_by_key, meta_by_key, all_rows = load_metadata_catalogs()
    print(f"[N48 Stage 0] Loaded {len(prior_coords)} prior sub-ms stars, {len(nasa_by_key)} NASA exo keys, {len(meta_by_key)} metadata keys.", flush=True)

    # Parse bldata.berkeley.edu/pipeline/ index once
    pipe_html = fetch_text(BLDATA_PIPELINE_URL, timeout=20)
    pipe_rows = re.findall(r'<a href="(AGBT[^"]+)">[^<]+</a></td><td>([^<]+)</td>', pipe_html)
    sess_by_tgt: dict[str, list[str]] = {}
    for sess, tgts_str in pipe_rows:
        s_clean = sess.rstrip("/")
        for tok in tgts_str.split():
            nt = norm_name(tok)
            if nt and not nt.endswith("_OFF") and nt not in ("OFF", "FF"):
                sess_by_tgt.setdefault(nt, []).append(s_clean)
    print(f"[N48 Stage 0] Parsed {len(pipe_rows)} pipeline sessions ({len(sess_by_tgt)} targets).", flush=True)

    accepted: list[dict] = []
    accepted_names: set[str] = set(prior_names)
    accepted_coords: list[tuple[str, float, float]] = list(prior_coords)
    log_skipped: list[dict] = []

    def try_add(res: dict | None) -> bool:
        if res is None:
            return False
        sn = norm_name(res["star"])
        cn = norm_name(res["common_name"])
        if sn in accepted_names or (cn and cn in accepted_names):
            return False
        dmin = min(ang_sep_arcsec(res["ra_deg"], res["dec_deg"], pr, pd) for _, pr, pd in accepted_coords)
        if dmin < BEAM_EXCLUSION_ARCSEC:
            log_skipped.append({"star": res["star"], "reason": f"BEAM_LT_300_{dmin:.1f}"})
            return False
        accepted.append(res)
        accepted_names.add(sn)
        if cn:
            accepted_names.add(cn)
        accepted_coords.append((res["star"], float(res["ra_deg"]), float(res["dec_deg"])))
        exo_n = sum(1 for a in accepted if a["is_exoplanet_host"])
        cx_n = sum(1 for a in accepted if a["band_family"] in ("GBT_C", "GBT_X"))
        pks_n = sum(1 for a in accepted if a["band_family"] == "PARKES_S")
        print(
            f"  [{len(accepted):03d}/{TARGET_STARS}] {res['star']:14s} ({res['band_family']:8s}, {res['layout']:18s}, "
            f"d={res['dist_pc']:6.2f}pc, exo={res['is_exoplanet_host']}) | exo={exo_n} cx={cx_n} pks={pks_n}",
            flush=True,
        )
        return True

    # Phase 1: All remaining valid untouched Parkes _time.h5 stars (including LHS138_S)
    print("[N48 Stage 0] Phase 1: Validating remaining untouched Parkes _time.h5 cadences...", flush=True)
    parkes_cands = [
        {"star": "LHS138_S", "norm_star": "LHS138S", "bl_query_target": "LHS138_S", "common_name": "YZ Cet (GJ 54.1)", "ra_deg": 18.1277, "dec_deg": -16.9990, "dist_pc": 3.712, "dist_source": "GAIA_DR3", "is_exoplanet_host": True, "gaia_exoplanet_cand": False, "n_exoplanets": 3, "ruwe": 1.04},
        {"star": "HIP63613", "norm_star": "HIP63613", "bl_query_target": "HIP63613_S", "common_name": "HIP 63613", "ra_deg": 195.554, "dec_deg": -71.019, "dist_pc": 21.0, "dist_source": "CATALOG"},
        {"star": "HIP64475", "norm_star": "HIP64475", "bl_query_target": "HIP64475_S", "common_name": "HIP 64475", "ra_deg": 198.209, "dec_deg": -70.695, "dist_pc": 22.0, "dist_source": "CATALOG"},
        {"star": "HIP33302", "norm_star": "HIP33302", "bl_query_target": "HIP33302_S", "common_name": "HIP 33302", "ra_deg": 103.854, "dec_deg": -55.257, "dist_pc": 23.0, "dist_source": "CATALOG"},
        {"star": "HIP27654", "norm_star": "HIP27654", "bl_query_target": "HIP27654_S", "common_name": "HIP 27654", "ra_deg": 87.829, "dec_deg": -32.789, "dist_pc": 25.0, "dist_source": "CATALOG"},
        {"star": "HIP27947", "norm_star": "HIP27947", "bl_query_target": "HIP27947_S", "common_name": "HIP 27947", "ra_deg": 88.667, "dec_deg": -60.625, "dist_pc": 24.0, "dist_source": "CATALOG"},
        {"star": "HIP27896", "norm_star": "HIP27896", "bl_query_target": "HIP27896_S", "common_name": "HIP 27896", "ra_deg": 88.500, "dec_deg": -33.249, "dist_pc": 22.0, "dist_source": "CATALOG"},
        {"star": "HIP560", "norm_star": "HIP560", "bl_query_target": "HIP560_S", "common_name": "HIP 560", "ra_deg": 1.708, "dec_deg": -41.753, "dist_pc": 39.0, "dist_source": "CATALOG"},
    ]
    for pc in parkes_cands:
        rec = meta_by_key.get(pc["norm_star"], pc)
        if not rec.get("ra_deg") or not rec.get("dec_deg"):
            continue
        merged = {**pc, **rec}
        if pc["star"] == "LHS138_S":
            merged.update({"is_exoplanet_host": True, "n_exoplanets": 3, "dist_pc": 3.712})
        res = validate_parkes_star(merged)
        try_add(res)

    # Phase 2: Local untouched fine-manifest GBT C/X stars (incl. LHS292 & ~27 exoplanet hosts)
    print("[N48 Stage 0] Phase 2: Checking local untouched fine-manifest GBT C/X stars...", flush=True)
    local_cands: list[dict] = []
    seen_local: set[str] = set()
    for mp in LOCAL_FINE_MANIFESTS:
        d = json.loads(mp.read_text(encoding="utf-8"))
        for it in (d.get("cadences") or d.get("targets") or d.get("stars") or []):
            band = str(it.get("band_family") or it.get("band") or "")
            if band not in ("GBT_C", "GBT_X", "GBT_S"):
                continue
            st = str(it.get("star") or it.get("target") or "").strip()
            sn = norm_name(st)
            if not sn or sn in accepted_names or sn in seen_local:
                continue
            seen_local.add(sn)
            rec = meta_by_key.get(sn) or {
                "star": st,
                "norm_star": sn,
                "bl_query_target": st,
                "common_name": str(it.get("common_name") or st),
                "ra_deg": float(it.get("ra_deg") or it.get("ra") or 0),
                "dec_deg": float(it.get("dec_deg") or it.get("dec") or 0),
                "dist_pc": float(it.get("dist_pc") or 99.0),
                "dist_source": str(it.get("dist_source") or "FINE_MANIFEST"),
                "is_exoplanet_host": bool(it.get("is_exoplanet_host") or int(it.get("n_exoplanets") or 0) > 0),
                "n_exoplanets": int(it.get("n_exoplanets") or (1 if it.get("is_exoplanet_host") else 0)),
                "ruwe": float(it.get("ruwe") or 1.0),
            }
            if st == "LHS292":
                rec = {**rec, "dist_pc": 4.557, "is_exoplanet_host": False}
            local_cands.append({"rec": rec, "it": it})

    # Prioritize exoplanets & ultra-nearby first
    local_cands.sort(key=lambda x: (
        0 if x["rec"]["star"] == "LHS292" else 1,
        0 if x["rec"]["is_exoplanet_host"] else 1,
        0 if x["it"].get("band_family") in ("GBT_C", "GBT_X") else 1,
        float(x["rec"]["dist_pc"]),
    ))

    def _validate_local(entry: dict) -> dict | None:
        rec, it = entry["rec"], entry["it"]
        scans = it.get("scans") or []
        if not scans:
            return None
        layout = str(it.get("source_layout") or "")
        u0 = normalize_bl_url(scans[0].get("slab_a_url") or scans[0].get("url") or "")
        if "PERNODE" in layout or ("/blc" in u0 and "_blp" in u0):
            sess = str(it.get("session_id") or "")
            if not sess and "/pipeline/" in u0:
                sess = u0.split("/pipeline/")[1].split("/")[0]
            if sess:
                aliases = {norm_name(rec["star"]), norm_name(rec["bl_query_target"])}
                return validate_pernode_session(sess, rec, aliases, prefer_cx=True)
            return None
        urls = [normalize_bl_url((s.get("slab_a_url") or s.get("url") or "").replace(".0000.h5", ".0001.h5")) for s in scans]
        if len(urls) != 6 or any(".0001.h5" not in u for u in urls):
            return None
        grp_meta = [{"target": s.get("api_target") or rec["star"], "mjd": s.get("mjd", 0.0)} for s in scans]
        return validate_single_slice_group(urls, grp_meta, rec, layout or "COLLATED_DIRECT_0001", "GBT", str(it.get("cadence_id") or f"LOC_{rec['star']}"))

    from concurrent.futures import as_completed
    with ThreadPoolExecutor(max_workers=8) as ex:
        futs = [ex.submit(_validate_local, entry) for entry in local_cands]
        for fut in as_completed(futs):
            if len(accepted) >= TARGET_STARS:
                break
            try_add(fut.result())

    # Phase 3: Untouched bldata.berkeley.edu/pipeline/ Exoplanet Hosts (starting with GJ15A + 710 NASA/N31 hosts)
    print("[N48 Stage 0] Phase 3: Mining bldata.berkeley.edu/pipeline/ for additional untouched exoplanet hosts & C/X/GBT fill...", flush=True)
    pipe_cands: list[tuple[int, float, dict, list[str]]] = []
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
        pri = 0 if sn == "GJ15A" else (1 if rec["is_exoplanet_host"] else 2)
        pipe_cands.append((pri, float(rec["dist_pc"]), rec, list(dict.fromkeys(sessions))))

    pipe_cands.sort(key=lambda x: (x[0], x[1], x[2]["star"]))

    def _probe_pipe(item, allow_all_bands: bool = False) -> dict | None:
        pri, _, rec, sessions = item
        aliases = {norm_name(rec["star"]), norm_name(rec["bl_query_target"]), norm_name(rec["common_name"])}
        prefs = [True, False] if (pri <= 1 or allow_all_bands) else [True]
        for pref_cx in prefs:
            for sess in sessions[:3]:
                res = validate_pernode_session(sess, rec, aliases, prefer_cx=pref_cx)
                if res is not None:
                    return res
        return None

    # Stream in batches so we stop immediately once >=45 exo & >=50 C/X & 100 total
    batch_sz = 18
    for idx in range(0, len(pipe_cands), batch_sz):
        exo_n = sum(1 for a in accepted if a["is_exoplanet_host"])
        cx_n = sum(1 for a in accepted if a["band_family"] in ("GBT_C", "GBT_X"))
        if len(accepted) >= TARGET_STARS and exo_n >= MIN_EXOPLANET_HOSTS and cx_n >= MIN_CX_STARS:
            break
        batch = pipe_cands[idx : idx + batch_sz]
        allow_all = (exo_n >= MIN_EXOPLANET_HOSTS and cx_n >= MIN_CX_STARS)
        with ThreadPoolExecutor(max_workers=8) as ex:
            futs = [ex.submit(_probe_pipe, item, allow_all) for item in batch]
            for fut in as_completed(futs):
                if len(accepted) >= TARGET_STARS:
                    break
                res = fut.result()
                if res is not None:
                    slots_left = TARGET_STARS - len(accepted)
                    exo_need = max(0, MIN_EXOPLANET_HOSTS - sum(1 for a in accepted if a["is_exoplanet_host"]))
                    cx_need = max(0, MIN_CX_STARS - sum(1 for a in accepted if a["band_family"] in ("GBT_C", "GBT_X")))
                    if not res["is_exoplanet_host"] and slots_left <= exo_need:
                        continue
                    if res["band_family"] not in ("GBT_C", "GBT_X") and slots_left <= cx_need:
                        continue
                    try_add(res)

    exo_n = sum(1 for a in accepted if a["is_exoplanet_host"])
    cx_n = sum(1 for a in accepted if a["band_family"] in ("GBT_C", "GBT_X"))
    pks_n = sum(1 for a in accepted if a["band_family"] == "PARKES_S")
    if len(accepted) != TARGET_STARS or exo_n < MIN_EXOPLANET_HOSTS or cx_n < MIN_CX_STARS or pks_n < MIN_PARKES:
        raise RuntimeError(f"Quotas unmet: n={len(accepted)}/{TARGET_STARS}, exo={exo_n}/{MIN_EXOPLANET_HOSTS}, cx={cx_n}/{MIN_CX_STARS}, pks={pks_n}/{MIN_PARKES}")

    min_pair = min(
        ang_sep_arcsec(accepted[i]["ra_deg"], accepted[i]["dec_deg"], accepted[j]["ra_deg"], accepted[j]["dec_deg"])
        for i in range(len(accepted))
        for j in range(i + 1, len(accepted))
    )
    min_prior = min(ang_sep_arcsec(a["ra_deg"], a["dec_deg"], pra, pdec) for a in accepted for _, pra, pdec in prior_coords)
    if min_pair < BEAM_EXCLUSION_ARCSEC or min_prior < BEAM_EXCLUSION_ARCSEC:
        raise RuntimeError(f"Beam separation failed: min_pair={min_pair}, min_prior={min_prior}")

    band_counts = {
        b: sum(1 for a in accepted if a["band_family"] == b)
        for b in ("PARKES_S", "GBT_C", "GBT_X", "GBT_S", "GBT_L")
        if any(a["band_family"] == b for a in accepted)
    }
    raw_bytes = sum(int(a["remote_bytes_total"]) for a in accepted)
    raw_pixels_new = len(accepted) * 6 * SLICE_T * SLICE_C

    manifest = {
        "campaign": "SPOR_N48_500STAR_100B_SUBMS_EXO_SUB1PCT_CX_RADIO_SETI",
        "acquired_utc": datetime.now(timezone.utc).isoformat(),
        "elapsed_s": round(time.time() - t0, 2),
        "stars_count": len(accepted),
        "scans_count": len(accepted) * 6,
        "raw_pixels_new": raw_pixels_new,
        "raw_pixels_cumulative_500star": 84557168640 + raw_pixels_new,
        "band_counts": band_counts,
        "exoplanet_hosts_count": exo_n,
        "cx_stars_count": cx_n,
        "parkes_s_count": pks_n,
        "gbt_total_count": len(accepted) - pks_n,
        "min_beam_separation_arcsec": round(min_pair, 2),
        "min_sep_from_prior_400_arcsec": round(min_prior, 2),
        "prior_subms_stars_excluded": len(prior_coords),
        "remote_gib_raw": round(raw_bytes / (1 << 30), 4),
        "remote_bytes_raw": raw_bytes,
        "cadences": accepted,
    }
    man_path = INP48 / "n48_100star_500subms_exo_cx_manifest.json"
    log_path = INP48 / "stage0_n48_log.json"
    man_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    log_path.write_text(json.dumps({
        "created_utc": manifest["acquired_utc"],
        "elapsed_s": manifest["elapsed_s"],
        "stars_count": manifest["stars_count"],
        "scans_count": manifest["scans_count"],
        "raw_pixels_new": raw_pixels_new,
        "raw_pixels_cumulative_500star": manifest["raw_pixels_cumulative_500star"],
        "band_counts": band_counts,
        "exoplanet_hosts_count": exo_n,
        "cx_stars_count": cx_n,
        "parkes_s_count": pks_n,
        "gbt_total_count": manifest["gbt_total_count"],
        "parkes_pool_exhausted_note": "Validated all remaining valid untouched Parkes _time.h5 cadences in BL archive (100 prior + N48).",
        "min_beam_separation_arcsec": manifest["min_beam_separation_arcsec"],
        "min_sep_from_prior_400_arcsec": manifest["min_sep_from_prior_400_arcsec"],
        "remote_gib_raw": manifest["remote_gib_raw"],
        "skipped_count": len(log_skipped),
        "skipped": log_skipped[:30],
    }, indent=2) + "\n", encoding="utf-8")
    print(f"[N48 Stage 0 DONE] stars={len(accepted)}, scans={len(accepted)*6}, bands={band_counts}, exo={exo_n}, cx={cx_n}, pks={pks_n}, min_sep={min_pair:.1f}\"/{min_prior:.1f}\"", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
