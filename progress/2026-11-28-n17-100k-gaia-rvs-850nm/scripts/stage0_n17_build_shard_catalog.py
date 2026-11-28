#!/usr/bin/env python3
"""Stage 0 for Spor N17: Build prospectively locked 900-shard zero-overlap all-sky ESA Gaia DR3 RVS catalog."""
from __future__ import annotations

import hashlib
import json
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
INP16 = ROOT / "inputs_n16_20261128"
WS16 = ROOT / "analysis_workspace/work_n16_20261128_25000star_gaia_rvs_850nm"
INP17 = ROOT / "inputs_n17_20261128"
CDN_BASE = "https://cdn.gea.esac.esa.int/Gaia/gdr3/Spectroscopy/rvs_mean_spectrum/"


def main() -> int:
    INP17.mkdir(parents=True, exist_ok=True)
    n16_sum = json.loads((WS16 / "results/N16_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
    n16_cat = json.loads((INP16 / "n16_shard_catalog.json").read_text(encoding="utf-8"))
    n_used_n16 = int(n16_sum["shards_streamed"])
    used_n16_files = {s["filename"] for s in n16_cat["shards"][:n_used_n16]}
    if len(used_n16_files) != n_used_n16:
        raise RuntimeError("Unexpected N16 shard count")

    req = urllib.request.Request(CDN_BASE + "_MD5SUM.txt", headers={"User-Agent": "SETI-N17-Stage0/1.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        text = resp.read().decode("utf-8")

    all_shards = []
    untouched = []
    for idx, line in enumerate(text.strip().splitlines()):
        parts = line.split()
        if len(parts) >= 2 and parts[1].endswith(".csv.gz"):
            item = (idx, parts[0], parts[1])
            all_shards.append(item)
            if parts[1] not in used_n16_files:
                untouched.append(item)

    if len(untouched) != len(all_shards) - n_used_n16:
        raise RuntimeError(f"Mismatch excluding N16 shards: {len(untouched)} vs {len(all_shards)} - {n_used_n16}")

    # Deterministically select 900 uniformly strided untouched shards in 9 interleaved all-sky passes
    n_unt = len(untouched)
    raw_pos = [int(round(i * (n_unt - 1) / 899.0)) for i in range(900)]
    if len(set(raw_pos)) != 900:
        raise RuntimeError("Non-unique 900-shard strided positions")
    interleaved_pos = [raw_pos[j] for p in range(9) for j in range(p, 900, 9)]

    shards_out = []
    for order_pos, pos in enumerate(interleaved_pos):
        cdn_idx, md5_hex, fn = untouched[pos]
        shards_out.append({
            "order": order_pos,
            "cdn_index": cdn_idx,
            "filename": fn,
            "md5": md5_hex,
            "url": CDN_BASE + fn,
        })

    out_path = INP17 / "n17_shard_catalog.json"
    payload = {
        "campaign": "SPOR_N17_100K_GAIA_RVS_850NM_UNIFIED_125K_CENSUS",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "cdn_base_url": CDN_BASE,
        "total_cdn_shards": len(all_shards),
        "excluded_n16_shards": n_used_n16,
        "untouched_cdn_shards": n_unt,
        "selected_shard_count": len(shards_out),
        "stride_scheme": "900_uniform_strided_9pass_interleaved_allsky_zero_n16_overlap",
        "shards": shards_out,
    }
    raw_bytes = (json.dumps(payload, indent=2) + "\n").encode("utf-8")
    out_path.write_bytes(raw_bytes)
    sha = hashlib.sha256(raw_bytes).hexdigest()
    print(
        f"Wrote {out_path}: {len(shards_out)} untouched shards (excluded {n_used_n16} N16 of {len(all_shards)} CDN), "
        f"sha256={sha}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
