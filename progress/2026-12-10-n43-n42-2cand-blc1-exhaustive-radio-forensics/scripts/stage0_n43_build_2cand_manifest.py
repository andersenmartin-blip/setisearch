#!/usr/bin/env python3
"""Spor N43 Stage 0: Build Exhaustive Six-Pillar BLC1/N41-Grade Radio Forensic Manifest
for the 3 Unresolved Spor N42 Triggers across 2 Stars:
  - HIP43726_A (1417.9659686 MHz, GBT_L, Tier-1 Gaia DR4 exoplanet candidate + NSS)
  - HIP43726_B (1417.9661473 MHz, GBT_L, Tier-1 Gaia DR4 exoplanet candidate + NSS)
  - HIP108156  (1420.0051108 MHz, GBT_L, HI 21 cm band, raw OFF = 9.652 sigma)

Verifies in RAM via HTTP HEAD + KeepAliveRangeFile HDF5 header reads (zero disk HDF5):
  1. 6/6 discovery .0000.h5 fine scans (A1..D1) + 8-chunk (~23.4 MHz) wideband bounds
  2. 6/6 discovery .0002.h5 mid-res scans + 6/6 .0001.h5 high-time-res scans
  3. ALL non-target .0000.h5 peers in discovery session (24 in AGBT16A_999_153, 54 in AGBT16A_999_250)
     + up to 12 contemporaneous (>1 deg, |dt| <= 3.5 d) L-band manifest peers
  4. Multi-epoch independent .0000.h5 archival scans (|dt| >= 0.25 d) from both
     bldata.berkeley.edu/pipeline/ subdirs and seti.berkeley.edu/opendata/api/.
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
if str(PYDEPS) not in sys.path:
    sys.path.insert(0, str(PYDEPS))

import h5py  # noqa: E402
import hdf5plugin  # noqa: E402,F401

N42_MANIFEST = ROOT / "inputs_n42_20261207/n42_dr4_100star_fine_manifest.json"
N42_VETTING = ROOT / "analysis_workspace/work_n42_20261207_gaia_dr4_600star_allsky_lscx_blc1_info_radio/results/N42_STAGE3_FORENSIC_VETTING.csv"
INP43 = ROOT / "inputs_n43_20261210"
BLDATA_URL = "https://bldata.berkeley.edu/pipeline/"
CHUNK_SIZE = 1048576
USER_AGENT = "SETIsearch-N43-Stage0/1.0"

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
    N42_MANIFEST,
]


def norm_name(s: str) -> str:
    return re.sub(r"[^A-Z0-9.+]", "", str(s or "").upper())


def ang_sep_arcsec(ra1: float, dec1: float, ra2: float, dec2: float) -> float:
    r1, d1, r2, d2 = map(math.radians, (ra1, dec1, ra2, dec2))
    ca = math.sin(d1) * math.sin(d2) + math.cos(d1) * math.cos(d2) * math.cos(r1 - r2)
    return math.degrees(math.acos(max(-1.0, min(1.0, ca)))) * 3600.0


def seq_num(fname: str) -> int:
    m = re.search(r"_(\d{4})\.(?:gpuspec|0)", fname)
    if m:
        return int(m.group(1))
    m2 = re.search(r"_(\d{4})\.", fname)
    return int(m2.group(1)) if m2 else -1


class KeepAliveRangeFile(io.RawIOBase):
    """Persistent HTTP/HTTPS Keep-Alive reader for zero-disk HDF5 header verification."""

    def __init__(self, url: str, block_sz: int = 262144) -> None:
        p = urllib.parse.urlparse(url)
        self.scheme = p.scheme or "https"
        self.host = p.netloc
        self.path = p.path + ("?" + p.query if p.query else "")
        self.conn = self._make_conn()
        self.conn.request("HEAD", self.path, headers={"User-Agent": USER_AGENT})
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
                time.sleep(0.8 * att)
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


HDR_CACHE: dict[str, dict] = {}


def read_hdf5_header(url: str) -> dict:
    if url in HDR_CACHE:
        return HDR_CACHE[url]
    for att in range(1, 5):
        rf = None
        try:
            rf = KeepAliveRangeFile(url)
            with h5py.File(rf, "r") as hf:
                ds = hf["data"]
                at = dict(ds.attrs)
                res = {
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
            HDR_CACHE[url] = res
            return res
        except Exception as exc:
            if att == 4:
                res = {"ok": False, "url": url, "error": str(exc)}
                HDR_CACHE[url] = res
                return res
            time.sleep(1.0 * att)
        finally:
            if rf is not None:
                rf.close()
    return {"ok": False, "url": url}


def fetch_text_safe(url: str, timeout: int = 12) -> str:
    for att in range(1, 3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read().decode("utf-8", errors="replace")
        except Exception:
            time.sleep(0.5 * att)
    return ""


def fetch_json_safe(url: str, timeout: int = 15) -> dict:
    txt = fetch_text_safe(url, timeout=timeout)
    if not txt:
        return {"data": []}
    try:
        return json.loads(txt)
    except Exception:
        return {"data": []}


def freq_covers(hdr: dict, f_mhz: float) -> bool:
    if not hdr.get("ok"):
        return False
    sh = hdr["shape"]
    if len(sh) < 3 or int(sh[2]) < 1:
        return False
    lo = min(hdr["fch1_mhz"], hdr["fch1_mhz"] + hdr["foff_mhz"] * (sh[2] - 1))
    hi = max(hdr["fch1_mhz"], hdr["fch1_mhz"] + hdr["foff_mhz"] * (sh[2] - 1))
    return lo <= f_mhz <= hi


def is_fine_hdr(hdr: dict) -> bool:
    if not hdr.get("ok"):
        return False
    sh = hdr["shape"]
    return len(sh) >= 3 and 8 <= int(sh[0]) <= 256 and int(sh[2]) >= 1_000_000


def wb_bounds(hdr0: dict, f_cand: float, n_chunks_half: int = 4) -> dict:
    fch1, foff = float(hdr0["fch1_mhz"]), float(hdr0["foff_mhz"])
    n_ch = int(hdr0["shape"][2])
    cand_gch = int(round((f_cand - fch1) / foff))
    cand_chunk = cand_gch // CHUNK_SIZE
    max_chunks = n_ch // CHUNK_SIZE
    c_lo = max(0, cand_chunk - n_chunks_half)
    c_hi = min(max_chunks, c_lo + 2 * n_chunks_half)
    return {
        "cand_global_idx": cand_gch,
        "cand_coarse_chunk": cand_chunk,
        "chunk_lo_idx": c_lo,
        "chunk_hi_idx": c_hi,
        "wb_n_chunks": c_hi - c_lo,
        "wb_c0": c_lo * CHUNK_SIZE,
        "wb_c1": c_hi * CHUNK_SIZE,
    }


def main() -> int:
    t0 = time.time()
    INP43.mkdir(parents=True, exist_ok=True)
    m42 = json.loads(N42_MANIFEST.read_text(encoding="utf-8"))
    cad_by_star = {c["star"]: c for c in m42["cadences"]}
    vet_rows = [r for r in csv.DictReader(N42_VETTING.open("r", encoding="utf-8", newline="")) if int(r["unresolved_eti"]) > 0]
    assert len(vet_rows) == 3, f"Expected 3 unresolved N42 triggers, got {len(vet_rows)}"

    # Load all verified 600-star manifests for contemporaneous sky-separated peers
    all_cads: list[dict] = []
    for mp in PRIOR_FINE_MANIFESTS:
        d = json.loads(mp.read_text(encoding="utf-8"))
        for c in d.get("cadences", []):
            if isinstance(c.get("scans"), list) and c["scans"]:
                all_cads.append(c)

    # Pre-build trigger specs (preserve order)
    trig_specs = [
        ("HIP43726_A", "HIP43726", float(vet_rows[0]["freq_mhz"]), int(vet_rows[0]["block"]), int(vet_rows[0]["global_ch"]), float(vet_rows[0]["snr_on_2nd"])),
        ("HIP43726_B", "HIP43726", float(vet_rows[1]["freq_mhz"]), int(vet_rows[1]["block"]), int(vet_rows[1]["global_ch"]), float(vet_rows[1]["snr_on_2nd"])),
        ("HIP108156", "HIP108156", float(vet_rows[2]["freq_mhz"]), int(vet_rows[2]["block"]), int(vet_rows[2]["global_ch"]), float(vet_rows[2]["snr_on_2nd"])),
    ]
    assert trig_specs[0][2] < 1418.0 and abs(trig_specs[2][2] - 1420.0051108) < 1e-6

    candidates_out = []
    log_targets = {}

    for trig_id, star, f_cand, blk_n42, gch_n42, snr_on2 in trig_specs:
        print(f"\n[Stage 0] === Building exhaustive manifest for {trig_id} ({star} @ {f_cand:.7f} MHz) ===", flush=True)
        c42 = cad_by_star[star]
        sess_id = c42["session_id"]
        hurl = c42["session_holding_url"]
        hn = norm_name(star)
        ra_t, dec_t = float(c42["ra_deg"]), float(c42["dec_deg"])
        disc_mjds = [float(s["mjd"]) for s in c42["scans"]]
        mjd_a1 = disc_mjds[0]
        mjd_mid = 0.5 * (min(disc_mjds) + max(disc_mjds))
        disc_urls = {s["url"] for s in c42["scans"]}

        html_h = fetch_text_safe(hurl, timeout=15)
        all_h5_set = set(re.findall(r'href="([^"]+\.h5)"', html_h))

        def resolve_sub_url(fine_u: str) -> str:
            base_fn = fine_u.split("/")[-1]
            for suf in (".8.0001.h5", ".0001.h5"):
                cand_fn = base_fn.replace(".0000.h5", suf)
                if cand_fn in all_h5_set:
                    return fine_u.rsplit("/", 1)[0] + "/" + cand_fn
            return fine_u.replace(".0000.h5", ".8.0001.h5")

        # 1. Discovery fine + mid (.0002.h5) + time/subms (.8.0001.h5 or .0001.h5)
        disc_fine = []
        disc_mid = []
        disc_subms = []
        hdr_urls = [s["url"] for s in c42["scans"]]
        mid_urls = [s["url"].replace(".0000.h5", ".0002.h5") for s in c42["scans"]]
        sub_urls = [resolve_sub_url(s["url"]) for s in c42["scans"]]
        with ThreadPoolExecutor(max_workers=6) as ex:
            hdrs_all = list(ex.map(read_hdf5_header, hdr_urls + mid_urls + sub_urls))
        fine_h, mid_h, sub_h = hdrs_all[:6], hdrs_all[6:12], hdrs_all[12:18]

        wb8 = wb_bounds(fine_h[0], f_cand, n_chunks_half=4)
        for s, hf, hm, hs in zip(c42["scans"], fine_h, mid_h, sub_h):
            assert hf.get("ok") and is_fine_hdr(hf) and freq_covers(hf, f_cand), f"Fine check failed {s['url']}"
            assert hm.get("ok") and freq_covers(hm, f_cand), f"Mid check failed {hm}"
            assert hs.get("ok") and freq_covers(hs, f_cand), f"Sub-ms check failed {hs}"
            ch_sub = int(round((f_cand - hs["fch1_mhz"]) / hs["foff_mhz"]))
            disc_fine.append({**s, "hdf5_header": hf})
            disc_mid.append({"role": s["role"], "on_off": s["on_off"], "mjd": float(s["mjd"]), "url": hm["url"], "hdf5_header": hm})
            disc_subms.append({"role": s["role"], "on_off": s["on_off"], "mjd": float(s["mjd"]), "url": hs["url"], "ch_cand": ch_sub, "hdf5_header": hs})

        print(
            f"  Discovery verified: fine=6/6 (wb={wb8['wb_n_chunks']} chunks), "
            f"mid=6/6 {mid_h[0]['shape']}, subms=6/6 {sub_h[0]['shape']} ch={disc_subms[0]['ch_cand']}",
            flush=True,
        )

        # 2. ALL non-target .0000.h5 peers in discovery session
        html_h = fetch_text_safe(hurl, timeout=15)
        all_fine_fns = sorted(set(re.findall(r'href="([^"]+\.0000\.h5)"', html_h)), key=seq_num)
        peer_sess_urls = [
            hurl + fn.split("/")[-1]
            for fn in all_fine_fns
            if (hurl + fn.split("/")[-1]) not in disc_urls and hn not in norm_name(fn)
        ]
        with ThreadPoolExecutor(max_workers=8) as ex:
            p_hdrs = list(ex.map(read_hdf5_header, peer_sess_urls))

        session_peers = []
        for hdr in p_hdrs:
            if not is_fine_hdr(hdr) or not freq_covers(hdr, f_cand):
                continue
            fn = hdr["url"].split("/")[-1]
            session_peers.append({
                "filename": fn,
                "seq_num": seq_num(fn),
                "source_name": hdr["source_name"] or fn.split("_")[-2],
                "relation": f"SAME_SESSION_{sess_id}",
                "mjd": float(hdr["tstart_mjd"]),
                "dt_hours_from_a1": round((float(hdr["tstart_mjd"]) - mjd_a1) * 24.0, 4),
                "url": hdr["url"],
                "hdf5_header": hdr,
            })
        session_peers.sort(key=lambda d: d["seq_num"])

        # Add contemporaneous (>1 deg, |dt| <= 3.5 d) L-band manifest peers
        contemp_cands = []
        seen_peer_u = {p["url"] for p in session_peers} | disc_urls
        for pc in all_cads:
            pst = pc.get("star") or ""
            if pst == star or pc.get("band_family") != "GBT_L":
                continue
            ps0 = pc["scans"][0]
            dt_d = abs(float(ps0.get("mjd") or 0.0) - mjd_mid)
            if dt_d > 3.5:
                continue
            sep = ang_sep_arcsec(ra_t, dec_t, float(pc.get("ra_deg") or ps0["ra_deg"]), float(pc.get("dec_deg") or ps0["dec_deg"]))
            if sep < 3600.0:
                continue
            contemp_cands.append((dt_d, sep, pst, pc))
        contemp_cands.sort(key=lambda x: (x[0], x[1], x[2]))

        contemp_urls = []
        for dt_d, sep, pst, pc in contemp_cands[:4]:
            for sc in pc["scans"]:
                if sc["url"] not in seen_peer_u and len(contemp_urls) < 12:
                    contemp_urls.append((pst, dt_d, sep, sc["url"]))
                    seen_peer_u.add(sc["url"])
        with ThreadPoolExecutor(max_workers=6) as ex:
            c_hdrs = list(ex.map(read_hdf5_header, [x[3] for x in contemp_urls]))

        contemp_peers = []
        for (pst, dt_d, sep, _), hdr in zip(contemp_urls, c_hdrs):
            if not is_fine_hdr(hdr) or not freq_covers(hdr, f_cand):
                continue
            contemp_peers.append({
                "filename": hdr["url"].split("/")[-1],
                "seq_num": seq_num(hdr["url"]),
                "source_name": pst,
                "relation": "CONTEMP_GBT_L",
                "mjd": float(hdr["tstart_mjd"]),
                "dt_hours_from_a1": round((float(hdr["tstart_mjd"]) - mjd_a1) * 24.0, 4),
                "sep_arcsec": round(sep, 1),
                "url": hdr["url"],
                "hdf5_header": hdr,
            })

        print(f"  Peers verified: session={len(session_peers)}, contemp_L={len(contemp_peers)}", flush=True)

        # 3. Multi-epoch independent fine scans (|dt| >= 0.25d) from bldata other_sessions + BL OpenData API
        ep_candidates: list[tuple[str, str, float]] = []
        seen_ep = set(disc_urls)

        # (a) bldata other_sessions
        for osess in c42.get("other_sessions", []):
            for sub_dir in ("holding/", "collate/", "collate0/", "collate1/", "collate2/"):
                sub_url = f"{BLDATA_URL}{osess}/{sub_dir}"
                txt = fetch_text_safe(sub_url, timeout=10)
                if not txt:
                    continue
                for fn in sorted(set(re.findall(r'href="([^"]+\.0000\.h5)"', txt))):
                    fn_c = fn.split("/")[-1]
                    if hn not in norm_name(fn_c):
                        continue
                    fu = sub_url + fn_c
                    if fu in seen_ep:
                        continue
                    seen_ep.add(fu)
                    is_off = ("_OFF" in fn_c.upper()) or ("_R_" in fn_c.upper())
                    ep_candidates.append((fu, "OFF" if is_off else "ON", 0.0))

        # (b) BL OpenData API
        for q_name in (star, c42.get("bl_query_target") or star):
            res_api = fetch_json_safe(f"https://seti.berkeley.edu/opendata/api/query-files?target={urllib.parse.quote(q_name)}&cadence=True", timeout=12)
            for xr in res_api.get("data", []):
                xu = str(xr.get("url") or "")
                if not xu.lower().endswith((".0000.h5", "_fine.h5")) or xu in seen_ep:
                    continue
                xmjd = float(xr.get("mjd") or 0.0)
                if xmjd > 0 and abs(xmjd - mjd_mid) < 0.25:
                    continue
                seen_ep.add(xu)
                t_lbl = str(xr.get("target") or "").upper()
                oo = "OFF" if (t_lbl.endswith("_OFF") or t_lbl.endswith("_R")) else "ON"
                ep_candidates.append((xu, oo, xmjd))

        # Prioritize OFF scans first, cap header checks cleanly
        ep_candidates.sort(key=lambda x: (0 if x[1] == "OFF" else 1, x[2], x[0]))
        with ThreadPoolExecutor(max_workers=6) as ex:
            ep_hdrs = list(ex.map(read_hdf5_header, [x[0] for x in ep_candidates[:36]]))

        epoch_scans = []
        for (ep_u, oo, api_mjd), hdr in zip(ep_candidates[:36], ep_hdrs):
            if not is_fine_hdr(hdr) or not freq_covers(hdr, f_cand):
                continue
            emjd = float(hdr["tstart_mjd"] or api_mjd or 0.0)
            if emjd > 0 and abs(emjd - mjd_mid) < 0.25:
                continue
            epoch_scans.append({
                "epoch_mjd": round(emjd, 5),
                "dt_days": round(emjd - mjd_mid, 3),
                "on_off": oo,
                "source_name": hdr["source_name"] or ep_u.split("/")[-1],
                "url": ep_u,
                "hdf5_header": hdr,
            })
            if len(epoch_scans) >= 24:
                break
        epoch_scans.sort(key=lambda x: (x["epoch_mjd"], x["on_off"]))
        print(f"  Multi-epoch independent fine scans covering {f_cand:.5f} MHz: {len(epoch_scans)}", flush=True)

        candidates_out.append({
            "trigger_id": trig_id,
            "star": star,
            "band_family": "GBT_L",
            "telescope": "GBT",
            "session_id": sess_id,
            "ra_deg": ra_t,
            "dec_deg": dec_t,
            "dist_pc": float(c42["dist_pc"]),
            "sefd_jy": float(c42["sefd_jy"]),
            "is_exoplanet_host": bool(c42["is_exoplanet_host"]),
            "discovery_block": blk_n42,
            "discovery_global_ch": gch_n42,
            "discovery_freq_mhz": f_cand,
            "discovery_snr_on_2nd": snr_on2,
            "discovery_fine_scans": disc_fine,
            "discovery_mid_scans": disc_mid,
            "discovery_subms_scans": disc_subms,
            "session_all_peers": session_peers,
            "contemp_lband_peers": contemp_peers,
            "wb_8chunks": wb8,
            "multi_epoch_scans": epoch_scans,
        })
        log_targets[trig_id] = {
            "star": star,
            "freq_mhz": f_cand,
            "discovery_fine": len(disc_fine),
            "discovery_mid": len(disc_mid),
            "discovery_subms": len(disc_subms),
            "session_peers": len(session_peers),
            "contemp_peers": len(contemp_peers),
            "wb_8chunks_bw_mhz": round(wb8["wb_n_chunks"] * CHUNK_SIZE * abs(fine_h[0]["foff_mhz"]), 3),
            "multi_epoch_scans": len(epoch_scans),
        }

    manifest = {
        "campaign": "SPOR_N43_N42_2CAND_BLC1_EXHAUSTIVE_RADIO_FORENSICS",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "triggers_count": len(candidates_out),
        "unique_stars": sorted({c["star"] for c in candidates_out}),
        "candidates": candidates_out,
    }
    (INP43 / "n43_2cand_exhaustive_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    s0_log = {
        "created_utc": manifest["created_utc"],
        "elapsed_s": round(time.time() - t0, 2),
        "triggers_count": len(candidates_out),
        "unique_stars": manifest["unique_stars"],
        "targets": log_targets,
    }
    (INP43 / "stage0_n43_log.json").write_text(json.dumps(s0_log, indent=2) + "\n", encoding="utf-8")
    print("\n[Stage 0 DONE]", json.dumps(s0_log, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
