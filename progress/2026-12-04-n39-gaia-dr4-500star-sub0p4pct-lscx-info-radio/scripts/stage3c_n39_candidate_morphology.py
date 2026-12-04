#!/usr/bin/env python3
"""Spor N39 Stage 3C (Read-Only Diagnostic): Exact 2D pixel morphology,
per-scan peak tracking, linear drift rates, and EIRP thresholds for the
4 Stage 2 G4 triggers (preserving sealed Stage 3 summary untouched).
"""
from __future__ import annotations

import csv
import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
WS39 = ROOT / "analysis_workspace/work_n39_20261204_gaia_dr4_500star_sub0p4pct_lscx_info_radio"
RES = WS39 / "results"


def main() -> int:
    npz = np.load(RES / "n39_cutouts.npz")
    cat = {r["star"]: r for r in csv.DictReader((RES / "N39_69STAR_DR4_CATALOG.csv").open("r", encoding="utf-8", newline=""))}
    vet = {r["star"]: r for r in csv.DictReader((RES / "N39_STAGE3_FORENSIC_VETTING.csv").open("r", encoding="utf-8", newline=""))}
    trig_rows = list(csv.DictReader((RES / "N39_STAGE2_TRIGGERS.csv").open("r", encoding="utf-8", newline="")))

    roles = [("A1", "ON"), ("B1", "OFF"), ("A2", "ON"), ("C1", "OFF"), ("A3", "ON"), ("D1", "OFF")]
    out_cases = []
    for tr in trig_rows:
        st = tr["star"]
        ck = tr["cutout_key"]
        arr = npz[ck]
        crow = cat[st]
        vrow = vet[st]
        df_hz = float(crow["df_hz"])
        tsamp = float(crow["tsamp_s"])
        n_time = int(crow["n_time"])
        cad_dur_s = n_time * tsamp

        scan_stats = []
        on_bins = []
        for si, (rl, oo) in enumerate(roles):
            sub = arr[si]
            mx = float(np.max(sub))
            ti, fi = np.unravel_index(int(np.argmax(sub)), sub.shape)
            sp = np.mean(sub, axis=0)
            sp_mx = float(np.max(sp))
            sp_fi = int(np.argmax(sp))
            top4_col = np.sort(sub, axis=0)[-4:, :].sum(axis=0) / 2.0
            t4_mx = float(np.max(top4_col))
            t4_fi = int(np.argmax(top4_col))
            n_gt5 = int(np.sum(sub > 5.0))
            if oo == "ON":
                on_bins.append((si, t4_fi, t4_mx))
            scan_stats.append({
                "role": rl, "on_off": oo,
                "pix_max_sigma": round(mx, 3), "pix_max_t": int(ti), "pix_max_f_bin": int(fi),
                "spec_max_sigma": round(sp_mx, 3), "spec_max_f_bin": int(sp_fi),
                "top4_col_sigma": round(t4_mx, 3), "top4_col_f_bin": int(t4_fi),
                "n_pixels_gt5sig": n_gt5,
            })

        # Drift estimate from A1 -> A3 (4 scan intervals ~ 4*300s) using scan MJD/dt proxy ~ 2*t_obs_s per scan step
        df_a1_a3_bins = on_bins[2][1] - on_bins[0][1]
        drift_hz_s = round((df_a1_a3_bins * df_hz) / max(1.0, 4.0 * cad_dur_s), 4)
        out_cases.append({
            "star": st,
            "band_family": tr["band_family"],
            "slab": tr["slab"],
            "block": int(tr["block"]),
            "freq_mhz": float(tr["freq_mhz"]),
            "dist_pc": float(crow["dist_pc"]),
            "eirp_10sig_w1_gw": float(crow["eirp_w1_gw"]),
            "eirp_g4_packet_gw": float(crow["eirp_g4_packet_w1_gw"]),
            "forensic_verdict": vrow["forensic_verdict"],
            "unresolved_eti": int(vrow["unresolved_eti"]),
            "raw_off_loc_max": float(vrow["raw_off_loc_max"]) if vrow["raw_off_loc_max"] else 0.0,
            "a1_to_a3_bin_shift": int(df_a1_a3_bins),
            "approx_drift_hz_per_s": drift_hz_s,
            "scans": scan_stats,
        })

    payload = {
        "campaign": "SPOR_N39_STAGE3C_CANDIDATE_MORPHOLOGY",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "read_only_diagnostic": True,
        "cases": out_cases,
    }
    (RES / "N39_STAGE3C_CANDIDATE_MORPHOLOGY.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(payload, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
