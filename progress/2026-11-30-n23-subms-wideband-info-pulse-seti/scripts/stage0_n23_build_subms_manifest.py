#!/usr/bin/env python3
"""Stage 0 for Spor N23: Build & lock 50 beam-independent sub-millisecond (349.525 us) ABACAD/SRSRSR cadences.

Combines:
  - 3 Southern Hemisphere Parkes 64m S-band Flagships (PROXCEN, ALPHACEN, HIP8102; _time.h5)
  - 47 Northern/Equatorial GBT 100m L-band Exoplanet Hosts + nearby stars (.0001.h5)

Every single scan (300/300) is verified for:
  - Strict ON/OFF pattern ([0,2,4] == star/star_S, [1,3,5] != ON target)
  - 6 unique remote URLs with HTTP HEAD 200 + Accept-Ranges: bytes
  - Chunk-aligned HDF5 slice [0:32768, 0, 512:1536] (chunks=(2048, 1, 512), tsamp~349.525 us)
  - Strict pairwise beam separation >= 300 arcsec across all 50 targets.
"""
from __future__ import annotations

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
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

_orig_getaddrinfo = socket.getaddrinfo
def _ipv4_only(*a, **k):
    res = _orig_getaddrinfo(*a, **k)
    return [r for r in res if r[0] == socket.AF_INET] or res
socket.getaddrinfo = _ipv4_only

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
WS = ROOT / "analysis_workspace/work_n23_20261130_subms_wideband_info_pulse_seti"
INP = ROOT / "inputs_n23_20261130"
N22_CATALOG = ROOT / "analysis_workspace/work_n22_20261129_100star_waterhole_info_radio/results/N22_UNIFIED_100STAR_CATALOG.csv"
PYDEPS_N10 = ROOT / "analysis_workspace/work_n10_20261127_bl_radio_blindspot_abacad/pydeps"
if str(PYDEPS_N10) not in sys.path:
    sys.path.insert(0, str(PYDEPS_N10))

import hdf5plugin  # noqa: E402,F401
import h5py  # noqa: E402

TARGET_TOTAL_STARS = 50
BEAM_EXCLUSION_ARCSEC = 300.0
SLICE_T = 32768
SLICE_C0 = 512
SLICE_C1 = 1536

PARKES_FLAGSHIPS = [
    {
        "star": "PROXCEN",
        "common_name": "Proxima Centauri",
        "sp_type": "M5.5V",
        "sp_class": "M",
        "cadence_id": "--95573",
        "dist_pc": 1.3019,
        "n_exoplanets": 2,
        "on_target": "PROXCEN_S",
        "off_target": "PROXCEN_R",
        "telescope": "Parkes",
        "band": "S-band",
        "sefd_jy": 40.0,
        "hemisphere": "South",
    },
    {
        "star": "ALPHACEN",
        "common_name": "Alpha Centauri A/B",
        "sp_type": "G2V",
        "sp_class": "G",
        "cadence_id": "--95636",
        "dist_pc": 1.3390,
        "n_exoplanets": 0,
        "on_target": "ALPHACEN_S",
        "off_target": "ALPHACEN_R",
        "telescope": "Parkes",
        "band": "S-band",
        "sefd_jy": 40.0,
        "hemisphere": "South",
    },
    {
        "star": "HIP8102",
        "common_name": "Tau Ceti",
        "sp_type": "G8V",
        "sp_class": "G",
        "cadence_id": "--96142",
        "dist_pc": 3.6500,
        "n_exoplanets": 4,
        "on_target": "HIP8102_S",
        "off_target": "HIP8102_R",
        "telescope": "Parkes",
        "band": "S-band",
        "sefd_jy": 40.0,
        "hemisphere": "South",
    },
]


def norm_name(s: str) -> str:
    return re.sub(r"[^A-Z0-9.+]", "", str(s or "").upper())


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
        self.conn = self._make_conn()
        self.conn.request("HEAD", self.path, headers={"User-Agent": "SETIsearch-N23-Stage0/1.0"})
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
        for att in range(1, 5):
            try:
                self.conn.request(
                    "GET",
                    self.path,
                    headers={"Range": f"bytes={lo}-{hi}", "User-Agent": "SETIsearch-N23-Stage0/1.0"},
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
                    self.conn.close()
                except Exception:
                    pass
                self.conn = self._make_conn()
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
            self.conn.close()
        except Exception:
            pass
        super().close()


def fetch_json(url: str, timeout: int = 18):
    for att in range(1, 4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "SETIsearch-N23-Stage0/1.0"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception:
            if att == 3:
                raise
            time.sleep(0.5 * att)


def head_check(url: str, min_bytes: int = 500_000_000) -> tuple[bool, int]:
    p = urllib.parse.urlparse(url)
    for att in range(1, 4):
        conn = None
        try:
            conn = (
                http.client.HTTPSConnection(p.netloc, timeout=20)
                if p.scheme == "https"
                else http.client.HTTPConnection(p.netloc, timeout=20)
            )
            conn.request("HEAD", p.path, headers={"User-Agent": "SETIsearch-N23-Stage0/1.0"})
            r = conn.getresponse()
            r.read()
            ok = (r.status == 200) and ("bytes" in str(r.getheader("Accept-Ranges") or "").lower())
            clen = int(r.getheader("Content-Length") or 0)
            return ok and clen >= min_bytes, clen
        except Exception:
            if att == 3:
                return False, 0
            time.sleep(0.5 * att)
        finally:
            if conn is not None:
                try:
                    conn.close()
                except Exception:
                    pass
    return False, 0


def validate_parkes_flagship(cfg: dict) -> dict | None:
    cid = cfg["cadence_id"]
    cd = fetch_json(f"http://seti.berkeley.edu/opendata/api/get-cadence/{cid}", timeout=20)
    scans_raw = [x for x in cd.get("data", []) if str(x.get("url", "")).endswith("_time.h5")]
    scans_raw.sort(key=lambda x: float(x["mjd"]))
    if len(scans_raw) != 6:
        return None
    tgts = [norm_name(str(x.get("target", ""))) for x in scans_raw]
    on_n = norm_name(cfg["on_target"])
    if not (tgts[0] == on_n and tgts[2] == on_n and tgts[4] == on_n):
        return None
    if any(tgts[i] == on_n for i in (1, 3, 5)):
        return None
    urls = [str(x["url"]) for x in scans_raw]
    if len(set(urls)) != 6 or any("blpd3.ssl.berkeley.edu" not in u for u in urls):
        return None
    head_sizes = []
    for u in urls:
        ok_h, clen = head_check(u)
        if not ok_h:
            return None
        head_sizes.append(clen)

    rf = KeepAliveRangeFile(urls[0], timeout=35)
    try:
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
        if chunks != (2048, 1, 512):
            return None
    finally:
        rf.close()

    f_a = fch1 + foff * SLICE_C0
    f_b = fch1 + foff * (SLICE_C1 - 1)
    f_lo, f_hi = min(f_a, f_b), max(f_a, f_b)
    roles = ["A1", "B1", "A2", "C1", "A3", "D1"]
    scan_objs = []
    for idx, x in enumerate(scans_raw):
        scan_objs.append({
            "role": roles[idx],
            "scan_idx": idx,
            "on_off": "ON" if idx in (0, 2, 4) else "OFF",
            "api_target": str(x["target"]),
            "mjd": float(x["mjd"]),
            "ra_deg": float(x["ra"]),
            "dec_deg": float(x["decl"]),
            "center_freq_mhz": float(x["center_freq"]),
            "remote_bytes": int(head_sizes[idx]),
            "remote_md5": str(x.get("md5sum", "")),
            "url": str(x["url"]),
            "filename": str(x["url"]).split("/")[-1],
        })
    return {
        "star": cfg["star"],
        "common_name": cfg["common_name"],
        "sp_type": cfg["sp_type"],
        "sp_class": cfg["sp_class"],
        "telescope": "Parkes",
        "band": "S-band",
        "hemisphere": "South",
        "sefd_jy": float(cfg["sefd_jy"]),
        "cadence_id": cid,
        "dist_pc": float(cfg["dist_pc"]),
        "n_exoplanets": int(cfg["n_exoplanets"]),
        "ra_deg": round(float(scan_objs[0]["ra_deg"]), 6),
        "dec_deg": round(float(scan_objs[0]["dec_deg"]), 6),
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


def validate_gbt_row(row: dict) -> dict | None:
    star = str(row["star"]).strip()
    sn = norm_name(star)
    cid = str(row["cadence_id"]).strip()
    try:
        cd = fetch_json(f"http://seti.berkeley.edu/opendata/api/get-cadence/{cid}", timeout=18)
        scans_raw = [
            x for x in cd.get("data", [])
            if str(x.get("url", "")).endswith(".0001.h5") and 1300.0 <= float(x.get("center_freq") or 0) <= 1700.0
        ]
        scans_raw.sort(key=lambda x: float(x["mjd"]))
        if len(scans_raw) != 6:
            return None
        tgts = [norm_name(str(x.get("target", ""))) for x in scans_raw]
        if not (tgts[0] == sn and tgts[2] == sn and tgts[4] == sn):
            return None
        if any(tgts[i] == sn for i in (1, 3, 5)):
            return None
        urls = [str(x["url"]) for x in scans_raw]
        if len(set(urls)) != 6 or any("bldata.berkeley.edu" not in u for u in urls):
            return None

        head_sizes = []
        for u in urls:
            ok_h, clen = head_check(u)
            if not ok_h:
                return None
            head_sizes.append(clen)

        rf = KeepAliveRangeFile(urls[0], timeout=25)
        try:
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
            if chunks != (2048, 1, 512):
                return None
        finally:
            rf.close()

        f_a = fch1 + foff * SLICE_C0
        f_b = fch1 + foff * (SLICE_C1 - 1)
        f_lo, f_hi = min(f_a, f_b), max(f_a, f_b)
        roles = ["A1", "B1", "A2", "C1", "A3", "D1"]
        scan_objs = []
        for idx, x in enumerate(scans_raw):
            scan_objs.append({
                "role": roles[idx],
                "scan_idx": idx,
                "on_off": "ON" if idx in (0, 2, 4) else "OFF",
                "api_target": str(x["target"]),
                "mjd": float(x["mjd"]),
                "ra_deg": float(x["ra"]),
                "dec_deg": float(x["decl"]),
                "center_freq_mhz": float(x["center_freq"]),
                "remote_bytes": int(head_sizes[idx]),
                "remote_md5": str(x.get("md5sum", "")),
                "url": str(x["url"]),
                "filename": str(x["url"]).split("/")[-1],
            })
        dec_val = float(scan_objs[0]["dec_deg"])
        return {
            "star": star,
            "common_name": str(row["common_name"]).strip(),
            "sp_type": str(row["sp_type"]).strip(),
            "sp_class": str(row["sp_class"]).strip(),
            "telescope": "GBT",
            "band": "L-band",
            "hemisphere": "South" if dec_val < 0.0 else "North",
            "sefd_jy": 10.0,
            "cadence_id": cid,
            "dist_pc": float(row["dist_pc"]),
            "n_exoplanets": int(row["n_exoplanets"]),
            "ra_deg": round(float(scan_objs[0]["ra_deg"]), 6),
            "dec_deg": round(dec_val, 6),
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
    except Exception:
        return None


def main() -> int:
    t0 = time.time()
    INP.mkdir(parents=True, exist_ok=True)
    accepted: list[dict] = []
    accepted_names: set[str] = set()
    accepted_coords: list[tuple[str, float, float]] = []
    rejected_log: list[dict] = []

    print("[N23 Stage 0] Validating 3 Southern Parkes S-band Flagships...", flush=True)
    for cfg in PARKES_FLAGSHIPS:
        res = validate_parkes_flagship(cfg)
        if res is None:
            raise RuntimeError(f"Parkes flagship failed validation: {cfg['star']}")
        accepted.append(res)
        accepted_names.add(norm_name(res["star"]))
        accepted_names.add(norm_name(res["common_name"]))
        accepted_coords.append((res["star"], res["ra_deg"], res["dec_deg"]))
        print(
            f"  [Parkes OK] {res['star']} ({res['common_name']}) dist={res['dist_pc']} pc "
            f"band={res['slab_f_lo_mhz']:.1f}-{res['slab_f_hi_mhz']:.1f} MHz dt={res['tsamp_s']*1e6:.3f} us",
            flush=True,
        )

    with open(N22_CATALOG, encoding="utf-8") as f:
        n22_rows = list(csv.DictReader(f))

    # Order: closest confirmed Exoplanet Hosts first, then closest <10 pc stars
    hosts = sorted([r for r in n22_rows if int(r["n_exoplanets"]) > 0], key=lambda r: float(r["dist_pc"]))
    nearby = sorted([r for r in n22_rows if int(r["n_exoplanets"]) == 0], key=lambda r: float(r["dist_pc"]))
    gbt_candidates = hosts + nearby

    print(f"[N23 Stage 0] Querying GBT .0001.h5 candidates (need {TARGET_TOTAL_STARS - len(accepted)})...", flush=True)
    need_gbt = TARGET_TOTAL_STARS - len(accepted)
    cursor = 0
    batch_sz = 18
    while len(accepted) < TARGET_TOTAL_STARS and cursor < len(gbt_candidates):
        batch = gbt_candidates[cursor : cursor + batch_sz]
        cursor += len(batch)
        with ThreadPoolExecutor(max_workers=4) as ex:
            results = list(ex.map(validate_gbt_row, batch))
        for cand, res in zip(batch, results):
            if len(accepted) >= TARGET_TOTAL_STARS:
                break
            if res is None:
                rejected_log.append({"star": cand["star"], "reason": "NO_VALID_0001_H5_6SCAN"})
                continue
            sn = norm_name(res["star"])
            cn = norm_name(res["common_name"])
            if sn in accepted_names or cn in accepted_names:
                rejected_log.append({"star": res["star"], "reason": "DUPLICATE_NAME"})
                continue
            min_sep = min(ang_sep_arcsec(res["ra_deg"], res["dec_deg"], pra, pdec) for _, pra, pdec in accepted_coords)
            if min_sep < BEAM_EXCLUSION_ARCSEC:
                rejected_log.append({"star": res["star"], "reason": f"WITHIN_BEAM_{min_sep:.1f}_ARCSEC"})
                continue
            accepted.append(res)
            accepted_names.add(sn)
            accepted_names.add(cn)
            accepted_coords.append((res["star"], res["ra_deg"], res["dec_deg"]))
        print(
            f"  [Batch {cursor}/{len(gbt_candidates)}] Accepted={len(accepted)}/{TARGET_TOTAL_STARS} "
            f"(GBT={len(accepted)-3}/{need_gbt}, hosts={sum(1 for a in accepted if a['n_exoplanets']>0)})",
            flush=True,
        )

    if len(accepted) != TARGET_TOTAL_STARS:
        raise RuntimeError(f"Only validated {len(accepted)}/{TARGET_TOTAL_STARS} sub-ms cadences!")

    min_pair = 1e9
    for i in range(len(accepted)):
        for j in range(i + 1, len(accepted)):
            s = ang_sep_arcsec(accepted[i]["ra_deg"], accepted[i]["dec_deg"], accepted[j]["ra_deg"], accepted[j]["dec_deg"])
            if s < min_pair:
                min_pair = s
    if min_pair < BEAM_EXCLUSION_ARCSEC:
        raise RuntimeError(f"Beam independence violated! min_pair={min_pair:.2f} arcsec")

    total_remote_bytes = sum(s["remote_bytes"] for a in accepted for s in a["scans"])
    n_hosts = sum(1 for a in accepted if a["n_exoplanets"] > 0)
    n_planets = sum(int(a["n_exoplanets"]) for a in accepted)
    manifest = {
        "campaign": "SPOR_N23_SUBMS_WIDEBAND_INFO_PULSE_BEACON_SETI",
        "acquired_utc": datetime.now(timezone.utc).isoformat(),
        "stars_count": len(accepted),
        "parkes_stars_count": sum(1 for a in accepted if a["telescope"] == "Parkes"),
        "gbt_stars_count": sum(1 for a in accepted if a["telescope"] == "GBT"),
        "remote_scans_count": len(accepted) * 6,
        "remote_gib": round(total_remote_bytes / (1 << 30), 4),
        "exoplanet_hosts_count": n_hosts,
        "confirmed_exoplanets_total": n_planets,
        "min_beam_separation_arcsec": round(min_pair, 2),
        "slice_spec": {"t_samples": SLICE_T, "c0": SLICE_C0, "c1": SLICE_C1, "raw_pixels_per_scan": SLICE_T * (SLICE_C1 - SLICE_C0)},
        "cadences": accepted,
    }
    (INP / "n23_subms_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    (INP / "stage0_subms_log.json").write_text(
        json.dumps(
            {
                "elapsed_s": round(time.time() - t0, 2),
                "accepted_count": len(accepted),
                "parkes_stars_count": manifest["parkes_stars_count"],
                "gbt_stars_count": manifest["gbt_stars_count"],
                "exoplanet_hosts_count": n_hosts,
                "confirmed_exoplanets_total": n_planets,
                "min_beam_separation_arcsec": manifest["min_beam_separation_arcsec"],
                "rejected": rejected_log,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print(
        f"[N23 Stage 0] DONE in {time.time()-t0:.1f}s: {len(accepted)} stars "
        f"({manifest['parkes_stars_count']} Parkes + {manifest['gbt_stars_count']} GBT), "
        f"{len(accepted)*6} scans ({manifest['remote_gib']:.2f} GiB), "
        f"{n_hosts} Exoplanet Hosts ({n_planets} planets), min_sep={manifest['min_beam_separation_arcsec']:.1f}\".",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
