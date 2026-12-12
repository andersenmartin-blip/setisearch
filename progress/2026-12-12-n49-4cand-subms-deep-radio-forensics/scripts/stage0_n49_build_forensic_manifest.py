#!/usr/bin/env python3
"""Spor N49 Stage 0: Build 4-Candidate Deep Radio-Forensics Manifest (R1-R6).

100% Radio-Only, 100% RAM-Only HTTP/HTTPS verification; zero HDF5 disk files.
Targets: HIP7339 (GBT_X), TIC239332587 (GBT_X), LHS1140 (GBT_L), TIC21832928 (GBT_S).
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
WS48 = ROOT / "analysis_workspace/work_n48_20261212_500star_100b_subms_exo_sub1pct_cx_radio"
INP48 = ROOT / "inputs_n48_20261212"
WS49 = ROOT / "analysis_workspace/work_n49_20261212_4cand_subms_deep_radio_forensics"
INP49 = ROOT / "inputs_n49_20261212"
INP49.mkdir(parents=True, exist_ok=True)

CANDIDATES = ["HIP7339", "TIC239332587", "LHS1140", "TIC21832928"]

CANDIDATE_TRIG_SPECS = {
    "HIP7339": {
        "triggered_channels": ["P2_DISPERSED_ANTIDISPERSED_PULSE", "P3_SUBBAND_DIGITAL_PACKET"],
        "f_cand_mhz": 11975.28,
        "dm_cand": 18055.10,
        "node_hi": "blc42_blp02",
        "node_lo": "blc43_blp03",
        "session_base": "https://bldata.berkeley.edu/pipeline/AGBT23A_999_46/",
    },
    "TIC239332587": {
        "triggered_channels": ["P2_DISPERSED_ANTIDISPERSED_PULSE", "P3_SUBBAND_DIGITAL_PACKET", "P4_NONPERIODIC_CODED_PPM_TRAIN"],
        "f_cand_mhz": 11975.28,
        "dm_cand": 6018.37,
        "node_hi": "blc22_blp02",
        "node_lo": "blc23_blp03",
        "session_base": "https://bldata.berkeley.edu/pipeline/AGBT25B_999_32/",
    },
    "LHS1140": {
        "triggered_channels": ["P4_NONPERIODIC_CODED_PPM_TRAIN"],
        "f_cand_mhz": 1876.65,
        "dm_cand": -23.67,
        "node_hi": "blc41_blp01",
        "node_lo": "blc42_blp02",
        "session_base": "https://bldata.berkeley.edu/pipeline/AGBT22B_999_45/",
    },
    "TIC21832928": {
        "triggered_channels": ["P3_SUBBAND_DIGITAL_PACKET"],
        "f_cand_mhz": 3113.56,
        "dm_cand": 0.0,
        "node_hi": "blc40_blp00",
        "node_lo": "blc41_blp01",
        "session_base": "https://bldata.berkeley.edu/pipeline/AGBT23A_999_01/",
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
            req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "SETIsearch-N49/1.0"})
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
            req = urllib.request.Request(url, headers={"User-Agent": "SETIsearch-N49/1.0"})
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
    # e.g. blc42_guppi_60241_15496_HIP7339_0062.rawspec.0001.h5
    m = re.match(r"blc\d+_guppi_(\d+)_\d+_(.+?)_\d+\.rawspec\.\d+\.h5$", fname)
    if m:
        return m.group(1), urllib.parse.unquote(m.group(2))
    return "", fname


def main() -> int:
    t0 = time.time()
    man48 = json.loads((INP48 / "n48_100star_500subms_exo_cx_manifest.json").read_text(encoding="utf-8"))
    cad48_by_star = {c["star"]: c for c in man48["cadences"]}

    # Read Stage 2 triggers from N48
    with (WS48 / "results/N48_STAGE2_TRIGGERS.csv").open("r", encoding="utf-8", newline="") as fh:
        n48_triggers = list(csv.DictReader(fh))

    # Candidate cadences + .0002 / .0000 siblings + same-session peers
    cand_entries: list[dict] = []
    same_session_total = 0
    sibling_total = 0
    head_checks = 0

    for star in CANDIDATES:
        cad = cad48_by_star[star]
        spec = CANDIDATE_TRIG_SPECS[star]
        excl_targets = {star, cad.get("bl_query_target", star)}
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

        # Scrape same-session directory and select 6 distinct stellar/target peer scans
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

        # Spread selections across session file list for temporal diversity
        def _spread(lst: list[tuple[str, str, str]], want: int) -> list[tuple[str, str, str]]:
            if len(lst) <= want:
                return lst
            step = len(lst) / float(want)
            return [lst[int(i * step)] for i in range(want)]

        want_same = 10 if cad["band_family"] == "GBT_S" else 6
        pool = _spread(star_pref, 18) + _spread(other_pref, 12)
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

        # Cross-sky independent peers from N48 (plus extra same/cross-session if S-band has < 10 in N48)
        ra0, dec0 = float(cad["ra_deg"]), float(cad["dec_deg"])
        cross_peers: list[dict] = []
        for c in man48["cadences"]:
            ost = c["star"]
            if ost in CANDIDATES or c["band_family"] != cad["band_family"]:
                continue
            # Require frequency coverage matching trigger when P3 trigger present
            if "P3_SUBBAND_DIGITAL_PACKET" in spec["triggered_channels"]:
                if not (float(c["f_lo_mhz"]) <= spec["f_cand_mhz"] <= float(c["f_hi_mhz"])):
                    continue
            sep = ang_sep_deg(ra0, dec0, float(c["ra_deg"]), float(c["dec_deg"]))
            if sep < 10.0:
                continue
            sc0 = c["scans"][0]  # ON A1 scan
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

        # Strictly match identical telescope + band_family + trigger frequency coverage (zero cross-band fakes)
        # Note: prior check confirmed GBT_S peers outside AGBT23A_999_01 do not cover 3113.56 MHz,
        # so TIC21832928 expands same-session coverage to 10 distinct targets across AGBT23A_999_01.

        cand_triggers = [t for t in n48_triggers if t["star"] == star]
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
            "n48_triggers": cand_triggers,
            "scans": scans_enriched,
            "same_session_peers": same_peers,
            "cross_sky_peers": cross_peers,
        })
        print(
            f"[Stage0 N49] {star:13s} ({cad['band_family']}) triggers={len(cand_triggers)} "
            f"same_session={len(same_peers)} cross_sky={len(cross_peers)}",
            flush=True,
        )

    # Clean noise templates for R6 calibration
    noise_templates = {
        "GBT_X": next(c for c in man48["cadences"] if c["star"] == "TIC52005579")["scans"][1],
        "PARKES_S": next(c for c in man48["cadences"] if c["star"] == "LHS138_S")["scans"][1],
        "GBT_S": cad48_by_star["TIC21832928"]["scans"][3],  # C1 clean OFF scan
    }

    manifest = {
        "schema": "SPOR_N49_4CAND_FORENSIC_MANIFEST_V1",
        "campaign": "SPOR_N49_4CAND_SUBMS_DEEP_RADIO_FORENSICS",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "candidates_count": len(cand_entries),
        "same_session_peers_total": same_session_total,
        "cross_sky_peers_total": sum(len(c["cross_sky_peers"]) for c in cand_entries),
        "candidates": cand_entries,
        "noise_templates": noise_templates,
    }
    man_p = INP49 / "n49_4cand_forensic_manifest.json"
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
    }
    (INP49 / "stage0_n49_log.json").write_text(json.dumps(log, indent=2) + "\n", encoding="utf-8")
    print(f"[N49 Stage 0 DONE] cands=4 peers_same={same_session_total} peers_cross={manifest['cross_sky_peers_total']} in {log['elapsed_s']}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
