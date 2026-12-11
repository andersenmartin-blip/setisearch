#!/usr/bin/env python3
"""Spor N44 Stage 0: Build exhaustive archive manifest for HIP44722 deep forensics.

Zero disk .h5/.npy downloads; verifies all HDF5 headers strictly in RAM via HTTP Range
requests with KeepAliveRangeFile.
"""

from __future__ import annotations

import bisect
import glob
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
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
PYDEPS_N10 = ROOT / "analysis_workspace/work_n10_20261127_bl_radio_blindspot_abacad/pydeps"
if str(PYDEPS_N10) not in sys.path:
    sys.path.insert(0, str(PYDEPS_N10))

import h5py  # noqa: E402
import hdf5plugin  # noqa: E402,F401
import numpy as np  # noqa: E402

INP44 = ROOT / "inputs_n44_20261210"
N41_MANIFEST = ROOT / "inputs_n41_20261206/n41_hip44722_exhaustive_manifest.json"
MANIFEST_OUT = INP44 / "n44_hip44722_deep_manifest.json"
LOG_OUT = INP44 / "stage0_n44_log.json"

RA_DEG = 136.68746
DEC_DEG = -8.805819
DIST_PC = 14.5086
CAND_FREQ_MHZ = 2293.5640373
CAND_DRIFT_HZ_S = -0.01223
CHUNK_SIZE = 1048576

ADJACENT_SESSIONS = [
    "AGBT16B_999_27",
    "AGBT16B_999_28",
    "AGBT16B_999_30",
    "AGBT16B_999_31",
    "AGBT16B_999_33",
    "AGBT16B_999_34",
    "AGBT16B_999_35",
    "AGBT16B_999_39",
]


class KeepAliveRangeFile(io.RawIOBase):
    def __init__(self, url: str, block_sz: int = 262144) -> None:
        p = urllib.parse.urlparse(url)
        self.scheme = p.scheme or "https"
        self.host = p.netloc
        self.path = p.path + ("?" + p.query if p.query else "")
        self.conn = None
        for att in range(1, 5):
            try:
                self.conn = self._make_conn()
                self.conn.request("HEAD", self.path, headers={"User-Agent": "SETIsearch-N44/1.0"})
                r = self.conn.getresponse()
                r.read()
                if r.status != 200:
                    raise IOError(f"HEAD HTTP {r.status} on {url}")
                self.size = int(r.getheader("Content-Length") or 0)
                break
            except Exception:
                try:
                    if self.conn is not None:
                        self.conn.close()
                except Exception:
                    pass
                self.conn = None
                if att == 4:
                    raise
                time.sleep(0.5 * att)
        self.pos = 0
        self.bytes_read = 0
        self._cache: dict[int, bytes] = {}
        self.block_sz = int(block_sz)

    def _make_conn(self):
        return (
            http.client.HTTPConnection(self.host, timeout=15)
            if self.scheme == "http"
            else http.client.HTTPSConnection(self.host, timeout=15)
        )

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
        for att in range(1, 6):
            try:
                if self.conn is None:
                    self.conn = self._make_conn()
                self.conn.request(
                    "GET",
                    self.path,
                    headers={"Range": f"bytes={lo}-{hi}", "User-Agent": "SETIsearch-N44/1.0"},
                )
                r = self.conn.getresponse()
                data = r.read()
                if r.status not in (200, 206):
                    raise IOError(f"Range HTTP {r.status}")
                self.bytes_read += len(data)
                return data
            except Exception:
                try:
                    if self.conn is not None:
                        self.conn.close()
                except Exception:
                    pass
                self.conn = None
                time.sleep(0.4 * att)
        raise IOError(f"Range read failed {lo}-{hi} on {self.path}")

    def read(self, size: int = -1) -> bytes:
        if size is None or size < 0:
            size = max(0, self.size - self.pos)
        if self.pos >= self.size or size == 0:
            return b""
        end = min(self.size, self.pos + size)
        out = bytearray()
        cur = self.pos
        while cur < end:
            blk = cur // self.block_sz
            if blk not in self._cache:
                lo = blk * self.block_sz
                hi = min(self.size - 1, lo + self.block_sz - 1)
                self._cache[blk] = self._get(lo, hi)
                if len(self._cache) > 64:
                    self._cache.pop(next(iter(self._cache)))
            bdata = self._cache[blk]
            off = cur - blk * self.block_sz
            take = min(len(bdata) - off, end - cur)
            if take <= 0:
                break
            out.extend(bdata[off : off + take])
            cur += take
        self.pos = cur
        return bytes(out)

    def readinto(self, b) -> int:
        d = self.read(len(b))
        n = len(d)
        b[:n] = d
        return n

    def close(self) -> None:
        try:
            if self.conn is not None:
                self.conn.close()
        except Exception:
            pass
        self.conn = None
        super().close()


def ang_sep_deg(ra1_deg: float, dec1_deg: float, ra2_deg: float, dec2_deg: float) -> float:
    r1, d1 = math.radians(ra1_deg), math.radians(dec1_deg)
    r2, d2 = math.radians(ra2_deg), math.radians(dec2_deg)
    cos_v = math.sin(d1) * math.sin(d2) + math.cos(d1) * math.cos(d2) * math.cos(r1 - r2)
    return math.degrees(math.acos(max(-1.0, min(1.0, cos_v))))


def verify_hdf5_header(url: str) -> dict:
    err = "unknown"
    for att in range(1, 3):
        rf = None
        try:
            rf = KeepAliveRangeFile(url, block_sz=262144)
            with h5py.File(rf, "r") as f:
                d = f["data"]
                attrs = {k: d.attrs[k] for k in d.attrs.keys()}
                fch1 = float(attrs["fch1"])
                foff = float(attrs["foff"])
                n_ch = int(d.shape[2])
                f_end = fch1 + foff * (n_ch - 1)
                src_raj = float(attrs.get("src_raj", 0.0))
                src_dej = float(attrs.get("src_dej", 0.0))
                src_name = attrs.get("source_name", b"")
                if isinstance(src_name, (bytes, np.bytes_)):
                    src_name = src_name.decode("utf-8", errors="ignore")
                ra_deg = src_raj * 15.0
                sep = ang_sep_deg(RA_DEG, DEC_DEG, ra_deg, src_dej)
                return {
                    "ok": True,
                    "remote_bytes": int(rf.size),
                    "shape": [int(x) for x in d.shape],
                    "chunks": [int(x) for x in d.chunks] if d.chunks else None,
                    "fch1_mhz": fch1,
                    "foff_mhz": foff,
                    "f_lo_mhz": min(fch1, f_end),
                    "f_hi_mhz": max(fch1, f_end),
                    "tsamp_s": float(attrs.get("tsamp", 0.0)),
                    "src_raj": src_raj,
                    "src_dej": src_dej,
                    "ra_deg": round(ra_deg, 6),
                    "dec_deg": round(src_dej, 6),
                    "ang_sep_deg": round(sep, 4),
                    "source_name": str(src_name).strip(),
                    "tstart_mjd": float(attrs.get("tstart", 0.0)),
                }
        except Exception as exc:
            err = str(exc)
            time.sleep(0.4 * att)
        finally:
            if rf is not None:
                try:
                    rf.close()
                except Exception:
                    pass
    return {"ok": False, "error": err}


def fetch_holding_dir(session: str) -> list[str]:
    dir_url = f"https://bldata.berkeley.edu/pipeline/{session}/holding/"
    req = urllib.request.Request(dir_url, headers={"User-Agent": "SETIsearch-N44/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            html = resp.read().decode("utf-8", errors="ignore")
        files = sorted(set(re.findall(r'href="([^"]+\.gpuspec\.0000\.h5)"', html)))
        return [urllib.parse.urljoin(dir_url, fn) for fn in files]
    except Exception:
        return []


def query_opendata_hip44722() -> dict:
    api_url = "http://seti.berkeley.edu/opendata/api/query-files?target=HIP44722"
    try:
        req = urllib.request.Request(api_url, headers={"User-Agent": "SETIsearch-N44/1.0"})
        with urllib.request.urlopen(req, timeout=30) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
        rows = payload.get("data", []) if isinstance(payload, dict) else []
        fine = [r for r in rows if str(r.get("url", "")).endswith(".gpuspec.0000.h5")]
        s_fine = [r for r in fine if float(r.get("center_freq", 0.0)) > 2000.0]
        l_fine = [r for r in fine if float(r.get("center_freq", 0.0)) < 2000.0]
        return {
            "ok": True,
            "total_api_rows": len(rows),
            "fine_gpuspec_total": len(fine),
            "sband_fine_count": len(s_fine),
            "lband_fine_count": len(l_fine),
            "sband_urls": sorted(str(r.get("url", "")) for r in s_fine),
        }
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


def main() -> None:
    t0 = time.time()
    INP44.mkdir(parents=True, exist_ok=True)
    n41 = json.loads(N41_MANIFEST.read_text())

    opendata = query_opendata_hip44722()
    print(f"[stage0] OpenData HIP44722 check: {opendata}", flush=True)

    # 1. Verify discovery 6 scans & L-band 3 scans live
    disc_scans = []
    for s in n41["discovery_fine_scans"]:
        sc = dict(s)
        sc["url"] = sc["url"].replace("http://", "https://")
        hdr = verify_hdf5_header(sc["url"])
        if not hdr.get("ok"):
            raise RuntimeError(f"Discovery scan header failed: {sc['url']} -> {hdr}")
        sc["hdf5_header"] = hdr
        disc_scans.append(sc)
    disc_urls = {s["url"] for s in disc_scans}
    print(f"[stage0] Verified {len(disc_scans)} discovery scans live.", flush=True)

    # 2. Top 12 closest-in-time AGBT16B_999_32 peers (disjoint from discovery 6)
    peers_all = [
        p for p in n41.get("session_all_peers", [])
        if p.get("url", "").replace("http://", "https://") not in disc_urls
    ]
    peers_sorted = sorted(peers_all, key=lambda r: abs(float(r.get("dt_hours_from_a1", 99.0))))
    peers_top12 = []
    with ThreadPoolExecutor(max_workers=8) as ex:
        cand_peers = peers_sorted[:16]
        hdrs = list(ex.map(lambda r: verify_hdf5_header(r["url"].replace("http://", "https://")), cand_peers))
    for r, hdr in zip(cand_peers, hdrs):
        if hdr.get("ok") and hdr["f_lo_mhz"] <= 2285.0 and hdr["f_hi_mhz"] >= 2298.0:
            item = dict(r)
            item["url"] = r["url"].replace("http://", "https://")
            item["hdf5_header"] = hdr
            peers_top12.append(item)
            if len(peers_top12) >= 12:
                break
    print(f"[stage0] Verified {len(peers_top12)} closest AGBT16B_999_32 peers live.", flush=True)

    # 3. Full 2200-2300 MHz contiguous chunk range + K4 spot targets
    hdr0 = disc_scans[0]["hdf5_header"]
    fch1 = float(hdr0["fch1_mhz"])
    foff = float(hdr0["foff_mhz"])
    n_ch = int(hdr0["shape"][2])
    idx_2300 = int(round((2300.0 - fch1) / foff))
    idx_2200 = int(round((2200.0 - fch1) / foff))
    c0_chunk = min(idx_2300, idx_2200) // CHUNK_SIZE
    c1_chunk_incl = max(idx_2300, idx_2200) // CHUNK_SIZE
    wb_c0 = c0_chunk * CHUNK_SIZE
    wb_c1 = (c1_chunk_incl + 1) * CHUNK_SIZE
    f_edge0 = fch1 + foff * wb_c0
    f_edge1 = fch1 + foff * (wb_c1 - 1)
    wb_100mhz = {
        "c0_chunk": int(c0_chunk),
        "c1_chunk_incl": int(c1_chunk_incl),
        "n_chunks": int(c1_chunk_incl - c0_chunk + 1),
        "wb_c0": int(wb_c0),
        "wb_c1": int(wb_c1),
        "freq_lo_mhz": round(min(f_edge0, f_edge1), 6),
        "freq_hi_mhz": round(max(f_edge0, f_edge1), 6),
    }

    # K4 spot targets: 2288.438224 MHz twin + +-k * 5.1258133 MHz ladder + GBT coarse alias
    f_lo_band, f_hi_band = float(hdr0["f_lo_mhz"]) + 0.1, float(hdr0["f_hi_mhz"]) - 0.1
    step_df = 2293.5640373 - 2288.438224  # 5.1258133 MHz
    raw_spots = [
        ("twin_2288_k-1", 2288.438224),
    ]
    for k in range(-5, 6):
        if k in (0, -1):
            continue
        raw_spots.append((f"comb_5p126MHz_k{k:+d}", CAND_FREQ_MHZ + k * step_df))
    coarse_bw = 2.86102294921875
    for k in (-2, -1, 1, 2):
        raw_spots.append((f"coarse_alias_k{k:+d}", CAND_FREQ_MHZ + k * coarse_bw))
    for k in (-1, 1, -10, 10):
        raw_spots.append((f"synth_{k:+d}MHz", CAND_FREQ_MHZ + float(k)))

    k4_spot_targets = []
    seen_f = set()
    for name, ft in raw_spots:
        if not (f_lo_band <= ft <= f_hi_band):
            continue
        if abs(ft - CAND_FREQ_MHZ) < 0.1:
            continue
        rkey = round(ft, 5)
        if rkey in seen_f:
            continue
        seen_f.add(rkey)
        k4_spot_targets.append({
            "name": name,
            "target_freq_mhz": round(float(ft), 7),
            "delta_mhz": round(float(ft - CAND_FREQ_MHZ), 6),
        })

    # 4. Collect S-band cross-session pool strictly from verified S-band manifests + adjacent holding dirs
    pool_by_sess: dict[str, list[str]] = defaultdict(list)
    for p_str in [
        str(ROOT / "inputs_n25_20261130/n25_sband_manifest.json"),
        str(ROOT / "inputs_n28_20261201/n28_sband_manifest.json"),
        str(ROOT / "inputs_n30_20261201/n30_sband_manifest.json"),
    ]:
        p = Path(p_str)
        if not p.exists():
            continue
        txt = p.read_text(errors="ignore")
        for u in set(re.findall(r"https?://[^\s\"\\]+\.gpuspec\.0000\.h5", txt)):
            u_clean = u.replace("http://", "https://")
            mm = re.search(r"/(AGBT[^/]+)/", u_clean)
            if not mm:
                continue
            sess = mm.group(1)
            if sess == "AGBT16B_999_32":
                continue
            if u_clean not in pool_by_sess[sess]:
                pool_by_sess[sess].append(u_clean)

    # Probe adjacent holding directories (30, 31, 33, 34, 35, 27, 28, 39)
    holding_counts = {}
    for sess in ADJACENT_SESSIONS:
        urls = fetch_holding_dir(sess)
        holding_counts[sess] = len(urls)
        for u in urls:
            if u not in pool_by_sess[sess]:
                pool_by_sess[sess].append(u)
    print(f"[stage0] Adjacent holding counts: {holding_counts}", flush=True)

    # Build concise high-yield list (~70 probes across ~45 S-band sessions)
    candidate_urls = []
    seen_u = set()
    for sess in ADJACENT_SESSIONS:
        for u in sorted(pool_by_sess.get(sess, []))[:3]:
            if u not in seen_u:
                seen_u.add(u)
                candidate_urls.append((sess, u, True))
    other_sess = [s for s in sorted(pool_by_sess.keys()) if s not in ADJACENT_SESSIONS]
    # Stride evenly across all 2016A/2016B/2017A/2017B S-band sessions (~40 sessions)
    step = max(1, len(other_sess) // 42)
    for sess in other_sess[::step][:42]:
        for u in sorted(pool_by_sess[sess])[:1]:
            if u not in seen_u:
                seen_u.add(u)
                candidate_urls.append((sess, u, False))

    print(f"[stage0] Probing {len(candidate_urls)} candidate cross-session URLs across {len({c[0] for c in candidate_urls})} sessions...", flush=True)
    with ThreadPoolExecutor(max_workers=12) as ex:
        hdrs = list(ex.map(lambda it: verify_hdf5_header(it[1]), candidate_urls))

    verified_by_sess: dict[str, list[dict]] = defaultdict(list)
    rejected_lband_or_bad = 0
    for (sess, url, is_adj), hdr in zip(candidate_urls, hdrs):
        if not hdr.get("ok"):
            rejected_lband_or_bad += 1
            continue
        # Must cover S-band both 2288.438 MHz and 2293.564 MHz, and > 1.0 deg from HIP44722
        if not (hdr["f_lo_mhz"] <= 2287.0 and hdr["f_hi_mhz"] >= 2296.0):
            rejected_lband_or_bad += 1
            continue
        if hdr["ang_sep_deg"] <= 1.0:
            rejected_lband_or_bad += 1
            continue
        verified_by_sess[sess].append({
            "session": sess,
            "is_adjacent_session": bool(is_adj),
            "url": url,
            "filename": url.rsplit("/", 1)[-1],
            "source_name": hdr["source_name"],
            "mjd": hdr["tstart_mjd"],
            "ang_sep_deg": hdr["ang_sep_deg"],
            "hdf5_header": hdr,
        })

    # Select 48 scans maximizing distinct sessions (>= 24 sessions) while keeping adjacent ones
    selected_cross = []
    # Pass 1: 1 scan per verified session (adjacent first, then others)
    ordered_sess = [s for s in ADJACENT_SESSIONS if verified_by_sess[s]] + [
        s for s in sorted(verified_by_sess.keys()) if s not in ADJACENT_SESSIONS
    ]
    used_urls = set()
    for sess in ordered_sess:
        if len(selected_cross) >= 48:
            break
        rec = verified_by_sess[sess][0]
        selected_cross.append(rec)
        used_urls.add(rec["url"])
    # Pass 2: fill up to 48 with 2nd/3rd scan from adjacent sessions, then 2nd scan from other sessions
    for sess in ordered_sess:
        for rec in verified_by_sess[sess][1:]:
            if len(selected_cross) >= 48:
                break
            if rec["url"] not in used_urls:
                selected_cross.append(rec)
                used_urls.add(rec["url"])
        if len(selected_cross) >= 48:
            break

    distinct_sessions = sorted({r["session"] for r in selected_cross})
    if len(selected_cross) < 48 or len(distinct_sessions) < 24:
        raise RuntimeError(
            f"Insufficient cross-session S-band coverage: scans={len(selected_cross)}, sessions={len(distinct_sessions)}"
        )

    manifest = {
        "campaign": "SPOR_N44_HIP44722_DEEP_COMB_MULTISESSION_FULLBAND_RADIO_FORENSICS",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "star": "HIP44722",
        "band_family": "GBT_S",
        "ra_deg": RA_DEG,
        "dec_deg": DEC_DEG,
        "dist_pc": DIST_PC,
        "discovery_freq_mhz": CAND_FREQ_MHZ,
        "discovery_drift_hz_s": CAND_DRIFT_HZ_S,
        "discovery_session": "AGBT16B_999_32",
        "opendata_api_check": opendata,
        "discovery_fine_scans": disc_scans,
        "session_all_peers_12": peers_top12,
        "session_all_peers_total": len(n41.get("session_all_peers", [])),
        "lband_epoch_scans": n41.get("lband_epoch_scans", []),
        "wb_100mhz_chunks": wb_100mhz,
        "k4_spot_targets": k4_spot_targets,
        "cross_session_sband_scans": selected_cross,
        "cross_session_unique_sessions": distinct_sessions,
    }
    MANIFEST_OUT.write_text(json.dumps(manifest, indent=2) + "\n")

    log = {
        "status": "OK",
        "elapsed_s": round(time.time() - t0, 2),
        "discovery_scans": len(disc_scans),
        "peers_top12": len(peers_top12),
        "wb_100mhz_chunks": wb_100mhz,
        "k4_spot_targets_count": len(k4_spot_targets),
        "holding_counts": holding_counts,
        "verified_sband_sessions_available": len(verified_by_sess),
        "selected_cross_session_scans": len(selected_cross),
        "selected_cross_session_unique_sessions": len(distinct_sessions),
        "rejected_lband_or_bad_probes": rejected_lband_or_bad,
        "opendata_api_check": opendata,
    }
    LOG_OUT.write_text(json.dumps(log, indent=2) + "\n")
    print(f"[stage0] DONE in {log['elapsed_s']}s: {len(selected_cross)} cross scans across {len(distinct_sessions)} sessions, wb_100mhz={wb_100mhz['n_chunks']} chunks.", flush=True)


if __name__ == "__main__":
    main()
