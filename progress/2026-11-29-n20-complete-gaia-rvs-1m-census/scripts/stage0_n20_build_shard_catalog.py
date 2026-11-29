#!/usr/bin/env python3
"""Stage 0 for Spor N20: Build prospectively locked 100%-exhaustive ESA Gaia DR3 RVS catalog (all 1,572 untouched + 24 boundary shards)."""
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
WS19 = ROOT / "analysis_workspace/work_n19_20261129_375k_gaia_rvs_500k_unified"
INP20 = ROOT / "inputs_n20_20261129"
CDN_BASE = "https://cdn.gea.esac.esa.int/Gaia/gdr3/Spectroscopy/rvs_mean_spectrum/"


def main() -> int:
    INP20.mkdir(parents=True, exist_ok=True)
    n16_sum = json.loads((WS16 / "results/N16_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
    n16_cat = json.loads((INP16 / "n16_shard_catalog.json").read_text(encoding="utf-8"))
    n_used_n16 = int(n16_sum["shards_streamed"])
    list_n16 = [s["filename"] for s in n16_cat["shards"][:n_used_n16]]

    n17_sum = json.loads((WS17 / "results/N17_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
    n17_cat = json.loads((INP17 / "n17_shard_catalog.json").read_text(encoding="utf-8"))
    n_used_n17 = int(n17_sum["shards_streamed"])
    list_n17 = [s["filename"] for s in n17_cat["shards"][:n_used_n17]]

    n19_sum = json.loads((WS19 / "results/N19_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
    n19_cat = json.loads((INP19 / "n19_shard_catalog.json").read_text(encoding="utf-8"))
    n_used_n19 = int(n19_sum["shards_streamed"])
    list_n19 = [s["filename"] for s in n19_cat["shards"][:n_used_n19]]

    set16, set17, set19 = set(list_n16), set(list_n17), set(list_n19)
    assert len(set16) == n_used_n16 == 85
    assert len(set17) == n_used_n17 == 320
    assert len(set19) == n_used_n19 == 1256
    assert len(set16 & set17) == 0 and len(set16 & set19) == 0 and len(set17 & set19) == 0
    used_1661 = set16 | set17 | set19
    assert len(used_1661) == 1661

    # Exact 24 boundary shards (last 8-shard fetch batch of each prior campaign, which may contain un-analyzed pending stars)
    boundary_names = list_n16[-8:] + list_n17[-8:] + list_n19[-8:]
    assert len(set(boundary_names)) == 24, f"Expected 24 unique boundary shards, got {len(set(boundary_names))}"
    boundary_set = set(boundary_names)

    req = urllib.request.Request(CDN_BASE + "_MD5SUM.txt", headers={"User-Agent": "SETI-N20-Stage0/1.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        text = resp.read().decode("utf-8")

    all_shards = []
    untouched = []
    boundary_items = {}
    for idx, line in enumerate(text.strip().splitlines()):
        parts = line.split()
        if len(parts) >= 2 and parts[1].endswith(".csv.gz"):
            item = (idx, parts[0], parts[1])
            all_shards.append(item)
            if parts[1] not in used_1661:
                untouched.append(item)
            if parts[1] in boundary_set:
                boundary_items[parts[1]] = item

    assert len(all_shards) == 3233, f"Expected 3233 CDN shards, got {len(all_shards)}"
    assert len(untouched) == 1572, f"Expected 1572 untouched shards, got {len(untouched)}"
    assert len(boundary_items) == 24, f"Missing boundary items: {len(boundary_items)}"

    # Interleave all 1,572 untouched shards across 20 all-sky passes so every megablock spans all-sky
    n_unt = len(untouched)
    n_pass = 20
    interleaved_untouched = [untouched[j] for p in range(n_pass) for j in range(p, n_unt, n_pass)]
    assert len(interleaved_untouched) == n_unt and len({x[2] for x in interleaved_untouched}) == n_unt

    shards_out = []
    for order_pos, (cdn_idx, md5_hex, fn) in enumerate(interleaved_untouched):
        shards_out.append({
            "order": order_pos,
            "cdn_index": cdn_idx,
            "filename": fn,
            "md5": md5_hex,
            "url": CDN_BASE + fn,
            "is_boundary_rescan": False,
        })

    for b_idx, b_fn in enumerate(boundary_names):
        cdn_idx, md5_hex, fn = boundary_items[b_fn]
        shards_out.append({
            "order": n_unt + b_idx,
            "cdn_index": cdn_idx,
            "filename": fn,
            "md5": md5_hex,
            "url": CDN_BASE + fn,
            "is_boundary_rescan": True,
        })

    assert len(shards_out) == 1596, f"Expected 1596 total shards, got {len(shards_out)}"

    out_path = INP20 / "n20_shard_catalog.json"
    payload = {
        "campaign": "SPOR_N20_COMPLETE_GAIA_RVS_1M_MILKY_WAY_CENSUS",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "cdn_base_url": CDN_BASE,
        "total_cdn_shards": len(all_shards),
        "excluded_prior_shards": len(used_1661),
        "untouched_cdn_shards": len(interleaved_untouched),
        "boundary_rescan_shards": len(boundary_names),
        "selected_shard_count": len(shards_out),
        "unified_unique_cdn_shards_after_n20": len(used_1661) + len(interleaved_untouched),
        "stride_scheme": "all_1572_untouched_20pass_interleaved_plus_24_boundary_rescan_for_100pct_completion",
        "shards": shards_out,
    }
    raw_bytes = (json.dumps(payload, indent=2) + "\n").encode("utf-8")
    out_path.write_bytes(raw_bytes)
    sha = hashlib.sha256(raw_bytes).hexdigest()
    print(
        f"Wrote {out_path}: {len(interleaved_untouched)} untouched + {len(boundary_names)} boundary = "
        f"{len(shards_out)} shards (100.00% of {len(all_shards)} CDN shards), sha256={sha}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
