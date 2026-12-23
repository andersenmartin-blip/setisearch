#!/usr/bin/env python3
"""Spor N58 Stage 0: Build 2-Candidate Deep Radio-Forensics Manifest (R1-R6).

100% Radio-Only, 100% RAM-Only HTTP/HTTPS verification; zero HDF5 disk files.
Targets: TIC199444169 (TOI-1410, GBT_L), TIC441738827 (TOI-2084, GBT_L)
preserved UNRESOLVED_ETI_CANDIDATE from Spor N57.
"""
from __future__ import annotations

import os
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")

import csv
import json
import math
import re
import socket
import ssl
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
INP48 = ROOT / "inputs_n48_20261212"
WS57 = ROOT / "analysis_workspace/work_n57_20261220_1000star_205b_subms_all4bands_exo500_radio"
INP57 = ROOT / "inputs_n57_20261220"
WS58 = ROOT / "analysis_workspace/work_n58_20261223_2cand_1000star_subms_deep_radio_forensics"
INP58 = ROOT / "inputs_n58_20261223"
INP58.mkdir(parents=True, exist_ok=True)

CANDIDATES = ["TIC199444169", "TIC441738827"]

CANDIDATE_TRIG_SPECS = {
    "TIC199444169": {
        "triggered_channels": ["P2_DISPERSED_ANTIDISPERSED_PULSE"],
        "f_cand_mhz": 1876.6479,
        "dm_cand": 248.53,
        "node_hi": "blc01_blp01",
        "node_lo": "blc02_blp02",
        "session_base": "https://bldata.berkeley.edu/pipeline/AGBT24B_999_11/",
    },
    "TIC441738827": {
        "triggered_channels": ["P2_DISPERSED_ANTIDISPERSED_PULSE"],
        "f_cand_mhz": 1876.6479,
        "dm_cand": 65.09,
        "node_hi": "blc41_blp01",
        "node_lo": "blc42_blp02",
        "session_base": "https://bldata.berkeley.edu/pipeline/AGBT23A_999_14/",
    },
}

SSL_CTX = ssl.create_default_context()


def ang_sep_deg(ra1: float, dec1: float, ra2: float, dec2: float) -> float:
    r1, d1, r2, d2 = map(math.radians, (ra1, dec1, ra2, dec2))
    c = math.sin(d1) * math.sin(d2) + math.cos(d1) * math.cos(d2) * math.cos(r1 - r2)
    return math.degrees(math.acos(max(-1.0, min(1.0, c))))


def http_head_ok(url: str) -> tuple[bool, int]:
    for att in range(1, 5):
        try:
            req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "SETIsearch-N58/1.0"})
            with urllib.request.urlopen(req, timeout=20, context=SSL_CTX) as resp:
                if resp.status in (200, 206):
                    cl = int(resp.headers.get("Content-Length") or 0)
                    return True, cl
        except Exception:
            time.sleep(0.5 * att)
    return False, 0


def fetch_dir_h5(url: str) -> list[str]:
    for att in range(1, 5):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "SETIsearch-N58/1.0"})
            with urllib.request.urlopen(req, timeout=25, context=SSL_CTX) as resp:
                html = resp.read().decode("utf-8", "ignore")
            return re.findall(r'href="([^"]+\.h5)"', html)
        except Exception:
            time.sleep(0.5 * att)
    return []


def build_peer_lo_url(url_hi: str, node_hi: str, node_lo: str) -> str:
    hi_prefix = node_hi.split("_")[0]
    lo_prefix = node_lo.split("_")[0]
    u = url_hi.replace(f"/{node_hi}/", f"/{node_lo}/")
    parts = u.rsplit("/", 1)
    fname = parts[1]
    if fname.startswith(hi_prefix + "_"):
        fname = lo_prefix + "_" + fname[len(hi_prefix) + 1 :]
    return parts[0] + "/" + fname


def parse_target_from_h5(fname: str) -> tuple[str, str]:
    m = re.match(r"blc\d+_guppi_(\d+)_\d+_(.+?)_\d+\.rawspec\.\d+\.h5$", fname)
    if m:
        return m.group(1), urllib.parse.unquote(m.group(2))
    return "", fname


def main() -> int:
    t0 = time.time()
    man57 = json.loads((INP57 / "n57_170star_1000subms_lscx_exo_manifest.json").read_text(encoding="utf-8"))
    man48 = json.loads((INP48 / "n48_100star_500subms_exo_cx_manifest.json").read_text(encoding="utf-8"))
    cad57_by_star = {c["star"]: c for c in man57["cadences"]}
    all_peer_cads = man57["cadences"] + man48["cadences"]

    with (WS57 / "results/N57_STAGE2_TRIGGERS.csv").open("r", encoding="utf-8", newline="") as fh:
        n57_triggers = list(csv.DictReader(fh))

    cand_entries: list[dict] = []
    same_session_total = 0
    sibling_total = 0
    head_checks = 0

    for star in CANDIDATES:
        cad = cad57_by_star[star]
        spec = CANDIDATE_TRIG_SPECS[star]
        excl_targets = {star, cad.get("bl_query_target", star), cad.get("common_name", "")}
        for sc in cad["scans"]:
            excl_targets.add(sc.get("target", ""))

        scans_enriched = []
        for sc in cad["scans"]:
            u_hi_01 = sc["url_hi"]
            u_lo_01 = sc["url_lo"]
            u_hi_02 = u_hi_01.replace(".0001.h5", ".0002.h5")
            u_lo_02 = u_lo_01.replace(".0001.h5", ".0002.h5")
            u_hi_00 = u_hi_01.replace(".0001.h5", ".0000.h5")
            u_lo_00 = u_lo_01.replace(".0001.h5", ".0000.h5")

            ok_01_hi, b_01_hi = http_head_ok(u_hi_01)
            ok_01_lo, b_01_lo = http_head_ok(u_lo_01)
            ok_02_hi, b_02_hi = http_head_ok(u_hi_02)
            ok_02_lo, b_02_lo = http_head_ok(u_lo_02)
            ok_00_hi, _ = http_head_ok(u_hi_00)
            ok_00_lo, _ = http_head_ok(u_lo_00)
            head_checks += 6
            assert ok_01_hi and ok_01_lo and ok_02_hi and ok_02_lo, f"Missing .0001 or .0002 on {star} {sc['role']}"
            sibling_total += 2 if (ok_00_hi and ok_00_lo) else 1

            scans_enriched.append({
                **sc,
                "url_hi_0002": u_hi_02,
                "url_lo_0002": u_lo_02,
                "url_hi_0000": u_hi_00 if ok_00_hi else "",
                "url_lo_0000": u_lo_00 if ok_00_lo else "",
                "bytes_0001": b_01_hi + b_01_lo,
                "bytes_0002": b_02_hi + b_02_lo,
            })

        # Scrape same-session directory and select 10 distinct target peer scans
        dir_url = spec["session_base"] + spec["node_hi"] + "/"
        h5_list = [f for f in fetch_dir_h5(dir_url) if f.endswith(".0001.h5")]
        seen_peer_targets = set(excl_targets)
        star_pref: list[tuple[str, str, str]] = []
        other_pref: list[tuple[str, str, str]] = []
        for fn in h5_list:
            mjd_s, tgt = parse_target_from_h5(fn)
            if tgt in seen_peer_targets or "CAL" in tgt.upper():
                continue
            item = (fn, mjd_s, tgt)
            if re.match(r"^(HIP|TIC|GJ|LHS|HD|HR|BD|PSR|3C)", tgt):
                if tgt.startswith(("HIP", "TIC", "GJ", "LHS", "HD")):
                    star_pref.append(item)
                else:
                    other_pref.append(item)
            else:
                other_pref.append(item)

        def _spread(lst: list[tuple[str, str, str]], want: int) -> list[tuple[str, str, str]]:
            if len(lst) <= want:
                return lst
            step = len(lst) / float(want)
            return [lst[int(i * step)] for i in range(want)]

        want_same = 10
        pool = _spread(star_pref, 24) + _spread(other_pref, 16)
        same_peers: list[dict] = []
        for fn, mjd_s, tgt in pool:
            if tgt in seen_peer_targets:
                continue
            u_hi = dir_url + fn
            u_lo = build_peer_lo_url(u_hi, spec["node_hi"], spec["node_lo"])
            ok1, b1 = http_head_ok(u_hi)
            ok2, b2 = http_head_ok(u_lo)
            head_checks += 2
            if not (ok1 and ok2):
                continue
            seen_peer_targets.add(tgt)
            same_peers.append({
                "peer_id": f"{star}_SESS_{len(same_peers)+1}",
                "target": tgt,
                "mjd_int": int(mjd_s) if mjd_s.isdigit() else 0,
                "layout": "PER_NODE_PAIR_2X512",
                "url_hi": u_hi,
                "url_lo": u_lo,
                "slice_t": 32768,
                "slice_c0": 0,
                "slice_c1": 512,
                "remote_bytes": b1 + b2,
                "band_family": cad["band_family"],
            })
            if len(same_peers) == want_same:
                break
        assert len(same_peers) == want_same, f"Expected {want_same} same-session peers for {star}, got {len(same_peers)}"
        same_session_total += len(same_peers)

        # Cross-sky independent peers (>= 10 deg away, different session, GBT_L + covering 1876.6479 MHz)
        ra0, dec0 = float(cad["ra_deg"]), float(cad["dec_deg"])
        sess_prefix = str(cad["cadence_id"]).rsplit("_", 1)[0]
        cross_peers: list[dict] = []
        seen_cross_stars = set(CANDIDATES)
        for c in all_peer_cads:
            ost = c["star"]
            if ost in seen_cross_stars or c["band_family"] != "GBT_L":
                continue
            if str(c["cadence_id"]).rsplit("_", 1)[0] == sess_prefix:
                continue
            if not (float(c["f_lo_mhz"]) <= spec["f_cand_mhz"] <= float(c["f_hi_mhz"])):
                continue
            sep = ang_sep_deg(ra0, dec0, float(c["ra_deg"]), float(c["dec_deg"]))
            if sep < 10.0:
                continue
            sc0 = c["scans"][0]  # ON A1 scan
            ok1, _ = http_head_ok(sc0.get("url_hi", ""))
            ok2, _ = http_head_ok(sc0.get("url_lo", ""))
            head_checks += 2
            if not (ok1 and ok2):
                continue
            seen_cross_stars.add(ost)
            cross_peers.append({
                "peer_id": f"{ost}_A1",
                "star": ost,
                "cadence_id": c["cadence_id"],
                "sep_deg": round(sep, 3),
                "ra_deg": c["ra_deg"],
                "dec_deg": c["dec_deg"],
                "f_lo_mhz": c["f_lo_mhz"],
                "f_hi_mhz": c["f_hi_mhz"],
                "band_family": c["band_family"],
                "layout": sc0["layout"],
                "url_hi": sc0.get("url_hi", ""),
                "url_lo": sc0.get("url_lo", ""),
                "url": sc0.get("url", ""),
                "slice_t": int(sc0.get("slice_t", 32768)),
                "slice_c0": int(sc0.get("slice_c0", 0)),
                "slice_c1": int(sc0.get("slice_c1", 512)),
            })
            if len(cross_peers) == 10:
                break
        assert len(cross_peers) == 10, f"Expected 10 cross-sky peers for {star}, got {len(cross_peers)}"

        cand_triggers = [t for t in n57_triggers if t["star"] == star]
        cand_entries.append({
            "star": star,
            "common_name": cad["common_name"],
            "band_family": cad["band_family"],
            "telescope": cad["telescope"],
            "cadence_id": cad["cadence_id"],
            "ra_deg": cad["ra_deg"],
            "dec_deg": cad["dec_deg"],
            "dist_pc": cad["dist_pc"],
            "is_exoplanet_host": cad["is_exoplanet_host"],
            "n_exoplanets": cad["n_exoplanets"],
            "layout": cad["layout"],
            "f_lo_mhz": cad["f_lo_mhz"],
            "f_hi_mhz": cad["f_hi_mhz"],
            "slice_t": cad["slice_t"],
            "slice_c0": cad["slice_c0"],
            "slice_c1": cad["slice_c1"],
            "tsamp_s": cad["tsamp_s"],
            "foff_mhz": cad["foff_mhz"],
            "triggered_channels": spec["triggered_channels"],
            "f_cand_mhz": spec["f_cand_mhz"],
            "dm_cand": spec["dm_cand"],
            "node_hi": spec["node_hi"],
            "node_lo": spec["node_lo"],
            "n57_triggers": cand_triggers,
            "scans": scans_enriched,
            "same_session_peers": same_peers,
            "cross_sky_peers": cross_peers,
        })
        print(
            f"[Stage0 N58] {star:14s} ({cad['band_family']}) triggers={len(cand_triggers)} "
            f"same_session={len(same_peers)} cross_sky={len(cross_peers)}",
            flush=True,
        )

    # Clean noise templates for R6 calibration (3 verified cleanest N57 OFF scans across L/S/C)
    noise_templates = {
        "GBT_L": cad57_by_star["TIC287256467"]["scans"][3],  # C1 OFF (rfi=54.49%, 33 valid bands, all <5.5σ)
        "GBT_S": cad57_by_star["TIC129979528"]["scans"][3],  # C1 OFF (rfi=1.27%, 63 valid bands, all <5.8σ)
        "GBT_C": cad57_by_star["TIC229747848"]["scans"][1],  # B1 OFF (rfi=0.00%, 64 valid bands, all <5.7σ)
    }

    manifest = {
        "schema": "SPOR_N58_2CAND_FORENSIC_MANIFEST_V1",
        "campaign": "SPOR_N58_2CAND_1000STAR_SUBMS_DEEP_RADIO_FORENSICS",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "candidates_count": len(cand_entries),
        "same_session_peers_total": same_session_total,
        "cross_sky_peers_total": sum(len(c["cross_sky_peers"]) for c in cand_entries),
        "candidates": cand_entries,
        "noise_templates": noise_templates,
    }
    man_p = INP58 / "n58_2cand_forensic_manifest.json"
    man_p.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    log = {
        "created_utc": manifest["created_utc"],
        "elapsed_s": round(time.time() - t0, 2),
        "candidates_count": len(cand_entries),
        "candidate_stars": CANDIDATES,
        "candidate_scans_total": sum(len(c["scans"]) for c in cand_entries),
        "same_session_peers_total": same_session_total,
        "cross_sky_peers_total": manifest["cross_sky_peers_total"],
        "http_head_checks": head_checks,
        "sibling_sets_verified": sibling_total,
        "errors": 0,
    }
    (INP58 / "stage0_n58_log.json").write_text(json.dumps(log, indent=2) + "\n", encoding="utf-8")
    print(
        f"[N58 Stage 0 DONE] cands={len(cand_entries)} scans={log['candidate_scans_total']} "
        f"peers_same={same_session_total} peers_cross={manifest['cross_sky_peers_total']} in {log['elapsed_s']}s"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
