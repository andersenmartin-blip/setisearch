#!/usr/bin/env python3
"""Stage 0 for Spor N30:
Build & lock 50 untouched (not in N10-N28 fine-channel), beam-independent (>= 300")
GBT 100m S-Band (2.794 Hz fine-resolution .0000.h5) ABACAD cadences with strict
Earth Transit Zone (ETZ +/- 5 kyr) first-priority coverage, followed by untouched
confirmed exoplanet hosts, pre-DR4 High-RUWE >= 1.4 / NSS targets, and nearest
solar-neighborhood FGKM stars, covering BOTH quiet S-band Schelling windows:
  - Slab A (DSN_2295): chunk-aligned ~2295.0 MHz ITU Deep Space Network window
  - Slab B (RAS_2695): chunk-aligned ~2695.0 MHz ITU Protected Radio Astronomy window
Uniting with N22 (100 L) + N25 (30 GBT S) + N26 (25 Parkes S) + N28 (50 GBT S)
-> 255-Star Sub-0.8% All-Sky Census & Complete GBT S-Band ETZ Survey.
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
WS30 = ROOT / "analysis_workspace/work_n30_20261201_255star_etz_sband_info_radio"
INP30 = ROOT / "inputs_n30_20261201"
N24_LOOKUP = ROOT / "inputs_n24_20261130/n24_bl_master_lookup.json"
N24_CATALOG = ROOT / "analysis_workspace/work_n24_20261130_gaia_dr4_bl_radio_readiness/results/N24_BL_MASTER_GAIA_CATALOG.csv"
N24_PREINDEX = ROOT / "analysis_workspace/work_n24_20261130_gaia_dr4_bl_radio_readiness/results/N24_PREINDEXED_PRIORITY_RADIO.csv"
FINE_CATS_205 = [
    ROOT / "analysis_workspace/work_n22_20261129_100star_waterhole_info_radio/results/N22_UNIFIED_100STAR_CATALOG.csv",
    ROOT / "analysis_workspace/work_n25_20261130_sband_dsn_ras_etz_info_radio/results/N25_30STAR_SBAND_CATALOG.csv",
    ROOT / "analysis_workspace/work_n26_20261130_parkes_southern_sband_info_radio/results/N26_25STAR_PARKES_CATALOG.csv",
    ROOT / "analysis_workspace/work_n28_20261130_205star_sub1pct_sband_info_radio/results/N28_50STAR_SBAND_CATALOG.csv",
]
PYDEPS_N10 = ROOT / "analysis_workspace/work_n10_20261127_bl_radio_blindspot_abacad/pydeps"
if str(PYDEPS_N10) not in sys.path:
    sys.path.insert(0, str(PYDEPS_N10))

import hdf5plugin  # noqa: E402,F401
import h5py  # noqa: E402

TARGET_STARS = 50
BEAM_EXCLUSION_ARCSEC = 300.0
CHUNK_SIZE = 1048576
TARGET_DSN_MHZ = 2295.0
TARGET_RAS_MHZ = 2695.0


def norm_name(s: str) -> str:
    return re.sub(r"[^A-Z0-9.+]", "", str(s or "").upper())


def is_true(val) -> bool:
    return str(val).strip().lower() in ("true", "1", "yes")


def ang_sep_arcsec(ra1: float, dec1: float, ra2: float, dec2: float) -> float:
    r1, d1, r2, d2 = map(math.radians, (ra1, dec1, ra2, dec2))
    ca = math.sin(d1) * math.sin(d2) + math.cos(d1) * math.cos(d2) * math.cos(r1 - r2)
    return math.degrees(math.acos(max(-1.0, min(1.0, ca)))) * 3600.0


class KeepAliveRangeFile(io.RawIOBase):
    """Persistent HTTPS Keep-Alive reader for zero-disk HDF5 header validation."""

    def __init__(self, url: str, timeout: int = 25) -> None:
        p = urllib.parse.urlparse(url)
        self.scheme = p.scheme or "https"
        self.host = p.netloc
        self.path = p.path + ("?" + p.query if p.query else "")
        self.timeout = timeout
        self.conn = self._make_conn()
        self.conn.request("HEAD", self.path, headers={"User-Agent": "SETIsearch-N30-Stage0/1.0"})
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
                self.conn.request(
                    "GET",
                    self.path,
                    headers={"Range": f"bytes={lo}-{hi}", "User-Agent": "SETIsearch-N30-Stage0/1.0"},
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
                time.sleep(1.2 * att)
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
                if len(self._cache) > 48:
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


def fetch_json(url: str, timeout: int = 25) -> dict:
    for att in range(1, 4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "SETIsearch-N30-Stage0/1.0"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read().decode("utf-8", "replace"))
        except Exception:
            if att == 3:
                return {"data": []}
            time.sleep(1.2 * att)
    return {"data": []}


def head_check(url: str) -> tuple[bool, int]:
    p = urllib.parse.urlparse(url)
    for att in range(1, 4):
        conn = None
        try:
            conn = http.client.HTTPSConnection(p.netloc, timeout=20) if p.scheme == "https" else http.client.HTTPConnection(p.netloc, timeout=20)
            conn.request("HEAD", p.path, headers={"User-Agent": "SETIsearch-N30-Stage0/1.0"})
            r = conn.getresponse()
            r.read()
            ok = (r.status == 200) and ("bytes" in str(r.getheader("Accept-Ranges") or "").lower())
            clen = int(r.getheader("Content-Length") or 0)
            return ok and clen >= 1_000_000_000, clen
        except Exception:
            time.sleep(att)
        finally:
            if conn is not None:
                try:
                    conn.close()
                except Exception:
                    pass
    return False, 0


def validate_sband_candidate(cand: dict) -> dict | None:
    star = cand["star"]
    qt = cand.get("bl_query_target") or star
    hn = norm_name(star)
    hn_qt = norm_name(qt)
    cids: list[str] = [str(c).strip() for c in cand.get("pre_cids", []) if str(c).strip()]
    for url_q in (
        f"https://seti.berkeley.edu/opendata/api/query-files?target={urllib.parse.quote(qt)}&cadence=True",
        f"https://seti.berkeley.edu/opendata/api/query-files?target={urllib.parse.quote(qt)}",
    ):
        qf = fetch_json(url_q)
        for x in qf.get("data", []):
            if str(x.get("telescope", "")).upper() != "GBT":
                continue
            u = str(x.get("url", ""))
            cf = float(x.get("center_freq") or 0)
            cu = str(x.get("cadence_url") or "")
            if u.endswith(".0000.h5") and "bldata.berkeley.edu" in u and 2000.0 <= cf <= 2600.0 and cu:
                cid = cu.rstrip("/").split("/")[-1]
                if cid not in cids:
                    cids.append(cid)
        if len(cids) >= 3:
            break

    for cid in cids[:8]:
        cd = fetch_json(f"https://seti.berkeley.edu/opendata/api/get-cadence/{cid}")
        scans_raw = [
            x for x in cd.get("data", [])
            if str(x.get("url", "")).endswith(".0000.h5")
            and "bldata.berkeley.edu" in str(x.get("url", ""))
            and 2000.0 <= float(x.get("center_freq") or 0) <= 2600.0
        ]
        scans_raw.sort(key=lambda x: float(x["mjd"]))
        if len(scans_raw) != 6:
            continue
        tgts = [norm_name(str(x.get("target", ""))) for x in scans_raw]
        valid_on = {hn, hn_qt}
        if not (tgts[0] in valid_on and tgts[2] in valid_on and tgts[4] in valid_on):
            continue
        if any(tgts[i] in valid_on for i in (1, 3, 5)):
            continue
        urls = [str(x["url"]) for x in scans_raw]
        if len(set(urls)) != 6:
            continue

        head_sizes = []
        head_ok = True
        for u in urls:
            ok_h, clen = head_check(u)
            if not ok_h:
                head_ok = False
                break
            head_sizes.append(clen)
        if not head_ok:
            continue

        rf = KeepAliveRangeFile(urls[0])
        try:
            with h5py.File(rf, "r") as hf:
                ds = hf["data"]
                at = dict(ds.attrs)
                fch1 = float(at["fch1"])
                foff = float(at["foff"])
                tsamp = float(at["tsamp"])
                shape = ds.shape
                n_t = int(shape[0])
                nchans = int(shape[-1])
            df_hz = abs(foff) * 1e6
            if not (2.5 <= df_hz <= 3.2 and 12 <= n_t <= 20 and nchans >= CHUNK_SIZE):
                continue
            f_min = min(fch1, fch1 + foff * (nchans - 1))
            f_max = max(fch1, fch1 + foff * (nchans - 1))
            if not (f_min <= TARGET_DSN_MHZ - 1.5 and TARGET_DSN_MHZ + 1.5 <= f_max):
                continue
            if not (f_min <= TARGET_RAS_MHZ - 1.5 and TARGET_RAS_MHZ + 1.5 <= f_max):
                continue

            idx_dsn = int(round((TARGET_DSN_MHZ - fch1) / foff))
            c0_dsn = (idx_dsn // CHUNK_SIZE) * CHUNK_SIZE
            c1_dsn = c0_dsn + CHUNK_SIZE

            idx_ras = int(round((TARGET_RAS_MHZ - fch1) / foff))
            c0_ras = (idx_ras // CHUNK_SIZE) * CHUNK_SIZE
            c1_ras = c0_ras + CHUNK_SIZE

            if c0_dsn < 0 or c1_dsn > nchans or c0_ras < 0 or c1_ras > nchans or c0_dsn == c0_ras:
                continue

            dsn_a, dsn_b = fch1 + foff * c0_dsn, fch1 + foff * (c1_dsn - 1)
            ras_a, ras_b = fch1 + foff * c0_ras, fch1 + foff * (c1_ras - 1)
            dsn_lo, dsn_hi = min(dsn_a, dsn_b), max(dsn_a, dsn_b)
            ras_lo, ras_hi = min(ras_a, ras_b), max(ras_a, ras_b)
            if not (dsn_lo <= TARGET_DSN_MHZ <= dsn_hi and ras_lo <= TARGET_RAS_MHZ <= ras_hi):
                continue
        except Exception:
            continue
        finally:
            rf.close()

        roles = ["A1", "B1", "A2", "C1", "A3", "D1"]
        scans_obj = []
        for idx, x in enumerate(scans_raw):
            scans_obj.append({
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
            **cand,
            "cadence_id": cid,
            "ra_deg": round(float(scans_obj[0]["ra_deg"]), 6),
            "dec_deg": round(float(scans_obj[0]["dec_deg"]), 6),
            "dsn_c0": c0_dsn,
            "dsn_c1": c1_dsn,
            "dsn_f_lo_mhz": round(dsn_lo, 6),
            "dsn_f_hi_mhz": round(dsn_hi, 6),
            "ras_c0": c0_ras,
            "ras_c1": c1_ras,
            "ras_f_lo_mhz": round(ras_lo, 6),
            "ras_f_hi_mhz": round(ras_hi, 6),
            "foff_mhz": foff,
            "tsamp_s": tsamp,
            "n_time": n_t,
            "scans": scans_obj,
        }
    return None


def main() -> int:
    t0 = time.time()
    INP30.mkdir(parents=True, exist_ok=True)
    WS30.joinpath("results").mkdir(parents=True, exist_ok=True)

    lookup = json.loads(N24_LOOKUP.read_text(encoding="utf-8"))
    prior_coords: list[tuple[str, float, float]] = [
        (c["star"], float(c["ra_deg"]), float(c["dec_deg"])) for c in lookup["prior_radio_coords"]
    ]
    prior_names: set[str] = {norm_name(c["star"]) for c in lookup["prior_radio_coords"]}

    fine_205_coords: list[tuple[str, float, float]] = []
    fine_205_names: set[str] = set()
    for cp in FINE_CATS_205:
        with cp.open(encoding="utf-8") as fh:
            for row in csv.DictReader(fh):
                st = row.get("star", "")
                cn = row.get("common_name", "")
                if st:
                    prior_names.add(norm_name(st))
                    fine_205_names.add(norm_name(st))
                if cn:
                    prior_names.add(norm_name(cn))
                    fine_205_names.add(norm_name(cn))
                ra_v = row.get("ra_deg_cat") or row.get("ra_deg")
                dec_v = row.get("dec_deg_cat") or row.get("dec_deg")
                if ra_v and dec_v:
                    coord = (st, float(ra_v), float(dec_v))
                    prior_coords.append(coord)
                    fine_205_coords.append(coord)

    assert len(fine_205_coords) == 205, f"Expected 205 fine coords got {len(fine_205_coords)}"
    print(f"[N30 Stage 0] Loaded {len(fine_205_coords)} prior fine-channel coords (N22+N25+N26+N28) & {len(prior_names)} total excluded aliases.", flush=True)

    with N24_CATALOG.open(encoding="utf-8") as fh:
        master_rows = list(csv.DictReader(fh))
    master_by_star = {r["star"]: r for r in master_rows}

    with N24_PREINDEX.open(encoding="utf-8") as fh:
        pre_rows = list(csv.DictReader(fh))

    pre_by_star = {r["star"]: r for r in pre_rows}
    gbt_s_pre = [
        r for r in pre_rows
        if "GBT" in r["telescopes"] and (is_true(r["has_band_S"]) or is_true(r.get("etz_any_5kyr")))
    ]

    def pre_sort_key(r: dict) -> tuple:
        d = float(r["dist_pc"]) if r.get("dist_pc") else 99999.0
        if is_true(r.get("etz_any_5kyr")):
            return (0, 0 if is_true(r.get("etz_now")) else 1, d)
        if is_true(r.get("pre_dr4_exoplanet_host")):
            return (1, 0, d)
        if float(r.get("ruwe") or 1.0) >= 1.4 or is_true(r.get("dr3_nss_any")):
            return (2, 0, d)
        return (3, 0, d)

    candidates: list[dict] = []
    seen_cands: set[str] = set()

    def try_add_cand(r: dict, m_row: dict) -> None:
        st = r["star"]
        rn = norm_name(st)
        cn = norm_name(r.get("common_name") or "")
        if rn in prior_names or (cn and cn in prior_names) or rn in seen_cands:
            return
        if not r.get("ra_deg") or not r.get("dec_deg"):
            return
        ra0 = float(r["ra_deg"])
        dec0 = float(r["dec_deg"])
        if any(ang_sep_arcsec(ra0, dec0, pra, pdec) < BEAM_EXCLUSION_ARCSEC for _, pra, pdec in prior_coords):
            return
        seen_cands.add(rn)
        dpc = float(r["dist_pc"]) if r.get("dist_pc") else 99999.0
        ruwe = float(r["ruwe"]) if r.get("ruwe") else 1.0
        exo_h = is_true(r.get("pre_dr4_exoplanet_host"))
        etz_n = is_true(r.get("etz_now"))
        etz_5 = is_true(r.get("etz_any_5kyr"))
        nss = is_true(r.get("dr3_nss_any"))
        if etz_5:
            pcoh = "COHORT_A_ETZ_ACTIVE_OR_5KYR"
        elif exo_h:
            pcoh = "COHORT_B_NEARBY_EXOPLANET_HOST"
        elif ruwe >= 1.4 or nss:
            pcoh = "COHORT_C_HIGH_RUWE_PRE_DR4"
        else:
            pcoh = "COHORT_D_NEARBY_SOLAR_NEIGHBOR"

        pre_cids = []
        for cid_col in ("fine_cadence_id", "subms_cadence_id"):
            val = str(r.get(cid_col) or m_row.get(cid_col) or "").strip()
            if val and val not in pre_cids:
                pre_cids.append(val)

        candidates.append({
            "star": st,
            "bl_query_target": r.get("bl_query_target") or st,
            "common_name": r.get("common_name") or st,
            "dr3_source_id": r["dr3_source_id"],
            "priority_cohort": pcoh,
            "pre_cids": pre_cids,
            "dist_pc": dpc,
            "ruwe": ruwe,
            "dr3_nss_any": nss,
            "pre_dr4_exoplanet_host": exo_h,
            "n_exoplanets": int(r.get("pre_dr4_n_exoplanets") or m_row.get("pre_dr4_n_exoplanets") or 0),
            "sp_type": m_row.get("sp_type") or "Unknown",
            "etz_now": etz_n,
            "etz_past_5kyr": is_true(r.get("etz_past_5kyr")),
            "etz_any_5kyr": etz_5,
            "etz_beta_now_deg": float(r.get("etz_beta_now_deg") or 99.0),
            "etz_min_abs_beta_deg": float(r.get("etz_min_abs_beta_deg") or 99.0),
            "ra_deg_cat": ra0,
            "dec_deg_cat": dec0,
            "_sort_key": pre_sort_key(r),
        })

    # 1. Pre-indexed untouched GBT S-band first
    for r in gbt_s_pre:
        try_add_cand(r, master_by_star.get(r["star"], {}))

    # 2. All untouched master GBT ETZ + exoplanet hosts + High-RUWE + nearby <= 25pc
    fallback = [
        r for r in master_rows
        if is_true(r.get("has_gbt_name"))
        and norm_name(r["star"]) not in seen_cands
        and norm_name(r["star"]) not in prior_names
        and (
            is_true(r.get("etz_any_5kyr"))
            or is_true(r.get("pre_dr4_exoplanet_host"))
            or (float(r.get("ruwe") or 1.0) >= 1.4 and float(r.get("dist_pc") or 999) <= 45.0)
            or is_true(r.get("dr3_nss_any"))
            or float(r.get("dist_pc") or 999) <= 25.0
        )
    ]
    fallback.sort(key=pre_sort_key)
    for r in fallback[:220]:
        try_add_cand(r, pre_by_star.get(r["star"], r))

    # Sort combined candidate list strictly ETZ-first across both pre-indexed & fallback!
    candidates.sort(key=lambda c: c.pop("_sort_key"))
    print(
        f"[N30 Stage 0] {len(candidates)} untouched GBT S-band candidates queued "
        f"(ETZ={sum(1 for c in candidates if c['etz_any_5kyr'])}, "
        f"Exo={sum(1 for c in candidates if c['pre_dr4_exoplanet_host'])}, "
        f"RUWE/NSS={sum(1 for c in candidates if not c['etz_any_5kyr'] and not c['pre_dr4_exoplanet_host'] and (c['ruwe']>=1.4 or c['dr3_nss_any']))}).",
        flush=True,
    )

    accepted: list[dict] = []
    accepted_names: set[str] = set(prior_names)
    accepted_coords: list[tuple[str, float, float]] = list(prior_coords)
    rejected_log: list[dict] = []

    cursor = 0
    batch_sz = 16
    while len(accepted) < TARGET_STARS and cursor < len(candidates):
        batch = candidates[cursor : cursor + batch_sz]
        cursor += len(batch)
        with ThreadPoolExecutor(max_workers=6) as ex:
            results = list(ex.map(validate_sband_candidate, batch))
        for cand, res in zip(batch, results):
            if len(accepted) >= TARGET_STARS:
                break
            if res is None:
                rejected_log.append({"star": cand["star"], "tier": cand["priority_cohort"], "reason": "NO_VALID_6SCAN_DSN_AND_RAS_CADENCE"})
                continue
            rn = norm_name(res["star"])
            cn = norm_name(res["common_name"])
            if rn in accepted_names or (cn and cn != rn and cn in accepted_names):
                rejected_log.append({"star": res["star"], "tier": cand["priority_cohort"], "reason": "DUPLICATE_NAME"})
                continue
            if any(ang_sep_arcsec(res["ra_deg"], res["dec_deg"], pra, pdec) < BEAM_EXCLUSION_ARCSEC for _, pra, pdec in accepted_coords):
                rejected_log.append({"star": res["star"], "tier": cand["priority_cohort"], "reason": "BEAM_EXCLUSION_LT_300_ARCSEC"})
                continue
            accepted_names.add(rn)
            if cn:
                accepted_names.add(cn)
            accepted_coords.append((res["star"], res["ra_deg"], res["dec_deg"]))
            accepted.append(res)
            print(
                f"  [N30 ACCEPTED #{len(accepted):02d}/{TARGET_STARS}] {res['star']} "
                f"({res['priority_cohort']}, d={res['dist_pc']:.2f}pc, exo={res['n_exoplanets']}, etz={res['etz_any_5kyr']}, ruwe={res['ruwe']:.2f}, "
                f"DSN=[{res['dsn_f_lo_mhz']:.3f}..{res['dsn_f_hi_mhz']:.3f}], RAS=[{res['ras_f_lo_mhz']:.3f}..{res['ras_f_hi_mhz']:.3f}])",
                flush=True,
            )

    if len(accepted) != TARGET_STARS:
        raise RuntimeError(f"Only validated {len(accepted)}/{TARGET_STARS} N30 GBT S-band candidates")

    min_pair_sep = min(
        ang_sep_arcsec(accepted[i]["ra_deg"], accepted[i]["dec_deg"], accepted[j]["ra_deg"], accepted[j]["dec_deg"])
        for i in range(len(accepted)) for j in range(i + 1, len(accepted))
    )
    min_prior_205_sep = min(
        ang_sep_arcsec(c["ra_deg_cat"], c["dec_deg_cat"], pra, pdec)
        for c in accepted for _, pra, pdec in fine_205_coords
    )
    if min_pair_sep < BEAM_EXCLUSION_ARCSEC or min_prior_205_sep < BEAM_EXCLUSION_ARCSEC:
        raise RuntimeError(f"Beam exclusion violated! pair={min_pair_sep:.2f}\", prior205={min_prior_205_sep:.2f}\"")

    remote_bytes_total = sum(s["remote_bytes"] for c in accepted for s in c["scans"])
    manifest = {
        "campaign": "SPOR_N30_ETZ_COMPLETE_AND_255STAR_ALLSKY_SBAND_INFO_RADIO_SETI",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "telescope": "GBT",
        "band": "S-band",
        "target_windows_mhz": {"DSN_2295": TARGET_DSN_MHZ, "RAS_2695": TARGET_RAS_MHZ},
        "stars_count": len(accepted),
        "scans_count": sum(len(c["scans"]) for c in accepted),
        "slabs_per_star": 2,
        "blocks_total": len(accepted) * 128,
        "etz_any_5kyr_count": sum(1 for c in accepted if c["etz_any_5kyr"]),
        "etz_now_count": sum(1 for c in accepted if c["etz_now"]),
        "high_ruwe_ge_1p4_count": sum(1 for c in accepted if c["ruwe"] >= 1.4),
        "exoplanet_hosts_count": sum(1 for c in accepted if c["pre_dr4_exoplanet_host"]),
        "confirmed_exoplanets_total": sum(c["n_exoplanets"] for c in accepted),
        "remote_tib_raw": round(remote_bytes_total / (1024**4), 4),
        "min_beam_separation_arcsec": round(min_pair_sep, 2),
        "min_sep_from_prior_205_arcsec": round(min_prior_205_sep, 2),
        "cadences": accepted,
    }
    (INP30 / "n30_sband_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    stage0_log = {
        "created_utc": manifest["created_utc"],
        "elapsed_s": round(time.time() - t0, 2),
        "candidates_considered": cursor,
        "accepted_count": len(accepted),
        "rejected_count": len(rejected_log),
        "etz_any_5kyr_count": manifest["etz_any_5kyr_count"],
        "etz_now_count": manifest["etz_now_count"],
        "high_ruwe_ge_1p4_count": manifest["high_ruwe_ge_1p4_count"],
        "exoplanet_hosts_count": manifest["exoplanet_hosts_count"],
        "confirmed_exoplanets_total": manifest["confirmed_exoplanets_total"],
        "min_beam_separation_arcsec": manifest["min_beam_separation_arcsec"],
        "min_sep_from_prior_205_arcsec": manifest["min_sep_from_prior_205_arcsec"],
        "remote_tib_raw": manifest["remote_tib_raw"],
        "rejected_sample": rejected_log[:25],
    }
    (INP30 / "stage0_sband_log.json").write_text(json.dumps(stage0_log, indent=2) + "\n", encoding="utf-8")
    print("[N30 Stage 0] DONE:", json.dumps(stage0_log, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
