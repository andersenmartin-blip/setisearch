#!/usr/bin/env python3
"""Stage 0 for Spor N25:
Build & lock 30 untouched, beam-independent (>= 300 arcsec) GBT 100m S-Band
(2.794 Hz fine-resolution .0000.h5) ABACAD cadences prioritized for Earth Transit
Zone (ETZ) + pre-DR4 high-RUWE/NSS + nearby exoplanet hosts, simultaneously
covering TWO quiet S-band Schelling windows:
  - Slab A (DSN_2295): chunk-aligned ~2295 MHz ITU Deep Space Network window
  - Slab B (RAS_2695): chunk-aligned ~2695 MHz ITU Protected Radio Astronomy window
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
WS25 = ROOT / "analysis_workspace/work_n25_20261130_sband_dsn_ras_etz_info_radio"
INP25 = ROOT / "inputs_n25_20261130"
N24_LOOKUP = ROOT / "inputs_n24_20261130/n24_bl_master_lookup.json"
N24_CATALOG = ROOT / "analysis_workspace/work_n24_20261130_gaia_dr4_bl_radio_readiness/results/N24_BL_MASTER_GAIA_CATALOG.csv"
N24_PREINDEX = ROOT / "analysis_workspace/work_n24_20261130_gaia_dr4_bl_radio_readiness/results/N24_PREINDEXED_PRIORITY_RADIO.csv"
PYDEPS_N10 = ROOT / "analysis_workspace/work_n10_20261127_bl_radio_blindspot_abacad/pydeps"
if str(PYDEPS_N10) not in sys.path:
    sys.path.insert(0, str(PYDEPS_N10))

import hdf5plugin  # noqa: E402,F401
import h5py  # noqa: E402

TARGET_STARS = 30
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
        self.conn.request("HEAD", self.path, headers={"User-Agent": "SETIsearch-N25-Stage0/1.0"})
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
                self.conn.request("GET", self.path, headers={"Range": f"bytes={lo}-{hi}", "User-Agent": "SETIsearch-N25-Stage0/1.0"})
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


def fetch_json(url: str, timeout: int = 25) -> dict:
    for att in range(1, 4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "SETIsearch-N25-Stage0/1.0"})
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
            conn.request("HEAD", p.path, headers={"User-Agent": "SETIsearch-N25-Stage0/1.0"})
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
    hn = norm_name(star)
    qf = fetch_json(f"https://seti.berkeley.edu/opendata/api/query-files?target={urllib.parse.quote(star)}&cadence=True")
    cids: list[str] = []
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

    for cid in cids[:5]:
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
        if not (tgts[0] == hn and tgts[2] == hn and tgts[4] == hn):
            continue
        if any(tgts[i] == hn for i in (1, 3, 5)):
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
    INP25.mkdir(parents=True, exist_ok=True)
    WS25.joinpath("results").mkdir(parents=True, exist_ok=True)

    lookup = json.loads(N24_LOOKUP.read_text(encoding="utf-8"))
    prior_coords: list[tuple[str, float, float]] = [
        (c["star"], float(c["ra_deg"]), float(c["dec_deg"])) for c in lookup["prior_radio_coords"]
    ]
    prior_names: set[str] = {norm_name(c["star"]) for c in lookup["prior_radio_coords"]}

    with N24_CATALOG.open(encoding="utf-8") as fh:
        master_by_star = {r["star"]: r for r in csv.DictReader(fh)}

    with N24_PREINDEX.open(encoding="utf-8") as fh:
        pre_rows = list(csv.DictReader(fh))

    gbt_s_rows = [
        r for r in pre_rows
        if "GBT" in r["telescopes"] and is_true(r["has_band_S"]) and is_true(r["has_fine_h5"])
    ]

    # Strict Priority ordering:
    # 1) COHORT_A_ETZ_ACTIVE_OR_5KYR (etz_now desc, dist_pc asc)
    # 2) COHORT_C_NEARBY_HIGH_RUWE_PRE_DR4 (dist_pc asc)
    # 3) COHORT_D_NEARBY_SOLAR_AND_EXO_HOSTS (pre_dr4_exoplanet_host desc, dist_pc asc)
    def sort_key(r: dict) -> tuple:
        coh = r["priority_cohort"]
        d = float(r["dist_pc"]) if r["dist_pc"] else 99999.0
        if coh == "COHORT_A_ETZ_ACTIVE_OR_5KYR":
            return (0, 0 if is_true(r["etz_now"]) else 1, d)
        if coh == "COHORT_C_NEARBY_HIGH_RUWE_PRE_DR4":
            return (1, 0, d)
        return (2, 0 if is_true(r["pre_dr4_exoplanet_host"]) else 1, d)

    gbt_s_rows.sort(key=sort_key)

    candidates: list[dict] = []
    for r in gbt_s_rows:
        st = r["star"]
        if norm_name(st) in prior_names:
            continue
        m = master_by_star.get(st, {})
        ra0 = float(r["ra_deg"])
        dec0 = float(r["dec_deg"])
        if any(ang_sep_arcsec(ra0, dec0, pra, pdec) < BEAM_EXCLUSION_ARCSEC for _, pra, pdec in prior_coords):
            continue
        candidates.append({
            "star": st,
            "common_name": r["common_name"] or st,
            "dr3_source_id": r["dr3_source_id"],
            "priority_cohort": r["priority_cohort"],
            "dist_pc": float(r["dist_pc"]) if r["dist_pc"] else 99999.0,
            "ruwe": float(r["ruwe"]) if r["ruwe"] else 1.0,
            "dr3_nss_any": is_true(r["dr3_nss_any"]),
            "pre_dr4_exoplanet_host": is_true(r["pre_dr4_exoplanet_host"]),
            "n_exoplanets": int(r["pre_dr4_n_exoplanets"] or 0),
            "sp_type": m.get("sp_type") or "Unknown",
            "etz_now": is_true(r["etz_now"]),
            "etz_past_5kyr": is_true(r["etz_past_5kyr"]),
            "etz_any_5kyr": is_true(r["etz_any_5kyr"]),
            "etz_beta_now_deg": float(r["etz_beta_now_deg"]),
            "etz_min_abs_beta_deg": float(r["etz_min_abs_beta_deg"]),
        })

    print(f"[N25 Stage 0] {len(candidates)} untouched GBT S-band candidates after N10-N23 exclusion.", flush=True)

    accepted: list[dict] = []
    accepted_names: set[str] = set(prior_names)
    accepted_coords: list[tuple[str, float, float]] = list(prior_coords)
    rejected_log: list[dict] = []

    cursor = 0
    batch_sz = 16
    while len(accepted) < TARGET_STARS and cursor < len(candidates):
        batch = candidates[cursor : cursor + batch_sz]
        cursor += len(batch)
        with ThreadPoolExecutor(max_workers=4) as ex:
            results = list(ex.map(validate_sband_candidate, batch))
        for cand, res in zip(batch, results):
            if len(accepted) >= TARGET_STARS:
                break
            if res is None:
                rejected_log.append({"star": cand["star"], "reason": "NO_VALID_6SCAN_DSN_AND_RAS_CADENCE"})
                continue
            rn = norm_name(res["star"])
            cn = norm_name(res["common_name"])
            if rn in accepted_names or (cn and cn != rn and cn in accepted_names):
                rejected_log.append({"star": res["star"], "reason": "DUPLICATE_NAME"})
                continue
            if any(ang_sep_arcsec(res["ra_deg"], res["dec_deg"], pra, pdec) < BEAM_EXCLUSION_ARCSEC for _, pra, pdec in accepted_coords):
                rejected_log.append({"star": res["star"], "reason": "BEAM_EXCLUSION_LT_300_ARCSEC"})
                continue
            accepted_names.add(rn)
            if cn:
                accepted_names.add(cn)
            accepted_coords.append((res["star"], res["ra_deg"], res["dec_deg"]))
            accepted.append(res)
            print(
                f"  [N25 ACCEPTED #{len(accepted)}/{TARGET_STARS}] {res['star']} "
                f"({res['priority_cohort']}, d={res['dist_pc']} pc, etz={res['etz_any_5kyr']}, "
                f"DSN=[{res['dsn_f_lo_mhz']:.3f}..{res['dsn_f_hi_mhz']:.3f}], RAS=[{res['ras_f_lo_mhz']:.3f}..{res['ras_f_hi_mhz']:.3f}])",
                flush=True,
            )

    min_pair_sep = min(
        ang_sep_arcsec(accepted[i]["ra_deg"], accepted[i]["dec_deg"], accepted[j]["ra_deg"], accepted[j]["dec_deg"])
        for i in range(len(accepted)) for j in range(i + 1, len(accepted))
    )
    remote_bytes_total = sum(s["remote_bytes"] for c in accepted for s in c["scans"])
    manifest = {
        "campaign": "SPOR_N25_SBAND_DSN_RAS_ETZ_INFO_RADIO_SETI",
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
        "cadences": accepted,
    }
    (INP25 / "n25_sband_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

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
        "min_beam_separation_arcsec": manifest["min_beam_separation_arcsec"],
        "remote_tib_raw": manifest["remote_tib_raw"],
        "rejected_sample": rejected_log[:20],
    }
    (INP25 / "stage0_sband_log.json").write_text(json.dumps(stage0_log, indent=2) + "\n", encoding="utf-8")
    print("[N25 Stage 0] DONE:", json.dumps(stage0_log, indent=2), flush=True)
    return 0 if len(accepted) >= 25 else 2


if __name__ == "__main__":
    raise SystemExit(main())
