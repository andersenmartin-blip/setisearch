#!/usr/bin/env python3
"""Stage 3 Forensic Vetting & Exact Bayesian Bounds for Spor N16 (25,000 Gaia DR3 RVS)."""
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
INP16 = ROOT / "inputs_n16_20261128"
RES16 = WS16 / "results"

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
            req = urllib.request.Request(url, data=data, headers={"User-Agent": "SETI-N16-Stage3/1.0"})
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
            req = urllib.request.Request(f"{SIMBAD_TAP}?{q}", headers={"User-Agent": "SETI-N16-Stage3/1.0"})
            txt = urllib.request.urlopen(req, timeout=20).read().decode("utf-8", errors="ignore")
            rows = list(csv.DictReader(io.StringIO(txt)))
            if rows:
                return rows[0]
            return {}
        except Exception:
            time.sleep(0.7)
    return {}


def fetch_tail_spectra_from_cdn(target_sids: set[int]) -> dict[int, tuple[np.ndarray, np.ndarray]]:
    """Locate each tail star's CDN shard via HEALPix level-8 (sid >> 43) and stream in RAM with MD5 check."""
    cat = json.loads((INP16 / "n16_shard_catalog.json").read_text(encoding="utf-8"))
    shards85 = cat["shards"][:85]
    needed_shards = []
    for sh in shards85:
        m = SHARD_RE.search(sh["filename"])
        if not m:
            continue
        lo, hi = int(m.group(1)), int(m.group(2))
        if any(lo <= (sid >> 43) <= hi for sid in target_sids):
            needed_shards.append(sh)

    out: dict[int, tuple[np.ndarray, np.ndarray]] = {}
    for sh in needed_shards:
        raw_gz = urllib.request.urlopen(
            urllib.request.Request(sh["url"], headers={"User-Agent": "SETI-N16-Stage3/1.0"}), timeout=45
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
    ew_ha = ari.get("ew_espels_halpha") or ""
    nss = ari.get("nss_model") or ""
    var_cls = ari.get("best_class_name") or ""
    otype = (simbad.get("otype") or "").strip()
    sptype = (simbad.get("sp_type") or "").strip()

    if chan == "G2_TAIL":
        return (
            "GAUSSIAN_LOOK_ELSEWHERE_SUB_THRESHOLD",
            f"Max 25,000-star comb statistic Z={row['g2_comb_z']} < 7.5 gate; expected extreme-value noise tail across 25,000 x 213 comb frequencies (SIMBAD otype={otype or 'none'}).",
        )
    if chan == "G3_TAIL" and 868.10 <= lam <= 868.50:
        return (
            "PHOTOSPHERIC_NI_FEI_MULTIPLET_868NM",
            f"Photospheric high-excitation N I (868.028/868.340 nm) & Fe I/Si I blend in warm A/F atmosphere (Teff={teff:.0f} K, Sp={sptype or otype or 'A/F'}); rejected by Stage 2 gates.",
        )
    if (
        "LPV" in var_cls
        or (math.isfinite(bprp) and bprp >= 3.2)
        or (math.isfinite(teff) and teff < 3600)
        or any(k in otype for k in ("Mi*", "C*", "S*", "LP*", "RGB", "RG*", "V*"))
    ):
        return (
            "COOL_MIRA_LPV_OR_MOLECULAR_TIO_CN",
            f"Evolved LPV / Mira / molecular TiO-CN photospheric mismatch (BP-RP={bprp:.2f}, Teff={teff:.0f} K, vari={var_cls or 'none'}, SIMBAD={otype or 'none'}, Sp={sptype or 'none'}).",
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
            f"Near Paschen P13-P17 or Ca II triplet wing (lam={lam:.2f} nm, Teff={teff:.0f} K, Halpha_EW={ew_ha or 'na'}, ESPELS={espl or 'none'}, SIMBAD={otype or 'none'}).",
        )
    if ruwe >= 1.4 or nss or "SB" in otype or "**" in otype or int(row["deblended_ccds"]) > 0:
        return (
            "BINARY_SB2_OR_DEBLENDED_WING",
            f"Astrometric/spectroscopic binarity or deblending residual (RUWE={ruwe:.2f}, deblended_ccds={row['deblended_ccds']}, NSS={nss or 'none'}, SIMBAD={otype or 'none'}).",
        )
    return (
        "PHOTOSPHERIC_METALLIC_OR_VAR_TAIL",
        f"Sub-threshold metallic line / stellar variability wing residual (lam={lam:.2f} nm, vari={var_cls or 'none'}, SIMBAD={otype or 'none'}); rejected by Stage 2 gates.",
    )


def main() -> int:
    s16 = json.loads((RES16 / "N16_ANALYZER_SUMMARY.json").read_text(encoding="utf-8"))
    with (RES16 / "N16_STAGE2_TRIGGERS.csv").open("r", encoding="utf-8") as fh:
        stage2_rows = list(csv.DictReader(fh))
    if len(stage2_rows) != 0 or s16["stage2_triggers_total"] != 0:
        raise RuntimeError(f"Expected 0 Stage 2 triggers from analyzer summary, found {len(stage2_rows)}")

    with (RES16 / "N16_STAR_SUMMARY.csv").open("r", encoding="utf-8") as fh:
        stars = list(csv.DictReader(fh))

    top_g1 = sorted(stars, key=lambda r: -float(r["g1_max_z"]))[:5]
    top_g2 = sorted(stars, key=lambda r: -float(r["g2_comb_z"]))[:5]
    top_g3 = sorted(stars, key=lambda r: float(r["g3_min_z"]))[:5]

    tails = (
        [("G1_TAIL", r) for r in top_g1]
        + [("G2_TAIL", r) for r in top_g2]
        + [("G3_TAIL", r) for r in top_g3]
    )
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
    seen_coords: dict[int, tuple[str, str]] = {int(r["source_id"]): (r["ra"], r["dec"]) for _, r in tails}
    for sid, (ra, dec) in seen_coords.items():
        sim_info[sid] = query_simbad_cone(ra, dec)

    tail_specs = fetch_tail_spectra_from_cdn(set(tail_sids))
    cutouts_path = RES16 / "n16_cutouts.npz"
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
        lam_val = row["g1_lam_nm"] if chan == "G1_TAIL" else row["g2_df_ghz"] if chan == "G2_TAIL" else row["g3_lam_nm"]
        vetted_rows.append({
            "source_id": sid,
            "tail_channel": chan,
            "ra": row["ra"],
            "dec": row["dec"],
            "dist_pc": row["dist_pc"],
            "bp_rp": row["bp_rp"],
            "teff_k": row["teff_k"],
            "ruwe": row["ruwe"],
            "deblended_ccds": row["deblended_ccds"],
            "z_statistic": z_val,
            "peak_lam_or_df": lam_val,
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

    vet_csv = RES16 / "N16_CANDIDATES_VETTED.csv"
    with vet_csv.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(vetted_rows[0].keys()))
        w.writeheader()
        for r in vetted_rows:
            w.writerow(r)

    bmap = {b["trial_class"]: b["n16_rate"] for b in s16["benchmark"]}
    n_tot = float(s16["stars_analyzed"])
    n_eff_mean = n_tot * float(s16["mean_3ch_completeness"])
    n_eff_g1 = n_tot * float(bmap["G1_NIR_850NM_LASER"])
    n_eff_g2 = n_tot * float(bmap["G2_NIR_FREQUENCY_COMB"])
    n_100 = float(s16["stars_within_100pc"])
    n_50 = float(s16["stars_within_50pc"])

    bounds = {
        "n16_25000stars_raw": {
            "n_eff": n_tot,
            "jeffreys_f95_pct": round(jeffreys_f95(n_tot) * 100.0, 5),
            "uniform_f95_pct": round(uniform_f95(n_tot) * 100.0, 5),
        },
        "n16_25000stars_eff_mean": {
            "n_eff": round(n_eff_mean, 2),
            "jeffreys_f95_pct": round(jeffreys_f95(n_eff_mean) * 100.0, 5),
            "uniform_f95_pct": round(uniform_f95(n_eff_mean) * 100.0, 5),
        },
        "n16_25000stars_eff_g1": {
            "n_eff": round(n_eff_g1, 2),
            "jeffreys_f95_pct": round(jeffreys_f95(n_eff_g1) * 100.0, 5),
            "uniform_f95_pct": round(uniform_f95(n_eff_g1) * 100.0, 5),
        },
        "n16_25000stars_eff_g2": {
            "n_eff": round(n_eff_g2, 2),
            "jeffreys_f95_pct": round(jeffreys_f95(n_eff_g2) * 100.0, 5),
            "uniform_f95_pct": round(uniform_f95(n_eff_g2) * 100.0, 5),
        },
        "n16_nearby_100pc_raw": {
            "n_eff": n_100,
            "jeffreys_f95_pct": round(jeffreys_f95(n_100) * 100.0, 4),
            "uniform_f95_pct": round(uniform_f95(n_100) * 100.0, 4),
        },
        "n16_nearby_50pc_raw": {
            "n_eff": n_50,
            "jeffreys_f95_pct": round(jeffreys_f95(n_50) * 100.0, 4),
            "uniform_f95_pct": round(uniform_f95(n_50) * 100.0, 4),
        },
    }

    vet_json = {
        "campaign": s16["campaign"],
        "stage2_triggers_total": 0,
        "subgate_extreme_tails_audited": len(vetted_rows),
        "tail_spectra_fetched": len(tail_specs),
        "simbad_matches": sum(1 for v in sim_info.values() if v.get("main_id")),
        "disposition_counts": disp_counts,
        "verified_eti_candidates": 0,
        "bayesian_f95_bounds": bounds,
        "external_contacts": 0,
    }
    (RES16 / "N16_STAGE3_VETTING.json").write_text(json.dumps(vet_json, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(vet_json, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
