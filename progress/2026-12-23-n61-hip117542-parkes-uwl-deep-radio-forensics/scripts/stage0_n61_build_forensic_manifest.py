#!/usr/bin/env python3
"""Spor N61 Stage 0: Build HIP117542 Six-Pillar Deep Radio Forensic Manifest."""
from __future__ import annotations

import csv
import hashlib
import json
import math
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
N60_MAN = ROOT / "inputs_n60_20261223/n60_parkes_uwl_100star_manifest.json"
N60_TRIG = ROOT / "analysis_workspace/work_n60_20261223_parkes_uwl_100star_south_sub1pct_waterhole_radio/results/N60_STAGE2_TRIGGERS.csv"
INP61 = ROOT / "inputs_n61_20261223"
OUT_MAN = INP61 / "n61_hip117542_forensic_manifest.json"
OUT_LOG = INP61 / "stage0_n61_log.json"

HARMONIC_FREQS_MHZ = [1418.0, 1419.0, 1420.0, 1421.0, 1422.0, 2840.0]
CONTROL_FREQS_MHZ = [1418.373, 1419.373, 1420.373, 1421.373, 1422.373, 2840.373]


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        while True:
            b = f.read(65536)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def sep_deg(r1: float, d1: float, r2: float, d2: float) -> float:
    r1, d1, r2, d2 = map(math.radians, (r1, d1, r2, d2))
    ca = math.sin(d1) * math.sin(d2) + math.cos(d1) * math.cos(d2) * math.cos(r1 - r2)
    return math.degrees(math.acos(max(-1.0, min(1.0, ca))))


def main() -> int:
    INP61.mkdir(parents=True, exist_ok=True)
    n60 = json.loads(N60_MAN.read_text(encoding="utf-8"))
    with N60_TRIG.open("r", encoding="utf-8", newline="") as f:
        trigs = list(csv.DictReader(f))
    assert len(trigs) == 1 and trigs[0]["star"] == "HIP117542", f"Unexpected triggers: {trigs}"
    trig = trigs[0]

    target = next(c for c in n60["cadences"] if c["star"] == "HIP117542")
    ra0, dec0, mjd0 = float(target["ra_deg"]), float(target["dec_deg"]), float(target["mjd_start"])

    peers = []
    for c in n60["cadences"]:
        if c["star"] == "HIP117542":
            continue
        sep = sep_deg(ra0, dec0, float(c["ra_deg"]), float(c["dec_deg"]))
        if sep < 10.0:
            continue
        dmjd = float(c["mjd_start"]) - mjd0
        peers.append({
            "star": c["star"],
            "ra_deg": float(c["ra_deg"]),
            "dec_deg": float(c["dec_deg"]),
            "dist_pc": float(c["dist_pc"]),
            "mjd_start": float(c["mjd_start"]),
            "sep_deg": round(sep, 3),
            "delta_mjd": round(dmjd, 4),
            "same_session_2d": abs(dmjd) <= 2.0,
            "is_highlighted_n60_tail": c["star"] in ("HIP3170", "HIP14587"),
            "slab_hi": next(s for s in c["slabs"] if s["label"] == "UWL_HI_1420"),
        })
    peers.sort(key=lambda p: (0 if p["is_highlighted_n60_tail"] else 1, abs(p["delta_mjd"]), p["star"]))
    same_n = sum(1 for p in peers if p["same_session_2d"])

    manifest = {
        "schema": "SPOR_N61_HIP117542_FORENSIC_MANIFEST_V1",
        "campaign": "SPOR_N61_HIP117542_PARKES_UWL_DEEP_RADIO_FORENSICS",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "radio_only": True,
        "ram_only_streaming": True,
        "zero_forced_negatives": True,
        "source_n60_manifest_sha256": sha256_file(N60_MAN),
        "source_n60_triggers_sha256": sha256_file(N60_TRIG),
        "trigger": {
            "star": trig["star"],
            "channel": trig["channel"],
            "slab": trig["slab"],
            "blk": int(trig["blk"]),
            "freq_mhz": float(trig["freq_mhz"]),
            "ch_in_file": int(trig["ch_in_file"]),
            "width_bins": int(trig["width_bins"]),
            "d1_bins": int(trig["d1_bins"]),
            "snr_on_min3": float(trig["snr_on_min3"]),
            "snr_on_2nd": float(trig["snr_on_2nd"]),
            "snr_off_max": float(trig["snr_off_max"]),
        },
        "target_cadence": target,
        "harmonic_freqs_mhz": HARMONIC_FREQS_MHZ,
        "control_freqs_mhz": CONTROL_FREQS_MHZ,
        "peers_count": len(peers),
        "same_session_2d_peers_count": same_n,
        "peers_10deg": peers,
    }
    OUT_MAN.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    log = {
        "campaign": manifest["campaign"],
        "created_utc": manifest["created_utc"],
        "target_star": "HIP117542",
        "trigger_freq_mhz": float(trig["freq_mhz"]),
        "peers_count": len(peers),
        "same_session_2d_peers_count": same_n,
        "harmonic_freqs_count": len(HARMONIC_FREQS_MHZ),
        "control_freqs_count": len(CONTROL_FREQS_MHZ),
        "errors": 0,
    }
    OUT_LOG.write_text(json.dumps(log, indent=2) + "\n", encoding="utf-8")
    print(f"[N61 Stage 0 DONE] target=HIP117542 @ {trig['freq_mhz']} MHz | peers>=10deg={len(peers)} (same_session<=2d={same_n}) | harmonics={len(HARMONIC_FREQS_MHZ)}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
