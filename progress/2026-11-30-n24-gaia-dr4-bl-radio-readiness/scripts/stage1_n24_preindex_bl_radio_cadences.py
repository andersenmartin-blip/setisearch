#!/usr/bin/env python3
"""Stage 1 for Spor N24-PREP:
Live-preindex Breakthrough Listen multi-band radio asset availability (metadata
only, zero heavy HDF5 downloads) for the top 250 untouched priority targets:
  Cohort A: ETZ_ACTIVE_OR_5KYR
  Cohort B: PARKES_SOUTHERN_NEARBY (<= 50 pc)
  Cohort C: NEARBY_HIGH_RUWE_PRE_DR4 (<= 50 pc, RUWE >= 1.4 or DR3 NSS)
  Cohort D: NEARBY_SOLAR_AND_EXO_HOSTS (<= 25 pc untouched exoplanet hosts & nearest stars)
"""
from __future__ import annotations

import csv
import json
import socket
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

_orig_getaddrinfo = socket.getaddrinfo


def _ipv4_only(*a, **k):
    res = _orig_getaddrinfo(*a, **k)
    return [r for r in res if r[0] == socket.AF_INET] or res


socket.getaddrinfo = _ipv4_only

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
WS24 = ROOT / "analysis_workspace/work_n24_20261130_gaia_dr4_bl_radio_readiness"
CATALOG_CSV = WS24 / "results/N24_BL_MASTER_GAIA_CATALOG.csv"
TARGET_COUNT = 250


def is_true(val) -> bool:
    return str(val).strip().lower() in ("true", "1", "yes")


def ffloat(val, default=99999.0) -> float:
    try:
        x = float(val)
        return x
    except Exception:
        return default


def fetch_json_polite(url: str, timeout: int = 25) -> dict:
    for att in range(1, 4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "SETIsearch-N24-Stage1/1.0"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read().decode("utf-8", "replace"))
        except Exception:
            if att == 3:
                return {"data": [], "_error": True}
            time.sleep(1.5 * att)
    return {"data": [], "_error": True}


def classify_band(cf_mhz: float) -> str:
    if 1000.0 <= cf_mhz < 1900.0:
        return "L"
    if 1900.0 <= cf_mhz < 3800.0:
        return "S"
    if 3800.0 <= cf_mhz < 8000.0:
        return "C"
    if 8000.0 <= cf_mhz <= 12500.0:
        return "X"
    if 300.0 <= cf_mhz < 1000.0:
        return "P_UHF"
    return "OTHER"


def query_target_radio(row: dict) -> dict:
    star = row["star"]
    qtgt = row["bl_query_target"]
    queries = [qtgt]
    if is_true(row["has_parkes_s_name"]) and not qtgt.upper().endswith("_S"):
        queries.append(f"{star}_S")

    all_files: list[dict] = []
    api_error = False
    for q in queries:
        res = fetch_json_polite(f"https://seti.berkeley.edu/opendata/api/query-files?target={urllib.parse.quote(q)}&cadence=True")
        if res.get("_error"):
            api_error = True
        for x in res.get("data", []):
            all_files.append(x)

    seen_urls: set[str] = set()
    uniq_files: list[dict] = []
    for x in all_files:
        u = str(x.get("url") or "")
        if u and u not in seen_urls:
            seen_urls.add(u)
            uniq_files.append(x)

    telescopes: set[str] = set()
    bands: set[str] = set()
    fine_cids: list[str] = []
    subms_cids: list[str] = []
    n_fine_h5 = 0
    n_subms_h5 = 0

    for x in uniq_files:
        tel = str(x.get("telescope") or "").strip()
        if tel:
            telescopes.add(tel)
        cf = ffloat(x.get("center_freq"), 0.0)
        b = classify_band(cf)
        if b != "OTHER":
            bands.add(b)
        u = str(x.get("url") or "").lower()
        cu = str(x.get("cadence_url") or "")
        cid = cu.rstrip("/").split("/")[-1] if cu else ""
        if u.endswith((".0000.h5", "_fine.h5")):
            n_fine_h5 += 1
            if cid and cid not in fine_cids:
                fine_cids.append(cid)
        elif u.endswith((".0001.h5", "_time.h5")):
            n_subms_h5 += 1
            if cid and cid not in subms_cids:
                subms_cids.append(cid)

    has_fine = n_fine_h5 > 0
    has_subms = n_subms_h5 > 0
    return {
        "priority_rank": row["_rank"],
        "priority_cohort": row["_cohort"],
        "star": star,
        "common_name": row["common_name"],
        "bl_query_target": qtgt,
        "hip_id": row["hip_id"],
        "dr3_source_id": row["dr3_source_id"],
        "ra_deg": row["ra_deg"],
        "dec_deg": row["dec_deg"],
        "dist_pc": row["dist_pc"],
        "ruwe": row["ruwe"],
        "dr3_nss_any": row["dr3_nss_any"],
        "pre_dr4_exoplanet_host": row["pre_dr4_exoplanet_host"],
        "pre_dr4_n_exoplanets": row["pre_dr4_n_exoplanets"],
        "etz_now": row["etz_now"],
        "etz_past_5kyr": row["etz_past_5kyr"],
        "etz_any_5kyr": row["etz_any_5kyr"],
        "etz_beta_now_deg": row["etz_beta_now_deg"],
        "etz_min_abs_beta_deg": row["etz_min_abs_beta_deg"],
        "has_parkes_s_name": row["has_parkes_s_name"],
        "telescopes": "|".join(sorted(telescopes)),
        "bands": "|".join(b for b in ("L", "S", "C", "X", "P_UHF") if b in bands),
        "has_band_L": "L" in bands,
        "has_band_S": "S" in bands,
        "has_band_C": "C" in bands,
        "has_band_X": "X" in bands,
        "n_files_total": len(uniq_files),
        "n_fine_h5": n_fine_h5,
        "n_subms_h5": n_subms_h5,
        "has_fine_h5": has_fine,
        "has_subms_h5": has_subms,
        "has_dual_mode": has_fine and has_subms,
        "fine_cadence_id": fine_cids[0] if fine_cids else "",
        "subms_cadence_id": subms_cids[0] if subms_cids else "",
        "api_error": api_error,
    }


def main() -> int:
    t0 = time.time()
    with CATALOG_CSV.open(encoding="utf-8") as fh:
        all_rows = list(csv.DictReader(fh))

    untouched = [r for r in all_rows if not is_true(r["covered_any_prior_radio"])]

    selected: list[dict] = []
    seen_stars: set[str] = set()

    def add_cohort(cand_list: list[dict], cohort_name: str, limit: int | None = None) -> int:
        added = 0
        for r in cand_list:
            if len(selected) >= TARGET_COUNT:
                break
            if limit is not None and added >= limit:
                break
            if r["star"] in seen_stars:
                continue
            seen_stars.add(r["star"])
            copy_r = dict(r)
            copy_r["_cohort"] = cohort_name
            copy_r["_rank"] = len(selected) + 1
            selected.append(copy_r)
            added += 1
        return added

    # Cohort A: All untouched ETZ stars within +/-5000 yr, ordered by distance
    coh_a = sorted(
        [r for r in untouched if is_true(r["etz_any_5kyr"])],
        key=lambda r: (0 if is_true(r["etz_now"]) else 1, ffloat(r["dist_pc"])),
    )
    n_a = add_cohort(coh_a, "COHORT_A_ETZ_ACTIVE_OR_5KYR")

    # Cohort B: Southern Parkes *_S untouched nearby <= 50 pc
    coh_b = sorted(
        [r for r in untouched if is_true(r["has_parkes_s_name"]) and ffloat(r["dist_pc"]) <= 50.0],
        key=lambda r: ffloat(r["dist_pc"]),
    )
    n_b = add_cohort(coh_b, "COHORT_B_PARKES_SOUTHERN_NEARBY", limit=60)

    # Cohort C: Nearby <= 50 pc high-RUWE (>= 1.4) or DR3 NSS untouched stars (prime DR4 planet discovery pool)
    coh_c = sorted(
        [
            r for r in untouched
            if ffloat(r["dist_pc"]) <= 50.0 and (ffloat(r["ruwe"], 0.0) >= 1.4 or is_true(r["dr3_nss_any"]))
        ],
        key=lambda r: (0 if ffloat(r["dist_pc"]) <= 25.0 else 1, -ffloat(r["ruwe"], 0.0), ffloat(r["dist_pc"])),
    )
    n_c = add_cohort(coh_c, "COHORT_C_NEARBY_HIGH_RUWE_PRE_DR4", limit=85)

    # Cohort D: Remaining nearest untouched <= 25 pc stars (prioritizing untouched exoplanet hosts first)
    coh_d = sorted(
        [r for r in untouched if ffloat(r["dist_pc"]) <= 25.0],
        key=lambda r: (0 if is_true(r["pre_dr4_exoplanet_host"]) else 1, ffloat(r["dist_pc"])),
    )
    n_d = add_cohort(coh_d, "COHORT_D_NEARBY_SOLAR_AND_EXO_HOSTS")

    # Fallback Cohort E if still < 250 (nearest untouched <= 50 pc)
    if len(selected) < TARGET_COUNT:
        coh_e = sorted(untouched, key=lambda r: ffloat(r["dist_pc"]))
        add_cohort(coh_e, "COHORT_D_NEARBY_SOLAR_AND_EXO_HOSTS")

    print(f"[N24 Stage 1] Selected {len(selected)} untouched priority stars (A={n_a}, B={n_b}, C={n_c}, D={len(selected)-n_a-n_b-n_c}). Querying BL API...", flush=True)

    results = []
    with ThreadPoolExecutor(max_workers=4) as ex:
        for idx, res in enumerate(ex.map(query_target_radio, selected), start=1):
            results.append(res)
            if idx % 25 == 0 or idx == len(selected):
                print(f"  [N24 Stage 1] progress {idx}/{len(selected)} (errors={sum(1 for r in results if r['api_error'])})", flush=True)

    out_csv = WS24 / "results/N24_PREINDEXED_PRIORITY_RADIO.csv"
    with out_csv.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(results[0].keys()))
        w.writeheader()
        w.writerows(results)

    summary = {
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "elapsed_s": round(time.time() - t0, 2),
        "priority_targets_queried": len(results),
        "api_errors": sum(1 for r in results if r["api_error"]),
        "targets_with_any_radio_files": sum(1 for r in results if r["n_files_total"] > 0),
        "targets_with_fine_h5": sum(1 for r in results if r["has_fine_h5"]),
        "targets_with_subms_h5": sum(1 for r in results if r["has_subms_h5"]),
        "targets_with_dual_mode": sum(1 for r in results if r["has_dual_mode"]),
        "band_counts": {
            "L": sum(1 for r in results if r["has_band_L"]),
            "S": sum(1 for r in results if r["has_band_S"]),
            "C": sum(1 for r in results if r["has_band_C"]),
            "X": sum(1 for r in results if r["has_band_X"]),
        },
        "cohort_counts": {
            c: sum(1 for r in results if r["priority_cohort"] == c)
            for c in ("COHORT_A_ETZ_ACTIVE_OR_5KYR", "COHORT_B_PARKES_SOUTHERN_NEARBY", "COHORT_C_NEARBY_HIGH_RUWE_PRE_DR4", "COHORT_D_NEARBY_SOLAR_AND_EXO_HOSTS")
        },
        "telescope_counts": {
            "GBT": sum(1 for r in results if "GBT" in r["telescopes"]),
            "Parkes": sum(1 for r in results if "Parkes" in r["telescopes"]),
        },
    }
    (WS24 / "results/N24_STAGE1_PREINDEX_SUMMARY.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print("[N24 Stage 1] DONE:", json.dumps(summary, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
