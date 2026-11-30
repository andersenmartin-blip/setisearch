#!/usr/bin/env python3
"""Stage 0 for Spor N26:
Build & lock 25 untouched, beam-independent (>= 600 arcsec) Southern Hemisphere
Parkes 64m (Murriyang) S-Band (10cm, 2.794 Hz _fine.h5) ABABAB cadences,
prioritized for nearby confirmed exoplanet hosts and pre-DR4 High-RUWE (>= 1.4)
astrometric candidates, simultaneously covering TWO cosmic Schelling windows:
  - Slab A (HI2_2841): chunk-aligned ~2840.8115 MHz (2 x nu_HI harmonic)
  - Slab B (CH_3264):  chunk-aligned ~3263.794 MHz (ITU RR 5.149 interstellar CH)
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
WS26 = ROOT / "analysis_workspace/work_n26_20261130_parkes_southern_sband_info_radio"
INP26 = ROOT / "inputs_n26_20261130"
N24_LOOKUP = ROOT / "inputs_n24_20261130/n24_bl_master_lookup.json"
N24_CATALOG = ROOT / "analysis_workspace/work_n24_20261130_gaia_dr4_bl_radio_readiness/results/N24_BL_MASTER_GAIA_CATALOG.csv"
N25_CATALOG = ROOT / "analysis_workspace/work_n25_20261130_sband_dsn_ras_etz_info_radio/results/N25_30STAR_SBAND_CATALOG.csv"
PYDEPS_N10 = ROOT / "analysis_workspace/work_n10_20261127_bl_radio_blindspot_abacad/pydeps"
if str(PYDEPS_N10) not in sys.path:
    sys.path.insert(0, str(PYDEPS_N10))

import hdf5plugin  # noqa: E402,F401
import h5py  # noqa: E402

TARGET_STARS = 25
MAX_COHORT_A = 18
BEAM_EXCLUSION_ARCSEC = 600.0
CHUNK_SIZE = 1048576
TARGET_HI2_MHZ = 2840.8115035
TARGET_CH_MHZ = 3263.794


def norm_name(s: str) -> str:
    return re.sub(r"[^A-Z0-9.+]", "", str(s or "").upper())


def is_true(val) -> bool:
    return str(val).strip().lower() in ("true", "1", "yes")


def fval(val, default: float = 0.0) -> float:
    try:
        s = str(val or "").strip()
        return float(s) if s else default
    except Exception:
        return default


def ang_sep_arcsec(ra1: float, dec1: float, ra2: float, dec2: float) -> float:
    r1, d1, r2, d2 = map(math.radians, (ra1, dec1, ra2, dec2))
    ca = math.sin(d1) * math.sin(d2) + math.cos(d1) * math.cos(d2) * math.cos(r1 - r2)
    return math.degrees(math.acos(max(-1.0, min(1.0, ca)))) * 3600.0


class KeepAliveRangeFile(io.RawIOBase):
    """Persistent HTTP Keep-Alive reader for zero-disk HDF5 header validation."""

    def __init__(self, url: str, timeout: int = 35) -> None:
        p = urllib.parse.urlparse(url)
        self.scheme = p.scheme or "http"
        self.host = p.netloc
        self.path = p.path + ("?" + p.query if p.query else "")
        self.timeout = timeout
        self.conn = self._make_conn()
        self.conn.request("HEAD", self.path, headers={"User-Agent": "SETIsearch-N26-Stage0/1.0"})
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
                self.conn.request("GET", self.path, headers={"Range": f"bytes={lo}-{hi}", "User-Agent": "SETIsearch-N26-Stage0/1.0"})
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
                time.sleep(min(2 * att, 8))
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
        return n

    def close(self) -> None:
        try:
            self.conn.close()
        except Exception:
            pass
        super().close()


def fetch_json(url: str, timeout: int = 30) -> dict:
    for att in range(1, 5):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "SETIsearch-N26-Stage0/1.0"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read().decode("utf-8", "replace"))
        except Exception:
            if att == 4:
                return {"data": []}
            time.sleep(1.5 * att)
    return {"data": []}


def head_check(url: str) -> tuple[bool, int]:
    p = urllib.parse.urlparse(url)
    for att in range(1, 4):
        conn = None
        try:
            conn = http.client.HTTPSConnection(p.netloc, timeout=25) if p.scheme == "https" else http.client.HTTPConnection(p.netloc, timeout=25)
            conn.request("HEAD", p.path, headers={"User-Agent": "SETIsearch-N26-Stage0/1.0"})
            r = conn.getresponse()
            r.read()
            ok = (r.status == 200) and ("bytes" in str(r.getheader("Accept-Ranges") or "").lower())
            clen = int(r.getheader("Content-Length") or 0)
            return ok and clen >= 5_000_000_000, clen
        except Exception:
            time.sleep(att)
        finally:
            if conn is not None:
                try:
                    conn.close()
                except Exception:
                    pass
    return False, 0


def validate_parkes_candidate(cand: dict) -> dict | None:
    qt = cand["bl_query_target"]
    q_norm = norm_name(qt)
    qf = fetch_json(f"https://seti.berkeley.edu/opendata/api/query-files?target={urllib.parse.quote(qt)}&cadence=True")
    cids_fast: list[str] = []
    cids_slow: list[str] = []
    for x in qf.get("data", []):
        if str(x.get("telescope", "")).upper() != "PARKES":
            continue
        u = str(x.get("url", ""))
        cu = str(x.get("cadence_url") or "")
        if not u.endswith("_fine.h5") or not cu or "blpd8.ssl.berkeley.edu/dl2/" in u:
            continue
        cf = fval(x.get("center_freq"), 0.0)
        if not (2800.0 <= cf <= 3300.0):
            continue
        cid = cu.rstrip("/").split("/")[-1]
        if "blpd3." in u or "blpd4." in u:
            if cid not in cids_fast:
                cids_fast.append(cid)
        elif "blpd8.ssl.berkeley.edu/dl/" in u:
            if cid not in cids_slow:
                cids_slow.append(cid)

    for cid in (cids_fast + cids_slow)[:25]:
        cd = fetch_json(f"https://seti.berkeley.edu/opendata/api/get-cadence/{cid}")
        scans_raw = [
            x for x in cd.get("data", [])
            if str(x.get("url", "")).endswith("_fine.h5")
            and "blpd8.ssl.berkeley.edu/dl2/" not in str(x.get("url", ""))
            and str(x.get("telescope", "")).upper() == "PARKES"
        ]
        scans_raw.sort(key=lambda x: float(x["mjd"]))
        if len(scans_raw) != 6:
            continue
        tgts = [norm_name(str(x.get("target", ""))) for x in scans_raw]
        if not (tgts[0] == q_norm and tgts[2] == q_norm and tgts[4] == q_norm):
            continue
        if any(tgts[i] == q_norm for i in (1, 3, 5)):
            continue
        urls = [str(x["url"]) for x in scans_raw]
        if len(set(urls)) != 6:
            continue
        cfs = [fval(x.get("center_freq"), 0.0) for x in scans_raw]
        if max(cfs) - min(cfs) > 1.5:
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
                chunks = ds.chunks
                n_t = int(shape[0])
                nchans = int(shape[-1])
            df_hz = abs(foff) * 1e6
            if not (2.5 <= df_hz <= 3.2 and 12 <= n_t <= 24 and nchans >= CHUNK_SIZE):
                continue
            if chunks is None or int(chunks[-1]) != CHUNK_SIZE:
                continue
            f_min = min(fch1, fch1 + foff * (nchans - 1))
            f_max = max(fch1, fch1 + foff * (nchans - 1))
            if not (f_min <= TARGET_HI2_MHZ - 1.5 and TARGET_HI2_MHZ + 1.5 <= f_max):
                continue
            if not (f_min <= TARGET_CH_MHZ - 1.5 and TARGET_CH_MHZ + 1.5 <= f_max):
                continue

            idx_hi2 = int(round((TARGET_HI2_MHZ - fch1) / foff))
            c0_hi2 = (idx_hi2 // CHUNK_SIZE) * CHUNK_SIZE
            c1_hi2 = c0_hi2 + CHUNK_SIZE

            idx_ch = int(round((TARGET_CH_MHZ - fch1) / foff))
            c0_ch = (idx_ch // CHUNK_SIZE) * CHUNK_SIZE
            c1_ch = c0_ch + CHUNK_SIZE

            if c0_hi2 < 0 or c1_hi2 > nchans or c0_ch < 0 or c1_ch > nchans or c0_hi2 == c0_ch:
                continue

            hi2_a, hi2_b = fch1 + foff * c0_hi2, fch1 + foff * (c1_hi2 - 1)
            ch_a, ch_b = fch1 + foff * c0_ch, fch1 + foff * (c1_ch - 1)
            hi2_lo, hi2_hi = min(hi2_a, hi2_b), max(hi2_a, hi2_b)
            ch_lo, ch_hi = min(ch_a, ch_b), max(ch_a, ch_b)
            if not (hi2_lo <= TARGET_HI2_MHZ <= hi2_hi and ch_lo <= TARGET_CH_MHZ <= ch_hi):
                continue
        except Exception:
            continue
        finally:
            rf.close()

        roles = ["S1", "R1", "S2", "R2", "S3", "R3"]
        scans_obj = []
        hosts = []
        for idx, x in enumerate(scans_raw):
            u = str(x["url"])
            hosts.append(urllib.parse.urlparse(u).netloc)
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
                "url": u,
                "filename": u.split("/")[-1],
            })

        is_fast = all("blpd3." in h or "blpd4." in h for h in hosts)
        return {
            **cand,
            "cadence_id": cid,
            "host_tier": "fast_blpd34" if is_fast else "blpd8_dl",
            "primary_host": hosts[0],
            "ra_deg": round(float(scans_obj[0]["ra_deg"]), 6),
            "dec_deg": round(float(scans_obj[0]["dec_deg"]), 6),
            "hi2_c0": c0_hi2,
            "hi2_c1": c1_hi2,
            "hi2_f_lo_mhz": round(hi2_lo, 6),
            "hi2_f_hi_mhz": round(hi2_hi, 6),
            "ch_c0": c0_ch,
            "ch_c1": c1_ch,
            "ch_f_lo_mhz": round(ch_lo, 6),
            "ch_f_hi_mhz": round(ch_hi, 6),
            "foff_mhz": foff,
            "tsamp_s": tsamp,
            "n_time": n_t,
            "scans": scans_obj,
        }
    return None


def main() -> int:
    t0 = time.time()
    INP26.mkdir(parents=True, exist_ok=True)
    WS26.joinpath("results").mkdir(parents=True, exist_ok=True)

    lookup = json.loads(N24_LOOKUP.read_text(encoding="utf-8"))
    prior_coords: list[tuple[str, float, float]] = [
        (c["star"], float(c["ra_deg"]), float(c["dec_deg"])) for c in lookup["prior_radio_coords"]
    ]
    prior_names: set[str] = {norm_name(c["star"]) for c in lookup["prior_radio_coords"]}

    with N25_CATALOG.open(encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            prior_names.add(norm_name(r["star"]))
            if r.get("common_name"):
                prior_names.add(norm_name(r["common_name"]))
            prior_coords.append((r["star"], float(r["ra_deg"]), float(r["dec_deg"])))

    with N24_CATALOG.open(encoding="utf-8") as fh:
        master_rows = list(csv.DictReader(fh))

    def build_cand(r: dict, coh: str) -> dict:
        return {
            "star": r["star"],
            "bl_query_target": r["bl_query_target"],
            "common_name": r["common_name"] or r["star"],
            "dr3_source_id": r["dr3_source_id"],
            "priority_cohort": coh,
            "dist_pc": fval(r["dist_pc"], 99999.0),
            "ruwe": fval(r["ruwe"], 1.0),
            "dr3_nss_any": is_true(r["dr3_nss_any"]),
            "pre_dr4_exoplanet_host": is_true(r["pre_dr4_exoplanet_host"]),
            "n_exoplanets": int(r["pre_dr4_n_exoplanets"] or 0),
            "sp_type": r.get("sp_type") or "Unknown",
            "ra_deg_cat": fval(r["ra_deg"], 0.0),
            "dec_deg_cat": fval(r["dec_deg"], 0.0),
        }

    pool_a, pool_b, pool_c = [], [], []
    for r in master_rows:
        if not is_true(r.get("has_parkes_s_name")) or is_true(r.get("covered_any_prior_radio")):
            continue
        dist = fval(r.get("dist_pc"), 99999.0)
        if not (0.0 < dist <= 50.0):
            continue
        st = r["star"]
        if norm_name(st) in prior_names:
            continue
        ra0, dec0 = fval(r.get("ra_deg"), 0.0), fval(r.get("dec_deg"), 0.0)
        if any(ang_sep_arcsec(ra0, dec0, pra, pdec) < BEAM_EXCLUSION_ARCSEC for _, pra, pdec in prior_coords):
            continue
        n_exo = int(r.get("pre_dr4_n_exoplanets") or 0)
        ruwe = fval(r.get("ruwe"), 1.0)
        if n_exo > 0:
            pool_a.append(build_cand(r, "COHORT_A_SOUTH_EXOPLANET_HOST"))
        elif ruwe >= 1.4:
            pool_b.append(build_cand(r, "COHORT_B_SOUTH_HIGH_RUWE_PRE_DR4"))
        else:
            pool_c.append(build_cand(r, "COHORT_C_SOUTH_NEARBY_SOLAR"))

    pool_a.sort(key=lambda c: c["dist_pc"])
    pool_b.sort(key=lambda c: c["dist_pc"])
    pool_c.sort(key=lambda c: c["dist_pc"])
    print(f"[N26 Stage 0] Untouched Parkes pools (<=50 pc, >600\" from N10-N25): A_exo={len(pool_a)}, B_ruwe={len(pool_b)}, C_solar={len(pool_c)}", flush=True)

    accepted: list[dict] = []
    accepted_names: set[str] = set(prior_names)
    accepted_coords: list[tuple[str, float, float]] = list(prior_coords)
    rejected_log: list[dict] = []
    considered = 0

    def try_pool(pool: list[dict], limit_total: int) -> list[dict]:
        nonlocal considered
        overflow: list[dict] = []
        cur = 0
        while len(accepted) < limit_total and cur < len(pool):
            batch = pool[cur : cur + 12]
            cur += len(batch)
            considered += len(batch)
            with ThreadPoolExecutor(max_workers=4) as ex:
                results = list(ex.map(validate_parkes_candidate, batch))
            for idx_b, (cand, res) in enumerate(zip(batch, results)):
                if len(accepted) >= limit_total:
                    overflow.extend(batch[idx_b:])
                    overflow.extend(pool[cur:])
                    return overflow
                if res is None:
                    rejected_log.append({"star": cand["star"], "cohort": cand["priority_cohort"], "reason": "NO_VALID_6SCAN_HI2_AND_CH_CADENCE"})
                    continue
                rn = norm_name(res["star"])
                cn = norm_name(res["common_name"])
                if rn in accepted_names or (cn and cn != rn and cn in accepted_names):
                    rejected_log.append({"star": res["star"], "cohort": cand["priority_cohort"], "reason": "DUPLICATE_NAME"})
                    continue
                if any(ang_sep_arcsec(res["ra_deg"], res["dec_deg"], pra, pdec) < BEAM_EXCLUSION_ARCSEC for _, pra, pdec in accepted_coords):
                    rejected_log.append({"star": res["star"], "cohort": cand["priority_cohort"], "reason": "BEAM_EXCLUSION_LT_600_ARCSEC"})
                    continue
                accepted_names.add(rn)
                if cn:
                    accepted_names.add(cn)
                accepted_coords.append((res["star"], res["ra_deg"], res["dec_deg"]))
                accepted.append(res)
                print(
                    f"  [N26 ACCEPTED #{len(accepted)}/{TARGET_STARS}] {res['star']} ({res['common_name']}, "
                    f"{res['priority_cohort']}, d={res['dist_pc']} pc, exo={res['n_exoplanets']}, ruwe={res['ruwe']:.2f}, "
                    f"host={res['host_tier']}, HI2=[{res['hi2_f_lo_mhz']:.2f}..{res['hi2_f_hi_mhz']:.2f}], "
                    f"CH=[{res['ch_f_lo_mhz']:.2f}..{res['ch_f_hi_mhz']:.2f}])",
                    flush=True,
                )
        return overflow

    overflow_a = try_pool(pool_a, MAX_COHORT_A)
    try_pool(pool_b, TARGET_STARS)
    if len(accepted) < TARGET_STARS and overflow_a:
        try_pool(overflow_a, TARGET_STARS)
    if len(accepted) < TARGET_STARS:
        try_pool(pool_c, TARGET_STARS)

    # Interleave fast (blpd3/4) and blpd8/dl targets to balance multi-host load during streaming
    fast_list = [c for c in accepted if c["host_tier"] == "fast_blpd34"]
    slow_list = [c for c in accepted if c["host_tier"] != "fast_blpd34"]
    interleaved: list[dict] = []
    fi, si = 0, 0
    while fi < len(fast_list) or si < len(slow_list):
        if fi < len(fast_list):
            interleaved.append(fast_list[fi]); fi += 1
        if si < len(slow_list):
            interleaved.append(slow_list[si]); si += 1
    accepted = interleaved

    min_pair_sep = min(
        ang_sep_arcsec(accepted[i]["ra_deg"], accepted[i]["dec_deg"], accepted[j]["ra_deg"], accepted[j]["dec_deg"])
        for i in range(len(accepted)) for j in range(i + 1, len(accepted))
    )
    remote_bytes_total = sum(s["remote_bytes"] for c in accepted for s in c["scans"])
    manifest = {
        "campaign": "SPOR_N26_PARKES_SOUTHERN_SBAND_INFO_RADIO_SETI",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "telescope": "Parkes",
        "band": "S-band (10cm)",
        "target_windows_mhz": {"HI2_2841": TARGET_HI2_MHZ, "CH_3264": TARGET_CH_MHZ},
        "stars_count": len(accepted),
        "scans_count": sum(len(c["scans"]) for c in accepted),
        "slabs_per_star": 2,
        "blocks_total": len(accepted) * 128,
        "cohort_a_exo_count": sum(1 for c in accepted if c["priority_cohort"] == "COHORT_A_SOUTH_EXOPLANET_HOST"),
        "cohort_b_ruwe_count": sum(1 for c in accepted if c["priority_cohort"] == "COHORT_B_SOUTH_HIGH_RUWE_PRE_DR4"),
        "cohort_c_solar_count": sum(1 for c in accepted if c["priority_cohort"] == "COHORT_C_SOUTH_NEARBY_SOLAR"),
        "exoplanet_hosts_count": sum(1 for c in accepted if c["pre_dr4_exoplanet_host"]),
        "confirmed_exoplanets_total": sum(c["n_exoplanets"] for c in accepted),
        "high_ruwe_ge_1p4_count": sum(1 for c in accepted if c["ruwe"] >= 1.4),
        "fast_blpd34_stars_count": len(fast_list),
        "blpd8_dl_stars_count": len(slow_list),
        "remote_tib_raw": round(remote_bytes_total / (1024**4), 4),
        "min_beam_separation_arcsec": round(min_pair_sep, 2),
        "cadences": accepted,
    }
    (INP26 / "n26_parkes_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    stage0_log = {
        "created_utc": manifest["created_utc"],
        "elapsed_s": round(time.time() - t0, 2),
        "candidates_considered": considered,
        "accepted_count": len(accepted),
        "scans_count": manifest["scans_count"],
        "rejected_count": len(rejected_log),
        "cohort_a_exo_count": manifest["cohort_a_exo_count"],
        "cohort_b_ruwe_count": manifest["cohort_b_ruwe_count"],
        "cohort_c_solar_count": manifest["cohort_c_solar_count"],
        "exoplanet_hosts_count": manifest["exoplanet_hosts_count"],
        "confirmed_exoplanets_total": manifest["confirmed_exoplanets_total"],
        "high_ruwe_ge_1p4_count": manifest["high_ruwe_ge_1p4_count"],
        "fast_blpd34_stars_count": manifest["fast_blpd34_stars_count"],
        "blpd8_dl_stars_count": manifest["blpd8_dl_stars_count"],
        "min_beam_separation_arcsec": manifest["min_beam_separation_arcsec"],
        "remote_tib_raw": manifest["remote_tib_raw"],
        "rejected_sample": rejected_log[:25],
    }
    (INP26 / "stage0_parkes_log.json").write_text(json.dumps(stage0_log, indent=2) + "\n", encoding="utf-8")
    print("[N26 Stage 0] DONE:", json.dumps(stage0_log, indent=2), flush=True)
    return 0 if len(accepted) == TARGET_STARS else 2


if __name__ == "__main__":
    raise SystemExit(main())
