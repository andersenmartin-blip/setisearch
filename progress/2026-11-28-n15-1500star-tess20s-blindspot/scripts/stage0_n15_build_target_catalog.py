#!/usr/bin/env python3
"""Stage 0 for Spor N15: Build deterministic, non-overlapping 2,200-TIC Milky Way pool across TESS Sectors 66-70 fast-lc."""
from __future__ import annotations

import csv
import datetime as dt
import hashlib
import json
import re
import urllib.request
from pathlib import Path

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
N7_CAT = ROOT / "analysis_workspace/work_n7_20261127_tess_milky_way_megastructures/results/N7_TESS_MILKY_WAY_CATALOG.csv"
INP = ROOT / "inputs_n15_20261128"
SECTORS = (70, 69, 68, 67, 66, 65, 64)
POOL_CAP = 2400

URL_RE = re.compile(r"(https://\S+/tess\d+-s(\d{4})-(\d{16})-\d{4}-[as]_fast-lc\.fits)")


def main() -> int:
    INP.mkdir(parents=True, exist_ok=True)
    n7_tics: set[int] = set()
    with N7_CAT.open("r", encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            val = (row.get("tic_id") or "").strip()
            if val.isdigit():
                n7_tics.add(int(val))

    by_sector: dict[int, list[dict[str, object]]] = {s: [] for s in SECTORS}
    seen_tic: set[int] = set()
    overlap_excluded = 0

    for sec in SECTORS:
        sh_url = f"https://archive.stsci.edu/missions/tess/download_scripts/sector/tesscurl_sector_{sec}_fast-lc.sh"
        req = urllib.request.Request(sh_url, headers={"User-Agent": "SETIsearch-N15-Stage0/1.0"})
        txt = urllib.request.urlopen(req, timeout=30).read().decode("utf-8", errors="replace")
        for full_url, s_str, tic_str in URL_RE.findall(txt):
            tic = int(tic_str)
            if tic in n7_tics:
                overlap_excluded += 1
                continue
            if tic in seen_tic:
                continue
            seen_tic.add(tic)
            by_sector[sec].append({"tic_id": tic, "sector": int(s_str), "url": full_url})

    # Interleave evenly across sectors so the first 1,500+ stars sample all 7 sectors broadly
    interleaved: list[dict[str, object]] = []
    max_len = max((len(v) for v in by_sector.values()), default=0)
    for i in range(max_len):
        for sec in SECTORS:
            if i < len(by_sector[sec]):
                interleaved.append(by_sector[sec][i])
                if len(interleaved) >= POOL_CAP:
                    break
        if len(interleaved) >= POOL_CAP:
            break

    # Also store all sector fast-lc URLs per TIC for Stage 3 multi-sector follow-up lookup
    cat = {
        "campaign": "SPOR_N15_1500STAR_TESS_20SEC_SUBMINUTE_LASER_AND_PULSE_TRAIN",
        "generated_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "sectors": list(SECTORS),
        "n7_excluded_tics_count": len(n7_tics),
        "n7_url_hits_excluded": overlap_excluded,
        "total_unique_non_n7_tics_discovered": len(seen_tic),
        "target_quota": 1500,
        "pool_size": len(interleaved),
        "per_sector_pool_counts": {str(s): sum(1 for r in interleaved if r["sector"] == s) for s in SECTORS},
        "targets": interleaved,
    }
    out_p = INP / "n15_target_catalog.json"
    out_p.write_text(json.dumps(cat, indent=2) + "\n", encoding="utf-8")
    sha = hashlib.sha256(out_p.read_bytes()).hexdigest()
    print(f"[N15 Stage 0] Excluded N7 TICs={len(n7_tics)} (URL hits skipped={overlap_excluded}); unique pool={len(interleaved)}/{len(seen_tic)}; SHA256={sha}")
    print("Per-sector counts:", cat["per_sector_pool_counts"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
