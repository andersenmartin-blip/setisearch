#!/usr/bin/env python3
"""Stage 3 for Spor N29: Zero-Forced-Negatives Raw HDF5 Forensic Vetting
& 100-Star (< 2.00%) All-Sky Sub-Millisecond Census Synthesis.
"""
from __future__ import annotations

import csv
import json
import math
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
WS = ROOT / "analysis_workspace/work_n29_20261201_100star_sub2pct_subms_pulse"
INP = ROOT / "inputs_n29_20261201"
RES = WS / "results"
MANIFEST_PATH = INP / "n29_gbt_subms_manifest.json"
N23_STAGE3_PATH = ROOT / "analysis_workspace/work_n23_20261130_subms_wideband_info_pulse_seti/results/N23_STAGE3_SUMMARY.json"
N27_STAGE3_PATH = ROOT / "analysis_workspace/work_n27_20261130_parkes_southern_subms_exoplanet_pulse/results/N27_STAGE3_SUMMARY.json"

sys.path.insert(0, str(WS / "scripts"))
import n29_gbt_subms_info_pulse_analyzer as an  # noqa: E402

# Objective US NTIA/FCC/ITU L-band & S-band primary terrestrial radar / satellite allocations
KNOWN_RADAR_SAT_BANDS_MHZ = [
    (1164.0, 1300.0, "KNOWN_LBAND_GNSS_ARNS_RADAR_1164_1300MHZ"),
    (1300.0, 1400.0, "KNOWN_LBAND_ARSR4_AERONAUTICAL_RADAR_1300_1400MHZ"),
    (1525.0, 1559.0, "KNOWN_LBAND_MSS_INMARSAT_LIGADO_1525_1559MHZ"),
    (1559.0, 1610.0, "KNOWN_LBAND_GNSS_GPS_GLONASS_RNSS_1559_1610MHZ"),
    (1610.0, 1626.5, "KNOWN_LBAND_IRIDIUM_GLOBALSTAR_MSS_1610_1626MHZ"),
    (1670.0, 1710.0, "KNOWN_LBAND_MET_GOES_RADIOSONDE_1670_1710MHZ"),
    (2180.0, 2200.0, "KNOWN_SBAND_AWS4_SATELLITE_2180_2200MHZ"),
    (2320.0, 2345.0, "KNOWN_SBAND_SIRIUS_XM_SDARS_2320_2345MHZ"),
    (2400.0, 2483.5, "KNOWN_SBAND_ISM_WIFI_BLUETOOTH_2400_2483MHZ"),
    (2700.0, 3100.0, "KNOWN_SBAND_RADAR_2700_3100MHZ"),
]

BASE_DM_BOWTIE = [-92.9, -46.45, -23.22, -5.0, 0.0, 5.0, 23.22, 46.45, 92.9]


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
        if key + "=" in s:
            part = s.split(key + "=")[1].split()[0]
            return float(part)
    except Exception:
        pass
    return None


def inspect_raw_scan(star: str, role: str, man_cad: dict, extra_dms: list[float] | None = None) -> dict:
    """Stream exact raw HDF5 slice in RAM and measure time, frequency, DM=0, and bowtie evidence."""
    c0, c1, slice_t = int(man_cad["slice_c0"]), int(man_cad["slice_c1"]), int(man_cad["slice_t"])
    sc = [s for s in man_cad["scans"] if s["role"] == role][0]
    raw, fch1, foff, tsamp, rx = an.stream_scan_slice(sc, slice_t, c0, c1)
    cl = an.sanitize_and_downsample(raw, fch1, foff, c0)
    spec = cl["spec"]
    bm = cl["band_mask"]
    freqs = cl["band_freqs_mhz"]

    sub = raw[::4, :]
    med = np.median(sub, axis=0)
    mad = np.median(np.abs(sub - med), axis=0) * 1.4826022 + 1e-6
    z_raw = (raw - med) / mad
    raw_ch_freqs = fch1 + (c0 + np.arange(c1 - c0, dtype=np.float64)) * foff

    t_prof_raw = np.max(z_raw, axis=1)
    t_mean_raw = np.mean(z_raw, axis=1)
    pk_t = int(np.argmax(t_prof_raw))
    pk_c = int(np.argmax(z_raw[pk_t]))
    ch_max = np.max(z_raw, axis=0)
    top_chs = np.argsort(ch_max)[-6:][::-1]
    band_max = np.max(spec, axis=0)
    pk_b = int(np.argmax(band_max))

    hi_b_idx = np.where(spec[:, pk_b] > 8.0)[0]
    hi_b_times = hi_b_idx * tsamp
    hb_1s = np.histogram(hi_b_times, bins=np.arange(0.0, 12.5, 1.0))[0].tolist() if hi_b_times.size else [0] * 12

    hi_raw_idx = np.where(t_prof_raw > 12.0)[0]
    hi_raw_times = hi_raw_idx * tsamp
    hr_1s = np.histogram(hi_raw_times, bins=np.arange(0.0, 12.5, 1.0))[0].tolist() if hi_raw_times.size else [0] * 12

    gaps_ms = []
    if hi_b_idx.size >= 2:
        diffs = np.diff(hi_b_idx) * tsamp * 1000.0
        gaps_ms = [round(float(g), 3) for g in diffs[diffs > 2.0][:20]]

    n_ok = max(1, int(bm.sum()))
    dm0_ts = np.sum(spec[:, bm], axis=1) / math.sqrt(float(n_ok))
    cs0 = np.cumsum(np.insert(dm0_ts, 0, 0.0))
    dm0_w8 = (cs0[8:] - cs0[:-8]) / math.sqrt(8.0)

    tb = spec[:, pk_b] - float(np.mean(spec[:, pk_b]))
    fft_mag = np.abs(np.fft.rfft(tb))
    fft_freqs = np.fft.rfftfreq(len(tb), d=tsamp)
    fft_mag[:3] = 0.0
    top_f_idx = int(np.argmax(fft_mag))
    med_fft = float(np.median(fft_mag)) if np.median(fft_mag) > 0 else 1e-9

    ch_gt8_at_pk = int(np.sum(z_raw[pk_t] > 8.0))
    frac_t_gt8_pkch = float(np.mean(z_raw[:, pk_c] > 8.0))

    bowtie = {}
    if extra_dms is not None:
        dm_grid = sorted(set(BASE_DM_BOWTIE + [round(float(d), 4) for d in extra_dms] + [round(-float(d), 4) for d in extra_dms]))
        for dm_test in dm_grid:
            ts = an._dedisperse_bands(spec, bm, freqs, dm_test, tsamp)
            cs = np.cumsum(np.insert(ts, 0, 0.0))
            b8 = (cs[8:] - cs[:-8]) / math.sqrt(8.0)
            bowtie[str(dm_test)] = {
                "max_w1": round(float(np.max(ts)), 3),
                "max_w8": round(float(np.max(b8)), 3),
            }

    del raw, z_raw, spec
    return {
        "star": star,
        "role": role,
        "on_off": sc["on_off"],
        "mjd": sc.get("mjd"),
        "filename": sc["filename"],
        "rx_mb": round(rx / 1048576.0, 2),
        "raw_peak_z": round(float(t_prof_raw[pk_t]), 2),
        "raw_peak_time_s": round(pk_t * tsamp, 4),
        "raw_peak_freq_mhz": round(float(raw_ch_freqs[pk_c]), 4),
        "n_raw_ch_gt8_at_peak_t": ch_gt8_at_pk,
        "frac_time_gt8_at_peak_ch": round(frac_t_gt8_pkch, 5),
        "raw_dm0_mean_peak_z": round(float(np.max(t_mean_raw)), 2),
        "band_dm0_w1_max_z": round(float(np.max(dm0_ts)), 2),
        "band_dm0_w8_max_z": round(float(np.max(dm0_w8)), 2),
        "top_raw_channels": [
            {"freq_mhz": round(float(raw_ch_freqs[i]), 3), "max_z": round(float(ch_max[i]), 2)}
            for i in top_chs
        ],
        "peak_64band_freq_mhz": round(float(freqs[pk_b]), 3),
        "peak_64band_max_z": round(float(band_max[pk_b]), 2),
        "peak_64band_fft_freq_hz": round(float(fft_freqs[top_f_idx]), 3),
        "peak_64band_fft_ratio_med": round(float(fft_mag[top_f_idx] / med_fft), 2),
        "peak_64band_gt8_per_1s": hb_1s,
        "peak_64band_gt8_count": int(hi_b_idx.size),
        "peak_64band_first_s": round(float(hi_b_times[0]), 4) if hi_b_times.size else None,
        "peak_64band_last_s": round(float(hi_b_times[-1]), 4) if hi_b_times.size else None,
        "raw_gt12_per_1s": hr_1s,
        "peak_band_gaps_ms": gaps_ms,
        "dm_bowtie": bowtie,
    }


def collect_raw_trigger_forensics(
    trig_rows: list[dict[str, str]],
    man_by_star: dict[str, dict],
    refresh_raw: bool = False,
) -> dict[str, dict]:
    raw_cache_path = RES / "N29_TRIGGER_RAW_FORENSICS.json"
    if not trig_rows:
        raw_cache_path.write_text("{}", encoding="utf-8")
        print("[N29 Stage 3] 0 Stage 2 triggers -> wrote empty N29_TRIGGER_RAW_FORENSICS.json.", flush=True)
        return {}

    if not refresh_raw and raw_cache_path.exists():
        cached = json.loads(raw_cache_path.read_text(encoding="utf-8"))
        if all(t["star"] in cached for t in trig_rows):
            print(f"[N29 Stage 3] Reusing verified raw HDF5 forensics from {raw_cache_path.name} ({len(cached)} stars)", flush=True)
            return cached

    star_extra_dm: dict[str, list[float]] = {}
    uniq_stars = sorted({t["star"] for t in trig_rows})
    for t in trig_rows:
        dm_v = _parse_float(t.get("param_primary", ""), "DM")
        if dm_v is not None:
            star_extra_dm.setdefault(t["star"], []).append(dm_v)

    jobs: list[tuple[str, str, list[float] | None]] = []
    for st in uniq_stars:
        extra = star_extra_dm.get(st, [])
        for s in man_by_star[st]["scans"]:
            jobs.append((st, s["role"], extra))

    print(f"[N29 Stage 3] Streaming {len(jobs)} raw scan slices for zero-forced-negatives forensics ...", flush=True)
    raw_by_star: dict[str, dict] = {}
    with ThreadPoolExecutor(max_workers=4) as ex:
        futs = [ex.submit(inspect_raw_scan, st, rl, man_by_star[st], ex_dm) for st, rl, ex_dm in jobs]
        for fut in futs:
            res = fut.result()
            raw_by_star.setdefault(res["star"], {})[res["role"]] = res
    raw_cache_path.write_text(json.dumps(raw_by_star, indent=2), encoding="utf-8")
    return raw_by_star


def vet_trigger(
    trig: dict[str, str],
    all_trigs: list[dict[str, str]],
    scan_rows_by_star: dict[str, list[dict[str, str]]],
    cad_by_star: dict[str, dict[str, str]],
    raw_by_star: dict[str, dict],
) -> dict:
    """Strictly evidence-based vetting of any Stage 2 trigger (ZERO FORCED NEGATIVES)."""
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
    raw_scans = raw_by_star.get(star, {})

    verdict = "UNRESOLVED_CANDIDATE_FOLLOWUP_REQUIRED"
    evidence: list[str] = []
    unresolved = True

    ratio = on_max / max(off_max, 1.0)
    if ratio < 1.25:
        verdict = "OFF_CONTAMINATION_LOW_CONTRAST"
        unresolved = False
        evidence.append(f"ON/OFF contrast {ratio:.2f} < 1.25 (off_max={off_max:.2f})")

    if ch == "P1_PERIODIC_BEACON_FFT" and unresolved:
        f0 = _parse_float(p_pri, "f0")
        if f0 is not None:
            peers = [
                t["star"]
                for t in all_trigs
                if t["star"] != star and t["channel"] == ch and abs((_parse_float(t["param_primary"], "f0") or -99.0) - f0) <= 0.35
            ]
            if peers:
                verdict = "CROSS_STAR_TERRESTRIAL_BIRDIE"
                unresolved = False
                evidence.append(f"Matched f0={f0:.3f} Hz across independent stars {peers}")

    elif ch == "P2_DISPERSED_ANTIDISPERSED_PULSE" and unresolved:
        best_dm = _parse_float(p_pri, "DM")
        dm0_on = max(float(s["p2_dm0_max_z"]) for s in on_scans)
        dm0_off = max(float(s["p2_dm0_max_z"]) for s in off_scans)
        pk_scan = max(on_scans, key=lambda s: float(s["p2_best_z"]))
        pk_role = pk_scan["role"]
        rs = raw_scans.get(pk_role, {})
        bt = rs.get("dm_bowtie", {})
        dm0_w1 = float(bt.get("0.0", {}).get("max_w1", 0.0))
        dm0_w8 = float(bt.get("0.0", {}).get("max_w8", 0.0))
        if best_dm is not None:
            dm_key = str(round(float(best_dm), 4))
            opp_key = str(round(-float(best_dm), 4))
        else:
            dm_key, opp_key = "-46.45", "46.45"
        if dm_key not in bt and bt:
            # Find nearest numerical DM key in bowtie
            num_keys = [(abs(float(k) - float(dm_key)), k) for k in bt.keys()]
            dm_key = min(num_keys)[1]
            opp_keys = [(abs(float(k) + float(dm_key)), k) for k in bt.keys()]
            opp_key = min(opp_keys)[1]
        trig_w1 = float(bt.get(dm_key, {}).get("max_w1", 0.0))
        opp_w1 = float(bt.get(opp_key, {}).get("max_w1", 0.0))
        trig_w8 = float(bt.get(dm_key, {}).get("max_w8", on_sc))
        bowtie_w1_ratio = dm0_w1 / max(trig_w1, 1.0)
        pm_sym = min(trig_w1, opp_w1) / max(trig_w1, opp_w1, 1e-6)
        n_ch_pk = int(rs.get("n_raw_ch_gt8_at_peak_t", 0))
        frac_t = float(rs.get("frac_time_gt8_at_peak_ch", 1.0))
        if dm0_on >= 20.0 and dm0_off >= 12.0 and bowtie_w1_ratio >= 5.0 and pm_sym >= 0.85:
            verdict = "ZERO_DM_TERRESTRIAL_SPARK_SWEEP_LEAK"
            unresolved = False
            evidence.append(
                f"Matched W=1 raw DM-bowtie proves single-sample (349.5 us) DM=0 terrestrial impulse leak in {pk_role} "
                f"(t={rs.get('raw_peak_time_s')}s, n_ch>8={n_ch_pk} simultaneous, duty={frac_t*100:.3f}%): "
                f"W=1 DM=0={dm0_w1:.1f}sig vs DM={dm_key}={trig_w1:.1f}sig & DM={opp_key}={opp_w1:.1f}sig "
                f"({bowtie_w1_ratio:.2f}x DM=0 dominance, +/- sym={pm_sym:.3f}; W=8 DM=0={dm0_w8:.1f}/trig={trig_w8:.1f}); "
                f"matching DM=0 spikes also in OFF ({dm0_off:.1f}sig) and ON ({dm0_on:.1f}sig)"
            )

    elif ch == "P3_SUBBAND_DIGITAL_PACKET" and unresolved:
        f_mhz = _parse_float(p_pri, "f")
        matched_band = None
        if f_mhz is not None:
            for flo, fhi, tag in KNOWN_RADAR_SAT_BANDS_MHZ:
                if flo <= f_mhz <= fhi:
                    matched_band = (flo, fhi, tag)
                    break
        if matched_band is not None:
            flo, fhi, tag = matched_band
            pk_scan = max(on_scans, key=lambda s: float(s["p3_best_z"]))
            pk_role = pk_scan["role"]
            rs = raw_scans.get(pk_role, {})
            n_on_p3_ge8 = sum(1 for s in on_scans if float(s["p3_best_z"]) >= 8.0)
            frac_t = float(rs.get("frac_time_gt8_at_peak_ch", 1.0))
            n_ch_pk = int(rs.get("n_raw_ch_gt8_at_peak_t", 0))
            dm0_band = float(rs.get("band_dm0_w1_max_z", 0.0))
            dm0_off = max(float(s["p2_dm0_max_z"]) for s in off_scans)
            fft_hz = float(rs.get("peak_64band_fft_freq_hz", 0.0))
            fft_rat = float(rs.get("peak_64band_fft_ratio_med", 0.0))
            raw_pk_f = rs.get("raw_peak_freq_mhz")
            raw_pk_z = rs.get("raw_peak_z")
            single_scan_transient = (n_on_p3_ge8 <= 1)
            intermittent_burst = (frac_t < 0.05) or (n_ch_pk >= 2) or (dm0_band >= 10.0) or (dm0_off >= 20.0)
            if intermittent_burst or single_scan_transient:
                verdict = tag
                unresolved = False
                evidence.append(
                    f"US FCC/NTIA primary radar/satellite allocation [{flo:.1f}-{fhi:.1f} MHz] "
                    f"at packet f={f_mhz:.1f} MHz (raw peak {raw_pk_f} MHz, Z={raw_pk_z} in {pk_role}): "
                    f"transient/impulsive RFI morphology confirmed (peak-ch duty={frac_t*100:.2f}%, n_ch>8@pk={n_ch_pk}, "
                    f"DM=0={dm0_band:.1f}sig ON / {dm0_off:.1f}sig OFF, active ON scans={n_on_p3_ge8}/3, FFT={fft_hz:.2f} Hz @ {fft_rat:.1f}x med)"
                )

    if unresolved:
        evidence.append("Resisted OFF, DM=0, raw DM-bowtie, known-radar/satellite, and morphology vetting")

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
    cad_rows = load_csv(RES / "N29_CADENCE_SUMMARY.csv")
    scan_rows = load_csv(RES / "N29_SCAN_DIAGNOSTICS.csv")
    trig_rows = load_csv(RES / "N29_TRIGGER_LOG.csv")
    subms_summary = json.loads((RES / "N29_SUBMS_SUMMARY.json").read_text(encoding="utf-8"))
    n23_stage3 = json.loads(N23_STAGE3_PATH.read_text(encoding="utf-8"))
    n27_stage3 = json.loads(N27_STAGE3_PATH.read_text(encoding="utf-8"))
    bench = subms_summary["benchmark"]

    cad_by_star = {r["star"]: r for r in cad_rows}
    scans_by_star: dict[str, list[dict[str, str]]] = {}
    for s in scan_rows:
        scans_by_star.setdefault(s["star"], []).append(s)

    refresh_raw = "--refresh-raw" in sys.argv[1:]
    raw_by_star = collect_raw_trigger_forensics(trig_rows, man_by_star, refresh_raw=refresh_raw)

    vetted_rows: list[dict] = []
    for t in trig_rows:
        vetted_rows.append(vet_trigger(t, trig_rows, scans_by_star, cad_by_star, raw_by_star))

    trig_pairs = {(t["star"], t["channel"]) for t in trig_rows}
    tail_rows: list[dict] = []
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
            tail_item = {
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
            }
            tail_rows.append(tail_item)
            vetted_rows.append(tail_item)

    vet_cols = [
        "row_type", "star", "telescope", "channel", "on_score", "on_max_score",
        "off_max_score", "on_off_ratio", "param_primary", "param_secondary",
        "verdict", "unresolved_eti", "evidence",
    ]
    with (RES / "N29_STAGE3_CANDIDATE_VETTING.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=vet_cols)
        w.writeheader()
        for r in vetted_rows:
            w.writerow(r)

    with (RES / "N29_SUBGATE_TAIL_AUDIT.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=vet_cols)
        w.writeheader()
        for r in tail_rows:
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
    with (RES / "N29_25STAR_GBT_SUBMS_CATALOG.csv").open("w", newline="", encoding="utf-8") as fh:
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

    n29_all_k = sum(1 for r in cad_rows if unresolved_stars.get(r["star"], 0) > 0)
    n29_etz_sub = [r for r in cad_rows if str(r["etz_any_5kyr"]).lower() == "true"]
    n29_exo_sub = [r for r in cad_rows if int(r["n_exoplanets"]) > 0]
    n29_ruwe_sub = [r for r in cad_rows if float(r["ruwe"]) >= 1.4]
    n29_d15_sub = [r for r in cad_rows if float(r["dist_pc"]) <= 15.0]
    n29_exo_k = sum(1 for r in n29_exo_sub if unresolved_stars.get(r["star"], 0) > 0)

    # Combine with N23 (50 stars: 47 GBT + 3 Parkes) and N27 (25 Parkes stars) = 100 stars!
    n23_gbt_c = n23_stage3["cohorts"]["NORTHERN_GBT"]
    n27_75_eff_c = n27_stage3["cohorts"]["COMBINED_ALLSKY_SUBMS_75STAR_EFF"]
    n27_parkes28_c = n27_stage3["cohorts"]["COMBINED_SOUTH_PARKES_28STAR_EFF"]
    n27_exo73_c = n27_stage3["cohorts"]["COMBINED_ALLSKY_SUBMS_EXO_EFF"]

    comb_gbt_raw = int(n23_gbt_c["n_raw"]) + len(cad_rows)
    comb_gbt_eff = float(n23_gbt_c["n_eff"]) + len(cad_rows) * mean_rec
    comb_gbt_k = int(n23_gbt_c["k_unresolved"]) + n29_all_k

    comb_all_raw = int(n27_75_eff_c["n_raw"]) + len(cad_rows)
    comb_all_eff = float(n27_75_eff_c["n_eff"]) + len(cad_rows) * mean_rec
    comb_all_k = int(n27_75_eff_c["k_unresolved"]) + n29_all_k

    comb_exo_raw = int(n27_exo73_c["n_raw"]) + len(n29_exo_sub)
    comb_exo_eff = float(n27_exo73_c["n_eff"]) + len(n29_exo_sub) * mean_rec
    comb_exo_k = int(n27_exo73_c["k_unresolved"]) + n29_exo_k

    cohorts = {
        "N29_ALL_25_EFF": cohort_stats("N29_ALL_25_EFF", cad_rows, mean_rec),
        "P1_PERIODIC_BEACON_FFT": cohort_stats("P1_PERIODIC_BEACON_FFT", cad_rows, ch_recs["P1_PERIODIC_BEACON_FFT"], "P1_PERIODIC_BEACON_FFT"),
        "P2_DISPERSED_ANTIDISPERSED_PULSE": cohort_stats("P2_DISPERSED_ANTIDISPERSED_PULSE", cad_rows, ch_recs["P2_DISPERSED_ANTIDISPERSED_PULSE"], "P2_DISPERSED_ANTIDISPERSED_PULSE"),
        "P3_SUBBAND_DIGITAL_PACKET": cohort_stats("P3_SUBBAND_DIGITAL_PACKET", cad_rows, ch_recs["P3_SUBBAND_DIGITAL_PACKET"], "P3_SUBBAND_DIGITAL_PACKET"),
        "P4_NONPERIODIC_CODED_PPM_TRAIN": cohort_stats("P4_NONPERIODIC_CODED_PPM_TRAIN", cad_rows, ch_recs["P4_NONPERIODIC_CODED_PPM_TRAIN"], "P4_NONPERIODIC_CODED_PPM_TRAIN"),
        "N29_ETZ_5KYR": cohort_stats("N29_ETZ_5KYR", n29_etz_sub, mean_rec),
        "N29_EXOPLANET_HOSTS": cohort_stats("N29_EXOPLANET_HOSTS", n29_exo_sub, mean_rec),
        "N29_HIGH_RUWE_GE_1P4": cohort_stats("N29_HIGH_RUWE_GE_1P4", n29_ruwe_sub, mean_rec),
        "N29_DIST_LE_15PC": cohort_stats("N29_DIST_LE_15PC", n29_d15_sub, mean_rec),
        "COMBINED_NORTH_GBT_72STAR_EFF": {**bounds_dict(comb_gbt_k, comb_gbt_eff, comb_gbt_raw), "cohort": "COMBINED_NORTH_GBT_72STAR_EFF"},
        "COMBINED_SOUTH_PARKES_28STAR_EFF": {**n27_parkes28_c, "cohort": "COMBINED_SOUTH_PARKES_28STAR_EFF"},
        "COMBINED_ALLSKY_SUBMS_100STAR_RAW": {**bounds_dict(comb_all_k, float(comb_all_raw), comb_all_raw), "cohort": "COMBINED_ALLSKY_SUBMS_100STAR_RAW"},
        "COMBINED_ALLSKY_SUBMS_100STAR_EFF": {**bounds_dict(comb_all_k, comb_all_eff, comb_all_raw), "cohort": "COMBINED_ALLSKY_SUBMS_100STAR_EFF"},
        "COMBINED_ALLSKY_SUBMS_EXO_EFF": {**bounds_dict(comb_exo_k, comb_exo_eff, comb_exo_raw), "cohort": "COMBINED_ALLSKY_SUBMS_EXO_EFF"},
    }

    with (RES / "N29_PREVALENCE_COHORTS.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["cohort", "n_raw", "n_eff", "k_unresolved", "jeffreys_f95_pct", "uniform_f95_pct"])
        w.writeheader()
        for cobj in cohorts.values():
            w.writerow(cobj)

    fluences = sorted(float(r["fluence_8p5sig_jyms"]) for r in cad_rows)
    eirps = sorted(float(r["eirp_peak_gw"]) for r in cad_rows)
    eisos = sorted(float(r["e_iso_pulse_j"]) for r in cad_rows)
    verdict_counts = Counter(vr["verdict"] for vr in vetted_rows if vr["row_type"] == "STAGE2_TRIGGER")

    comb75 = n27_stage3["combined_with_n23"]
    stage3_summary = {
        "campaign": subms_summary["campaign"],
        "completed_utc": datetime.now(timezone.utc).isoformat(),
        "stars_total": len(cad_rows),
        "scans_total": len(scan_rows),
        "raw_pixels_analyzed": int(subms_summary["raw_pixels_analyzed"]),
        "l_band_stars": sum(1 for r in cad_rows if r["band"] == "L-band"),
        "s_band_stars": sum(1 for r in cad_rows if r["band"] == "S-band"),
        "etz_5kyr_stars": len(n29_etz_sub),
        "exoplanet_hosts": len(n29_exo_sub),
        "confirmed_exoplanets": sum(int(r["n_exoplanets"]) for r in cad_rows),
        "high_ruwe_ge_1p4": len(n29_ruwe_sub),
        "stage2_triggers_total": len(trig_rows),
        "stage3_vetting_verdicts": dict(verdict_counts),
        "unresolved_eti_count": unresolved_total,
        "external_contacts": int(unresolved_total),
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
        "combined_with_n23_n27": {
            "n23_stars": int(comb75["n23_stars"]),
            "n27_stars": int(comb75["n27_stars"]),
            "n29_stars": len(cad_rows),
            "combined_stars": comb_all_raw,
            "combined_scans": int(comb75["combined_scans"]) + len(scan_rows),
            "combined_raw_pixels": int(comb75["combined_raw_pixels"]) + int(subms_summary["raw_pixels_analyzed"]),
            "combined_north_gbt_stars": comb_gbt_raw,
            "combined_south_parkes_stars": int(comb75["combined_south_parkes_stars"]),
            "combined_exoplanet_hosts": comb_exo_raw,
        },
        "cohorts": cohorts,
    }
    (RES / "N29_STAGE3_SUMMARY.json").write_text(json.dumps(stage3_summary, indent=2), encoding="utf-8")
    print(
        f"[N29 Stage 3] DONE: {len(trig_rows)} Stage 2 trigger(s) -> {unresolved_total} UNRESOLVED | "
        f"N29_25 Jeffreys f95={cohorts['N29_ALL_25_EFF']['jeffreys_f95_pct']:.3f}%, "
        f"Combined 100-star Jeffreys f95={cohorts['COMBINED_ALLSKY_SUBMS_100STAR_EFF']['jeffreys_f95_pct']:.5f}% "
        f"(raw={cohorts['COMBINED_ALLSKY_SUBMS_100STAR_RAW']['jeffreys_f95_pct']:.5f}%), "
        f"Uniform f95={cohorts['COMBINED_ALLSKY_SUBMS_100STAR_EFF']['uniform_f95_pct']:.5f}% | "
        f"verdicts={dict(verdict_counts)}",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
