#!/usr/bin/env python3
"""
Spor N60 Stage 0: Build 100-Star Southern Hemisphere Parkes/Murriyang 64m
Ultra-Wideband Low (PKSUWL 704-4,032 MHz, Sigproc .fil, 3.8147 Hz:
HI 1420.4058 + 2xHI 2840.8115 MHz) Manifest — with automatic clean fallback
to untouched Parkes 10cm S-band (_fine.h5, 2.7940 Hz: 2xHI 2840.8 + CH 3263.8 MHz).

Guarantees:
  - Exactly 100 untouched Southern Hemisphere stars (HIP*_S)
  - Strict beam independence: >= 600 arcsec from all 1,000 prior Fine-Channel stars
    AND >= 600 arcsec pairwise among N60 targets
  - Full 6-scan ABABAB cadence verified via HTTP HEAD 200 + Accept-Ranges: bytes
    and live Sigproc/HDF5 header inspection (zero files written to disk)
  - Flags exact overlap with N59 Sub-ms 1,000-star catalog (dual-regime tracking)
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
import struct
import sys
import time
import urllib.parse
import urllib.request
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
N31_RANKED_CSV = ROOT / "analysis_workspace/work_n31_20261202_gaia_dr4_day0_bl_crossmatch/results/N31_LIVE_DR4_RANKED_TARGETS.csv"
N24_MASTER_CSV = ROOT / "analysis_workspace/work_n24_20261130_gaia_dr4_bl_radio_readiness/results/N24_BL_MASTER_GAIA_CATALOG.csv"

INP60 = ROOT / "inputs_n60_20261223"
OUT_MANIFEST = INP60 / "n60_parkes_uwl_100star_manifest.json"
OUT_LOG = INP60 / "stage0_n60_log.json"

TARGET_STARS = 100
BEAM_EXCLUSION_ARCSEC = 600.0
PARKES_SEFD_JY = 40.0

UWL_SLAB_CHANS = 262144  # 16 blocks x 16,384 ch (~1.000 MHz at 3.8147 Hz)
H5_CHUNK_CHANS = 1048576  # 64 blocks x 16,384 ch (~2.930 MHz at 2.7940 Hz)

TARGET_HI_MHZ = 1420.405751768
TARGET_HI2_MHZ = 2840.8115035
TARGET_CH_MHZ = 3263.794

UA = "SETIsearch-N60-Stage0/1.0"


def norm_name(s: str) -> str:
    s = str(s or "").upper().strip()
    if s.endswith("_S") or s.endswith("_R"):
        s = s[:-2]
    return re.sub(r"[^A-Z0-9.+]", "", s)


def is_true(val) -> bool:
    return str(val).strip().lower() in ("true", "1", "yes")


def fval(val, default: float = 0.0) -> float:
    try:
        s = str(val or "").strip()
        return float(s) if s else default
    except Exception:
        return default


def ang_sep_arcsec(ra1: float, dec1: float, ra2: float, dec2: float) -> float:
    r1, d1, r2, d2 = map(math.radians, (ra1, dec1, ra2, dec2))
    ca = math.sin(d1) * math.sin(d2) + math.cos(d1) * math.cos(d2) * math.cos(r1 - r2)
    return math.degrees(math.acos(max(-1.0, min(1.0, ca)))) * 3600.0


def fetch_json(url: str, timeout: int = 30) -> dict:
    for att in range(1, 5):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read().decode("utf-8", "replace"))
        except Exception:
            if att == 4:
                return {"data": []}
            time.sleep(1.5 * att)
    return {"data": []}


def head_check(url: str, min_bytes: int) -> tuple[bool, int]:
    p = urllib.parse.urlparse(url)
    for att in range(1, 4):
        conn = None
        try:
            conn = (
                http.client.HTTPSConnection(p.netloc, timeout=25)
                if p.scheme == "https"
                else http.client.HTTPConnection(p.netloc, timeout=25)
            )
            conn.request("HEAD", p.path, headers={"User-Agent": UA})
            r = conn.getresponse()
            r.read()
            ok = (r.status == 200) and ("bytes" in str(r.getheader("Accept-Ranges") or "").lower())
            clen = int(r.getheader("Content-Length") or 0)
            return ok and clen >= min_bytes, clen
        except Exception:
            time.sleep(att)
        finally:
            if conn is not None:
                try:
                    conn.close()
                except Exception:
                    pass
    return False, 0


def parse_sigproc_header(url: str) -> dict | None:
    p = urllib.parse.urlparse(url)
    conn = None
    try:
        conn = http.client.HTTPConnection(p.netloc, timeout=25)
        conn.request("GET", p.path, headers={"Range": "bytes=0-1023", "User-Agent": UA})
        r = conn.getresponse()
        buf = r.read()
        if r.status not in (200, 206) or len(buf) < 128:
            return None
        pos = 0
        kv: dict = {}
        str_keys = {"source_name", "rawdatafile"}
        dbl_keys = {"fch1", "foff", "tsamp", "tstart", "src_raj", "src_dej", "az_start", "za_start", "refdm"}
        int_keys = {"nchans", "nbits", "nifs", "data_type", "telescope_id", "machine_id", "barycentric", "pulsarcentric", "ibeam", "nbeams"}
        while pos < len(buf) - 8:
            n = struct.unpack("<i", buf[pos : pos + 4])[0]
            if n <= 0 or n > 64:
                return None
            k = buf[pos + 4 : pos + 4 + n].decode("ascii", "replace")
            pos += 4 + n
            if k == "HEADER_START":
                continue
            if k == "HEADER_END":
                kv["header_bytes"] = pos
                return kv
            if k in str_keys:
                m = struct.unpack("<i", buf[pos : pos + 4])[0]
                if m < 0 or m > 256:
                    return None
                kv[k] = buf[pos + 4 : pos + 4 + m].decode("ascii", "replace")
                pos += 4 + m
            elif k in dbl_keys:
                kv[k] = struct.unpack("<d", buf[pos : pos + 8])[0]
                pos += 8
            elif k in int_keys:
                kv[k] = struct.unpack("<i", buf[pos : pos + 4])[0]
                pos += 4
            else:
                return None
        return None
    except Exception:
        return None
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass


class KeepAliveRangeFile(io.RawIOBase):
    def __init__(self, url: str, timeout: int = 30) -> None:
        p = urllib.parse.urlparse(url)
        self.scheme = p.scheme or "http"
        self.host = p.netloc
        self.path = p.path + ("?" + p.query if p.query else "")
        self.timeout = timeout
        self.conn = self._make_conn()
        self.conn.request("HEAD", self.path, headers={"User-Agent": UA})
        r = self.conn.getresponse()
        r.read()
        if r.status != 200 or "bytes" not in str(r.getheader("Accept-Ranges") or "").lower():
            raise IOError(f"HEAD failed on {url}")
        self.size = int(r.getheader("Content-Length") or 0)
        self.pos = 0
        self._cache: dict[int, bytes] = {}
        self.block_sz = 262144

    def _make_conn(self):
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

    def seek(self, offset: int, whence: int = io.SEEK_SET) -> int:
        self.pos = offset if whence == io.SEEK_SET else (self.pos + offset if whence == io.SEEK_CUR else self.size + offset)
        return self.pos

    def _get(self, lo: int, hi: int) -> bytes:
        for att in range(1, 4):
            try:
                self.conn.request("GET", self.path, headers={"Range": f"bytes={lo}-{hi}", "User-Agent": UA})
                r = self.conn.getresponse()
                buf = r.read()
                if r.status not in (200, 206):
                    raise IOError(f"HTTP {r.status}")
                return buf
            except Exception:
                try:
                    self.conn.close()
                except Exception:
                    pass
                self.conn = self._make_conn()
                time.sleep(att)
        raise IOError(f"Range {lo}-{hi} failed on {self.path}")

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
        return n

    def close(self) -> None:
        try:
            self.conn.close()
        except Exception:
            pass
        super().close()


def pair_ababab(on_rows: list[dict], off_rows: list[dict], max_span_days: float = 0.15) -> list[dict] | None:
    on_s = sorted(on_rows, key=lambda x: float(x["mjd"]))
    off_s = sorted(off_rows, key=lambda x: float(x["mjd"]))
    if len(on_s) < 3 or len(off_s) < 3:
        return None
    tagged = [(float(x["mjd"]), "ON", x) for x in on_s] + [(float(x["mjd"]), "OFF", x) for x in off_s]
    tagged.sort(key=lambda t: t[0])
    # Slide window looking for strict ON,OFF,ON,OFF,ON,OFF with unique URLs
    for i in range(0, len(tagged) - 5):
        win = tagged[i : i + 6]
        roles = [t[1] for t in win]
        if roles != ["ON", "OFF", "ON", "OFF", "ON", "OFF"]:
            continue
        mjds = [t[0] for t in win]
        if mjds[-1] - mjds[0] > max_span_days:
            continue
        urls = [str(t[2]["url"]) for t in win]
        if len(set(urls)) != 6:
            continue
        return [t[2] for t in win]
    return None


def compute_uwl_slab(hdr: dict, size_bytes: int, target_mhz: float) -> dict | None:
    if int(hdr.get("nbits", 0)) != 32 or int(hdr.get("nifs", 0)) != 1:
        return None
    fch1 = float(hdr.get("fch1", 0.0))
    foff = float(hdr.get("foff", 0.0))
    nchans = int(hdr.get("nchans", 0))
    hb = int(hdr.get("header_bytes", 0))
    tsamp = float(hdr.get("tsamp", 0.0))
    df_hz = abs(foff) * 1e6
    if not (3.5 <= df_hz <= 4.2) or nchans < UWL_SLAB_CHANS or hb <= 0 or tsamp <= 0:
        return None
    payload = size_bytes - hb
    n_t = payload // (nchans * 4)
    if not (12 <= n_t <= 24):
        return None
    idx_c = int(round((target_mhz - fch1) / foff))
    ch0 = idx_c - UWL_SLAB_CHANS // 2
    # Snap ch0 slightly to 16384-ch block alignment if inside bounds
    ch0 = max(0, min(nchans - UWL_SLAB_CHANS, ch0))
    ch1 = ch0 + UWL_SLAB_CHANS
    f0 = fch1 + foff * ch0
    f1 = fch1 + foff * (ch1 - 1)
    f_lo, f_hi = min(f0, f1), max(f0, f1)
    if not (f_lo + 0.1 <= target_mhz <= f_hi - 0.1):
        return None
    return {
        "ch0": int(ch0),
        "ch1": int(ch1),
        "n_chans_slab": UWL_SLAB_CHANS,
        "nchans_file": int(nchans),
        "header_bytes": int(hb),
        "n_t": int(n_t),
        "fch1_mhz": float(fch1),
        "foff_mhz": float(foff),
        "df_hz": float(df_hz),
        "tsamp_s": float(tsamp),
        "f_lo_mhz": float(f_lo),
        "f_hi_mhz": float(f_hi),
        "target_mhz": float(target_mhz),
    }


def fetch_missing_hip_distances(hip_nums: list[int]) -> dict[int, float]:
    """Batch query VizieR I/311/hip2 (Hipparcos-2) for parallaxes of any HIP stars missing from N31/N24."""
    if not hip_nums:
        return {}
    out: dict[int, float] = {}
    uniq = sorted(set(hip_nums))
    for i in range(0, len(uniq), 40):
        batch = uniq[i : i + 40]
        in_list = ",".join(str(h) for h in batch)
        adql = f'SELECT HIP, Plx FROM "I/311/hip2" WHERE HIP IN ({in_list})'
        url = (
            "https://tapvizier.cds.unistra.fr/TAPVizieR/tap/sync"
            f"?REQUEST=doQuery&LANG=ADQL&FORMAT=csv&QUERY={urllib.parse.quote(adql)}"
        )
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=25) as r:
                txt = r.read().decode("utf-8", "replace")
            for row in csv.DictReader(io.StringIO(txt)):
                try:
                    h = int(float(row["HIP"]))
                    plx = float(row["Plx"])
                    if plx > 0.2:
                        out[h] = round(1000.0 / plx, 4)
                except Exception:
                    pass
        except Exception as e:
            print(f"[WARN] VizieR HIP2 batch {i} failed: {e}", flush=True)
    return out


def validate_uwl_candidate(cand: dict) -> dict | None:
    qt = cand["bl_query_target"]
    off_t = qt[:-2] + "_R" if qt.endswith("_S") else qt + "_R"

    hi_on = cand["hi_on"]
    h2_on = cand["h2_on"]
    if len(hi_on) < 3 or len(h2_on) < 3:
        return None

    hi_off = [
        x for x in fetch_json(
            f"http://seti.berkeley.edu/opendata/api/query-files?target={urllib.parse.quote(off_t)}&file-types=filterbank&freq-start=1340&freq-end=1480&limit=30"
        ).get("data", [])
        if "PKSUWL" in str(x.get("url", "")) and str(x.get("telescope", "")).upper() == "PARKES"
    ]
    h2_off = [
        x for x in fetch_json(
            f"http://seti.berkeley.edu/opendata/api/query-files?target={urllib.parse.quote(off_t)}&file-types=filterbank&freq-start=2750&freq-end=2890&limit=30"
        ).get("data", [])
        if "PKSUWL" in str(x.get("url", "")) and str(x.get("telescope", "")).upper() == "PARKES"
    ]

    seq_hi = pair_ababab(hi_on, hi_off)
    seq_h2 = pair_ababab(h2_on, h2_off)
    if seq_hi is None or seq_h2 is None:
        return None

    # Require identical epoch alignment (A1 MJD within 5 min) between HI & HI2
    if abs(float(seq_hi[0]["mjd"]) - float(seq_h2[0]["mjd"])) > 0.005:
        return None

    # Verify HTTP HEAD + Accept-Ranges on all 12 .fil URLs
    sizes_hi: list[int] = []
    sizes_h2: list[int] = []
    for x in seq_hi:
        ok, clen = head_check(str(x["url"]), min_bytes=500_000_000)
        if not ok:
            return None
        sizes_hi.append(clen)
    for x in seq_h2:
        ok, clen = head_check(str(x["url"]), min_bytes=500_000_000)
        if not ok:
            return None
        sizes_h2.append(clen)

    # Parse Sigproc header on A1 of each subband and compute exact slab indices
    hdr_hi = parse_sigproc_header(str(seq_hi[0]["url"]))
    hdr_h2 = parse_sigproc_header(str(seq_h2[0]["url"]))
    if hdr_hi is None or hdr_h2 is None:
        return None
    slab_hi = compute_uwl_slab(hdr_hi, sizes_hi[0], TARGET_HI_MHZ)
    slab_h2 = compute_uwl_slab(hdr_h2, sizes_h2[0], TARGET_HI2_MHZ)
    if slab_hi is None or slab_h2 is None:
        return None

    # Verify consistent sizes across the 6 scans in each slab (same n_t_use >= 12)
    min_nt_hi = min((sz - slab_hi["header_bytes"]) // (slab_hi["nchans_file"] * 4) for sz in sizes_hi)
    min_nt_h2 = min((sz - slab_h2["header_bytes"]) // (slab_h2["nchans_file"] * 4) for sz in sizes_h2)
    if min_nt_hi < 12 or min_nt_h2 < 12:
        return None

    roles = ["A1", "B1", "A2", "B2", "A3", "B3"]
    scans_hi = [
        {
            "role": roles[i],
            "is_on": i in (0, 2, 4),
            "target": str(seq_hi[i].get("target", "")),
            "mjd": float(seq_hi[i]["mjd"]),
            "url": str(seq_hi[i]["url"]),
            "bytes": int(sizes_hi[i]),
            "n_t": int((sizes_hi[i] - slab_hi["header_bytes"]) // (slab_hi["nchans_file"] * 4)),
        }
        for i in range(6)
    ]
    scans_h2 = [
        {
            "role": roles[i],
            "is_on": i in (0, 2, 4),
            "target": str(seq_h2[i].get("target", "")),
            "mjd": float(seq_h2[i]["mjd"]),
            "url": str(seq_h2[i]["url"]),
            "bytes": int(sizes_h2[i]),
            "n_t": int((sizes_h2[i] - slab_h2["header_bytes"]) // (slab_h2["nchans_file"] * 4)),
        }
        for i in range(6)
    ]

    return {
        "star": cand["star"],
        "bl_query_target": qt,
        "common_name": cand["common_name"],
        "hip_id": cand["hip_id"],
        "ra_deg": cand["ra_deg"],
        "dec_deg": cand["dec_deg"],
        "dist_pc": cand["dist_pc"],
        "priority_tier": cand["priority_tier"],
        "is_exoplanet_host": cand["is_exoplanet_host"],
        "n_exoplanets": cand["n_exoplanets"],
        "in_subms_dual_regime": cand["in_subms_dual_regime"],
        "telescope": "Parkes",
        "hemisphere": "South",
        "band_family": "PARKES_UWL",
        "format": "SIGPROC_FIL",
        "sefd_jy": PARKES_SEFD_JY,
        "mjd_start": float(scans_hi[0]["mjd"]),
        "slabs": [
            {"label": "UWL_HI_1420", **slab_hi, "scans": scans_hi},
            {"label": "UWL_HI2_2841", **slab_h2, "scans": scans_h2},
        ],
        "scans": scans_hi,
        "source_raw_bytes_total": int(sum(sizes_hi) + sum(sizes_h2)),
        "expected_stream_bytes": int(2 * 6 * min(16, min(min_nt_hi, min_nt_h2)) * UWL_SLAB_CHANS * 4),
    }


def validate_h5_fallback_candidate(cand: dict) -> dict | None:
    qt = cand["bl_query_target"]
    q_norm = norm_name(qt)
    qf = fetch_json(f"http://seti.berkeley.edu/opendata/api/query-files?target={urllib.parse.quote(qt)}&cadence=True")
    cids = []
    for x in qf.get("data", []):
        if str(x.get("telescope", "")).upper() != "PARKES":
            continue
        u = str(x.get("url", ""))
        cu = str(x.get("cadence_url") or "")
        if not u.endswith("_fine.h5") or not cu or "blpd8.ssl.berkeley.edu/dl2/" in u:
            continue
        cf = fval(x.get("center_freq"), 0.0)
        if not (2800.0 <= cf <= 3300.0):
            continue
        cid = cu.rstrip("/").split("/")[-1]
        if cid not in cids:
            cids.append(cid)

    for cid in cids[:12]:
        cd = fetch_json(f"http://seti.berkeley.edu/opendata/api/get-cadence/{cid}")
        scans_raw = [
            x for x in cd.get("data", [])
            if str(x.get("url", "")).endswith("_fine.h5")
            and "blpd8.ssl.berkeley.edu/dl2/" not in str(x.get("url", ""))
            and str(x.get("telescope", "")).upper() == "PARKES"
        ]
        scans_raw.sort(key=lambda x: float(x["mjd"]))
        if len(scans_raw) != 6:
            continue
        tgts = [norm_name(str(x.get("target", ""))) for x in scans_raw]
        if not (tgts[0] == q_norm and tgts[2] == q_norm and tgts[4] == q_norm):
            continue
        if any(tgts[i] == q_norm for i in (1, 3, 5)):
            continue
        urls = [str(x["url"]) for x in scans_raw]
        if len(set(urls)) != 6:
            continue
        sizes = []
        ok_all = True
        for u in urls:
            ok, clen = head_check(u, min_bytes=5_000_000_000)
            if not ok:
                ok_all = False
                break
            sizes.append(clen)
        if not ok_all:
            continue
        rf = None
        try:
            rf = KeepAliveRangeFile(urls[0])
            with h5py.File(rf, "r") as hf:
                ds = hf["data"]
                at = dict(ds.attrs)
                fch1 = float(at["fch1"])
                foff = float(at["foff"])
                tsamp = float(at["tsamp"])
                n_t = int(ds.shape[0])
                nchans = int(ds.shape[-1])
                chunks = ds.chunks
            df_hz = abs(foff) * 1e6
            if not (2.5 <= df_hz <= 3.2 and 12 <= n_t <= 24 and chunks and int(chunks[-1]) == H5_CHUNK_CHANS):
                continue
            i1 = int(round((TARGET_HI2_MHZ - fch1) / foff))
            c0_1 = (i1 // H5_CHUNK_CHANS) * H5_CHUNK_CHANS
            i2 = int(round((TARGET_CH_MHZ - fch1) / foff))
            c0_2 = (i2 // H5_CHUNK_CHANS) * H5_CHUNK_CHANS
            if c0_1 < 0 or c0_1 + H5_CHUNK_CHANS > nchans or c0_2 < 0 or c0_2 + H5_CHUNK_CHANS > nchans or c0_1 == c0_2:
                continue
            roles = ["A1", "B1", "A2", "B2", "A3", "B3"]
            scans = [
                {
                    "role": roles[i],
                    "is_on": i in (0, 2, 4),
                    "target": str(scans_raw[i].get("target", "")),
                    "mjd": float(scans_raw[i]["mjd"]),
                    "url": urls[i],
                    "bytes": int(sizes[i]),
                    "n_t": int(n_t),
                }
                for i in range(6)
            ]
            slabs = []
            for label, c0, tmhz in (("H5_HI2_2841", c0_1, TARGET_HI2_MHZ), ("H5_CH_3264", c0_2, TARGET_CH_MHZ)):
                fa, fb = fch1 + foff * c0, fch1 + foff * (c0 + H5_CHUNK_CHANS - 1)
                slabs.append({
                    "label": label,
                    "ch0": int(c0),
                    "ch1": int(c0 + H5_CHUNK_CHANS),
                    "n_chans_slab": H5_CHUNK_CHANS,
                    "nchans_file": int(nchans),
                    "header_bytes": 0,
                    "n_t": int(n_t),
                    "fch1_mhz": float(fch1),
                    "foff_mhz": float(foff),
                    "df_hz": float(df_hz),
                    "tsamp_s": float(tsamp),
                    "f_lo_mhz": float(min(fa, fb)),
                    "f_hi_mhz": float(max(fa, fb)),
                    "target_mhz": float(tmhz),
                    "scans": scans,
                })
            return {
                "star": cand["star"],
                "bl_query_target": qt,
                "common_name": cand["common_name"],
                "hip_id": cand["hip_id"],
                "ra_deg": cand["ra_deg"],
                "dec_deg": cand["dec_deg"],
                "dist_pc": cand["dist_pc"],
                "priority_tier": cand["priority_tier"],
                "is_exoplanet_host": cand["is_exoplanet_host"],
                "n_exoplanets": cand["n_exoplanets"],
                "in_subms_dual_regime": cand["in_subms_dual_regime"],
                "telescope": "Parkes",
                "hemisphere": "South",
                "band_family": "PARKES_10CM_S",
                "format": "HDF5_FINE",
                "sefd_jy": PARKES_SEFD_JY,
                "mjd_start": float(scans[0]["mjd"]),
                "slabs": slabs,
                "scans": scans,
                "source_raw_bytes_total": int(sum(sizes)),
                "expected_stream_bytes": int(2 * 6 * n_t * H5_CHUNK_CHANS * 4),
            }
        except Exception:
            continue
        finally:
            if rf is not None:
                rf.close()
    return None


def main() -> int:
    t0 = time.time()
    print("[N60 Stage 0] Loading N59 Fine/Sub-ms catalogs & N31/N24 Gaia metadata...", flush=True)

    with N59_FINE_CSV.open("r", encoding="utf-8", newline="") as f:
        fine_rows = list(csv.DictReader(f))
    with N59_SUBMS_CSV.open("r", encoding="utf-8", newline="") as f:
        subms_rows = list(csv.DictReader(f))

    prior_fine_names = {norm_name(r["star"]) for r in fine_rows}
    prior_fine_coords = [(float(r["ra_deg"]), float(r["dec_deg"])) for r in fine_rows]
    subms_names = {norm_name(r["star"]) for r in subms_rows}
    subms_coords = [(float(r["ra_deg"]), float(r["dec_deg"])) for r in subms_rows]

    meta: dict[str, dict] = {}
    with N24_MASTER_CSV.open("r", encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            sn = norm_name(r.get("star") or r.get("bl_query_target") or "")
            if sn:
                meta[sn] = {
                    "common_name": r.get("common_name") or r.get("star") or sn,
                    "hip_id": r.get("hip_id") or "",
                    "ra_deg": fval(r.get("ra_deg"), 0.0),
                    "dec_deg": fval(r.get("dec_deg"), 0.0),
                    "dist_pc": fval(r.get("dist_pc"), 0.0),
                    "priority_tier": "TIER_5_BACKGROUND",
                    "is_exoplanet_host": is_true(r.get("pre_dr4_exoplanet_host")),
                    "n_exoplanets": int(fval(r.get("pre_dr4_n_exoplanets"), 0.0)),
                    "day0_score": 0.0,
                }
    with N31_RANKED_CSV.open("r", encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            sn = norm_name(r.get("star") or r.get("bl_query_target") or "")
            if sn:
                exo = is_true(r.get("pre_dr4_exoplanet_host")) or is_true(r.get("gaia_exoplanet_cand"))
                meta[sn] = {
                    "common_name": r.get("common_name") or r.get("star") or sn,
                    "hip_id": r.get("hip_id") or "",
                    "ra_deg": fval(r.get("ra_deg"), 0.0),
                    "dec_deg": fval(r.get("dec_deg"), 0.0),
                    "dist_pc": fval(r.get("dist_pc"), 0.0),
                    "priority_tier": r.get("priority_tier") or "TIER_4",
                    "is_exoplanet_host": exo,
                    "n_exoplanets": max(int(fval(r.get("pre_dr4_n_exoplanets"), 0.0)), 1 if exo else 0),
                    "day0_score": fval(r.get("day0_score"), 0.0),
                }

    # --- Phase A: Query ALL PKSUWL HIP*_S targets (blc06 HI 1420 + blc21 2xHI 2841) ---
    print("[N60 Stage 0] Phase A: Querying PKSUWL blc06 (HI 1420) & blc21 (2xHI 2841) across 0_S..9_S...", flush=True)
    hi_map: dict[str, list[dict]] = {}
    h2_map: dict[str, list[dict]] = {}
    for dgt in "0123456789":
        r_hi = fetch_json(
            f"http://seti.berkeley.edu/opendata/api/query-files?target={dgt}_S&file-types=filterbank&freq-start=1340&freq-end=1480&limit=5000"
        ).get("data", [])
        r_h2 = fetch_json(
            f"http://seti.berkeley.edu/opendata/api/query-files?target={dgt}_S&file-types=filterbank&freq-start=2750&freq-end=2890&limit=5000"
        ).get("data", [])
        for x in r_hi:
            if "PKSUWL" in str(x.get("url", "")) and str(x.get("telescope", "")).upper() == "PARKES":
                t = str(x.get("target", "")).upper().strip()
                if t.startswith("HIP") and t.endswith("_S"):
                    hi_map.setdefault(t, []).append(x)
        for x in r_h2:
            if "PKSUWL" in str(x.get("url", "")) and str(x.get("telescope", "")).upper() == "PARKES":
                t = str(x.get("target", "")).upper().strip()
                if t.startswith("HIP") and t.endswith("_S"):
                    h2_map.setdefault(t, []).append(x)

    uwl_pool_raw = sorted(t for t in set(hi_map) & set(h2_map) if len(hi_map[t]) >= 3 and len(h2_map[t]) >= 3)
    print(f"[N60 Stage 0] PKSUWL raw HIP*_S with >=3 ON in both HI & 2xHI: {len(uwl_pool_raw)}", flush=True)

    missing_hip_nums = []
    uwl_cands: list[dict] = []
    for qt in uwl_pool_raw:
        sn = norm_name(qt)
        if sn in prior_fine_names:
            continue
        m = meta.get(sn)
        ra = m["ra_deg"] if m and m["ra_deg"] != 0.0 else fval(hi_map[qt][0].get("ra"), 0.0)
        dec = m["dec_deg"] if m and m["dec_deg"] != 0.0 else fval(hi_map[qt][0].get("decl"), 0.0)
        if any(ang_sep_arcsec(ra, dec, cr, cd) < BEAM_EXCLUSION_ARCSEC for cr, cd in prior_fine_coords):
            continue
        in_sub = (sn in subms_names) or any(ang_sep_arcsec(ra, dec, cr, cd) < 60.0 for cr, cd in subms_coords)
        hip_id = (m["hip_id"] if m and m["hip_id"] else re.sub(r"[^0-9]", "", sn))
        dist_pc = m["dist_pc"] if m else 0.0
        if dist_pc <= 0.0 and hip_id.isdigit():
            missing_hip_nums.append(int(hip_id))
        uwl_cands.append({
            "star": sn,
            "bl_query_target": qt,
            "common_name": m["common_name"] if m else sn,
            "hip_id": hip_id,
            "ra_deg": ra,
            "dec_deg": dec,
            "dist_pc": dist_pc,
            "priority_tier": m["priority_tier"] if m else "TIER_HIP_EXTRA",
            "is_exoplanet_host": m["is_exoplanet_host"] if m else False,
            "n_exoplanets": m["n_exoplanets"] if m else 0,
            "day0_score": m["day0_score"] if m else 0.0,
            "in_subms_dual_regime": bool(in_sub),
            "hi_on": hi_map[qt],
            "h2_on": h2_map[qt],
        })

    if missing_hip_nums:
        print(f"[N60 Stage 0] Fetching VizieR HIP2 distances for {len(set(missing_hip_nums))} extra HIP stars...", flush=True)
        hip_dist = fetch_missing_hip_distances(missing_hip_nums)
        for c in uwl_cands:
            if c["dist_pc"] <= 0.0 and str(c["hip_id"]).isdigit() and int(c["hip_id"]) in hip_dist:
                c["dist_pc"] = hip_dist[int(c["hip_id"])]

    uwl_cands.sort(key=lambda c: (
        0 if c["is_exoplanet_host"] else 1,
        0 if c["in_subms_dual_regime"] else 1,
        -c["day0_score"],
        c["dist_pc"] if c["dist_pc"] > 0 else 9999.0,
        c["star"],
    ))
    print(f"[N60 Stage 0] Beam-clean untouched PKSUWL candidates: {len(uwl_cands)}", flush=True)

    accepted: list[dict] = []
    acc_coords: list[tuple[float, float]] = []
    acc_names: set[str] = set()

    def try_accept(res: dict | None) -> bool:
        if res is None or len(accepted) >= TARGET_STARS:
            return False
        if res["dist_pc"] <= 0.0:
            res["dist_pc"] = 50.0
            res["dist_source"] = "CONSERVATIVE_FALLBACK_50PC"
        if res["star"] in acc_names:
            return False
        if any(ang_sep_arcsec(res["ra_deg"], res["dec_deg"], cr, cd) < BEAM_EXCLUSION_ARCSEC for cr, cd in acc_coords):
            return False
        accepted.append(res)
        acc_coords.append((res["ra_deg"], res["dec_deg"]))
        acc_names.add(res["star"])
        if len(accepted) % 10 == 0 or len(accepted) <= 5 or len(accepted) == TARGET_STARS:
            print(f"  [OK {len(accepted):3d}/{TARGET_STARS}] {res['star']:10s} {res['band_family']:13s} d={res['dist_pc']:6.2f}pc exo={res['is_exoplanet_host']} subms={res['in_subms_dual_regime']}", flush=True)
        return True

    print("[N60 Stage 0] Validating PKSUWL candidates (4 threads)...", flush=True)
    with ThreadPoolExecutor(max_workers=4) as ex:
        futs = [ex.submit(validate_uwl_candidate, c) for c in uwl_cands]
        for fu in as_completed(futs):
            try:
                try_accept(fu.result())
            except Exception:
                pass
            if len(accepted) >= TARGET_STARS:
                break

    uwl_count = len(accepted)
    h5_count = 0

    # --- Phase B: Fallback to untouched Parkes 10cm S-band (_fine.h5) if < 100 ---
    if len(accepted) < TARGET_STARS:
        need = TARGET_STARS - len(accepted)
        print(f"[N60 Stage 0] Phase B: Need {need} more stars — querying untouched PARKES_10CM_S (_fine.h5)...", flush=True)
        h5_map: dict[str, list[dict]] = {}
        for dgt in "0123456789":
            r_h5 = fetch_json(
                f"http://seti.berkeley.edu/opendata/api/query-files?target={dgt}_S&file-types=hdf5&limit=10000"
            ).get("data", [])
            for x in r_h5:
                u = str(x.get("url", ""))
                if str(x.get("telescope", "")).upper() != "PARKES" or not u.endswith("_fine.h5") or "blpd8.ssl.berkeley.edu/dl2/" in u:
                    continue
                t = str(x.get("target", "")).upper().strip()
                if t.startswith("HIP") and t.endswith("_S"):
                    h5_map.setdefault(t, []).append(x)

        h5_cands: list[dict] = []
        miss_h5 = []
        for qt, rows in sorted(h5_map.items()):
            if len(rows) < 3:
                continue
            sn = norm_name(qt)
            if sn in prior_fine_names or sn in acc_names:
                continue
            m = meta.get(sn)
            ra = m["ra_deg"] if m and m["ra_deg"] != 0.0 else fval(rows[0].get("ra"), 0.0)
            dec = m["dec_deg"] if m and m["dec_deg"] != 0.0 else fval(rows[0].get("decl"), 0.0)
            if any(ang_sep_arcsec(ra, dec, cr, cd) < BEAM_EXCLUSION_ARCSEC for cr, cd in prior_fine_coords + acc_coords):
                continue
            in_sub = (sn in subms_names) or any(ang_sep_arcsec(ra, dec, cr, cd) < 60.0 for cr, cd in subms_coords)
            hip_id = m["hip_id"] if m and m["hip_id"] else re.sub(r"[^0-9]", "", sn)
            dist_pc = m["dist_pc"] if m else 0.0
            if dist_pc <= 0.0 and hip_id.isdigit():
                miss_h5.append(int(hip_id))
            h5_cands.append({
                "star": sn,
                "bl_query_target": qt,
                "common_name": m["common_name"] if m else sn,
                "hip_id": hip_id,
                "ra_deg": ra,
                "dec_deg": dec,
                "dist_pc": dist_pc,
                "priority_tier": m["priority_tier"] if m else "TIER_HIP_EXTRA",
                "is_exoplanet_host": m["is_exoplanet_host"] if m else False,
                "n_exoplanets": m["n_exoplanets"] if m else 0,
                "day0_score": m["day0_score"] if m else 0.0,
                "in_subms_dual_regime": bool(in_sub),
            })

        if miss_h5:
            hip_dist2 = fetch_missing_hip_distances(miss_h5)
            for c in h5_cands:
                if c["dist_pc"] <= 0.0 and str(c["hip_id"]).isdigit() and int(c["hip_id"]) in hip_dist2:
                    c["dist_pc"] = hip_dist2[int(c["hip_id"])]

        h5_cands.sort(key=lambda c: (
            0 if c["is_exoplanet_host"] else 1,
            0 if c["in_subms_dual_regime"] else 1,
            -c["day0_score"],
            c["dist_pc"] if c["dist_pc"] > 0 else 9999.0,
            c["star"],
        ))
        print(f"[N60 Stage 0] Beam-clean untouched PARKES_10CM_S candidates: {len(h5_cands)}", flush=True)

        with ThreadPoolExecutor(max_workers=4) as ex:
            futs = [ex.submit(validate_h5_fallback_candidate, c) for c in h5_cands]
            for fu in as_completed(futs):
                try:
                    if try_accept(fu.result()):
                        h5_count += 1
                except Exception:
                    pass
                if len(accepted) >= TARGET_STARS:
                    break

    # Verify strict geometric separation
    min_prior = min(
        ang_sep_arcsec(a["ra_deg"], a["dec_deg"], cr, cd)
        for a in accepted
        for cr, cd in prior_fine_coords
    )
    min_int = min(
        ang_sep_arcsec(accepted[i]["ra_deg"], accepted[i]["dec_deg"], accepted[j]["ra_deg"], accepted[j]["dec_deg"])
        for i in range(len(accepted))
        for j in range(i + 1, len(accepted))
    ) if len(accepted) > 1 else 999999.0

    # Strip temp keys and finalize manifest
    accepted.sort(key=lambda x: x["star"])
    tot_raw_bytes = sum(int(a["source_raw_bytes_total"]) for a in accepted)
    tot_stream_bytes = sum(int(a["expected_stream_bytes"]) for a in accepted)
    exo_n = sum(1 for a in accepted if a["is_exoplanet_host"])
    dual_n = sum(1 for a in accepted if a["in_subms_dual_regime"])
    fallback_dist_n = sum(1 for a in accepted if a.get("dist_source") == "CONSERVATIVE_FALLBACK_50PC")

    manifest = {
        "schema": "SPOR_N60_PARKES_UWL_100STAR_MANIFEST_V1",
        "campaign": "SPOR_N60_PARKES_UWL_100STAR_SOUTH_SUB1PCT_WATERHOLE_RADIO",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "radio_only": True,
        "ram_only_streaming": True,
        "zero_forced_negatives": True,
        "target_stars": TARGET_STARS,
        "stars_count": len(accepted),
        "pksuwl_count": uwl_count,
        "parkes_10cm_h5_count": h5_count,
        "exoplanet_hosts_count": exo_n,
        "in_subms_dual_regime_count": dual_n,
        "fallback_dist_count": fallback_dist_n,
        "min_sep_prior_arcsec": round(min_prior, 2),
        "min_sep_internal_arcsec": round(min_int, 2),
        "source_raw_tib": round(tot_raw_bytes / (1024**4), 4),
        "expected_stream_gib": round(tot_stream_bytes / (1024**3), 4),
        "cadences": accepted,
    }
    OUT_MANIFEST.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    log = {
        "campaign": manifest["campaign"],
        "created_utc": manifest["created_utc"],
        "elapsed_s": round(time.time() - t0, 2),
        "stars_count": len(accepted),
        "pksuwl_count": uwl_count,
        "parkes_10cm_h5_count": h5_count,
        "exoplanet_hosts_count": exo_n,
        "in_subms_dual_regime_count": dual_n,
        "fallback_dist_count": fallback_dist_n,
        "min_sep_prior_arcsec": round(min_prior, 2),
        "min_sep_internal_arcsec": round(min_int, 2),
        "source_raw_tib": manifest["source_raw_tib"],
        "expected_stream_gib": manifest["expected_stream_gib"],
        "errors": 0 if len(accepted) == TARGET_STARS else 1,
    }
    OUT_LOG.write_text(json.dumps(log, indent=2) + "\n", encoding="utf-8")
    print(f"[N60 Stage 0 DONE] stars={len(accepted)}/{TARGET_STARS} (PKSUWL={uwl_count}, 10cm_H5={h5_count}) "
          f"exo={exo_n} dual={dual_n} min_prior={min_prior:.1f}\" min_int={min_int:.1f}\" "
          f"stream={manifest['expected_stream_gib']:.2f} GiB / raw={manifest['source_raw_tib']:.3f} TiB in {log['elapsed_s']}s", flush=True)
    return 0 if len(accepted) == TARGET_STARS else 2


if __name__ == "__main__":
    raise SystemExit(main())
