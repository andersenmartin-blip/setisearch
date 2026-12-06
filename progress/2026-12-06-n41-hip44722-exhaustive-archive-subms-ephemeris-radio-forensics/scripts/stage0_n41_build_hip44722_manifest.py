#!/usr/bin/env python3
"""Spor N41 Stage 0: Build exhaustive radio forensic manifest for HIP44722 (2293.5640373 MHz).
Discovers and verifies HDF5 headers for:
- 6/6 discovery fine scans (A1..D1, seq 0015..0020)
- All 53 non-HIP44722 fine scans across the full 5h GBT AGBT16B_999_32 session
- All 6/6 sub-ms (.gpuspec.8.0001.h5, 349.5 us) scans (A1..D1)
- 16 contiguous coarse chunks (46.875 MHz) + 24 full-band harmonic/LO/PFB-alias spots
- Earlier MJD 57515.97 L-band HIP44722 archival scan(s) for cross-band sanity check
"""
from __future__ import annotations

import http.client
import io
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
PYDEPS_N10 = ROOT / "analysis_workspace/work_n10_20261127_bl_radio_blindspot_abacad/pydeps"
if str(PYDEPS_N10) not in sys.path:
    sys.path.insert(0, str(PYDEPS_N10))

import h5py  # noqa: E402
import hdf5plugin  # noqa: E402,F401

N40_MANIFEST = ROOT / "inputs_n40_20261206/n40_3cand_multiepoch_manifest.json"
INP41 = ROOT / "inputs_n41_20261206"
HOLDING_URL = "https://bldata.berkeley.edu/pipeline/AGBT16B_999_32/holding/"
CHUNK_SIZE = 1048576


class KeepAliveRangeFile(io.RawIOBase):
    def __init__(self, url: str, block_sz: int = 262144) -> None:
        p = urllib.parse.urlparse(url)
        self.scheme = p.scheme or "https"
        self.host = p.netloc
        self.path = p.path + ("?" + p.query if p.query else "")
        self.conn = self._make_conn()
        self.conn.request("HEAD", self.path, headers={"User-Agent": "SETIsearch-N41/1.0"})
        r = self.conn.getresponse()
        r.read()
        if r.status != 200:
            raise IOError(f"HEAD HTTP {r.status} on {url}")
        self.size = int(r.getheader("Content-Length") or 0)
        self.pos = 0
        self._cache: dict[int, bytes] = {}
        self.block_sz = int(block_sz)

    def _make_conn(self):
        return http.client.HTTPConnection(self.host, timeout=30) if self.scheme == "http" else http.client.HTTPSConnection(self.host, timeout=30)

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
                self.conn.request("GET", self.path, headers={"Range": f"bytes={lo}-{hi}", "User-Agent": "SETIsearch-N41/1.0"})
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
            bidx = self.pos // self.block_sz
            boff = self.pos % self.block_sz
            if bidx not in self._cache:
                lo = bidx * self.block_sz
                hi = min(self.size - 1, lo + self.block_sz - 1)
                if len(self._cache) > 32:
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


def read_hdf5_header(url: str) -> dict:
    for att in range(1, 4):
        rf = None
        try:
            rf = KeepAliveRangeFile(url)
            with h5py.File(rf, "r") as hf:
                ds = hf["data"]
                at = dict(ds.attrs)
                return {
                    "ok": True,
                    "url": url,
                    "remote_bytes": rf.size,
                    "shape": [int(x) for x in ds.shape],
                    "chunks": [int(x) for x in ds.chunks] if ds.chunks else None,
                    "fch1_mhz": float(at["fch1"]),
                    "foff_mhz": float(at["foff"]),
                    "tsamp_s": float(at["tsamp"]),
                    "src_raj": float(at.get("src_raj", 0.0)),
                    "src_dej": float(at.get("src_dej", 0.0)),
                    "source_name": str(at.get("source_name", "")),
                    "tstart_mjd": float(at.get("tstart", 0.0)),
                }
        except Exception as exc:
            if att == 3:
                return {"ok": False, "url": url, "error": str(exc)}
            time.sleep(1.5 * att)
        finally:
            if rf is not None:
                rf.close()
    return {"ok": False, "url": url}


def fetch_text(url: str, timeout: int = 25) -> str:
    for att in range(1, 5):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "SETIsearch-N41/1.0"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read().decode("utf-8", errors="replace")
        except Exception:
            time.sleep(1.5 * att)
    raise RuntimeError(f"Failed GET {url}")


def seq_num(fname: str) -> int:
    m = re.search(r"_(\d{4})\.gpuspec", fname)
    return int(m.group(1)) if m else -1


def main() -> int:
    INP41.mkdir(parents=True, exist_ok=True)
    m40 = json.loads(N40_MANIFEST.read_text(encoding="utf-8"))
    h44 = [c for c in m40["candidates"] if c["star"] == "HIP44722"][0]
    f_cand = float(h44["discovery_freq_mhz"])
    disc_scans = h44["discovery_fine_scans"]
    mjd_a1 = float(disc_scans[0]["mjd"])
    disc_urls = {s["url"] for s in disc_scans}
    disc_hdr0 = disc_scans[0]["hdf5_header"]

    html = fetch_text(HOLDING_URL)
    all_fine = sorted(set(re.findall(r'spliced_[^"\'<>]+\.0000\.h5', html)), key=seq_num)
    all_subms = sorted(set(re.findall(r'spliced_[^"\'<>]+\.8\.0001\.h5', html)), key=seq_num)
    print(f"[Stage 0] Listed AGBT16B_999_32: {len(all_fine)} fine (.0000.h5), {len(all_subms)} sub-ms (.8.0001.h5)", flush=True)

    # 1. Verify ALL non-HIP44722 fine scans across entire 5h session
    peer_urls = [HOLDING_URL + fn for fn in all_fine if (HOLDING_URL + fn) not in disc_urls and "hip44722" not in fn.lower()]
    with ProcessPoolExecutor(max_workers=4) as ex:
        peer_hdrs = list(ex.map(read_hdf5_header, peer_urls))

    session_peers = []
    for hdr in peer_hdrs:
        if not hdr.get("ok"):
            continue
        sh = hdr["shape"]
        if sh[0] > 256 or sh[2] < 1_000_000:
            continue
        lo_f = min(hdr["fch1_mhz"], hdr["fch1_mhz"] + hdr["foff_mhz"] * (sh[2] - 1))
        hi_f = max(hdr["fch1_mhz"], hdr["fch1_mhz"] + hdr["foff_mhz"] * (sh[2] - 1))
        if not (lo_f <= f_cand <= hi_f):
            continue
        fn = hdr["url"].split("/")[-1]
        dt_h = (float(hdr["tstart_mjd"]) - mjd_a1) * 24.0
        session_peers.append({
            "filename": fn,
            "seq_num": seq_num(fn),
            "source_name": hdr["source_name"],
            "mjd": float(hdr["tstart_mjd"]),
            "dt_hours_from_a1": round(dt_h, 4),
            "url": hdr["url"],
            "hdf5_header": hdr,
        })
    session_peers.sort(key=lambda d: d["seq_num"])
    print(f"[Stage 0] Verified {len(session_peers)} non-HIP44722 session peers covering {f_cand:.6f} MHz", flush=True)

    # 2. Verify all 6/6 sub-ms (.gpuspec.8.0001.h5) scans for HIP44722 cadence (0015..0020)
    subms_targets = []
    for s in disc_scans:
        u_sub = s["url"].replace(".gpuspec.0000.h5", ".gpuspec.8.0001.h5")
        subms_targets.append((s["role"], s["on_off"], s["mjd"], u_sub))
    with ProcessPoolExecutor(max_workers=3) as ex:
        subms_hdrs = list(ex.map(read_hdf5_header, [x[3] for x in subms_targets]))
    subms_scans = []
    for (role, oo, mjd, u_sub), hdr in zip(subms_targets, subms_hdrs):
        assert hdr.get("ok"), f"Sub-ms header failed: {hdr}"
        ch_idx = int(round((f_cand - hdr["fch1_mhz"]) / hdr["foff_mhz"]))
        assert 0 <= ch_idx < hdr["shape"][2], f"ch_idx out of range: {ch_idx}"
        subms_scans.append({
            "role": role,
            "on_off": oo,
            "mjd": float(mjd),
            "url": u_sub,
            "ch_cand": ch_idx,
            "hdf5_header": hdr,
        })
    print(f"[Stage 0] Verified {len(subms_scans)}/6 sub-ms (.8.0001.h5) scans, ch_cand={subms_scans[0]['ch_cand']} (shape={subms_scans[0]['hdf5_header']['shape']})", flush=True)

    # 3. 16 contiguous coarse chunks (46.875 MHz centered on HIP44722)
    fch1_0, foff_0 = float(disc_hdr0["fch1_mhz"]), float(disc_hdr0["foff_mhz"])
    n_ch_0 = int(disc_hdr0["shape"][2])
    cand_gch = int(round((f_cand - fch1_0) / foff_0))
    cand_chunk = cand_gch // CHUNK_SIZE
    max_chunks = n_ch_0 // CHUNK_SIZE
    wb_c_start = max(0, cand_chunk - 8)
    wb_c_end = min(max_chunks, wb_c_start + 16)
    wb_16 = {
        "cand_global_idx": cand_gch,
        "cand_coarse_chunk": cand_chunk,
        "chunk_lo_idx": wb_c_start,
        "chunk_hi_idx": wb_c_end,
        "wb_n_chunks": wb_c_end - wb_c_start,
        "wb_c0": wb_c_start * CHUNK_SIZE,
        "wb_c1": wb_c_end * CHUNK_SIZE,
    }

    # 4. 24 full-band harmonic / LO / PFB-alias / image / DSN spot frequencies within [1805, 2795] MHz
    c_step = 2.9296875
    f_lo_mirror = 2300.390625 + (2300.390625 - f_cand)  # 2307.2172127 MHz
    raw_spots = [
        ("ALIAS_MINUS_100MHZ", f_cand - 100.0),
        ("ALIAS_PLUS_100MHZ", f_cand + 100.0),
        ("ALIAS_MINUS_200MHZ", f_cand - 200.0),
        ("ALIAS_PLUS_200MHZ", f_cand + 200.0),
        ("ALIAS_MINUS_50MHZ", f_cand - 50.0),
        ("ALIAS_PLUS_50MHZ", f_cand + 50.0),
        ("ALIAS_MINUS_20MHZ", f_cand - 20.0),
        ("ALIAS_PLUS_20MHZ", f_cand + 20.0),
        ("ALIAS_MINUS_10MHZ", f_cand - 10.0),
        ("ALIAS_PLUS_10MHZ", f_cand + 10.0),
        ("ALIAS_MINUS_5MHZ", f_cand - 5.0),
        ("ALIAS_PLUS_5MHZ", f_cand + 5.0),
        ("PFB_COARSE_MINUS_10", f_cand - 10 * c_step),
        ("PFB_COARSE_PLUS_10", f_cand + 10 * c_step),
        ("PFB_COARSE_MINUS_20", f_cand - 20 * c_step),
        ("PFB_COARSE_PLUS_20", f_cand + 20 * c_step),
        ("PFB_COARSE_MINUS_40", f_cand - 40 * c_step),
        ("PFB_COARSE_PLUS_40", f_cand + 40 * c_step),
        ("LO_CENTER_MIRROR", f_lo_mirror),
        ("DSN_EDGE_2290_0", 2290.0640373),
        ("DSN_STEP_2295_564", f_cand + 2.0),
        ("DSN_STEP_2298_564", f_cand + 5.0),
        ("SBAND_HARMONIC_2000", 2000.0 + (f_cand - 2200.0)),
        ("SBAND_UPPER_2500", 2500.0 + (f_cand - 2200.0)),
    ]
    lo_b = min(fch1_0, fch1_0 + foff_0 * (n_ch_0 - 1)) + 5.0
    hi_b = max(fch1_0, fch1_0 + foff_0 * (n_ch_0 - 1)) - 5.0
    harmonic_spots = [
        {"label": lbl, "freq_mhz": round(fq, 7)}
        for lbl, fq in raw_spots
        if lo_b <= fq <= hi_b
    ]

    # 5. Earlier L-band HIP44722 scan check via BL Open Data API
    lband_scans = []
    try:
        api = json.loads(fetch_text("http://seti.berkeley.edu/opendata/api/query-files?target=HIP44722&cadence=True"))
        for r in api.get("data", []):
            u = str(r.get("url") or "")
            if u.endswith(".0000.h5") and "57515" in u:
                hdr = read_hdf5_header(u)
                if hdr.get("ok"):
                    lband_scans.append({"mjd": float(r.get("mjd") or hdr["tstart_mjd"]), "url": u, "hdf5_header": hdr})
    except Exception as exc:
        print(f"[Stage 0] L-band query warning: {exc}", flush=True)

    manifest = {
        "campaign": "SPOR_N41_HIP44722_EXHAUSTIVE_ARCHIVE_FULLSESSION_SUBMS_EPHEMERIS_FORENSICS",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "star": "HIP44722",
        "band_family": "GBT_S",
        "ra_deg": float(h44["ra_deg"]),
        "dec_deg": float(h44["dec_deg"]),
        "dist_pc": float(h44["dist_pc"]),
        "discovery_freq_mhz": f_cand,
        "discovery_fine_scans": disc_scans,
        "discovery_mid_scans": h44["discovery_mid_scans"],
        "session_all_peers": session_peers,
        "subms_8_0001_scans": subms_scans,
        "wb_16chunks": wb_16,
        "harmonic_spots": harmonic_spots,
        "lband_epoch_scans": lband_scans,
    }
    (INP41 / "n41_hip44722_exhaustive_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    log = {
        "created_utc": manifest["created_utc"],
        "star": "HIP44722",
        "freq_mhz": f_cand,
        "discovery_fine_scans": len(disc_scans),
        "discovery_mid_scans": len(h44["discovery_mid_scans"]),
        "session_non_hip44722_peers": len(session_peers),
        "subms_8_0001_scans": len(subms_scans),
        "wb_16chunks_bw_mhz": round(wb_16["wb_n_chunks"] * CHUNK_SIZE * abs(foff_0), 3),
        "harmonic_spots": len(harmonic_spots),
        "lband_epoch_scans": len(lband_scans),
    }
    (INP41 / "stage0_n41_log.json").write_text(json.dumps(log, indent=2) + "\n", encoding="utf-8")
    print("[Stage 0 DONE]", json.dumps(log, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
