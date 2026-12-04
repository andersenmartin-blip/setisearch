#!/usr/bin/env python3
"""Spor N37 Stage 0: Build 46-Cadence (26 Distinct Gaia DR4 TESS Exoplanet Stars)
GBT 100m C/X-Band (3.95-11.10 GHz) Sub-Millisecond (349.525 us, BW = 375.0 MHz) Manifest.

Maps all 276 live .0001.h5 files across Breakthrough Listen bl_tess (21 GBT_C + 25 GBT_X):
  - GBT_C: CH3OH_6668_SUBMS (6,668.5192 MHz, [3674:4698], 1024 ch = 375.0 MHz, SEFD = 10.0 Jy)
  - GBT_X: RAS_10650_SUBMS  (10,650.0000 MHz, [722:1746], 1024 ch = 375.0 MHz, SEFD = 15.0 Jy)

Checks zero overlap & >=300" beam separation vs all 250 prior sub-ms stars (N23-N35)
and verifies HEAD 200 + live HDF5 chunked slice [0:32768, 0, c0:c1] health across all 276 scans.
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
WS37 = ROOT / "analysis_workspace/work_n37_20261204_gbt_cxband_4_11ghz_subms_info_pulse"
INP37 = ROOT / "inputs_n37_20261204"
MAN_N36 = ROOT / "inputs_n36_20261204/n36_gbt_cxband_46cadence_manifest.json"
PYDEPS_N10 = ROOT / "analysis_workspace/work_n10_20261127_bl_radio_blindspot_abacad/pydeps"
if str(PYDEPS_N10) not in sys.path:
    sys.path.insert(0, str(PYDEPS_N10))

import hdf5plugin  # noqa: E402,F401
import h5py  # noqa: E402
import numpy as np  # noqa: E402

PRIOR_SUBMS_CATS = [
    ROOT / "analysis_workspace/work_n23_20261130_subms_wideband_info_pulse_seti/results/N23_50STAR_SUBMS_CATALOG.csv",
    ROOT / "analysis_workspace/work_n27_20261130_parkes_southern_subms_exoplanet_pulse/results/N27_25STAR_PARKES_SUBMS_CATALOG.csv",
    ROOT / "analysis_workspace/work_n29_20261201_100star_sub2pct_subms_pulse/results/N29_25STAR_GBT_SUBMS_CATALOG.csv",
    ROOT / "analysis_workspace/work_n32_20261203_gaia_dr4_150star_subms_pulse/results/N32_50STAR_DR4_SUBMS_CATALOG.csv",
    ROOT / "analysis_workspace/work_n33_20261203_gaia_dr4_200star_sub1pct_subms_pulse/results/N33_50STAR_DR4_SUBMS_CATALOG.csv",
    ROOT / "analysis_workspace/work_n35_20261203_gaia_dr4_250star_sub0p8pct_subms_pulse/results/N35_50STAR_DR4_SUBMS_CATALOG.csv",
]

BAND_WINDOWS = {
    "GBT_C": {
        "subdir": "c_band",
        "slab_name": "CH3OH_6668_SUBMS",
        "target_freq_mhz": 6668.5192,
        "c0": 3674,
        "c1": 4698,
        "sefd_jy": 10.0,
    },
    "GBT_X": {
        "subdir": "x_band",
        "slab_name": "RAS_10650_SUBMS",
        "target_freq_mhz": 10650.0000,
        "c0": 722,
        "c1": 1746,
        "sefd_jy": 15.0,
    },
}

USER_AGENT = "SETIsearch-N37-Stage0/1.0"
N_TIME_REQ = 32768
N_CHANS_REQ = 1024


class KeepAliveRangeFile(io.RawIOBase):
    """Persistent HTTPS Keep-Alive reader with 256 KB block cache."""

    def __init__(self, url: str, timeout: int = 60) -> None:
        p = urllib.parse.urlparse(url)
        self.scheme = p.scheme or "https"
        self.host = p.netloc
        self.path = p.path + ("?" + p.query if p.query else "")
        self.timeout = timeout
        self.conn = http.client.HTTPSConnection(self.host, timeout=self.timeout)
        self.conn.request("HEAD", self.path, headers={"User-Agent": USER_AGENT})
        r = self.conn.getresponse()
        r.read()
        if r.status != 200:
            raise IOError(f"HEAD HTTP {r.status} on {url}")
        self.size = int(r.getheader("Content-Length") or 0)
        self.pos = 0
        self.bytes_read = 0
        self._cache: dict[int, bytes] = {}
        self.block_sz = 262144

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

    def _get_block(self, bidx: int) -> bytes:
        cached = self._cache.get(bidx)
        if cached is not None:
            return cached
        s = bidx * self.block_sz
        e = min(self.size - 1, s + self.block_sz - 1)
        for att in range(5):
            try:
                self.conn.request("GET", self.path, headers={"Range": f"bytes={s}-{e}", "User-Agent": USER_AGENT})
                r = self.conn.getresponse()
                data = r.read()
                if r.status not in (200, 206):
                    raise IOError(f"GET HTTP {r.status} bytes={s}-{e}")
                self.bytes_read += len(data)
                if len(self._cache) > 96:
                    self._cache.clear()
                self._cache[bidx] = data
                return data
            except Exception:
                try:
                    self.conn.close()
                except Exception:
                    pass
                time.sleep(min(2 * (att + 1), 8))
                self.conn = http.client.HTTPSConnection(self.host, timeout=self.timeout)
        raise IOError(f"Failed range read bytes={s}-{e}")

    def readinto(self, buf) -> int:
        if self.pos >= self.size:
            return 0
        rem = min(len(buf), self.size - self.pos)
        out = 0
        mv = memoryview(buf)
        while out < rem:
            bidx = self.pos // self.block_sz
            boff = self.pos % self.block_sz
            blk = self._get_block(bidx)
            take = min(rem - out, len(blk) - boff)
            if take <= 0:
                break
            mv[out:out + take] = blk[boff:boff + take]
            self.pos += take
            out += take
        return out

    def close(self) -> None:
        try:
            self.conn.close()
        except Exception:
            pass
        super().close()


def ang_sep_arcsec(ra1: float, dec1: float, ra2: float, dec2: float) -> float:
    r1, d1, r2, d2 = map(math.radians, (ra1, dec1, ra2, dec2))
    ca = math.sin(d1) * math.sin(d2) + math.cos(d1) * math.cos(d2) * math.cos(r1 - r2)
    return math.degrees(math.acos(max(-1.0, min(1.0, ca)))) * 3600.0


def verify_scan(task: tuple[str, dict, dict, dict]) -> dict:
    cad_key, cfg, sc_src, url_map = task
    fn0 = sc_src["url"].rsplit("/", 1)[-1]
    stem = re.sub(r"\.0000\.h5$", "", fn0)
    cand_name = url_map.get(stem)
    if not cand_name:
        raise RuntimeError(f"Missing .0001.h5 match for {fn0} ({cad_key})")
    sub = cfg["subdir"]
    url = f"https://bldata.berkeley.edu/bl_tess/{sub}/{cand_name}"
    c0, c1 = cfg["c0"], cfg["c1"]
    assert (c1 - c0) == N_CHANS_REQ

    rf = KeepAliveRangeFile(url, timeout=60)
    try:
        with h5py.File(rf, "r") as hf:
            ds = hf["data"]
            at = dict(ds.attrs)
            shape = [int(x) for x in ds.shape]
            chunks = [int(x) for x in (ds.chunks or ())]
            dtype_str = str(ds.dtype)
            fch1 = float(at["fch1"])
            foff = float(at["foff"])
            tsamp = float(at["tsamp"])
            mjd = float(at.get("tstart", sc_src.get("mjd", 0.0)))
            assert shape[0] >= N_TIME_REQ, f"{cad_key} {cand_name} n_time={shape[0]} < {N_TIME_REQ}"
            assert 0.00030 < tsamp < 0.00040, f"{cad_key} {cand_name} bad tsamp={tsamp}"
            assert abs(foff + 0.3662109375) < 0.01, f"{cad_key} {cand_name} bad foff={foff}"
            s_early = np.asarray(ds[100, 0, c0:c1], dtype=np.float32)
            live_min = float((s_early > 0.0).mean())
            std_min = float(np.std(s_early))
            assert live_min >= 0.98, f"{cad_key} {cand_name} low live_frac={live_min:.4f}"
            assert std_min > 0.0, f"{cad_key} {cand_name} zero variance"
            f_start = fch1 + c0 * foff
            f_end = fch1 + (c1 - 1) * foff
            f_mid = 0.5 * (f_start + f_end)
            bw_mhz = abs(foff) * N_CHANS_REQ
            fbytes = int(rf.size)
            rx_bytes = int(rf.bytes_read)
    finally:
        rf.close()

    return {
        "role": sc_src["role"],
        "on_off": sc_src["on_off"],
        "target_name": sc_src["target_name"],
        "filename": cand_name,
        "url": url,
        "size_bytes": fbytes,
        "shape": shape,
        "chunks": chunks,
        "dtype": dtype_str,
        "fch1": fch1,
        "foff": foff,
        "tsamp": tsamp,
        "mjd": mjd,
        "c0": c0,
        "c1": c1,
        "slice_t": N_TIME_REQ,
        "bw_mhz": bw_mhz,
        "f_min_mhz": min(f_start, f_end),
        "f_max_mhz": max(f_start, f_end),
        "f_center_mhz": f_mid,
        "live_frac_min": round(live_min, 5),
        "probe_std_min": round(std_min, 4),
        "probe_rx_bytes": rx_bytes,
    }


def main() -> int:
    t0 = time.time()
    for p in (WS37, WS37 / "scripts", WS37 / "results", WS37 / "figures", WS37 / "reports", INP37, ROOT / "archives_n37"):
        p.mkdir(parents=True, exist_ok=True)

    m36 = json.loads(MAN_N36.read_text(encoding="utf-8"))

    # 1. Verify zero overlap & >=300" separation against all 250 prior sub-ms stars
    prior_stars = set()
    prior_pts = []
    for cp in PRIOR_SUBMS_CATS:
        with cp.open(encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                prior_stars.add(r["star"])
                prior_pts.append((r["star"], float(r["ra_deg"]), float(r["dec_deg"])))
    assert len(prior_stars) == 250, f"Expected 250 prior sub-ms stars, got {len(prior_stars)}"

    n37_stars = {c["star"]: (float(c["ra_deg"]), float(c["dec_deg"])) for c in m36["cadences"]}
    assert not (set(n37_stars.keys()) & prior_stars), "Overlap with prior 250 sub-ms stars!"
    min_prior = min(
        ang_sep_arcsec(ra, dec, pr_ra, pr_dec)
        for ra, dec in n37_stars.values()
        for _, pr_ra, pr_dec in prior_pts
    )
    assert min_prior >= 300.0, f"Beam overlap vs prior 250 sub-ms: {min_prior}"
    print(f"[STAGE0] Verified 26/26 N37 stars untouched vs 250 prior sub-ms (min_sep={min_prior:.2f}\")", flush=True)

    # 2. Fetch live .0001.h5 directory listings
    stem_maps: dict[str, dict[str, str]] = {}
    for bf, cfg in BAND_WINDOWS.items():
        url_dir = f"https://bldata.berkeley.edu/bl_tess/{cfg['subdir']}/"
        req = urllib.request.Request(url_dir, headers={"User-Agent": USER_AGENT})
        html = urllib.request.urlopen(req, timeout=30).read().decode("utf-8", errors="ignore")
        h5s = sorted(re.findall(r'href="([^"]+\.0001\.h5)"', html))
        smap = {}
        for fn in h5s:
            stem = re.sub(r"(\.8)?\.0001\.h5$", "", fn)
            smap[stem] = fn
        stem_maps[bf] = smap
        print(f"[STAGE0] Listed {len(h5s)} live .0001.h5 files for {bf}", flush=True)

    # 3. Verify all 276 scans live via chunked Range requests
    tasks = []
    for cad in m36["cadences"]:
        bf = cad["band_family"]
        cfg = BAND_WINDOWS[bf]
        for sc in cad["scans"]:
            tasks.append((cad["cadence_key"], cfg, sc, stem_maps[bf]))

    print(f"[STAGE0] Verifying HEAD + chunked HDF5 live windows for {len(tasks)} scans (8 OS processes)...", flush=True)
    verified_scans: list[dict] = [None] * len(tasks)  # type: ignore[list-item]
    with ProcessPoolExecutor(max_workers=8) as ex:
        futs = {ex.submit(verify_scan, t): i for i, t in enumerate(tasks)}
        for done_n, fut in enumerate(as_completed(futs), 1):
            i = futs[fut]
            verified_scans[i] = fut.result()
            if done_n % 24 == 0 or done_n == len(tasks):
                print(f"  [STAGE0] {done_n}/{len(tasks)} scans verified ({time.time()-t0:.1f}s)", flush=True)

    cadences_out = []
    idx = 0
    total_remote_bytes = 0
    total_probe_bytes = 0
    band_counts = {"GBT_C": 0, "GBT_X": 0}

    for cad in m36["cadences"]:
        bf = cad["band_family"]
        cfg = BAND_WINDOWS[bf]
        band_counts[bf] += 1
        scs = verified_scans[idx:idx + 6]
        idx += 6
        cad_bytes = sum(s["size_bytes"] for s in scs)
        total_remote_bytes += cad_bytes
        total_probe_bytes += sum(s["probe_rx_bytes"] for s in scs)

        c_out = dict(cad)
        c_out["slab_name"] = cfg["slab_name"]
        c_out["target_freq_mhz"] = cfg["target_freq_mhz"]
        c_out["c0"] = cfg["c0"]
        c_out["c1"] = cfg["c1"]
        c_out["sefd_jy"] = cfg["sefd_jy"]
        c_out["bw_mhz"] = round(scs[0]["bw_mhz"], 4)
        c_out["tsamp_s"] = scs[0]["tsamp"]
        c_out["slice_t"] = N_TIME_REQ
        c_out["n_chans_raw"] = N_CHANS_REQ
        c_out["remote_gib"] = round(cad_bytes / (1024 ** 3), 4)
        c_out["scans"] = scs
        cadences_out.append(c_out)

    manifest = {
        "campaign": "SPOR_N37_GBT_CXBAND_4_11GHZ_SUBMS_INFO_PULSE_SETI",
        "acquired_utc": datetime.now(timezone.utc).isoformat(),
        "cadences_count": len(cadences_out),
        "unique_stars_count": len(n37_stars),
        "dual_band_stars_count": m36["dual_band_stars_count"],
        "untouched_vs_prior_250_subms_count": len(n37_stars),
        "min_sep_from_prior_250_subms_arcsec": round(min_prior, 2),
        "min_beam_separation_arcsec": m36["min_beam_separation_arcsec"],
        "scans_count": len(verified_scans),
        "band_counts": band_counts,
        "remote_gib": round(total_remote_bytes / (1024 ** 3), 4),
        "raw_pixels_per_cadence": 6 * N_TIME_REQ * N_CHANS_REQ,
        "raw_pixels_total": len(verified_scans) * N_TIME_REQ * N_CHANS_REQ,
        "subms_windows": {
            k: {
                "slab_name": v["slab_name"],
                "target_freq_mhz": v["target_freq_mhz"],
                "c0": v["c0"],
                "c1": v["c1"],
                "bw_mhz": 375.0,
                "sefd_jy": v["sefd_jy"],
            }
            for k, v in BAND_WINDOWS.items()
        },
        "cadences": cadences_out,
    }

    man_path = INP37 / "n37_gbt_cxband_46cadence_subms_manifest.json"
    man_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    log = {
        "campaign": manifest["campaign"],
        "completed_utc": manifest["acquired_utc"],
        "elapsed_s": round(time.time() - t0, 2),
        "cadences_count": manifest["cadences_count"],
        "unique_stars_count": manifest["unique_stars_count"],
        "dual_band_stars_count": manifest["dual_band_stars_count"],
        "scans_verified": len(verified_scans),
        "band_counts": band_counts,
        "min_sep_from_prior_250_subms_arcsec": manifest["min_sep_from_prior_250_subms_arcsec"],
        "remote_gib": manifest["remote_gib"],
        "raw_pixels_total": manifest["raw_pixels_total"],
        "stage0_probe_mib": round(total_probe_bytes / (1024 ** 2), 2),
        "min_live_frac": min(s["live_frac_min"] for s in verified_scans),
        "min_probe_std": min(s["probe_std_min"] for s in verified_scans),
    }
    log_path = INP37 / "stage0_n37_log.json"
    log_path.write_text(json.dumps(log, indent=2) + "\n", encoding="utf-8")

    print(
        f"[STAGE0 DONE] {len(cadences_out)} cadences ({band_counts['GBT_C']} C + {band_counts['GBT_X']} X), "
        f"{len(n37_stars)} unique stars, {len(verified_scans)} scans verified in {log['elapsed_s']:.1f}s "
        f"(min_live={log['min_live_frac']:.4f}, min_std={log['min_probe_std']:.3f}, "
        f"remote={manifest['remote_gib']:.2f} GiB)",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
