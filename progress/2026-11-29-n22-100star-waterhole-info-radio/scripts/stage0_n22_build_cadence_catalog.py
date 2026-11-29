#!/usr/bin/env python3
"""Stage 0 for Spor N22: Discover and lock 67 untouched, beam-independent GBT L-band Water-Hole ABACAD cadences."""
from __future__ import annotations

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
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

_orig_getaddrinfo = socket.getaddrinfo
def _ipv4_only(*a, **k):
    res = _orig_getaddrinfo(*a, **k)
    return [r for r in res if r[0] == socket.AF_INET] or res
socket.getaddrinfo = _ipv4_only

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
WS = ROOT / "analysis_workspace/work_n22_20261129_100star_waterhole_info_radio"
INP = ROOT / "inputs_n22_20261129"
PYDEPS_N10 = ROOT / "analysis_workspace/work_n10_20261127_bl_radio_blindspot_abacad/pydeps"
if str(PYDEPS_N10) not in sys.path:
    sys.path.insert(0, str(PYDEPS_N10))

import hdf5plugin  # noqa: E402,F401
import h5py  # noqa: E402

TARGET_N22_STARS = 67
TARGET_WATERHOLE_MHZ = 1425.0
CHUNK_SIZE = 1048576
BEAM_EXCLUSION_ARCSEC = 300.0


def norm_name(s: str) -> str:
    return re.sub(r"[^A-Z0-9.+]", "", str(s or "").upper())


def ang_sep_arcsec(ra1: float, dec1: float, ra2: float, dec2: float) -> float:
    r1, d1, r2, d2 = map(math.radians, (ra1, dec1, ra2, dec2))
    cos_a = math.sin(d1) * math.sin(d2) + math.cos(d1) * math.cos(d2) * math.cos(r1 - r2)
    cos_a = max(-1.0, min(1.0, cos_a))
    return math.degrees(math.acos(cos_a)) * 3600.0


class KeepAliveRangeFile(io.RawIOBase):
    """Persistent HTTPS Keep-Alive file-like reader for HDF5 header verification."""
    def __init__(self, url: str) -> None:
        p = urllib.parse.urlparse(url)
        self.scheme = p.scheme or "https"
        self.host = p.netloc
        self.path = p.path
        self.conn = self._make_conn()
        self.conn.request("HEAD", self.path, headers={"User-Agent": "SETIsearch-N22-Stage0/1.0"})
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
        self.block_sz = 256 * 1024

    def _make_conn(self):
        if self.scheme == "http":
            return http.client.HTTPConnection(self.host, timeout=30)
        return http.client.HTTPSConnection(self.host, timeout=30)

    def readable(self) -> bool: return True
    def seekable(self) -> bool: return True
    def tell(self) -> int: return self.pos
    def seek(self, offset: int, whence: int = io.SEEK_SET) -> int:
        if whence == io.SEEK_SET: self.pos = offset
        elif whence == io.SEEK_CUR: self.pos += offset
        elif whence == io.SEEK_END: self.pos = self.size + offset
        return self.pos

    def _get(self, lo: int, hi: int) -> bytes:
        for att in range(1, 4):
            try:
                self.conn.request("GET", self.path, headers={"Range": f"bytes={lo}-{hi}", "User-Agent": "SETIsearch-N22-Stage0/1.0"})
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
            bidx = self.pos // self.block_sz
            boff = self.pos % self.block_sz
            if bidx not in self._cache:
                lo = bidx * self.block_sz
                hi = min(self.size - 1, lo + self.block_sz - 1)
                if len(self._cache) > 64:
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


def fetch_json(url: str, data: bytes | None = None, timeout: int = 25):
    for att in range(1, 4):
        try:
            req = urllib.request.Request(url, data=data, headers={"User-Agent": "SETIsearch-N22-Stage0/1.0"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception:
            if att == 3:
                raise
            time.sleep(att)


def head_check(url: str) -> tuple[bool, int]:
    p = urllib.parse.urlparse(url)
    for att in range(1, 4):
        conn = None
        try:
            conn = http.client.HTTPSConnection(p.netloc, timeout=20) if p.scheme == "https" else http.client.HTTPConnection(p.netloc, timeout=20)
            conn.request("HEAD", p.path, headers={"User-Agent": "SETIsearch-N22-Stage0/1.0"})
            r = conn.getresponse()
            r.read()
            ok = (r.status == 200) and ("bytes" in str(r.getheader("Accept-Ranges") or "").lower())
            clen = int(r.getheader("Content-Length") or 0)
            return ok and clen >= 1_000_000_000, clen
        except Exception:
            if att == 3:
                return False, 0
            time.sleep(att)
        finally:
            if conn is not None:
                try:
                    conn.close()
                except Exception:
                    pass
    return False, 0


def load_prior_waterhole_stars() -> tuple[set[str], list[tuple[str, float, float]]]:
    prior_names: set[str] = set()
    prior_coords: list[tuple[str, float, float]] = []
    for mp in [
        ROOT / "inputs_n11a_20261128/n11a_waterhole_manifest.json",
        ROOT / "inputs_n13_20261128/n13_waterhole_manifest.json",
    ]:
        man = json.loads(mp.read_text(encoding="utf-8"))
        for c in man["cadences"]:
            nm = str(c.get("target") or c.get("master_star") or "")
            prior_names.add(norm_name(nm))
            if c.get("common_name"):
                prior_names.add(norm_name(str(c["common_name"])))
            s0 = c["scans"][0]
            if s0.get("api_target"):
                prior_names.add(norm_name(str(s0["api_target"])))
            prior_coords.append((nm, float(s0["ra_deg"]), float(s0["dec_deg"])))
    return prior_names, prior_coords


def validate_candidate(cand: dict) -> dict | None:
    hip = cand["target"]
    hn = norm_name(hip)
    try:
        qf = fetch_json(f"http://seti.berkeley.edu/opendata/api/query-files?target={urllib.parse.quote(hip)}&cadence=True", timeout=20)
        cids: list[str] = []
        for x in qf.get("data", []):
            if str(x.get("telescope", "")).upper() != "GBT":
                continue
            u = str(x.get("url", ""))
            cf = float(x.get("center_freq") or 0)
            cu = str(x.get("cadence_url") or "")
            if u.endswith(".0000.h5") and 1300.0 <= cf <= 1700.0 and cu:
                cid = cu.rstrip("/").split("/")[-1]
                if cid not in cids:
                    cids.append(cid)
        if not cids:
            return None

        for cid in cids[:8]:
            cd = fetch_json(f"http://seti.berkeley.edu/opendata/api/get-cadence/{cid}", timeout=20)
            scans_raw = [
                x for x in cd.get("data", [])
                if str(x.get("url", "")).endswith(".0000.h5") and 1300.0 <= float(x.get("center_freq") or 0) <= 1700.0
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
            if len(set(urls)) != 6 or any("bldata.berkeley.edu" not in u for u in urls):
                continue

            # HEAD check all 6 scans
            head_ok = True
            head_sizes = []
            for u in urls:
                ok_h, clen = head_check(u)
                if not ok_h:
                    head_ok = False
                    break
                head_sizes.append(clen)
            if not head_ok:
                continue

            # Verify HDF5 header + Water-Hole 1425 MHz coverage on scan 0 (read <1 MB)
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
                f_min_scan = min(fch1, fch1 + foff * (nchans - 1))
                f_max_scan = max(fch1, fch1 + foff * (nchans - 1))
                if not (f_min_scan <= TARGET_WATERHOLE_MHZ - 1.5 and TARGET_WATERHOLE_MHZ + 1.5 <= f_max_scan):
                    continue
                idx_app = int(round((TARGET_WATERHOLE_MHZ - fch1) / foff))
                c0 = (idx_app // CHUNK_SIZE) * CHUNK_SIZE
                c1 = c0 + CHUNK_SIZE
                if c0 < 0 or c1 > nchans:
                    continue
                f_a = fch1 + foff * c0
                f_b = fch1 + foff * (c1 - 1)
                f_lo, f_hi = min(f_a, f_b), max(f_a, f_b)
                if not (f_lo <= TARGET_WATERHOLE_MHZ <= f_hi):
                    continue
            except Exception:
                continue
            finally:
                rf.close()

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
            on_ra = float(scan_objs[0]["ra_deg"])
            on_dec = float(scan_objs[0]["dec_deg"])
            return {
                **cand,
                "cadence_id": cid,
                "ra_deg": round(on_ra, 6),
                "dec_deg": round(on_dec, 6),
                "chunk_c0": c0,
                "chunk_c1": c1,
                "slab_f_lo_mhz": round(f_lo, 6),
                "slab_f_hi_mhz": round(f_hi, 6),
                "foff_mhz": foff,
                "tsamp_s": tsamp,
                "n_time": n_t,
                "scans": scan_objs,
            }
        return None
    except Exception:
        return None


def main() -> int:
    t0 = time.time()
    INP.mkdir(parents=True, exist_ok=True)
    prior_names, prior_coords = load_prior_waterhole_stars()
    print(f"[N22 Stage 0] Loaded {len(prior_coords)} prior N11A+N13 beam coordinates.", flush=True)

    bl_tgts_raw = fetch_json("http://seti.berkeley.edu/opendata/api/list-targets?telescope=GBT", timeout=25)
    bl_tgts = {norm_name(t): t for t in bl_tgts_raw}
    print(f"[N22 Stage 0] BL GBT catalog size: {len(bl_tgts)} targets.", flush=True)

    # Pool A: Confirmed NASA Exoplanet Hosts
    adql_exo = "SELECT hostname, hip_name, sy_dist, ra, dec, sy_pnum, st_spectype, st_teff FROM pscomppars WHERE hip_name IS NOT NULL AND sy_dist IS NOT NULL AND dec >= -38 ORDER BY sy_dist ASC"
    exo_rows = fetch_json("https://exoplanetarchive.ipac.caltech.edu/TAP/sync?" + urllib.parse.urlencode({"query": adql_exo, "format": "json"}), timeout=35)
    pool_a: list[dict] = []
    seen_cand: set[str] = set()
    for r in exo_rows:
        hn = norm_name(r.get("hip_name", ""))
        if hn in bl_tgts and hn not in seen_cand:
            seen_cand.add(hn)
            pool_a.append({
                "target": bl_tgts[hn],
                "common_name": str(r.get("hostname") or bl_tgts[hn]),
                "sp_type": str(r.get("st_spectype") or "Unknown"),
                "dist_pc": round(float(r["sy_dist"]), 4),
                "n_exoplanets": int(r.get("sy_pnum") or 1),
                "cat_ra_deg": float(r["ra"]),
                "cat_dec_deg": float(r["dec"]),
                "pool": "POOL_A_EXOPLANET_HOST",
            })
    print(f"[N22 Stage 0] Pool A (Exoplanet Hosts in BL GBT): {len(pool_a)}", flush=True)

    # Pool B: Nearest < 30 pc Hipparcos stars in SIMBAD
    adql_sim = "SELECT TOP 3000 ident.id, basic.main_id, basic.ra, basic.dec, basic.plx_value, basic.sp_type FROM basic JOIN ident ON basic.oid = ident.oidref WHERE basic.plx_value >= 33.333 AND basic.dec >= -38 AND ident.id LIKE 'HIP %' ORDER BY plx_value DESC"
    sim_data = urllib.parse.urlencode({"request": "doQuery", "lang": "adql", "format": "json", "query": adql_sim}).encode()
    sim_res = fetch_json("https://simbad.cfa.harvard.edu/simbad/sim-tap/sync", data=sim_data, timeout=35)
    pool_b: list[dict] = []
    for row in sim_res.get("data", []):
        hip_raw, main_id, ra, dec, plx, spt = row
        hn = norm_name(hip_raw)
        if hn in bl_tgts and hn not in seen_cand and plx and float(plx) > 0 and ra is not None and dec is not None:
            seen_cand.add(hn)
            pool_b.append({
                "target": bl_tgts[hn],
                "common_name": str(main_id or bl_tgts[hn]).strip(),
                "sp_type": str(spt or "Unknown").strip() or "Unknown",
                "dist_pc": round(1000.0 / float(plx), 4),
                "n_exoplanets": 0,
                "cat_ra_deg": float(ra),
                "cat_dec_deg": float(dec),
                "pool": "POOL_B_NEARBY_30PC",
            })
    pool_b.sort(key=lambda c: c["dist_pc"])
    print(f"[N22 Stage 0] Pool B (Nearby <30pc non-host HIP in BL GBT): {len(pool_b)}", flush=True)

    # Pre-filter candidates vs 33 prior stars by name & angular separation before querying BL API
    def is_pre_independent(cand: dict) -> bool:
        if norm_name(cand["target"]) in prior_names or norm_name(cand["common_name"]) in prior_names:
            return False
        for _, pra, pdec in prior_coords:
            if ang_sep_arcsec(cand["cat_ra_deg"], cand["cat_dec_deg"], pra, pdec) < BEAM_EXCLUSION_ARCSEC:
                return False
        return True

    candidates = [c for c in (pool_a + pool_b) if is_pre_independent(c)]
    print(f"[N22 Stage 0] Candidates after prior-33 exclusion: {len(candidates)}", flush=True)

    accepted: list[dict] = []
    accepted_names: set[str] = set(prior_names)
    accepted_coords: list[tuple[str, float, float]] = list(prior_coords)
    rejected_log: list[dict] = []

    batch_size = 45
    cursor = 0
    while len(accepted) < TARGET_N22_STARS and cursor < len(candidates):
        batch = candidates[cursor : cursor + batch_size]
        cursor += len(batch)
        with ThreadPoolExecutor(max_workers=10) as ex:
            results = list(ex.map(validate_candidate, batch))
        for cand, res in zip(batch, results):
            if len(accepted) >= TARGET_N22_STARS:
                break
            if res is None:
                rejected_log.append({"target": cand["target"], "reason": "NO_VALID_6SCAN_1425MHZ_ABACAD_CADENCE"})
                continue
            rn = norm_name(res["target"])
            cn = norm_name(res["common_name"])
            if rn in accepted_names or cn in accepted_names:
                rejected_log.append({"target": res["target"], "reason": "DUPLICATE_NAME"})
                continue
            min_sep = min(ang_sep_arcsec(res["ra_deg"], res["dec_deg"], pra, pdec) for _, pra, pdec in accepted_coords)
            if min_sep < BEAM_EXCLUSION_ARCSEC:
                rejected_log.append({"target": res["target"], "reason": f"WITHIN_BEAM_{min_sep:.1f}_ARCSEC"})
                continue
            res["min_sep_prior_or_peer_arcsec"] = round(min_sep, 2)
            accepted.append(res)
            accepted_names.add(rn)
            accepted_names.add(cn)
            accepted_coords.append((res["target"], res["ra_deg"], res["dec_deg"]))
        print(f"  [Batch cursor={cursor}/{len(candidates)}] Accepted={len(accepted)}/{TARGET_N22_STARS} (hosts={sum(1 for a in accepted if a['n_exoplanets']>0)})", flush=True)

    if len(accepted) != TARGET_N22_STARS:
        raise RuntimeError(f"Only found {len(accepted)}/{TARGET_N22_STARS} valid beam-independent cadences!")

    # Final strict pairwise check across all 33 prior + 67 new
    all_coords = prior_coords + [(a["target"], a["ra_deg"], a["dec_deg"]) for a in accepted]
    min_pair = 1e9
    for i in range(len(all_coords)):
        for j in range(i + 1, len(all_coords)):
            if i < len(prior_coords) and j < len(prior_coords):
                continue
            s = ang_sep_arcsec(all_coords[i][1], all_coords[i][2], all_coords[j][1], all_coords[j][2])
            if s < min_pair:
                min_pair = s
    if min_pair < BEAM_EXCLUSION_ARCSEC:
        raise RuntimeError(f"Beam independence violated! min_pair={min_pair:.2f} arcsec")

    total_remote_bytes = sum(s["remote_bytes"] for a in accepted for s in a["scans"])
    manifest = {
        "campaign": "SPOR_N22_100STAR_WATERHOLE_MODULATED_INFO_RADIO_SETI",
        "acquired_utc": datetime.now(timezone.utc).isoformat(),
        "new_stars_count": len(accepted),
        "prior_waterhole_stars_count": len(prior_coords),
        "unified_stars_count": len(accepted) + len(prior_coords),
        "remote_scans_count": len(accepted) * 6,
        "remote_tib": round(total_remote_bytes / (1 << 40), 4),
        "exoplanet_hosts_count": sum(1 for a in accepted if a["n_exoplanets"] > 0),
        "min_beam_separation_arcsec": round(min_pair, 2),
        "cadences": accepted,
    }
    (INP / "n22_cadence_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    (INP / "stage0_catalog_log.json").write_text(json.dumps({
        "elapsed_s": round(time.time() - t0, 2),
        "accepted_count": len(accepted),
        "exoplanet_hosts_count": manifest["exoplanet_hosts_count"],
        "min_beam_separation_arcsec": manifest["min_beam_separation_arcsec"],
        "rejected_sample": rejected_log[:100],
        "rejected_total": len(rejected_log),
    }, indent=2), encoding="utf-8")
    print(
        f"[N22 Stage 0] DONE in {time.time()-t0:.1f}s: {len(accepted)} stars / {len(accepted)*6} scans "
        f"({manifest['remote_tib']:.3f} TiB raw, {manifest['exoplanet_hosts_count']} Exoplanet Hosts, "
        f"min_sep={manifest['min_beam_separation_arcsec']:.1f}\").",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
