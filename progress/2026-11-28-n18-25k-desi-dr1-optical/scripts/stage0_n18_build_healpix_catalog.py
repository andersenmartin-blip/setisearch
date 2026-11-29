#!/usr/bin/env python3
"""
Stage 0 for Spor N18: Build exact NEXP>=3 all-sky DESI DR1 main/backup HEALPix catalog
using official DESI iron `tiles-iron.csv` + `tilepix.json` (2 HTTP calls, ~3.1 MB).
"""

import csv
import io
import json
import os
import time
import urllib.request
from datetime import datetime, timezone

TILES_URL = "https://data.desi.lbl.gov/public/dr1/spectro/redux/iron/tiles-iron.csv"
TILEPIX_URL = "https://data.desi.lbl.gov/public/dr1/spectro/redux/iron/healpix/tilepix.json"
BASE_URL = "https://data.desi.lbl.gov/public/dr1/spectro/redux/iron/healpix/main/backup/"
OUT_PATH = "/home/martin/SETI_Fortsaettelse_2026-11-14/inputs_n18_20261128/n18_healpix_catalog.json"
WORK_SUMMARY_PATH = "/home/martin/SETI_Fortsaettelse_2026-11-14/analysis_workspace/work_n18_20261128_25k_desi_dr1_optical/results/N18_STAGE0_CATALOG_SUMMARY.json"


def fetch_text(url: str, timeout: float = 60.0) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": "SETI-Spor-N18/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="replace")


def main() -> None:
    t0 = time.time()
    print(f"Fetching {TILES_URL} and {TILEPIX_URL}...")
    tiles_txt = fetch_text(TILES_URL)
    tilepix = json.loads(fetch_text(TILEPIX_URL))

    mb_tiles = [
        r for r in csv.DictReader(io.StringIO(tiles_txt))
        if r.get("SURVEY") == "main" and r.get("PROGRAM") == "backup"
    ]

    pix_nexp: dict[int, int] = {}
    for row in mb_tiles:
        tid = str(row["TILEID"])
        ne = int(float(row["NEXP"])) if row.get("NEXP") else 1
        pdict = tilepix.get(tid, {})
        if not isinstance(pdict, dict):
            continue
        pxs = {int(px) for lst in pdict.values() for px in lst}
        for px in pxs:
            pix_nexp[px] = pix_nexp.get(px, 0) + ne

    total_available = len(pix_nexp)
    ge3_pixels = sorted(px for px, cnt in pix_nexp.items() if cnt >= 3)
    print(f"main/backup tiles={len(mb_tiles)}, total_pixels={total_available}, sum_tile_nexp>=3: {len(ge3_pixels)}")

    # Interleave sorted NEXP>=3 pixels across 6 all-sky passes so pass 0..5 each span all RA/Dec evenly
    ordered_selected = []
    for p in range(6):
        for px in ge3_pixels[p::6]:
            grp = str(px // 100)
            px_str = str(px)
            ordered_selected.append({
                "group": grp,
                "pixel": int(px),
                "pixel_str": px_str,
                "sum_tile_nexp": int(pix_nexp[px]),
                "pass_id": p,
                "order_idx": len(ordered_selected),
                "redrock_url": f"{BASE_URL}{grp}/{px_str}/redrock-main-backup-{px_str}.fits",
                "coadd_url": f"{BASE_URL}{grp}/{px_str}/coadd-main-backup-{px_str}.fits",
            })

    payload = {
        "campaign": "SPOR_N18_25K_DESI_DR1_FULL_OPTICAL_360_980NM_LASER_AND_COMB",
        "created_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "base_url": BASE_URL,
        "selection_method": "tiles-iron.csv + tilepix.json pre-filter (sum_tile_nexp >= 3)",
        "main_backup_tiles": len(mb_tiles),
        "total_pixels_available": total_available,
        "selected_pixel_count": len(ordered_selected),
        "interleaved_passes": 6,
        "elapsed_sec": round(time.time() - t0, 2),
        "pixels": ordered_selected,
    }
    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    with open(OUT_PATH, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)
    with open(WORK_SUMMARY_PATH, "w", encoding="utf-8") as f:
        summary = {k: v for k, v in payload.items() if k != "pixels"}
        summary["sample_first_10"] = ordered_selected[:10]
        json.dump(summary, f, indent=2)
    print(f"Wrote {len(ordered_selected)} NEXP>=3 pixels to {OUT_PATH} in {payload['elapsed_sec']}s")


if __name__ == "__main__":
    main()
