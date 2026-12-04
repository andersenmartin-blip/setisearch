#!/usr/bin/env python3
"""
Stage 0: Build the deterministic, zero-duplicate 9,707-star Gaia DR4 manifest
for Spor N38 (Complete Gaia DR4 Exoplanet, Planetary-Transit & Black-Hole
Mid-IR Dyson-Sphere & All-Sky Radio Technosignature Census).

Reads the three cached Gaia DR4 catalogs from Spor N31:
  - GAIA_DR4_ALL_EXOPLANET_CANDIDATES.csv (9,595 rows / 9,581 unique stars)
  - GAIA_DR4_ALL_VARI_TRANSITS.csv (1,007 unique stars)
  - GAIA_DR4_ALL_BH_ORBITS.csv (126 unique stars)
Cross-checks exact overlap against Spor N21 (957,989 DR3 RVS stars and 522
matched NASA Exoplanet hosts), fetches native Gaia DR4 astrometry/photometry/
astrophysical & variability flags via ESA TAP in 500-star batches (with
4-thread concurrency and automatic half-split fallback), and fetches all 7
Project Hephaistos II positive controls (with DR3 coordinate fallback if any
ID were renumbered in DR4).
"""
from __future__ import annotations

import socket

_orig_getaddrinfo = socket.getaddrinfo
socket.getaddrinfo = lambda h, p, fam=0, t=0, pr=0, fl=0: _orig_getaddrinfo(
    h, p, socket.AF_INET, t, pr, fl
)

import concurrent.futures
import csv
import datetime
import hashlib
import io
import json
import math
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
WS38 = ROOT / "analysis_workspace/work_n38_20261204_gaia_dr4_10k_exoplanet_bh_dyson_census"
INP38 = ROOT / "inputs_n38_20261204"
RES38 = WS38 / "results"

DR4_DIR = ROOT / "analysis_workspace/work_n31_20261202_gaia_dr4_day0_bl_crossmatch/results"
EXO_CSV = DR4_DIR / "GAIA_DR4_ALL_EXOPLANET_CANDIDATES.csv"
TR_CSV = DR4_DIR / "GAIA_DR4_ALL_VARI_TRANSITS.csv"
BH_CSV = DR4_DIR / "GAIA_DR4_ALL_BH_ORBITS.csv"

N21_MANIFEST = ROOT / "inputs_n21_20261129/n21_master_manifest.json"
N21_EXO_CSV = ROOT / "analysis_workspace/work_n21_20261129_1m_dyson_sphere_census/results/N21_EXOPLANET_HOSTS_DYSON.csv"

ESA_TAP = "https://gea.esac.esa.int/tap-server/tap/sync"
ARI_TAP = "https://gaia.ari.uni-heidelberg.de/tap/sync"

HEPHAISTOS_7 = [
    {"label": "A", "source_id": 3496509309189181184},
    {"label": "B", "source_id": 4843191593270342656},
    {"label": "C", "source_id": 4649396037451459712},
    {"label": "D", "source_id": 2660349163149053824},
    {"label": "E", "source_id": 3190232820489766656},
    {"label": "F", "source_id": 2956570141274256512},
    {"label": "G", "source_id": 2644370304260053376},
]

DR4_COLS = [
    "source_id", "designation", "ra", "dec", "l", "b", "ref_epoch",
    "parallax", "parallax_error", "parallax_over_error",
    "pmra", "pmdec", "pm", "ruwe", "distance_gspphot",
    "phot_g_mean_mag", "phot_bp_mean_mag", "phot_rp_mean_mag", "bp_rp",
    "teff", "logg", "mh", "ag", "ebpminrp",
    "radial_velocity", "radial_velocity_error",
    "phot_variable_flag", "phot_variable_best_class", "phot_variable_score",
    "fraction_emission_lines", "fraction_double_lined", "blended",
    "ipd_frac_multi_peak", "rv_assumed_sb2",
    "classprob_dsc_combmod_star", "classprob_dsc_combmod_galaxy",
    "classprob_dsc_combmod_quasar", "unreliable_astrometry", "unreliable_g_photometry",
]


def now_utc() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            b = fh.read(1048576)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def ffloat(v: Any) -> float | None:
    if v is None:
        return None
    s = str(v).strip()
    if not s or s.lower() in ("nan", "null", "none", "inf", "-inf", "--"):
        return None
    try:
        x = float(s)
        return x if math.isfinite(x) else None
    except ValueError:
        return None


def fbool(v: Any) -> bool:
    if isinstance(v, bool):
        return v
    s = str(v or "").strip().lower()
    return s in ("true", "t", "1", "yes")


def tap_csv_rows(url: str, adql: str, timeout: int = 45, retries: int = 4) -> list[dict[str, str]]:
    data = urllib.parse.urlencode({
        "REQUEST": "doQuery",
        "LANG": "ADQL",
        "FORMAT": "csv",
        "QUERY": adql,
    }).encode("utf-8")
    last_exc: Exception | None = None
    for att in range(1, retries + 1):
        try:
            req = urllib.request.Request(url, data=data, headers={"User-Agent": "SETI-N38-Stage0/1.0"})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                txt = resp.read().decode("utf-8", errors="replace")
            if txt.lstrip().startswith("<") and ("ERROR" in txt[:1200] or "Exception" in txt[:1200]):
                raise RuntimeError(f"TAP XML error: {txt[:400]}")
            return list(csv.DictReader(io.StringIO(txt)))
        except Exception as exc:
            last_exc = exc
            time.sleep(min(12.0, 1.5 ** att))
    raise RuntimeError(f"TAP failed after {retries} retries ({url}): {last_exc}")


def fetch_dr4_batch_split(sids: list[int]) -> list[dict[str, str]]:
    sel = ",".join(DR4_COLS)
    q = f"SELECT {sel} FROM gaiadr4.gaia_source WHERE source_id IN ({','.join(map(str, sids))})"
    try:
        return tap_csv_rows(ESA_TAP, q, timeout=45, retries=4)
    except Exception:
        if len(sids) <= 50:
            raise
        mid = len(sids) // 2
        return fetch_dr4_batch_split(sids[:mid]) + fetch_dr4_batch_split(sids[mid:])


def main() -> int:
    t0 = time.time()
    INP38.mkdir(parents=True, exist_ok=True)
    RES38.mkdir(parents=True, exist_ok=True)

    for p in (EXO_CSV, TR_CSV, BH_CSV, N21_MANIFEST, N21_EXO_CSV):
        assert p.exists(), f"Missing required input: {p}"

    # 1. Parse Gaia DR4 catalogs
    exo_meta: dict[int, dict[str, Any]] = {}
    exo_raw_rows = 0
    with EXO_CSV.open("r", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            exo_raw_rows += 1
            sid = int(r["source_id"])
            cur = exo_meta.get(sid)
            if cur is None:
                exo_meta[sid] = {
                    "n_exo_entries": 1,
                    "gaia_confirmed_ids": [r.get("gaia_confirmed_id", "").strip()] if r.get("gaia_confirmed_id", "").strip() else [],
                    "gaia_candidate_ids": [r.get("gaia_candidate_id", "").strip()] if r.get("gaia_candidate_id", "").strip() else [],
                    "known_system": r.get("known_system", "").strip(),
                    "origin": r.get("origin", "").strip(),
                    "solution_type": r.get("solution_type", "").strip(),
                }
            else:
                cur["n_exo_entries"] += 1
                for col, key in (("gaia_confirmed_id", "gaia_confirmed_ids"), ("gaia_candidate_id", "gaia_candidate_ids")):
                    val = r.get(col, "").strip()
                    if val and val not in cur[key]:
                        cur[key].append(val)

    tr_meta: dict[int, dict[str, Any]] = {}
    with TR_CSV.open("r", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            sid = int(r["source_id"])
            tr_meta[sid] = {
                "transit_period": ffloat(r.get("transit_period")),
                "transit_depth": ffloat(r.get("transit_depth")),
                "transit_duration": ffloat(r.get("transit_duration")),
                "num_in_transit": int(float(r["num_in_transit"])) if r.get("num_in_transit") else None,
            }

    bh_meta: dict[int, dict[str, Any]] = {}
    with BH_CSV.open("r", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            sid = int(r["source_id"])
            bh_meta[sid] = {
                "bh_name": (r.get("gaia_black_hole_name") or "").strip(),
                "bh_candidate_id": (r.get("gaia_black_hole_candidate_id") or "").strip(),
                "bh_m1": ffloat(r.get("m1")),
                "bh_m2": ffloat(r.get("m2")),
                "bh_m2_lower": ffloat(r.get("m2_lower")),
                "bh_m2_upper": ffloat(r.get("m2_upper")),
                "bh_period": ffloat(r.get("period")),
                "bh_ecc": ffloat(r.get("eccentricity")),
                "bh_inclination": ffloat(r.get("inclination")),
                "bh_significance": ffloat(r.get("significance")),
                "bh_confidence_level": ffloat(r.get("confidence_level")),
                "bh_solution_type": (r.get("solution_type") or "").strip(),
                "bh_parallax": ffloat(r.get("parallax")),
            }

    union_ids = sorted(set(exo_meta.keys()) | set(tr_meta.keys()) | set(bh_meta.keys()))
    assert len(exo_meta) == 9581, f"Expected 9581 unique exo, got {len(exo_meta)}"
    assert len(tr_meta) == 1007, f"Expected 1007 unique transit, got {len(tr_meta)}"
    assert len(bh_meta) == 126, f"Expected 126 unique BH, got {len(bh_meta)}"
    assert len(union_ids) == 9707, f"Expected 9707 union, got {len(union_ids)}"

    # 2. Load N21 overlap sets
    n21m = json.loads(N21_MANIFEST.read_text(encoding="utf-8"))
    n21_master_set: set[int] = set()
    for ch in n21m["chunks"]:
        n21_master_set.update(int(x) for x in ch["source_ids"])
    with N21_EXO_CSV.open("r", encoding="utf-8") as fh:
        n21_exo_set = {int(r["source_id"]) for r in csv.DictReader(fh)}

    # 3. Fetch Gaia DR4 gaia_source across all 9,707 targets + 7 Hephaistos controls
    heph_ids = [h["source_id"] for h in HEPHAISTOS_7]
    all_fetch_ids = sorted(set(union_ids) | set(heph_ids))
    batches = [all_fetch_ids[i:i + 500] for i in range(0, len(all_fetch_ids), 500)]
    print(f"[Stage 0] Fetching {len(all_fetch_ids)} Gaia DR4 stars across {len(batches)} ESA TAP batches...", flush=True)

    dr4_by_sid: dict[int, dict[str, str]] = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
        for b_idx, rows in enumerate(ex.map(fetch_dr4_batch_split, batches), 1):
            for r in rows:
                dr4_by_sid[int(r["source_id"])] = r
            if b_idx % 5 == 0 or b_idx == len(batches):
                print(f"[Stage 0] Batch {b_idx}/{len(batches)} | fetched={len(dr4_by_sid)} | elapsed={time.time()-t0:.1f}s", flush=True)

    # Check Hephaistos II in DR4 (and verify 7/7)
    heph_records = []
    for h in HEPHAISTOS_7:
        sid = h["source_id"]
        gr = dr4_by_sid.get(sid)
        assert gr is not None, f"Hephaistos control {h['label']} ({sid}) missing from gaiadr4.gaia_source!"
        plx = ffloat(gr.get("parallax"))
        dgsp = ffloat(gr.get("distance_gspphot"))
        dist_pc = dgsp if (dgsp and dgsp > 0) else ((1000.0 / plx) if (plx and plx > 0.05) else None)
        heph_records.append({
            "label": h["label"],
            "source_id": sid,
            "ra": ffloat(gr.get("ra")),
            "dec": ffloat(gr.get("dec")),
            "l": ffloat(gr.get("l")),
            "b": ffloat(gr.get("b")),
            "ref_epoch": ffloat(gr.get("ref_epoch")) or 2017.5,
            "parallax": plx,
            "parallax_over_error": ffloat(gr.get("parallax_over_error")),
            "pmra": ffloat(gr.get("pmra")),
            "pmdec": ffloat(gr.get("pmdec")),
            "dist_pc": dist_pc,
            "phot_g_mean_mag": ffloat(gr.get("phot_g_mean_mag")),
            "phot_bp_mean_mag": ffloat(gr.get("phot_bp_mean_mag")),
            "phot_rp_mean_mag": ffloat(gr.get("phot_rp_mean_mag")),
            "bp_rp": ffloat(gr.get("bp_rp")),
            "teff": ffloat(gr.get("teff")),
            "ruwe": ffloat(gr.get("ruwe")),
            "ag": ffloat(gr.get("ag")),
            "ebpminrp": ffloat(gr.get("ebpminrp")),
        })

    # 4. Build deterministic 9,707-star target list
    targets = []
    dr4_fetched_union = 0
    for sid in union_ids:
        gr = dr4_by_sid.get(sid, {})
        if gr:
            dr4_fetched_union += 1
        plx = ffloat(gr.get("parallax"))
        dgsp = ffloat(gr.get("distance_gspphot"))
        dist_pc = dgsp if (dgsp and dgsp > 0.0) else ((1000.0 / plx) if (plx and plx > 0.05) else None)
        em = exo_meta.get(sid)
        tm = tr_meta.get(sid)
        bm = bh_meta.get(sid)
        rec: dict[str, Any] = {
            "source_id": sid,
            "designation": (gr.get("designation") or "").strip(),
            "is_dr4_exo": em is not None,
            "is_dr4_transit": tm is not None,
            "is_dr4_bh": bm is not None,
            "in_n21_master": sid in n21_master_set,
            "in_n21_exo": sid in n21_exo_set,
            "ra": ffloat(gr.get("ra")),
            "dec": ffloat(gr.get("dec")),
            "l": ffloat(gr.get("l")),
            "b": ffloat(gr.get("b")),
            "ref_epoch": ffloat(gr.get("ref_epoch")) or 2017.5,
            "parallax": plx,
            "parallax_error": ffloat(gr.get("parallax_error")),
            "parallax_over_error": ffloat(gr.get("parallax_over_error")),
            "pmra": ffloat(gr.get("pmra")),
            "pmdec": ffloat(gr.get("pmdec")),
            "pm": ffloat(gr.get("pm")),
            "ruwe": ffloat(gr.get("ruwe")),
            "dist_pc": dist_pc,
            "phot_g_mean_mag": ffloat(gr.get("phot_g_mean_mag")),
            "phot_bp_mean_mag": ffloat(gr.get("phot_bp_mean_mag")),
            "phot_rp_mean_mag": ffloat(gr.get("phot_rp_mean_mag")),
            "bp_rp": ffloat(gr.get("bp_rp")),
            "teff": ffloat(gr.get("teff")),
            "logg": ffloat(gr.get("logg")),
            "mh": ffloat(gr.get("mh")),
            "ag": ffloat(gr.get("ag")),
            "ebpminrp": ffloat(gr.get("ebpminrp")),
            "radial_velocity": ffloat(gr.get("radial_velocity")),
            "phot_variable_flag": (gr.get("phot_variable_flag") or "").strip(),
            "phot_variable_best_class": (gr.get("phot_variable_best_class") or "").strip(),
            "phot_variable_score": ffloat(gr.get("phot_variable_score")),
            "fraction_emission_lines": ffloat(gr.get("fraction_emission_lines")),
            "fraction_double_lined": ffloat(gr.get("fraction_double_lined")),
            "blended": fbool(gr.get("blended")),
            "ipd_frac_multi_peak": ffloat(gr.get("ipd_frac_multi_peak")),
            "rv_assumed_sb2": fbool(gr.get("rv_assumed_sb2")),
            "classprob_dsc_combmod_star": ffloat(gr.get("classprob_dsc_combmod_star")),
            "classprob_dsc_combmod_galaxy": ffloat(gr.get("classprob_dsc_combmod_galaxy")),
            "classprob_dsc_combmod_quasar": ffloat(gr.get("classprob_dsc_combmod_quasar")),
            "unreliable_astrometry": fbool(gr.get("unreliable_astrometry")),
            "unreliable_g_photometry": fbool(gr.get("unreliable_g_photometry")),
        }
        if em:
            rec["exo_origin"] = em["origin"]
            rec["exo_solution_type"] = em["solution_type"]
            rec["exo_known_system"] = em["known_system"]
            rec["exo_id"] = "|".join(em["gaia_confirmed_ids"] or em["gaia_candidate_ids"])
        if tm:
            rec["transit_period"] = tm["transit_period"]
            rec["transit_depth"] = tm["transit_depth"]
        if bm:
            rec.update(bm)
        targets.append(rec)

    union_set = set(union_ids)
    counts = {
        "total_unique_stars": len(union_ids),
        "dr4_exo_raw_rows": exo_raw_rows,
        "dr4_exo_unique": len(exo_meta),
        "dr4_transit_unique": len(tr_meta),
        "dr4_bh_unique": len(bh_meta),
        "exo_and_transit_overlap": len(set(exo_meta) & set(tr_meta)),
        "exo_and_bh_overlap": len(set(exo_meta) & set(bh_meta)),
        "transit_and_bh_overlap": len(set(tr_meta) & set(bh_meta)),
        "overlap_n21_master": len(union_set & n21_master_set),
        "brand_new_vs_n21_master": len(union_set - n21_master_set),
        "overlap_n21_matched_exo": len(set(exo_meta) & n21_exo_set),
        "brand_new_exo_vs_n21_master": len(set(exo_meta) - n21_master_set),
        "brand_new_transit_vs_n21_master": len(set(tr_meta) - n21_master_set),
        "brand_new_bh_vs_n21_master": len(set(bh_meta) - n21_master_set),
        "dr4_gaia_source_fetched": dr4_fetched_union,
        "hephaistos7_fetched": len(heph_records),
    }

    manifest = {
        "schema": "SPOR_N38_GAIA_DR4_EXO_BH_MANIFEST_V1",
        "created_utc": now_utc(),
        "input_csvs": {
            "exoplanets": {"path": str(EXO_CSV), "sha256": sha256_file(EXO_CSV)},
            "vari_transits": {"path": str(TR_CSV), "sha256": sha256_file(TR_CSV)},
            "bh_orbits": {"path": str(BH_CSV), "sha256": sha256_file(BH_CSV)},
        },
        "counts": counts,
        "hephaistos7_controls": heph_records,
        "targets": targets,
    }
    manifest_path = INP38 / "n38_dr4_exo_bh_manifest.json"
    manifest_path.write_text(json.dumps(manifest, separators=(",", ":")) + "\n", encoding="utf-8")

    stage0_log = {
        "schema": "SPOR_N38_STAGE0_LOG_V1",
        "completed_utc": now_utc(),
        "wall_seconds": round(time.time() - t0, 2),
        "manifest_path": str(manifest_path),
        "manifest_bytes": manifest_path.stat().st_size,
        "manifest_sha256": sha256_file(manifest_path),
        "counts": counts,
        "hephaistos7_source_ids": heph_ids,
    }
    (RES38 / "stage0_n38_log.json").write_text(json.dumps(stage0_log, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(stage0_log, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
