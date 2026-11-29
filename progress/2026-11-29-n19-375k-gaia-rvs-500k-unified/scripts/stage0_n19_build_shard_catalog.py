#!/usr/bin/env python3
"""Stage 0 for Spor N19: Build prospectively locked 1,800-shard zero-overlap all-sky ESA Gaia DR3 RVS catalog."""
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
WS17 = ROOT / "analysis_workspace/work_n17_20261128_100k_gaia_rvs_850nm"
INP19 = ROOT / "inputs_n19_20261129"
CDN_BASE = "https://cdn.gea.esac.esa.int/Gaia/gdr3/Spectroscopy/rvs_mean_spectrum/"


def main() -> int:
    INP19.mkdir(parents=True, exist_ok=True)
    n16_sum = json.loads((WS16 / "results/N16_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
    n16_cat = json.loads((INP16 / "n16_shard_catalog.json").read_text(encoding="utf-8"))
    n_used_n16 = int(n16_sum["shards_streamed"])
    used_n16_files = {s["filename"] for s in n16_cat["shards"][:n_used_n16]}
    if len(used_n16_files) != n_used_n16:
        raise RuntimeError(f"Unexpected N16 shard count: {len(used_n16_files)} vs {n_used_n16}")

    n17_sum = json.loads((WS17 / "results/N17_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
    n17_cat = json.loads((INP17 / "n17_shard_catalog.json").read_text(encoding="utf-8"))
    n_used_n17 = int(n17_sum["shards_streamed"])
    used_n17_files = {s["filename"] for s in n17_cat["shards"][:n_used_n17]}
    if len(used_n17_files) != n_used_n17:
        raise RuntimeError(f"Unexpected N17 shard count: {len(used_n17_files)} vs {n_used_n17}")

    if len(used_n16_files & used_n17_files) != 0:
        raise RuntimeError("Overlap found between used N16 and N17 shard sets")
    used_405 = used_n16_files | used_n17_files
    if len(used_405) != 405:
        raise RuntimeError(f"Expected 405 used shards from N16+N17, got {len(used_405)}")

    req = urllib.request.Request(CDN_BASE + "_MD5SUM.txt", headers={"User-Agent": "SETI-N19-Stage0/1.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        text = resp.read().decode("utf-8")

    all_shards = []
    untouched = []
    for idx, line in enumerate(text.strip().splitlines()):
        parts = line.split()
        if len(parts) >= 2 and parts[1].endswith(".csv.gz"):
            item = (idx, parts[0], parts[1])
            all_shards.append(item)
            if parts[1] not in used_405:
                untouched.append(item)

    if len(untouched) != len(all_shards) - len(used_405):
        raise RuntimeError(f"Mismatch excluding prior 405 shards: {len(untouched)} vs {len(all_shards)} - {len(used_405)}")

    # Deterministically select 1,800 uniformly strided untouched shards in 15 interleaved all-sky passes
    n_unt = len(untouched)
    n_sel = 1800
    n_pass = 15
    raw_pos = [int(round(i * (n_unt - 1) / float(n_sel - 1))) for i in range(n_sel)]
    if len(set(raw_pos)) != n_sel:
        raise RuntimeError("Non-unique 1800-shard strided positions")
    interleaved_pos = [raw_pos[j] for p in range(n_pass) for j in range(p, n_sel, n_pass)]
    if len(interleaved_pos) != n_sel:
        raise RuntimeError("Interleaved length mismatch")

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

    out_path = INP19 / "n19_shard_catalog.json"
    payload = {
        "campaign": "SPOR_N19_375K_GAIA_RVS_850NM_UNIFIED_500K_CENSUS",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "cdn_base_url": CDN_BASE,
        "total_cdn_shards": len(all_shards),
        "excluded_n16_shards": n_used_n16,
        "excluded_n17_shards": n_used_n17,
        "excluded_total_shards": len(used_405),
        "untouched_cdn_shards": n_unt,
        "selected_shard_count": len(shards_out),
        "stride_scheme": "1800_uniform_strided_15pass_interleaved_allsky_zero_n16_n17_overlap",
        "shards": shards_out,
    }
    raw_bytes = (json.dumps(payload, indent=2) + "\n").encode("utf-8")
    out_path.write_bytes(raw_bytes)
    sha = hashlib.sha256(raw_bytes).hexdigest()
    print(
        f"Wrote {out_path}: {len(shards_out)} untouched shards "
        f"(excluded {len(used_405)} prior of {len(all_shards)} CDN; {n_unt} untouched), "
        f"sha256={sha}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
