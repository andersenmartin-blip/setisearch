#!/usr/bin/env python3
"""Spor N36 (N35A) Stage 0: Build 46-Cadence (26 Distinct TESS Exoplanet Stars)
GBT 100m C/X-Band (3.95-11.10 GHz) Fine-Channel (~2.794 Hz) Radio-SETI Manifest.

Covers 4 verified 100%-live high-frequency Schelling windows across 276 scans (~17.4 TiB):
  - GBT_C (21 cadences, SEFD=10.0 Jy): Slab A = PI_HI_4462 (4462.3363 MHz) + Slab B = CH3OH_6668 (6668.5192 MHz)
  - GBT_X (25 cadences, SEFD=15.0 Jy): Slab A = HE3_8666 (8665.6499 MHz)  + Slab B = RAS_10650 (10650.0000 MHz)
"""
from __future__ import annotations

import http.client
import io
import json
import math
import os
import re
import socket
import sys
import time
import urllib.parse
import urllib.request
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")

_orig_getaddrinfo = socket.getaddrinfo


def _ipv4_only(*a, **k):
    res = _orig_getaddrinfo(*a, **k)
    return [r for r in res if r[0] == socket.AF_INET] or res


socket.getaddrinfo = _ipv4_only

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
WS36 = ROOT / "analysis_workspace/work_n36_20261204_gbt_cxband_4_11ghz_tess_exoplanet_radio"
INP36 = ROOT / "inputs_n36_20261204"
PYDEPS_N10 = ROOT / "analysis_workspace/work_n10_20261127_bl_radio_blindspot_abacad/pydeps"
if str(PYDEPS_N10) not in sys.path:
    sys.path.insert(0, str(PYDEPS_N10))

import hdf5plugin  # noqa: E402,F401
import h5py  # noqa: E402
import numpy as np  # noqa: E402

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
]

CHUNK_SIZE = 1048576
USER_AGENT = "SETIsearch-N36-Stage0/1.0"
BEAM_EXCLUSION_ARCSEC = 300.0
BASE_URLS = {
    "GBT_C": "https://bldata.berkeley.edu/bl_tess/c_band/",
    "GBT_X": "https://bldata.berkeley.edu/bl_tess/x_band/",
}
BAND_SPECS = {
    "GBT_C": ("PI_HI_4462", 4462.3363, "CH3OH_6668", 6668.5192, 10.0),
    "GBT_X": ("HE3_8666", 8665.6499, "RAS_10650", 10650.0000, 15.0),
}


def norm_name(s: str) -> str:
    return re.sub(r"[^A-Z0-9.+]", "", str(s or "").upper())


def ang_sep_arcsec(ra1: float, dec1: float, ra2: float, dec2: float) -> float:
    r1, d1, r2, d2 = map(math.radians, (ra1, dec1, ra2, dec2))
    ca = math.sin(d1) * math.sin(d2) + math.cos(d1) * math.cos(d2) * math.cos(r1 - r2)
    return math.degrees(math.acos(max(-1.0, min(1.0, ca)))) * 3600.0


class KeepAliveRangeFile(io.RawIOBase):
    """Persistent HTTPS Keep-Alive reader for zero-disk HDF5 header & live-node checks."""

    def __init__(self, url: str, timeout: int = 60) -> None:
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
        for att in range(1, 7):
            try:
                self.conn.request("GET", self.path, headers={"Range": f"bytes={lo}-{hi}", "User-Agent": USER_AGENT})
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
                time.sleep(1.5 * att)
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
                if len(self._cache) > 64:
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


def scrape_abacad_cadences(band_family: str) -> list[dict]:
    base_url = BASE_URLS[band_family]
    html = urllib.request.urlopen(urllib.request.Request(base_url, headers={"User-Agent": USER_AGENT}), timeout=30).read().decode("utf-8", "ignore")
    scans = []
    for line in html.splitlines():
        if ".0000.h5" not in line:
            continue
        m_fn = re.search(r'href="([^"]+\.0000\.h5)"', line)
        m_sz = re.search(r"</a>\s+\S+\s+\S+\s+(\S+)", line)
        if not m_fn:
            continue
        fn = m_fn.group(1)
        sz = m_sz.group(1) if m_sz else "?"
        if not ((sz.isdigit() and int(sz) >= 10_000_000_000) or sz.endswith(("G", "T"))):
            continue
        m_g = re.search(r"guppi_(\d+)_(\d+)_([A-Za-z0-9_+-]+)_(\d+)\.", fn)
        if m_g:
            scans.append((int(m_g.group(1)), int(m_g.group(2)), m_g.group(3), int(m_g.group(4)), fn))
    scans.sort()
    cads = []
    seen = set()
    for i in range(len(scans) - 5):
        w = scans[i : i + 6]
        t0 = w[0][2]
        if (
            t0.startswith("TIC")
            and w[2][2] == t0
            and w[4][2] == t0
            and not w[1][2].startswith("TIC")
            and not w[3][2].startswith("TIC")
            and not w[5][2].startswith("TIC")
            and (w[5][0] * 86400 + w[5][1]) - (w[0][0] * 86400 + w[0][1]) <= 3600
        ):
            if t0 in seen:
                continue
            seen.add(t0)
            cads.append({
                "star": t0,
                "band_family": band_family,
                "cadence_key": f"{t0}_{band_family}",
                "mjd_start": w[0][0],
                "urls": [(base_url + x[4], x[2], "ON" if j % 2 == 0 else "OFF") for j, x in enumerate(w)],
            })
    return cads


def verify_cadence_job(item: dict) -> dict:
    star = item["star"]
    bf = item["band_family"]
    slab_a_name, f_a, slab_b_name, f_b, sefd = BAND_SPECS[bf]
    roles = ["A1", "B1", "A2", "C1", "A3", "D1"]
    scan_entries = []
    ra_deg = None
    dec_deg = None
    mjd = None
    for idx, (url, tgt, on_off) in enumerate(item["urls"]):
        rf = KeepAliveRangeFile(url, timeout=35)
        try:
            if rf.size < 10_000_000_000:
                raise IOError(f"Small HDF5 {rf.size} bytes on {url}")
            with h5py.File(rf, "r") as hf:
                if "data" not in hf:
                    raise IOError(f"Missing data dataset on {url}")
                ds = hf["data"]
                at = dict(ds.attrs)
                if ds.shape[0] != 16 or ds.chunks != (1, 1, CHUNK_SIZE):
                    raise IOError(f"Unexpected shape/chunks {ds.shape}/{ds.chunks}")
                fch1 = float(at["fch1"])
                foff = float(at["foff"])
                nch = int(ds.shape[2])
                idx_a = int(round((f_a - fch1) / foff))
                idx_b = int(round((f_b - fch1) / foff))
                c0_a = (idx_a // CHUNK_SIZE) * CHUNK_SIZE
                c0_b = (idx_b // CHUNK_SIZE) * CHUNK_SIZE
                if not (0 <= c0_a <= nch - CHUNK_SIZE and 0 <= c0_b <= nch - CHUNK_SIZE):
                    raise IOError(f"Schelling window out of bounds on {url}")
                if idx == 0:
                    med_a = float(np.median(ds[0, 0, idx_a - 64 : idx_a + 64]))
                    med_b = float(np.median(ds[0, 0, idx_b - 64 : idx_b + 64]))
                    if med_a <= 0.0 or med_b <= 0.0:
                        raise IOError(f"Zero-filled node detected med_a={med_a}, med_b={med_b} on {url}")
                    ra_deg = float(at["src_raj"]) * 15.0
                    dec_deg = float(at["src_dej"])
                    mjd = float(at.get("tstart", item["mjd_start"]))
                scan_entries.append({
                    "role": roles[idx],
                    "on_off": on_off,
                    "target_name": tgt,
                    "url": url,
                    "size_bytes": int(rf.size),
                    "shape": list(ds.shape),
                    "chunks": list(ds.chunks),
                    "fch1": fch1,
                    "foff": foff,
                    "tsamp": float(at.get("tsamp", 18.253611)),
                    "mjd": float(at.get("tstart", item["mjd_start"])),
                    "c0_a": int(c0_a),
                    "c0_b": int(c0_b),
                    "slab_a_freq_mhz": float(fch1 + (c0_a + CHUNK_SIZE // 2) * foff),
                    "slab_b_freq_mhz": float(fch1 + (c0_b + CHUNK_SIZE // 2) * foff),
                })
        finally:
            rf.close()

    return {
        "star": star,
        "cadence_key": item["cadence_key"],
        "telescope": "GBT",
        "band": "C-band" if bf == "GBT_C" else "X-band",
        "band_family": bf,
        "hemisphere": "North",
        "sefd_jy": float(sefd),
        "slab_a_label": slab_a_name,
        "slab_b_label": slab_b_name,
        "slab_a_target_mhz": float(f_a),
        "slab_b_target_mhz": float(f_b),
        "ra_deg": ra_deg,
        "dec_deg": dec_deg,
        "mjd": mjd,
        "remote_gib": round(sum(s["size_bytes"] for s in scan_entries) / (1024 ** 3), 4),
        "scans": scan_entries,
    }


def query_gaia_cone(ra_deg: float, dec_deg: float) -> dict:
    for table, rel in [("gaiadr4.gaia_source", "Gaia DR4"), ("gaiadr3.gaia_source", "Gaia DR3")]:
        adql = (
            f"SELECT TOP 1 source_id, ra, dec, parallax, phot_g_mean_mag, ruwe, "
            f"DISTANCE(POINT('ICRS',ra,dec), POINT('ICRS',{ra_deg:.7f},{dec_deg:.7f}))*3600.0 AS sep_arcsec "
            f"FROM {table} "
            f"WHERE 1=CONTAINS(POINT('ICRS',ra,dec), CIRCLE('ICRS',{ra_deg:.7f},{dec_deg:.7f},{20.0/3600.0:.7f})) "
            f"AND phot_g_mean_mag < 15.5 AND parallax > 0 "
            f"ORDER BY sep_arcsec ASC"
        )
        url = "https://gea.esac.esa.int/tap-server/tap/sync?" + urllib.parse.urlencode({
            "REQUEST": "doQuery", "LANG": "ADQL", "FORMAT": "json", "QUERY": adql
        })
        try:
            data = json.loads(urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": USER_AGENT}), timeout=25).read().decode("utf-8"))
            rows = data.get("data") or []
            if rows:
                sid, g_ra, g_dec, plx, gmag, ruwe, sep = rows[0]
                if plx and float(plx) > 0:
                    return {
                        "gaia_release": rel,
                        "source_id": str(sid),
                        "gaia_ra": float(g_ra),
                        "gaia_dec": float(g_dec),
                        "parallax_mas": float(plx),
                        "dist_pc": round(1000.0 / float(plx), 4),
                        "gmag": round(float(gmag), 3) if gmag is not None else None,
                        "ruwe": round(float(ruwe), 3) if ruwe is not None else 1.0,
                        "gaia_sep_arcsec": round(float(sep), 3),
                    }
        except Exception:
            time.sleep(0.5)
    raise RuntimeError(f"Gaia TAP lookup failed at ra={ra_deg}, dec={dec_deg}")


def load_prior_fine_coords() -> list[tuple[str, float, float]]:
    pts = []
    seen = set()
    for p in PRIOR_FINE_MANIFESTS:
        d = json.loads(p.read_text(encoding="utf-8"))
        for c in d.get("cadences", d.get("targets", [])):
            nm = norm_name(c.get("star") or c.get("target") or c.get("name"))
            if nm in seen:
                continue
            seen.add(nm)
            ra = c.get("ra_deg", c.get("ra"))
            dec = c.get("dec_deg", c.get("dec"))
            if (ra is None or dec is None) and c.get("scans"):
                ra = c["scans"][0].get("ra_deg", c["scans"][0].get("ra"))
                dec = c["scans"][0].get("dec_deg", c["scans"][0].get("dec"))
            if ra is not None and dec is not None:
                pts.append((nm, float(ra), float(dec)))
    return pts


def main() -> int:
    t0 = time.time()
    INP36.mkdir(parents=True, exist_ok=True)
    raw_c = scrape_abacad_cadences("GBT_C")
    raw_x = scrape_abacad_cadences("GBT_X")
    all_raw = sorted(raw_c + raw_x, key=lambda d: (d["band_family"], d["star"]))
    print(f"[N36 Stage 0] Scraped bl_tess: GBT_C={len(raw_c)}, GBT_X={len(raw_x)}, total={len(all_raw)} cadences.", flush=True)

    with ProcessPoolExecutor(max_workers=4) as ex:
        verified = list(ex.map(verify_cadence_job, all_raw))

    prior_pts = load_prior_fine_coords()
    print(f"[N36 Stage 0] Loaded {len(prior_pts)} prior fine-channel stars for independence check.", flush=True)

    # Query Gaia DR4 once per distinct TIC star
    star_coords = {}
    for c in verified:
        if c["star"] not in star_coords:
            star_coords[c["star"]] = (c["ra_deg"], c["dec_deg"])

    gaia_by_star = {}
    with ProcessPoolExecutor(max_workers=4) as ex:
        stars_ord = sorted(star_coords.keys())
        gres = list(ex.map(
            query_gaia_cone,
            [star_coords[s][0] for s in stars_ord],
            [star_coords[s][1] for s in stars_ord],
        ))
        for st, g in zip(stars_ord, gres):
            d_prior = min(ang_sep_arcsec(star_coords[st][0], star_coords[st][1], pra, pdec) for _, pra, pdec in prior_pts)
            g["min_sep_prior_405_arcsec"] = round(d_prior, 2)
            g["untouched_vs_prior_405"] = d_prior >= BEAM_EXCLUSION_ARCSEC
            gaia_by_star[st] = g
            print(f"  {st:13s}: {g['gaia_release']} id={g['source_id']} d={g['dist_pc']:7.2f}pc G={g['gmag']} ruwe={g['ruwe']} prior_sep={g['min_sep_prior_405_arcsec']:.1f}\"", flush=True)

    # Enrich verified cadences
    for c in verified:
        g = gaia_by_star[c["star"]]
        c.update(g)

    stars_list = sorted(star_coords.keys())
    min_pair = min(
        ang_sep_arcsec(star_coords[stars_list[i]][0], star_coords[stars_list[i]][1],
                       star_coords[stars_list[j]][0], star_coords[stars_list[j]][1])
        for i in range(len(stars_list)) for j in range(i + 1, len(stars_list))
    )
    min_prior = min(gaia_by_star[s]["min_sep_prior_405_arcsec"] for s in stars_list)
    untouched_cnt = sum(1 for s in stars_list if gaia_by_star[s]["untouched_vs_prior_405"])
    c_stars = {c["star"] for c in verified if c["band_family"] == "GBT_C"}
    x_stars = {c["star"] for c in verified if c["band_family"] == "GBT_X"}
    dual_stars = sorted(c_stars & x_stars)

    manifest = {
        "campaign": "SPOR_N36_GBT_CXBAND_4_11GHZ_TESS_EXOPLANET_INFO_RADIO_SETI",
        "acquired_utc": datetime.now(timezone.utc).isoformat(),
        "cadences_count": len(verified),
        "unique_stars_count": len(stars_list),
        "dual_band_stars_count": len(dual_stars),
        "untouched_vs_prior_405_count": untouched_cnt,
        "scans_count": sum(len(c["scans"]) for c in verified),
        "band_counts": {
            "GBT_C": sum(1 for c in verified if c["band_family"] == "GBT_C"),
            "GBT_X": sum(1 for c in verified if c["band_family"] == "GBT_X"),
        },
        "remote_gib": round(sum(c["remote_gib"] for c in verified), 4),
        "min_beam_separation_arcsec": round(min_pair, 2),
        "min_sep_from_prior_405_arcsec": round(min_prior, 2),
        "schelling_windows": {k: {"slab_a": v[0], "freq_a_mhz": v[1], "slab_b": v[2], "freq_b_mhz": v[3], "sefd_jy": v[4]} for k, v in BAND_SPECS.items()},
        "cadences": verified,
    }
    man_path = INP36 / "n36_gbt_cxband_46cadence_manifest.json"
    man_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    log_obj = {
        "elapsed_s": round(time.time() - t0, 2),
        "cadences_count": manifest["cadences_count"],
        "unique_stars_count": manifest["unique_stars_count"],
        "dual_band_stars_count": manifest["dual_band_stars_count"],
        "untouched_vs_prior_405_count": manifest["untouched_vs_prior_405_count"],
        "scans_count": manifest["scans_count"],
        "band_counts": manifest["band_counts"],
        "remote_gib": manifest["remote_gib"],
        "min_beam_separation_arcsec": manifest["min_beam_separation_arcsec"],
        "min_sep_from_prior_405_arcsec": manifest["min_sep_from_prior_405_arcsec"],
        "gaia_releases": {rel: sum(1 for g in gaia_by_star.values() if g["gaia_release"] == rel) for rel in sorted({g["gaia_release"] for g in gaia_by_star.values()})},
    }
    (INP36 / "stage0_n36_log.json").write_text(json.dumps(log_obj, indent=2) + "\n", encoding="utf-8")
    print(f"[N36 Stage 0] DONE in {log_obj['elapsed_s']}s: {manifest['cadences_count']} cadences ({manifest['band_counts']}), {manifest['unique_stars_count']} stars ({manifest['dual_band_stars_count']} dual C+X, {untouched_cnt} untouched vs N11A-N34), {manifest['scans_count']} scans ({manifest['remote_gib']:.2f} GiB), min_pair={min_pair:.1f}\", min_prior={min_prior:.1f}\".", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
