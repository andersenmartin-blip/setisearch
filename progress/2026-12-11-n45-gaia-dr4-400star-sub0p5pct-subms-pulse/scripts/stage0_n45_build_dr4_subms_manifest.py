#!/usr/bin/env python3
"""Stage 0 for Spor N45: Build & lock 124-Star Gaia DR4 All-Sky Sub-ms Manifest.

Selects 124 beam-independent (>= 300" from all 276 prior N23+N27+N29+N32+N33+N35+N37
sub-ms stars and each other), sub-ms-untouched targets with exact telescope quotas:
  - 25 South Parkes 64m (_time.h5 S-band, SEFD=40 Jy) -> 100 Parkes South (< 2.0% f95)
  - 99 North GBT 100m (.0001.h5 L/S-band, SEFD=10 Jy) -> 300 GBT North (< 0.65% f95)
bringing the All-Sky Sub-ms Census to 400 stars (300 GBT + 100 Parkes, 2,520 scans,
84,557,168,640 raw pixels) to break SUB-0.50% Jeffreys f95.
"""
from __future__ import annotations

import os
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")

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
from concurrent.futures import ProcessPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

_orig_getaddrinfo = socket.getaddrinfo


def _ipv4_only(*a, **k):
    res = _orig_getaddrinfo(*a, **k)
    return [r for r in res if r[0] == socket.AF_INET] or res


socket.getaddrinfo = _ipv4_only

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
WS45 = ROOT / "analysis_workspace/work_n45_20261211_gaia_dr4_400star_sub0p5pct_subms_pulse"
INP45 = ROOT / "inputs_n45_20261211"

PRIOR_SUBMS_MANIFESTS = [
    ROOT / "inputs_n23_20261130/n23_subms_manifest.json",
    ROOT / "inputs_n27_20261130/n27_parkes_subms_manifest.json",
    ROOT / "inputs_n29_20261201/n29_gbt_subms_manifest.json",
    ROOT / "inputs_n32_20261203/n32_dr4_50star_subms_manifest.json",
    ROOT / "inputs_n33_20261203/n33_dr4_50star_subms_manifest.json",
    ROOT / "inputs_n35_20261203/n35_dr4_50star_subms_manifest.json",
    ROOT / "inputs_n37_20261204/n37_gbt_cxband_46cadence_subms_manifest.json",
]

FINE_MANIFESTS = [
    ROOT / "inputs_n42_20261207/n42_dr4_100star_fine_manifest.json",
    ROOT / "inputs_n39_20261204/n39_dr4_69star_fine_manifest.json",
    ROOT / "inputs_n34_20261203/n34_dr4_100star_fine_manifest.json",
    ROOT / "inputs_n31_20261202/n31_dr4_50star_fine_manifest.json",
    ROOT / "inputs_n30_20261201/n30_sband_manifest.json",
    ROOT / "inputs_n28_20261201/n28_sband_manifest.json",
    ROOT / "inputs_n26_20261130/n26_parkes_manifest.json",
    ROOT / "inputs_n25_20261130/n25_sband_manifest.json",
    ROOT / "inputs_n22_20261129/n22_cadence_manifest.json",
    ROOT / "inputs_n13_20261128/n13_waterhole_manifest.json",
    ROOT / "inputs_n11a_20261128/n11a_waterhole_manifest.json",
]

N24_PREINDEX = ROOT / "analysis_workspace/work_n24_20261130_gaia_dr4_bl_radio_readiness/results/N24_PREINDEXED_PRIORITY_RADIO.csv"
N31_RANKED = ROOT / "analysis_workspace/work_n31_20261202_gaia_dr4_day0_bl_crossmatch/results/N31_LIVE_DR4_RANKED_TARGETS.csv"
N24_MASTER = ROOT / "analysis_workspace/work_n24_20261130_gaia_dr4_bl_radio_readiness/results/N24_BL_MASTER_GAIA_CATALOG.csv"
PYDEPS_N10 = ROOT / "analysis_workspace/work_n10_20261127_bl_radio_blindspot_abacad/pydeps"
if str(PYDEPS_N10) not in sys.path:
    sys.path.insert(0, str(PYDEPS_N10))

import hdf5plugin  # noqa: E402,F401
import h5py  # noqa: E402

TARGET_TOTAL_STARS = 124
PARKES_SOUTH_QUOTA = 25
GBT_QUOTA = 99
BEAM_EXCLUSION_ARCSEC = 300.0
SLICE_T = 32768
SLICE_C0 = 512
SLICE_C1 = 1536

PREINDEX_SUBMS_CID: dict[str, str] = {}
FINE_GBT_BY_STAR: dict[str, dict] = {}
FINE_PARKES_BY_STAR: dict[str, dict] = {}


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


def infer_sp_class(sp_type: str, bp_rp: float) -> tuple[str, str]:
    st = str(sp_type or "").strip()
    if st:
        c = st[0].upper()
        if c in ("O", "B", "A", "F", "G", "K", "M", "L", "T", "D"):
            return st, c
    if bp_rp > 0.0:
        if bp_rp < 0.35:
            return "A/F (Gaia)", "F"
        if bp_rp < 0.72:
            return "F/G (Gaia)", "F"
        if bp_rp < 1.05:
            return "G (Gaia)", "G"
        if bp_rp < 1.85:
            return "K (Gaia)", "K"
        return "M (Gaia)", "M"
    return "FGKM", "G"


def ang_sep_arcsec(ra1: float, dec1: float, ra2: float, dec2: float) -> float:
    r1, d1, r2, d2 = map(math.radians, (ra1, dec1, ra2, dec2))
    cos_a = math.sin(d1) * math.sin(d2) + math.cos(d1) * math.cos(d2) * math.cos(r1 - r2)
    cos_a = max(-1.0, min(1.0, cos_a))
    return math.degrees(math.acos(cos_a)) * 3600.0


class KeepAliveRangeFile(io.RawIOBase):
    """Persistent HTTP/HTTPS Keep-Alive file-like reader for HDF5 header verification."""

    def __init__(self, url: str, timeout: int = 30) -> None:
        p = urllib.parse.urlparse(url)
        self.scheme = p.scheme or "https"
        self.host = p.netloc
        self.path = p.path + ("?" + p.query if p.query else "")
        self.timeout = timeout
        self.conn = None
        for att in range(1, 4):
            try:
                self.conn = self._make_conn()
                self.conn.request("HEAD", self.path, headers={"User-Agent": "SETIsearch-N45-Stage0/1.0"})
                r = self.conn.getresponse()
                r.read()
                if r.status != 200:
                    raise IOError(f"HEAD HTTP {r.status} on {url}")
                ar = str(r.getheader("Accept-Ranges") or "").lower()
                if "bytes" not in ar:
                    raise IOError(f"Accept-Ranges={ar!r} missing bytes on {url}")
                self.size = int(r.getheader("Content-Length") or 0)
                break
            except Exception:
                try:
                    if self.conn is not None:
                        self.conn.close()
                except Exception:
                    pass
                self.conn = None
                if att == 3:
                    raise
                time.sleep(0.5 * att)
        self.pos = 0
        self.bytes_read = 0
        self.n_reqs = 0
        self._cache: dict[int, bytes] = {}
        self.block_sz = 262144

    def _make_conn(self):
        if self.scheme == "http":
            return http.client.HTTPConnection(self.host, timeout=self.timeout)
        return http.client.HTTPSConnection(self.host, timeout=self.timeout)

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
                    headers={"Range": f"bytes={lo}-{hi}", "User-Agent": "SETIsearch-N45-Stage0/1.0"},
                )
                r = self.conn.getresponse()
                buf = r.read()
                if r.status not in (200, 206):
                    raise IOError(f"HTTP {r.status}")
                self.bytes_read += len(buf)
                self.n_reqs += 1
                return buf
            except Exception:
                try:
                    if self.conn is not None:
                        self.conn.close()
                except Exception:
                    pass
                self.conn = None
                time.sleep(0.5 * att)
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
        try:
            if self.conn is not None:
                self.conn.close()
        except Exception:
            pass
        self.conn = None
        super().close()


_DIRECT_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def normalize_bl_url(u: str) -> str:
    s = str(u or "").strip()
    if s.startswith("http://bldata.berkeley.edu"):
        return "https://" + s[len("http://"):]
    return s


def fetch_json(url: str, timeout: int = 30) -> dict:
    for att in range(1, 4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "SETIsearch-N45-Stage0/1.0"})
            with _DIRECT_OPENER.open(req, timeout=timeout) as r:
                return json.loads(r.read().decode("utf-8", "replace"))
        except Exception:
            if att == 3:
                return {"data": []}
            time.sleep(0.6 * att)
    return {"data": []}


def head_check(url: str, min_bytes: int = 400_000_000) -> tuple[bool, int]:
    p = urllib.parse.urlparse(url)
    for att in range(1, 4):
        conn = None
        try:
            conn = (
                http.client.HTTPSConnection(p.netloc, timeout=20)
                if p.scheme == "https"
                else http.client.HTTPConnection(p.netloc, timeout=20)
            )
            conn.request("HEAD", p.path, headers={"User-Agent": "SETIsearch-N45-Stage0/1.0"})
            r = conn.getresponse()
            r.read()
            ok = (r.status == 200) and ("bytes" in str(r.getheader("Accept-Ranges") or "").lower())
            clen = int(r.getheader("Content-Length") or 0)
            return ok and clen >= min_bytes, clen
        except Exception:
            time.sleep(0.5 * att)
        finally:
            if conn is not None:
                try:
                    conn.close()
                except Exception:
                    pass
    return False, 0


def _build_cadence_payload(
    scans_raw: list[dict],
    cand: dict,
    cid: str,
    telescope: str,
    band: str,
    hemisphere: str,
    sefd_jy: float,
    roles: list[str],
    min_bytes: int,
) -> dict | None:
    scans_raw = sorted(scans_raw, key=lambda x: float(x["mjd"]))
    if len(scans_raw) != 6:
        return None
    sn_aliases = {
        norm_name(cand["bl_query_target"]),
        norm_name(cand["star"]),
        norm_name(str(cand["star"]) + "_S"),
        norm_name(str(cand["bl_query_target"]) + "_S"),
    }
    tgts = [norm_name(str(x.get("target", ""))) for x in scans_raw]
    if not (tgts[0] in sn_aliases and tgts[2] in sn_aliases and tgts[4] in sn_aliases):
        return None
    if any(tgts[i] in sn_aliases for i in (1, 3, 5)):
        return None
    mjds = [float(x["mjd"]) for x in scans_raw]
    if (mjds[-1] - mjds[0]) > 0.12 or len(set(round(m, 8) for m in mjds)) != 6:
        return None
    cfs = [parse_float(x.get("center_freq"), 0.0) for x in scans_raw]
    if max(cfs) - min(cfs) > 2.5:
        return None
    urls = [normalize_bl_url(x["url"]) for x in scans_raw]
    if len(set(urls)) != 6:
        return None

    head_sizes = []
    for u in urls:
        ok_h, clen = head_check(u, min_bytes=min_bytes)
        if not ok_h:
            return None
        head_sizes.append(clen)

    rf = None
    try:
        rf = KeepAliveRangeFile(urls[0], timeout=30)
        with h5py.File(rf, "r") as hf:
            ds = hf["data"]
            at = dict(ds.attrs)
            fch1 = float(at["fch1"])
            foff = float(at["foff"])
            tsamp = float(at["tsamp"])
            shape = tuple(int(v) for v in ds.shape)
            chunks = tuple(int(v) for v in (ds.chunks or (0, 0, 0)))
            dtype_str = str(ds.dtype)
        if not (0.00033 <= tsamp <= 0.00037 and shape[0] >= SLICE_T and shape[2] >= SLICE_C1):
            return None
        if not (0.35 <= abs(foff) <= 0.38):
            return None
        if chunks != (2048, 1, 512):
            return None
    except Exception:
        return None
    finally:
        if rf is not None:
            try:
                rf.close()
            except Exception:
                pass

    f_a = fch1 + foff * SLICE_C0
    f_b = fch1 + foff * (SLICE_C1 - 1)
    f_lo, f_hi = min(f_a, f_b), max(f_a, f_b)
    f_mid = 0.5 * (f_lo + f_hi)
    if telescope.upper() == "GBT":
        band = "L-band" if f_lo < 1800.0 else "S-band"
    else:
        band = "S-band"

    scan_objs = []
    for idx, x in enumerate(scans_raw):
        u = urls[idx]
        cf_val = float(x["center_freq"])
        if abs(cf_val - f_mid) > 400.0:
            cf_val = round(f_mid, 4)
        scan_objs.append({
            "role": roles[idx],
            "scan_idx": idx,
            "on_off": "ON" if idx in (0, 2, 4) else "OFF",
            "api_target": str(x["target"]),
            "mjd": float(x["mjd"]),
            "ra_deg": parse_float(x.get("ra"), cand["ra_deg"]),
            "dec_deg": parse_float(x.get("decl"), cand["dec_deg"]),
            "center_freq_mhz": cf_val,
            "remote_bytes": int(head_sizes[idx]),
            "remote_md5": str(x.get("md5sum", "")),
            "url": u,
            "filename": u.split("/")[-1],
        })

    band_family = f"{telescope.upper()}_{band.split('-')[0].upper()}"
    return {
        "star": cand["star"],
        "bl_query_target": cand["bl_query_target"],
        "common_name": cand["common_name"],
        "dr3_source_id": cand["dr3_source_id"],
        "dr4_source_id": cand["dr4_source_id"],
        "sp_type": cand["sp_type"],
        "sp_class": cand["sp_class"],
        "telescope": telescope,
        "band": band,
        "band_family": band_family,
        "hemisphere": hemisphere,
        "sefd_jy": sefd_jy,
        "cadence_id": cid,
        "dist_pc": round(float(cand["dist_pc"]), 4),
        "dist_source": cand["dist_source"],
        "ruwe": round(float(cand["ruwe"]), 4),
        "exoplanet_host": bool(cand["exoplanet_host"]),
        "gaia_exoplanet_cand": bool(cand["gaia_exoplanet_cand"]),
        "new_exo_vs_nasa": bool(cand["new_exo_vs_nasa"]),
        "nss_any": bool(cand["nss_any"]),
        "new_vs_dr3_nss": bool(cand["new_vs_dr3_nss"]),
        "dr3_nss_any": bool(cand["dr3_nss_any"]),
        "n_exoplanets": int(cand["n_exoplanets"]),
        "etz_any_5kyr": bool(cand["etz_any_5kyr"]),
        "etz_now": bool(cand["etz_now"]),
        "priority_tier": cand["priority_tier"],
        "covered_fine_prior": bool(cand["covered_fine_prior"]),
        "ra_deg": round(float(cand["ra_deg"]), 6),
        "dec_deg": round(float(cand["dec_deg"]), 6),
        "slice_t": SLICE_T,
        "slice_c0": SLICE_C0,
        "slice_c1": SLICE_C1,
        "slab_f_lo_mhz": round(f_lo, 6),
        "slab_f_hi_mhz": round(f_hi, 6),
        "bw_mhz": round(abs(foff) * (SLICE_C1 - SLICE_C0), 4),
        "foff_mhz": foff,
        "tsamp_s": tsamp,
        "raw_shape": list(shape),
        "raw_dtype": dtype_str,
        "hdf5_chunks": list(chunks),
        "scans": scan_objs,
    }


def validate_gbt_subms(cand: dict, fcad: dict | None = None, pre_cid: str = "") -> dict | None:
    sn = norm_name(cand["bl_query_target"])
    hemi = "South" if cand["dec_deg"] < 0.0 else "North"
    roles = ["A1", "B1", "A2", "C1", "A3", "D1"]

    if fcad is not None:
        for suf in (".gpuspec.8.0001.h5", ".gpuspec.0001.h5"):
            scans_raw = []
            for idx, s in enumerate(fcad.get("scans", [])):
                u = str(s.get("url", ""))
                if not u.endswith(".gpuspec.0000.h5"):
                    scans_raw = []
                    break
                u_sub = u.replace(".gpuspec.0000.h5", suf)
                is_on = (idx in (0, 2, 4))
                is_l = ("L" in str(fcad.get("band_family", fcad.get("band", ""))).upper() or parse_float(fcad.get("slab_a_f_lo_mhz"), 2000.0) < 1800.0)
                scans_raw.append({
                    "target": cand["bl_query_target"] if is_on else f"{cand['bl_query_target']}_OFF",
                    "mjd": float(s["mjd"]),
                    "ra": parse_float(s.get("ra_deg"), cand["ra_deg"]),
                    "decl": parse_float(s.get("dec_deg"), cand["dec_deg"]),
                    "center_freq": 1500.0 if is_l else 2300.0,
                    "url": u_sub,
                    "md5sum": "",
                })
            if len(scans_raw) == 6:
                band_nm = "L-band" if scans_raw[0]["center_freq"] < 1800.0 else "S-band"
                res = _build_cadence_payload(scans_raw, cand, str(fcad.get("cadence_id") or "FINE_SIB"), "GBT", band_nm, hemi, 10.0, roles, 400_000_000)
                if res is not None:
                    return res

    if pre_cid:
        cd = fetch_json(f"http://seti.berkeley.edu/opendata/api/get-cadence/{pre_cid}", timeout=30)
        for f_lo_b, f_hi_b, band_nm in ((1300.0, 1750.0, "L-band"), (2000.0, 2900.0, "S-band")):
            sub = [
                x for x in cd.get("data", [])
                if str(x.get("url", "")).endswith(".0001.h5")
                and "bldata.berkeley.edu" in str(x.get("url", ""))
                and f_lo_b <= parse_float(x.get("center_freq"), 0.0) <= f_hi_b
            ]
            if len(sub) == 6:
                res = _build_cadence_payload(sub, cand, pre_cid, "GBT", band_nm, hemi, 10.0, roles, 400_000_000)
                if res is not None:
                    return res

    qt = urllib.parse.quote(cand["bl_query_target"])
    qt_off = urllib.parse.quote(f"{cand['bl_query_target']}_OFF")
    on_rows = [
        x for x in fetch_json(f"http://seti.berkeley.edu/opendata/api/query-files?target={qt}&file-types=hdf5&limit=100", timeout=30).get("data", [])
        if str(x.get("url", "")).endswith(".0001.h5") and "GBT" in str(x.get("telescope", "")).upper() and "bldata.berkeley.edu" in str(x.get("url", ""))
    ]
    if len(on_rows) < 3:
        return None
    off_rows = [
        x for x in fetch_json(f"http://seti.berkeley.edu/opendata/api/query-files?target={qt_off}&file-types=hdf5&limit=100", timeout=30).get("data", [])
        if str(x.get("url", "")).endswith(".0001.h5") and "GBT" in str(x.get("telescope", "")).upper() and "bldata.berkeley.edu" in str(x.get("url", ""))
    ]
    all_rows = on_rows + off_rows
    for f_lo_b, f_hi_b, band_nm in ((1300.0, 1750.0, "L-band"), (2000.0, 2900.0, "S-band")):
        brows = sorted(
            [x for x in all_rows if f_lo_b <= parse_float(x.get("center_freq"), 0.0) <= f_hi_b],
            key=lambda x: float(x["mjd"]),
        )
        seen_u: set[str] = set()
        uniq = []
        for x in brows:
            if x["url"] not in seen_u:
                seen_u.add(x["url"])
                uniq.append(x)
        for i in range(0, max(0, len(uniq) - 5)):
            win = uniq[i : i + 6]
            tgts = [norm_name(str(x.get("target", ""))) for x in win]
            if tgts[0] == sn and tgts[2] == sn and tgts[4] == sn and all(tgts[k] != sn for k in (1, 3, 5)):
                res = _build_cadence_payload(win, cand, f"PAIR_{cand['star']}", "GBT", band_nm, hemi, 10.0, roles, 400_000_000)
                if res is not None:
                    return res
    return None


def validate_parkes_subms(cand: dict, pcad: dict | None = None) -> dict | None:
    roles = ["S1", "R1", "S2", "R2", "S3", "R3"]
    if pcad is not None:
        scans_raw = []
        for idx, s in enumerate(pcad.get("scans", [])):
            u = str(s.get("url", ""))
            if "_fine.h5" in u and "/dl2/" in u:
                u_sub = u.replace("_fine.h5", "_time.h5")
                scans_raw.append({
                    "target": cand["bl_query_target"] if (idx in (0, 2, 4)) else f"{cand['bl_query_target']}_OFF",
                    "mjd": float(s["mjd"]),
                    "ra": parse_float(s.get("ra_deg"), cand["ra_deg"]),
                    "decl": parse_float(s.get("dec_deg"), cand["dec_deg"]),
                    "center_freq": parse_float(s.get("center_freq_mhz"), 3000.0),
                    "url": u_sub,
                    "md5sum": "",
                })
        if len(scans_raw) == 6:
            res = _build_cadence_payload(scans_raw, cand, str(pcad.get("cadence_id") or "PKS_SIB"), "Parkes", "S-band", "South", 40.0, roles, 800_000_000)
            if res is not None:
                return res

    bqt = cand["bl_query_target"].strip()
    qt = urllib.parse.quote(bqt)
    qf_raw = fetch_json(f"http://seti.berkeley.edu/opendata/api/query-files?target={qt}&limit=200", timeout=35)
    time_on = [
        x for x in qf_raw.get("data", [])
        if str(x.get("url", "")).endswith("_time.h5")
        and str(x.get("telescope", "")).upper() == "PARKES"
        and 2500.0 <= parse_float(x.get("center_freq"), 0.0) <= 3600.0
    ]
    if len(time_on) < 3:
        return None

    # Fast ON+OFF pairing (<STAR>_S with <STAR>_R or <STAR>_OFF)
    off_tgts = [bqt[:-2] + "_R"] if bqt.endswith("_S") else [bqt + "_R", bqt + "_OFF"]
    off_rows: list[dict] = []
    for ot in off_tgts:
        qto = urllib.parse.quote(ot)
        rows_o = [
            x for x in fetch_json(f"http://seti.berkeley.edu/opendata/api/query-files?target={qto}&limit=200", timeout=35).get("data", [])
            if str(x.get("url", "")).endswith("_time.h5")
            and str(x.get("telescope", "")).upper() == "PARKES"
            and 2500.0 <= parse_float(x.get("center_freq"), 0.0) <= 3600.0
        ]
        if rows_o:
            off_rows.extend(rows_o)
            break

    if len(off_rows) >= 3:
        sn_aliases = {
            norm_name(bqt),
            norm_name(cand["star"]),
            norm_name(str(cand["star"]) + "_S"),
            norm_name(bqt + "_S"),
        }
        seen_u: set[str] = set()
        uniq: list[dict] = []
        for x in sorted(time_on + off_rows, key=lambda r: float(r["mjd"])):
            u = str(x.get("url", ""))
            if u not in seen_u:
                seen_u.add(u)
                uniq.append(x)
        for i in range(0, max(0, len(uniq) - 5)):
            win = uniq[i : i + 6]
            tgts = [norm_name(str(x.get("target", ""))) for x in win]
            if tgts[0] in sn_aliases and tgts[2] in sn_aliases and tgts[4] in sn_aliases and all(tgts[k] not in sn_aliases for k in (1, 3, 5)):
                res = _build_cadence_payload(win, cand, f"PAIR_{cand['star']}", "Parkes", "S-band", "South", 40.0, roles, 800_000_000)
                if res is not None:
                    return res

    # Fallback: MJD-matched cadence lookup
    qf_cad = fetch_json(f"http://seti.berkeley.edu/opendata/api/query-files?target={qt}&cadence=True", timeout=35)
    t_mjds = [float(x["mjd"]) for x in time_on]
    cids_mjd: list[str] = []
    cids_rest: list[str] = []
    if pcad is not None and str(pcad.get("cadence_id") or "").strip():
        cids_mjd.append(str(pcad["cadence_id"]).strip())
    for x in qf_cad.get("data", []):
        if str(x.get("telescope", "")).upper() != "PARKES":
            continue
        cu = str(x.get("cadence_url") or "")
        if not cu:
            continue
        cid = cu.rstrip("/").split("/")[-1]
        m = parse_float(x.get("mjd"), 0.0)
        if any(abs(m - tm) < 0.05 for tm in t_mjds):
            if cid not in cids_mjd:
                cids_mjd.append(cid)
        elif cid not in cids_mjd and cid not in cids_rest:
            cids_rest.append(cid)

    for cid in (cids_mjd + cids_rest)[:6]:
        cd = fetch_json(f"http://seti.berkeley.edu/opendata/api/get-cadence/{cid}", timeout=35)
        scans_raw = [
            x for x in cd.get("data", [])
            if str(x.get("url", "")).endswith("_time.h5")
            and str(x.get("telescope", "")).upper() == "PARKES"
            and 2500.0 <= parse_float(x.get("center_freq"), 0.0) <= 3600.0
        ]
        if len(scans_raw) == 6:
            res = _build_cadence_payload(scans_raw, cand, cid, "Parkes", "S-band", "South", 40.0, roles, 800_000_000)
            if res is not None:
                return res
    return None


def _validate_worker(args: tuple[dict, dict | None, dict | None, str]) -> dict | None:
    cand, fgbt, fpks, pcid = args
    if cand["force_tel"] == "Parkes":
        return validate_parkes_subms(cand, pcad=fpks)
    if cand["force_tel"] == "GBT":
        return validate_gbt_subms(cand, fcad=fgbt, pre_cid=pcid)
    if cand["has_parkes_s_name"]:
        res = validate_parkes_subms(cand, pcad=fpks)
        if res is not None:
            return res
    if cand["has_gbt_name"]:
        return validate_gbt_subms(cand, fcad=fgbt, pre_cid=pcid)
    return None


def main() -> int:
    t0 = time.time()
    INP45.mkdir(parents=True, exist_ok=True)
    WS45.joinpath("results").mkdir(parents=True, exist_ok=True)

    prior_names: set[str] = set()
    prior_dr3: set[str] = set()
    prior_coords: list[tuple[str, float, float]] = []
    prior_unique_stars: set[str] = set()
    for path in PRIOR_SUBMS_MANIFESTS:
        d = json.loads(path.read_text(encoding="utf-8"))
        items = d.get("cadences", d.get("targets", d.get("stars", [])))
        for c in items:
            sn_p = norm_name(c["star"])
            prior_unique_stars.add(sn_p)
            prior_names.add(sn_p)
            if c.get("common_name"):
                prior_names.add(norm_name(c["common_name"]))
            if c.get("dr3_source_id"):
                prior_dr3.add(str(c["dr3_source_id"]))
            for s in c.get("scans", []):
                if s.get("on_off") == "ON":
                    prior_names.add(norm_name(s.get("api_target", "")))
            prior_coords.append((c["star"], float(c["ra_deg"]), float(c["dec_deg"])))
    assert len(prior_unique_stars) == 276, f"Expected 276 unique prior sub-ms stars, got {len(prior_unique_stars)}"
    print(f"[N45 Stage 0] Loaded {len(prior_unique_stars)} unique prior sub-ms stars ({len(prior_coords)} cadences, {len(prior_names)} aliases) for strict >=300\" exclusion.", flush=True)

    master_by_star: dict[str, dict] = {}
    with N24_MASTER.open("r", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            master_by_star[norm_name(r["star"])] = r

    with N24_PREINDEX.open("r", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            if parse_bool(r.get("has_subms_h5")) and str(r.get("subms_cadence_id") or "").strip():
                PREINDEX_SUBMS_CID[norm_name(r["star"])] = str(r["subms_cadence_id"]).strip()

    for fm in FINE_MANIFESTS:
        if fm.exists():
            fd = json.loads(fm.read_text(encoding="utf-8"))
            for c in fd.get("cadences", fd.get("targets", fd.get("stars", []))):
                st_nm = c.get("star") or c.get("target") or ""
                if not st_nm:
                    continue
                tel = str(c.get("telescope", "Parkes" if "parkes" in fm.name else "GBT")).upper()
                if tel == "GBT":
                    FINE_GBT_BY_STAR.setdefault(norm_name(st_nm), c)
                elif tel == "PARKES":
                    FINE_PARKES_BY_STAR.setdefault(norm_name(st_nm), c)
    print(f"[N45 Stage 0] Fast lookups: {len(PREINDEX_SUBMS_CID)} preindexed cids, {len(FINE_GBT_BY_STAR)} GBT fine, {len(FINE_PARKES_BY_STAR)} Parkes fine.", flush=True)

    pool: list[dict] = []
    seen: set[str] = set()
    with N31_RANKED.open("r", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            st = r["star"].strip()
            sn = norm_name(st)
            cn = r.get("common_name", st).strip()
            dr3_id = str(r.get("dr3_source_id") or "").strip()
            if not sn or sn in seen or sn in prior_names or norm_name(cn) in prior_names:
                continue
            if dr3_id and dr3_id in prior_dr3:
                continue
            has_gbt = parse_bool(r.get("has_gbt_name"))
            has_pks = parse_bool(r.get("has_parkes_s_name"))
            if not (has_gbt or has_pks):
                continue
            ra = parse_float(r.get("ra_deg"), float("nan"))
            dec = parse_float(r.get("dec_deg"), float("nan"))
            if math.isnan(ra) or math.isnan(dec):
                continue
            if any(ang_sep_arcsec(ra, dec, pra, pdec) < BEAM_EXCLUSION_ARCSEC for _, pra, pdec in prior_coords):
                continue

            m_row = master_by_star.get(sn, {})
            d_dr4 = parse_float(r.get("dist_pc"), 0.0)
            d_dr3 = parse_float(m_row.get("dist_pc"), 0.0)
            dist_pc, dist_src = (d_dr4, "DR4") if d_dr4 > 0.0 else ((d_dr3, "DR3_FALLBACK") if d_dr3 > 0.0 else (9999.0, "NONE"))

            is_gaia_exo = parse_bool(r.get("gaia_exoplanet_cand"))
            is_pre_exo = parse_bool(r.get("pre_dr4_exoplanet_host"))
            is_exo_any = bool(is_gaia_exo or is_pre_exo)
            is_new_exo = parse_bool(r.get("new_exo_vs_nasa"))
            is_etz = parse_bool(r.get("etz_any_5kyr"))
            is_etz_now = parse_bool(r.get("etz_now"))
            is_new_nss = parse_bool(r.get("new_vs_dr3_nss"))
            is_nss = parse_bool(r.get("nss_any"))
            ruwe = parse_float(r.get("ruwe"), 1.0)
            n_exo = max(parse_int(r.get("pre_dr4_n_exoplanets"), 0), 1 if is_exo_any else 0) + (1 if (is_gaia_exo and is_new_exo) else 0)

            if is_exo_any:
                tier, tier_rank = "TIER1_EXOPLANET_HOST", 1
            elif is_etz:
                tier, tier_rank = "TIER2_DR4_ETZ_5KYR", 2
            elif is_new_nss or is_nss:
                tier, tier_rank = "TIER3_DR4_NEW_NSS", 3
            else:
                tier, tier_rank = "TIER4_HIGH_RUWE_NEARBY", 4

            bp_rp = parse_float(m_row.get("bp_rp"), 0.0)
            sp_type, sp_class = infer_sp_class(m_row.get("sp_type", ""), bp_rp)
            in_fine = (sn in FINE_GBT_BY_STAR) or (sn in FINE_PARKES_BY_STAR)
            seen.add(sn)
            pool.append({
                "star": st,
                "bl_query_target": r["bl_query_target"].strip(),
                "common_name": cn,
                "dr3_source_id": dr3_id,
                "dr4_source_id": str(r.get("target_source_id") or "").strip(),
                "sp_type": sp_type,
                "sp_class": sp_class,
                "ra_deg": ra,
                "dec_deg": dec,
                "dist_pc": dist_pc,
                "dist_source": dist_src,
                "ruwe": ruwe,
                "has_gbt_name": has_gbt,
                "has_parkes_s_name": has_pks,
                "force_tel": "",
                "exoplanet_host": is_exo_any,
                "gaia_exoplanet_cand": is_gaia_exo,
                "new_exo_vs_nasa": is_new_exo,
                "nss_any": is_nss,
                "new_vs_dr3_nss": is_new_nss,
                "dr3_nss_any": parse_bool(m_row.get("dr3_nss_any")),
                "n_exoplanets": n_exo,
                "etz_any_5kyr": is_etz,
                "etz_now": is_etz_now,
                "covered_fine_prior": in_fine or parse_bool(r.get("covered_fine_n10_n30")),
                "priority_tier": tier,
                "tier_rank": tier_rank,
                "sub_rank": (0 if in_fine else 1, 0 if (is_new_exo or is_etz_now or is_new_nss) else 1),
            })

    accepted: list[dict] = []
    accepted_names: set[str] = set(prior_names)
    accepted_dr3: set[str] = set(prior_dr3)
    accepted_coords: list[tuple[str, float, float]] = list(prior_coords)
    rejected_log: list[dict] = []

    def n_gbt() -> int:
        return sum(1 for a in accepted if a["telescope"] == "GBT")

    def n_pks() -> int:
        return sum(1 for a in accepted if a["telescope"] == "Parkes")

    def _try_accept(res: dict | None, cand: dict) -> bool:
        if res is None:
            rejected_log.append({"star": cand["star"], "tier": cand["priority_tier"], "reason": "NO_VALID_SUBMS_6SCAN"})
            return False
        if res["telescope"] == "GBT" and n_gbt() >= GBT_QUOTA:
            return False
        if res["telescope"] == "Parkes" and n_pks() >= PARKES_SOUTH_QUOTA:
            return False
        sn = norm_name(res["star"])
        cn = norm_name(res["common_name"])
        did = str(res["dr3_source_id"])
        if sn in accepted_names or (cn and cn in accepted_names) or (did and did in accepted_dr3):
            rejected_log.append({"star": res["star"], "tier": cand["priority_tier"], "reason": "DUPLICATE_ID"})
            return False
        min_sep = min(ang_sep_arcsec(res["ra_deg"], res["dec_deg"], pra, pdec) for _, pra, pdec in accepted_coords)
        if min_sep < BEAM_EXCLUSION_ARCSEC:
            rejected_log.append({"star": res["star"], "tier": cand["priority_tier"], "reason": f"WITHIN_BEAM_{min_sep:.1f}"})
            return False
        accepted.append(res)
        accepted_names.add(sn)
        if cn:
            accepted_names.add(cn)
        if did:
            accepted_dr3.add(did)
        accepted_coords.append((res["star"], res["ra_deg"], res["dec_deg"]))
        if res["telescope"] == "Parkes" or len(accepted) % 10 == 0 or len(accepted) <= 5 or len(accepted) == TARGET_TOTAL_STARS:
            print(
                f"  [{len(accepted):03d}/124] {res['star']:10s} ({res['band_family']:8s}, {res['priority_tier']:22s}, "
                f"d={res['dist_pc']:6.2f}pc, exo={res['exoplanet_host']}, nss={res['new_vs_dr3_nss']})",
                flush=True,
            )
        return True

    def _run_pool(sub_pool: list[dict], tel_target: str, tel_cap: int) -> None:
        workers = 4 if tel_target == "Parkes" else 6
        max_in_flight = workers * 2
        cur = 0
        ex = ProcessPoolExecutor(max_workers=workers)
        in_flight: dict = {}

        def _cap_reached() -> bool:
            if len(accepted) >= TARGET_TOTAL_STARS:
                return True
            if tel_target == "Parkes" and n_pks() >= tel_cap:
                return True
            if tel_target == "GBT" and n_gbt() >= tel_cap:
                return True
            return False

        def _submit_next() -> bool:
            nonlocal cur
            if cur >= len(sub_pool) or _cap_reached():
                return False
            cand = sub_pool[cur]
            cur += 1
            sn = norm_name(cand["bl_query_target"])
            sn_star = norm_name(cand["star"])
            task = (
                cand,
                FINE_GBT_BY_STAR.get(sn) or FINE_GBT_BY_STAR.get(sn_star),
                FINE_PARKES_BY_STAR.get(sn_star) or FINE_PARKES_BY_STAR.get(sn),
                PREINDEX_SUBMS_CID.get(sn_star) or PREINDEX_SUBMS_CID.get(sn, ""),
            )
            fut = ex.submit(_validate_worker, task)
            in_flight[fut] = cand
            return True

        try:
            while len(in_flight) < max_in_flight and _submit_next():
                pass
            while in_flight and not _cap_reached():
                for fut in as_completed(list(in_flight.keys())):
                    cand = in_flight.pop(fut)
                    try:
                        res = fut.result()
                    except Exception:
                        res = None
                    if not _cap_reached():
                        _try_accept(res, cand)
                    if _cap_reached():
                        break
                    while len(in_flight) < max_in_flight and _submit_next():
                        pass
                    break
        finally:
            ex.shutdown(wait=False, cancel_futures=True)

    pks_pool = []
    for c in pool:
        if c["has_parkes_s_name"]:
            cc = dict(c)
            cc["force_tel"] = "Parkes"
            pks_pool.append(cc)
    pks_pool.sort(key=lambda c: (
        0 if norm_name(c["bl_query_target"]) in FINE_PARKES_BY_STAR else 1,
        0 if c["exoplanet_host"] else 1,
        0 if c["new_vs_dr3_nss"] else 1,
        c["dist_pc"],
        c["star"],
    ))
    print(f"[N45 Stage 0] Phase A: Selecting {PARKES_SOUTH_QUOTA} untouched Parkes S-band targets from {len(pks_pool)} candidates...", flush=True)
    _run_pool(pks_pool, tel_target="Parkes", tel_cap=PARKES_SOUTH_QUOTA)

    gbt_pool = []
    for c in pool:
        if c["has_gbt_name"] and norm_name(c["star"]) not in accepted_names:
            cc = dict(c)
            cc["force_tel"] = "GBT"
            gbt_pool.append(cc)
    gbt_pool.sort(key=lambda c: (
        0 if norm_name(c["bl_query_target"]) in FINE_GBT_BY_STAR else 1,
        c["tier_rank"],
        c["sub_rank"],
        0 if c["ruwe"] >= 1.4 else 1,
        c["dist_pc"],
        c["star"],
    ))
    print(f"[N45 Stage 0] Phase B: Selecting {GBT_QUOTA} untouched GBT targets from {len(gbt_pool)} candidates...", flush=True)
    _run_pool(gbt_pool, tel_target="GBT", tel_cap=GBT_QUOTA)

    if len(accepted) != TARGET_TOTAL_STARS or n_pks() != PARKES_SOUTH_QUOTA or n_gbt() != GBT_QUOTA:
        raise RuntimeError(f"Only validated {len(accepted)}/{TARGET_TOTAL_STARS} (GBT={n_gbt()}, Parkes={n_pks()})!")

    min_pair = min(
        ang_sep_arcsec(accepted[i]["ra_deg"], accepted[i]["dec_deg"], accepted[j]["ra_deg"], accepted[j]["dec_deg"])
        for i in range(len(accepted))
        for j in range(i + 1, len(accepted))
    )
    min_prior = min(ang_sep_arcsec(a["ra_deg"], a["dec_deg"], pra, pdec) for a in accepted for _, pra, pdec in prior_coords)
    if min_pair < BEAM_EXCLUSION_ARCSEC or min_prior < BEAM_EXCLUSION_ARCSEC:
        raise RuntimeError(f"Beam exclusion violated! min_pair={min_pair:.2f}, min_prior={min_prior:.2f}")

    total_remote_bytes = sum(s["remote_bytes"] for a in accepted for s in a["scans"])
    band_counts = {
        "GBT_L": sum(1 for a in accepted if a["band_family"] == "GBT_L"),
        "GBT_S": sum(1 for a in accepted if a["band_family"] == "GBT_S"),
        "PARKES_S": sum(1 for a in accepted if a["band_family"] == "PARKES_S"),
    }
    manifest = {
        "campaign": "SPOR_N45_GAIA_DR4_400STAR_SUB0P5PCT_ALLSKY_SUBMS_INFO_PULSE_SETI",
        "acquired_utc": datetime.now(timezone.utc).isoformat(),
        "stars_count": len(accepted),
        "scans_count": len(accepted) * 6,
        "band_counts": band_counts,
        "remote_gib": round(total_remote_bytes / (1 << 30), 4),
        "exoplanet_hosts_count": sum(1 for a in accepted if a["exoplanet_host"]),
        "gaia_exoplanet_hosts_count": sum(1 for a in accepted if a["gaia_exoplanet_cand"]),
        "new_exo_vs_nasa_count": sum(1 for a in accepted if a["new_exo_vs_nasa"]),
        "etz_any_5kyr_count": sum(1 for a in accepted if a["etz_any_5kyr"]),
        "new_vs_dr3_nss_count": sum(1 for a in accepted if a["new_vs_dr3_nss"]),
        "nss_any_count": sum(1 for a in accepted if a["nss_any"]),
        "high_ruwe_ge1p4_count": sum(1 for a in accepted if float(a["ruwe"]) >= 1.4),
        "min_beam_separation_arcsec": round(min_pair, 2),
        "min_sep_from_prior_276_arcsec": round(min_prior, 2),
        "prior_subms_stars_excluded": len(prior_unique_stars),
        "slice_spec": {
            "t_samples": SLICE_T,
            "c0": SLICE_C0,
            "c1": SLICE_C1,
            "raw_pixels_per_scan": SLICE_T * (SLICE_C1 - SLICE_C0),
        },
        "cadences": accepted,
    }
    (INP45 / "n45_dr4_124star_subms_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    (INP45 / "stage0_n45_subms_log.json").write_text(
        json.dumps(
            {
                "elapsed_s": round(time.time() - t0, 2),
                "accepted_count": len(accepted),
                "scans_count": len(accepted) * 6,
                "band_counts": band_counts,
                "remote_gib": manifest["remote_gib"],
                "exoplanet_hosts_count": manifest["exoplanet_hosts_count"],
                "gaia_exoplanet_hosts_count": manifest["gaia_exoplanet_hosts_count"],
                "new_exo_vs_nasa_count": manifest["new_exo_vs_nasa_count"],
                "etz_any_5kyr_count": manifest["etz_any_5kyr_count"],
                "new_vs_dr3_nss_count": manifest["new_vs_dr3_nss_count"],
                "nss_any_count": manifest["nss_any_count"],
                "high_ruwe_ge1p4_count": manifest["high_ruwe_ge1p4_count"],
                "min_beam_separation_arcsec": manifest["min_beam_separation_arcsec"],
                "min_sep_from_prior_276_arcsec": manifest["min_sep_from_prior_276_arcsec"],
                "rejected_count": len(rejected_log),
                "rejected_sample": rejected_log[:30],
            },
            indent=2,
        ) + "\n",
        encoding="utf-8",
    )
    print(
        f"[N45 Stage 0] DONE in {time.time()-t0:.1f}s: {len(accepted)} stars {band_counts}, "
        f"{len(accepted)*6} scans ({manifest['remote_gib']:.2f} GiB), "
        f"Exo={manifest['exoplanet_hosts_count']} (DR4={manifest['gaia_exoplanet_hosts_count']}), "
        f"ETZ={manifest['etz_any_5kyr_count']}, NewNSS={manifest['new_vs_dr3_nss_count']}, "
        f"RUWE>=1.4={manifest['high_ruwe_ge1p4_count']}, "
        f"min_sep={manifest['min_beam_separation_arcsec']:.1f}\", min_prior={manifest['min_sep_from_prior_276_arcsec']:.1f}\".",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
