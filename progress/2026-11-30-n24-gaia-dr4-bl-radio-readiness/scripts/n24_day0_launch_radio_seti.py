#!/usr/bin/env python3
"""Turnkey Day-Zero Radio-SETI Manifest Builder & Blind-Lock Validator for Spor N24.

Takes any ranked Gaia x BL target CSV (e.g. N24_DRYRUN_DR3_RANKED_TARGETS.csv
or N24_LIVE_DR4_RANKED_TARGETS.csv), selects strictly untouched & beam-independent
(>= 300 arcsec) targets, verifies live 6-scan ABACAD/SRSRSR HDF5 cadences via
HTTP HEAD 200 + Accept-Ranges: bytes + HDF5 chunk header inspection in RAM
(zero .h5/.npy files written to disk), and writes n24_verified_radio_manifest.json
with SHA-256 lock metadata ready for N22 G1-G4 and/or N23 P1-P4 execution.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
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
from datetime import datetime, timezone
from pathlib import Path

_orig_getaddrinfo = socket.getaddrinfo


def _ipv4_only(*a, **k):
    res = _orig_getaddrinfo(*a, **k)
    return [r for r in res if r[0] == socket.AF_INET] or res


socket.getaddrinfo = _ipv4_only

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
WS24 = ROOT / "analysis_workspace/work_n24_20261130_gaia_dr4_bl_radio_readiness"
LOOKUP_JSON = ROOT / "inputs_n24_20261130/n24_bl_master_lookup.json"
PYDEPS_N10 = ROOT / "analysis_workspace/work_n10_20261127_bl_radio_blindspot_abacad/pydeps"
if str(PYDEPS_N10) not in sys.path:
    sys.path.insert(0, str(PYDEPS_N10))

import hdf5plugin  # noqa: E402,F401
import h5py  # noqa: E402

BEAM_EXCLUSION_ARCSEC = 300.0


def norm_name(s: str) -> str:
    return re.sub(r"[^A-Z0-9.+]", "", str(s or "").upper())


def is_true(val) -> bool:
    return str(val).strip().lower() in ("true", "1", "yes")


def ang_sep_arcsec(ra1: float, dec1: float, ra2: float, dec2: float) -> float:
    r1, d1, r2, d2 = map(math.radians, (ra1, dec1, ra2, dec2))
    ca = math.sin(d1) * math.sin(d2) + math.cos(d1) * math.cos(d2) * math.cos(r1 - r2)
    return math.degrees(math.acos(max(-1.0, min(1.0, ca)))) * 3600.0


class KeepAliveRangeFile(io.RawIOBase):
    """Persistent HTTP/HTTPS Keep-Alive file-like reader for zero-disk HDF5 header inspection."""

    def __init__(self, url: str, timeout: int = 25) -> None:
        p = urllib.parse.urlparse(url)
        self.scheme = p.scheme or "https"
        self.host = p.netloc
        self.path = p.path + ("?" + p.query if p.query else "")
        self.timeout = timeout
        self.conn = self._make_conn()
        self.conn.request("HEAD", self.path, headers={"User-Agent": "SETIsearch-N24-Launcher/1.0"})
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
                    headers={"Range": f"bytes={lo}-{hi}", "User-Agent": "SETIsearch-N24-Launcher/1.0"},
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


def fetch_json(url: str, timeout: int = 20) -> dict:
    for att in range(1, 4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "SETIsearch-N24-Launcher/1.0"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read().decode("utf-8", "replace"))
        except Exception:
            if att == 3:
                return {"data": []}
            time.sleep(att)
    return {"data": []}


def head_check(url: str) -> tuple[bool, int]:
    p = urllib.parse.urlparse(url)
    for att in range(1, 3):
        conn = None
        try:
            conn = http.client.HTTPSConnection(p.netloc, timeout=18) if p.scheme == "https" else http.client.HTTPConnection(p.netloc, timeout=18)
            path = p.path + ("?" + p.query if p.query else "")
            conn.request("HEAD", path, headers={"User-Agent": "SETIsearch-N24-Launcher/1.0"})
            r = conn.getresponse()
            r.read()
            ok = (r.status == 200) and ("bytes" in str(r.getheader("Accept-Ranges") or "").lower())
            clen = int(r.getheader("Content-Length") or 0)
            return ok and clen > 10_000_000, clen
        except Exception:
            time.sleep(0.7 * att)
        finally:
            if conn is not None:
                try:
                    conn.close()
                except Exception:
                    pass
    return False, 0


def verify_cadence_mode(star_row: dict, want_mode: str, hint_cids: list[str] | None = None) -> dict | None:
    """Verify a live 6-scan ABACAD/SRSRSR HDF5 cadence via HTTP HEAD + HDF5 header read."""
    star = star_row["star"]
    qtgt = star_row.get("bl_query_target") or star
    queries = [qtgt]
    if is_true(star_row.get("has_parkes_s_name")) and not qtgt.upper().endswith("_S"):
        queries.append(f"{star}_S")

    suffixes = (".0000.h5", "_fine.h5") if want_mode == "fine" else (".0001.h5", "_time.h5")
    cids: list[str] = [c for c in (hint_cids or []) if c]
    if not cids:
        for q in queries:
            qf = fetch_json(f"https://seti.berkeley.edu/opendata/api/query-files?target={urllib.parse.quote(q)}&cadence=True")
            for x in qf.get("data", []):
                u = str(x.get("url") or "").lower()
                cu = str(x.get("cadence_url") or "")
                if u.endswith(suffixes) and cu:
                    cid = cu.rstrip("/").split("/")[-1]
                    if cid not in cids:
                        cids.append(cid)

    for cid in cids[:3]:
        cd = fetch_json(f"https://seti.berkeley.edu/opendata/api/get-cadence/{cid}")
        scans_raw = [x for x in cd.get("data", []) if str(x.get("url") or "").lower().endswith(suffixes)]
        scans_raw.sort(key=lambda x: float(x["mjd"]))
        if len(scans_raw) != 6:
            continue
        urls = [str(x["url"]) for x in scans_raw]
        if len(set(urls)) != 6:
            continue
        tgts = [norm_name(str(x.get("target") or "").replace("_S", "")) for x in scans_raw]
        hn = norm_name(star.replace("_S", ""))
        if not (tgts[0] == hn and tgts[2] == hn and tgts[4] == hn):
            continue
        if any(tgts[i] == hn for i in (1, 3, 5)):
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

        # Zero-disk HDF5 header & chunk verification via KeepAliveRangeFile on scan 0
        rf = KeepAliveRangeFile(urls[0])
        try:
            with h5py.File(rf, "r") as hf:
                ds = hf["data"]
                at = dict(ds.attrs)
                hdr = {
                    "shape": list(ds.shape),
                    "chunks": list(ds.chunks) if ds.chunks else None,
                    "fch1_mhz": float(at["fch1"]),
                    "foff_mhz": float(at["foff"]),
                    "tsamp_s": float(at["tsamp"]),
                    "header_range_bytes": int(rf.bytes_read),
                }
        except Exception:
            continue
        finally:
            rf.close()

        roles = ["A1", "B1", "A2", "C1", "A3", "D1"]
        return {
            "mode": want_mode,
            "cadence_id": cid,
            "telescope": str(scans_raw[0].get("telescope") or ""),
            "center_freq_mhz": float(scans_raw[0].get("center_freq") or 0.0),
            "total_remote_bytes": sum(head_sizes),
            "scan0_hdf5_header": hdr,
            "scans": [
                {
                    "role": roles[idx],
                    "on_off": "ON" if idx in (0, 2, 4) else "OFF",
                    "api_target": str(x.get("target") or ""),
                    "mjd": float(x["mjd"]),
                    "ra_deg": float(x["ra"]),
                    "dec_deg": float(x["decl"]),
                    "remote_bytes": head_sizes[idx],
                    "url": str(x["url"]),
                }
                for idx, x in enumerate(scans_raw)
            ],
        }
    return None


def main() -> int:
    ap = argparse.ArgumentParser(description="Spor N24 Day-Zero Radio-SETI Manifest Builder & Validator")
    ap.add_argument("--ranked-csv", required=True)
    ap.add_argument("--max-stars", type=int, default=10)
    ap.add_argument("--mode", choices=("fine", "subms", "dual"), default="dual")
    ap.add_argument("--preindex-csv", default="")
    ap.add_argument("--out-dir", required=True)
    args = ap.parse_args()

    t0 = time.time()
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    pre_map: dict[str, dict] = {}
    if args.preindex_csv:
        with Path(args.preindex_csv).open(encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                pre_map[r["star"]] = r

    lookup = json.loads(LOOKUP_JSON.read_text(encoding="utf-8"))
    accepted_coords: list[tuple[str, float, float]] = [
        (c["star"], float(c["ra_deg"]), float(c["dec_deg"])) for c in lookup["prior_radio_coords"]
    ]

    with Path(args.ranked_csv).open(encoding="utf-8") as fh:
        ranked = list(csv.DictReader(fh))

    untouched = [r for r in ranked if not is_true(r.get("covered_any_prior_radio"))]
    selected_cadences: list[dict] = []
    skipped_log: list[dict] = []

    for row in untouched:
        if len(selected_cadences) >= args.max_stars:
            break
        ra = float(row["ra_deg"])
        dec = float(row["dec_deg"])
        if any(ang_sep_arcsec(ra, dec, pra, pdec) < BEAM_EXCLUSION_ARCSEC for _, pra, pdec in accepted_coords):
            skipped_log.append({"star": row["star"], "reason": "BEAM_EXCLUSION_LT_300_ARCSEC"})
            continue

        pre = pre_map.get(row["star"])
        want_list = ["fine", "subms"] if args.mode == "dual" else [args.mode]
        verified_modes: list[dict] = []
        for wm in want_list:
            if pre is not None:
                cnt_key = "n_fine_h5" if wm == "fine" else "n_subms_h5"
                if int(pre.get(cnt_key) or 0) <= 0:
                    continue
                hcid = pre.get(f"{wm}_cadence_id") or ""
                vc = verify_cadence_mode(row, wm, hint_cids=[hcid] if hcid else None)
            else:
                vc = verify_cadence_mode(row, wm)
            if vc is not None:
                verified_modes.append(vc)

        if not verified_modes:
            skipped_log.append({"star": row["star"], "reason": f"NO_LIVE_HEAD_VERIFIED_{args.mode.upper()}_CADENCE"})
            continue

        accepted_coords.append((row["star"], ra, dec))
        selected_cadences.append({
            "star": row["star"],
            "common_name": row["common_name"],
            "priority_tier": row["priority_tier"],
            "day0_score": float(row["day0_score"]),
            "ra_deg": ra,
            "dec_deg": dec,
            "dist_pc": float(row["dist_pc"]) if row["dist_pc"] else None,
            "etz_now": is_true(row["etz_now"]),
            "etz_any_5kyr": is_true(row["etz_any_5kyr"]),
            "gaia_exoplanet_cand": is_true(row["gaia_exoplanet_cand"]),
            "nss_any": is_true(row["nss_any"]),
            "verified_modes": [m["mode"] for m in verified_modes],
            "cadences": verified_modes,
        })
        print(
            f"  [Launcher VERIFIED #{len(selected_cadences)}/{args.max_stars}] {row['star']} "
            f"({row['priority_tier']}, d={row['dist_pc']} pc) -> modes={[m['mode'] for m in verified_modes]}",
            flush=True,
        )

    # Check exact pairwise minimum beam separation among newly selected targets
    min_pair_sep = 999999.0
    for i in range(len(selected_cadences)):
        for j in range(i + 1, len(selected_cadences)):
            sep = ang_sep_arcsec(
                selected_cadences[i]["ra_deg"], selected_cadences[i]["dec_deg"],
                selected_cadences[j]["ra_deg"], selected_cadences[j]["dec_deg"],
            )
            if sep < min_pair_sep:
                min_pair_sep = sep

    manifest = {
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "elapsed_s": round(time.time() - t0, 2),
        "ranked_source_csv": str(args.ranked_csv),
        "requested_mode": args.mode,
        "verified_stars_count": len(selected_cadences),
        "verified_cadences_total": sum(len(s["cadences"]) for s in selected_cadences),
        "verified_scans_total": sum(len(c["scans"]) for s in selected_cadences for c in s["cadences"]),
        "total_remote_gib": round(sum(c["total_remote_bytes"] for s in selected_cadences for c in s["cadences"]) / (1024**3), 4),
        "min_new_pairwise_beam_sep_arcsec": round(min_pair_sep, 2) if len(selected_cadences) >= 2 else None,
        "ready_for_blind_seal": len(selected_cadences) >= 1,
        "skipped_count": len(skipped_log),
        "targets": selected_cadences,
    }
    man_path = out_dir / "n24_verified_radio_manifest.json"
    man_bytes = (json.dumps(manifest, indent=2) + "\n").encode("utf-8")
    man_path.write_bytes(man_bytes)
    lock_obj = {
        "sealed_utc": datetime.now(timezone.utc).isoformat(),
        "ready_for_blind_seal": manifest["ready_for_blind_seal"],
        "manifest_file": man_path.name,
        "manifest_sha256": hashlib.sha256(man_bytes).hexdigest(),
        "verified_stars_count": manifest["verified_stars_count"],
        "verified_scans_total": manifest["verified_scans_total"],
    }
    (out_dir / "n24_launch_lock_preview.json").write_text(json.dumps(lock_obj, indent=2) + "\n", encoding="utf-8")
    print(f"[N24 Launcher] DONE: {manifest['verified_stars_count']} stars, {manifest['verified_scans_total']} scans, {manifest['total_remote_gib']} GiB verified via HEAD+Range.", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
