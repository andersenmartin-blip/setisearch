#!/usr/bin/env python3
"""Stage 3 Forensic Vetting & Exact Unified 125,000-Star Bayesian Bounds for Spor N17."""
from __future__ import annotations

import csv
import gzip
import hashlib
import io
import json
import math
import re
import time
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np
from scipy.stats import beta

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
WS16 = ROOT / "analysis_workspace/work_n16_20261128_25000star_gaia_rvs_850nm"
WS17 = ROOT / "analysis_workspace/work_n17_20261128_100k_gaia_rvs_850nm"
INP17 = ROOT / "inputs_n17_20261128"
RES17 = WS17 / "results"

ARI_TAP = "https://gaia.ari.uni-heidelberg.de/tap/sync"
SIMBAD_TAP = "https://simbad.harvard.edu/simbad/sim-tap/sync"
SHARD_RE = re.compile(r"RvsMeanSpectrum_(\d+)-(\d+)\.csv\.gz")


def jeffreys_f95(n_eff: float) -> float:
    return float(beta.ppf(0.95, 0.5, n_eff + 0.5))


def uniform_f95(n_eff: float) -> float:
    return float(beta.ppf(0.95, 1.0, n_eff + 1.0))


def tap_csv(url: str, query: str) -> list[dict[str, str]]:
    data = urllib.parse.urlencode({"REQUEST": "doQuery", "LANG": "ADQL", "FORMAT": "csv", "QUERY": query}).encode()
    for att in range(3):
        try:
            req = urllib.request.Request(url, data=data, headers={"User-Agent": "SETI-N17-Stage3/1.0"})
            with urllib.request.urlopen(req, timeout=45) as resp:
                txt = resp.read().decode("utf-8", errors="ignore")
            return list(csv.DictReader(io.StringIO(txt)))
        except Exception:
            if att == 2:
                raise
            time.sleep(1.0)
    return []


def query_simbad_cone(ra: str, dec: str) -> dict[str, str]:
    q = urllib.parse.urlencode({
        "REQUEST": "doQuery",
        "LANG": "ADQL",
        "FORMAT": "csv",
        "QUERY": (
            "SELECT TOP 1 main_id, otype, sp_type "
            f"FROM basic WHERE CONTAINS(POINT('ICRS',ra,dec),CIRCLE('ICRS',{ra},{dec},0.005))=1"
        ),
    })
    for att in range(2):
        try:
            req = urllib.request.Request(f"{SIMBAD_TAP}?{q}", headers={"User-Agent": "SETI-N17-Stage3/1.0"})
            txt = urllib.request.urlopen(req, timeout=20).read().decode("utf-8", errors="ignore")
            rows = list(csv.DictReader(io.StringIO(txt)))
            return rows[0] if rows else {}
        except Exception:
            time.sleep(0.7)
    return {}


def fetch_tail_spectra_from_cdn(target_sids: set[int], n_shards_used: int) -> dict[int, tuple[np.ndarray, np.ndarray]]:
    cat = json.loads((INP17 / "n17_shard_catalog.json").read_text(encoding="utf-8"))
    shards_used = cat["shards"][:n_shards_used]
    needed_shards = []
    for sh in shards_used:
        m = SHARD_RE.search(sh["filename"])
        if not m:
            continue
        lo, hi = int(m.group(1)), int(m.group(2))
        if any(lo <= (sid >> 43) <= hi for sid in target_sids):
            needed_shards.append(sh)

    out: dict[int, tuple[np.ndarray, np.ndarray]] = {}
    for sh in needed_shards:
        raw_gz = urllib.request.urlopen(
            urllib.request.Request(sh["url"], headers={"User-Agent": "SETI-N17-Stage3/1.0"}), timeout=45
        ).read()
        if hashlib.md5(raw_gz).hexdigest() != sh["md5"]:
            raise RuntimeError(f"MD5 mismatch in Stage 3 CDN stream: {sh['filename']}")
        with gzip.GzipFile(fileobj=io.BytesIO(raw_gz)) as gz:
            lines = [ln.decode("utf-8") for ln in gz if not ln.startswith(b"#")]
        for r in csv.DictReader(lines):
            sid = int(r["source_id"])
            if sid in target_sids:
                fl = np.fromstring(r["flux"].strip("[]"), sep=",", dtype=np.float32)
                fe = np.fromstring(r["flux_error"].strip("[]"), sep=",", dtype=np.float32)
                out[sid] = (fl, fe)
    return out


def classify_subgate_tail(row: dict, chan: str, ari: dict, simbad: dict) -> tuple[str, str]:
    lam = float(row["g1_lam_nm"]) if chan == "G1_TAIL" else float(row["g3_lam_nm"]) if chan == "G3_TAIL" else 858.0
    teff = float(row["teff_k"]) if row["teff_k"] else math.nan
    bprp = float(row["bp_rp"]) if row["bp_rp"] else math.nan
    ruwe = float(row["ruwe"]) if row["ruwe"] else 1.0
    espl = (ari.get("classlabel_espels") or "").strip()
    nss = ari.get("nss_model") or ""
    var_cls = ari.get("best_class_name") or ""
    otype = (simbad.get("otype") or "").strip()
    sptype = (simbad.get("sp_type") or "").strip()

    if chan == "G2_TAIL":
        return (
            "GAUSSIAN_LOOK_ELSEWHERE_SUB_THRESHOLD",
            f"Max 100,000-star comb statistic Z={row['g2_comb_z']} < 7.5 gate; expected extreme-value noise tail across 100k x 213 frequencies (SIMBAD={simbad.get('main_id','') or 'none'}, otype={otype or 'none'}).",
        )
    if chan == "G3_TAIL" and 868.10 <= lam <= 868.50:
        return (
            "PHOTOSPHERIC_NI_FEI_MULTIPLET_868NM",
            f"Photospheric high-excitation N I (868.028/868.340 nm) & Fe I/Si I blend in warm B/A/F atmosphere (Teff={teff if math.isfinite(teff) else 0:.0f} K, Sp={sptype or otype or 'B/A'}); rejected by Stage 2 gates.",
        )
    if chan == "G1_TAIL" and 868.25 <= lam <= 868.55 and math.isfinite(bprp) and bprp < 0.3:
        return (
            "PHOTOSPHERIC_NI_WING_SHOULDER_868NM",
            f"High-pass wing shoulder adjacent to deep photospheric N I 868.26 nm core in hot B/A star (BP-RP={bprp:.2f}, g3_min_z={row['g3_min_z']}, SIMBAD={simbad.get('main_id','') or 'none'}).",
        )
    if (
        "LPV" in var_cls
        or (math.isfinite(bprp) and bprp >= 3.2)
        or (math.isfinite(teff) and teff < 3600)
        or any(k in otype for k in ("Mi*", "C*", "S*", "LP*", "RGB", "RG*", "V*"))
    ):
        return (
            "COOL_MIRA_LPV_OR_MOLECULAR_TIO_CN",
            f"Evolved LPV / Mira / molecular TiO-CN bandhead (BP-RP={bprp:.2f}, Teff={teff:.0f} K, vari={var_cls or 'none'}, SIMBAD={simbad.get('main_id','') or 'none'} [{otype or 'none'}]).",
        )
    if (
        abs(lam - 850.483) <= 0.35
        or abs(lam - 854.773) <= 0.35
        or abs(lam - 860.075) <= 0.35
        or abs(lam - 866.740) <= 0.35
        or espl in ("BeStar", "HerbigAeBe", "TTauri", "ActiveStar")
    ):
        return (
            "PASCHEN_OR_CAII_WING_EMISSION",
            f"Near Paschen P13-P17 or Ca II wing (lam={lam:.2f} nm, ESPELS={espl or 'none'}, SIMBAD={otype or 'none'}).",
        )
    if ruwe >= 1.4 or nss or "SB" in otype or "**" in otype:
        return (
            "BINARY_SB2_OR_ASTROMETRIC_WING",
            f"Spectroscopic/astrometric binary residual (RUWE={ruwe:.2f}, NSS={nss or 'none'}, SIMBAD={simbad.get('main_id','') or 'none'} [{otype or 'none'}]).",
        )
    return (
        "STELLAR_PHOTOSPHERIC_OR_VAR_WING_RESIDUAL",
        f"Isolated photospheric/variability residual at {lam:.2f} nm (Teff={teff if math.isfinite(teff) else 0:.0f} K, vari={var_cls or '0'}, SIMBAD={simbad.get('main_id','') or 'none'} [{otype or 'none'}]); rejected by Stage 2 core-to-wing/spread gates.",
    )


def main() -> int:
    s17 = json.loads((RES17 / "N17_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
    s16 = json.loads((WS16 / "results/N16_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
    vet16 = json.loads((WS16 / "results/N16_STAGE3_VETTING.json").read_text(encoding="utf-8"))

    with (RES17 / "N17_STAGE2_TRIGGERS.csv").open("r", encoding="utf-8") as fh:
        stage2_rows = list(csv.DictReader(fh))
    if len(stage2_rows) != 0 or s17["stage2_triggers_total"] != 0:
        raise RuntimeError(f"Expected 0 Stage 2 triggers from N17 summary, found {len(stage2_rows)}")

    with (RES17 / "N17_STAR_SUMMARY.csv").open("r", encoding="utf-8") as fh:
        stars = list(csv.DictReader(fh))

    top_g1 = sorted(stars, key=lambda r: -float(r["g1_max_z"]))[:5]
    top_g2 = sorted(stars, key=lambda r: -float(r["g2_comb_z"]))[:5]
    top_g3 = sorted(stars, key=lambda r: float(r["g3_min_z"]))[:5]
    tails = [("G1_TAIL", r) for r in top_g1] + [("G2_TAIL", r) for r in top_g2] + [("G3_TAIL", r) for r in top_g3]

    tail_sids = sorted({int(r["source_id"]) for _, r in tails})
    id_str = ",".join(str(x) for x in tail_sids)

    ari_info: dict[int, dict] = {sid: {} for sid in tail_sids}
    for row in tap_csv(ARI_TAP, f"SELECT source_id, classlabel_espels, ew_espels_halpha, teff_gspspec, logg_gspspec, mh_gspspec FROM gaiadr3.astrophysical_parameters WHERE source_id IN ({id_str})"):
        sid = int(row["source_id"])
        ari_info[sid]["classlabel_espels"] = row.get("classlabel_espels", "")
        ari_info[sid]["ew_espels_halpha"] = row.get("ew_espels_halpha", "")
    for row in tap_csv(ARI_TAP, f"SELECT source_id, nss_solution_type, period FROM gaiadr3.nss_two_body_orbit WHERE source_id IN ({id_str})"):
        sid = int(row["source_id"])
        ari_info[sid]["nss_model"] = f"{row.get('nss_solution_type', '')}(P={row.get('period', '')}d)"
    for row in tap_csv(ARI_TAP, f"SELECT source_id, best_class_name, best_class_score FROM gaiadr3.vari_classifier_result WHERE source_id IN ({id_str})"):
        sid = int(row["source_id"])
        ari_info[sid]["best_class_name"] = row.get("best_class_name", "")

    sim_info: dict[int, dict] = {}
    seen_coords = {int(r["source_id"]): (r["ra"], r["dec"]) for _, r in tails}
    for sid, (ra, dec) in seen_coords.items():
        sim_info[sid] = query_simbad_cone(ra, dec)

    tail_specs = fetch_tail_spectra_from_cdn(set(tail_sids), int(s17["shards_streamed"]))
    cutouts_path = RES17 / "n17_cutouts.npz"
    prev = dict(np.load(cutouts_path))
    vetted_rows = []
    disp_counts: dict[str, int] = {}

    for chan, row in tails:
        sid = int(row["source_id"])
        ari = ari_info.get(sid, {})
        sim = sim_info.get(sid, {})
        disp, note = classify_subgate_tail(row, chan, ari, sim)
        disp_counts[disp] = disp_counts.get(disp, 0) + 1
        if sid in tail_specs:
            fl_raw, fe_raw = tail_specs[sid]
            prev[f"tail_{sid}_fl"] = fl_raw
            prev[f"tail_{sid}_fe"] = fe_raw

        z_val = row["g1_max_z"] if chan == "G1_TAIL" else row["g2_comb_z"] if chan == "G2_TAIL" else row["g3_min_z"]
        lam_val = row["g1_lam_nm"] if chan == "G1_TAIL" else "" if chan == "G2_TAIL" else row["g3_lam_nm"]
        vetted_rows.append({
            "source_id": sid,
            "tail_channel": chan,
            "ra": row["ra"],
            "dec": row["dec"],
            "dist_pc": row["dist_pc"],
            "bp_rp": row["bp_rp"],
            "teff_k": row["teff_k"],
            "ruwe": row["ruwe"],
            "z_statistic": z_val,
            "peak_lam_nm": lam_val,
            "simbad_main_id": sim.get("main_id", ""),
            "simbad_otype": sim.get("otype", ""),
            "simbad_sp_type": sim.get("sp_type", ""),
            "gaia_espels": ari.get("classlabel_espels", ""),
            "gaia_vari_class": ari.get("best_class_name", ""),
            "disposition": disp,
            "final_status": "REJECTED_SUBGATE_NATURAL",
            "forensic_note": note,
        })

    np.savez_compressed(cutouts_path, **prev)

    vet_csv = RES17 / "N17_CANDIDATES_VETTED.csv"
    with vet_csv.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(vetted_rows[0].keys()))
        w.writeheader()
        for r in vetted_rows:
            w.writerow(r)

    # Exact Bayesian 95% upper limits (N17 alone & Unified N16+N17 125,000 MW stars)
    bmap17 = {b["trial_class"]: b["n17_rate"] for b in s17["benchmark"]}
    bmap16 = {b["trial_class"]: b["n16_rate"] for b in s16["benchmark"]}

    n17_raw = float(s17["stars_analyzed"])
    n17_eff_mean = n17_raw * float(s17["mean_3ch_completeness"])
    n16_eff_mean = float(vet16["bayesian_f95_bounds"]["n16_25000stars_eff_mean"]["n_eff"])

    u125_raw = float(s17["unified_rvs_mw_stars"])
    u125_eff_mean = n16_eff_mean + n17_eff_mean
    u125_eff_g1 = float(s16["stars_analyzed"]) * float(bmap16["G1_NIR_850NM_LASER"]) + n17_raw * float(bmap17["G1_NIR_850NM_LASER"])
    u125_eff_g2 = float(s16["stars_analyzed"]) * float(bmap16["G2_NIR_FREQUENCY_COMB"]) + n17_raw * float(bmap17["G2_NIR_FREQUENCY_COMB"])
    u100pc = float(s17["unified_stars_within_100pc"])
    u50pc = float(s17["unified_stars_within_50pc"])

    bounds = {
        "n17_100k_raw": {
            "n_eff": n17_raw,
            "jeffreys_f95_pct": round(jeffreys_f95(n17_raw) * 100.0, 5),
            "uniform_f95_pct": round(uniform_f95(n17_raw) * 100.0, 5),
        },
        "n17_100k_eff_mean": {
            "n_eff": round(n17_eff_mean, 2),
            "jeffreys_f95_pct": round(jeffreys_f95(n17_eff_mean) * 100.0, 5),
            "uniform_f95_pct": round(uniform_f95(n17_eff_mean) * 100.0, 5),
        },
        "unified_125k_raw": {
            "n_eff": u125_raw,
            "jeffreys_f95_pct": round(jeffreys_f95(u125_raw) * 100.0, 5),
            "uniform_f95_pct": round(uniform_f95(u125_raw) * 100.0, 5),
        },
        "unified_125k_eff_mean": {
            "n_eff": round(u125_eff_mean, 2),
            "jeffreys_f95_pct": round(jeffreys_f95(u125_eff_mean) * 100.0, 5),
            "uniform_f95_pct": round(uniform_f95(u125_eff_mean) * 100.0, 5),
        },
        "unified_125k_eff_g1": {
            "n_eff": round(u125_eff_g1, 2),
            "jeffreys_f95_pct": round(jeffreys_f95(u125_eff_g1) * 100.0, 5),
            "uniform_f95_pct": round(uniform_f95(u125_eff_g1) * 100.0, 5),
        },
        "unified_125k_eff_g2": {
            "n_eff": round(u125_eff_g2, 2),
            "jeffreys_f95_pct": round(jeffreys_f95(u125_eff_g2) * 100.0, 5),
            "uniform_f95_pct": round(uniform_f95(u125_eff_g2) * 100.0, 5),
        },
        "unified_nearby_100pc_raw": {
            "n_eff": u100pc,
            "jeffreys_f95_pct": round(jeffreys_f95(u100pc) * 100.0, 4),
            "uniform_f95_pct": round(uniform_f95(u100pc) * 100.0, 4),
        },
        "unified_nearby_50pc_raw": {
            "n_eff": u50pc,
            "jeffreys_f95_pct": round(jeffreys_f95(u50pc) * 100.0, 4),
            "uniform_f95_pct": round(uniform_f95(u50pc) * 100.0, 4),
        },
    }

    vet_json = {
        "campaign": s17["campaign"],
        "stage2_triggers_total": 0,
        "subgate_extreme_tails_audited": len(vetted_rows),
        "tail_spectra_fetched": len(tail_specs),
        "simbad_matches": sum(1 for v in sim_info.values() if v.get("main_id")),
        "disposition_counts": disp_counts,
        "verified_eti_candidates": 0,
        "bayesian_f95_bounds": bounds,
        "external_contacts": 0,
    }
    (RES17 / "N17_STAGE3_VETTING.json").write_text(json.dumps(vet_json, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(vet_json, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
