#!/usr/bin/env python3
"""
Spor N65 Stage 0: Build 100-Star Live North GBT Sub-Millisecond (349.525 us,
375.0 MHz, 20.13B new raw pixels) Dual-Regime Manifest Drawn Strictly from the
176 Beam-Independent (>= 300") North GBT FINE_ONLY Stars in N63.

Priority tiers:
  - Tier 1: All 11 Northern <= 10 pc FINE_ONLY stars via BL OpenData API
            cadence_url (GBT_S preferred over GBT_L; strict ON norm_name == tn
            so GJ820B uses Gj820b, NOT GJ820A)
  - Tier 2: Remaining North FINE_ONLY exoplanet hosts (direct sibling -> API)
  - Tier 3: Direct bldata.berkeley.edu .0001.h5 / .gpuspec.8.0001.h5 siblings
            in clean GBT_C, GBT_X, GBT_S sorted by (dist_pc, star)
  - Tier 4: Direct bldata.berkeley.edu siblings in clean GBT_L (slice center
            outside 1850-1995 MHz PCS) sorted by (dist_pc, star)

Zero raw HDF5 files written to disk.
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
from collections import Counter, OrderedDict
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

WS63 = ROOT / "analysis_workspace/work_n63_20261224_dual_regime_1100x1100_radio_seti_publication_v2"
N63_SUBMS_CSV = WS63 / "results/N63_SUBMS_1100_CATALOG.csv"
N63_FINE_CSV = WS63 / "results/N63_FINE_1100_CATALOG.csv"
N63_UNIFIED_CSV = WS63 / "results/N63_UNIFIED_MASTER_CATALOG.csv"

FINE_MANIFESTS = [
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

INP65 = ROOT / "inputs_n65_20261225"
OUT_MANIFEST = INP65 / "n65_100star_1200subms_999dual_10pc_manifest.json"
OUT_LOG = INP65 / "stage0_n65_log.json"

TARGET_STARS = 100
BEAM_EXCLUSION_ARCSEC = 300.0
SLICE_T = 32768
SLICE_C = 1024
UA = "SETIsearch-N65-Stage0/1.0"

SEFD_BY_BAND = {"GBT_L": 10.0, "GBT_S": 10.0, "GBT_C": 10.0, "GBT_X": 12.0}
PREF_FREQS = {
    "GBT_L": [1420.4058, 1500.0, 1666.0],
    "GBT_S": [2200.0, 2295.0, 2695.0],
    "GBT_C": [6668.5192, 4462.0, 5800.0],
    "GBT_X": [10650.0, 8666.0, 9600.0],
}
SCAN_RE = re.compile(r"guppi_(\d{5})_(\d{5})_(.+?)_(\d{4})\.(?:gpuspec|rawspec)(?:\.\d+)?\.0001\.h5$")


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


def is_true(val: object) -> bool:
    return str(val or "").strip().lower() in ("true", "1", "yes", "t")


def ang_sep_arcsec(ra1: float, dec1: float, ra2: float, dec2: float) -> float:
    r1, d1, r2, d2 = map(math.radians, (ra1, dec1, ra2, dec2))
    ca = math.sin(d1) * math.sin(d2) + math.cos(d1) * math.cos(d2) * math.cos(r1 - r2)
    return math.degrees(math.acos(max(-1.0, min(1.0, ca)))) * 3600.0


def fetch_json(url: str, timeout: int = 25) -> dict:
    for att in range(1, 4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read().decode("utf-8", "replace"))
        except Exception:
            if att == 3:
                return {"data": []}
            time.sleep(0.8 * att)
    return {"data": []}


class RangeReader(io.RawIOBase):
    def __init__(self, url: str, timeout: int = 25) -> None:
        url = normalize_url(url)
        p = urllib.parse.urlparse(url)
        self.scheme = p.scheme or "https"
        self.host = p.netloc
        self.path = p.path + ("?" + p.query if p.query else "")
        self.timeout = timeout
        self.conn = self._conn()
        try:
            self.conn.request("HEAD", self.path, headers={"User-Agent": UA})
            r = self.conn.getresponse()
            r.read()
        except Exception:
            self.close()
            raise
        if r.status != 200:
            st = r.status
            self.close()
            raise IOError(f"HEAD {st}")
        self.size = int(r.getheader("Content-Length") or 0)
        self.pos = 0
        self.cache: OrderedDict[int, bytes] = OrderedDict()
        self.bsz = 65536
        self.max_blocks = 512

    def _conn(self):
        return (
            http.client.HTTPSConnection(self.host, timeout=self.timeout)
            if self.scheme == "https"
            else http.client.HTTPConnection(self.host, timeout=self.timeout)
        )

    def readable(self) -> bool:
        return True

    def seekable(self) -> bool:
        return True

    def tell(self) -> int:
        return self.pos

    def seek(self, off: int, whence: int = 0) -> int:
        if whence == 0:
            self.pos = off
        elif whence == 1:
            self.pos += off
        elif whence == 2:
            self.pos = self.size + off
        return self.pos

    def _get(self, bi: int) -> bytes:
        if bi in self.cache:
            self.cache.move_to_end(bi)
            return self.cache[bi]
        lo = bi * self.bsz
        hi = min(self.size - 1, lo + self.bsz - 1)
        for att in range(1, 4):
            try:
                self.conn.request("GET", self.path, headers={"Range": f"bytes={lo}-{hi}", "User-Agent": UA})
                r = self.conn.getresponse()
                buf = r.read()
                if r.status not in (200, 206):
                    raise IOError(f"Range {r.status}")
                if len(self.cache) >= self.max_blocks:
                    self.cache.popitem(last=False)
                self.cache[bi] = buf
                return buf
            except Exception:
                try:
                    self.conn.close()
                except Exception:
                    pass
                self.conn = self._conn()
                if att == 3:
                    raise
                time.sleep(0.5 * att)
        raise IOError("unreachable")

    def readinto(self, b) -> int:
        if self.pos >= self.size:
            return 0
        n = min(len(b), self.size - self.pos)
        out = bytearray()
        cur = self.pos
        rem = n
        while rem > 0:
            bi = cur // self.bsz
            bo = cur % self.bsz
            blk = self._get(bi)
            take = min(rem, len(blk) - bo)
            if take <= 0:
                break
            out.extend(blk[bo : bo + take])
            cur += take
            rem -= take
        m = len(out)
        b[:m] = out
        self.pos += m
        return m

    def close(self) -> None:
        try:
            self.conn.close()
        except Exception:
            pass
        super().close()


def head_check(url: str, min_bytes: int = 100_000_000) -> tuple[bool, int]:
    url = normalize_url(url)
    p = urllib.parse.urlparse(url)
    for att in range(1, 4):
        conn = None
        try:
            conn = (
                http.client.HTTPSConnection(p.netloc, timeout=15)
                if p.scheme == "https"
                else http.client.HTTPConnection(p.netloc, timeout=15)
            )
            conn.request("HEAD", p.path, headers={"User-Agent": UA})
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
        rf = RangeReader(url, timeout=25)
        with h5py.File(rf, "r") as hf:
            if "data" not in hf:
                return None
            ds = hf["data"]
            shape = tuple(int(v) for v in ds.shape)
            chunks = tuple(int(v) for v in (ds.chunks or (0, 0, 0)))
            if len(shape) != 3 or shape[0] < min_time or shape[2] < SLICE_C:
                return None
            at = dict(ds.attrs)
            tsamp = float(at.get("tsamp", 0.0))
            foff = float(at.get("foff", 0.0))
            fch1 = float(at.get("fch1", 0.0))
            if not (0.00030 <= tsamp <= 0.00040 and 0.30 <= abs(foff) <= 0.42):
                return None
            return {"shape": shape, "chunks": chunks, "tsamp_s": tsamp, "foff_mhz": foff, "fch1_mhz": fch1}
    except Exception:
        return None
    finally:
        if rf is not None:
            rf.close()


def pick_slice_1024(hdr: dict, band_family: str) -> tuple[int, int] | None:
    n_ch = int(hdr["shape"][2])
    if n_ch < SLICE_C:
        return None
    fch1, foff = float(hdr["fch1_mhz"]), float(hdr["foff_mhz"])
    for ftgt in PREF_FREQS.get(band_family, []):
        idx = int(round((ftgt - fch1) / foff))
        if 0 <= idx < n_ch:
            c0 = max(0, min(n_ch - SLICE_C, idx - SLICE_C // 2))
            fa = fch1 + c0 * foff
            fb = fch1 + (c0 + SLICE_C - 1) * foff
            fmid = 0.5 * (fa + fb)
            if band_family == "GBT_L" and 1850.0 <= fmid <= 1995.0:
                continue
            return c0, c0 + SLICE_C
    # Fallback scan for clean center outside PCS 1850-1995 MHz
    c0 = max(0, (n_ch - SLICE_C) // 2)
    fa = fch1 + c0 * foff
    fb = fch1 + (c0 + SLICE_C - 1) * foff
    fmid = 0.5 * (fa + fb)
    if band_family == "GBT_L" and 1850.0 <= fmid <= 1995.0:
        for alt_c0 in (0, max(0, n_ch - SLICE_C)):
            afa = fch1 + alt_c0 * foff
            afb = fch1 + (alt_c0 + SLICE_C - 1) * foff
            if not (1850.0 <= 0.5 * (afa + afb) <= 1995.0):
                return alt_c0, alt_c0 + SLICE_C
        return None
    return c0, c0 + SLICE_C


def classify_band_from_freq(fmid: float) -> str:
    if fmid < 1950.0:
        return "GBT_L"
    if fmid < 3500.0:
        return "GBT_S"
    if fmid < 8500.0:
        return "GBT_C"
    return "GBT_X"


def validate_6scan_group(urls: list[str], targets: list[str], mjds: list[float], meta: dict, source_layout: str) -> dict | None:
    urls = [normalize_url(u) for u in urls]
    if len(urls) != 6 or len(set(urls)) != 6:
        return None
    with ThreadPoolExecutor(max_workers=6) as ex:
        hres = list(ex.map(lambda u: head_check(u, 100_000_000), urls))
    if not all(ok for ok, _ in hres):
        return None
    sizes = [s for _, s in hres]
    with ThreadPoolExecutor(max_workers=6) as ex:
        hdrs = list(ex.map(lambda u: read_h5_header(u, SLICE_T), urls))
    if any(h is None or int(h["shape"][0]) < SLICE_T for h in hdrs):
        return None
    h0 = hdrs[0]
    assert h0 is not None
    bf = meta.get("band_family") or classify_band_from_freq(h0["fch1_mhz"] + 0.5 * h0["shape"][2] * h0["foff_mhz"])
    sl = pick_slice_1024(h0, bf)
    if sl is None:
        return None
    c0, c1 = sl
    if any(int(h["shape"][2]) < c1 for h in hdrs if h is not None):
        return None
    f_a = h0["fch1_mhz"] + c0 * h0["foff_mhz"]
    f_b = h0["fch1_mhz"] + (c1 - 1) * h0["foff_mhz"]
    f_lo, f_hi = min(f_a, f_b), max(f_a, f_b)
    fmid = 0.5 * (f_lo + f_hi)
    if bf == "GBT_L" and 1850.0 <= fmid <= 1995.0:
        return None
    roles = ["A1", "B1", "A2", "C1", "A3", "D1"]
    m0 = SCAN_RE.search(urls[0].rsplit("/", 1)[-1])
    seq = m0.group(4) if m0 else "0000"
    parts = urllib.parse.urlparse(urls[0]).path.split("/")
    sess = parts[2] if len(parts) > 2 else "API"
    return {
        "star": meta["star"],
        "common_name": meta["common_name"],
        "bl_query_target": meta["star"],
        "ra_deg": round(float(meta["ra_deg"]), 6),
        "dec_deg": round(float(meta["dec_deg"]), 6),
        "dist_pc": round(float(meta["dist_pc"]), 4),
        "dist_source": "N63_UNIFIED_MASTER",
        "is_exoplanet_host": bool(meta["is_exoplanet_host"]),
        "n_exoplanets": int(meta["n_exoplanets"]),
        "is_ultra_nearby_le10pc": bool(float(meta["dist_pc"]) <= 10.0),
        "priority_tier": meta["tier"],
        "ruwe": 1.0,
        "telescope": "GBT",
        "band_family": bf,
        "sefd_jy": SEFD_BY_BAND[bf],
        "source_layout": source_layout,
        "layout": "SINGLE_SLICE_1024",
        "cadence_id": f"{sess}_{seq}",
        "slice_t": SLICE_T,
        "slice_c0": c0,
        "slice_c1": c1,
        "f_lo_mhz": round(f_lo, 4),
        "f_hi_mhz": round(f_hi, 4),
        "center_freq_mhz": round(fmid, 4),
        "tsamp_s": h0["tsamp_s"],
        "foff_mhz": h0["foff_mhz"],
        "raw_pixels_per_scan": SLICE_T * SLICE_C,
        "remote_bytes_total": sum(sizes),
        "is_dual_regime_fine_subms": True,
        "dual_regime_sources": [meta["campaign"]],
        "scans": [
            {
                "role": roles[idx],
                "on_off": "ON" if idx in (0, 2, 4) else "OFF",
                "target": targets[idx],
                "mjd": round(float(mjds[idx]), 6),
                "url": urls[idx],
                "layout": "SINGLE_SLICE_1024",
                "slice_t": SLICE_T,
                "slice_c0": c0,
                "slice_c1": c1,
                "remote_bytes": sizes[idx],
            }
            for idx in range(6)
        ],
    }


def resolve_direct_sibling(item: dict) -> dict | None:
    c = item.get("cad_src")
    if not c:
        return None
    scans = c.get("scans") or []
    if len(scans) != 6:
        return None
    urls0 = [normalize_url(s.get("slab_a_url") or s.get("url") or "") for s in scans]
    if any(".0000.h5" not in u for u in urls0):
        return None
    targets = [str(s.get("api_target") or s.get("target_name") or item["star"]) for s in scans]
    mjds = [float(s.get("mjd") or 0.0) for s in scans]
    bf = item["fine_band"]
    meta = {**item, "band_family": bf}
    # Try .0001.h5 first
    urls1 = [re.sub(r"\.0000\.h5$", ".0001.h5", u) for u in urls0]
    res = validate_6scan_group(urls1, targets, mjds, meta, f"BLDATA_DIRECT_{item['campaign']}_{bf}")
    if res is not None:
        return res
    # Try .gpuspec.8.0001.h5
    if any(".gpuspec.0000.h5" in u for u in urls0):
        urls8 = [u.replace(".gpuspec.0000.h5", ".gpuspec.8.0001.h5") for u in urls0]
        return validate_6scan_group(urls8, targets, mjds, meta, f"BLDATA_DIRECT_{item['campaign']}_{bf}")
    return None


def resolve_via_api(item: dict, prefer_bands: tuple[str, ...] = ("GBT_C", "GBT_X", "GBT_S", "GBT_L")) -> dict | None:
    star = item["star"]
    tn = norm_name(star)
    qurl = f"http://seti.berkeley.edu/opendata/api/query-files?target={urllib.parse.quote(star)}&telescopes=GBT&cadence=True"
    cresp = fetch_json(qurl, timeout=25)
    cads_api = cresp.get("data", []) if isinstance(cresp, dict) else []
    if not cads_api:
        return None

    band_rank = {b: i for i, b in enumerate(prefer_bands)}
    scored = []
    for ci in cads_api:
        cf = float(ci.get("center_freq") or 0.0)
        bf = classify_band_from_freq(cf)
        if bf not in band_rank:
            continue
        curl = str(ci.get("cadence_url") or "").strip()
        if not curl:
            continue
        scored.append((band_rank[bf], abs(cf - 1475.0) if bf == "GBT_L" else 0.0, bf, curl, cf))
    scored.sort()

    for _, _, bf, curl, _ in scored[:8]:
        gd = fetch_json(curl, timeout=25)
        raw_rows = gd.get("data", []) if isinstance(gd, dict) else []
        grows = sorted(
            [r for r in raw_rows if ".0001.h5" in str(r.get("url") or "")],
            key=lambda r: float(r.get("mjd") or 0.0),
        )
        if len(grows) < 6:
            continue
        for i in range(len(grows) - 5):
            g = grows[i : i + 6]
            t_on = [norm_name(r.get("target") or "") for r in (g[0], g[2], g[4])]
            t_off = [norm_name(r.get("target") or "") for r in (g[1], g[3], g[5])]
            # Strict target check so GJ820B uses Gj820b, NOT GJ820A!
            if not (all(t == tn for t in t_on) and all(t != tn for t in t_off)):
                continue
            mjds = [float(r.get("mjd") or 0.0) for r in g]
            if not (0.1 <= (mjds[5] - mjds[0]) * 24.0 <= 1.5):
                continue
            urls = [normalize_url(str(r.get("url") or "")) for r in g]
            targets = [str(r.get("target") or "") for r in g]
            meta = {**item, "band_family": bf}
            res = validate_6scan_group(urls, targets, mjds, meta, f"BL_OPENDATA_{bf}_SINGLE_1024")
            if res is not None:
                return res
    return None


def main() -> int:
    t0 = time.time()
    INP65.mkdir(parents=True, exist_ok=True)

    subms_rows = list(csv.DictReader(N63_SUBMS_CSV.open("r", encoding="utf-8")))
    subms_names = {norm_name(r["star"]) for r in subms_rows}
    subms_coords = [(float(r["ra_deg"]), float(r["dec_deg"])) for r in subms_rows]
    assert len(subms_rows) == 1100

    # Harvest fine manifest cadences keyed by norm_name
    fine_cad_map: dict[str, tuple[str, dict]] = {}
    for camp, mp in FINE_MANIFESTS:
        if not mp.exists():
            continue
        try:
            d = json.loads(mp.read_text(encoding="utf-8"))
            for c in d.get("cadences", []):
                sn = norm_name(c.get("star") or "")
                if sn and sn not in fine_cad_map:
                    scans = c.get("scans") or []
                    if len(scans) == 6 and ".0000.h5" in str(scans[0].get("slab_a_url") or scans[0].get("url") or ""):
                        fine_cad_map[sn] = (camp, c)
        except Exception:
            pass

    # Identify the 176 beam-independent North GBT FINE_ONLY stars from N63
    pool_all: list[dict] = []
    with N63_UNIFIED_CSV.open("r", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            if r["coverage_class"] != "FINE_ONLY" or r["hemisphere"] != "North":
                continue
            sn = norm_name(r["canonical_star"])
            if sn in subms_names:
                continue
            ra, dec = float(r["ra_deg"]), float(r["dec_deg"])
            ms = min(ang_sep_arcsec(ra, dec, r2, d2) for r2, d2 in subms_coords)
            if ms < BEAM_EXCLUSION_ARCSEC:
                continue
            dist_pc = float(r["dist_pc"]) if str(r.get("dist_pc", "")).strip() else 999.0
            is_exo = is_true(r["is_exoplanet_host"])
            n_pl = int(float(r["n_exoplanets"] or 0))
            fc_info = fine_cad_map.get(sn)
            camp = fc_info[0] if fc_info else r["fine_campaign"]
            cad_src = fc_info[1] if fc_info else None
            fb = r["fine_bands"]
            if dist_pc <= 10.0:
                tier = "TIER1_LE10PC"
            elif is_exo:
                tier = "TIER2_EXO"
            elif fb in ("GBT_C", "GBT_X", "GBT_S"):
                tier = "TIER3_CXS"
            else:
                tier = "TIER4_LBAND"
            pool_all.append({
                "star": r["canonical_star"].strip(),
                "common_name": r.get("common_name", "").strip() or r["canonical_star"].strip(),
                "campaign": camp,
                "fine_band": fb,
                "ra_deg": ra,
                "dec_deg": dec,
                "dist_pc": dist_pc,
                "is_exoplanet_host": is_exo,
                "n_exoplanets": n_pl,
                "min_sep_prior_arcsec": ms,
                "tier": tier,
                "cad_src": cad_src,
            })

    t1 = sorted([x for x in pool_all if x["tier"] == "TIER1_LE10PC"], key=lambda x: (x["dist_pc"], x["star"]))
    t2 = sorted([x for x in pool_all if x["tier"] == "TIER2_EXO"], key=lambda x: (x["dist_pc"], x["star"]))
    t3 = sorted([x for x in pool_all if x["tier"] == "TIER3_CXS"], key=lambda x: (x["dist_pc"], x["star"]))
    t4 = sorted([x for x in pool_all if x["tier"] == "TIER4_LBAND"], key=lambda x: (x["dist_pc"], x["star"]))
    print(f"[N65 Stage 0] Pool: total={len(pool_all)} | T1_le10pc={len(t1)}, T2_exo={len(t2)}, T3_CXS={len(t3)}, T4_L={len(t4)}", flush=True)

    selected: list[dict] = []
    sel_coords: list[tuple[float, float]] = []
    used_names: set[str] = set()
    used_urls: set[str] = set()
    skipped: list[dict] = []
    errors = 0

    def accept(rec: dict | None, item: dict, reason_fail: str = "no_valid_6scan") -> bool:
        if rec is None:
            skipped.append({"star": item["star"], "tier": item["tier"], "reason": reason_fail})
            return False
        if len(selected) >= TARGET_STARS:
            return False
        sn = norm_name(rec["star"])
        if sn in used_names:
            return False
        urls = [s["url"] for s in rec["scans"]]
        if any(u in used_urls for u in urls):
            skipped.append({"star": item["star"], "tier": item["tier"], "reason": "dup_url"})
            return False
        ra, dec = float(rec["ra_deg"]), float(rec["dec_deg"])
        if sel_coords and min(ang_sep_arcsec(ra, dec, r2, d2) for r2, d2 in sel_coords) < BEAM_EXCLUSION_ARCSEC:
            skipped.append({"star": item["star"], "tier": item["tier"], "reason": "pairwise_sep_lt300"})
            return False
        selected.append(rec)
        sel_coords.append((ra, dec))
        used_names.add(sn)
        used_urls.update(urls)
        bc = Counter(x["band_family"] for x in selected)
        print(f"  [Accepted {len(selected):3d}/{TARGET_STARS}] {rec['star']:12s} {rec['priority_tier']:12s} {rec['band_family']} d={rec['dist_pc']:6.2f}pc f={rec['center_freq_mhz']:.0f}MHz | {dict(bc)}", flush=True)
        return True

    # Tier 1: All 11 Northern <= 10 pc (prefer GBT_S over GBT_L via API)
    print("[N65 Stage 0] === Tier 1: 11 Northern <= 10 pc FINE_ONLY stars ===", flush=True)
    with ThreadPoolExecutor(max_workers=6) as ex:
        futs = [(it, ex.submit(resolve_via_api, it, ("GBT_S", "GBT_L", "GBT_C", "GBT_X"))) for it in t1]
        for it, fut in futs:
            try:
                accept(fut.result(), it, "api_no_strict_6scan")
            except Exception as exc:
                errors += 1
                skipped.append({"star": it["star"], "tier": it["tier"], "reason": str(exc)})
    print(f"[N65 Stage 0] Tier 1 result: {sum(1 for x in selected if x['is_ultra_nearby_le10pc'])}/{len(t1)} <=10 pc accepted", flush=True)

    # Tier 2: Remaining North FINE_ONLY exoplanet hosts (direct sibling -> API)
    def resolve_t2(it: dict) -> dict | None:
        r = resolve_direct_sibling(it)
        if r is not None:
            return r
        return resolve_via_api(it, ("GBT_C", "GBT_X", "GBT_S", "GBT_L"))

    if t2 and len(selected) < TARGET_STARS:
        print(f"[N65 Stage 0] === Tier 2: {len(t2)} Exoplanet hosts ===", flush=True)
        with ThreadPoolExecutor(max_workers=6) as ex:
            futs = [(it, ex.submit(resolve_t2, it)) for it in t2]
            for it, fut in futs:
                try:
                    accept(fut.result(), it, "t2_no_valid_6scan")
                except Exception:
                    errors += 1

    # Tier 3: Direct siblings GBT_C / GBT_X / GBT_S sorted by dist_pc
    print(f"[N65 Stage 0] === Tier 3: {len(t3)} direct GBT C/X/S siblings ===", flush=True)
    with ThreadPoolExecutor(max_workers=8) as ex:
        futs = [(it, ex.submit(resolve_direct_sibling, it)) for it in t3]
        for it, fut in futs:
            if len(selected) >= TARGET_STARS:
                break
            try:
                accept(fut.result(), it, "t3_direct_fail")
            except Exception:
                errors += 1

    # Tier 4: Direct siblings GBT_L (clean slice outside 1850-1995 MHz PCS)
    if len(selected) < TARGET_STARS:
        need = TARGET_STARS - len(selected)
        print(f"[N65 Stage 0] === Tier 4: need {need} from {len(t4)} direct GBT_L siblings ===", flush=True)
        with ThreadPoolExecutor(max_workers=8) as ex:
            futs = [(it, ex.submit(resolve_direct_sibling, it)) for it in t4]
            for it, fut in futs:
                if len(selected) >= TARGET_STARS:
                    break
                try:
                    accept(fut.result(), it, "t4_direct_fail")
                except Exception:
                    errors += 1

    assert len(selected) == TARGET_STARS, f"Only verified {len(selected)}/{TARGET_STARS} stars!"
    assert len(used_urls) == TARGET_STARS * 6, f"Expected 600 unique URLs, got {len(used_urls)}"

    min_sep_prior = min(ang_sep_arcsec(s["ra_deg"], s["dec_deg"], r2, d2) for s in selected for r2, d2 in subms_coords)
    min_sep_internal = min(
        ang_sep_arcsec(selected[i]["ra_deg"], selected[i]["dec_deg"], selected[j]["ra_deg"], selected[j]["dec_deg"])
        for i in range(len(selected))
        for j in range(i + 1, len(selected))
    )
    assert min_sep_prior >= BEAM_EXCLUSION_ARCSEC
    assert min_sep_internal >= BEAM_EXCLUSION_ARCSEC

    band_counts = dict(Counter(s["band_family"] for s in selected))
    tier_counts = dict(Counter(s["priority_tier"] for s in selected))
    le10_count = sum(1 for s in selected if s["is_ultra_nearby_le10pc"])
    exo_count = sum(1 for s in selected if s["is_exoplanet_host"])
    cx_count = sum(1 for s in selected if s["band_family"] in ("GBT_C", "GBT_X"))
    raw_bytes = sum(int(s["remote_bytes_total"]) for s in selected)
    raw_pixels_new = sum(int(s["raw_pixels_per_scan"]) * 6 for s in selected)
    now_utc = datetime.now(timezone.utc).isoformat()

    manifest = {
        "schema": "SPOR_N65_100STAR_1200SUBMS_999DUAL_10PC_MANIFEST_V1",
        "campaign": "SPOR_N65_1200X1200_SYM_999DUAL_SUB0P20PCT_10PC_SUBMS_RADIO",
        "acquired_utc": now_utc,
        "elapsed_s": round(time.time() - t0, 2),
        "radio_only": True,
        "ram_only_streaming": True,
        "zero_forced_negatives": True,
        "stars_count": len(selected),
        "scans_count": len(selected) * 6,
        "unique_urls_count": len(used_urls),
        "dual_regime_count": len(selected),
        "ultra_nearby_le10pc_count": le10_count,
        "exoplanet_hosts_count": exo_count,
        "cx_stars_count": cx_count,
        "band_counts": band_counts,
        "tier_counts": tier_counts,
        "min_sep_from_prior_1100_arcsec": round(min_sep_prior, 2),
        "min_beam_separation_arcsec": round(min_sep_internal, 2),
        "raw_pixels_new": raw_pixels_new,
        "raw_pixels_cumulative_1200star": 225485783040 + raw_pixels_new,
        "remote_bytes_raw": raw_bytes,
        "remote_gib_raw": round(raw_bytes / (1024 ** 3), 3),
        "cadences": selected,
    }
    OUT_MANIFEST.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    log = {
        "campaign": manifest["campaign"],
        "acquired_utc": now_utc,
        "elapsed_s": manifest["elapsed_s"],
        "stars_count": manifest["stars_count"],
        "scans_count": manifest["scans_count"],
        "unique_urls_count": manifest["unique_urls_count"],
        "dual_regime_count": manifest["dual_regime_count"],
        "ultra_nearby_le10pc_count": le10_count,
        "exoplanet_hosts_count": exo_count,
        "cx_stars_count": cx_count,
        "band_counts": band_counts,
        "tier_counts": tier_counts,
        "min_sep_from_prior_1100_arcsec": manifest["min_sep_from_prior_1100_arcsec"],
        "min_beam_separation_arcsec": manifest["min_beam_separation_arcsec"],
        "remote_gib_raw": manifest["remote_gib_raw"],
        "skipped_count": len(skipped),
        "skipped": skipped,
        "errors": errors,
    }
    OUT_LOG.write_text(json.dumps(log, indent=2) + "\n", encoding="utf-8")
    print(
        f"[N65 Stage 0 DONE] {len(selected)}/100 stars | bands={band_counts} | tiers={tier_counts} | "
        f"<=10pc={le10_count}/11 | exo={exo_count} | min_sep_prior={min_sep_prior:.1f}\" | "
        f"min_sep_int={min_sep_internal:.1f}\" | {manifest['remote_gib_raw']} GiB raw | {manifest['elapsed_s']}s",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
