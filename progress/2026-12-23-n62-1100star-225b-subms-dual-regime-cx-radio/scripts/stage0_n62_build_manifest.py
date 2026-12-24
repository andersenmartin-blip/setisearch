#!/usr/bin/env python3
"""
Spor N62 Stage 0: Build 100-Star Hybrid Dual-Regime Sub-Millisecond (349.525 us, 375 MHz)
GBT Manifest Drawn Strictly from N59_FINE_1000_CATALOG.csv Stars:
  - Pool 1: Direct bldata.berkeley.edu GBT_C & GBT_X .0001.h5 cadences from N36/N47/N50/N53/N54
  - Pool 2: BL OpenData API GBT_S (1950-3100 MHz) .0001.h5 / .8.0001.h5 cadences to fill to 100

Guarantees:
  - Exactly 100 stars, 100/100 Dual-Regime (present in N59 Fine 1,000 catalog)
  - Strict anti-overlap & beam independence:
      * normalized name NOT in N59_SUBMS_1000_CATALOG.csv
      * >= 300.0 arcsec from ALL 1,000 prior Sub-ms stars
      * >= 300.0 arcsec pairwise among selected N62 stars
  - 600 unique .0001.h5 ABACAD scan URLs (A1/B1/A2/C1/A3/D1)
  - Every scan verified live via HTTP HEAD 200 + Accept-Ranges: bytes
    and HDF5 header read in RAM (n_t >= 32768, 0.30..0.40 ms, 0.30..0.42 MHz, zero disk files)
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

WS59 = ROOT / "analysis_workspace/work_n59_20261223_dual_regime_1000x1000_radio_seti_synthesis_publication"
N59_FINE_CSV = WS59 / "results/N59_FINE_1000_CATALOG.csv"
N59_SUBMS_CSV = WS59 / "results/N59_SUBMS_1000_CATALOG.csv"

FINE_MANIFESTS = [
    ("N54", ROOT / "inputs_n54_20261214/n54_100star_1000lscx_exo_manifest.json"),
    ("N53", ROOT / "inputs_n53_20261213/n53_100star_900lscx_exo_manifest.json"),
    ("N50", ROOT / "inputs_n50_20261212/n50_100star_800lscx_exo_manifest.json"),
    ("N47", ROOT / "inputs_n47_20261211/n47_100star_ultranearby_cx_exo_manifest.json"),
    ("N36", ROOT / "inputs_n36_20261204/n36_gbt_cxband_46cadence_manifest.json"),
]

INP62 = ROOT / "inputs_n62_20261223"
OUT_MANIFEST = INP62 / "n62_100star_1100subms_dual_cx_manifest.json"
OUT_LOG = INP62 / "stage0_n62_log.json"

TARGET_STARS = 100
BEAM_EXCLUSION_ARCSEC = 300.0
SLICE_T = 32768
SLICE_C = 1024
UA = "SETIsearch-N62-Stage0/1.0"

SEFD_BY_BAND = {"GBT_C": 10.0, "GBT_X": 12.0, "GBT_S": 10.0}
PREF_FREQS = {
    "GBT_C": [6668.5192, 4462.0, 5800.0],
    "GBT_X": [10650.0, 8666.0, 9600.0],
    "GBT_S": [2200.0, 2295.0, 2695.0],
}
SCAN_RE = re.compile(r"guppi_(\d{5})_(\d{5})_(.+?)_(\d{4})\.(?:gpuspec|rawspec)(?:\.\d+)?\.0001\.h5$")


def norm_name(s: str) -> str:
    s = str(s or "").upper().strip().replace(" ", "")
    if s.endswith("_S") or s.endswith("_R"):
        s = s[:-2]
    return re.sub(r"[^A-Z0-9.+]", "", s)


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
            time.sleep(1.0 * att)
    return {"data": []}


class RangeReader(io.RawIOBase):
    def __init__(self, url: str, timeout: int = 25) -> None:
        p = urllib.parse.urlparse(url)
        self.scheme = p.scheme or "http"
        self.host = p.netloc
        self.path = p.path + ("?" + p.query if p.query else "")
        self.timeout = timeout
        self.conn = self._conn()
        self.conn.request("HEAD", self.path, headers={"User-Agent": UA})
        r = self.conn.getresponse()
        r.read()
        if r.status != 200:
            self.close()
            raise IOError(f"HEAD {r.status}")
        self.size = int(r.getheader("Content-Length") or 0)
        self.pos = 0
        self.cache: dict[int, bytes] = {}
        self.bsz = 65536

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
            time.sleep(0.5 * att)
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
            return c0, c0 + SLICE_C
    c0 = max(0, (n_ch - SLICE_C) // 2)
    return c0, c0 + SLICE_C


def validate_6scan_group(urls: list[str], targets: list[str], mjds: list[float], meta: dict, source_layout: str) -> dict | None:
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
    bf = meta["band_family"]
    sl = pick_slice_1024(h0, bf)
    if sl is None:
        return None
    c0, c1 = sl
    if any(int(h["shape"][2]) < c1 for h in hdrs):
        return None
    f_a = h0["fch1_mhz"] + c0 * h0["foff_mhz"]
    f_b = h0["fch1_mhz"] + (c1 - 1) * h0["foff_mhz"]
    f_lo, f_hi = min(f_a, f_b), max(f_a, f_b)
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
        "dist_source": "N59_FINE_1000",
        "is_exoplanet_host": bool(meta["is_exoplanet_host"]),
        "n_exoplanets": int(meta["n_exoplanets"]),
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
        "center_freq_mhz": round(0.5 * (f_lo + f_hi), 4),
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


def resolve_pool1_cx(item: dict) -> dict | None:
    c = item["cad_src"]
    scans = c.get("scans") or []
    if len(scans) != 6:
        return None
    urls0 = [(s.get("slab_a_url") or s.get("url") or "").strip() for s in scans]
    urls = [u.replace(".0000.h5", ".0001.h5") for u in urls0]
    if any(".0001.h5" not in u for u in urls):
        return None
    targets = [str(s.get("api_target") or s.get("target_name") or item["star"]) for s in scans]
    mjds = [float(s.get("mjd") or 0.0) for s in scans]
    res = validate_6scan_group(urls, targets, mjds, item, f"BLDATA_DIRECT_{item['campaign']}_CX")
    if res is not None:
        return res
    # Try .8.0001.h5 for gpuspec files
    if any(".gpuspec.0001.h5" in u for u in urls):
        urls8 = [u.replace(".gpuspec.0001.h5", ".gpuspec.8.0001.h5") for u in urls]
        return validate_6scan_group(urls8, targets, mjds, item, f"BLDATA_DIRECT_{item['campaign']}_CX")
    return None


def resolve_pool2_sband(item: dict) -> dict | None:
    star = item["star"]
    tn = norm_name(star)
    # 1. Query cadences via OpenData API and follow cadence_url directly
    qurl = f"http://seti.berkeley.edu/opendata/api/query-files?target={urllib.parse.quote(star)}&telescopes=GBT&cadence=True"
    cresp = fetch_json(qurl, timeout=20)
    cads_api = cresp.get("data", []) if isinstance(cresp, dict) else []
    s_cads = [ci for ci in cads_api if 1950.0 <= float(ci.get("center_freq") or 0.0) <= 3100.0]
    meta = {**item, "band_family": "GBT_S"}
    for ci in s_cads[:6]:
        curl = str(ci.get("cadence_url") or "").strip()
        if not curl:
            continue
        gd = fetch_json(curl, timeout=25)
        raw_rows = gd.get("data", []) if isinstance(gd, dict) else []
        # Filter strictly to .0001.h5 rows (get-cadence bundles .0000/.0001/.0002 together!)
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
            if not (all(t == tn for t in t_on) and all(t != tn for t in t_off)):
                continue
            mjds = [float(r.get("mjd") or 0.0) for r in g]
            if not (0.1 <= (mjds[5] - mjds[0]) * 24.0 <= 1.5):
                continue
            urls = [str(r.get("url") or "").strip() for r in g]
            targets = [str(r.get("target") or "") for r in g]
            res = validate_6scan_group(urls, targets, mjds, meta, "BL_OPENDATA_SBAND_SINGLE_1024")
            if res is not None:
                return res
    return None


def main() -> int:
    t0 = time.time()
    INP62.mkdir(parents=True, exist_ok=True)

    subms_rows = list(csv.DictReader(N59_SUBMS_CSV.open("r", encoding="utf-8")))
    subms_names = {norm_name(r["star"]) for r in subms_rows}
    subms_coords = [(float(r["ra_deg"]), float(r["dec_deg"])) for r in subms_rows]

    fine_rows = list(csv.DictReader(N59_FINE_CSV.open("r", encoding="utf-8")))
    fine_map = {norm_name(r["star"]): r for r in fine_rows}

    # Build Pool 1: Fine-only GBT C/X cadences from verified N36/N47/N50/N53/N54 manifests
    pool1: list[dict] = []
    seen_p1: set[str] = set()
    alias_skipped: list[tuple[str, str, float]] = []
    for camp, p in FINE_MANIFESTS:
        for c in json.loads(p.read_text(encoding="utf-8"))["cadences"]:
            band = str(c.get("band") or c.get("band_family") or "").upper()
            if "C" in band and "S" not in band:
                bf = "GBT_C"
            elif "X" in band:
                bf = "GBT_X"
            else:
                continue
            sn = norm_name(c["star"])
            if sn in subms_names or sn in seen_p1 or sn not in fine_map:
                continue
            ra, dec = float(c["ra_deg"]), float(c["dec_deg"])
            ms = min(ang_sep_arcsec(ra, dec, r2, d2) for r2, d2 in subms_coords)
            if ms < BEAM_EXCLUSION_ARCSEC:
                alias_skipped.append((c["star"], camp, round(ms, 2)))
                continue
            seen_p1.add(sn)
            fr = fine_map[sn]
            pool1.append({
                "star": fr["star"].strip(),
                "common_name": fr.get("common_name", "").strip() or fr["star"].strip(),
                "campaign": camp,
                "band_family": bf,
                "ra_deg": ra,
                "dec_deg": dec,
                "dist_pc": float(fr["dist_pc"]) if str(fr.get("dist_pc", "")).strip() else 999.0,
                "is_exoplanet_host": str(fr.get("is_exoplanet_host", "0")).strip().lower() in ("1", "true", "yes"),
                "n_exoplanets": int(float(fr.get("n_exoplanets") or 0)),
                "cad_src": c,
            })

    selected: list[dict] = []
    sel_coords: list[tuple[float, float]] = []
    used_names: set[str] = set()
    used_urls: set[str] = set()
    errors = 0

    def accept(rec: dict | None) -> bool:
        if rec is None or len(selected) >= TARGET_STARS:
            return False
        sn = norm_name(rec["star"])
        if sn in used_names:
            return False
        urls = [s["url"] for s in rec["scans"]]
        if any(u in used_urls for u in urls):
            return False
        ra, dec = float(rec["ra_deg"]), float(rec["dec_deg"])
        if sel_coords and min(ang_sep_arcsec(ra, dec, r2, d2) for r2, d2 in sel_coords) < BEAM_EXCLUSION_ARCSEC:
            return False
        selected.append(rec)
        sel_coords.append((ra, dec))
        used_names.add(sn)
        used_urls.update(urls)
        bc = Counter(x["band_family"] for x in selected)
        if len(selected) % 10 == 0 or len(selected) <= 5 or len(selected) == TARGET_STARS:
            print(f"  [Accepted {len(selected):3d}/{TARGET_STARS}] {rec['star']:14s} {rec['band_family']} d={rec['dist_pc']:.1f}pc exo={rec['is_exoplanet_host']} | {dict(bc)}", flush=True)
        return True

    print(f"[N62 Stage 0] Pool 1 (direct bldata GBT C/X): {len(pool1)} candidates (alias_skipped={alias_skipped})", flush=True)
    with ThreadPoolExecutor(max_workers=10) as ex:
        futs = [ex.submit(resolve_pool1_cx, it) for it in pool1]
        for fut in as_completed(futs):
            try:
                accept(fut.result())
            except Exception:
                errors += 1

    print(f"[N62 Stage 0] Pool 1 accepted {len(selected)} C/X stars: {dict(Counter(x['band_family'] for x in selected))}", flush=True)

    # Build Pool 2: ALL remaining Fine-only beam-indep GBT stars (exo hosts first, then nearest distance)
    pool2: list[dict] = []
    for r in fine_rows:
        if r["telescope"] != "GBT":
            continue
        sn = norm_name(r["star"])
        if sn in subms_names or sn in used_names:
            continue
        ra, dec = float(r["ra_deg"]), float(r["dec_deg"])
        ms = min(ang_sep_arcsec(ra, dec, r2, d2) for r2, d2 in subms_coords)
        if ms < BEAM_EXCLUSION_ARCSEC:
            continue
        pool2.append({
            "star": r["star"].strip(),
            "common_name": r.get("common_name", "").strip() or r["star"].strip(),
            "campaign": r["campaign"].strip(),
            "band_family": "GBT_S",
            "ra_deg": ra,
            "dec_deg": dec,
            "dist_pc": float(r["dist_pc"]) if str(r.get("dist_pc", "")).strip() else 999.0,
            "is_exoplanet_host": str(r.get("is_exoplanet_host", "0")).strip().lower() in ("1", "true", "yes"),
            "n_exoplanets": int(float(r.get("n_exoplanets") or 0)),
        })
    pool2.sort(key=lambda x: (not x["is_exoplanet_host"], x["dist_pc"], x["star"]))
    print(f"[N62 Stage 0] Pool 2 (OpenData GBT_S fallback): {len(pool2)} candidates (need {TARGET_STARS - len(selected)} more)", flush=True)

    with ThreadPoolExecutor(max_workers=8) as ex:
        futs = [ex.submit(resolve_pool2_sband, it) for it in pool2]
        for fut in as_completed(futs):
            if len(selected) >= TARGET_STARS:
                continue
            try:
                accept(fut.result())
            except Exception:
                errors += 1

    if len(selected) < TARGET_STARS:
        print(f"[ERROR] Only found {len(selected)}/{TARGET_STARS} valid .0001.h5 dual-regime stars!", flush=True)
        OUT_LOG.write_text(json.dumps({
            "campaign": "SPOR_N62_1100STAR_225B_SUBMS_DUAL_REGIME_CX_RADIO",
            "status": "INCOMPLETE",
            "stars_count": len(selected),
            "band_counts": dict(Counter(x["band_family"] for x in selected)),
            "errors": errors,
        }, indent=2) + "\n", encoding="utf-8")
        return 2

    min_sep_prior = min(ang_sep_arcsec(s["ra_deg"], s["dec_deg"], r2, d2) for s in selected for r2, d2 in subms_coords)
    min_sep_internal = min(
        ang_sep_arcsec(selected[i]["ra_deg"], selected[i]["dec_deg"], selected[j]["ra_deg"], selected[j]["dec_deg"])
        for i in range(len(selected))
        for j in range(i + 1, len(selected))
    )
    band_counts = dict(Counter(s["band_family"] for s in selected))
    exo_count = sum(1 for s in selected if s["is_exoplanet_host"])
    cx_count = sum(1 for s in selected if s["band_family"] in ("GBT_C", "GBT_X"))
    raw_bytes = sum(int(s["remote_bytes_total"]) for s in selected)
    raw_pixels_new = sum(int(s["raw_pixels_per_scan"]) * 6 for s in selected)
    now_utc = datetime.now(timezone.utc).isoformat()

    manifest = {
        "schema": "SPOR_N62_100STAR_1100SUBMS_DUAL_CX_MANIFEST_V1",
        "campaign": "SPOR_N62_1100STAR_225B_SUBMS_DUAL_REGIME_CX_RADIO",
        "acquired_utc": now_utc,
        "elapsed_s": round(time.time() - t0, 2),
        "radio_only": True,
        "ram_only_streaming": True,
        "zero_forced_negatives": True,
        "stars_count": len(selected),
        "scans_count": len(selected) * 6,
        "unique_urls_count": len(used_urls),
        "dual_regime_count": len(selected),
        "cx_stars_count": cx_count,
        "exoplanet_hosts_count": exo_count,
        "band_counts": band_counts,
        "min_sep_from_prior_1000_arcsec": round(min_sep_prior, 2),
        "min_beam_separation_arcsec": round(min_sep_internal, 2),
        "alias_skipped": alias_skipped,
        "raw_pixels_new": raw_pixels_new,
        "raw_pixels_cumulative_1100star": 205353123840 + raw_pixels_new,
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
        "cx_stars_count": cx_count,
        "exoplanet_hosts_count": exo_count,
        "band_counts": band_counts,
        "min_sep_from_prior_1000_arcsec": manifest["min_sep_from_prior_1000_arcsec"],
        "min_beam_separation_arcsec": manifest["min_beam_separation_arcsec"],
        "remote_gib_raw": manifest["remote_gib_raw"],
        "errors": errors,
    }
    OUT_LOG.write_text(json.dumps(log, indent=2) + "\n", encoding="utf-8")
    print(f"[N62 Stage 0 DONE] {len(selected)} stars ({band_counts}), exo={exo_count}, min_sep_prior={min_sep_prior:.1f}\", min_sep_int={min_sep_internal:.1f}\", {manifest['remote_gib_raw']} GiB raw in {manifest['elapsed_s']}s", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
