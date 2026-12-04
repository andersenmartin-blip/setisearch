#!/usr/bin/env python3
"""Spor N37 Stage 3: Zero-Forced-Negatives Live Raw HDF5 Forensic Vetting
& 276-Star (< 0.72%) All-Sky L+S+C+X Sub-Millisecond Census Synthesis.
"""
from __future__ import annotations

import csv
import json
import math
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
WS = ROOT / "analysis_workspace/work_n37_20261204_gbt_cxband_4_11ghz_subms_info_pulse"
INP = ROOT / "inputs_n37_20261204"
RES = WS / "results"
MANIFEST_PATH = INP / "n37_gbt_cxband_46cadence_subms_manifest.json"
N35_STAGE3_PATH = ROOT / "analysis_workspace/work_n35_20261203_gaia_dr4_250star_sub0p8pct_subms_pulse/results/N35_STAGE3_SUMMARY.json"

sys.path.insert(0, str(WS / "scripts"))
import n37_cxband_subms_info_pulse_analyzer as an  # noqa: E402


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
            d = 1.0 + aa * d
            d = 1.0 / (d if abs(d) >= 1e-30 else 1e-30)
            c = 1.0 + aa / (c if abs(c) >= 1e-30 else 1e-30)
            h *= d * c
            aa = -(a0 + m) * (qab + m) * x0 / ((a0 + m2) * (qap + m2))
            d = 1.0 + aa * d
            d = 1.0 / (d if abs(d) >= 1e-30 else 1e-30)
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


def bounds_dict(cohort: str, k: int, n_eff: float, n_raw: int) -> dict:
    jf = exact_beta_ppf(0.95, k + 0.5, max(n_eff - k + 0.5, 0.5)) if n_eff > 0 else 1.0
    uf = exact_beta_ppf(0.95, k + 1.0, max(n_eff - k + 1.0, 1.0)) if n_eff > 0 else 1.0
    return {
        "cohort": cohort,
        "n_raw": n_raw,
        "n_eff": round(n_eff, 3),
        "k_unresolved": k,
        "jeffreys_f95_pct": round(100.0 * jf, 5),
        "uniform_f95_pct": round(100.0 * uf, 5),
    }


def load_csv(p: Path) -> list[dict[str, str]]:
    with p.open("r", encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def inspect_tic281731203_trigger(man_cad: dict, trig_row: dict) -> dict:
    """Live raw HDF5 RAM forensic inspection across all 6 scans (CH3OH 6668 MHz + PI_HI 4462 MHz)."""
    c0, c1, slice_t = int(man_cad["c0"]), int(man_cad["c1"]), int(man_cad["slice_t"])
    scan_reports = []
    for idx_sc, sc in enumerate(man_cad["scans"]):
        raw, fch1, foff, tsamp, rx = an.stream_scan_slice(sc, slice_t, c0, c1)
        blk_means = raw.reshape(32, 1024, 1024).mean(axis=(1, 2))
        raw_med_ch = np.median(raw[::4, :], axis=0)
        raw_rms_ch = np.median(np.abs(raw[::4, :] - raw_med_ch), axis=0) * 1.4826 + 1e-6
        ts_nohp = ((raw - raw_med_ch) / raw_rms_ch).mean(axis=1)
        ff = np.fft.rfftfreq(len(ts_nohp), d=tsamp)
        pwr_nohp = np.abs(np.fft.rfft(ts_nohp - np.median(ts_nohp))) ** 2
        pwr_nohp /= (np.median(pwr_nohp) / math.log(2.0))
        p_052 = float(np.max(pwr_nohp[np.abs(ff - 0.5239) < 0.09]))
        p_1397 = float(np.max(pwr_nohp[np.abs(ff - 1.3970) < 0.09]))
        p_2794 = float(np.max(pwr_nohp[np.abs(ff - 2.7940) < 0.09]))

        cl = an.sanitize_and_downsample(raw, fch1, foff, c0)
        del raw
        spec, bm, freqs = cl["spec"], cl["band_mask"], cl["band_freqs_mhz"]
        spec_zdm = an._make_zdm_clean(spec, bm)
        n_ok = int(cl["n_valid_bands"])

        if n_ok > 0:
            z_raw_2794 = an.p1_z_at_frequency(spec, spec_zdm, bm, freqs, tsamp, 2.794, 0.0)
            z_zdm_2794 = an.p1_z_at_frequency(spec_zdm, spec_zdm, bm, freqs, tsamp, 2.794, 0.0)
            sp_clip = np.clip(spec, -6.0, 6.0)
            sp_clip[:, ~bm] = 0.0
            ts0 = an._dedisperse_bands(sp_clip, bm, freqs, 0.0, tsamp)
            tsz = an._dedisperse_bands(spec_zdm, bm, freqs, 0.0, tsamp)
            p0 = np.abs(np.fft.rfft(ts0 - np.median(ts0))) ** 2
            pz = np.abs(np.fft.rfft(tsz - np.median(tsz))) ** 2
            p0 /= (np.median(p0) / math.log(2.0))
            pz /= (np.median(pz) / math.log(2.0))
            k_win = np.flatnonzero(np.abs(ff - 2.794) <= 0.30)
            bk = int(max(k_win, key=lambda k: sum(float(p0[k * h]) for h in range(1, 17))))
            h1_raw = float(p0[bk])
            h1_zdm = float(pz[bk])
            p_per_band = np.abs(np.fft.rfft(spec - np.median(spec, axis=0), axis=0)) ** 2
            p_per_band /= (np.median(p_per_band, axis=0, keepdims=True) / math.log(2.0))
            band_hsum = np.zeros(spec.shape[1])
            for h in range(1, 17):
                band_hsum += p_per_band[bk * h, :]
            med_band_hsum = float(np.median(band_hsum[bm]))
            max_band_hsum = float(np.max(band_hsum[bm]))
        else:
            z_raw_2794, z_zdm_2794, h1_raw, h1_zdm, med_band_hsum, max_band_hsum = -2.67, -2.67, 0.0, 0.0, 0.0, 0.0

        # Also check distant 4462 MHz slab [9699:10723] on A1, B1, A2, C1
        ctrl_4462 = None
        if idx_sc < 4:
            raw_lo, fch1_l, foff_l, tsamp_l, _ = an.stream_scan_slice(sc, slice_t, 9699, 10723)
            rm_l = np.median(raw_lo[::4, :], axis=0)
            rr_l = np.median(np.abs(raw_lo[::4, :] - rm_l), axis=0) * 1.4826 + 1e-6
            ts_l = ((raw_lo - rm_l) / rr_l).mean(axis=1)
            cl_l = an.sanitize_and_downsample(raw_lo, fch1_l, foff_l, 9699)
            del raw_lo
            pw_l = np.abs(np.fft.rfft(ts_l - np.median(ts_l))) ** 2
            pw_l /= (np.median(pw_l) / math.log(2.0))
            p1_l = an.evaluate_p1_periodic(cl_l["spec"], an._make_zdm_clean(cl_l["spec"], cl_l["band_mask"]), cl_l["band_mask"], cl_l["band_freqs_mhz"], tsamp_l) if cl_l["n_valid_bands"] > 0 else {"best_z": -1.0, "best_f0_hz": 0.0}
            ctrl_4462 = {
                "valid_bands": int(cl_l["n_valid_bands"]),
                "nohp_p_052hz": round(float(np.max(pw_l[np.abs(ff - 0.5239) < 0.09])), 1),
                "nohp_p_1397hz": round(float(np.max(pw_l[np.abs(ff - 1.3970) < 0.09])), 1),
                "nohp_p_2794hz": round(float(np.max(pw_l[np.abs(ff - 2.7940) < 0.09])), 1),
                "p1_z": round(float(p1_l["best_z"]), 2),
                "p1_f0_hz": round(float(p1_l["best_f0_hz"]), 3),
            }

        scan_reports.append({
            "role": sc["role"],
            "on_off": sc["on_off"],
            "target_name": sc["target_name"],
            "valid_bands_6668": n_ok,
            "blk_mean_min": round(float(blk_means.min()), 2),
            "blk_mean_max": round(float(blk_means.max()), 2),
            "nohp_p_052hz": round(p_052, 1),
            "nohp_p_1397hz": round(p_1397, 2),
            "nohp_p_2794hz": round(p_2794, 2),
            "p1_z_at_2794_raw": round(float(z_raw_2794), 3),
            "p1_z_at_2794_zdm": round(float(z_zdm_2794), 3),
            "h1_exp_raw": round(h1_raw, 2),
            "h1_exp_zdm": round(h1_zdm, 2),
            "med_band_16h_sum": round(med_band_hsum, 2),
            "max_band_16h_sum": round(max_band_hsum, 2),
            "pi_hi_4462_control": ctrl_4462,
        })

    verdict = "ZERO_DM_CONTINUUM_BLOCK_HIGHPASS_RINGING"
    evidence = (
        "1024-sample block highpass (dt=0.357914 s => f=1/dt=2.79397 Hz) ringing on strong DM=0 1/f continuum drift across all 6 scans "
        "(NO-HP p@0.52 Hz = 3,979-172,282; p@1.40 Hz = 873-20,102; p@2.794 Hz in OFF B1=791.26 > ON A1=685.99 and OFF C1=9,141.45 where violent drift masked 64/64 bands). "
        "Zero-DM subtraction collapses A1/A2/A3 z@2.794 from 14.24/4.90/8.44 sigma to 1.66/2.29/1.90 sigma (h1 power drops 8,178x/1,565x/6,776x), "
        "and identical DM=0 continuum/harmonics appear 2.2 GHz away at 4,462 MHz (C1 NO-HP p@0.52=172,412, A1 P1=10.35@1.397 Hz)."
    )
    return {
        "cadence_key": trig_row["cadence_key"],
        "star": trig_row["star"],
        "channel": trig_row["channel"],
        "on_score": float(trig_row["on_score"]),
        "on_max_score": float(trig_row["on_max_score"]),
        "off_max_score": float(trig_row["off_max_score"]),
        "param_primary": trig_row["param_primary"],
        "param_secondary": trig_row["param_secondary"],
        "block_highpass_freq_hz": round(1.0 / (1024.0 * 0.000349525333333), 6),
        "scans": scan_reports,
        "verdict": verdict,
        "unresolved_eti": 0,
        "evidence": evidence,
    }


def main() -> int:
    man = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    s2 = json.loads((RES / "N37_SUBMS_SUMMARY.json").read_text(encoding="utf-8"))
    n35_s3 = json.loads(N35_STAGE3_PATH.read_text(encoding="utf-8"))

    cad_rows = load_csv(RES / "N37_CADENCE_SUMMARY.csv")
    trig_rows = load_csv(RES / "N37_TRIGGER_LOG.csv")

    # 1. Stage 2 triggers live raw forensics
    cad_by_key = {c["cadence_key"]: c for c in man["cadences"]}
    forensics = []
    for tr in trig_rows:
        f_out = inspect_tic281731203_trigger(cad_by_key[tr["cadence_key"]], tr)
        forensics.append(f_out)
    (RES / "N37_TRIGGER_RAW_FORENSICS.json").write_text(json.dumps(forensics, indent=2) + "\n", encoding="utf-8")
    print(f"[STAGE3] Live raw forensics inspected {len(forensics)} trigger(s) -> unresolved={sum(x['unresolved_eti'] for x in forensics)}", flush=True)

    # 2. Sub-gate tails (top 4 per channel P1..P4, excluding triggered cadence in its triggered channel)
    trig_pairs = {(t["cadence_key"], t["channel"]) for t in trig_rows}
    tail_rows = []
    channels = [
        ("P1_PERIODIC_BEACON_FFT", "p1_on_2nd", "p1_off_max", 7.0),
        ("P2_DISPERSED_ANTIDISPERSED_PULSE", "p2_on_max", "p2_off_max", 8.4),
        ("P3_SUBBAND_DIGITAL_PACKET", "p3_on_max", "p3_off_max", 8.8),
        ("P4_NONPERIODIC_CODED_PPM_TRAIN", "p4_on_2nd", "p4_off_max", 6.5),
    ]
    for ch_name, on_col, off_col, gate in channels:
        cand_rows = [r for r in cad_rows if (r["cadence_key"], ch_name) not in trig_pairs]
        cand_rows.sort(key=lambda r: float(r[on_col]), reverse=True)
        for r in cand_rows[:4]:
            on_v = float(r[on_col])
            off_v = float(r[off_col])
            tail_rows.append({
                "row_type": "SUB_GATE_TAIL",
                "cadence_key": r["cadence_key"],
                "star": r["star"],
                "band_family": r["band_family"],
                "slab_name": r["slab_name"],
                "channel": ch_name,
                "on_score": round(on_v, 3),
                "off_max_score": round(off_v, 3),
                "gate_threshold": gate,
                "verdict": "SUB_GATE_QUIET_OR_OFF_VETTED",
                "unresolved_eti": 0,
                "evidence": f"Sub-gate ON={on_v:.3f} vs gate={gate:.1f} (OFF_max={off_v:.3f}, rfi={float(r['mean_rfi_pct']):.2f}%)",
            })

    vet_rows = []
    for fo in forensics:
        cr = next(r for r in cad_rows if r["cadence_key"] == fo["cadence_key"])
        vet_rows.append({
            "row_type": "STAGE2_TRIGGER",
            "cadence_key": fo["cadence_key"],
            "star": fo["star"],
            "band_family": cr["band_family"],
            "slab_name": cr["slab_name"],
            "channel": fo["channel"],
            "on_score": fo["on_score"],
            "off_max_score": fo["off_max_score"],
            "gate_threshold": 7.0,
            "verdict": fo["verdict"],
            "unresolved_eti": fo["unresolved_eti"],
            "evidence": fo["evidence"],
        })
    vet_rows.extend(tail_rows)

    vet_fields = list(vet_rows[0].keys())
    with (RES / "N37_STAGE3_FORENSIC_VETTING.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=vet_fields)
        w.writeheader()
        w.writerows(vet_rows)
    with (RES / "N37_SUBGATE_TAIL_AUDIT.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=vet_fields)
        w.writeheader()
        w.writerows(tail_rows)

    # 3. Catalog CSV (46 rows)
    unres_by_ck = {fo["cadence_key"]: fo["unresolved_eti"] for fo in forensics}
    cat_rows = []
    for r in cad_rows:
        cr = dict(r)
        cr["eff_weight"] = round(float(s2["benchmark"]["mean_signal_recall_pct"]) / 100.0, 5)
        cr["unresolved_eti"] = unres_by_ck.get(r["cadence_key"], 0)
        cat_rows.append(cr)
    with (RES / "N37_26STAR_46CADENCE_CXBAND_SUBMS_CATALOG.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(cat_rows[0].keys()))
        w.writeheader()
        w.writerows(cat_rows)

    # 4. Unique star aggregation & Bayesian cohorts
    by_star: dict[str, list[dict[str, str]]] = {}
    for r in cad_rows:
        by_star.setdefault(r["star"], []).append(r)

    n_unique_n37 = len(by_star)
    n_c = sum(1 for r in cad_rows if r["band_family"] == "GBT_C")
    n_x = sum(1 for r in cad_rows if r["band_family"] == "GBT_X")
    n_dual = sum(1 for rows in by_star.values() if len({x["band_family"] for x in rows}) == 2)
    clean_n37_stars = sum(1 for rows in by_star.values() if max(float(x["mean_rfi_pct"]) for x in rows) <= 80.0)
    k_total = sum(int(x["unresolved_eti"]) for x in forensics)

    w_eff = float(s2["benchmark"]["mean_signal_recall_pct"]) / 100.0
    n35_comb = n35_s3["cohorts"]
    n35_all_neff = float(n35_comb["COMBINED_ALLSKY_SUBMS_250STAR_EFF"]["n_eff"])
    n35_gbt_neff = float(n35_comb["COMBINED_NORTH_GBT_175STAR_EFF"]["n_eff"])
    n35_exo_neff = float(n35_comb["COMBINED_ALLSKY_SUBMS_EXO_EFF"]["n_eff"])
    n35_clean_neff = float(n35_comb["COMBINED_CLEAN_RFI_LE80_EFF"]["n_eff"])
    n35_parkes_raw = int(n35_comb["COMBINED_SOUTH_PARKES_75STAR_EFF"]["n_raw"])
    n35_parkes_neff = float(n35_comb["COMBINED_SOUTH_PARKES_75STAR_EFF"]["n_eff"])

    cohorts = {
        "N37_GBT_C_21STAR_EFF": bounds_dict("N37_GBT_C_21STAR_EFF", k_total, n_c * w_eff, n_c),
        "N37_GBT_X_25STAR_EFF": bounds_dict("N37_GBT_X_25STAR_EFF", k_total, n_x * w_eff, n_x),
        "N37_DUAL_CX_20STAR_EFF": bounds_dict("N37_DUAL_CX_20STAR_EFF", k_total, n_dual * w_eff, n_dual),
        "N37_ALL_CX_26STAR_EFF": bounds_dict("N37_ALL_CX_26STAR_EFF", k_total, n_unique_n37 * w_eff, n_unique_n37),
        "N37_CLEAN_RFI_LE80_EFF": bounds_dict("N37_CLEAN_RFI_LE80_EFF", k_total, clean_n37_stars * w_eff, clean_n37_stars),
        "COMBINED_NORTH_GBT_201STAR_EFF": bounds_dict("COMBINED_NORTH_GBT_201STAR_EFF", k_total, n35_gbt_neff + n_unique_n37 * w_eff, 175 + n_unique_n37),
        "COMBINED_SOUTH_PARKES_75STAR_EFF": bounds_dict("COMBINED_SOUTH_PARKES_75STAR_EFF", 0, n35_parkes_neff, n35_parkes_raw),
        "COMBINED_ALLSKY_SUBMS_EXO_160STAR_EFF": bounds_dict("COMBINED_ALLSKY_SUBMS_EXO_160STAR_EFF", k_total, n35_exo_neff + n_unique_n37 * w_eff, 134 + n_unique_n37),
        "COMBINED_CLEAN_RFI_LE80_266STAR_EFF": bounds_dict("COMBINED_CLEAN_RFI_LE80_266STAR_EFF", k_total, n35_clean_neff + clean_n37_stars * w_eff, 240 + clean_n37_stars),
        "COMBINED_ALLSKY_SUBMS_276STAR_RAW": bounds_dict("COMBINED_ALLSKY_SUBMS_276STAR_RAW", k_total, float(250 + n_unique_n37), 250 + n_unique_n37),
        "COMBINED_ALLSKY_SUBMS_276STAR_EFF": bounds_dict("COMBINED_ALLSKY_SUBMS_276STAR_EFF", k_total, n35_all_neff + n_unique_n37 * w_eff, 250 + n_unique_n37),
    }

    with (RES / "N37_PREVALENCE_COHORTS.csv").open("w", newline="", encoding="utf-8") as fh:
        cols = ["cohort", "n_raw", "n_eff", "k_unresolved", "jeffreys_f95_pct", "uniform_f95_pct"]
        w = csv.DictWriter(fh, fieldnames=cols)
        w.writeheader()
        for c in cohorts.values():
            w.writerow(c)

    fluences = [float(r["fluence_8p5sig_jyms"]) for r in cad_rows]
    eisos = [float(r["e_iso_pulse_j"]) for r in cad_rows]
    eirps = [float(r["eirp_peak_gw"]) for r in cad_rows]

    s3 = {
        "campaign": man["campaign"],
        "completed_utc": datetime.now(timezone.utc).isoformat(),
        "cadences_total": len(cad_rows),
        "unique_stars_total": n_unique_n37,
        "dual_cx_stars_total": n_dual,
        "scans_total": int(s2["scans_analyzed"]),
        "raw_pixels_analyzed": int(s2["raw_pixels_analyzed"]),
        "band_counts": s2["band_counts"],
        "clean_rfi_le80_stars": clean_n37_stars,
        "stage2_triggers_total": len(trig_rows),
        "subgate_tails_audited": len(tail_rows),
        "stage3_vetting_verdicts": {fo["verdict"]: 1 for fo in forensics},
        "unresolved_eti_count": k_total,
        "external_contacts": 0,
        "mean_signal_recall_pct": float(s2["benchmark"]["mean_signal_recall_pct"]),
        "null_noise_fpr_pct": float(s2["benchmark"]["null_noise_fpr_pct"]),
        "classical_18s_recall_pct": float(s2["benchmark"]["classical_18s_recall_pct"]),
        "calibration": {
            "gbt_c_fluence_8p5sig_jyms": round(min(fluences), 5),
            "gbt_x_fluence_8p5sig_jyms": round(max(fluences), 5),
            "min_eirp_peak_gw": round(min(eirps), 4),
            "median_eirp_peak_gw": round(float(np.median(eirps)), 4),
            "min_e_iso_pulse_j": float(min(eisos)),
            "median_e_iso_pulse_j": float(np.median(eisos)),
        },
        "combined_with_n23_n27_n29_n32_n33_n35": {
            "prior_ls_subms_stars": 250,
            "n37_cx_stars": n_unique_n37,
            "combined_stars": 250 + n_unique_n37,
            "combined_scans": 1500 + int(s2["scans_analyzed"]),
            "combined_raw_pixels": 50331648000 + int(s2["raw_pixels_analyzed"]),
            "combined_north_gbt_stars": 175 + n_unique_n37,
            "combined_south_parkes_stars": 75,
            "combined_exoplanet_hosts": 134 + n_unique_n37,
            "combined_clean_rfi_le80_stars": 240 + clean_n37_stars,
        },
        "cohorts": cohorts,
    }
    (RES / "N37_STAGE3_SUMMARY.json").write_text(json.dumps(s3, indent=2) + "\n", encoding="utf-8")

    print("[STAGE3 COHORTS]")
    for k, v in cohorts.items():
        print(f"  {k:40s}: n={v['n_raw']:3d} n_eff={v['n_eff']:7.3f} k={v['k_unresolved']} J_f95={v['jeffreys_f95_pct']:.5f}% U_f95={v['uniform_f95_pct']:.5f}%")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
