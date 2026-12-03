#!/usr/bin/env python3
"""Stage 3 for Spor N33: Zero-Forced-Negatives Raw HDF5 Forensic Vetting
& 200-Star (< 1.00%) All-Sky Gaia DR4 Sub-Millisecond Census Synthesis.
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
WS = ROOT / "analysis_workspace/work_n33_20261203_gaia_dr4_200star_sub1pct_subms_pulse"
INP = ROOT / "inputs_n33_20261203"
RES = WS / "results"
MANIFEST_PATH = INP / "n33_dr4_50star_subms_manifest.json"
N32_STAGE3_PATH = ROOT / "analysis_workspace/work_n32_20261203_gaia_dr4_150star_subms_pulse/results/N32_STAGE3_SUMMARY.json"
N32_CATALOG_PATH = ROOT / "analysis_workspace/work_n32_20261203_gaia_dr4_150star_subms_pulse/results/N32_50STAR_DR4_SUBMS_CATALOG.csv"
N29_STAGE3_PATH = ROOT / "analysis_workspace/work_n29_20261201_100star_sub2pct_subms_pulse/results/N29_STAGE3_SUMMARY.json"

sys.path.insert(0, str(WS / "scripts"))
import n33_dr4_subms_info_pulse_analyzer as an  # noqa: E402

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
    (2700.0, 2900.0, "KNOWN_SBAND_RADAR_AERONAUTICAL_ASR_MET_2700_2900MHZ"),
    (2900.0, 3100.0, "KNOWN_SBAND_RADAR_MARITIME_AERONAUTICAL_2900_3100MHZ"),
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
    c0, c1, slice_t = int(man_cad["slice_c0"]), int(man_cad["slice_c1"]), int(man_cad["slice_t"])
    sc = [s for s in man_cad["scans"] if s["role"] == role][0]
    raw, fch1, foff, tsamp, rx = an.stream_scan_slice(sc, slice_t, c0, c1)
    cl = an.sanitize_and_downsample(raw, fch1, foff, c0)
    spec, bm, freqs = cl["spec"], cl["band_mask"], cl["band_freqs_mhz"]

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
    zdm_bowtie_w16 = {}
    raw_mean_at_zdm_peak = 0.0
    min_subband_at_zdm_peak = 0.0
    min_subband_freq_mhz = 0.0
    if extra_dms is not None:
        zdm_spec = an._make_zdm_clean(spec, bm)
        dm_grid = sorted(set(BASE_DM_BOWTIE + [round(float(d), 4) for d in extra_dms] + [round(-float(d), 4) for d in extra_dms]))
        for dm_test in dm_grid:
            ts = an._dedisperse_bands(spec, bm, freqs, dm_test, tsamp)
            cs = np.cumsum(np.insert(ts, 0, 0.0))
            b8 = (cs[8:] - cs[:-8]) / math.sqrt(8.0)
            bowtie[str(dm_test)] = {"max_w1": round(float(np.max(ts)), 3), "max_w8": round(float(np.max(b8)), 3)}
            tsz = an._dedisperse_bands(zdm_spec, bm, freqs, dm_test, tsamp)
            csz = np.cumsum(np.insert(tsz, 0, 0.0))
            b16z = (csz[16:] - csz[:-16]) / 4.0
            zdm_bowtie_w16[str(dm_test)] = round(float(np.max(b16z)), 3)
        ts0z = an._dedisperse_bands(zdm_spec, bm, freqs, 0.0, tsamp)
        cs0z = np.cumsum(np.insert(ts0z, 0, 0.0))
        b16_0z = (cs0z[16:] - cs0z[:-16]) / 4.0
        t_pk_z = int(np.argmax(b16_0z)) + 8
        t_lo = max(0, t_pk_z - 8)
        t_hi = min(spec.shape[0], t_pk_z + 8)
        if int(bm.sum()) > 0 and t_hi > t_lo:
            raw_mean_at_zdm_peak = float(np.mean(spec[t_lo:t_hi, bm]))
            bm_idx = np.flatnonzero(bm)
            groups = np.array_split(bm_idx, 8) if bm_idx.size >= 8 else [bm_idx]
            grp_means = [(float(np.mean(spec[t_lo:t_hi, g])), float(np.mean(freqs[g]))) for g in groups if g.size > 0]
            if grp_means:
                min_subband_at_zdm_peak, min_subband_freq_mhz = min(grp_means, key=lambda x: x[0])
        del zdm_spec

    del raw, z_raw, spec
    return {
        "star": star, "role": role, "on_off": sc["on_off"], "mjd": sc.get("mjd"), "filename": sc["filename"],
        "rx_mb": round(rx / 1048576.0, 2), "raw_peak_z": round(float(t_prof_raw[pk_t]), 2),
        "raw_peak_time_s": round(pk_t * tsamp, 4), "raw_peak_freq_mhz": round(float(raw_ch_freqs[pk_c]), 4),
        "n_raw_ch_gt8_at_peak_t": ch_gt8_at_pk, "frac_time_gt8_at_peak_ch": round(frac_t_gt8_pkch, 5),
        "raw_dm0_mean_peak_z": round(float(np.max(t_mean_raw)), 2),
        "band_dm0_w1_max_z": round(float(np.max(dm0_ts)), 2), "band_dm0_w8_max_z": round(float(np.max(dm0_w8)), 2),
        "raw_mean_at_zdm_peak": round(raw_mean_at_zdm_peak, 4),
        "min_subband_at_zdm_peak": round(min_subband_at_zdm_peak, 4),
        "min_subband_freq_mhz": round(min_subband_freq_mhz, 2),
        "top_raw_channels": [{"freq_mhz": round(float(raw_ch_freqs[i]), 3), "max_z": round(float(ch_max[i]), 2)} for i in top_chs],
        "peak_64band_freq_mhz": round(float(freqs[pk_b]), 3), "peak_64band_max_z": round(float(band_max[pk_b]), 2),
        "peak_64band_fft_freq_hz": round(float(fft_freqs[top_f_idx]), 3), "peak_64band_fft_ratio_med": round(float(fft_mag[top_f_idx] / med_fft), 2),
        "peak_64band_gt8_per_1s": hb_1s, "peak_64band_gt8_count": int(hi_b_idx.size),
        "peak_64band_first_s": round(float(hi_b_times[0]), 4) if hi_b_times.size else None,
        "peak_64band_last_s": round(float(hi_b_times[-1]), 4) if hi_b_times.size else None,
        "raw_gt12_per_1s": hr_1s, "peak_band_gaps_ms": gaps_ms, "dm_bowtie": bowtie, "zdm_bowtie_w16": zdm_bowtie_w16,
    }


def collect_raw_trigger_forensics(trig_rows: list[dict[str, str]], man_by_star: dict[str, dict], refresh_raw: bool = False) -> dict[str, dict]:
    raw_cache_path = RES / "N33_TRIGGER_RAW_FORENSICS.json"
    if not trig_rows:
        raw_cache_path.write_text("{}\n", encoding="utf-8")
        print("[N33 Stage 3] 0 Stage 2 triggers -> wrote empty N33_TRIGGER_RAW_FORENSICS.json.", flush=True)
        return {}

    p2_stars = {t["star"] for t in trig_rows if t["channel"] == "P2_DISPERSED_ANTIDISPERSED_PULSE"}
    cached = {}
    if not refresh_raw and raw_cache_path.exists():
        cached = json.loads(raw_cache_path.read_text(encoding="utf-8"))
        ready = all(
            (t["star"] in cached) and (t["star"] not in p2_stars or all("zdm_bowtie_w16" in v for v in cached[t["star"]].values()))
            for t in trig_rows
        )
        if ready:
            print(f"[N33 Stage 3] Reusing verified raw HDF5 forensics from {raw_cache_path.name} ({len(cached)} stars)", flush=True)
            return cached

    star_extra_dm: dict[str, list[float]] = {}
    uniq_stars = sorted({t["star"] for t in trig_rows})
    for t in trig_rows:
        dm_v = _parse_float(t.get("param_primary", ""), "DM")
        if dm_v is not None:
            star_extra_dm.setdefault(t["star"], []).append(dm_v)

    stars_to_stream = [
        st for st in uniq_stars
        if refresh_raw or (st not in cached) or (st in p2_stars and not all("zdm_bowtie_w16" in v for v in cached[st].values()))
    ]
    jobs = [(st, s["role"], star_extra_dm.get(st, [])) for st in stars_to_stream for s in man_by_star[st]["scans"]]
    print(f"[N33 Stage 3] Streaming {len(jobs)} raw scan slices for {len(stars_to_stream)} star(s) (reusing {len(uniq_stars)-len(stars_to_stream)} cached) ...", flush=True)
    raw_by_star: dict[str, dict] = {k: v for k, v in cached.items() if k in uniq_stars}
    for st in stars_to_stream:
        raw_by_star[st] = {}
    with ThreadPoolExecutor(max_workers=4) as ex:
        futs = [ex.submit(inspect_raw_scan, st, rl, man_by_star[st], ex_dm) for st, rl, ex_dm in jobs]
        for fut in futs:
            res = fut.result()
            raw_by_star.setdefault(res["star"], {})[res["role"]] = res
    raw_cache_path.write_text(json.dumps(raw_by_star, indent=2) + "\n", encoding="utf-8")
    return raw_by_star


def vet_trigger(trig: dict[str, str], all_trigs: list[dict[str, str]], scan_rows_by_star: dict[str, list[dict[str, str]]], cad_by_star: dict[str, dict[str, str]], raw_by_star: dict[str, dict]) -> dict:
    star, ch = trig["star"], trig["channel"]
    on_sc, on_max, off_max = float(trig["on_score"]), float(trig["on_max_score"]), float(trig["off_max_score"])
    p_pri, p_sec = trig.get("param_primary", ""), trig.get("param_secondary", "")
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
            peers = [t["star"] for t in all_trigs if t["star"] != star and t["channel"] == ch and abs((_parse_float(t["param_primary"], "f0") or -99.0) - f0) <= 0.35]
            if peers:
                verdict = "CROSS_STAR_TERRESTRIAL_BIRDIE"
                unresolved = False
                evidence.append(f"Matched f0={f0:.3f} Hz across independent stars {peers}")
            else:
                cross_stars = sorted({
                    st for st, srows in scan_rows_by_star.items()
                    if st != star and any(
                        float(s["p1_best_z"]) >= 8.0 and abs(float(s["p1_best_f0_hz"]) - f0) <= 0.35
                        for s in srows
                    )
                })
                off_matches = [
                    s for s in off_scans
                    if float(s["p1_best_z"]) >= 7.5 and abs(float(s["p1_best_f0_hz"]) - f0) <= 0.35
                ]
                if len(cross_stars) >= 2 and len(off_matches) >= 2:
                    off_pk_freqs = sorted({
                        float(raw_scans[s["role"]]["peak_64band_freq_mhz"])
                        for s in off_matches if s["role"] in raw_scans
                    })
                    off_fft_info = [
                        f"{s['role']}={raw_scans[s['role']]['peak_64band_fft_freq_hz']}Hz@"
                        f"{raw_scans[s['role']]['peak_64band_fft_ratio_med']}x(p1={s['p1_best_z']})"
                        for s in off_matches if s["role"] in raw_scans
                    ]
                    verdict = "CROSS_STAR_AND_OFF_SATELLITE_TDMA_CLOCK"
                    unresolved = False
                    evidence.append(
                        f"Matched f0={f0:.3f} Hz across {len(cross_stars)} independent stars "
                        f"({cross_stars[:5]}...) and {len(off_matches)}/{len(off_scans)} OFF scans "
                        f"[{', '.join(off_fft_info)}] at pk64={off_pk_freqs} MHz"
                    )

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
        dm_key = str(round(float(best_dm), 4)) if best_dm is not None else "-46.45"
        opp_key = str(round(-float(best_dm), 4)) if best_dm is not None else "46.45"
        if dm_key not in bt and bt:
            dm_key = min((abs(float(k) - float(dm_key)), k) for k in bt.keys())[1]
            opp_key = min((abs(float(k) + float(dm_key)), k) for k in bt.keys())[1]
        trig_w1 = float(bt.get(dm_key, {}).get("max_w1", 0.0))
        opp_w1 = float(bt.get(opp_key, {}).get("max_w1", 0.0))
        trig_w8 = float(bt.get(dm_key, {}).get("max_w8", on_sc))
        bowtie_w1_ratio = dm0_w1 / max(trig_w1, 1.0)
        pm_sym = min(trig_w1, opp_w1) / max(trig_w1, opp_w1, 1e-6)
        n_ch_pk = int(rs.get("n_raw_ch_gt8_at_peak_t", 0))
        frac_t = float(rs.get("frac_time_gt8_at_peak_ch", 1.0))
        if (dm0_on >= 20.0 and dm0_off >= 12.0 and bowtie_w1_ratio >= 5.0 and pm_sym >= 0.85) or (
            dm0_w1 >= 100.0 and bowtie_w1_ratio >= 5.0 and pm_sym >= 0.85
        ):
            verdict = "ZERO_DM_TERRESTRIAL_SPARK_SWEEP_LEAK"
            unresolved = False
            evidence.append(
                f"Raw DM-bowtie proves DM=0 terrestrial impulse leak in {pk_role} (n_ch>8={n_ch_pk}, duty={frac_t*100:.3f}%): "
                f"W=1 DM=0={dm0_w1:.1f}sig vs DM={dm_key}={trig_w1:.1f}sig & DM={opp_key}={opp_w1:.1f}sig "
                f"({bowtie_w1_ratio:.2f}x DM=0, sym={pm_sym:.3f}, W=8 DM=0={dm0_w8:.1f}/trig={trig_w8:.1f}, OFF={dm0_off:.1f}sig)"
            )
        if unresolved:
            n_valid_on = int(pk_scan.get("n_valid_bands", 64))
            rfi_pct_on = float(pk_scan.get("rfi_masked_pct", 0.0))
            n_off_blackout = sum(1 for s in off_scans if int(s.get("n_valid_bands", 64)) <= 2)
            raw_pk_freq = rs.get("raw_peak_freq_mhz")
            raw_pk_z_on = float(rs.get("raw_peak_z", 0.0))
            off_raw_max_z = max((float(raw_scans[s["role"]].get("raw_peak_z", 0.0)) for s in off_scans if s["role"] in raw_scans), default=0.0)
            matched_band = None
            if raw_pk_freq is not None:
                for flo, fhi, tag in KNOWN_RADAR_SAT_BANDS_MHZ:
                    if flo <= float(raw_pk_freq) <= fhi:
                        matched_band = (flo, fhi, tag)
                        break
            if (
                matched_band is not None
                and n_valid_on <= 8
                and rfi_pct_on >= 85.0
                and n_off_blackout >= 2
                and dm0_w1 >= 10.0
                and trig_w1 <= dm0_w1 * 1.05
                and trig_w8 <= dm0_w8 * 1.05
                and pm_sym >= 0.85
                and raw_pk_z_on >= 1e6
                and off_raw_max_z >= 1e6
            ):
                flo, fhi, tag = matched_band
                verdict = f"RFI_BLACKOUT_FLAT_BOWTIE_{tag}"
                unresolved = False
                evidence.append(
                    f"RFI blackout in {pk_role} (rfi_masked={rfi_pct_on:.2f}%, n_valid={n_valid_on}/64, "
                    f"OFF_blackout={n_off_blackout}/{len(off_scans)}) saturated in [{flo:.1f}-{fhi:.1f} MHz] "
                    f"(ON raw_pk={raw_pk_z_on:.2e} @ {raw_pk_freq:.2f} MHz, OFF raw_pk={off_raw_max_z:.2e}) "
                    f"with flat non-dispersed bowtie (DM=0 w1={dm0_w1:.1f}/w8={dm0_w8:.1f} vs "
                    f"DM={dm_key} w1={trig_w1:.1f}/w8={trig_w8:.1f}, opp w1={opp_w1:.1f}, sym={pm_sym:.3f})"
                )
        if unresolved:
            zbt = rs.get("zdm_bowtie_w16", {})
            z_dm0 = float(zbt.get("0.0", 0.0))
            z_trig = float(zbt.get(dm_key, 0.0))
            z_opp = float(zbt.get(opp_key, 0.0))
            z_sym = min(z_trig, z_opp) / max(z_trig, z_opp, 1e-6)
            raw_m = float(rs.get("raw_mean_at_zdm_peak", 0.0))
            min_sb = float(rs.get("min_subband_at_zdm_peak", 0.0))
            min_sbf = float(rs.get("min_subband_freq_mhz", 0.0))
            if raw_m <= -0.25 and min_sb <= -5.0 and z_dm0 >= z_trig * 0.98 and z_sym >= 0.90:
                verdict = "ZERO_DM_NEGATIVE_DROPOUT_ZDM_INVERSION_ARTIFACT"
                unresolved = False
                evidence.append(
                    f"Pre-ZDM negative dropout in {pk_role} (raw_mean={raw_m:+.3f}sig, min_subband={min_sb:+.2f}sig "
                    f"@ {min_sbf:.1f} MHz) inverted by Eatough Zero-DM subtraction into symmetric DM=0 post-ZDM peak: "
                    f"W=16 DM=0={z_dm0:.2f}sig >= DM={dm_key}={z_trig:.2f}sig & DM={opp_key}={z_opp:.2f}sig (sym={z_sym:.3f})"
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
            if (frac_t < 0.05) or (n_ch_pk >= 2) or (dm0_band >= 10.0) or (dm0_off >= 20.0) or (n_on_p3_ge8 <= 1):
                verdict = tag
                unresolved = False
                evidence.append(
                    f"Known radar/satellite band [{flo:.1f}-{fhi:.1f} MHz] at f={f_mhz:.1f} MHz in {pk_role} "
                    f"(duty={frac_t*100:.2f}%, n_ch>8={n_ch_pk}, DM=0 ON={dm0_band:.1f}/OFF={dm0_off:.1f}sig, "
                    f"active_ON={n_on_p3_ge8}/3, FFT={fft_hz:.2f} Hz @ {fft_rat:.1f}x med)"
                )

    if unresolved:
        evidence.append("Resisted OFF, DM=0, raw DM-bowtie, known-radar/satellite, and morphology vetting")

    return {
        "row_type": "STAGE2_TRIGGER", "star": star, "telescope": cad["telescope"], "band_family": cad["band_family"],
        "channel": ch, "on_score": round(on_sc, 3), "on_max_score": round(on_max, 3), "off_max_score": round(off_max, 3),
        "on_off_ratio": round(ratio, 3), "param_primary": p_pri, "param_secondary": p_sec,
        "verdict": verdict, "unresolved_eti": 1 if unresolved else 0, "evidence": "; ".join(evidence),
    }


def main() -> int:
    man = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    man_by_star = {c["star"]: c for c in man["cadences"]}
    cad_rows = load_csv(RES / "N33_CADENCE_SUMMARY.csv")
    scan_rows = load_csv(RES / "N33_SCAN_DIAGNOSTICS.csv")
    trig_rows = load_csv(RES / "N33_TRIGGER_LOG.csv")
    subms_summary = json.loads((RES / "N33_SUBMS_SUMMARY.json").read_text(encoding="utf-8"))
    n32_stage3 = json.loads(N32_STAGE3_PATH.read_text(encoding="utf-8"))
    n32_cat = load_csv(N32_CATALOG_PATH)
    n29_stage3 = json.loads(N29_STAGE3_PATH.read_text(encoding="utf-8"))
    bench = subms_summary["benchmark"]

    cad_by_star = {r["star"]: r for r in cad_rows}
    scans_by_star: dict[str, list[dict[str, str]]] = {}
    for s in scan_rows:
        scans_by_star.setdefault(s["star"], []).append(s)

    refresh_raw = "--refresh-raw" in sys.argv[1:]
    raw_by_star = collect_raw_trigger_forensics(trig_rows, man_by_star, refresh_raw=refresh_raw)

    vetted_rows: list[dict] = [vet_trigger(t, trig_rows, scans_by_star, cad_by_star, raw_by_star) for t in trig_rows]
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
            on_v, off_v = float(r[on_col]), float(r[off_col])
            ratio = on_v / max(off_v, 1.0)
            verdict = "SUB_GATE_OFF_VETTED_RFI" if off_v >= 6.0 else "SUB_GATE_GAUSSIAN_NOISE_TAIL"
            tail_item = {
                "row_type": "SUB_GATE_TAIL", "star": r["star"], "telescope": r["telescope"], "band_family": r["band_family"],
                "channel": ch_name, "on_score": round(on_v, 3), "on_max_score": round(on_v, 3), "off_max_score": round(off_v, 3),
                "on_off_ratio": round(ratio, 3), "param_primary": pfn(r), "param_secondary": f"dist={r['dist_pc']} pc",
                "verdict": verdict, "unresolved_eti": 0, "evidence": f"Sub-gate tail cleanly below Stage 2 gate or OFF={off_v:.2f} veto",
            }
            tail_rows.append(tail_item)
            vetted_rows.append(tail_item)

    vet_cols = [
        "row_type", "star", "telescope", "band_family", "channel", "on_score", "on_max_score",
        "off_max_score", "on_off_ratio", "param_primary", "param_secondary", "verdict", "unresolved_eti", "evidence",
    ]
    for fn, rows_out in [("N33_STAGE3_CANDIDATE_VETTING.csv", vetted_rows), ("N33_SUBGATE_TAIL_AUDIT.csv", tail_rows)]:
        with (RES / fn).open("w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=vet_cols)
            w.writeheader()
            w.writerows(rows_out)

    unresolved_stars = Counter()
    unresolved_total = 0
    for vr in vetted_rows:
        if vr["unresolved_eti"] == 1:
            unresolved_stars[vr["star"]] += 1
            unresolved_total += 1

    mean_rec = float(bench["mean_signal_recall_pct"]) / 100.0
    ch_recs = {
        k: float(bench[k]["recall_own_pct"]) / 100.0
        for k in ("P1_PERIODIC_BEACON_FFT", "P2_DISPERSED_ANTIDISPERSED_PULSE", "P3_SUBBAND_DIGITAL_PACKET", "P4_NONPERIODIC_CODED_PPM_TRAIN")
    }

    sorted_cads = sorted(cad_rows, key=lambda r: float(r["dist_pc"]))
    cat_cols = list(cad_rows[0].keys()) + ["eff_weight", "unresolved_triggers"]
    with (RES / "N33_50STAR_DR4_SUBMS_CATALOG.csv").open("w", newline="", encoding="utf-8") as fh:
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
            k = len({vr["star"] for vr in vetted_rows if vr["row_type"] == "STAGE2_TRIGGER" and vr["unresolved_eti"] == 1 and vr["channel"] == ch_filter and vr["star"] in st_set})
        return {**bounds_dict(k, len(sub) * weight, len(sub)), "cohort": name}

    def is_true(v: object) -> bool:
        return str(v or "").strip().lower() in ("true", "1", "yes", "t")

    n33_gbt_sub = [r for r in cad_rows if r["telescope"] == "GBT"]
    n33_pks_sub = [r for r in cad_rows if r["telescope"] == "Parkes"]
    n33_exo_sub = [r for r in cad_rows if is_true(r["exoplanet_host"])]
    n33_nss_sub = [r for r in cad_rows if is_true(r["new_vs_dr3_nss"])]
    n33_clean_sub = [r for r in cad_rows if float(r["mean_rfi_pct"]) <= 80.0]

    n33_all_k = sum(1 for r in cad_rows if unresolved_stars.get(r["star"], 0) > 0)
    n33_gbt_k = sum(1 for r in n33_gbt_sub if unresolved_stars.get(r["star"], 0) > 0)
    n33_pks_k = sum(1 for r in n33_pks_sub if unresolved_stars.get(r["star"], 0) > 0)
    n33_exo_k = sum(1 for r in n33_exo_sub if unresolved_stars.get(r["star"], 0) > 0)
    n33_clean_k = sum(1 for r in n33_clean_sub if unresolved_stars.get(r["star"], 0) > 0)

    p_cohorts = n32_stage3["cohorts"]
    c150_eff = p_cohorts["COMBINED_ALLSKY_SUBMS_150STAR_EFF"]
    c110_gbt = p_cohorts["COMBINED_NORTH_GBT_110STAR_EFF"]
    c40_pks = p_cohorts["COMBINED_SOUTH_PARKES_40STAR_EFF"]
    c107_exo = p_cohorts["COMBINED_ALLSKY_SUBMS_EXO_EFF"]
    comb_prev = n32_stage3["combined_with_n23_n27_n29"]

    comb_gbt_raw = int(c110_gbt["n_raw"]) + len(n33_gbt_sub)
    comb_gbt_eff = float(c110_gbt["n_eff"]) + len(n33_gbt_sub) * mean_rec
    comb_gbt_k = int(c110_gbt["k_unresolved"]) + n33_gbt_k

    comb_pks_raw = int(c40_pks["n_raw"]) + len(n33_pks_sub)
    comb_pks_eff = float(c40_pks["n_eff"]) + len(n33_pks_sub) * mean_rec
    comb_pks_k = int(c40_pks["k_unresolved"]) + n33_pks_k

    comb_all_raw = int(c150_eff["n_raw"]) + len(cad_rows)
    comb_all_eff = float(c150_eff["n_eff"]) + len(cad_rows) * mean_rec
    comb_all_k = int(c150_eff["k_unresolved"]) + n33_all_k

    comb_exo_raw = int(c107_exo["n_raw"]) + len(n33_exo_sub)
    comb_exo_eff = float(c107_exo["n_eff"]) + len(n33_exo_sub) * mean_rec
    comb_exo_k = int(c107_exo["k_unresolved"]) + n33_exo_k

    # Clean <=80% RFI sensitivity cohort across 200 stars (N23..N29 had <=80% RFI + N32<=80% + N33<=80%)
    n32_clean = [r for r in n32_cat if float(r["mean_rfi_pct"]) <= 80.0]
    n32_clean_eff = sum(float(r["eff_weight"]) for r in n32_clean)
    n29_100_eff = float(n29_stage3["cohorts"]["COMBINED_ALLSKY_SUBMS_100STAR_EFF"]["n_eff"])
    comb_clean_raw = 100 + len(n32_clean) + len(n33_clean_sub)
    comb_clean_eff = n29_100_eff + n32_clean_eff + len(n33_clean_sub) * mean_rec
    comb_clean_k = int(comb_all_k) + n33_clean_k - n33_all_k

    cohorts = {
        "N33_ALL_50_EFF": cohort_stats("N33_ALL_50_EFF", cad_rows, mean_rec),
        "N33_CLEAN_RFI_LE80_EFF": cohort_stats("N33_CLEAN_RFI_LE80_EFF", n33_clean_sub, mean_rec),
        "P1_PERIODIC_BEACON_FFT": cohort_stats("P1_PERIODIC_BEACON_FFT", cad_rows, ch_recs["P1_PERIODIC_BEACON_FFT"], "P1_PERIODIC_BEACON_FFT"),
        "P2_DISPERSED_ANTIDISPERSED_PULSE": cohort_stats("P2_DISPERSED_ANTIDISPERSED_PULSE", cad_rows, ch_recs["P2_DISPERSED_ANTIDISPERSED_PULSE"], "P2_DISPERSED_ANTIDISPERSED_PULSE"),
        "P3_SUBBAND_DIGITAL_PACKET": cohort_stats("P3_SUBBAND_DIGITAL_PACKET", cad_rows, ch_recs["P3_SUBBAND_DIGITAL_PACKET"], "P3_SUBBAND_DIGITAL_PACKET"),
        "P4_NONPERIODIC_CODED_PPM_TRAIN": cohort_stats("P4_NONPERIODIC_CODED_PPM_TRAIN", cad_rows, ch_recs["P4_NONPERIODIC_CODED_PPM_TRAIN"], "P4_NONPERIODIC_CODED_PPM_TRAIN"),
        "N33_EXOPLANETS": cohort_stats("N33_EXOPLANETS", n33_exo_sub, mean_rec),
        "N33_DR4_NEW_NSS": cohort_stats("N33_DR4_NEW_NSS", n33_nss_sub, mean_rec),
        "N33_GBT": cohort_stats("N33_GBT", n33_gbt_sub, mean_rec),
        "N33_PARKES": cohort_stats("N33_PARKES", n33_pks_sub, mean_rec),
        "COMBINED_NORTH_GBT_150STAR_EFF": {**bounds_dict(comb_gbt_k, comb_gbt_eff, comb_gbt_raw), "cohort": "COMBINED_NORTH_GBT_150STAR_EFF"},
        "COMBINED_SOUTH_PARKES_50STAR_EFF": {**bounds_dict(comb_pks_k, comb_pks_eff, comb_pks_raw), "cohort": "COMBINED_SOUTH_PARKES_50STAR_EFF"},
        "COMBINED_ALLSKY_SUBMS_EXO_EFF": {**bounds_dict(comb_exo_k, comb_exo_eff, comb_exo_raw), "cohort": "COMBINED_ALLSKY_SUBMS_EXO_EFF"},
        "COMBINED_CLEAN_RFI_LE80_EFF": {**bounds_dict(comb_clean_k, comb_clean_eff, comb_clean_raw), "cohort": "COMBINED_CLEAN_RFI_LE80_EFF"},
        "COMBINED_ALLSKY_SUBMS_200STAR_RAW": {**bounds_dict(comb_all_k, float(comb_all_raw), comb_all_raw), "cohort": "COMBINED_ALLSKY_SUBMS_200STAR_RAW"},
        "COMBINED_ALLSKY_SUBMS_200STAR_EFF": {**bounds_dict(comb_all_k, comb_all_eff, comb_all_raw), "cohort": "COMBINED_ALLSKY_SUBMS_200STAR_EFF"},
    }

    with (RES / "N33_PREVALENCE_COHORTS.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["cohort", "n_raw", "n_eff", "k_unresolved", "jeffreys_f95_pct", "uniform_f95_pct"])
        w.writeheader()
        w.writerows(cohorts.values())

    fluences = sorted(float(r["fluence_8p5sig_jyms"]) for r in cad_rows)
    eirps = sorted(float(r["eirp_peak_gw"]) for r in cad_rows if float(r["eirp_peak_gw"]) > 0.0)
    eisos = sorted(float(r["e_iso_pulse_j"]) for r in cad_rows if float(r["e_iso_pulse_j"]) > 0.0)
    verdict_counts = Counter(vr["verdict"] for vr in vetted_rows if vr["row_type"] == "STAGE2_TRIGGER")

    stage3_summary = {
        "campaign": subms_summary["campaign"],
        "completed_utc": datetime.now(timezone.utc).isoformat(),
        "stars_total": len(cad_rows),
        "scans_total": len(scan_rows),
        "raw_pixels_analyzed": int(subms_summary["raw_pixels_analyzed"]),
        "band_counts": subms_summary["band_counts"],
        "exoplanet_hosts": len(n33_exo_sub),
        "dr4_new_nss": len(n33_nss_sub),
        "clean_rfi_le80_stars": len(n33_clean_sub),
        "stage2_triggers_total": len(trig_rows),
        "subgate_tails_audited": len(tail_rows),
        "stage3_vetting_verdicts": dict(verdict_counts),
        "unresolved_eti_count": unresolved_total,
        "unresolved_eti_stars": len(unresolved_stars),
        "external_contacts": int(unresolved_total),
        "mean_signal_recall_pct": bench["mean_signal_recall_pct"],
        "null_noise_fpr_pct": bench["NULL_NOISE_FPR"]["fpr_pct"],
        "calibration": {
            "min_fluence_8p5sig_jyms": fluences[0],
            "median_fluence_8p5sig_jyms": fluences[len(fluences) // 2],
            "min_eirp_peak_gw": eirps[0] if eirps else 0.0,
            "median_eirp_peak_gw": eirps[len(eirps) // 2] if eirps else 0.0,
            "min_e_iso_pulse_j": eisos[0] if eisos else 0.0,
            "median_e_iso_pulse_j": eisos[len(eisos) // 2] if eisos else 0.0,
        },
        "combined_with_n23_n27_n29_n32": {
            "n23_stars": int(comb_prev["n23_stars"]),
            "n27_stars": int(comb_prev["n27_stars"]),
            "n29_stars": int(comb_prev["n29_stars"]),
            "n32_stars": int(comb_prev["n32_stars"]),
            "n33_stars": len(cad_rows),
            "combined_stars": comb_all_raw,
            "combined_scans": int(comb_prev["combined_scans"]) + len(scan_rows),
            "combined_raw_pixels": int(comb_prev["combined_raw_pixels"]) + int(subms_summary["raw_pixels_analyzed"]),
            "combined_north_gbt_stars": comb_gbt_raw,
            "combined_south_parkes_stars": comb_pks_raw,
            "combined_exoplanet_hosts": comb_exo_raw,
        },
        "cohorts": cohorts,
    }
    (RES / "N33_STAGE3_SUMMARY.json").write_text(json.dumps(stage3_summary, indent=2) + "\n", encoding="utf-8")
    print(
        f"[N33 Stage 3] DONE: {len(trig_rows)} Stage 2 trigger(s) -> {unresolved_total} UNRESOLVED | "
        f"Combined 200-star Jeffreys f95={cohorts['COMBINED_ALLSKY_SUBMS_200STAR_EFF']['jeffreys_f95_pct']:.5f}% "
        f"(raw={cohorts['COMBINED_ALLSKY_SUBMS_200STAR_RAW']['jeffreys_f95_pct']:.5f}%), "
        f"verdicts={dict(verdict_counts)}",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
