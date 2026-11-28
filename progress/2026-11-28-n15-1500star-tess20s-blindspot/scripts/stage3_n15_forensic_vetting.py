#!/usr/bin/env python3
"""Stage 3 Forensic Vetting for Spor N15 (All 20 Triggers across 1,500 TESS 20-Second Milky Way Stars)."""
from __future__ import annotations

import csv
import datetime as dt
import io
import json
import math
import re
import sys
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from astropy.io import fits
import numpy as np

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
WS = ROOT / "analysis_workspace/work_n15_20261128_1500star_tess20s_blindspot"
INP = ROOT / "inputs_n15_20261128"
RES = WS / "results"
TRIG_DIR = INP / "stage3_triggers"

sys.path.insert(0, str(WS / "scripts"))
from n15_1500star_tess20s_streaming_analyzer import detrend_20min, detrend_abs_mad, detect_f1, detect_f2, detect_f3

URL_RE = re.compile(r"(https://\S+/tess\d+-s(\d{4})-(\d{16})-\d{4}-[as]_fast-lc\.fits)")


def query_simbad(ra: str, dec: str) -> tuple[str, str, str]:
    q = urllib.parse.urlencode({
        "REQUEST": "doQuery", "LANG": "ADQL", "FORMAT": "csv",
        "QUERY": f"SELECT TOP 1 main_id, otype, sp_type FROM basic WHERE CONTAINS(POINT('ICRS',ra,dec),CIRCLE('ICRS',{ra},{dec},0.015))=1",
    })
    for att in range(2):
        try:
            txt = urllib.request.urlopen(urllib.request.Request(f"https://simbad.harvard.edu/simbad/sim-tap/sync?{q}", headers={"User-Agent": "SETIsearch-N15-Stage3/1.0"}), timeout=15).read().decode("utf-8", errors="replace")
            lines = txt.splitlines()
            if len(lines) >= 2:
                row = next(csv.reader([lines[1]]))
                return row[0], row[1], row[2]
        except Exception:
            time.sleep(0.8)
    return "", "", ""


def discover_alt_sectors(trig_tics: dict[int, int]) -> dict[int, list[tuple[int, str]]]:
    def _one(sec: int):
        u = f"https://archive.stsci.edu/missions/tess/download_scripts/sector/tesscurl_sector_{sec}_fast-lc.sh"
        try:
            txt = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "SETIsearch-N15-Stage3/1.0"}), timeout=15).read().decode("utf-8", errors="replace")
            out = []
            for full_u, s_str, tic_s in URL_RE.findall(txt):
                tid = int(tic_s)
                if tid in trig_tics and int(s_str) != trig_tics[tid]:
                    out.append((tid, int(s_str), full_u))
            return out
        except Exception:
            return []

    by_tic: dict[int, list[tuple[int, str]]] = {}
    with ThreadPoolExecutor(max_workers=12) as ex:
        for sub in ex.map(_one, range(27, 86)):
            for tid, sec, u in sub:
                by_tic.setdefault(tid, []).append((sec, u))
    for k in by_tic:
        by_tic[k].sort(key=lambda x: -x[0])
    return by_tic


def inspect_raw_quality_and_sec2(tr: dict[str, str], alt_list: list[tuple[int, str]]) -> dict[str, object]:
    tpk = float(tr["t_pk"])
    buf = urllib.request.urlopen(urllib.request.Request(tr["url"], headers={"User-Agent": "SETIsearch-N15-Stage3/1.0"}), timeout=35).read()
    with fits.open(io.BytesIO(buf), memmap=False) as h:
        d = h[1].data
        t = np.asarray(d["TIME"], dtype=np.float64)
        q = np.asarray(d["QUALITY"], dtype=np.int32)
    k = int(np.nanargmin(np.abs(t - tpk)))
    lo, hi = max(0, k - 30), min(t.size, k + 31)
    nz_q = [(round(float((t[j] - tpk) * 86400.0), 1), int(q[j])) for j in range(lo, hi) if q[j] != 0 and np.isfinite(t[j])]

    sec2_checked = False
    sec2_info = "none"
    sec2_rep = False
    if alt_list:
        sec2_num, sec2_url = alt_list[0]
        try:
            b2 = urllib.request.urlopen(urllib.request.Request(sec2_url, headers={"User-Agent": "SETIsearch-N15-Stage3/1.0"}), timeout=35).read()
            with fits.open(io.BytesIO(b2), memmap=False) as h2:
                d2 = h2[1].data
                q2 = np.asarray(d2["QUALITY"], dtype=np.int32)
                t2 = np.asarray(d2["TIME"], dtype=np.float64)
                p2 = np.asarray(d2["PDCSAP_FLUX"], dtype=np.float64)
                s2 = np.asarray(d2["SAP_FLUX"], dtype=np.float64)
                bk2 = np.asarray(d2["SAP_BKG"], dtype=np.float64)
                mx2 = np.asarray(d2["MOM_CENTR1"], dtype=np.float64)
                my2 = np.asarray(d2["MOM_CENTR2"], dtype=np.float64)
            m2 = (q2 == 0) & np.isfinite(t2) & np.isfinite(p2) & np.isfinite(s2) & np.isfinite(bk2) & (p2 > 0) & (s2 > 0)
            t2, p2, s2, bk2 = t2[m2], p2[m2], s2[m2], bk2[m2]
            mx2 = np.where(np.isfinite(mx2[m2]), mx2[m2], np.nanmedian(mx2[m2]))
            my2 = np.where(np.isfinite(my2[m2]), my2[m2], np.nanmedian(my2[m2]))
            zp2, sig2 = detrend_20min(p2)
            zs2, _ = detrend_20min(s2)
            zb2 = detrend_abs_mad(bk2)
            zc2 = np.hypot(detrend_abs_mad(mx2), detrend_abs_mad(my2)).astype(np.float32)
            ch = tr["channel"]
            if ch == "F1_SUBMINUTE_LASER":
                r = detect_f1(zp2, zs2, zb2, zc2, t2)
                sec2_rep = bool(r["hit"])
                sec2_info = f"sec={sec2_num}, F1_hit={sec2_rep}(Z={r['z_pdc']})"
            elif ch == "F2_SUPER_NYQUIST_PULSE_TRAIN":
                r = detect_f2(zp2, zb2, t2)
                sec2_rep = bool(r["hit"])
                sec2_info = f"sec={sec2_num}, F2_hit={sec2_rep}(Z={r['z_harm']})"
            else:
                r = detect_f3(zp2, sig2, zs2, zb2, zc2, t2)
                sec2_rep = bool(r["hit"])
                sec2_info = f"sec={sec2_num}, F3_hit={sec2_rep}(Z={r['z_dip_pdc']})"
            sec2_checked = True
        except Exception as exc:
            sec2_info = f"sec={sec2_num}_err:{str(exc)[:40]}"

    return {"nz_q": nz_q, "sec2_checked": sec2_checked, "sec2_rep": sec2_rep, "sec2_info": sec2_info}


def main() -> int:
    t0 = time.time()
    with (RES / "N15_STAGE2_TRIGGERS.csv").open("r", encoding="utf-8", newline="") as fh:
        triggers = list(csv.DictReader(fh))

    trig_tics = {int(t["tic_id"]): int(t["sector"]) for t in triggers}
    alt_map = discover_alt_sectors(trig_tics)

    with ThreadPoolExecutor(max_workers=6) as ex:
        simbad_res = list(ex.map(lambda t: query_simbad(t["ra"], t["dec"]), triggers))
        raw_res = list(ex.map(lambda t: inspect_raw_quality_and_sec2(t, alt_map.get(int(t["tic_id"]), [])), triggers))

    vetted: list[dict[str, object]] = []
    counts_by_veto: dict[str, int] = {}

    for tr, (sb_id, sb_type, sb_sp), raw in zip(triggers, simbad_res, raw_res):
        tic = tr["tic_id"]
        ch = tr["channel"]
        tpk = float(tr["t_pk"])
        teff = float(tr["teff"])
        d = np.load(TRIG_DIR / f"TIC_{tic}.npz")
        t, zp, zb, zc = d["time"], d["z_pdc"], d["z_bkg"], d["z_cent"]
        cx, cy = d["cx"], d["cy"]
        k = int(np.argmin(np.abs(t - tpk)))

        lo4, hi4 = max(0, k - 4), min(t.size, k + 5)
        lo10, hi10 = max(0, k - 10), min(t.size, k + 11)
        lo30, hi30 = max(0, k - 30), min(t.size, k + 31)
        zb_ext_max = float(np.max(zb[lo10:hi10]))
        zb_core_sum = float(np.sum(np.maximum(zb[max(0, k - 2) : min(t.size, k + 3)], 0.0)))
        cx0, cy0 = float(np.median(cx[lo30:hi30])), float(np.median(cy[lo30:hi30]))
        dr_px_pk = float(np.max(np.hypot(cx[lo4:hi4] - cx0, cy[lo4:hi4] - cy0)))
        dt_near = np.diff(t[max(0, k - 45) : min(t.size, k + 45)]) * 86400.0
        max_gap_s = float(np.max(dt_near)) if dt_near.size else 20.0
        ext_post = zp[min(t.size, k + 3) : min(t.size, k + 45)]
        tail_gt2 = float(np.sum(np.maximum(ext_post - 2.0, 0.0))) if ext_post.size else 0.0

        other = np.ones(zp.size, dtype=bool)
        other[max(0, k - 90) : min(zp.size, k + 90)] = False
        n_rep = int(np.sum((zp[other] >= 8.0) if ch != "F3_ASYMMETRIC_OCCULTER" else (zp[other] <= -6.0)))

        nz_q = raw["nz_q"]
        has_q64_1024 = any((qf & (64 | 1024)) != 0 for _, qf in nz_q)
        sec2_checked = bool(raw["sec2_checked"])
        sec2_rep = bool(raw["sec2_rep"])
        sec2_info = str(raw["sec2_info"])

        veto_reason = "UNRESOLVED_ETI_CANDIDATE"
        eti_status = "UNRESOLVED_ETI_CANDIDATE"
        detail = ""

        if max_gap_s >= 3600.0 and ch == "F3_ASYMMETRIC_OCCULTER":
            veto_reason = "ORBIT_DOWNLINK_GAP_THERMAL_RAMP"
            eti_status = "FALSE_POSITIVE_SPACECRAFT_THERMAL"
            detail = f"gap={max_gap_s:.0f}s, {sec2_info}"
        elif zb_ext_max >= 6.0 or zb_core_sum >= 6.0:
            veto_reason = "SCATTERED_LIGHT_OR_FULL_APERTURE_GLINT"
            eti_status = "FALSE_POSITIVE_BACKGROUND_GLINT"
            detail = f"bkg_ext_max={zb_ext_max:.1f}, bkg_core_sum={zb_core_sum:.1f}, Q={nz_q}, {sec2_info}"
        elif "EB*" in sb_type:
            veto_reason = "KNOWN_ECLIPSING_BINARY"
            eti_status = "FALSE_POSITIVE_ASTROPHYSICAL_BINARY"
            detail = f"simbad={sb_id}({sb_type}), {sec2_info}"
        elif (teff <= 3500.0 and (tail_gt2 >= 1.5 or n_rep >= 1)) or ("X" in sb_type) or ("Em*" in sb_type) or ("dS*" in sb_type and tail_gt2 >= 1.0):
            veto_reason = "SUBMINUTE_STELLAR_FLARE_TAIL_OR_ACTIVE_HOST"
            eti_status = "FALSE_POSITIVE_STELLAR_FLARE"
            detail = f"Teff={teff:.0f}, tail_gt2={tail_gt2:.1f}, n_rep={n_rep}, simbad={sb_id}({sb_type})"
        elif has_q64_1024:
            veto_reason = "TESS_ARGABRIGHTENING_OR_IMPULSIVE_OUTLIER_BIT64_1024"
            eti_status = "FALSE_POSITIVE_INSTRUMENTAL_QUALITY"
            detail = f"Q_nz={nz_q}, d_mom_max={dr_px_pk:.4f}px, {sec2_info}"
        elif dr_px_pk >= 0.025:
            veto_reason = "OFFCENTER_APERTURE_GLINT_OR_MOVING_SOURCE_CENTROID"
            eti_status = "FALSE_POSITIVE_MOVING_OBJECT_OR_GLINT"
            detail = f"d_mom_max={dr_px_pk:.4f}px, n_rep={n_rep}, {sec2_info}"
        elif not sec2_rep and n_rep == 0:
            veto_reason = "ISOLATED_NONREPEATING_2FRAME_COSMIC_OR_SOLAR_SYSTEM_CROSSING"
            eti_status = "FALSE_POSITIVE_COSMIC_OR_MOVING_SOURCE"
            detail = f"1_event_only(n_rep=0), simbad={sb_id}({sb_type}), {sec2_info}"
        else:
            detail = f"sec2={sec2_info}, n_rep={n_rep}, Q={nz_q}"

        counts_by_veto[veto_reason] = counts_by_veto.get(veto_reason, 0) + 1
        vetted.append({
            **tr,
            "simbad_id": sb_id, "simbad_otype": sb_type, "simbad_sptype": sb_sp,
            "bkg_ext_max": round(zb_ext_max, 2), "bkg_core_sum": round(zb_core_sum, 2),
            "d_mom_px": round(dr_px_pk, 4), "tail_gt2_15m": round(tail_gt2, 2),
            "n_repeat_sector": n_rep, "sec2_checked": sec2_checked, "sec2_info": sec2_info,
            "veto_reason": veto_reason, "eti_status": eti_status, "forensic_detail": detail,
        })
        print(f"[N15 Stage 3] TIC={tic:9s} {ch[:2]} -> {veto_reason} ({detail})")

    with (RES / "N15_CANDIDATES_VETTED.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(vetted[0].keys())); w.writeheader(); w.writerows(vetted)

    verified_eti = sum(1 for v in vetted if v["eti_status"] == "UNRESOLVED_ETI_CANDIDATE")
    summary = {
        "campaign": "SPOR_N15_1500STAR_TESS_20SEC_SUBMINUTE_LASER_AND_PULSE_TRAIN",
        "generated_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "elapsed_s": round(time.time() - t0, 2),
        "stage2_triggers_vetted": len(vetted),
        "independent_sec2_fastlc_checks": sum(1 for v in vetted if v["sec2_checked"]),
        "veto_breakdown": counts_by_veto,
        "verified_eti_candidates": verified_eti,
        "external_contacts": 0,
    }
    (RES / "N15_STAGE3_VETTING.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(f"[N15 Stage 3 Complete] Vetted {len(vetted)} triggers -> {verified_eti} verified ETI in {summary['elapsed_s']}s")
    print(json.dumps(counts_by_veto, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
