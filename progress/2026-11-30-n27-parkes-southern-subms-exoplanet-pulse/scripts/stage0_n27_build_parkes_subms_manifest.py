#!/usr/bin/env python3
"""Stage 0 for Spor N27:
Build & lock 25 sub-ms-untouched (not in N23), beam-independent (>= 600 arcsec Gaia DR3)
Southern Hemisphere Parkes 64m (Murriyang) S-Band (10cm, dt = 349.525 us, _time.h5)
ABABAB cadences prioritized for confirmed southern exoplanet hosts (fallback: pre-DR4 High-RUWE >= 1.4),
with uniform chunk-aligned 375.0 MHz slice [0:32768, 0, 512:1536] = 201,326,592 pixels/star.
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
WS27 = ROOT / "analysis_workspace/work_n27_20261130_parkes_southern_subms_exoplanet_pulse"
INP27 = ROOT / "inputs_n27_20261130"
N23_CATALOG = ROOT / "analysis_workspace/work_n23_20261130_subms_wideband_info_pulse_seti/results/N23_50STAR_SUBMS_CATALOG.csv"
N24_CATALOG = ROOT / "analysis_workspace/work_n24_20261130_gaia_dr4_bl_radio_readiness/results/N24_BL_MASTER_GAIA_CATALOG.csv"
PYDEPS_N10 = ROOT / "analysis_workspace/work_n10_20261127_bl_radio_blindspot_abacad/pydeps"
if str(PYDEPS_N10) not in sys.path:
    sys.path.insert(0, str(PYDEPS_N10))

import hdf5plugin  # noqa: E402,F401
import h5py  # noqa: E402

TARGET_STARS = 25
BEAM_EXCLUSION_ARCSEC = 600.0
PARKES_SEFD_JY = 40.0
SLICE_T = 32768
SLICE_C0 = 512
SLICE_C1 = 1536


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


def sp_class(sp_str: str) -> str:
    s = (sp_str or "").strip().upper()
    if s.startswith(("S*", "V*", "* ")):
        s = s.split()[-1] if " " in s else s
    if s.startswith(("DM", "DK", "DG", "DF")):
        s = s[1:]
    for ch in s:
        if ch in ("O", "B", "A", "F", "G", "K", "M", "L", "T", "D"):
            return ch
    return "Unknown"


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
        self.conn.request("HEAD", self.path, headers={"User-Agent": "SETIsearch-N27-Stage0/1.0"})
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
                self.conn.request("GET", self.path, headers={"Range": f"bytes={lo}-{hi}", "User-Agent": "SETIsearch-N27-Stage0/1.0"})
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
            req = urllib.request.Request(url, headers={"User-Agent": "SETIsearch-N27-Stage0/1.0"})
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
            conn.request("HEAD", p.path, headers={"User-Agent": "SETIsearch-N27-Stage0/1.0"})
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


def validate_parkes_subms_candidate(cand: dict) -> dict | None:
    qt = cand["bl_query_target"]
    q_norm = norm_name(qt)

    # Query both without &cadence=True (returns _time.h5) and with &cadence=True (returns cadence_urls)
    qf_raw = fetch_json(f"https://seti.berkeley.edu/opendata/api/query-files?target={urllib.parse.quote(qt)}")
    qf_cad = fetch_json(f"https://seti.berkeley.edu/opendata/api/query-files?target={urllib.parse.quote(qt)}&cadence=True")

    cids_time_first: list[str] = []
    cids_other: list[str] = []
    for src_list, is_time_pass in [(qf_raw.get("data", []), True), (qf_cad.get("data", []), False)]:
        for x in src_list:
            if str(x.get("telescope", "")).upper() != "PARKES":
                continue
            u = str(x.get("url", ""))
            cu = str(x.get("cadence_url") or "")
            if not cu:
                continue
            cid = cu.rstrip("/").split("/")[-1]
            if is_time_pass and u.endswith("_time.h5") and ("blpd3.ssl.berkeley.edu" in u or "blpd4.ssl.berkeley.edu" in u):
                if cid not in cids_time_first:
                    cids_time_first.append(cid)
            else:
                if cid not in cids_time_first and cid not in cids_other:
                    cids_other.append(cid)

    for cid in (cids_time_first + cids_other)[:35]:
        cd = fetch_json(f"https://seti.berkeley.edu/opendata/api/get-cadence/{cid}")
        scans_raw = [
            x for x in cd.get("data", [])
            if str(x.get("url", "")).endswith("_time.h5")
            and ("blpd3.ssl.berkeley.edu" in str(x.get("url", "")) or "blpd4.ssl.berkeley.edu" in str(x.get("url", "")))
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
                shape = tuple(int(v) for v in ds.shape)
                chunks = tuple(int(v) for v in (ds.chunks or (0, 0, 0)))
                dtype_str = str(ds.dtype)
            if not (0.00033 <= tsamp <= 0.00037 and shape[0] >= SLICE_T and shape[2] >= SLICE_C1):
                continue
            if chunks != (2048, 1, 512):
                continue
        except Exception:
            continue
        finally:
            rf.close()

        f_a = fch1 + foff * SLICE_C0
        f_b = fch1 + foff * (SLICE_C1 - 1)
        f_lo, f_hi = min(f_a, f_b), max(f_a, f_b)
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

        return {
            **cand,
            "telescope": "Parkes",
            "band": "S-band",
            "hemisphere": "South",
            "sefd_jy": PARKES_SEFD_JY,
            "cadence_id": cid,
            "primary_host": hosts[0],
            # Use exact Gaia DR3 astrometric coords as authoritative (protects against malformed Parkes API FITS decl)
            "ra_deg": round(float(cand["ra_deg_cat"]), 6),
            "dec_deg": round(float(cand["dec_deg_cat"]), 6),
            "api_ra_deg": round(float(scans_obj[0]["ra_deg"]), 6),
            "api_dec_deg": round(float(scans_obj[0]["dec_deg"]), 6),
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
            "scans": scans_obj,
        }
    return None


def main() -> int:
    t0 = time.time()
    INP27.mkdir(parents=True, exist_ok=True)
    WS27.joinpath("results").mkdir(parents=True, exist_ok=True)

    # Strict N23 sub-ms exclusion (name + 600" beam proximity)
    with N23_CATALOG.open(encoding="utf-8") as fh:
        n23_rows = list(csv.DictReader(fh))
    prior_names: set[str] = set()
    prior_coords: list[tuple[str, float, float]] = []
    for r in n23_rows:
        prior_names.add(norm_name(r["star"]))
        if r.get("common_name"):
            prior_names.add(norm_name(r["common_name"]))
        prior_coords.append((r["star"], float(r["ra_deg"]), float(r["dec_deg"])))

    with N24_CATALOG.open(encoding="utf-8") as fh:
        master_rows = list(csv.DictReader(fh))

    def build_cand(r: dict, coh: str) -> dict:
        sp = r.get("sp_type") or "Unknown"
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
            "sp_type": sp,
            "sp_class": sp_class(sp),
            "ra_deg_cat": fval(r["ra_deg"], 0.0),
            "dec_deg_cat": fval(r["dec_deg"], 0.0),
        }

    pool_a, pool_b = [], []
    for r in master_rows:
        if not is_true(r.get("has_parkes_s_name")):
            continue
        dist = fval(r.get("dist_pc"), 99999.0)
        if not (0.0 < dist <= 50.0):
            continue
        st = r["star"]
        cn = r.get("common_name") or ""
        if norm_name(st) in prior_names or (cn and norm_name(cn) in prior_names):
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

    pool_a.sort(key=lambda c: c["dist_pc"])
    pool_b.sort(key=lambda c: c["dist_pc"])
    print(f"[N27 Stage 0] Sub-ms Parkes pools (>600\" from N23): A_exo={len(pool_a)}, B_ruwe={len(pool_b)}", flush=True)

    accepted: list[dict] = []
    accepted_names: set[str] = set(prior_names)
    accepted_coords: list[tuple[str, float, float]] = list(prior_coords)
    rejected_log: list[dict] = []
    considered = 0

    for pool in (pool_a, pool_b):
        cur = 0
        while len(accepted) < TARGET_STARS and cur < len(pool):
            batch = pool[cur : cur + 10]
            cur += len(batch)
            considered += len(batch)
            with ThreadPoolExecutor(max_workers=4) as ex:
                results = list(ex.map(validate_parkes_subms_candidate, batch))
            for cand, res in zip(batch, results):
                if len(accepted) >= TARGET_STARS:
                    break
                if res is None:
                    rejected_log.append({"star": cand["star"], "cohort": cand["priority_cohort"], "reason": "NO_VALID_6SCAN_TIME_H5_CADENCE"})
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
                    f"  [N27 ACCEPTED #{len(accepted)}/{TARGET_STARS}] {res['star']} ({res['common_name']}, "
                    f"{res['priority_cohort']}, d={res['dist_pc']} pc, exo={res['n_exoplanets']}, ruwe={res['ruwe']:.2f}, "
                    f"host={res['primary_host']}, [{res['slab_f_lo_mhz']:.1f}-{res['slab_f_hi_mhz']:.1f} MHz])",
                    flush=True,
                )

    # Interleave blpd3 and blpd4 stars
    b3 = [c for c in accepted if "blpd3" in c["primary_host"]]
    b4 = [c for c in accepted if "blpd3" not in c["primary_host"]]
    interleaved: list[dict] = []
    i3 = i4 = 0
    while i3 < len(b3) or i4 < len(b4):
        if i3 < len(b3):
            interleaved.append(b3[i3]); i3 += 1
        if i4 < len(b4):
            interleaved.append(b4[i4]); i4 += 1
    accepted = interleaved

    min_pair_sep = min(
        ang_sep_arcsec(accepted[i]["ra_deg"], accepted[i]["dec_deg"], accepted[j]["ra_deg"], accepted[j]["dec_deg"])
        for i in range(len(accepted)) for j in range(i + 1, len(accepted))
    )
    remote_bytes_total = sum(s["remote_bytes"] for c in accepted for s in c["scans"])
    manifest = {
        "campaign": "SPOR_N27_PARKES_SOUTHERN_SUBMS_EXOPLANET_INFO_PULSE_SETI",
        "acquired_utc": datetime.now(timezone.utc).isoformat(),
        "telescope": "Parkes",
        "band": "S-band (10cm)",
        "stars_count": len(accepted),
        "remote_scans_count": sum(len(c["scans"]) for c in accepted),
        "remote_gib": round(remote_bytes_total / (1 << 30), 4),
        "exoplanet_hosts_count": sum(1 for c in accepted if int(c["n_exoplanets"]) > 0),
        "confirmed_exoplanets_total": sum(int(c["n_exoplanets"]) for c in accepted),
        "high_ruwe_ge_1p4_count": sum(1 for c in accepted if float(c["ruwe"]) >= 1.4),
        "blpd3_stars_count": len(b3),
        "blpd4_stars_count": len(b4),
        "min_beam_separation_arcsec": round(min_pair_sep, 2),
        "slice_spec": {"t_samples": SLICE_T, "c0": SLICE_C0, "c1": SLICE_C1, "raw_pixels_per_scan": SLICE_T * (SLICE_C1 - SLICE_C0)},
        "cadences": accepted,
    }
    (INP27 / "n27_parkes_subms_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    stage0_log = {
        "acquired_utc": manifest["acquired_utc"],
        "elapsed_s": round(time.time() - t0, 2),
        "candidates_considered": considered,
        "accepted_count": len(accepted),
        "remote_scans_count": manifest["remote_scans_count"],
        "remote_gib": manifest["remote_gib"],
        "exoplanet_hosts_count": manifest["exoplanet_hosts_count"],
        "confirmed_exoplanets_total": manifest["confirmed_exoplanets_total"],
        "high_ruwe_ge_1p4_count": manifest["high_ruwe_ge_1p4_count"],
        "blpd3_stars_count": len(b3),
        "blpd4_stars_count": len(b4),
        "min_beam_separation_arcsec": manifest["min_beam_separation_arcsec"],
        "rejected_sample": rejected_log[:20],
    }
    (INP27 / "stage0_parkes_subms_log.json").write_text(json.dumps(stage0_log, indent=2) + "\n", encoding="utf-8")
    print("[N27 Stage 0] DONE:", json.dumps(stage0_log, indent=2), flush=True)
    return 0 if len(accepted) == TARGET_STARS else 2


if __name__ == "__main__":
    raise SystemExit(main())
