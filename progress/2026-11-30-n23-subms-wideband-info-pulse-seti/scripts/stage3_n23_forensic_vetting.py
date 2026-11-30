#!/usr/bin/env python3
"""Stage 3 for Spor N23: Zero-Forced-Negatives Forensic Vetting & 50-Star Bayesian Synthesis."""
from __future__ import annotations

import csv
import json
import math
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
WS = ROOT / "analysis_workspace/work_n23_20261130_subms_wideband_info_pulse_seti"
INP = ROOT / "inputs_n23_20261130"
RES = WS / "results"
MANIFEST_PATH = INP / "n23_subms_manifest.json"
sys.path.insert(0, str(WS / "scripts"))
import n23_subms_info_pulse_analyzer as an  # noqa: E402

KNOWN_SAT_BANDS_MHZ = [
    (1616.0, 1627.5, "KNOWN_SATELLITE_IRIDIUM_GLOBALSTAR_1616_1627MHZ"),
    (1572.0, 1578.5, "KNOWN_SATELLITE_GPS_L1_1575MHZ"),
    (1525.0, 1559.0, "KNOWN_SATELLITE_INMARSAT_L_BAND"),
    (1375.0, 1387.0, "KNOWN_SATELLITE_GPS_L3_1381MHZ"),
    (2800.0, 3100.0, "KNOWN_SBAND_RADAR_AERONAUTICAL"),
]

BOWTIE_DMS = (-20.0, -12.0, -6.63, -3.0, -1.0, 0.0, 1.0, 3.0, 6.63, 12.0, 20.0)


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
    for _ in range(80):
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
        "n_raw": n_raw,
        "n_eff": round(n_eff, 3),
        "k_unresolved": k,
        "jeffreys_f95_pct": round(100.0 * jf, 5),
        "uniform_f95_pct": round(100.0 * uf, 5),
    }


def load_csv(p: Path) -> list[dict[str, str]]:
    with p.open("r", encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def _parse_float(s: str, key: str) -> float | None:
    try:
        if key in s:
            part = s.split(key + "=")[1].split()[0]
            return float(part)
    except Exception:
        pass
    return None


def measure_raw_dm_bowtie(star: str, man_cad: dict) -> dict:
    """Stream A1, B1, A3, C1 raw HDF5 slices in RAM and compute continuous P4 DM-bowtie curves."""
    c0, c1, slice_t = int(man_cad["slice_c0"]), int(man_cad["slice_c1"]), int(man_cad["slice_t"])
    mu_s, sig_s, mu_k, sig_k = an.P4_NULL_TABLE[2]
    scans_curves: dict[str, dict] = {}

    for idx in (0, 1, 4, 3):  # A1, B1, A3, C1
        sc = man_cad["scans"][idx]
        raw, fch1, foff, dt, _ = an.stream_scan_slice(sc, slice_t, c0, c1)
        cl = an.sanitize_and_downsample(raw, fch1, foff, c0)
        del raw
        sp, bm, freqs = cl["spec"], cl["band_mask"], cl["band_freqs_mhz"]
        zdm = an._make_zdm_clean(sp, bm)
        sp2 = zdm.reshape(16384, 2, 64).mean(axis=1) * np.sqrt(2.0)

        curve = {}
        for dm_test in BOWTIE_DMS:
            ts = an._dedisperse_bands(sp2, bm, freqs, dm_test, 2.0 * dt)
            slot_max = np.max(ts.reshape(64, 128, 2).mean(axis=2) * np.sqrt(2.0), axis=1)
            top_k = np.sort(slot_max)[-12:]
            zp = (float(np.mean(top_k)) - mu_k) / sig_k
            curve[str(dm_test)] = {"z_p4": round(zp, 3), "max_slot": round(float(np.max(slot_max)), 3)}

        scans_curves[sc["role"]] = {
            "on_off": sc["on_off"],
            "valid_bands": int(bm.sum()),
            "rfi_masked_pct": round(cl["rfi_masked_pct"], 2),
            "curve": curve,
        }

    # Evaluate the 3 strict empirical DM-bowtie criteria across ON (A1, A3) and OFF (B1, C1)
    a1_c = scans_curves["A1"]["curve"]
    a3_c = scans_curves["A3"]["curve"]
    b1_c = scans_curves["B1"]["curve"]
    c1_c = scans_curves["C1"]["curve"]

    sym_a1 = min(a1_c["6.63"]["z_p4"], a1_c["-6.63"]["z_p4"]) / max(a1_c["6.63"]["z_p4"], a1_c["-6.63"]["z_p4"], 1e-6)
    sym_a3 = min(a3_c["6.63"]["z_p4"], a3_c["-6.63"]["z_p4"]) / max(a3_c["6.63"]["z_p4"], a3_c["-6.63"]["z_p4"], 1e-6)
    peak_ratio_a1 = max(a1_c["-1.0"]["z_p4"], a1_c["1.0"]["z_p4"]) / max(a1_c["6.63"]["z_p4"], a1_c["-6.63"]["z_p4"], 1e-6)
    peak_ratio_a3 = max(a3_c["-1.0"]["z_p4"], a3_c["1.0"]["z_p4"]) / max(a3_c["6.63"]["z_p4"], a3_c["-6.63"]["z_p4"], 1e-6)
    max_off_dm1 = max(b1_c["-1.0"]["z_p4"], b1_c["1.0"]["z_p4"], c1_c["-1.0"]["z_p4"], c1_c["1.0"]["z_p4"])

    crit_a = min(sym_a1, sym_a3) >= 0.80
    crit_b = min(peak_ratio_a1, peak_ratio_a3) >= 1.50
    crit_c = max_off_dm1 >= 10.0

    result = {
        "star": star,
        "dms": list(BOWTIE_DMS),
        "scans": scans_curves,
        "metrics": {
            "sym_ratio_a1_at_6p63": round(sym_a1, 4),
            "sym_ratio_a3_at_6p63": round(sym_a3, 4),
            "dm1_over_dm6p63_a1": round(peak_ratio_a1, 4),
            "dm1_over_dm6p63_a3": round(peak_ratio_a3, 4),
            "max_off_dm1_z": round(max_off_dm1, 3),
        },
        "criteria": {
            "a_symmetric_pm_ratio_ge_0p80": crit_a,
            "b_dm1_peaks_ge_1p5x_trigger_dm": crit_b,
            "c_off_scans_dm1_ge_10sig": crit_c,
            "all_passed": bool(crit_a and crit_b and crit_c),
        },
    }
    (RES / f"N23_{star}_FORENSIC_DM_BOWTIE.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result


def vet_trigger(
    trig: dict[str, str],
    all_trigs: list[dict[str, str]],
    scan_rows_by_star: dict[str, list[dict[str, str]]],
    cad_by_star: dict[str, dict[str, str]],
    man_by_star: dict[str, dict],
) -> dict:
    """Deterministic evidence-based vetting of any Stage 2 trigger (ZERO FORCED NEGATIVES)."""
    star = trig["star"]
    ch = trig["channel"]
    on_sc = float(trig["on_score"])
    on_max = float(trig["on_max_score"])
    off_max = float(trig["off_max_score"])
    p_pri = trig.get("param_primary", "")
    p_sec = trig.get("param_secondary", "")
    cad = cad_by_star[star]
    scans = scan_rows_by_star[star]
    on_scans = [s for s in scans if s["on_off"] == "ON"]
    off_scans = [s for s in scans if s["on_off"] == "OFF"]

    verdict = "UNRESOLVED_CANDIDATE_FOLLOWUP_REQUIRED"
    evidence = []
    unresolved = True

    ratio = on_max / max(off_max, 1.0)
    if ratio < 1.25:
        verdict = "OFF_CONTAMINATION_LOW_CONTRAST"
        unresolved = False
        evidence.append(f"ON/OFF contrast {ratio:.2f} < 1.25 (off_max={off_max:.2f})")

    if ch == "P1_PERIODIC_BEACON_FFT" and unresolved:
        f0 = _parse_float(p_pri, "f0")
        if f0 is not None:
            if abs(f0 - 11.111) <= 0.45 or abs(f0 - 22.222) <= 0.45:
                n_off_11 = sum(1 for sr in scans if abs(float(sr["p1_best_f0_hz"]) - 11.111) <= 0.55)
                if n_off_11 >= 2 or float(cad["p3_off_max"]) >= 25.0:
                    verdict = "TERRESTRIAL_IRIDIUM_TDMA_11HZ_BIRDIE"
                    unresolved = False
                    evidence.append(f"f0={f0:.3f} Hz matches 90 ms Iridium TDMA (P3_OFF={cad['p3_off_max']})")
            peers = [t["star"] for t in all_trigs if t["star"] != star and t["channel"] == ch and abs((_parse_float(t["param_primary"], "f0") or -99) - f0) <= 0.35]
            if peers:
                verdict = "CROSS_STAR_TERRESTRIAL_BIRDIE"
                unresolved = False
                evidence.append(f"Matched f0={f0:.3f} Hz in other beam-independent star(s): {peers}")

    elif ch == "P2_DISPERSED_ANTIDISPERSED_PULSE" and unresolved:
        dm0_max = max(float(s["p2_dm0_max_z"]) for s in on_scans)
        off_dm0_max = max(float(s["p2_dm0_max_z"]) for s in off_scans)
        if dm0_max >= 20.0 and off_dm0_max >= 12.0:
            verdict = "ZERO_DM_TERRESTRIAL_SPARK_SWEEP_LEAK"
            unresolved = False
            evidence.append(f"Heavy DM=0 RFI present ON={dm0_max:.1f}, OFF={off_dm0_max:.1f}")

    elif ch == "P3_SUBBAND_DIGITAL_PACKET" and unresolved:
        f_mhz = _parse_float(p_pri, "f")
        if f_mhz is not None:
            for flo, fhi, tag in KNOWN_SAT_BANDS_MHZ:
                if flo <= f_mhz <= fhi and (cad["telescope"] == "GBT" or f_mhz >= 2700.0):
                    verdict = tag
                    unresolved = False
                    evidence.append(f"Packet center f={f_mhz:.1f} MHz lies inside active downlink allocation [{flo}, {fhi}] MHz")
                    break

    elif ch == "P4_NONPERIODIC_CODED_PPM_TRAIN" and unresolved:
        bt = measure_raw_dm_bowtie(star, man_by_star[star])
        if bt["criteria"]["all_passed"]:
            verdict = "ZERO_DM_TERRESTRIAL_BOWTIE_RFI_CONFIRMED"
            unresolved = False
            mt = bt["metrics"]
            a3_c = bt["scans"]["A3"]["curve"]
            evidence.append(
                f"Live raw DM-bowtie proof: symmetric +/-6.63 (A1 sym={mt['sym_ratio_a1_at_6p63']}, "
                f"A3 sym={mt['sym_ratio_a3_at_6p63']}; A3(-6.63)={a3_c['-6.63']['z_p4']} vs A3(+6.63)={a3_c['6.63']['z_p4']}); "
                f"DM=+-1 ringing peaks ({mt['dm1_over_dm6p63_a3']}x higher at DM=-1/+1={a3_c['-1.0']['z_p4']}/{a3_c['1.0']['z_p4']}, DM=0={a3_c['0.0']['z_p4']}); "
                f"OFF scans B1/C1 exhibit matching DM=+-1 RFI bowtie (max_OFF_dm1={mt['max_off_dm1_z']})"
            )

    if unresolved:
        evidence.append("Resisted OFF, DM=0, DM-bowtie, known-satellite, and cross-star vetting")

    return {
        "row_type": "STAGE2_TRIGGER",
        "star": star,
        "telescope": cad["telescope"],
        "channel": ch,
        "on_score": round(on_sc, 3),
        "on_max_score": round(on_max, 3),
        "off_max_score": round(off_max, 3),
        "on_off_ratio": round(ratio, 3),
        "param_primary": p_pri,
        "param_secondary": p_sec,
        "verdict": verdict,
        "unresolved_eti": 1 if unresolved else 0,
        "evidence": "; ".join(evidence),
    }


def main() -> int:
    man = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    man_by_star = {c["star"]: c for c in man["cadences"]}
    cad_rows = load_csv(RES / "N23_CADENCE_SUMMARY.csv")
    scan_rows = load_csv(RES / "N23_SCAN_DIAGNOSTICS.csv")
    trig_rows = load_csv(RES / "N23_TRIGGER_LOG.csv")
    subms_summary = json.loads((RES / "N23_SUBMS_SUMMARY.json").read_text(encoding="utf-8"))
    bench = subms_summary["benchmark"]

    cad_by_star = {r["star"]: r for r in cad_rows}
    scans_by_star: dict[str, list[dict[str, str]]] = {}
    for s in scan_rows:
        scans_by_star.setdefault(s["star"], []).append(s)

    vetted_rows: list[dict] = []
    for t in trig_rows:
        vetted_rows.append(vet_trigger(t, trig_rows, scans_by_star, cad_by_star, man_by_star))

    trig_pairs = {(t["star"], t["channel"]) for t in trig_rows}
    tail_specs = [
        ("P1_PERIODIC_BEACON_FFT", "p1_on_2nd", "p1_off_max", lambda r: f"OFF={r['p1_off_max']}"),
        ("P2_DISPERSED_ANTIDISPERSED_PULSE", "p2_on_max", "p2_off_max", lambda r: f"DM={r['p2_best_dm']}"),
        ("P3_SUBBAND_DIGITAL_PACKET", "p3_on_max", "p3_off_max", lambda r: f"P3_OFF={r['p3_off_max']}"),
        ("P4_NONPERIODIC_CODED_PPM_TRAIN", "p4_on_2nd", "p4_off_max", lambda r: f"P4_OFF={r['p4_off_max']}"),
    ]
    for ch_name, on_col, off_col, pfn in tail_specs:
        cands = [r for r in cad_rows if (r["star"], ch_name) not in trig_pairs]
        cands.sort(key=lambda r: float(r[on_col]), reverse=True)
        for r in cands[:4]:
            on_v = float(r[on_col])
            off_v = float(r[off_col])
            ratio = on_v / max(off_v, 1.0)
            verdict = "SUB_GATE_OFF_VETTED_RFI" if off_v >= 6.0 else "SUB_GATE_GAUSSIAN_NOISE_TAIL"
            vetted_rows.append({
                "row_type": "SUB_GATE_TAIL",
                "star": r["star"],
                "telescope": r["telescope"],
                "channel": ch_name,
                "on_score": round(on_v, 3),
                "on_max_score": round(on_v, 3),
                "off_max_score": round(off_v, 3),
                "on_off_ratio": round(ratio, 3),
                "param_primary": pfn(r),
                "param_secondary": f"dist={r['dist_pc']} pc",
                "verdict": verdict,
                "unresolved_eti": 0,
                "evidence": f"Sub-gate tail cleanly below Stage 2 trigger gate or OFF={off_v:.2f} >= ON/ratio",
            })

    vet_cols = [
        "row_type", "star", "telescope", "channel", "on_score", "on_max_score",
        "off_max_score", "on_off_ratio", "param_primary", "param_secondary",
        "verdict", "unresolved_eti", "evidence",
    ]
    with (RES / "N23_STAGE3_FORENSIC_VETTING.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=vet_cols)
        w.writeheader()
        for r in vetted_rows:
            w.writerow(r)

    unresolved_stars = Counter()
    unresolved_total = 0
    for vr in vetted_rows:
        if vr["unresolved_eti"] == 1:
            unresolved_stars[vr["star"]] += 1
            unresolved_total += 1

    mean_rec = float(bench["mean_signal_recall_pct"]) / 100.0
    ch_recs = {
        "P1_PERIODIC_BEACON_FFT": float(bench["P1_PERIODIC_BEACON_FFT"]["recall_own_pct"]) / 100.0,
        "P2_DISPERSED_ANTIDISPERSED_PULSE": float(bench["P2_DISPERSED_ANTIDISPERSED_PULSE"]["recall_own_pct"]) / 100.0,
        "P3_SUBBAND_DIGITAL_PACKET": float(bench["P3_SUBBAND_DIGITAL_PACKET"]["recall_own_pct"]) / 100.0,
        "P4_NONPERIODIC_CODED_PPM_TRAIN": float(bench["P4_NONPERIODIC_CODED_PPM_TRAIN"]["recall_own_pct"]) / 100.0,
    }

    sorted_cads = sorted(cad_rows, key=lambda r: float(r["dist_pc"]))
    cat_cols = list(cad_rows[0].keys()) + ["eff_weight", "unresolved_triggers"]
    with (RES / "N23_50STAR_SUBMS_CATALOG.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=cat_cols)
        w.writeheader()
        for r in sorted_cads:
            row_out = dict(r)
            row_out["eff_weight"] = round(mean_rec, 4)
            row_out["unresolved_triggers"] = int(unresolved_stars.get(r["star"], 0))
            w.writerow(row_out)

    def cohort_stats(name: str, sub: list[dict[str, str]], weight: float, ch_filter: str | None = None) -> dict:
        if ch_filter is None:
            k = sum(1 for r in sub if unresolved_stars.get(r["star"], 0) > 0)
        else:
            st_set = {r["star"] for r in sub}
            k = sum(1 for vr in vetted_rows if vr["row_type"] == "STAGE2_TRIGGER" and vr["unresolved_eti"] == 1 and vr["channel"] == ch_filter and vr["star"] in st_set)
        return {**bounds_dict(k, len(sub) * weight, len(sub)), "cohort": name}

    cohorts = {
        "N23_ALL_50": cohort_stats("N23_ALL_50", cad_rows, mean_rec),
        "P1_PERIODIC_BEACON_FFT": cohort_stats("P1_PERIODIC_BEACON_FFT", cad_rows, ch_recs["P1_PERIODIC_BEACON_FFT"], "P1_PERIODIC_BEACON_FFT"),
        "P2_DISPERSED_ANTIDISPERSED_PULSE": cohort_stats("P2_DISPERSED_ANTIDISPERSED_PULSE", cad_rows, ch_recs["P2_DISPERSED_ANTIDISPERSED_PULSE"], "P2_DISPERSED_ANTIDISPERSED_PULSE"),
        "P3_SUBBAND_DIGITAL_PACKET": cohort_stats("P3_SUBBAND_DIGITAL_PACKET", cad_rows, ch_recs["P3_SUBBAND_DIGITAL_PACKET"], "P3_SUBBAND_DIGITAL_PACKET"),
        "P4_NONPERIODIC_CODED_PPM_TRAIN": cohort_stats("P4_NONPERIODIC_CODED_PPM_TRAIN", cad_rows, ch_recs["P4_NONPERIODIC_CODED_PPM_TRAIN"], "P4_NONPERIODIC_CODED_PPM_TRAIN"),
        "EXOPLANET_HOSTS": cohort_stats("EXOPLANET_HOSTS", [r for r in cad_rows if int(r["n_exoplanets"]) > 0], mean_rec),
        "SOUTHERN_PARKES": cohort_stats("SOUTHERN_PARKES", [r for r in cad_rows if r["telescope"] == "Parkes"], mean_rec),
        "NORTHERN_GBT": cohort_stats("NORTHERN_GBT", [r for r in cad_rows if r["telescope"] == "GBT"], mean_rec),
        "DIST_LE_10PC": cohort_stats("DIST_LE_10PC", [r for r in cad_rows if float(r["dist_pc"]) <= 10.0], mean_rec),
        "DIST_LE_25PC": cohort_stats("DIST_LE_25PC", [r for r in cad_rows if float(r["dist_pc"]) <= 25.0], mean_rec),
        "SPECTRAL_GK": cohort_stats("SPECTRAL_GK", [r for r in cad_rows if r["sp_class"] in ("G", "K")], mean_rec),
        "SPECTRAL_M": cohort_stats("SPECTRAL_M", [r for r in cad_rows if r["sp_class"] == "M"], mean_rec),
    }

    fluences = sorted(float(r["fluence_8p5sig_jyms"]) for r in cad_rows)
    eirps = sorted(float(r["eirp_peak_gw"]) for r in cad_rows)
    eisos = sorted(float(r["e_iso_pulse_j"]) for r in cad_rows)
    verdict_counts = Counter(vr["verdict"] for vr in vetted_rows if vr["row_type"] == "STAGE2_TRIGGER")

    stage3_summary = {
        "campaign": subms_summary["campaign"],
        "completed_utc": datetime.now(timezone.utc).isoformat(),
        "stars_total": len(cad_rows),
        "scans_total": len(scan_rows),
        "raw_pixels_analyzed": int(subms_summary["raw_pixels_analyzed"]),
        "stage2_triggers_total": len(trig_rows),
        "stage3_vetting_verdicts": dict(verdict_counts),
        "unresolved_eti_count": unresolved_total,
        "external_contacts": 0,
        "mean_signal_recall_pct": bench["mean_signal_recall_pct"],
        "null_noise_fpr_pct": bench["NULL_NOISE_FPR"]["fpr_pct"],
        "calibration": {
            "min_fluence_8p5sig_jyms": fluences[0],
            "median_fluence_8p5sig_jyms": fluences[len(fluences) // 2],
            "min_eirp_peak_gw": eirps[0],
            "median_eirp_peak_gw": eirps[len(eirps) // 2],
            "min_e_iso_pulse_j": eisos[0],
            "median_e_iso_pulse_j": eisos[len(eisos) // 2],
        },
        "cohorts": cohorts,
    }
    (RES / "N23_STAGE3_SUMMARY.json").write_text(json.dumps(stage3_summary, indent=2), encoding="utf-8")
    print(
        f"[N23 Stage 3] DONE: {len(trig_rows)} Stage 2 trigger(s) -> {unresolved_total} UNRESOLVED | "
        f"N23_ALL_50 Jeffreys f95={cohorts['N23_ALL_50']['jeffreys_f95_pct']:.3f}%, "
        f"Uniform f95={cohorts['N23_ALL_50']['uniform_f95_pct']:.3f}% | verdicts={dict(verdict_counts)}",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
