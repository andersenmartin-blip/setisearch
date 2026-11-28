#!/usr/bin/env python3
"""Stage 0 for Spor N16: Build prospectively locked 400-shard all-sky ESA Gaia DR3 RVS catalog."""
from __future__ import annotations

import hashlib
import json
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
INP16 = ROOT / "inputs_n16_20261128"
CDN_BASE = "https://cdn.gea.esac.esa.int/Gaia/gdr3/Spectroscopy/rvs_mean_spectrum/"


def main() -> int:
    INP16.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(CDN_BASE + "_MD5SUM.txt", headers={"User-Agent": "SETI-N16-Stage0/1.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        text = resp.read().decode("utf-8")

    all_shards = []
    for line in text.strip().splitlines():
        parts = line.split()
        if len(parts) >= 2 and parts[1].endswith(".csv.gz"):
            all_shards.append((parts[0], parts[1]))

    n_tot = len(all_shards)
    if n_tot < 400:
        raise RuntimeError(f"Expected >=400 shards on Gaia CDN, got {n_tot}")

    # Select 400 uniformly strided shards across the entire 3,233-file sky catalog,
    # ordered in 5 interleaved all-sky passes so any prefix already covers 360 deg of sky.
    raw_idx = [int(round(i * (n_tot - 1) / 399.0)) for i in range(400)]
    if len(set(raw_idx)) != 400:
        raise RuntimeError("Non-unique strided indices")
    interleaved_idx = [raw_idx[j] for p in range(5) for j in range(p, 400, 5)]

    shards_out = []
    for order_pos, idx in enumerate(interleaved_idx):
        md5_hex, fn = all_shards[idx]
        shards_out.append({
            "order": order_pos,
            "cdn_index": idx,
            "filename": fn,
            "md5": md5_hex,
            "url": CDN_BASE + fn,
        })

    out_path = INP16 / "n16_shard_catalog.json"
    payload = {
        "campaign": "SPOR_N16_25000STAR_GAIA_RVS_850NM_LASER_AND_COMB",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "cdn_base_url": CDN_BASE,
        "total_cdn_shards": n_tot,
        "selected_shard_count": len(shards_out),
        "stride_scheme": "400_uniform_strided_5pass_interleaved_allsky",
        "shards": shards_out,
    }
    raw_bytes = (json.dumps(payload, indent=2) + "\n").encode("utf-8")
    out_path.write_bytes(raw_bytes)
    sha = hashlib.sha256(raw_bytes).hexdigest()
    print(f"Wrote {out_path} ({len(shards_out)} shards from {n_tot} CDN total), sha256={sha}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
