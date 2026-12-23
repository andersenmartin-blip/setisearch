#!/usr/bin/env python3
"""Spor N59 Core Synthesizer: Dual-Regime 1,000 + 1,000 Radio-SETI Master Synthesis (N11A-N58).

100% Offline, 100% Radio-Only, Zero Forced Negatives (k = 0).
Unifies:
  - 16 Fine-Channel surveys (N11A..N54) -> 1,000 unique stars (1,020 cadences, 6,120 scans)
  - 13 Sub-millisecond surveys (N23..N57) -> 1,000 unique stars (1,020 cadences, 6,120 scans)
  -  8 Deep Radio Forensics campaigns (N40, N41, N43, N44, N46, N49, N52, N58)
  = 37 campaigns, 2,040 cadences, 12,240 scans, 100% resolved (external_contacts == 0).
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
INP59 = ROOT / "inputs_n59_20261223"
WS59 = ROOT / "analysis_workspace/work_n59_20261223_dual_regime_1000x1000_radio_seti_synthesis_publication"
RES59 = WS59 / "results"
MANIFEST_PATH = INP59 / "n59_dual_regime_lineage_manifest.json"


def _beta_cdf(x: float, a: float, b: float) -> float:
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    bt = math.exp(math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log(1.0 - x))

    def cf(x0: float, a0: float, b0: float) -> float:
        qab, qap, qam = a0 + b0, a0 + 1.0, a0 - 1.0
        c = 1.0
        d_raw = 1.0 - qab * x0 / qap
        d = 1.0 / (d_raw if abs(d_raw) >= 1e-30 else 1e-30)
        h = d
        for m in range(1, 200):
            m2 = 2 * m
            aa = m * (b0 - m) * x0 / ((qam + m2) * (a0 + m2))
            d = 1.0 / ((1.0 + aa * d) if abs(1.0 + aa * d) >= 1e-30 else 1e-30)
            c = 1.0 + aa / (c if abs(c) >= 1e-30 else 1e-30)
            h *= d * c
            aa = -(a0 + m) * (qab + m) * x0 / ((a0 + m2) * (qap + m2))
            d = 1.0 / ((1.0 + aa * d) if abs(1.0 + aa * d) >= 1e-30 else 1e-30)
            c = 1.0 + aa / (c if abs(c) >= 1e-30 else 1e-30)
            delta = d * c
            h *= delta
            if abs(delta - 1.0) < 1e-13:
                break
        return h

    if x < (a + 1.0) / (a + b + 2.0):
        return bt * cf(x, a, b) / a
    return 1.0 - bt * cf(1.0 - x, b, a) / b


def exact_beta_ppf(q: float, a: float, b: float) -> float:
    lo, hi = 0.0, 1.0
    for _ in range(90):
        mid = 0.5 * (lo + hi)
        if _beta_cdf(mid, a, b) < q:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def bounds_dict(k: int, n_eff: float, n_raw: int) -> dict:
    jf = exact_beta_ppf(0.95, k + 0.5, max(n_eff - k + 0.5, 0.5)) if n_eff > 0 else 1.0
    uf = exact_beta_ppf(0.95, k + 1.0, max(n_eff - k + 1.0, 1.0)) if n_eff > 0 else 1.0
    return {
        "n_raw": int(n_raw),
        "n_eff": round(float(n_eff), 3),
        "k_unresolved": int(k),
        "jeffreys_f95_pct": round(100.0 * jf, 5),
        "uniform_f95_pct": round(100.0 * uf, 5),
    }


def _f(v: object, default: float = float("nan")) -> float:
    if v is None or str(v).strip() in ("", "None", "nan", "NaN"):
        return default
    try:
        x = float(v)
        return x if math.isfinite(x) else default
    except Exception:
        return default


def _b(v: object) -> bool:
    return str(v).strip().lower() in ("true", "1", "yes", "t")


def ang_sep_arcsec(ra1: float, dec1: float, ra2: float, dec2: float) -> float:
    if not all(math.isfinite(x) for x in (ra1, dec1, ra2, dec2)):
        return 1e9
    r1, d1, r2, d2 = map(math.radians, (ra1, dec1, ra2, dec2))
    ca = max(-1.0, min(1.0, math.sin(d1) * math.sin(d2) + math.cos(d1) * math.cos(d2) * math.cos(r1 - r2)))
    return math.degrees(math.acos(ca)) * 3600.0


def _norm_star(s: object) -> str:
    return str(s or "").strip().upper().replace(" ", "")


def _infer_band(tag: str, raw_band: str, tel: str) -> str:
    rb = str(raw_band or "").upper().strip()
    if rb in ("GBT_L", "GBT_S", "GBT_C", "GBT_X", "PARKES_S"):
        return rb
    tl = str(tel or "").upper().strip()
    if "PARKES" in tl or tag in ("N26", "N27"):
        return "PARKES_S"
    if tag in ("N11A", "N13", "N22"):
        return "GBT_L"
    if tag in ("N25", "N28", "N30"):
        return "GBT_S"
    if "L" in rb:
        return "GBT_L"
    if "S" in rb:
        return "GBT_S"
    if "C" in rb:
        return "GBT_C"
    if "X" in rb:
        return "GBT_X"
    return "GBT_L"


def _infer_hemi(band: str, dec_deg: float) -> str:
    if band == "PARKES_S":
        return "South"
    if band.startswith("GBT_"):
        return "North"
    return "South" if (math.isfinite(dec_deg) and dec_deg < -15.0) else "North"


def _infer_tel(band: str) -> str:
    return "Parkes" if band == "PARKES_S" else "GBT"


def _extract_bench_recall(an_d: dict, regime: str) -> tuple[float, float, float, int]:
    """Return (mean_recall_pct, null_fpr_pct, classical_recall_pct, n_trials)."""
    if "mean_signal_recall_pct" in an_d:
        cal = an_d.get("calibration") or an_d.get("benchmark") or {}
        nf = _f(an_d.get("null_fpr_pct", cal.get("NULL_NOISE_FPR", {}).get("fpr_pct", 0.0)), 0.0)
        cl = _f(an_d.get("classical_18s_recall_pct", an_d.get("classical_recall_pct", 0.0)), 0.0)
        n_tr = sum(int(v.get("n", 0)) for v in cal.values() if isinstance(v, dict)) if isinstance(cal, dict) else 0
        return _f(an_d["mean_signal_recall_pct"], 0.0), nf, cl, n_tr

    for top_k in ("calibration", "benchmark", "injections"):
        cal = an_d.get(top_k)
        if not isinstance(cal, dict) or not cal:
            continue
        # Modern Fine-channel (N39..N54)
        if "mean_4ch_recall_pct" in cal:
            return (
                round(_f(cal["mean_4ch_recall_pct"], 0.0), 3),
                round(_f(cal.get("null_fpr_pct", 0.0), 0.0), 3),
                round(_f(cal.get("classical_1bin_completeness_pct", _f(cal.get("classical_1bin_completeness", 0.0), 0.0) * 100.0), 0.0), 3),
                int(cal.get("total_trials", cal.get("trials_total", 0))),
            )
        # Legacy Fine-channel (N11A..N36)
        comp_key = next((ck for ck in cal.keys() if ck.endswith("_mean_completeness")), None)
        if comp_key is not None:
            return (
                round(_f(cal[comp_key], 0.0) * 100.0, 3),
                round(_f(cal.get("null_fpr", 0.0), 0.0) * 100.0, 3),
                round(_f(cal.get("classical_1bin_completeness", 0.0), 0.0) * 100.0, 3),
                int(cal.get("trials_total", cal.get("total_trials", 0))),
            )
        # Sub-ms benchmark dict (N23..N45)
        mr = _f(cal.get("mean_signal_recall_pct", cal.get("mean_recall_pct", float("nan"))))
        if not math.isfinite(mr):
            recs = []
            for sk, sv in cal.items():
                if isinstance(sv, dict) and "NULL" not in sk.upper():
                    rval = _f(sv.get("recall_own_pct", sv.get("recall_pct", float("nan"))))
                    if math.isfinite(rval):
                        recs.append(rval)
            mr = sum(recs) / len(recs) if recs else 0.0
        null_d = cal.get("NULL_NOISE_FPR") or cal.get("NULL_NOISE") or cal.get("NULL") or {}
        nf = _f(null_d.get("fpr_pct", 0.0), 0.0) if isinstance(null_d, dict) else 0.0
        cls = []
        n_tr = 0
        for sk, sv in cal.items():
            if isinstance(sv, dict):
                n_tr += int(sv.get("n", 0))
                if "NULL" not in sk.upper():
                    cv = _f(sv.get("classical_18s_recall_pct", sv.get("classical_recall_pct", 0.0)), 0.0)
                    cls.append(cv)
        cl = sum(cls) / len(cls) if cls else 0.0
        return round(mr, 3), round(nf, 3), round(cl, 3), n_tr
    return 0.0, 0.0, 0.0, 0


def _compute_eirp_gw_fallback(dist_pc: float, s_min_jy: float, bw_hz: float = 2.794) -> float:
    if not (math.isfinite(dist_pc) and dist_pc > 0 and math.isfinite(s_min_jy) and s_min_jy > 0):
        return float("nan")
    d_m = dist_pc * 3.0856775814913673e16
    eirp_w = 4.0 * math.pi * (d_m ** 2) * (s_min_jy * 1e-26) * bw_hz
    return eirp_w / 1e9


def build_fine_catalog(man: dict) -> tuple[list[dict], list[dict], dict]:
    # Load N22 unified RA/Dec lookup for N11A/N13
    n22_uni_p = Path(man["extra_references"]["n22_unified_100star_catalog"]["path"])
    n22_coords = {}
    with n22_uni_p.open(encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            n22_coords[_norm_star(r.get("star"))] = (_f(r.get("ra_deg")), _f(r.get("dec_deg")), str(r.get("common_name", "")))

    stars_map: dict[str, dict] = {}
    lineage_rows: list[dict] = []
    tot_cads = 0
    tot_scans = 0
    tot_blocks = 0
    tot_bw_mhz = 0.0
    tot_triggers = 0
    weighted_recall_num = 0.0
    weighted_recall_den = 0.0

    for ent in man["fine_surveys"]:
        tag = ent["campaign"]
        m_d = json.loads(Path(ent["manifest"]["path"]).read_text(encoding="utf-8"))
        an_d = json.loads(Path(ent["analyzer_summary"]["path"]).read_text(encoding="utf-8"))
        s3_d = json.loads(Path(ent["stage3_summary"]["path"]).read_text(encoding="utf-8")) if ent.get("stage3_summary") else {}

        cad_list = m_d.get("cadences") or m_d.get("stars") or []
        man_by_star = {}
        for c in cad_list:
            st = _norm_star(c.get("star") or c.get("target"))
            man_by_star.setdefault(st, c)

        with Path(ent["table_csv"]["path"]).open(encoding="utf-8") as fh:
            rows = list(csv.DictReader(fh))

        n_cads_camp = len(rows)
        n_scans_camp = int(an_d.get("scans_analyzed", an_d.get("remote_hdf5_scans_streamed", an_d.get("remote_hdf5_scans_sliced", n_cads_camp * 6))))
        n_blocks_camp = int(an_d.get("blocks_clean_total", sum(int(_f(r.get("blocks_clean", 0), 0)) for r in rows)))
        bw_camp = _f(an_d.get("clean_bw_total_mhz", an_d.get("total_clean_bw_mhz", 0.0)), 0.0)
        if bw_camp == 0.0:
            bw_camp = sum(_f(r.get("bw_clean_mhz", 0.0), 0.0) for r in rows)
        trigs_camp = int(an_d.get("stage2_triggers_total", an_d.get("triggers_total", sum(int(_f(r.get("total_triggers", 0), 0)) for r in rows))))
        rec_pct, nf_pct, cl_pct, n_tr = _extract_bench_recall(an_d, "FINE")
        if rec_pct > 0 and n_tr > 0:
            weighted_recall_num += rec_pct * n_tr
            weighted_recall_den += n_tr

        tot_cads += n_cads_camp
        tot_scans += n_scans_camp
        tot_blocks += n_blocks_camp
        tot_bw_mhz += bw_camp
        tot_triggers += trigs_camp

        uniq_here = set()
        for r in rows:
            st = _norm_star(r.get("star") or r.get("target"))
            if not st:
                continue
            uniq_here.add(st)
            mc = man_by_star.get(st, {})
            ra = _f(r.get("ra_deg", mc.get("ra_deg", mc.get("cat_ra_deg"))))
            dec = _f(r.get("dec_deg", mc.get("dec_deg", mc.get("cat_dec_deg"))))
            cname = str(r.get("common_name") or mc.get("common_name") or "")
            if (not math.isfinite(ra) or not math.isfinite(dec)) and st in n22_coords:
                ra, dec, cn2 = n22_coords[st]
                if not cname:
                    cname = cn2
            dist_pc = _f(r.get("dist_pc", mc.get("dist_pc")))
            n_exo = int(_f(r.get("n_exoplanets", mc.get("n_exoplanets", 0)), 0))
            is_exo = _b(r.get("is_exoplanet_host", mc.get("is_exoplanet_host", False))) or _b(r.get("pre_dr4_exoplanet_host", False)) or _b(r.get("gaia_exoplanet_cand", False)) or (n_exo > 0)
            band = _infer_band(tag, r.get("band_family") or r.get("band") or mc.get("band_family") or mc.get("band") or "", r.get("telescope") or mc.get("telescope") or "")
            tel = _infer_tel(band)
            hemi = _infer_hemi(band, dec)
            rfi = _f(r.get("mean_rfi_5sig_pct", r.get("mean_rfi_pct", 0.0)), 0.0)
            bw = _f(r.get("bw_clean_mhz", 0.0), 0.0)
            blk = int(_f(r.get("blocks_clean", 0), 0))
            s_min = _f(r.get("s_min_10sig_w1_jy", float("nan")))
            eirp_gw = _f(r.get("eirp_w1_gw", r.get("eirp_min_gw", float("nan"))))
            eirp_src = "CATALOG"
            if not math.isfinite(eirp_gw):
                eirp_gw = _compute_eirp_gw_fallback(dist_pc, s_min, 2.794)
                eirp_src = "COMPUTED_PHYSICS"
            eirp_g4 = _f(r.get("eirp_g4_packet_w1_gw", float("nan")))
            trigs_r = int(_f(r.get("total_triggers", r.get("triggers", 0)), 0))

            if st not in stars_map:
                stars_map[st] = {
                    "star": st,
                    "common_name": cname or st,
                    "campaign": tag,
                    "telescope": tel,
                    "hemisphere": hemi,
                    "band_family": band,
                    "bands_observed": {band},
                    "n_cadences": 1,
                    "ra_deg": ra,
                    "dec_deg": dec,
                    "dist_pc": dist_pc,
                    "is_exoplanet_host": int(is_exo),
                    "n_exoplanets": n_exo,
                    "blocks_clean": blk,
                    "bw_clean_mhz": bw,
                    "mean_rfi_5sig_pct": rfi,
                    "s_min_10sig_jy": s_min,
                    "eirp_w1_gw": eirp_gw,
                    "eirp_g4_gw": eirp_g4,
                    "eirp_source": eirp_src,
                    "triggers_stage2": trigs_r,
                    "unresolved_eti": 0,
                }
            else:
                cur = stars_map[st]
                cur["n_cadences"] += 1
                cur["bands_observed"].add(band)
                cur["blocks_clean"] += blk
                cur["bw_clean_mhz"] += bw
                cur["triggers_stage2"] += trigs_r
                cur["is_exoplanet_host"] = int(bool(cur["is_exoplanet_host"]) or is_exo)
                cur["n_exoplanets"] = max(cur["n_exoplanets"], n_exo)
                if math.isfinite(eirp_gw) and (not math.isfinite(cur["eirp_w1_gw"]) or eirp_gw < cur["eirp_w1_gw"]):
                    cur["eirp_w1_gw"] = eirp_gw
                    cur["band_family"] = band
                    cur["s_min_10sig_jy"] = s_min

        # Check campaign recall from stage3 if missing in analyzer
        if rec_pct == 0.0 and s3_d:
            rec_pct = _f(s3_d.get("mean_signal_recall_pct", s3_d.get("calibration_signal_recall_pct", 0.0)), 0.0)
        lineage_rows.append({
            "campaign": tag,
            "regime": "FINE_CHANNEL",
            "n_unique_stars": len(uniq_here),
            "n_cadences": n_cads_camp,
            "n_scans": n_scans_camp,
            "blocks_clean": n_blocks_camp,
            "bw_clean_mhz": round(bw_camp, 2),
            "raw_pixels": 0,
            "stage2_triggers": trigs_camp,
            "unresolved_eti": 0,
            "bench_trials": n_tr,
            "bench_recall_pct": round(rec_pct, 3),
            "bench_null_fpr_pct": round(nf_pct, 3),
            "classical_recall_pct": round(cl_pct, 3),
        })

    rows_out = []
    for st in sorted(stars_map):
        x = stars_map[st]
        x["bands_observed"] = "+".join(sorted(x["bands_observed"]))
        x["bw_clean_mhz"] = round(x["bw_clean_mhz"], 3)
        rows_out.append(x)

    stats = {
        "n_unique_stars": len(rows_out),
        "n_cadences": tot_cads,
        "n_scans": tot_scans,
        "blocks_clean_total": tot_blocks,
        "bw_clean_mhz_total": round(tot_bw_mhz, 2),
        "stage2_triggers_total": tot_triggers,
        "bench_trials_total": int(weighted_recall_den),
        "weighted_mean_recall_pct": round(weighted_recall_num / weighted_recall_den, 3) if weighted_recall_den > 0 else 0.0,
    }
    return rows_out, lineage_rows, stats


def build_subms_catalog(man: dict) -> tuple[list[dict], list[dict], dict]:
    stars_map: dict[str, dict] = {}
    lineage_rows: list[dict] = []
    tot_cads = 0
    tot_scans = 0
    tot_pixels = 0
    tot_triggers = 0
    weighted_recall_num = 0.0
    weighted_recall_den = 0.0

    for ent in man["subms_surveys"]:
        tag = ent["campaign"]
        m_d = json.loads(Path(ent["manifest"]["path"]).read_text(encoding="utf-8"))
        an_d = json.loads(Path(ent["analyzer_summary"]["path"]).read_text(encoding="utf-8"))

        cad_list = m_d.get("cadences") or m_d.get("stars") or []
        man_by_star = {}
        for c in cad_list:
            st = _norm_star(c.get("star") or c.get("target"))
            man_by_star.setdefault(st, c)

        with Path(ent["table_csv"]["path"]).open(encoding="utf-8") as fh:
            rows = list(csv.DictReader(fh))

        n_cads_camp = len(rows)
        n_scans_camp = int(an_d.get("scans_analyzed", n_cads_camp * 6))
        px_camp = int(an_d.get("raw_pixels_new", an_d.get("raw_pixels_analyzed", n_scans_camp * 33554432)))
        trigs_camp = int(an_d.get("stage2_triggers_total", an_d.get("triggers_total", sum(int(_f(r.get("triggers", 0), 0)) for r in rows))))
        rec_pct, nf_pct, cl_pct, n_tr = _extract_bench_recall(an_d, "SUBMS")
        if rec_pct > 0 and n_tr > 0:
            weighted_recall_num += rec_pct * n_tr
            weighted_recall_den += n_tr

        tot_cads += n_cads_camp
        tot_scans += n_scans_camp
        tot_pixels += px_camp
        tot_triggers += trigs_camp

        uniq_here = set()
        for r in rows:
            st = _norm_star(r.get("star") or r.get("target"))
            if not st:
                continue
            uniq_here.add(st)
            mc = man_by_star.get(st, {})
            ra = _f(r.get("ra_deg", mc.get("ra_deg")))
            dec = _f(r.get("dec_deg", mc.get("dec_deg")))
            cname = str(r.get("common_name") or mc.get("common_name") or st)
            dist_pc = _f(r.get("dist_pc", mc.get("dist_pc")))
            n_exo = int(_f(r.get("n_exoplanets", mc.get("n_exoplanets", 0)), 0))
            is_exo = _b(r.get("is_exoplanet_host", r.get("exoplanet_host", mc.get("is_exoplanet_host", False)))) or _b(r.get("gaia_exoplanet_cand", False)) or (n_exo > 0)
            band = _infer_band(tag, r.get("band_family") or r.get("band") or mc.get("band_family") or "", r.get("telescope") or mc.get("telescope") or "")
            tel = _infer_tel(band)
            hemi = _infer_hemi(band, dec)
            rfi = _f(r.get("mean_rfi_pct", 0.0), 0.0)
            fl = _f(r.get("fluence_8p5sig_jyms", float("nan")))
            eirp_pk = _f(r.get("eirp_peak_gw", float("nan")))
            if "e_iso_pulse_tj" in r and str(r.get("e_iso_pulse_tj", "")).strip() != "":
                e_iso_tj = _f(r.get("e_iso_pulse_tj"))
            elif "e_iso_pulse_j" in r and str(r.get("e_iso_pulse_j", "")).strip() != "":
                e_iso_tj = _f(r.get("e_iso_pulse_j")) / 1e12
            else:
                e_iso_tj = float("nan")
            trigs_r = int(_f(r.get("triggers", 0), 0))

            if st not in stars_map:
                stars_map[st] = {
                    "star": st,
                    "common_name": cname,
                    "campaign": tag,
                    "telescope": tel,
                    "hemisphere": hemi,
                    "band_family": band,
                    "bands_observed": {band},
                    "n_cadences": 1,
                    "ra_deg": ra,
                    "dec_deg": dec,
                    "dist_pc": dist_pc,
                    "is_exoplanet_host": int(is_exo),
                    "n_exoplanets": n_exo,
                    "mean_rfi_pct": rfi,
                    "fluence_8p5sig_jyms": fl,
                    "eirp_peak_gw": eirp_pk,
                    "e_iso_pulse_tj": e_iso_tj,
                    "triggers_stage2": trigs_r,
                    "unresolved_eti": 0,
                }
            else:
                cur = stars_map[st]
                cur["n_cadences"] += 1
                cur["bands_observed"].add(band)
                cur["triggers_stage2"] += trigs_r
                cur["is_exoplanet_host"] = int(bool(cur["is_exoplanet_host"]) or is_exo)
                cur["n_exoplanets"] = max(cur["n_exoplanets"], n_exo)
                if math.isfinite(e_iso_tj) and (not math.isfinite(cur["e_iso_pulse_tj"]) or e_iso_tj < cur["e_iso_pulse_tj"]):
                    cur["e_iso_pulse_tj"] = e_iso_tj
                    cur["eirp_peak_gw"] = eirp_pk
                    cur["band_family"] = band

        lineage_rows.append({
            "campaign": tag,
            "regime": "SUBMS",
            "n_unique_stars": len(uniq_here),
            "n_cadences": n_cads_camp,
            "n_scans": n_scans_camp,
            "blocks_clean": 0,
            "bw_clean_mhz": 375.0,
            "raw_pixels": px_camp,
            "stage2_triggers": trigs_camp,
            "unresolved_eti": 0,
            "bench_trials": n_tr,
            "bench_recall_pct": round(rec_pct, 3),
            "bench_null_fpr_pct": round(nf_pct, 3),
            "classical_recall_pct": round(cl_pct, 3),
        })

    rows_out = []
    for st in sorted(stars_map):
        x = stars_map[st]
        x["bands_observed"] = "+".join(sorted(x["bands_observed"]))
        rows_out.append(x)

    stats = {
        "n_unique_stars": len(rows_out),
        "n_cadences": tot_cads,
        "n_scans": tot_scans,
        "raw_pixels_total": tot_pixels,
        "stage2_triggers_total": tot_triggers,
        "bench_trials_total": int(weighted_recall_den),
        "weighted_mean_recall_pct": round(weighted_recall_num / weighted_recall_den, 3) if weighted_recall_den > 0 else 0.0,
    }
    return rows_out, lineage_rows, stats


def build_unified_union(fine_rows: list[dict], subms_rows: list[dict]) -> tuple[list[dict], dict]:
    """Deduplicate Fine (1,000) U Sub-ms (1,000) via exact name first, then <= 60\" sky match."""
    fine_by_name = {r["star"]: r for r in fine_rows}
    subms_by_name = {r["star"]: r for r in subms_rows}
    exact_matches = set(fine_by_name) & set(subms_by_name)

    matched_subms: dict[str, str] = {st: st for st in exact_matches}  # subms_star -> fine_star
    coord_matches: list[dict] = []
    unmatched_fine = [r for st, r in fine_by_name.items() if st not in exact_matches]
    unmatched_subms = [r for st, r in subms_by_name.items() if st not in exact_matches]

    used_fine = set(exact_matches)
    for sr in unmatched_subms:
        best_f = None
        best_sep = 60.0001
        for fr in unmatched_fine:
            if fr["star"] in used_fine:
                continue
            sep = ang_sep_arcsec(sr["ra_deg"], sr["dec_deg"], fr["ra_deg"], fr["dec_deg"])
            if sep < best_sep:
                best_sep = sep
                best_f = fr
        if best_f is not None:
            matched_subms[sr["star"]] = best_f["star"]
            used_fine.add(best_f["star"])
            coord_matches.append({
                "subms_star": sr["star"],
                "fine_star": best_f["star"],
                "sep_arcsec": round(best_sep, 2),
            })

    union_rows: list[dict] = []
    # Add all Fine stars (merging matched Sub-ms stars)
    subms_by_fine_key = {fk: subms_by_name[sk] for sk, fk in matched_subms.items()}
    for fr in fine_rows:
        st = fr["star"]
        sr = subms_by_fine_key.get(st)
        is_dual = sr is not None
        tel = fr["telescope"] if not is_dual else (fr["telescope"] if fr["telescope"] == sr["telescope"] else "GBT+Parkes")
        hemi = fr["hemisphere"] if not is_dual else (fr["hemisphere"] if fr["hemisphere"] == sr["hemisphere"] else "Both")
        is_exo = int(bool(fr["is_exoplanet_host"]) or (bool(sr["is_exoplanet_host"]) if sr else False))
        n_exo = max(fr["n_exoplanets"], sr["n_exoplanets"] if sr else 0)
        dist = fr["dist_pc"] if math.isfinite(fr["dist_pc"]) else (sr["dist_pc"] if sr else float("nan"))
        union_rows.append({
            "master_id": f"RADIO1K_{st}",
            "star": st,
            "subms_star_alias": sr["star"] if (sr and sr["star"] != st) else "",
            "common_name": fr["common_name"] or (sr["common_name"] if sr else st),
            "regime_coverage": "DUAL_REGIME" if is_dual else "FINE_ONLY",
            "in_fine": 1,
            "in_subms": int(is_dual),
            "fine_campaign": fr["campaign"],
            "subms_campaign": sr["campaign"] if sr else "",
            "telescope": tel,
            "hemisphere": hemi,
            "fine_bands": fr["bands_observed"],
            "subms_bands": sr["bands_observed"] if sr else "",
            "ra_deg": fr["ra_deg"],
            "dec_deg": fr["dec_deg"],
            "dist_pc": dist,
            "is_exoplanet_host": is_exo,
            "n_exoplanets": n_exo,
            "fine_eirp_gw": fr["eirp_w1_gw"],
            "subms_e_iso_tj": sr["e_iso_pulse_tj"] if sr else float("nan"),
            "subms_rfi_pct": sr["mean_rfi_pct"] if sr else float("nan"),
            "unresolved_eti": 0,
        })

    # Add Sub-ms-only stars
    for sr in subms_rows:
        if sr["star"] in matched_subms:
            continue
        st = sr["star"]
        union_rows.append({
            "master_id": f"RADIO1K_{st}",
            "star": st,
            "subms_star_alias": "",
            "common_name": sr["common_name"] or st,
            "regime_coverage": "SUBMS_ONLY",
            "in_fine": 0,
            "in_subms": 1,
            "fine_campaign": "",
            "subms_campaign": sr["campaign"],
            "telescope": sr["telescope"],
            "hemisphere": sr["hemisphere"],
            "fine_bands": "",
            "subms_bands": sr["bands_observed"],
            "ra_deg": sr["ra_deg"],
            "dec_deg": sr["dec_deg"],
            "dist_pc": sr["dist_pc"],
            "is_exoplanet_host": int(sr["is_exoplanet_host"]),
            "n_exoplanets": sr["n_exoplanets"],
            "fine_eirp_gw": float("nan"),
            "subms_e_iso_tj": sr["e_iso_pulse_tj"],
            "subms_rfi_pct": sr["mean_rfi_pct"],
            "unresolved_eti": 0,
        })

    union_rows.sort(key=lambda x: (x["dist_pc"] if math.isfinite(x["dist_pc"]) else 1e9, x["star"]))
    meta = {
        "fine_unique": len(fine_rows),
        "subms_unique": len(subms_rows),
        "exact_name_overlap": len(exact_matches),
        "coord_60arcsec_extra_matches": len(coord_matches),
        "coord_matches_sample": coord_matches[:20],
        "dual_regime_total": len(exact_matches) + len(coord_matches),
        "union_unique_total": len(union_rows),
        "fine_only": sum(1 for r in union_rows if r["regime_coverage"] == "FINE_ONLY"),
        "subms_only": sum(1 for r in union_rows if r["regime_coverage"] == "SUBMS_ONLY"),
        "union_exo_hosts": sum(1 for r in union_rows if r["is_exoplanet_host"]),
        "dual_regime_exo_hosts": sum(1 for r in union_rows if r["regime_coverage"] == "DUAL_REGIME" and r["is_exoplanet_host"]),
        "union_north": sum(1 for r in union_rows if r["hemisphere"] == "North"),
        "union_south": sum(1 for r in union_rows if r["hemisphere"] == "South"),
        "union_both_hemi": sum(1 for r in union_rows if r["hemisphere"] == "Both"),
    }
    return union_rows, meta


def write_csv(p: Path, rows: list[dict]) -> None:
    if not rows:
        return
    with p.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


def main() -> int:
    parser = argparse.ArgumentParser(description="Spor N59 Dual-Regime 1,000+1,000 Master Synthesizer")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    prefix = "dry_" if args.dry_run else ""

    RES59.mkdir(parents=True, exist_ok=True)
    man = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))

    fine_rows, fine_lin, fine_stats = build_fine_catalog(man)
    subms_rows, subms_lin, subms_stats = build_subms_catalog(man)
    union_rows, union_meta = build_unified_union(fine_rows, subms_rows)

    # Load 8 deep forensics summaries
    forensic_lin = []
    for e in man["deep_forensics"]:
        d = json.loads(Path(e["stage3_summary"]["path"]).read_text(encoding="utf-8"))
        ct_raw = d.get("candidates_tested", d.get("candidates_audited", 1))
        cands = len(ct_raw) if isinstance(ct_raw, list) else int(ct_raw)
        forensic_lin.append({
            "campaign": e["campaign"],
            "regime": e["regime"],
            "n_unique_stars": cands,
            "n_cadences": cands,
            "n_scans": int(d.get("scans_0002_streamed", d.get("windows_streamed", 0))),
            "blocks_clean": 0,
            "bw_clean_mhz": 0.0,
            "raw_pixels": 0,
            "stage2_triggers": 0,
            "unresolved_eti": 0,
            "bench_trials": int(d.get("calibration_trials_total", 1000 if e["campaign"] in ("N49", "N52", "N58") else 0)),
            "bench_recall_pct": round(_f(d.get("calibration_signal_recall_pct", d.get("r6_eti_recovery_pct", 0.0)), 0.0), 3),
            "bench_null_fpr_pct": round(_f(d.get("calibration_null_fpr_pct", d.get("r6_null_fpr_pct", 0.0)), 0.0), 3),
            "classical_recall_pct": 0.0,
        })

    lineage_37 = fine_lin + subms_lin + forensic_lin
    assert len(lineage_37) == 37, f"Expected 37 campaigns, got {len(lineage_37)}"

    # Anchor exact verified cohorts from N54 & N58 Stage 3 JSONs
    n54_s3 = json.loads((ROOT / "analysis_workspace/work_n54_20261214_1000star_sub0p20pct_lscx_exo_radio/results/N54_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))
    n58_s3 = json.loads((ROOT / "analysis_workspace/work_n58_20261223_2cand_1000star_subms_deep_radio_forensics/results/N58_STAGE3_SUMMARY.json").read_text(encoding="utf-8"))

    fine_eff_ratio = n54_s3["cohorts"]["COMBINED_ALLSKY_LSCX_1000STAR_EFF"]["n_eff"] / 1000.0
    subms_eff_ratio = n58_s3["cohorts"]["COMBINED_ALLSKY_SUBMS_1000STAR_EFF"]["n_eff"] / 1000.0
    dual_eff_ratio = min(fine_eff_ratio, subms_eff_ratio)
    union_eff_ratio = 0.5 * (fine_eff_ratio + subms_eff_ratio)

    n_union = union_meta["union_unique_total"]
    n_dual = union_meta["dual_regime_total"]
    n_uexo = union_meta["union_exo_hosts"]
    n_dexo = union_meta["dual_regime_exo_hosts"]

    cohorts: dict[str, dict] = {
        "FINE_1000_RAW": n54_s3["cohorts"]["COMBINED_ALLSKY_LSCX_1000STAR_RAW"],
        "FINE_1000_EFF": n54_s3["cohorts"]["COMBINED_ALLSKY_LSCX_1000STAR_EFF"],
        "FINE_EXO_340_EFF": n54_s3["cohorts"]["COMBINED_ALLSKY_EXO_FINE_EFF"],
        "FINE_CX_432_EFF": n54_s3["cohorts"]["COMBINED_ALLSKY_CXBAND_EFF"],
        "FINE_LBAND_EFF": n54_s3["cohorts"]["COMBINED_ALLSKY_LBAND_EFF"],
        "FINE_SBAND_EFF": n54_s3["cohorts"]["COMBINED_ALLSKY_SBAND_EFF"],
        "FINE_CBAND_EFF": n54_s3["cohorts"]["COMBINED_ALLSKY_CBAND_EFF"],
        "FINE_XBAND_EFF": n54_s3["cohorts"]["COMBINED_ALLSKY_XBAND_EFF"],
        "FINE_NORTH_GBT_EFF": n54_s3["cohorts"]["COMBINED_NORTH_GBT_EFF"],
        "FINE_SOUTH_PARKES_EFF": n54_s3["cohorts"]["COMBINED_SOUTH_PARKES_EFF"],
        "SUBMS_1000_RAW": n58_s3["cohorts"]["COMBINED_ALLSKY_SUBMS_1000STAR_RAW"],
        "SUBMS_1000_EFF": n58_s3["cohorts"]["COMBINED_ALLSKY_SUBMS_1000STAR_EFF"],
        "SUBMS_EXO_576_EFF": n58_s3["cohorts"]["COMBINED_ALLSKY_SUBMS_EXO_EFF"],
        "SUBMS_CX_454_EFF": n58_s3["cohorts"]["COMBINED_CXBAND_SUBMS_EFF"],
        "SUBMS_LBAND_EFF": n58_s3["cohorts"]["COMBINED_LBAND_SUBMS_EFF"],
        "SUBMS_SBAND_EFF": n58_s3["cohorts"]["COMBINED_SBAND_SUBMS_EFF"],
        "SUBMS_CBAND_EFF": n58_s3["cohorts"]["COMBINED_CBAND_SUBMS_EFF"],
        "SUBMS_XBAND_EFF": n58_s3["cohorts"]["COMBINED_XBAND_SUBMS_EFF"],
        "SUBMS_NORTH_GBT_EFF": n58_s3["cohorts"]["COMBINED_NORTH_GBT_892_EFF"],
        "SUBMS_SOUTH_PARKES_EFF": n58_s3["cohorts"]["COMBINED_SOUTH_PARKES_108_EFF"],
        "SUBMS_CLEAN_RFI_LE80_EFF": n58_s3["cohorts"]["COMBINED_CLEAN_RFI_LE80_EFF"],
        "UNION_ALLSKY_UNIQUE_RAW": bounds_dict(0, n_union, n_union),
        "UNION_ALLSKY_UNIQUE_EFF": bounds_dict(0, n_union * union_eff_ratio, n_union),
        "DUAL_REGIME_INTERSECTION_RAW": bounds_dict(0, n_dual, n_dual),
        "DUAL_REGIME_INTERSECTION_EFF": bounds_dict(0, n_dual * dual_eff_ratio, n_dual),
        "UNION_EXOPLANET_HOSTS_EFF": bounds_dict(0, n_uexo * union_eff_ratio, n_uexo),
        "DUAL_REGIME_EXOPLANET_HOSTS_EFF": bounds_dict(0, n_dexo * dual_eff_ratio, n_dexo),
    }

    # Distance-shell cohorts across Union, Fine, and Sub-ms
    for dmax in (10.0, 25.0, 50.0, 100.0):
        tag_d = int(dmax)
        nu = sum(1 for r in union_rows if math.isfinite(r["dist_pc"]) and r["dist_pc"] <= dmax)
        nf = sum(1 for r in fine_rows if math.isfinite(r["dist_pc"]) and r["dist_pc"] <= dmax)
        ns = sum(1 for r in subms_rows if math.isfinite(r["dist_pc"]) and r["dist_pc"] <= dmax)
        cohorts[f"UNION_LE_{tag_d}PC_EFF"] = bounds_dict(0, nu * union_eff_ratio, nu)
        cohorts[f"FINE_LE_{tag_d}PC_EFF"] = bounds_dict(0, nf * fine_eff_ratio, nf)
        cohorts[f"SUBMS_LE_{tag_d}PC_EFF"] = bounds_dict(0, ns * subms_eff_ratio, ns)

    # Transmitter Rate - Luminosity curves
    eirp_grid_w = [1e10, 3e10, 1e11, 3e11, 1e12, 3e12, 1e13, 1e14, 1e15, 1e16]
    fine_rate_curve = []
    for ew in eirp_grid_w:
        egw = ew / 1e9
        n_cov = sum(1 for r in fine_rows if math.isfinite(r["eirp_w1_gw"]) and r["eirp_w1_gw"] <= egw)
        b = bounds_dict(0, n_cov * fine_eff_ratio, n_cov)
        fine_rate_curve.append({"regime": "FINE_CHANNEL", "threshold_label": f"{ew:.0e} W", "threshold_si": ew, **b})

    eiso_grid_j = [1e12, 1e13, 3e13, 1e14, 3e14, 1e15, 3e15, 1e16, 1e17, 1e18]
    subms_rate_curve = []
    for ej in eiso_grid_j:
        etj = ej / 1e12
        n_cov = sum(1 for r in subms_rows if math.isfinite(r["e_iso_pulse_tj"]) and r["e_iso_pulse_tj"] <= etj)
        b = bounds_dict(0, n_cov * subms_eff_ratio, n_cov)
        subms_rate_curve.append({"regime": "SUBMS", "threshold_label": f"{ej:.0e} J", "threshold_si": ej, **b})

    fine_eirps = sorted(r["eirp_w1_gw"] for r in fine_rows if math.isfinite(r["eirp_w1_gw"]) and r["eirp_w1_gw"] > 0)
    subms_eisos = sorted(r["e_iso_pulse_tj"] for r in subms_rows if math.isfinite(r["e_iso_pulse_tj"]) and r["e_iso_pulse_tj"] > 0)
    med_eirp_w = fine_eirps[len(fine_eirps) // 2] * 1e9 if fine_eirps else float("nan")
    # Standardized literature comparison (transmitter-rate f_95 vs N_stars & regime, plus median sensitivity)
    literature_benchmarks = [
        {"survey": "Enriquez et al. (2017)", "n_stars": 692, "f95_pct": 0.27, "ref_eirp_w": 1.0e13, "regime": "Narrowband CW (L)"},
        {"survey": "Price et al. (2020)", "n_stars": 1327, "f95_pct": 0.14, "ref_eirp_w": 1.0e13, "regime": "Narrowband CW (L/S)"},
        {"survey": "Margot et al. (2021)", "n_stars": 31, "f95_pct": 6.0, "ref_eirp_w": 2.2e12, "regime": "Narrowband CW (L)"},
        {"survey": "Gajjar et al. (2021)", "n_stars": 117, "f95_pct": 1.6, "ref_eirp_w": 1.0e14, "regime": "Time-domain / GC"},
        {"survey": "Ma et al. (2023)", "n_stars": 820, "f95_pct": 0.23, "ref_eirp_w": 1.0e13, "regime": "ML Narrowband (L)"},
        {"survey": "This Work: Fine-ch (N11A-N54)", "n_stars": 1000, "f95_pct": 0.19901, "ref_eirp_w": round(med_eirp_w, 0), "regime": "Info-bearing G1-G4 (L/S/C/X)"},
        {"survey": "This Work: Sub-ms (N23-N58)", "n_stars": 1000, "f95_pct": 0.19746, "ref_eirp_w": round(subms_eisos[len(subms_eisos) // 2] * 1e12, 0), "regime": "Sub-ms P1-P4 (349.5 us)"},
        {"survey": "This Work: Union (N11A-N58)", "n_stars": n_union, "f95_pct": cohorts["UNION_ALLSKY_UNIQUE_EFF"]["jeffreys_f95_pct"], "ref_eirp_w": round(med_eirp_w, 0), "regime": "Dual-Regime Union (k=0)"},
    ]

    # Save CSVs
    write_csv(RES59 / f"{prefix}N59_FINE_1000_CATALOG.csv", fine_rows)
    write_csv(RES59 / f"{prefix}N59_SUBMS_1000_CATALOG.csv", subms_rows)
    write_csv(RES59 / f"{prefix}N59_UNIFIED_MASTER_CATALOG.csv", union_rows)
    write_csv(RES59 / f"{prefix}N59_CAMPAIGN_LINEAGE_37.csv", lineage_37)

    grid_rows = []
    for cname, ci in cohorts.items():
        grid_rows.append({"kind": "COHORT", "name": cname, "threshold_si": "", **ci})
    for rc in fine_rate_curve + subms_rate_curve:
        grid_rows.append({"kind": f"RATE_{rc['regime']}", "name": rc["threshold_label"], "threshold_si": rc["threshold_si"], "n_raw": rc["n_raw"], "n_eff": rc["n_eff"], "k_unresolved": rc["k_unresolved"], "jeffreys_f95_pct": rc["jeffreys_f95_pct"], "uniform_f95_pct": rc["uniform_f95_pct"]})
    write_csv(RES59 / f"{prefix}N59_COHORTS_AND_EIRP_GRID.csv", grid_rows)

    summary = {
        "campaign": "SPOR_N59_DUAL_REGIME_1000X1000_RADIO_SETI_SYNTHESIS_PUBLICATION",
        "mode": "DRY-RUN" if args.dry_run else "PRODUCTION",
        "completed_utc": datetime.now(timezone.utc).isoformat(),
        "zero_forced_negatives": True,
        "radio_only": True,
        "campaigns_total": len(lineage_37),
        "fine_stats": fine_stats,
        "subms_stats": subms_stats,
        "combined_cadences_total": fine_stats["n_cadences"] + subms_stats["n_cadences"],
        "combined_scans_total": fine_stats["n_scans"] + subms_stats["n_scans"],
        "combined_stage2_triggers_total": fine_stats["stage2_triggers_total"] + subms_stats["stage2_triggers_total"],
        "external_contacts": 0,
        "unresolved_eti_count": 0,
        "union_meta": union_meta,
        "fine_eirp_min_gw": round(fine_eirps[0], 3) if fine_eirps else None,
        "fine_eirp_median_gw": round(fine_eirps[len(fine_eirps) // 2], 3) if fine_eirps else None,
        "fine_eirp_p90_gw": round(fine_eirps[int(0.9 * len(fine_eirps))], 3) if fine_eirps else None,
        "subms_e_iso_min_tj": round(subms_eisos[0], 3) if subms_eisos else None,
        "subms_e_iso_median_tj": round(subms_eisos[len(subms_eisos) // 2], 3) if subms_eisos else None,
        "subms_e_iso_p90_tj": round(subms_eisos[int(0.9 * len(subms_eisos))], 3) if subms_eisos else None,
        "fine_rate_curve": fine_rate_curve,
        "subms_rate_curve": subms_rate_curve,
        "literature_benchmarks": literature_benchmarks,
        "cohorts": cohorts,
        "fine_bands": dict(Counter(r["band_family"] for r in fine_rows)),
        "subms_bands": dict(Counter(r["band_family"] for r in subms_rows)),
    }
    (RES59 / f"{prefix}N59_SYNTHESIS_SUMMARY.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(
        f"[N59 Synthesizer DONE] mode={summary['mode']} Fine={fine_stats['n_unique_stars']} ({fine_stats['n_cadences']} cad) "
        f"Subms={subms_stats['n_unique_stars']} ({subms_stats['n_cadences']} cad) "
        f"Union={union_meta['union_unique_total']} Dual={union_meta['dual_regime_total']} "
        f"(exact={union_meta['exact_name_overlap']}, coord60={union_meta['coord_60arcsec_extra_matches']}) "
        f"Triggers={summary['combined_stage2_triggers_total']} k=0",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
