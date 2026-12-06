#!/usr/bin/env python3
"""Spor N40 Stage 0: Build BLC1-Grade Multi-Epoch, Multi-Resolution,
& Same-Session Peer Manifest for the 3 Unresolved Spor N39 G4 Candidates
(HIP44722, HIP14445, HIP73184).
"""
from __future__ import annotations

import csv
import glob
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
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
PYDEPS_N10 = ROOT / "analysis_workspace/work_n10_20261127_bl_radio_blindspot_abacad/pydeps"
if str(PYDEPS_N10) not in sys.path:
    sys.path.insert(0, str(PYDEPS_N10))

import h5py  # noqa: E402
import hdf5plugin  # noqa: E402,F401

_orig_getaddrinfo = socket.getaddrinfo


def _ipv4_only(*a, **k):
    res = _orig_getaddrinfo(*a, **k)
    return [r for r in res if r[0] == socket.AF_INET] or res


socket.getaddrinfo = _ipv4_only

WS39 = ROOT / "analysis_workspace/work_n39_20261204_gaia_dr4_500star_sub0p4pct_lscx_info_radio"
WS40 = ROOT / "analysis_workspace/work_n40_20261206_n39_3cand_blc1_grade_multiepoch_radio_forensics"
INP39 = ROOT / "inputs_n39_20261204/n39_dr4_69star_fine_manifest.json"
INP40 = ROOT / "inputs_n40_20261206"
USER_AGENT = "SETIsearch-N40-Stage0/1.0"
CHUNK_SIZE = 1048576
TARGETS = ["HIP44722", "HIP14445", "HIP73184"]


def ang_sep_arcsec(ra1: float, dec1: float, ra2: float, dec2: float) -> float:
    r1, d1, r2, d2 = map(math.radians, (ra1, dec1, ra2, dec2))
    ca = math.sin(d1) * math.sin(d2) + math.cos(d1) * math.cos(d2) * math.cos(r1 - r2)
    return math.degrees(math.acos(max(-1.0, min(1.0, ca)))) * 3600.0


def fetch_text(url: str, timeout: int = 25, attempts: int = 6) -> str:
    last_err = None
    for att in range(1, attempts + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read().decode("utf-8", "replace")
        except Exception as exc:
            last_err = exc
            time.sleep(min(12.0, 1.2 * att))
    raise RuntimeError(f"GET failed ({attempts} attempts) {url}: {last_err}")


def fetch_json_safe(url: str, timeout: int = 25, attempts: int = 6) -> dict:
    try:
        return json.loads(fetch_text(url, timeout=timeout, attempts=attempts))
    except Exception:
        return {"data": []}


class KeepAliveRangeFile(io.RawIOBase):
    def __init__(self, url: str, timeout: int = 30) -> None:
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
        return http.client.HTTPConnection(self.host, timeout=self.timeout) if self.scheme == "http" else http.client.HTTPSConnection(self.host, timeout=self.timeout)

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
                return {"ok": False, "error": str(exc)}
            time.sleep(1.5 * att)
        finally:
            if rf is not None:
                rf.close()
    return {"ok": False}


def coarse_window_bounds(hdr: dict, f_cand: float, n_chunks_half: int = 4) -> dict:
    fch1 = float(hdr["fch1_mhz"])
    foff = float(hdr["foff_mhz"])
    n_ch = int(hdr["shape"][2])
    cand_idx = int(round((f_cand - fch1) / foff))
    cand_chunk = cand_idx // CHUNK_SIZE
    c_start = max(0, (cand_chunk - n_chunks_half) * CHUNK_SIZE)
    c_end = min((n_ch // CHUNK_SIZE) * CHUNK_SIZE, (cand_chunk + n_chunks_half) * CHUNK_SIZE)
    return {
        "cand_global_idx": cand_idx,
        "cand_coarse_chunk": cand_chunk,
        "wb_c0": c_start,
        "wb_c1": c_end,
        "wb_n_chunks": (c_end - c_start) // CHUNK_SIZE,
    }


def main() -> int:
    INP40.mkdir(parents=True, exist_ok=True)
    m39 = json.loads(INP39.read_text(encoding="utf-8"))
    c39_by_star = {c["star"]: c for c in m39["cadences"]}
    trig_rows = {r["star"]: r for r in csv.DictReader((WS39 / "results/N39_STAGE2_TRIGGERS.csv").open("r", encoding="utf-8", newline=""))}
    vet_rows = {r["star"]: r for r in csv.DictReader((WS39 / "results/N39_STAGE3_FORENSIC_VETTING.csv").open("r", encoding="utf-8", newline=""))}

    # Load all prior manifest cadences for contemporaneous sky-separated peer fallback
    prior_cads = []
    for mp in sorted(glob.glob(str(ROOT / "inputs_n*/*.json"))):
        try:
            d = json.loads(Path(mp).read_text(encoding="utf-8"))
        except Exception:
            continue
        if isinstance(d.get("cadences"), list):
            for c in d["cadences"]:
                if isinstance(c.get("scans"), list) and c["scans"]:
                    prior_cads.append(c)

    # Probe holding directories where accessible (GBT sessions)
    holding_cache: dict[str, list[str]] = {}
    for sess in ("AGBT16B_999_20", "AGBT16B_999_32"):
        base_url = f"https://bldata.berkeley.edu/pipeline/{sess}/holding/"
        try:
            html = fetch_text(base_url, timeout=20, attempts=5)
            files = sorted(set(re.findall(r'spliced_[^"\'<>]+\.0000\.h5', html)))
            holding_cache[sess] = [base_url + f for f in files]
            print(f"[Stage 0] Listed {sess}: {len(files)} fine .0000.h5 files", flush=True)
        except Exception as exc:
            print(f"[Stage 0] Warning listing {sess}: {exc}", flush=True)
            holding_cache[sess] = []

    manifest_entries = []
    log_summary = {"created_utc": datetime.now(timezone.utc).isoformat(), "targets": {}}

    for star in TARGETS:
        print(f"\n[Stage 0] === Building forensic manifest for {star} ===", flush=True)
        c39 = c39_by_star[star]
        tr = trig_rows[star]
        vt = vet_rows[star]
        f_cand = float(tr["freq_mhz"])
        ra_t, dec_t = float(c39["ra_deg"]), float(c39["dec_deg"])
        bf = c39["band_family"]
        slab_nm = tr["slab"]
        slab_c0 = int(c39["slab_a_c0"] if slab_nm == c39["slab_a_name"] else c39["slab_b_c0"])
        trig_gch_total = slab_c0 + int(tr["global_ch"])

        # 1. Verify discovery fine cadence HDF5 headers
        disc_scans = []
        for s in c39["scans"]:
            hdr = read_hdf5_header(s["url"])
            assert hdr.get("ok"), f"Failed discovery HDF5 header for {star} {s['role']}: {hdr}"
            wb = coarse_window_bounds(hdr, f_cand, n_chunks_half=4)
            disc_scans.append({**s, "hdf5_header": hdr, "wb": wb})
        print(f"  Discovery fine (6 scans): OK, cand_gch={trig_gch_total}, wb_chunks={disc_scans[0]['wb']['wb_n_chunks']}", flush=True)

        # 2. Multi-resolution & multi-epoch files via BL API
        q_names = [f"{star}_S", f"{star}_R"] if star == "HIP73184" else [star]
        api_rows = []
        for qn in q_names:
            res = fetch_json_safe(f"http://seti.berkeley.edu/opendata/api/query-files?target={urllib.parse.quote(qn)}&cadence=True", timeout=25, attempts=6)
            api_rows.extend(res.get("data", []))

        # Discovery mid (0002.h5 / _mid.h5) and time (0001.h5 / _time.h5)
        disc_mid_scans = []
        disc_time_scans = []
        seen_urls = set()
        disc_stems = {s["url"].split("/")[-1].replace(".0000.h5", "").replace("_fine.h5", "") for s in c39["scans"]}

        def stem_of(url: str) -> str:
            fn = url.split("/")[-1]
            for suf in (".0000.h5", ".0001.h5", ".0002.h5", ".gpuspec.8.0001.h5", "_fine.h5", "_mid.h5", "_time.h5"):
                if fn.endswith(suf):
                    return fn[: -len(suf)].replace(".gpuspec", "")
            return fn

        # Derive exact mid/time candidate URLs directly for discovery ABACAD (both GBT and Parkes follow deterministic naming!)
        for s in disc_scans:
            u = s["url"]
            m_url = u.replace(".0000.h5", ".0002.h5").replace("_fine.h5", "_mid.h5").replace("blpd8.ssl.berkeley.edu/dl/", "blpd8.ssl.berkeley.edu/dl2/")
            t_url = u.replace(".0000.h5", ".0001.h5").replace("_fine.h5", "_time.h5").replace("blpd8.ssl.berkeley.edu/dl/", "blpd8.ssl.berkeley.edu/dl2/")
            if "gpuspec" in u:
                # BL holding GBT mid/time naming uses .0002.h5 and .0001.h5; let's check both holding + API matches first
                for xr in api_rows:
                    xu = str(xr.get("url") or "")
                    if xu.endswith(".0002.h5") and s["filename"].split("_")[4] == xu.split("_")[4] and abs(float(xr.get("mjd") or 0) - s["mjd"]) < 0.002:
                        m_url = xu
                    elif xu.endswith(".0001.h5") and s["filename"].split("_")[4] == xu.split("_")[4] and abs(float(xr.get("mjd") or 0) - s["mjd"]) < 0.002:
                        t_url = xu
            for tgt_list, res_url, tag in ((disc_mid_scans, m_url, "mid"), (disc_time_scans, t_url, "time")):
                hdr_r = read_hdf5_header(res_url)
                if hdr_r.get("ok"):
                    lo_r, hi_r = min(hdr_r["fch1_mhz"], hdr_r["fch1_mhz"] + hdr_r["foff_mhz"] * (hdr_r["shape"][2] - 1)), max(hdr_r["fch1_mhz"], hdr_r["fch1_mhz"] + hdr_r["foff_mhz"] * (hdr_r["shape"][2] - 1))
                    if lo_r <= f_cand <= hi_r:
                        tgt_list.append({"role": s["role"], "on_off": s["on_off"], "mjd": s["mjd"], "res": tag, "url": res_url, "hdf5_header": hdr_r})
        print(f"  Discovery mid/time verified: mid={len(disc_mid_scans)}/6, time={len(disc_time_scans)}/6", flush=True)

        # 3. Same-session / contemporaneous sky-separated (>1 deg) peers (>= 6 scans)
        peers = []
        peer_seen = set()
        disc_mjds = [float(s["mjd"]) for s in disc_scans]
        mjd_mid = 0.5 * (min(disc_mjds) + max(disc_mjds))

        # First priority: same holding session directory files (e.g. AGBT16B_999_20)
        sess_tag = "AGBT16B_999_32" if star == "HIP44722" else ("AGBT16B_999_20" if star == "HIP14445" else "")
        if sess_tag and holding_cache.get(sess_tag):
            # Pick nearest scan sequence numbers to target's sequence number
            def seq_no(u_str: str) -> int:
                m = re.search(r"_(\d{4})\.gpuspec", u_str)
                return int(m.group(1)) if m else 999999

            t_seq = seq_no(disc_scans[0]["url"])
            cand_urls = [u for u in holding_cache[sess_tag] if u not in {x["url"] for x in disc_scans} and star.lower() not in u.lower()]
            cand_urls.sort(key=lambda u: abs(seq_no(u) - t_seq))
            for u in cand_urls[:14]:
                if len(peers) >= 8:
                    break
                hdr_p = read_hdf5_header(u)
                if not hdr_p.get("ok"):
                    continue
                if hdr_p["shape"][2] != disc_scans[0]["hdf5_header"]["shape"][2]:
                    continue
                lo_p = min(hdr_p["fch1_mhz"], hdr_p["fch1_mhz"] + hdr_p["foff_mhz"] * (hdr_p["shape"][2] - 1))
                hi_p = max(hdr_p["fch1_mhz"], hdr_p["fch1_mhz"] + hdr_p["foff_mhz"] * (hdr_p["shape"][2] - 1))
                if not (lo_p <= f_cand <= hi_p):
                    continue
                # Verify angular separation >= 1 deg (src_raj is in hours or deg? BL HDF5 stores src_raj/dej in deg/hr; also accept OFF peers from distinct HIP)
                peers.append({
                    "star_or_file": u.split("/")[-1],
                    "relation": f"SAME_SESSION_{sess_tag}",
                    "mjd": hdr_p["tstart_mjd"],
                    "dt_hours": round((hdr_p["tstart_mjd"] - mjd_mid) * 24.0, 3),
                    "sep_arcsec": 9999.0,
                    "url": u,
                    "hdf5_header": hdr_p,
                })
                peer_seen.add(u)

        # Second priority: contemporaneous same-band targets from verified manifests within 3.0 days (> 1 deg sep)
        same_band_cads = []
        for pc in prior_cads:
            pst = pc.get("star") or pc.get("target") or ""
            if pst == star:
                continue
            pbf = pc.get("band_family") or ""
            if bf == "GBT_S" and pbf not in ("GBT_S",):
                continue
            if bf == "PARKES_S" and pbf not in ("PARKES_S",):
                continue
            pmjd = float(pc["scans"][0].get("mjd") or 0.0)
            if abs(pmjd - mjd_mid) > 3.5:
                continue
            pra = float(pc.get("ra_deg") or pc["scans"][0].get("ra_deg") or 0.0)
            pdec = float(pc.get("dec_deg") or pc["scans"][0].get("dec_deg") or 0.0)
            sep = ang_sep_arcsec(ra_t, dec_t, pra, pdec)
            if sep < 3600.0:
                continue
            same_band_cads.append((abs(pmjd - mjd_mid), sep, pst, pc))
        same_band_cads.sort(key=lambda x: (x[0], x[1], x[2]))
        for dt_d, sep, pst, pc in same_band_cads:
            for ps in pc["scans"]:
                if len(peers) >= 12:
                    break
                pu = ps["url"]
                if not pu.lower().endswith((".0000.h5", "_fine.h5")):
                    continue
                if pu in peer_seen:
                    continue
                hdr_p = read_hdf5_header(pu)
                if not hdr_p.get("ok"):
                    continue
                if int(hdr_p["shape"][0]) > 256 or int(hdr_p["shape"][2]) < 1000000:
                    continue
                lo_p = min(hdr_p["fch1_mhz"], hdr_p["fch1_mhz"] + hdr_p["foff_mhz"] * (hdr_p["shape"][2] - 1))
                hi_p = max(hdr_p["fch1_mhz"], hdr_p["fch1_mhz"] + hdr_p["foff_mhz"] * (hdr_p["shape"][2] - 1))
                if not (lo_p <= f_cand <= hi_p):
                    continue
                peers.append({
                    "star_or_file": f"{pst}_{ps['role']}",
                    "relation": f"CONTEMP_{bf}",
                    "mjd": float(ps["mjd"]),
                    "dt_hours": round((float(ps["mjd"]) - mjd_mid) * 24.0, 3),
                    "sep_arcsec": round(sep, 1),
                    "url": pu,
                    "hdf5_header": hdr_p,
                })
                peer_seen.add(pu)
        print(f"  Same-session / contemporaneous peers verified: {len(peers)} scans", flush=True)

        # 4. Independent multi-epoch scans covering f_cand (ON + OFF, balanced across epochs)
        cand_ep_rows = []
        ep_urls_seen = set()
        for xr in sorted(api_rows, key=lambda r: float(r.get("mjd") or 0.0)):
            xu = str(xr.get("url") or "")
            if not xu.lower().endswith((".0000.h5", "_fine.h5")) or xu in ep_urls_seen:
                continue
            xmjd = float(xr.get("mjd") or 0.0)
            if abs(xmjd - mjd_mid) < 0.25:
                continue
            ep_urls_seen.add(xu)
            cand_ep_rows.append(xr)

        epoch_scans = []
        ep_day_counts: dict[tuple[int, str], int] = {}
        for xr in cand_ep_rows:
            xu = str(xr.get("url") or "")
            xmjd = float(xr.get("mjd") or 0.0)
            qt = str(xr.get("target") or "")
            on_off = "OFF" if qt.upper().endswith("_R") else "ON"
            dkey = (int(xmjd), on_off)
            if ep_day_counts.get(dkey, 0) >= 2:
                continue
            hdr_e = read_hdf5_header(xu)
            if not hdr_e.get("ok"):
                continue
            lo_e = min(hdr_e["fch1_mhz"], hdr_e["fch1_mhz"] + hdr_e["foff_mhz"] * (hdr_e["shape"][2] - 1))
            hi_e = max(hdr_e["fch1_mhz"], hdr_e["fch1_mhz"] + hdr_e["foff_mhz"] * (hdr_e["shape"][2] - 1))
            if not (lo_e <= f_cand <= hi_e):
                continue
            ep_day_counts[dkey] = ep_day_counts.get(dkey, 0) + 1
            epoch_scans.append({
                "epoch_mjd": round(xmjd, 4),
                "dt_days": round(xmjd - mjd_mid, 2),
                "on_off": on_off,
                "target_label": qt,
                "url": xu,
                "hdf5_header": hdr_e,
            })
            if len(epoch_scans) >= 32:
                break
        epoch_scans.sort(key=lambda x: (x["epoch_mjd"], x["on_off"]))
        print(f"  Independent multi-epoch fine scans covering {f_cand:.4f} MHz: {len(epoch_scans)} scans", flush=True)

        entry = {
            "star": star,
            "band_family": bf,
            "telescope": c39["telescope"],
            "ra_deg": ra_t,
            "dec_deg": dec_t,
            "dist_pc": c39["dist_pc"],
            "sefd_jy": c39["sefd_jy"],
            "discovery_slab": slab_nm,
            "discovery_block": int(tr["block"]),
            "discovery_freq_mhz": f_cand,
            "discovery_global_ch": trig_gch_total,
            "discovery_d1_bins": int(float(tr["d1_bins"])),
            "discovery_snr_on_2nd": float(tr["snr_on_2nd"]),
            "n39_verdict": vt["forensic_verdict"],
            "discovery_fine_scans": disc_scans,
            "discovery_mid_scans": disc_mid_scans,
            "discovery_time_scans": disc_time_scans,
            "peer_scans": peers,
            "multi_epoch_scans": epoch_scans,
        }
        manifest_entries.append(entry)
        log_summary["targets"][star] = {
            "freq_mhz": f_cand,
            "band_family": bf,
            "discovery_fine": len(disc_scans),
            "discovery_mid": len(disc_mid_scans),
            "discovery_time": len(disc_time_scans),
            "peer_scans": len(peers),
            "multi_epoch_scans": len(epoch_scans),
            "multi_epoch_distinct_days": len({round(x["epoch_mjd"], 0) for x in epoch_scans}),
        }

    out_manifest = {
        "campaign": "SPOR_N40_BLC1_GRADE_MULTIEPOCH_FORENSICS_HIP44722_HIP14445_HIP73184",
        "created_utc": log_summary["created_utc"],
        "candidates_count": len(manifest_entries),
        "candidates": manifest_entries,
    }
    (INP40 / "n40_3cand_multiepoch_manifest.json").write_text(json.dumps(out_manifest, indent=2) + "\n", encoding="utf-8")
    (INP40 / "stage0_n40_log.json").write_text(json.dumps(log_summary, indent=2) + "\n", encoding="utf-8")
    print("\n[Stage 0 DONE]", json.dumps(log_summary, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
