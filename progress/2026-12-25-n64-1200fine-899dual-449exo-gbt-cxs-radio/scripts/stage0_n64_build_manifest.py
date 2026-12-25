#!/usr/bin/env python3
"""
Spor N64 Stage 0: Build 100-Star Live GBT Fine-Channel (2.794 Hz, .0000.h5)
Dual-Regime Exoplanet-Host Manifest (GBT_C + GBT_X + GBT_S).

Selects exactly 100 pairwise-independent, beam-independent (>= 300 arcsec from
all 1,100 prior Fine-Channel stars in N63_FINE_1100_CATALOG.csv and pairwise)
confirmed/TESS exoplanet hosts strictly from the N63 SUBMS_ONLY North GBT clean
C/X/S pool (excluding GBT_L PCS 1850-1995 MHz and GBT_S < 2010 MHz).

Target band quotas: 30 GBT_C + 40 GBT_X + 30 GBT_S (clean fallback from
remaining verified clean C/X/S pool to reach exactly 100).

Every single one of the 600 scans (6 per cadence: A1, B1, A2, C1, A3, D1) is
verified live via HTTP HEAD 200 + Accept-Ranges: bytes and RAM-only HDF5 header
inspection (12 <= n_t <= 64, consistent shape[-1] & fch1 across all 6 scans).
Zero raw HDF5 files written to disk.
"""
from __future__ import annotations

import os

os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")
os.environ.setdefault("NUMEXPR_NUM_THREADS", "1")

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
from collections import Counter, OrderedDict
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

WS63 = ROOT / "analysis_workspace/work_n63_20261224_dual_regime_1100x1100_radio_seti_publication_v2"
N63_FINE_CSV = WS63 / "results/N63_FINE_1100_CATALOG.csv"
N63_UNIFIED_CSV = WS63 / "results/N63_UNIFIED_MASTER_CATALOG.csv"

SOURCE_SUBMS_MANIFESTS = [
    ("N48", ROOT / "inputs_n48_20261212/n48_100star_500subms_exo_cx_manifest.json"),
    ("N51", ROOT / "inputs_n51_20261213/n51_110star_610subms_cx_exo_manifest.json"),
    ("N56", ROOT / "inputs_n56_20261219/n56_110star_830subms_cx_exo_manifest.json"),
    ("N57", ROOT / "inputs_n57_20261220/n57_170star_1000subms_lscx_exo_manifest.json"),
]

INP64 = ROOT / "inputs_n64_20261225"
OUT_MANIFEST = INP64 / "n64_100star_1200fine_dual_exo_cxs_manifest.json"
OUT_LOG = INP64 / "stage0_n64_log.json"

TARGET_TOTAL = 100
BAND_QUOTAS = {"GBT_C": 30, "GBT_X": 40, "GBT_S": 30}
SEFD_BY_BAND = {"GBT_C": 10.0, "GBT_X": 15.0, "GBT_S": 12.0}
BEAM_EXCLUSION_ARCSEC = 300.0
CHUNK_SIZE = 1048576
USER_AGENT = "SETIsearch-N64-Stage0/1.0"

RFI_EXCLUSION_BANDS_MHZ = [
    (1560.0, 1610.0),  # GNSS
    (1850.0, 1995.0),  # PCS cellular
    (2110.0, 2200.0),  # AWS
    (2320.0, 2345.0),  # SiriusXM / SDARS
]


def norm_name(s: str) -> str:
    s = str(s or "").upper().strip().replace(" ", "")
    if not s.startswith("HIP") and (s.endswith("_S") or s.endswith("_R")):
        s = s[:-2]
    elif s.endswith("_S") or s.endswith("_R"):
        s = s[:-2]
    return re.sub(r"[^A-Z0-9.+]", "", s)


def is_true(val: object) -> bool:
    return str(val or "").strip().lower() in ("true", "1", "yes", "t")


def parse_float(val: object, default: float = 0.0) -> float:
    try:
        s = str(val or "").strip()
        return float(s) if s else default
    except Exception:
        return default


def ang_sep_arcsec(ra1: float, dec1: float, ra2: float, dec2: float) -> float:
    r1, d1, r2, d2 = map(math.radians, (ra1, dec1, ra2, dec2))
    ca = math.sin(d1) * math.sin(d2) + math.cos(d1) * math.cos(d2) * math.cos(r1 - r2)
    return math.degrees(math.acos(max(-1.0, min(1.0, ca)))) * 3600.0


def normalize_url(u: str) -> str:
    s = str(u or "").strip()
    if s.startswith("http://bldata.berkeley.edu"):
        return "https://" + s[len("http://"):]
    return s


def subms_to_fine_url(u: str) -> str:
    u_norm = normalize_url(u)
    u_fine = re.sub(r"(?:\.\d+)?\.0001\.h5$", ".0000.h5", u_norm)
    return u_fine


class KeepAliveRangeFile(io.RawIOBase):
    """Persistent HTTP/HTTPS Keep-Alive reader with OrderedDict LRU-1024 (512 KiB blocks)."""

    def __init__(self, url: str, timeout: int = 20) -> None:
        p = urllib.parse.urlparse(url)
        self.scheme = p.scheme or "https"
        self.host = p.netloc
        self.path = p.path + ("?" + p.query if p.query else "")
        self.timeout = timeout
        self.conn = self._make_conn()
        try:
            self.conn.request("HEAD", self.path, headers={"User-Agent": USER_AGENT})
            r = self.conn.getresponse()
            r.read()
        except Exception:
            self.close()
            raise
        if r.status != 200:
            st = r.status
            self.close()
            raise IOError(f"HEAD HTTP {st} on {url}")
        ar = str(r.getheader("Accept-Ranges") or "").lower()
        if "bytes" not in ar:
            self.close()
            raise IOError(f"Accept-Ranges={ar!r} missing bytes on {url}")
        self.size = int(r.getheader("Content-Length") or 0)
        if self.size < 10_000_000:
            sz = self.size
            self.close()
            raise IOError(f"Suspicious small size {sz} on {url}")
        self.pos = 0
        self.bytes_read = 0
        self.n_reqs = 0
        self._cache: OrderedDict[int, bytes] = OrderedDict()
        self.block_sz = 524288
        self.max_cache_blocks = 1024

    def _make_conn(self):
        return (
            http.client.HTTPConnection(self.host, timeout=self.timeout)
            if self.scheme == "http"
            else http.client.HTTPSConnection(self.host, timeout=self.timeout)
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
        raise IOError(f"Range failed on {self.path}")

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
            if bidx in self._cache:
                self._cache.move_to_end(bidx)
            else:
                lo = bidx * self.block_sz
                hi = min(self.size - 1, lo + self.block_sz - 1)
                if len(self._cache) >= self.max_cache_blocks:
                    self._cache.popitem(last=False)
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


def read_h5_header(url: str) -> dict:
    rf = None
    try:
        rf = KeepAliveRangeFile(url, timeout=20)
        with h5py.File(rf, "r") as hf:
            ds = hf["data"]
            at = dict(ds.attrs)
            shp = [int(x) for x in ds.shape]
            if len(shp) < 3:
                raise ValueError(f"ndim={len(shp)} < 3")
            n_t = shp[0]
            if not (12 <= n_t <= 64):
                raise ValueError(f"n_t={n_t} outside [12,64]")
            n_chans = shp[-1]
            if n_chans < 16 * CHUNK_SIZE:
                raise ValueError(f"n_chans={n_chans} < 16*1048576")
            chunks = [int(x) for x in ds.chunks] if ds.chunks else None
            if chunks and chunks[-1] > 2_097_152:
                raise ValueError(f"chunk_f={chunks[-1]} > 2097152")
            foff = float(at["foff"])
            if not (2.5e-6 <= abs(foff) <= 3.2e-6):
                raise ValueError(f"foff={foff} outside fine range")
            fch1 = float(at["fch1"])
            f2 = fch1 + foff * (n_chans - 1)
            return {
                "shape": shp,
                "chunks": chunks,
                "n_t": n_t,
                "n_chans": n_chans,
                "fch1_mhz": fch1,
                "foff_mhz": foff,
                "tsamp_s": float(at["tsamp"]),
                "f_lo_mhz": min(fch1, f2),
                "f_hi_mhz": max(fch1, f2),
                "remote_bytes": rf.size,
                "hdr_bytes_read": rf.bytes_read,
            }
    finally:
        if rf is not None:
            rf.close()


def overlaps_rfi_band(flo: float, fhi: float) -> bool:
    for rlo, rhi in RFI_EXCLUSION_BANDS_MHZ:
        if fhi >= rlo and flo <= rhi:
            return True
    return False


def choose_clean_slabs(hdr: dict, band_family: str) -> dict | None:
    fch1 = hdr["fch1_mhz"]
    foff = hdr["foff_mhz"]
    n_chans = hdr["n_chans"]
    n_coarse = n_chans // CHUNK_SIZE
    lo_idx = max(4, n_coarse // 8)
    hi_idx = min(n_coarse - 5, n_coarse - n_coarse // 8 - 1)
    if hi_idx - lo_idx < 8:
        return None

    clean_indices = []
    for ci in range(lo_idx, hi_idx + 1):
        c0 = ci * CHUNK_SIZE
        c1 = c0 + CHUNK_SIZE
        fa = fch1 + foff * c0
        fb = fch1 + foff * (c1 - 1)
        flo, fhi = min(fa, fb), max(fa, fb)
        if not overlaps_rfi_band(flo, fhi):
            clean_indices.append((ci, c0, c1, flo, fhi))
    if len(clean_indices) < 2:
        return None

    t_a = n_coarse // 4
    t_b = (3 * n_coarse) // 4
    cand_a = min(clean_indices, key=lambda x: abs(x[0] - t_a))
    b_pool = [x for x in clean_indices if abs(x[0] - cand_a[0]) >= 8]
    if not b_pool:
        return None
    cand_b = min(b_pool, key=lambda x: abs(x[0] - t_b))
    # Order slab A < slab B by index
    if cand_b[0] < cand_a[0]:
        cand_a, cand_b = cand_b, cand_a

    sa_ci, sa_c0, sa_c1, sa_flo, sa_fhi = cand_a
    sb_ci, sb_c0, sb_c1, sb_flo, sb_fhi = cand_b
    sa_mid = 0.5 * (sa_flo + sa_fhi)
    sb_mid = 0.5 * (sb_flo + sb_fhi)
    return {
        "slab_a_name": f"{band_family}_{sa_mid:.0f}",
        "slab_a_coarse_idx": sa_ci,
        "slab_a_target_mhz": round(sa_mid, 4),
        "slab_a_c0": sa_c0,
        "slab_a_c1": sa_c1,
        "slab_a_f_lo_mhz": round(sa_flo, 6),
        "slab_a_f_hi_mhz": round(sa_fhi, 6),
        "slab_b_name": f"{band_family}_{sb_mid:.0f}",
        "slab_b_coarse_idx": sb_ci,
        "slab_b_target_mhz": round(sb_mid, 4),
        "slab_b_c0": sb_c0,
        "slab_b_c1": sb_c1,
        "slab_b_f_lo_mhz": round(sb_flo, 6),
        "slab_b_f_hi_mhz": round(sb_fhi, 6),
    }


def verify_cadence_live(cand: dict) -> tuple[bool, dict | str]:
    scans_in = cand["scans_raw"]
    if len(scans_in) != 6:
        return False, f"expected 6 scans, got {len(scans_in)}"
    fine_urls = [subms_to_fine_url(sc["url"]) for sc in scans_in]
    if any(not u.endswith(".0000.h5") for u in fine_urls):
        return False, "url did not convert to .0000.h5"
    if len(set(fine_urls)) != 6:
        return False, "duplicate converted scan urls"

    headers = []
    for idx, u in enumerate(fine_urls):
        try:
            hdr = read_h5_header(u)
            headers.append(hdr)
        except Exception as exc:
            return False, f"scan{idx} ({u.split('/')[-1]}): {exc}"

    h0 = headers[0]
    for idx, h in enumerate(headers[1:], start=1):
        if h["n_chans"] != h0["n_chans"]:
            return False, f"scan{idx} n_chans mismatch {h['n_chans']} vs {h0['n_chans']}"
        if abs(h["fch1_mhz"] - h0["fch1_mhz"]) > 0.05:
            return False, f"scan{idx} fch1 mismatch {h['fch1_mhz']} vs {h0['fch1_mhz']}"

    slabs = choose_clean_slabs(h0, cand["band_family"])
    if slabs is None:
        return False, "no clean interior slab pair avoiding RFI exclusion bands"

    roles_default = ["A1", "B1", "A2", "C1", "A3", "D1"]
    on_off_default = ["ON", "OFF", "ON", "OFF", "ON", "OFF"]
    scans_out = []
    for idx, (sc, fu, hdr) in enumerate(zip(scans_in, fine_urls, headers)):
        fname = fu.rsplit("/", 1)[-1]
        rb = int(hdr["remote_bytes"])
        scans_out.append({
            "role": sc.get("role") or roles_default[idx],
            "on_off": sc.get("on_off") or on_off_default[idx],
            "api_target": sc.get("api_target") or cand["star"],
            "mjd": float(sc.get("mjd") or 0.0),
            "remote_bytes": rb,
            "slab_a_bytes": rb,
            "slab_b_bytes": rb,
            "url": fu,
            "slab_a_url": fu,
            "slab_b_url": fu,
            "filename": fname,
            "slab_b_filename": fname,
            "seq": int(sc.get("seq", idx)),
            "ra_deg": float(sc.get("ra_deg") or cand["ra_deg"]),
            "dec_deg": float(sc.get("dec_deg") or cand["dec_deg"]),
            "n_t_hdr": int(hdr["n_t"]),
            "fch1_mhz": float(hdr["fch1_mhz"]),
        })

    fc = round(0.5 * (h0["f_lo_mhz"] + h0["f_hi_mhz"]), 3)
    m = re.search(r"_(guppi_\d+_\d+)_", scans_out[0]["filename"])
    cad_id = f"{cand['source_campaign']}_{cand['star']}_{m.group(1) if m else 'CAD'}"
    sess_id = cand.get("session_id") or (f"MJD_{int(scans_out[0]['mjd'])}" if scans_out[0]["mjd"] > 0 else cand["source_campaign"])
    cad_out = {
        "star": cand["star"],
        "bl_query_target": cand["bl_query_target"],
        "common_name": cand["common_name"],
        "source_subms_campaign": cand["source_campaign"],
        "telescope": "GBT",
        "band": cand["band_family"],
        "band_family": cand["band_family"],
        "hemisphere": "North",
        "sefd_jy": SEFD_BY_BAND[cand["band_family"]],
        "source_layout": "BLDATA_SUBMS_SIBLING_0000H5",
        "priority_cohort": "DUAL_REGIME_EXOPLANET_HOST",
        "priority_tier": "DUAL_REGIME_EXOPLANET_HOST",
        "dist_pc": round(cand["dist_pc"], 4),
        "dist_source": "N63_UNIFIED_MASTER",
        "ra_deg": round(cand["ra_deg"], 6),
        "dec_deg": round(cand["dec_deg"], 6),
        "is_exoplanet_host": True,
        "is_crossregime_subms": True,
        "is_dual_regime": True,
        "n_exoplanets": int(cand["n_exoplanets"]),
        "is_ultra_nearby": bool(cand["dist_pc"] <= 15.0),
        "min_sep_prior1100_arcsec": round(cand["min_sep_prior1100_arcsec"], 2),
        "cadence_id": cad_id,
        "session_id": sess_id,
        "center_freq_mhz": fc,
        "scan0_hdf5_header": {
            "shape": h0["shape"],
            "chunks": h0["chunks"],
            "fch1_mhz": h0["fch1_mhz"],
            "foff_mhz": h0["foff_mhz"],
            "tsamp_s": h0["tsamp_s"],
        },
        **slabs,
        "scans": scans_out,
        "hdr_bytes_read": sum(h["hdr_bytes_read"] for h in headers),
    }
    return True, cad_out


def main() -> int:
    t0 = time.time()
    INP64.mkdir(parents=True, exist_ok=True)

    # 1. Load prior 1,100 Fine-Channel stars
    prior_names: set[str] = set()
    prior_coords: list[tuple[float, float, str]] = []
    with N63_FINE_CSV.open("r", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            prior_names.add(norm_name(r["star"]))
            prior_coords.append((float(r["ra_deg"]), float(r["dec_deg"]), r["star"]))
    assert len(prior_coords) == 1100, f"Expected 1,100 prior fine stars, got {len(prior_coords)}"

    # 2. Load SUBMS_ONLY North exoplanet hosts from N63 unified catalog
    subms_only_exo: dict[str, dict] = {}
    with N63_UNIFIED_CSV.open("r", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            if (
                r["coverage_class"] == "SUBMS_ONLY"
                and r["hemisphere"] == "North"
                and is_true(r["is_exoplanet_host"])
            ):
                k = norm_name(r["canonical_star"])
                subms_only_exo[k] = r

    # 3. Harvest clean C/X/S candidates from N48/N51/N56/N57
    candidates_by_band: dict[str, list[dict]] = {"GBT_C": [], "GBT_X": [], "GBT_S": []}
    seen_cand_names: set[str] = set()
    excluded_counts = Counter()

    for camp_tag, mpath in SOURCE_SUBMS_MANIFESTS:
        d = json.loads(mpath.read_text(encoding="utf-8"))
        for cad in d.get("cadences", []):
            raw_star = cad.get("star") or ""
            nm = norm_name(raw_star)
            if nm in seen_cand_names or nm in prior_names:
                continue
            if nm not in subms_only_exo:
                continue
            bf = cad.get("band_family") or ""
            if bf == "GBT_L":
                excluded_counts["gbt_l_pcs"] += 1
                continue
            if bf not in candidates_by_band:
                excluded_counts[f"other_band_{bf}"] += 1
                continue
            scans = cad.get("scans") or []
            if len(scans) != 6 or not all("0001.h5" in str(sc.get("url", "")) for sc in scans):
                excluded_counts["bad_scans"] += 1
                continue
            fc = parse_float(
                cad.get("center_freq_mhz")
                or cad.get("f_center_mhz")
                or scans[0].get("center_freq_mhz"),
                0.0,
            )
            if bf == "GBT_S" and fc < 2010.0:
                excluded_counts["gbt_s_pcs_edge"] += 1
                continue
            ur = subms_only_exo[nm]
            ra, dec = float(ur["ra_deg"]), float(ur["dec_deg"])
            min_sep = min(ang_sep_arcsec(ra, dec, pr, pd) for pr, pd, _ in prior_coords)
            if min_sep < BEAM_EXCLUSION_ARCSEC:
                excluded_counts["prior_beam_sep_lt300"] += 1
                continue
            dist_pc = parse_float(ur["dist_pc"], 9999.0)
            n_pl = int(round(parse_float(ur["n_exoplanets"], 1.0)))
            seen_cand_names.add(nm)
            candidates_by_band[bf].append({
                "star": raw_star,
                "norm": nm,
                "bl_query_target": cad.get("bl_query_target") or raw_star,
                "common_name": ur.get("common_name") or cad.get("common_name") or raw_star,
                "source_campaign": camp_tag,
                "band_family": bf,
                "ra_deg": ra,
                "dec_deg": dec,
                "dist_pc": dist_pc,
                "n_exoplanets": max(1, n_pl),
                "min_sep_prior1100_arcsec": min_sep,
                "center_freq_hint_mhz": fc,
                "session_id": cad.get("session_id") or "",
                "scans_raw": scans,
            })

    for bf in candidates_by_band:
        candidates_by_band[bf].sort(key=lambda x: (x["dist_pc"], -x["n_exoplanets"], x["star"]))
        print(f"[Stage 0] Clean pool {bf}: {len(candidates_by_band[bf])} candidates", flush=True)

    # 4. Pairwise selection + live verification (target quotas 30 C / 40 X / 30 S, fallback from remaining)
    selected: list[dict] = []
    selected_coords: list[tuple[float, float]] = []
    selected_urls: set[str] = set()
    skipped_log: list[dict] = []
    band_counts = Counter()

    def try_batch(batch: list[dict], needed: int) -> int:
        added = 0
        if needed <= 0 or not batch:
            return 0
        with ThreadPoolExecutor(max_workers=10) as ex:
            futs = [(c, ex.submit(verify_cadence_live, c)) for c in batch]
            for c, fut in futs:
                ok, res = fut.result()
                if not ok:
                    skipped_log.append({"star": c["star"], "band": c["band_family"], "reason": str(res)})
                    continue
                if added >= needed or len(selected) >= TARGET_TOTAL:
                    continue
                cad_out = res
                assert isinstance(cad_out, dict)
                ra, dec = cad_out["ra_deg"], cad_out["dec_deg"]
                if any(ang_sep_arcsec(ra, dec, sr, sd) < BEAM_EXCLUSION_ARCSEC for sr, sd in selected_coords):
                    skipped_log.append({"star": c["star"], "band": c["band_family"], "reason": "pairwise_sep_lt300"})
                    continue
                urls = {sc["url"] for sc in cad_out["scans"]}
                if urls & selected_urls:
                    skipped_log.append({"star": c["star"], "band": c["band_family"], "reason": "duplicate_url"})
                    continue
                selected.append(cad_out)
                selected_coords.append((ra, dec))
                selected_urls.update(urls)
                band_counts[cad_out["band_family"]] += 1
                added += 1
        return added

    remaining_pool: list[dict] = []
    for bf, quota in BAND_QUOTAS.items():
        pool = candidates_by_band[bf]
        cursor = 0
        while band_counts[bf] < quota and cursor < len(pool):
            need = quota - band_counts[bf]
            chunk = pool[cursor : cursor + max(need + 4, 8)]
            cursor += len(chunk)
            got = try_batch(chunk, need)
            print(f"[Stage 0] {bf}: +{got} -> {band_counts[bf]}/{quota} (cursor={cursor}/{len(pool)}, skips={len(skipped_log)})", flush=True)
        remaining_pool.extend(pool[cursor:])

    if len(selected) < TARGET_TOTAL:
        remaining_pool.sort(key=lambda x: (x["dist_pc"], -x["n_exoplanets"], x["star"]))
        cursor = 0
        while len(selected) < TARGET_TOTAL and cursor < len(remaining_pool):
            need = TARGET_TOTAL - len(selected)
            chunk = remaining_pool[cursor : cursor + max(need + 6, 10)]
            cursor += len(chunk)
            got = try_batch(chunk, need)
            print(f"[Stage 0] FALLBACK: +{got} -> {len(selected)}/{TARGET_TOTAL}", flush=True)

    assert len(selected) == TARGET_TOTAL, f"Only verified {len(selected)}/{TARGET_TOTAL} stars!"
    assert len(selected_urls) == TARGET_TOTAL * 6, f"Expected 600 unique URLs, got {len(selected_urls)}"

    # Final pairwise & prior separation stats
    min_prior = min(c["min_sep_prior1100_arcsec"] for c in selected)
    min_int = min(
        ang_sep_arcsec(selected[i]["ra_deg"], selected[i]["dec_deg"], selected[j]["ra_deg"], selected[j]["dec_deg"])
        for i in range(len(selected))
        for j in range(i + 1, len(selected))
    )
    assert min_prior >= BEAM_EXCLUSION_ARCSEC
    assert min_int >= BEAM_EXCLUSION_ARCSEC

    remote_bytes_raw = sum(sc["remote_bytes"] for c in selected for sc in c["scans"])
    hdr_bytes_total = sum(int(c.pop("hdr_bytes_read", 0)) for c in selected)
    src_camp_counts = Counter(c["source_subms_campaign"] for c in selected)
    n_exo_planets_total = sum(int(c["n_exoplanets"]) for c in selected)

    manifest = {
        "schema": "SETI_N64_FINE_DUAL_EXO_MANIFEST_V1",
        "campaign": "SPOR_N64_1200FINE_899DUAL_449EXO_GBT_CXS_RADIO",
        "acquired_utc": datetime.now(timezone.utc).isoformat(),
        "elapsed_s": round(time.time() - t0, 2),
        "radio_only": True,
        "ram_only_streaming": True,
        "zero_forced_negatives": True,
        "stars_count": len(selected),
        "scans_count": len(selected) * 6,
        "unique_urls_count": len(selected_urls),
        "blocks_total": len(selected) * 128,
        "band_counts": dict(band_counts),
        "source_subms_campaign_counts": dict(src_camp_counts),
        "exoplanet_hosts_count": sum(1 for c in selected if c["is_exoplanet_host"]),
        "total_exoplanets_in_n64": n_exo_planets_total,
        "dual_regime_count": sum(1 for c in selected if c["is_dual_regime"]),
        "crossregime_subms_count": sum(1 for c in selected if c["is_crossregime_subms"]),
        "gbt_c_count": band_counts["GBT_C"],
        "gbt_x_count": band_counts["GBT_X"],
        "gbt_s_count": band_counts["GBT_S"],
        "min_beam_separation_arcsec": round(min_int, 2),
        "min_sep_from_prior_1100_arcsec": round(min_prior, 2),
        "prior_fine_stars_excluded": 1100,
        "remote_bytes_raw": remote_bytes_raw,
        "remote_tib_raw": round(remote_bytes_raw / (1024 ** 4), 4),
        "cadences": selected,
    }
    OUT_MANIFEST.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    stage0_log = {
        "campaign": manifest["campaign"],
        "acquired_utc": manifest["acquired_utc"],
        "elapsed_s": manifest["elapsed_s"],
        "stars_count": manifest["stars_count"],
        "scans_count": manifest["scans_count"],
        "unique_urls_count": manifest["unique_urls_count"],
        "blocks_total": manifest["blocks_total"],
        "band_counts": manifest["band_counts"],
        "source_subms_campaign_counts": manifest["source_subms_campaign_counts"],
        "exoplanet_hosts_count": manifest["exoplanet_hosts_count"],
        "total_exoplanets_in_n64": manifest["total_exoplanets_in_n64"],
        "dual_regime_count": manifest["dual_regime_count"],
        "min_beam_separation_arcsec": manifest["min_beam_separation_arcsec"],
        "min_sep_from_prior_1100_arcsec": manifest["min_sep_from_prior_1100_arcsec"],
        "remote_tib_raw": manifest["remote_tib_raw"],
        "hdr_bytes_read_mb": round(hdr_bytes_total / (1024 ** 2), 2),
        "excluded_pre_verify": dict(excluded_counts),
        "skipped_count": len(skipped_log),
        "skipped": skipped_log,
        "errors": 0,
    }
    OUT_LOG.write_text(json.dumps(stage0_log, indent=2) + "\n", encoding="utf-8")
    print(
        f"[Stage 0 DONE] 100/100 stars | bands={dict(band_counts)} | exo={manifest['exoplanet_hosts_count']} "
        f"({n_exo_planets_total} planets) | dual={manifest['dual_regime_count']} | "
        f"min_sep_prior={min_prior:.1f}\" | min_sep_int={min_int:.1f}\" | skipped={len(skipped_log)} | "
        f"elapsed={stage0_log['elapsed_s']}s",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
