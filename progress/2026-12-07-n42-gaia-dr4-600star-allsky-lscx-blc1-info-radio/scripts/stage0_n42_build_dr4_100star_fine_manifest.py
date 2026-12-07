#!/usr/bin/env python3
"""
Spor N42 Stage 0: Build 100-Star Live Gaia DR4 Fine-Channel Radio-SETI Manifest
directly from https://bldata.berkeley.edu/pipeline/ (zero dependency on the
currently unavailable seti.berkeley.edu/opendata/api/).

Selects 100 untouched, beam-independent (>= 300 arcsec from all 500 prior
fine-channel stars across N11A..N41 and from each other) Gaia DR4 ranked stars
with live verified 6-scan consecutive ABACAD `.0000.h5` cadences across GBT
L/S/C/X bands (2-slab Schelling dual-chunk manifest, 128 blocks/star = 12,800
blocks total). Zero raw HDF5 files written to disk; verified strictly via
HTTP HEAD + KeepAliveRangeFile HDF5 header reads.
"""
from __future__ import annotations

import csv
import http.client
import io
import json
import math
import os
import re
import sys
import threading
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")
os.environ.setdefault("NUMEXPR_NUM_THREADS", "1")

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
PYDEPS = ROOT / "analysis_workspace/work_n10_20261127_bl_radio_blindspot_abacad/pydeps"
if PYDEPS.exists():
    sys.path.insert(0, str(PYDEPS))

import h5py
import hdf5plugin  # noqa: F401

WS42 = ROOT / "analysis_workspace/work_n42_20261207_gaia_dr4_600star_allsky_lscx_blc1_info_radio"
WS31 = ROOT / "analysis_workspace/work_n31_20261202_gaia_dr4_day0_bl_crossmatch"
INP42 = ROOT / "inputs_n42_20261207"
RANKED_CSV = WS31 / "results/N31_LIVE_DR4_RANKED_TARGETS.csv"
DR3_FALLBACK_CSV = ROOT / "analysis_workspace/work_n24_20261130_gaia_dr4_bl_radio_readiness/results/N24_DRYRUN_DR3_RANKED_TARGETS.csv"
BLDATA_PIPELINE_URL = "https://bldata.berkeley.edu/pipeline/"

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
]

TARGET_COUNT = 100
CHUNK_SIZE = 1048576
BEAM_EXCLUSION_ARCSEC = 300.0
USER_AGENT = "SETIsearch-N42-Stage0/2.0"

BAND_SPECS = {
    "GBT_L": ("HI_1420", 1420.4058, "OH_1666", 1666.4000, 10.0),
    "GBT_S": ("S_2295", 2295.0000, "S_2695", 2695.0000, 12.0),
    "GBT_C": ("PI_HI_4462", 4462.3363, "CH3OH_6668", 6668.5192, 10.0),
    "GBT_X": ("HE3_8665", 8665.6499, "X_10650", 10650.0000, 15.0),
}

FILE_PAT = re.compile(r"^.*?_(\d{5})_(\d{5})_(.+?)_(\d{4})(?:\.gpuspec)?\.0000\.h5$")


def norm_name(s: str) -> str:
    return re.sub(r"[^A-Z0-9.+]", "", str(s or "").upper())


def is_true(val) -> bool:
    return str(val or "").strip().lower() in ("true", "1", "yes", "t")


def ang_sep_arcsec(ra1: float, dec1: float, ra2: float, dec2: float) -> float:
    r1, d1, r2, d2 = map(math.radians, (ra1, dec1, ra2, dec2))
    ca = math.sin(d1) * math.sin(d2) + math.cos(d1) * math.cos(d2) * math.cos(r1 - r2)
    return math.degrees(math.acos(max(-1.0, min(1.0, ca)))) * 3600.0


class KeepAliveRangeFile(io.RawIOBase):
    """Persistent HTTP/HTTPS Keep-Alive reader for zero-disk HDF5 verification."""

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


def fetch_text(url: str, timeout: int = 15) -> str:
    for att in range(1, 4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read().decode("utf-8", "replace")
        except Exception:
            if att == 3:
                return ""
            time.sleep(0.5 * att)
    return ""


def head_check(url: str) -> tuple[bool, int]:
    p = urllib.parse.urlparse(url)
    for att in range(1, 3):
        conn = None
        try:
            conn = http.client.HTTPSConnection(p.netloc, timeout=15) if p.scheme == "https" else http.client.HTTPConnection(p.netloc, timeout=15)
            path = p.path + ("?" + p.query if p.query else "")
            conn.request("HEAD", path, headers={"User-Agent": USER_AGENT})
            r = conn.getresponse()
            r.read()
            ok = (r.status == 200) and ("bytes" in str(r.getheader("Accept-Ranges") or "").lower())
            clen = int(r.getheader("Content-Length") or 0)
            return ok and clen > 10_000_000, clen
        except Exception:
            time.sleep(0.4 * att)
        finally:
            if conn is not None:
                try:
                    conn.close()
                except Exception:
                    pass
    return False, 0


def classify_band_and_slabs(fch1: float, foff: float, n_chans: int) -> dict | None:
    f2 = fch1 + foff * (n_chans - 1)
    f_lo, f_hi = min(fch1, f2), max(fch1, f2)
    if f_lo <= 1418.0 and f_hi >= 1669.0:
        family = "GBT_L"
    elif f_lo <= 2292.0 and f_hi >= 2698.0:
        family = "GBT_S"
    elif f_lo <= 4460.0 and f_hi >= 6671.0:
        family = "GBT_C"
    elif f_lo <= 8662.0 and f_hi >= 10653.0:
        family = "GBT_X"
    else:
        return None

    sa_nm, sa_tgt, sb_nm, sb_tgt, sefd = BAND_SPECS[family]

    def chunk_bounds(f_target: float) -> tuple[int, int, float, float]:
        idx = int(round((f_target - fch1) / foff))
        c0 = (idx // CHUNK_SIZE) * CHUNK_SIZE
        c1 = c0 + CHUNK_SIZE
        if not (0 <= c0 < c1 <= n_chans):
            raise ValueError(f"Chunk [{c0},{c1}] out of [0,{n_chans}] for f={f_target}")
        fa, fb = fch1 + foff * c0, fch1 + foff * (c1 - 1)
        flo_c, fhi_c = min(fa, fb), max(fa, fb)
        if not (flo_c <= f_target <= fhi_c):
            raise ValueError(f"Window [{flo_c},{fhi_c}] misses target {f_target}")
        return c0, c1, round(flo_c, 6), round(fhi_c, 6)

    try:
        c0_a, c1_a, flo_a, fhi_a = chunk_bounds(sa_tgt)
        c0_b, c1_b, flo_b, fhi_b = chunk_bounds(sb_tgt)
    except ValueError:
        return None

    return {
        "band_family": family,
        "sefd_jy": sefd,
        "slab_a_name": sa_nm,
        "slab_a_target_mhz": sa_tgt,
        "slab_a_c0": c0_a,
        "slab_a_c1": c1_a,
        "slab_a_f_lo_mhz": flo_a,
        "slab_a_f_hi_mhz": fhi_a,
        "slab_b_name": sb_nm,
        "slab_b_target_mhz": sb_tgt,
        "slab_b_c0": c0_b,
        "slab_b_c1": c1_b,
        "slab_b_f_lo_mhz": flo_b,
        "slab_b_f_hi_mhz": fhi_b,
    }


DR3_DIST_MAP: dict[str, float] = {}
if DR3_FALLBACK_CSV.exists():
    with DR3_FALLBACK_CSV.open("r", encoding="utf-8", newline="") as _fh:
        for _r in csv.DictReader(_fh):
            if _r.get("dist_pc"):
                DR3_DIST_MAP[_r["star"]] = round(float(_r["dist_pc"]), 4)


def query_fallback_dist_pc(star: str, dr4_sid: str, dr3_sid: str) -> tuple[float, str]:
    if star in DR3_DIST_MAP:
        return DR3_DIST_MAP[star], "DR3_FALLBACK"
    for schema_tbl, id_col in (("gaiadr4.nss_two_body_orbit", dr4_sid), ("gaiadr3.gaia_source", dr3_sid)):
        if not id_col:
            continue
        adql = f"SELECT parallax FROM {schema_tbl} WHERE source_id = {id_col}"
        payload = urllib.parse.urlencode({"REQUEST": "doQuery", "LANG": "ADQL", "FORMAT": "csv", "QUERY": adql}).encode("utf-8")
        for url in ("https://gea.esac.esa.int/tap-server/tap/sync", "https://gaia.ari.uni-heidelberg.de/tap/sync"):
            try:
                req = urllib.request.Request(url, data=payload, headers={"User-Agent": USER_AGENT})
                with urllib.request.urlopen(req, timeout=15) as r:
                    txt = r.read().decode("utf-8", "replace")
                if txt.lstrip()[:5] == "<":
                    continue
                for rr in csv.DictReader(io.StringIO(txt)):
                    plx = rr.get("parallax")
                    if plx and float(plx) > 0.1:
                        return round(1000.0 / float(plx), 4), ("DR4_NSS" if "gaiadr4" in schema_tbl else "DR3_FALLBACK")
            except Exception:
                time.sleep(0.4)
    raise RuntimeError(f"Could not resolve distance for star={star} dr4={dr4_sid} dr3={dr3_sid}")


HOLDING_LOCK = threading.Lock()
HOLDING_CACHE: dict[str, list[dict]] = {}


def get_session_fine_files(sess: str) -> list[dict]:
    with HOLDING_LOCK:
        if sess in HOLDING_CACHE:
            return HOLDING_CACHE[sess]
    hurl = f"{BLDATA_PIPELINE_URL}{sess}/holding/"
    html = fetch_text(hurl, timeout=15)
    parsed: list[dict] = []
    if html:
        seen_fn: set[str] = set()
        for fn in re.findall(r'href="([^"]+\.0000\.h5)"', html):
            fn_clean = fn.split("/")[-1]
            if fn_clean in seen_fn:
                continue
            m = FILE_PAT.match(fn_clean)
            if not m:
                continue
            seen_fn.add(fn_clean)
            mjd_i, sec_i, tgt_s, seq_s = int(m.group(1)), int(m.group(2)), m.group(3), int(m.group(4))
            mjd = float(mjd_i) + float(sec_i) / 86400.0
            parsed.append({
                "filename": fn_clean,
                "url": hurl + fn_clean,
                "target": tgt_s,
                "norm_target": norm_name(tgt_s),
                "mjd": mjd,
                "seq": seq_s,
            })
        parsed.sort(key=lambda x: (x["mjd"], x["seq"]))
    with HOLDING_LOCK:
        HOLDING_CACHE[sess] = parsed
    return parsed


def find_abacad_in_session(star: str, sess: str) -> list[dict] | None:
    files = get_session_fine_files(sess)
    if len(files) < 6:
        return None
    hn = norm_name(star)
    for i in range(0, len(files) - 5):
        grp = files[i : i + 6]
        t_on = [grp[k]["norm_target"] for k in (0, 2, 4)]
        t_off = [grp[k]["norm_target"] for k in (1, 3, 5)]
        if not all(t == hn for t in t_on):
            continue
        if any(t == hn for t in t_off):
            continue
        if len({x["url"] for x in grp}) != 6:
            continue
        # Ensure consecutive scans within the same ABACAD observation (~5 min spacing, <= 4500s total)
        span_s = (grp[-1]["mjd"] - grp[0]["mjd"]) * 86400.0
        if span_s < 600.0 or span_s > 4500.0:
            continue
        dts = [(grp[k + 1]["mjd"] - grp[k]["mjd"]) * 86400.0 for k in range(5)]
        if any(dt < 120.0 or dt > 1200.0 for dt in dts):
            continue
        return grp
    return None


def verify_bldata_cadence(star_row: dict, sessions: list[str]) -> dict | None:
    star = star_row["star"].strip()
    ra = float(star_row["ra_deg"])
    dec = float(star_row["dec_deg"])
    for sess in sessions:
        grp = find_abacad_in_session(star, sess)
        if grp is None:
            continue
        head_sizes = []
        ok_all = True
        for x in grp:
            ok_h, clen = head_check(x["url"])
            if not ok_h:
                ok_all = False
                break
            head_sizes.append(clen)
        if not ok_all:
            continue

        rf = KeepAliveRangeFile(grp[0]["url"])
        try:
            with h5py.File(rf, "r") as hf:
                ds = hf["data"]
                at = dict(ds.attrs)
                shp = list(ds.shape)
                if len(shp) < 3 or int(shp[0]) < 8 or int(shp[0]) > 256 or int(shp[2]) < 1_000_000:
                    continue
                hdr = {
                    "shape": shp,
                    "chunks": list(ds.chunks) if ds.chunks else None,
                    "fch1_mhz": float(at["fch1"]),
                    "foff_mhz": float(at["foff"]),
                    "tsamp_s": float(at["tsamp"]),
                }
        except Exception:
            continue
        finally:
            rf.close()

        slab_info = classify_band_and_slabs(hdr["fch1_mhz"], hdr["foff_mhz"], int(hdr["shape"][2]))
        if slab_info is None:
            continue

        roles = ["A1", "B1", "A2", "C1", "A3", "D1"]
        other_sess = [s for s in sessions if s != sess]
        return {
            "cadence_id": f"{sess}_{grp[0]['seq']}",
            "session_id": sess,
            "session_holding_url": f"{BLDATA_PIPELINE_URL}{sess}/holding/",
            "other_sessions": other_sess,
            "telescope": "GBT",
            "center_freq_mhz": round(hdr["fch1_mhz"] + 0.5 * hdr["foff_mhz"] * int(hdr["shape"][2]), 3),
            "scan0_hdf5_header": hdr,
            "slab_info": slab_info,
            "scans": [
                {
                    "role": roles[idx],
                    "on_off": "ON" if idx in (0, 2, 4) else "OFF",
                    "api_target": x["target"],
                    "mjd": round(x["mjd"], 6),
                    "ra_deg": ra,
                    "dec_deg": dec,
                    "remote_bytes": head_sizes[idx],
                    "url": x["url"],
                    "filename": x["filename"],
                    "seq": x["seq"],
                }
                for idx, x in enumerate(grp)
            ],
        }
    return None


def _probe_worker(args: tuple[dict, list[str]]) -> tuple[dict, dict | None]:
    row, sessions = args
    return row, verify_bldata_cadence(row, sessions)


def build_target_entry(star_row: dict, fine_cad: dict, source_tag: str) -> dict:
    star = star_row["star"].strip()
    ra = float(star_row["ra_deg"])
    dec = float(star_row["dec_deg"])
    dr4_sid = str(star_row["target_source_id"])
    dr3_sid = str(star_row["dr3_source_id"])
    if star_row.get("dist_pc"):
        dist_pc = round(float(star_row["dist_pc"]), 4)
        dist_src = "DR4"
    else:
        dist_pc, dist_src = query_fallback_dist_pc(star, dr4_sid, dr3_sid)

    hdr = fine_cad["scan0_hdf5_header"]
    sl = fine_cad["slab_info"]
    ruwe = float(star_row["ruwe"]) if star_row.get("ruwe") else 1.0
    n_exo = int(star_row.get("pre_dr4_n_exoplanets") or 0)
    pre_exo = is_true(star_row.get("pre_dr4_exoplanet_host"))
    gaia_exo = is_true(star_row.get("gaia_exoplanet_cand"))
    if gaia_exo and n_exo == 0:
        n_exo = 1
    is_exo = bool(pre_exo or gaia_exo or n_exo > 0)

    return {
        "star": star,
        "bl_query_target": star_row.get("bl_query_target") or star,
        "common_name": star_row.get("common_name") or star,
        "dr3_source_id": dr3_sid,
        "dr4_source_id": dr4_sid,
        "priority_tier": star_row["priority_tier"],
        "priority_cohort": source_tag,
        "band_family": sl["band_family"],
        "telescope": "GBT",
        "sefd_jy": sl["sefd_jy"],
        "ra_deg": ra,
        "dec_deg": dec,
        "dist_pc": dist_pc,
        "dist_source": dist_src,
        "ruwe": round(ruwe, 3),
        "pre_dr4_exoplanet_host": pre_exo,
        "gaia_exoplanet_cand": gaia_exo,
        "is_exoplanet_host": is_exo,
        "new_exo_vs_nasa": is_true(star_row.get("new_exo_vs_nasa")),
        "nss_any": is_true(star_row.get("nss_any")),
        "new_vs_dr3_nss": is_true(star_row.get("new_vs_dr3_nss")),
        "etz_now": is_true(star_row.get("etz_now")),
        "etz_any_5kyr": is_true(star_row.get("etz_any_5kyr")),
        "n_exoplanets": n_exo,
        "cadence_id": fine_cad["cadence_id"],
        "session_id": fine_cad["session_id"],
        "session_holding_url": fine_cad["session_holding_url"],
        "other_sessions": fine_cad["other_sessions"],
        "center_freq_mhz": fine_cad["center_freq_mhz"],
        "scan0_hdf5_header": hdr,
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
        "scans": fine_cad["scans"],
    }


def main() -> int:
    t0 = time.time()
    INP42.mkdir(parents=True, exist_ok=True)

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
            if c.get("dr3_source_id"):
                prior_dr3.add(str(c["dr3_source_id"]))
            ra_v = c.get("ra_deg")
            dec_v = c.get("dec_deg")
            if (ra_v is None or dec_v is None) and c.get("scans"):
                ra_v = c["scans"][0].get("ra_deg")
                dec_v = c["scans"][0].get("dec_deg")
            if ra_v is not None and dec_v is not None and nm not in prior_coords_map:
                prior_coords_map[nm] = (float(ra_v), float(dec_v))

    prior_coords = [(nm, rc[0], rc[1]) for nm, rc in sorted(prior_coords_map.items())]
    assert len(prior_stars) == 500, f"Expected 500 prior fine stars, got {len(prior_stars)}"
    assert len(prior_coords) == 500, f"Expected 500 prior coords, got {len(prior_coords)}"

    # Parse bldata.berkeley.edu/pipeline/ index once
    html = fetch_text(BLDATA_PIPELINE_URL, timeout=25)
    if not html:
        raise RuntimeError(f"Failed to fetch {BLDATA_PIPELINE_URL}")
    sess_rows = re.findall(r'<tr><td><a href="([^"]+)">[^<]+</a></td><td>\s*([^<]*)\s*</td></tr>', html)
    tgt_to_sessions: dict[str, list[str]] = {}
    for sess, tgts in sess_rows:
        for t in tgts.split():
            tu = norm_name(t)
            if tu and not tu.endswith("OFF"):
                lst = tgt_to_sessions.setdefault(tu, [])
                if sess not in lst:
                    lst.append(sess)
    print(f"[Stage 0] Indexed {len(sess_rows)} GBT sessions ({len(tgt_to_sessions)} targets) from bldata/pipeline/", flush=True)

    ranked_rows = list(csv.DictReader(RANKED_CSV.open("r", encoding="utf-8", newline="")))
    pool: list[tuple[dict, list[str]]] = []
    skip_log: list[dict] = []

    for row in ranked_rows:
        st = row["star"].strip()
        d3 = str(row["dr3_source_id"])
        if st in prior_stars or norm_name(st) in prior_norm or (d3 and d3 in prior_dr3) or is_true(row.get("covered_fine_n10_n30")):
            continue
        sess_list = tgt_to_sessions.get(norm_name(st), [])
        if not sess_list:
            continue
        ra, dec = float(row["ra_deg"]), float(row["dec_deg"])
        if any(ang_sep_arcsec(ra, dec, pra, pdec) < BEAM_EXCLUSION_ARCSEC for _, pra, pdec in prior_coords):
            skip_log.append({"star": st, "reason": "BEAM_PRIOR_500_LT_300"})
            continue
        pool.append((row, sess_list))

    print(f"[Stage 0] Pre-filtered disjoint vs 500 prior on bldata/pipeline/: {len(pool)} candidate stars", flush=True)

    accepted: list[dict] = []
    accepted_names: set[str] = set()
    accepted_dr3: set[str] = set()
    accepted_coords: list[tuple[str, float, float]] = []

    idx_cur = 0
    batch_size = 18
    with ThreadPoolExecutor(max_workers=6) as ex:
        while len(accepted) < TARGET_COUNT and idx_cur < len(pool):
            batch = [(r, ss) for (r, ss) in pool[idx_cur : idx_cur + batch_size] if r["star"].strip() not in accepted_names]
            idx_cur += batch_size
            if not batch:
                continue
            for row, vc in ex.map(_probe_worker, batch):
                if len(accepted) >= TARGET_COUNT:
                    break
                st = row["star"].strip()
                d3 = str(row["dr3_source_id"])
                ra, dec = float(row["ra_deg"]), float(row["dec_deg"])
                if st in accepted_names or (d3 and d3 in accepted_dr3):
                    continue
                if any(ang_sep_arcsec(ra, dec, ara, adec) < BEAM_EXCLUSION_ARCSEC for _, ara, adec in accepted_coords):
                    skip_log.append({"star": st, "reason": "BEAM_PEER_LT_300"})
                    continue
                if vc is None:
                    skip_log.append({"star": st, "reason": "NO_LIVE_6SCAN_BLDATA"})
                    continue
                ent = build_target_entry(row, vc, f"DR4_{row['priority_tier']}")
                accepted.append(ent)
                accepted_names.add(st)
                if d3:
                    accepted_dr3.add(d3)
                accepted_coords.append((st, ra, dec))
                print(
                    f"  [GBT {len(accepted):03d}/{TARGET_COUNT}] {st:11s} ({ent['band_family']:5s}, "
                    f"{ent['priority_tier'][:12]}, exo={ent['is_exoplanet_host']}, nss={ent['nss_any']}, "
                    f"etz={ent['etz_any_5kyr']}, d={ent['dist_pc']:.2f}pc, sess={ent['session_id']})",
                    flush=True,
                )

    assert len(accepted) == TARGET_COUNT, f"Expected {TARGET_COUNT} stars, got {len(accepted)}"

    min_int = min(
        ang_sep_arcsec(accepted[i]["ra_deg"], accepted[i]["dec_deg"], accepted[j]["ra_deg"], accepted[j]["dec_deg"])
        for i in range(len(accepted))
        for j in range(i + 1, len(accepted))
    )
    min_prior = min(
        ang_sep_arcsec(a["ra_deg"], a["dec_deg"], pra, pdec)
        for a in accepted
        for _, pra, pdec in prior_coords
    )
    assert min_int >= BEAM_EXCLUSION_ARCSEC, f"min_int={min_int}"
    assert min_prior >= BEAM_EXCLUSION_ARCSEC, f"min_prior={min_prior}"

    total_bytes = sum(sum(int(sc["remote_bytes"]) for sc in c["scans"]) for c in accepted)
    band_counts = {bf: sum(1 for c in accepted if c["band_family"] == bf) for bf in ("GBT_L", "GBT_S", "GBT_C", "GBT_X")}

    manifest = {
        "campaign": "SPOR_N42_GAIA_DR4_600STAR_ALLSKY_LSCX_BLC1_INFO_RADIO",
        "source_mode": "BLDATA_PIPELINE_DIRECT",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "stars_count": len(accepted),
        "scans_count": sum(len(c["scans"]) for c in accepted),
        "slabs_per_star": 2,
        "blocks_total": len(accepted) * 128,
        "band_counts": band_counts,
        "south_declination_count": sum(1 for c in accepted if float(c["dec_deg"]) < 0.0),
        "exoplanet_hosts_count": sum(1 for c in accepted if c["is_exoplanet_host"]),
        "gaia_exoplanet_hosts_count": sum(1 for c in accepted if c["gaia_exoplanet_cand"]),
        "pre_dr4_exoplanet_hosts_count": sum(1 for c in accepted if c["pre_dr4_exoplanet_host"]),
        "new_exo_vs_nasa_count": sum(1 for c in accepted if c["new_exo_vs_nasa"]),
        "nss_orbits_count": sum(1 for c in accepted if c["nss_any"]),
        "new_vs_dr3_nss_count": sum(1 for c in accepted if c["new_vs_dr3_nss"]),
        "etz_any_5kyr_count": sum(1 for c in accepted if c["etz_any_5kyr"]),
        "etz_now_count": sum(1 for c in accepted if c["etz_now"]),
        "remote_tib_raw": round(total_bytes / (1 << 40), 4),
        "min_beam_separation_arcsec": round(min_int, 2),
        "min_sep_from_prior_500_arcsec": round(min_prior, 2),
        "cadences": accepted,
    }
    man_path = INP42 / "n42_dr4_100star_fine_manifest.json"
    man_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    s0_log = {
        "created_utc": manifest["created_utc"],
        "elapsed_s": round(time.time() - t0, 2),
        "accepted_count": len(accepted),
        "scans_count": manifest["scans_count"],
        "blocks_total": manifest["blocks_total"],
        "band_counts": band_counts,
        "south_declination_count": manifest["south_declination_count"],
        "exoplanet_hosts_count": manifest["exoplanet_hosts_count"],
        "gaia_exoplanet_hosts_count": manifest["gaia_exoplanet_hosts_count"],
        "pre_dr4_exoplanet_hosts_count": manifest["pre_dr4_exoplanet_hosts_count"],
        "new_exo_vs_nasa_count": manifest["new_exo_vs_nasa_count"],
        "nss_orbits_count": manifest["nss_orbits_count"],
        "new_vs_dr3_nss_count": manifest["new_vs_dr3_nss_count"],
        "etz_any_5kyr_count": manifest["etz_any_5kyr_count"],
        "etz_now_count": manifest["etz_now_count"],
        "min_beam_separation_arcsec": manifest["min_beam_separation_arcsec"],
        "min_sep_from_prior_500_arcsec": manifest["min_sep_from_prior_500_arcsec"],
        "remote_tib_raw": manifest["remote_tib_raw"],
        "skipped_count": len(skip_log),
        "skipped_samples": skip_log[:80],
    }
    (INP42 / "stage0_n42_log.json").write_text(json.dumps(s0_log, indent=2) + "\n", encoding="utf-8")
    print("[Stage 0] DONE:", json.dumps({k: v for k, v in s0_log.items() if k != "skipped_samples"}, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
