#!/usr/bin/env python3
"""Stage 0 for Spor N29: Build & lock 25 sub-ms-untouched GBT 100m (349.525 us) ABACAD cadences.

Selects 25 beam-independent (>= 300" from all 75 N23+N27 sub-ms stars and each other),
sub-ms-untouched GBT 100m L/S-band (.0001.h5) targets prioritized by:
  1. ETZ_5KYR (Earth Transit Zone within +/- 5 kyr)
  2. EXOPLANET_HOST (pre-DR4 confirmed exoplanet hosts)
  3. HIGH_RUWE_OR_NSS (Gaia DR3 RUWE >= 1.4 or NSS binary/orbit)
  4. NEARBY_GBT_FGKM (remaining untouched GBT targets sorted by distance)

Unites with Spor N23 (50 stars) + Spor N27 (25 stars) into the
100-Star All-Sky Sub-Millisecond Radio-SETI Census (600 scans, 20.13B raw pixels).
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
WS = ROOT / "analysis_workspace/work_n29_20261201_100star_sub2pct_subms_pulse"
INP = ROOT / "inputs_n29_20261201"
N23_MANIFEST = ROOT / "inputs_n23_20261130/n23_subms_manifest.json"
N27_MANIFEST = ROOT / "inputs_n27_20261130/n27_parkes_subms_manifest.json"
N24_PREINDEX = ROOT / "analysis_workspace/work_n24_20261130_gaia_dr4_bl_radio_readiness/results/N24_PREINDEXED_PRIORITY_RADIO.csv"
N24_MASTER = ROOT / "analysis_workspace/work_n24_20261130_gaia_dr4_bl_radio_readiness/results/N24_BL_MASTER_GAIA_CATALOG.csv"
PYDEPS_N10 = ROOT / "analysis_workspace/work_n10_20261127_bl_radio_blindspot_abacad/pydeps"
if str(PYDEPS_N10) not in sys.path:
    sys.path.insert(0, str(PYDEPS_N10))

import hdf5plugin  # noqa: E402,F401
import h5py  # noqa: E402

TARGET_TOTAL_STARS = 25
BEAM_EXCLUSION_ARCSEC = 300.0
SLICE_T = 32768
SLICE_C0 = 512
SLICE_C1 = 1536


def norm_name(s: str) -> str:
    return re.sub(r"[^A-Z0-9.+]", "", str(s or "").upper())


def parse_bool(val: object) -> bool:
    return str(val or "").strip().lower() in ("true", "1", "yes")


def parse_float(val: object, default: float = 0.0) -> float:
    try:
        s = str(val or "").strip()
        return float(s) if s else default
    except Exception:
        return default


def parse_int(val: object, default: int = 0) -> int:
    try:
        s = str(val or "").strip()
        return int(float(s)) if s else default
    except Exception:
        return default


def infer_sp_class(sp_type: str, bp_rp: float) -> tuple[str, str]:
    st = str(sp_type or "").strip()
    if st:
        c = st[0].upper()
        if c in ("O", "B", "A", "F", "G", "K", "M", "L", "T", "D"):
            return st, c
    # Approximate Gaia DR3 BP-RP -> spectral class if sp_type missing
    if bp_rp > 0.0:
        if bp_rp < 0.35:
            return "A/F (Gaia)", "F"
        if bp_rp < 0.72:
            return "F/G (Gaia)", "F"
        if bp_rp < 1.05:
            return "G (Gaia)", "G"
        if bp_rp < 1.85:
            return "K (Gaia)", "K"
        return "M (Gaia)", "M"
    return "FGKM", "G"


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
        self.conn.request("HEAD", self.path, headers={"User-Agent": "SETIsearch-N29-Stage0/1.0"})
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
                    headers={"Range": f"bytes={lo}-{hi}", "User-Agent": "SETIsearch-N29-Stage0/1.0"},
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


def fetch_json(url: str, timeout: int = 20):
    for att in range(1, 4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "SETIsearch-N29-Stage0/1.0"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception:
            if att == 3:
                raise
            time.sleep(0.6 * att)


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
            conn.request("HEAD", p.path, headers={"User-Agent": "SETIsearch-N29-Stage0/1.0"})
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


def validate_6scan_block(scans_raw: list[dict], sn: str, cand: dict, cid: str) -> dict | None:
    scans_raw = sorted(scans_raw, key=lambda x: float(x["mjd"]))
    if len(scans_raw) != 6:
        return None
    tgts = [norm_name(str(x.get("target", ""))) for x in scans_raw]
    if not (tgts[0] == sn and tgts[2] == sn and tgts[4] == sn):
        return None
    if any(tgts[i] == sn for i in (1, 3, 5)):
        return None
    # Guard against long multi-day stitched cadence gaps (> 0.08 days ~ 1.9 hr for a 30 min ABACAD)
    mjds = [float(x["mjd"]) for x in scans_raw]
    if (mjds[-1] - mjds[0]) > 0.08 or len(set(round(m, 8) for m in mjds)) != 6:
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

    rf = KeepAliveRangeFile(urls[0], timeout=30)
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
    band = "L-band" if f_lo < 1800.0 else "S-band"
    return {
        "star": cand["star"],
        "common_name": cand["common_name"],
        "dr3_source_id": str(cand["dr3_source_id"]),
        "sp_type": cand["sp_type"],
        "sp_class": cand["sp_class"],
        "telescope": "GBT",
        "band": band,
        "hemisphere": "South" if dec_val < 0.0 else "North",
        "sefd_jy": 10.0,
        "cadence_id": cid,
        "dist_pc": round(float(cand["dist_pc"]), 4),
        "ruwe": round(float(cand["ruwe"]), 4),
        "dr3_nss_any": bool(cand["dr3_nss_any"]),
        "n_exoplanets": int(cand["n_exoplanets"]),
        "etz_any_5kyr": bool(cand["etz_any_5kyr"]),
        "etz_now": bool(cand["etz_now"]),
        "priority_tier": cand["priority_tier"],
        "covered_fine_channel_prior": bool(cand["covered_fine_channel_prior"]),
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


def validate_gbt_candidate(cand: dict) -> dict | None:
    sn = norm_name(cand["bl_query_target"])
    pre_cid = str(cand.get("subms_cadence_id") or "").strip()
    try:
        # 1. Try pre-indexed cadence ID first if present
        if pre_cid:
            cd = fetch_json(f"https://seti.berkeley.edu/opendata/api/get-cadence/{pre_cid}", timeout=18)
            for f_lo_b, f_hi_b in ((1300.0, 1700.0), (1100.0, 3100.0)):
                scans_raw = [
                    x for x in cd.get("data", [])
                    if str(x.get("url", "")).endswith(".0001.h5")
                    and f_lo_b <= float(x.get("center_freq") or 0) <= f_hi_b
                ]
                res = validate_6scan_block(scans_raw, sn, cand, pre_cid)
                if res is not None:
                    return res

        # 2. Query files by target with cadence=True
        q_tgt = urllib.parse.quote(cand["bl_query_target"])
        qd = fetch_json(f"https://seti.berkeley.edu/opendata/api/query-files?target={q_tgt}&cadence=True", timeout=22)
        rows = qd.get("data", [])
        if not rows:
            return None
        # Collect unique cadence_ids present in GBT .0001.h5 rows (prefer L-band first, then S-band)
        cid_groups: dict[str, list[dict]] = {}
        for x in rows:
            url = str(x.get("url", ""))
            cf = parse_float(x.get("center_freq"), 0.0)
            tel = str(x.get("telescope", "")).upper()
            if not url.endswith(".0001.h5") or "GBT" not in tel or not (1100.0 <= cf <= 3100.0):
                continue
            cid = str(x.get("cadence_id") or "").strip()
            if cid:
                cid_groups.setdefault(cid, []).append(x)

        # Sort groups: L-band first, then newest/cleanest 6-file groups
        def _grp_key(item: tuple[str, list[dict]]) -> tuple[int, int, str]:
            cid, lst = item
            cfs = [parse_float(r.get("center_freq"), 0.0) for r in lst]
            is_l = 0 if any(1300.0 <= c <= 1700.0 for c in cfs) else 1
            return (is_l, 0 if len(lst) == 6 else 1, cid)

        for cid, grp in sorted(cid_groups.items(), key=_grp_key):
            # If cadence_id has >6 rows across bands, try band slices
            for f_lo_b, f_hi_b in ((1300.0, 1700.0), (2000.0, 2600.0), (1100.0, 3100.0)):
                sub = [x for x in grp if f_lo_b <= parse_float(x.get("center_freq"), 0.0) <= f_hi_b]
                if len(sub) == 6:
                    res = validate_6scan_block(sub, sn, cand, cid)
                    if res is not None:
                        return res
            # Otherwise fetch full cadence via get-cadence to get matching OFF scans
            try:
                cd = fetch_json(f"https://seti.berkeley.edu/opendata/api/get-cadence/{cid}", timeout=18)
                for f_lo_b, f_hi_b in ((1300.0, 1700.0), (2000.0, 2600.0), (1100.0, 3100.0)):
                    sub = [
                        x for x in cd.get("data", [])
                        if str(x.get("url", "")).endswith(".0001.h5")
                        and f_lo_b <= parse_float(x.get("center_freq"), 0.0) <= f_hi_b
                    ]
                    if len(sub) == 6:
                        res = validate_6scan_block(sub, sn, cand, cid)
                        if res is not None:
                            return res
            except Exception:
                continue
        return None
    except Exception:
        return None


def main() -> int:
    t0 = time.time()
    INP.mkdir(parents=True, exist_ok=True)
    WS.mkdir(parents=True, exist_ok=True)

    # 1. Load all 75 prior sub-ms stars (N23=50, N27=25) for strict exclusion
    prior_names: set[str] = set()
    prior_coords: list[tuple[str, float, float]] = []
    for path in (N23_MANIFEST, N27_MANIFEST):
        d = json.loads(path.read_text(encoding="utf-8"))
        for c in d["cadences"]:
            prior_names.add(norm_name(c["star"]))
            prior_names.add(norm_name(c.get("common_name", "")))
            for s in c["scans"]:
                if s.get("on_off") == "ON":
                    prior_names.add(norm_name(s.get("api_target", "")))
            prior_coords.append((c["star"], float(c["ra_deg"]), float(c["dec_deg"])))
    print(f"[N29 Stage 0] Loaded {len(prior_coords)} prior sub-ms stars ({len(prior_names)} aliases) for strict exclusion.", flush=True)

    # 2. Load master Gaia catalog + pre-indexed BL radio inventory
    master_by_star: dict[str, dict] = {}
    with open(N24_MASTER, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            master_by_star[norm_name(r["star"])] = r

    pre_by_star: dict[str, dict] = {}
    with open(N24_PREINDEX, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            pre_by_star[norm_name(r["star"])] = r

    # Build unified GBT candidate list
    seen_pool: set[str] = set()
    candidates: list[dict] = []

    def _add_candidate(star: str, master_row: dict | None, pre_row: dict | None, source_tag: str) -> None:
        sn = norm_name(star)
        if not sn or sn in seen_pool or sn in prior_names:
            return
        src = master_row or pre_row
        if src is None:
            return
        ra = parse_float(src.get("ra_deg"), float("nan"))
        dec = parse_float(src.get("dec_deg"), float("nan"))
        if math.isnan(ra) or math.isnan(dec):
            return
        min_p_sep = min(ang_sep_arcsec(ra, dec, pra, pdec) for _, pra, pdec in prior_coords)
        if min_p_sep < BEAM_EXCLUSION_ARCSEC:
            return
        common = str((master_row or {}).get("common_name") or (pre_row or {}).get("common_name") or star).strip()
        if norm_name(common) in prior_names:
            return
        bp_rp = parse_float((master_row or {}).get("bp_rp"), 0.0)
        sp_raw = str((master_row or {}).get("sp_type") or "").strip()
        sp_type, sp_class = infer_sp_class(sp_raw, bp_rp)
        etz_5k = parse_bool((master_row or pre_row).get("etz_any_5kyr"))
        etz_now = parse_bool((master_row or pre_row).get("etz_now"))
        n_exo = parse_int((master_row or pre_row).get("pre_dr4_n_exoplanets"), 0)
        ruwe = parse_float((master_row or pre_row).get("ruwe"), 1.0)
        nss = parse_bool((master_row or pre_row).get("dr3_nss_any"))
        dist_pc = parse_float((master_row or pre_row).get("dist_pc"), 9999.0)
        if dist_pc <= 0.0:
            dist_pc = 9999.0

        if etz_5k:
            tier = "TIER1_ETZ_5KYR"
            tier_rank = 1
        elif n_exo > 0:
            tier = "TIER2_EXOPLANET_HOST"
            tier_rank = 2
        elif ruwe >= 1.4 or nss:
            tier = "TIER3_HIGH_RUWE_NSS"
            tier_rank = 3
        else:
            tier = "TIER4_NEARBY_GBT_FGKM"
            tier_rank = 4

        has_pre_subms = 0 if (pre_row and parse_bool(pre_row.get("has_subms_h5"))) else 1
        seen_pool.add(sn)
        candidates.append({
            "star": str(src.get("star") or star).strip(),
            "bl_query_target": str(src.get("bl_query_target") or star).strip(),
            "common_name": common,
            "dr3_source_id": str(src.get("dr3_source_id") or ""),
            "sp_type": sp_type,
            "sp_class": sp_class,
            "dist_pc": dist_pc,
            "ruwe": ruwe,
            "dr3_nss_any": nss,
            "n_exoplanets": n_exo,
            "etz_any_5kyr": etz_5k,
            "etz_now": etz_now,
            "priority_tier": tier,
            "tier_rank": tier_rank,
            "has_pre_subms": has_pre_subms,
            "subms_cadence_id": str((pre_row or {}).get("subms_cadence_id") or "").strip(),
            "covered_fine_channel_prior": parse_bool((master_row or {}).get("covered_any_prior_radio")),
            "ra_deg": ra,
            "dec_deg": dec,
            "source_tag": source_tag,
        })

    # Add pre-indexed sub-ms GBT rows first, then remaining pre-indexed GBT rows, then master GBT catalog
    for sn, pre in pre_by_star.items():
        if "GBT" in str(pre.get("telescopes", "")).upper() and parse_bool(pre.get("has_subms_h5")):
            _add_candidate(pre["star"], master_by_star.get(sn), pre, "PREINDEX_SUBMS")
    for sn, pre in pre_by_star.items():
        if "GBT" in str(pre.get("telescopes", "")).upper():
            _add_candidate(pre["star"], master_by_star.get(sn), pre, "PREINDEX_OTHER")
    for sn, m in master_by_star.items():
        if parse_bool(m.get("has_gbt_name")) and not parse_bool(m.get("covered_n23_subms")):
            _add_candidate(m["star"], m, pre_by_star.get(sn), "MASTER_GBT")

    # Sort strictly by (tier_rank, has_pre_subms, dist_pc, star)
    candidates.sort(key=lambda c: (c["tier_rank"], c["has_pre_subms"], c["dist_pc"], c["star"]))
    print(
        f"[N29 Stage 0] Ranked {len(candidates)} untouched GBT candidates: "
        f"T1_ETZ={sum(1 for c in candidates if c['tier_rank']==1)}, "
        f"T2_Exo={sum(1 for c in candidates if c['tier_rank']==2)}, "
        f"T3_RUWE_NSS={sum(1 for c in candidates if c['tier_rank']==3)}, "
        f"T4_Nearby={sum(1 for c in candidates if c['tier_rank']==4)}.",
        flush=True,
    )

    accepted: list[dict] = []
    accepted_names: set[str] = set(prior_names)
    accepted_coords: list[tuple[str, float, float]] = list(prior_coords)
    n29_coords: list[tuple[str, float, float]] = []
    rejected_log: list[dict] = []

    cursor = 0
    batch_sz = 12
    while len(accepted) < TARGET_TOTAL_STARS and cursor < len(candidates):
        batch = candidates[cursor : cursor + batch_sz]
        cursor += len(batch)
        with ThreadPoolExecutor(max_workers=4) as ex:
            results = list(ex.map(validate_gbt_candidate, batch))
        for cand, res in zip(batch, results):
            if len(accepted) >= TARGET_TOTAL_STARS:
                break
            if res is None:
                rejected_log.append({"star": cand["star"], "tier": cand["priority_tier"], "reason": "NO_VALID_GBT_0001_H5_6SCAN"})
                continue
            sn = norm_name(res["star"])
            cn = norm_name(res["common_name"])
            if sn in accepted_names or cn in accepted_names:
                rejected_log.append({"star": res["star"], "tier": cand["priority_tier"], "reason": "DUPLICATE_NAME"})
                continue
            min_sep = min(ang_sep_arcsec(res["ra_deg"], res["dec_deg"], pra, pdec) for _, pra, pdec in accepted_coords)
            if min_sep < BEAM_EXCLUSION_ARCSEC:
                rejected_log.append({"star": res["star"], "tier": cand["priority_tier"], "reason": f"WITHIN_BEAM_{min_sep:.1f}_ARCSEC"})
                continue
            accepted.append(res)
            accepted_names.add(sn)
            accepted_names.add(cn)
            accepted_coords.append((res["star"], res["ra_deg"], res["dec_deg"]))
            n29_coords.append((res["star"], res["ra_deg"], res["dec_deg"]))
            print(
                f"  [{len(accepted):02d}/25] {res['star']} ({res['band']}, {res['priority_tier']}, "
                f"dist={res['dist_pc']:.2f} pc, exo={res['n_exoplanets']}, ruwe={res['ruwe']:.2f}, "
                f"etz={res['etz_any_5kyr']}, {res['slab_f_lo_mhz']:.1f}-{res['slab_f_hi_mhz']:.1f} MHz)",
                flush=True,
            )

    if len(accepted) != TARGET_TOTAL_STARS:
        raise RuntimeError(f"Only validated {len(accepted)}/{TARGET_TOTAL_STARS} GBT sub-ms cadences!")

    min_pair_n29 = 1e9
    for i in range(len(accepted)):
        for j in range(i + 1, len(accepted)):
            s = ang_sep_arcsec(accepted[i]["ra_deg"], accepted[i]["dec_deg"], accepted[j]["ra_deg"], accepted[j]["dec_deg"])
            if s < min_pair_n29:
                min_pair_n29 = s
    min_sep_prior = min(
        ang_sep_arcsec(a["ra_deg"], a["dec_deg"], pra, pdec)
        for a in accepted
        for _, pra, pdec in prior_coords
    )
    if min_pair_n29 < BEAM_EXCLUSION_ARCSEC or min_sep_prior < BEAM_EXCLUSION_ARCSEC:
        raise RuntimeError(f"Beam independence violated! min_n29={min_pair_n29:.2f}\", min_prior={min_sep_prior:.2f}\"")

    total_remote_bytes = sum(s["remote_bytes"] for a in accepted for s in a["scans"])
    n_etz = sum(1 for a in accepted if a["etz_any_5kyr"])
    n_hosts = sum(1 for a in accepted if a["n_exoplanets"] > 0)
    n_planets = sum(int(a["n_exoplanets"]) for a in accepted)
    n_ruwe = sum(1 for a in accepted if a["ruwe"] >= 1.4)
    n_lband = sum(1 for a in accepted if a["band"] == "L-band")
    n_sband = sum(1 for a in accepted if a["band"] == "S-band")

    manifest = {
        "campaign": "SPOR_N29_100STAR_SUB2PCT_ALLSKY_SUBMS_INFO_PULSE_SETI",
        "acquired_utc": datetime.now(timezone.utc).isoformat(),
        "stars_count": len(accepted),
        "gbt_stars_count": len(accepted),
        "l_band_stars_count": n_lband,
        "s_band_stars_count": n_sband,
        "remote_scans_count": len(accepted) * 6,
        "remote_gib": round(total_remote_bytes / (1 << 30), 4),
        "etz_5kyr_count": n_etz,
        "exoplanet_hosts_count": n_hosts,
        "confirmed_exoplanets_total": n_planets,
        "high_ruwe_ge_1p4_count": n_ruwe,
        "min_beam_separation_arcsec": round(min_pair_n29, 2),
        "min_sep_from_n23_n27_arcsec": round(min_sep_prior, 2),
        "prior_subms_stars_excluded": len(prior_coords),
        "slice_spec": {
            "t_samples": SLICE_T,
            "c0": SLICE_C0,
            "c1": SLICE_C1,
            "raw_pixels_per_scan": SLICE_T * (SLICE_C1 - SLICE_C0),
        },
        "cadences": accepted,
    }
    (INP / "n29_gbt_subms_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    (INP / "stage0_subms_log.json").write_text(
        json.dumps(
            {
                "elapsed_s": round(time.time() - t0, 2),
                "accepted_count": len(accepted),
                "l_band_stars_count": n_lband,
                "s_band_stars_count": n_sband,
                "etz_5kyr_count": n_etz,
                "exoplanet_hosts_count": n_hosts,
                "confirmed_exoplanets_total": n_planets,
                "high_ruwe_ge_1p4_count": n_ruwe,
                "min_beam_separation_arcsec": manifest["min_beam_separation_arcsec"],
                "min_sep_from_n23_n27_arcsec": manifest["min_sep_from_n23_n27_arcsec"],
                "rejected_count": len(rejected_log),
                "rejected": rejected_log,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print(
        f"[N29 Stage 0] DONE in {time.time()-t0:.1f}s: {len(accepted)} GBT stars ({n_lband} L + {n_sband} S), "
        f"{len(accepted)*6} scans ({manifest['remote_gib']:.2f} GiB), "
        f"ETZ={n_etz}, ExoHosts={n_hosts} ({n_planets} pl), RUWE>=1.4={n_ruwe}, "
        f"min_sep_n29={manifest['min_beam_separation_arcsec']:.1f}\", "
        f"min_sep_prior={manifest['min_sep_from_n23_n27_arcsec']:.1f}\".",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
