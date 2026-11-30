#!/usr/bin/env python3
"""Stage 0 for Spor N24-PREP:
Build the verified Master Breakthrough Listen x Gaia DR3 Catalog, resolve pre-DR4
NASA exoplanet hosts & DR3 Non-Single-Star (NSS) baselines, flag prior N10-N23
radio coverage, and compute exact 6D Earth Transit Zone (ETZ) geometry over
t in [-5000, +5000] yr.
"""
from __future__ import annotations

import csv
import io
import json
import math
import re
import socket
import statistics
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

_orig_getaddrinfo = socket.getaddrinfo


def _ipv4_only(*a, **k):
    res = _orig_getaddrinfo(*a, **k)
    return [r for r in res if r[0] == socket.AF_INET] or res


socket.getaddrinfo = _ipv4_only

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
WS24 = ROOT / "analysis_workspace/work_n24_20261130_gaia_dr4_bl_radio_readiness"
INP24 = ROOT / "inputs_n24_20261130"

ARI_TAP = "https://gaia.ari.uni-heidelberg.de/tap/sync"
NASA_EXO_TAP = "https://exoplanetarchive.ipac.caltech.edu/TAP/sync"
BL_TARGETS_URL = "http://seti.berkeley.edu/opendata/api/list-targets"

OBLIQUITY_RAD = math.radians(23.4392911)
SIN_EPS = math.sin(OBLIQUITY_RAD)
COS_EPS = math.cos(OBLIQUITY_RAD)
# Exact AU/yr -> pc/yr is 1 / 206264.806247 = 4.848136811e-6;
# 1 km/s = 1.022712165e-6 pc/yr (IAU Julian year 365.25 d).
PM_MAS_TO_PC_PER_YR = 4.848136811e-6
KMS_TO_PC_PER_YR = 1.022712165e-6
ETZ_HALF_WIDTH_DEG = 0.267


def norm_name(s: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", str(s or "").upper())


def ang_sep_arcsec(ra1: float, dec1: float, ra2: float, dec2: float) -> float:
    r1, d1, r2, d2 = map(math.radians, (ra1, dec1, ra2, dec2))
    ca = math.sin(d1) * math.sin(d2) + math.cos(d1) * math.cos(d2) * math.cos(r1 - r2)
    return math.degrees(math.acos(max(-1.0, min(1.0, ca)))) * 3600.0


def fetch_url_text(url: str, data: bytes | None = None, timeout: int = 35) -> str:
    for att in range(1, 5):
        try:
            req = urllib.request.Request(
                url,
                data=data,
                headers={"User-Agent": "SETIsearch-N24-Stage0/1.0"},
            )
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read().decode("utf-8", "replace")
        except Exception:
            if att == 4:
                raise
            time.sleep(1.5 * att)
    raise RuntimeError("unreachable")


def query_ari_csv(adql: str, timeout: int = 40) -> list[dict[str, str]]:
    payload = urllib.parse.urlencode(
        {"REQUEST": "doQuery", "LANG": "ADQL", "FORMAT": "csv", "QUERY": adql}
    ).encode("utf-8")
    txt = fetch_url_text(ARI_TAP, data=payload, timeout=timeout)
    low = txt.lstrip()[:200].lower()
    if low.startswith(("<!doctype", "<html", "<?xml")):
        raise RuntimeError(f"Unexpected ARI response format: {low[:120]}")
    return list(csv.DictReader(io.StringIO(txt)))


def ffloat(val, default=None) -> float | None:
    if val is None or val == "" or str(val).lower() in ("null", "nan", "none"):
        return default
    try:
        x = float(val)
        return x if math.isfinite(x) else default
    except Exception:
        return default


def fint(val, default=0) -> int:
    if val is None or val == "" or str(val).lower() in ("null", "nan", "none"):
        return default
    s = str(val).strip()
    try:
        return int(s)
    except Exception:
        try:
            return int(float(s))
        except Exception:
            return default


def compute_etz_6d(
    ra_deg: float,
    dec_deg: float,
    plx_mas: float | None,
    pmra_masyr: float | None,
    pmdec_masyr: float | None,
    rv_kms: float | None,
) -> dict:
    """Compute exact 6D Earth Transit Zone (ETZ) geometry over t in [-5000, +5000] yr."""
    a = math.radians(ra_deg)
    d = math.radians(dec_deg)
    ca, sa = math.cos(a), math.sin(a)
    cd, sd = math.cos(d), math.sin(d)

    # Unit triad at ICRS (ra, dec)
    rx, ry, rz = cd * ca, cd * sa, sd
    ex_a, ey_a, ez_a = -sa, ca, 0.0
    ex_d, ey_d, ez_d = -sd * ca, -sd * sa, cd

    if plx_mas is None or plx_mas <= 0.1:
        # Fallback: compute instantaneous ecliptic latitude only (no 3D drift trajectory)
        zecl0 = -ry * SIN_EPS + rz * COS_EPS
        beta0 = math.degrees(math.asin(max(-1.0, min(1.0, zecl0))))
        return {
            "dist_pc": None,
            "etz_beta_now_deg": round(beta0, 5),
            "etz_min_abs_beta_deg": round(abs(beta0), 5),
            "etz_best_yr": 0.0,
            "etz_now": abs(beta0) <= ETZ_HALF_WIDTH_DEG,
            "etz_past_5kyr": abs(beta0) <= ETZ_HALF_WIDTH_DEG,
            "etz_future_5kyr": abs(beta0) <= ETZ_HALF_WIDTH_DEG,
            "etz_any_5kyr": abs(beta0) <= ETZ_HALF_WIDTH_DEG,
            "etz_corridor_1deg_now": abs(beta0) <= 1.0,
            "etz_rv_assumed_zero": True,
        }

    dist_pc = 1000.0 / plx_mas
    r0x, r0y, r0z = dist_pc * rx, dist_pc * ry, dist_pc * rz

    pmra = pmra_masyr if pmra_masyr is not None else 0.0
    pmdec = pmdec_masyr if pmdec_masyr is not None else 0.0
    rv_assumed_zero = rv_kms is None
    rv = rv_kms if rv_kms is not None else 0.0

    va = (pmra / plx_mas) * PM_MAS_TO_PC_PER_YR
    vd = (pmdec / plx_mas) * PM_MAS_TO_PC_PER_YR
    vr = rv * KMS_TO_PC_PER_YR

    vx = vr * rx + va * ex_a + vd * ex_d
    vy = vr * ry + va * ey_a + vd * ey_d
    vz = vr * rz + va * ez_a + vd * ez_d

    def beta_at(t: float) -> float:
        x = r0x + vx * t
        y = r0y + vy * t
        z = r0z + vz * t
        norm = math.sqrt(x * x + y * y + z * z)
        if norm <= 1e-9:
            return 90.0
        zecl = -y * SIN_EPS + z * COS_EPS
        return math.degrees(math.asin(max(-1.0, min(1.0, zecl / norm))))

    beta_now = beta_at(0.0)
    min_past = abs(beta_now)
    min_fut = abs(beta_now)
    best_abs = abs(beta_now)
    best_t = 0.0

    # Coarse scan [-5000, +5000] step 25 yr, plus t=0 already included
    for t in range(-5000, 5025, 25):
        b = abs(beta_at(float(t)))
        if t <= 0 and b < min_past:
            min_past = b
        if t > 0 and b < min_fut:
            min_fut = b
        if b < best_abs:
            best_abs = b
            best_t = float(t)

    # Local 0.5-yr refinement around best_t within [-5000, 5000]
    t_lo = max(-5000.0, best_t - 30.0)
    t_hi = min(5000.0, best_t + 30.0)
    t_cur = t_lo
    while t_cur <= t_hi + 1e-6:
        b = abs(beta_at(t_cur))
        if t_cur <= 0.0 and b < min_past:
            min_past = b
        if t_cur > 0.0 and b < min_fut:
            min_fut = b
        if b < best_abs:
            best_abs = b
            best_t = t_cur
        t_cur += 0.5

    return {
        "dist_pc": round(dist_pc, 4),
        "etz_beta_now_deg": round(beta_now, 5),
        "etz_min_abs_beta_deg": round(best_abs, 5),
        "etz_best_yr": round(best_t, 1),
        "etz_now": abs(beta_now) <= ETZ_HALF_WIDTH_DEG,
        "etz_past_5kyr": min_past <= ETZ_HALF_WIDTH_DEG,
        "etz_future_5kyr": min_fut <= ETZ_HALF_WIDTH_DEG,
        "etz_any_5kyr": min(min_past, min_fut) <= ETZ_HALF_WIDTH_DEG,
        "etz_corridor_1deg_now": abs(beta_now) <= 1.0,
        "etz_rv_assumed_zero": rv_assumed_zero,
    }


def load_prior_radio_targets() -> tuple[set[str], set[str], list[tuple[str, float, float, str]]]:
    """Load all stars already covered in N10, N11A+N13+N22 (100 stars), and N23 (50 stars)."""
    n22_names: set[str] = set()
    n23_names: set[str] = set()
    prior_coords: list[tuple[str, float, float, str]] = []

    p22 = ROOT / "analysis_workspace/work_n22_20261129_100star_waterhole_info_radio/results/N22_UNIFIED_100STAR_CATALOG.csv"
    with p22.open(encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            s = norm_name(r["star"])
            cn = norm_name(r.get("common_name", ""))
            n22_names.add(s)
            if cn:
                n22_names.add(cn)
            prior_coords.append((r["star"], float(r["ra_deg"]), float(r["dec_deg"]), "N22"))

    p23 = ROOT / "analysis_workspace/work_n23_20261130_subms_wideband_info_pulse_seti/results/N23_50STAR_SUBMS_CATALOG.csv"
    with p23.open(encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            s = norm_name(r["star"])
            cn = norm_name(r.get("common_name", ""))
            n23_names.add(s)
            if cn:
                n23_names.add(cn)
            prior_coords.append((r["star"], float(r["ra_deg"]), float(r["dec_deg"]), "N23"))

    p10 = ROOT / "inputs_n10_20261127/n10_abacad_manifest.json"
    if p10.exists():
        m10 = json.loads(p10.read_text(encoding="utf-8"))
        for c in m10.get("cadences", []):
            tgt = c.get("target") or c.get("star") or ""
            if tgt:
                n22_names.add(norm_name(tgt))
            if c.get("ra_deg") is not None and c.get("dec_deg") is not None:
                prior_coords.append((tgt, float(c["ra_deg"]), float(c["dec_deg"]), "N10"))

    return n22_names, n23_names, prior_coords


def main() -> int:
    t0 = time.time()
    for d in (WS24 / "results", INP24):
        d.mkdir(parents=True, exist_ok=True)

    print("[N24 Stage 0] Fetching Breakthrough Listen target list...", flush=True)
    raw_targets = json.loads(fetch_url_text(BL_TARGETS_URL, timeout=30))

    hip_records: dict[int, dict] = {}
    gj_targets: dict[str, list[str]] = {}
    tic_targets: set[str] = set()
    kepler_targets: set[str] = set()
    special_stellar: set[str] = set()

    for raw in raw_targets:
        s = str(raw or "").strip()
        if not s:
            continue
        u = s.upper()
        if u.endswith(("_R", "_OFF")) or u.startswith(("DIAG", "CAL", "G0.", "G1", "G2", "G3", "G4", "G5", "G6", "G7", "G8", "G9", "G-")):
            continue
        m_hip = re.match(r"^HIP0*(\d+)(_S)?$", u)
        if m_hip:
            hid = int(m_hip.group(1))
            rec = hip_records.setdefault(
                hid,
                {"hip_id": hid, "hip_name": f"HIP{hid}", "bl_query_target": f"HIP{hid}", "has_gbt_name": False, "has_parkes_s_name": False},
            )
            if m_hip.group(2):
                rec["has_parkes_s_name"] = True
                if not rec["has_gbt_name"]:
                    rec["bl_query_target"] = s
            else:
                rec["has_gbt_name"] = True
                rec["bl_query_target"] = f"HIP{hid}"
            continue
        m_gj = re.match(r"^((?:GJ|GL)[0-9.]+[A-Z]*)(_S)?$", u)
        if m_gj:
            base = m_gj.group(1)
            gj_targets.setdefault(base, []).append(s)
            continue
        if re.match(r"^TIC\d+$", u):
            tic_targets.add(u)
            continue
        if u.startswith("KEPLER"):
            kepler_targets.add(s)
            continue
        if u.startswith(("PROXCEN_S", "ALPHACEN_S", "LHS")):
            special_stellar.add(s)

    inv_obj = {
        "fetched_utc": datetime.now(timezone.utc).isoformat(),
        "raw_target_strings": len(raw_targets),
        "unique_hip_targets": len(hip_records),
        "parkes_hip_s_targets": sum(1 for r in hip_records.values() if r["has_parkes_s_name"]),
        "gbt_hip_targets": sum(1 for r in hip_records.values() if r["has_gbt_name"]),
        "unique_gj_gl_targets": len(gj_targets),
        "tic_targets": len(tic_targets),
        "kepler_targets": len(kepler_targets),
        "special_stellar_samples": sorted(special_stellar),
    }
    (INP24 / "bl_target_inventory_20261130.json").write_text(json.dumps(inv_obj, indent=2) + "\n", encoding="utf-8")
    print(f"[N24 Stage 0] Inventory: {len(raw_targets)} raw -> {len(hip_records)} unique HIP ({inv_obj['parkes_hip_s_targets']} Parkes *_S), {len(gj_targets)} GJ, {len(tic_targets)} TIC.", flush=True)

    # Query ARI TAP for all unique HIP IDs -> gaiadr3.hipparcos2_best_neighbour + gaiadr3.gaia_source
    all_hips = sorted(hip_records.keys())
    gaia_by_hip: dict[int, dict] = {}
    batch_sz = 800
    for i in range(0, len(all_hips), batch_sz):
        chunk = all_hips[i : i + batch_sz]
        in_list = ",".join(str(x) for x in chunk)
        adql = (
            "SELECT h.original_ext_source_id AS hip_id, h.source_id, "
            "g.ra, g.dec, g.ecl_lon, g.ecl_lat, g.parallax, g.parallax_error, "
            "g.pmra, g.pmdec, g.radial_velocity, g.phot_g_mean_mag, g.bp_rp, "
            "g.ruwe, g.non_single_star, g.ipd_gof_harmonic_amplitude, g.astrometric_excess_noise_sig "
            "FROM gaiadr3.hipparcos2_best_neighbour AS h "
            "JOIN gaiadr3.gaia_source AS g ON h.source_id = g.source_id "
            f"WHERE h.original_ext_source_id IN ({in_list})"
        )
        rows = query_ari_csv(adql, timeout=45)
        for row in rows:
            hid = fint(row["hip_id"])
            gmag = ffloat(row.get("phot_g_mean_mag"), 99.0)
            prev = gaia_by_hip.get(hid)
            if prev is None or (gmag is not None and gmag < ffloat(prev.get("phot_g_mean_mag"), 99.0)):
                gaia_by_hip[hid] = row
        print(f"  [ARI HIP->Gaia batch {i // batch_sz + 1}/{(len(all_hips) + batch_sz - 1) // batch_sz}] cumulative={len(gaia_by_hip)}", flush=True)

    # Fetch NASA Exoplanet Archive pscomppars (pre-DR4 exoplanet baseline)
    print("[N24 Stage 0] Querying NASA Exoplanet Archive pscomppars...", flush=True)
    exo_url = NASA_EXO_TAP + "?" + urllib.parse.urlencode(
        {"query": "SELECT hostname, hip_name, gaia_dr3_id, sy_dist, ra, dec, sy_pnum, st_spectype, st_teff FROM pscomppars", "format": "json"}
    )
    exo_rows = json.loads(fetch_url_text(exo_url, timeout=45))
    exo_by_hip: dict[int, dict] = {}
    exo_by_dr3: dict[int, dict] = {}
    exo_by_norm: dict[str, dict] = {}

    for r in exo_rows:
        info = {
            "hostname": str(r.get("hostname") or "").strip(),
            "sy_dist": ffloat(r.get("sy_dist")),
            "sy_pnum": fint(r.get("sy_pnum"), 1),
            "st_spectype": str(r.get("st_spectype") or "").strip(),
            "st_teff": ffloat(r.get("st_teff")),
            "ra": ffloat(r.get("ra")),
            "dec": ffloat(r.get("dec")),
            "dr3_id": None,
        }
        gid_s = str(r.get("gaia_dr3_id") or "").strip()
        m_g = re.match(r"^(?:Gaia\s+DR3\s+)?(\d+)$", gid_s, re.I)
        if m_g:
            did = int(m_g.group(1))
            info["dr3_id"] = did
            exo_by_dr3[did] = info
        hn = str(r.get("hip_name") or "").strip().upper()
        m_h = re.match(r"^HIP\s*0*(\d+)", hn)
        if m_h:
            exo_by_hip[int(m_h.group(1))] = info
        if info["hostname"]:
            exo_by_norm[norm_name(info["hostname"])] = info

    # Recover bright/missing BL stars present in NASA Exoplanet Archive (e.g. PROXCEN, GJ699, HIP171) via their dr3_id
    known_dr3_ids = {fint(r["source_id"]) for r in gaia_by_hip.values()}
    extra_dr3_records: list[tuple[str, str, int, bool, bool, dict | None]] = []
    # 1) Unmatched HIPs present in exo_by_hip with dr3_id
    for hid, rec in hip_records.items():
        if hid not in gaia_by_hip and hid in exo_by_hip and exo_by_hip[hid]["dr3_id"]:
            did = exo_by_hip[hid]["dr3_id"]
            if did not in known_dr3_ids:
                known_dr3_ids.add(did)
                extra_dr3_records.append((rec["hip_name"], rec["bl_query_target"], did, rec["has_gbt_name"], rec["has_parkes_s_name"], exo_by_hip[hid]))
    # 2) GJ/GL/PROXCEN stars matching exo_by_norm
    norm_lookup_exo = {norm_name(k): v for k, v in exo_by_norm.items()}
    # Map PROXCEN -> Proxima Cen alias
    gj_aliases = list(gj_targets.items()) + [("PROXIMACEN", ["PROXCEN_S"])]
    for base, raw_list in gj_aliases:
        nb = norm_name(base)
        info = norm_lookup_exo.get(nb)
        if info is None and base == "GJ699":
            info = norm_lookup_exo.get("BARNARDSSTAR")
        if info and info["dr3_id"] and info["dr3_id"] not in known_dr3_ids:
            known_dr3_ids.add(info["dr3_id"])
            has_s = any(x.upper().endswith("_S") for x in raw_list)
            has_g = any(not x.upper().endswith("_S") for x in raw_list)
            q_tgt = next((x for x in raw_list if not x.upper().endswith("_S")), raw_list[0])
            extra_dr3_records.append((base if base != "PROXIMACEN" else "PROXCEN", q_tgt, info["dr3_id"], has_g, has_s, info))

    extra_gaia_by_sid: dict[int, dict] = {}
    if extra_dr3_records:
        eids = [str(x[2]) for x in extra_dr3_records]
        for i in range(0, len(eids), 500):
            adql = (
                "SELECT source_id, ra, dec, ecl_lon, ecl_lat, parallax, parallax_error, "
                "pmra, pmdec, radial_velocity, phot_g_mean_mag, bp_rp, "
                "ruwe, non_single_star, ipd_gof_harmonic_amplitude, astrometric_excess_noise_sig "
                f"FROM gaiadr3.gaia_source WHERE source_id IN ({','.join(eids[i:i+500])})"
            )
            for row in query_ari_csv(adql, timeout=30):
                extra_gaia_by_sid[fint(row["source_id"])] = row
    print(f"[N24 Stage 0] Recovered {len(extra_gaia_by_sid)} bright/GJ/Exoplanet BL targets directly by dr3_source_id.", flush=True)

    # Combine all Gaia-matched BL records
    master_raw: list[dict] = []
    for hid, gaia_row in gaia_by_hip.items():
        hrec = hip_records[hid]
        master_raw.append({
            "star": hrec["hip_name"],
            "bl_query_target": hrec["bl_query_target"],
            "hip_id": hid,
            "has_gbt_name": hrec["has_gbt_name"],
            "has_parkes_s_name": hrec["has_parkes_s_name"],
            "gaia": gaia_row,
            "exo_hint": exo_by_hip.get(hid) or exo_by_dr3.get(fint(gaia_row["source_id"])),
        })
    for star_nm, qtgt, did, hg, hs, einfo in extra_dr3_records:
        if did in extra_gaia_by_sid:
            m_hid = re.match(r"^HIP(\d+)$", star_nm)
            master_raw.append({
                "star": star_nm,
                "bl_query_target": qtgt,
                "hip_id": int(m_hid.group(1)) if m_hid else 0,
                "has_gbt_name": hg,
                "has_parkes_s_name": hs,
                "gaia": extra_gaia_by_sid[did],
                "exo_hint": einfo,
            })

    # Query DR3 NSS baseline (nss_two_body_orbit & nss_acceleration_astro) in batches of 1000
    all_sids = sorted({fint(m["gaia"]["source_id"]) for m in master_raw if fint(m["gaia"]["source_id"]) > 0})
    nss_orbit_by_sid: dict[int, dict] = {}
    nss_accel_by_sid: dict[int, dict] = {}
    print(f"[N24 Stage 0] Querying DR3 NSS tables for {len(all_sids)} Gaia sources...", flush=True)
    for i in range(0, len(all_sids), 1000):
        chunk = ",".join(str(s) for s in all_sids[i : i + 1000])
        for tbl, target_map, cols in [
            ("gaiadr3.nss_two_body_orbit", nss_orbit_by_sid, "source_id, nss_solution_type, period, eccentricity, goodness_of_fit, significance"),
            ("gaiadr3.nss_acceleration_astro", nss_accel_by_sid, "source_id, nss_solution_type, accel_ra, accel_dec, significance"),
        ]:
            adql = f"SELECT {cols} FROM {tbl} WHERE source_id IN ({chunk})"
            for row in query_ari_csv(adql, timeout=35):
                target_map[fint(row["source_id"])] = row

    print(f"[N24 Stage 0] DR3 NSS matches: nss_two_body_orbit={len(nss_orbit_by_sid)}, nss_acceleration_astro={len(nss_accel_by_sid)}", flush=True)

    # Prior local radio coverage
    n22_names, n23_names, prior_coords = load_prior_radio_targets()

    # Build full catalog + self-verify ecliptic latitude
    catalog_rows: list[dict] = []
    lookup_by_dr3: dict[str, dict] = {}
    lookup_by_hip: dict[str, dict] = {}
    ecl_diffs: list[float] = []

    for item in master_raw:
        g = item["gaia"]
        sid = fint(g["source_id"])
        ra = ffloat(g.get("ra"), 0.0)
        dec = ffloat(g.get("dec"), 0.0)
        ecl_lon = ffloat(g.get("ecl_lon"))
        ecl_lat = ffloat(g.get("ecl_lat"))
        plx = ffloat(g.get("parallax"))
        plx_err = ffloat(g.get("parallax_error"))
        pmra = ffloat(g.get("pmra"))
        pmdec = ffloat(g.get("pmdec"))
        rv = ffloat(g.get("radial_velocity"))
        gmag = ffloat(g.get("phot_g_mean_mag"))
        bprp = ffloat(g.get("bp_rp"))
        ruwe = ffloat(g.get("ruwe"))
        nss_flag = fint(g.get("non_single_star"), 0)

        etz = compute_etz_6d(ra, dec, plx, pmra, pmdec, rv)
        if ecl_lat is not None:
            ecl_diffs.append(abs(etz["etz_beta_now_deg"] - ecl_lat))

        exo = item["exo_hint"] or exo_by_dr3.get(sid)
        pre_dr4_exo = exo is not None
        pre_dr4_pnum = exo["sy_pnum"] if exo else 0
        common_name = exo["hostname"] if (exo and exo["hostname"]) else item["star"]
        sp_type = exo["st_spectype"] if (exo and exo["st_spectype"]) else ""

        star_norm = norm_name(item["star"])
        cn_norm = norm_name(common_name)
        cov_n22 = (star_norm in n22_names) or (cn_norm in n22_names)
        cov_n23 = (star_norm in n23_names) or (cn_norm in n23_names)
        for _, pra, pdec, camp in prior_coords:
            if abs(dec - pdec) <= 0.1 and ang_sep_arcsec(ra, dec, pra, pdec) < 300.0:
                if camp in ("N22", "N10"):
                    cov_n22 = True
                elif camp == "N23":
                    cov_n23 = True
        cov_any = cov_n22 or cov_n23

        nss_orb = nss_orbit_by_sid.get(sid)
        nss_acc = nss_accel_by_sid.get(sid)
        dr3_nss_any = (nss_flag > 0) or (nss_orb is not None) or (nss_acc is not None)
        nss_period_d = ffloat(nss_orb.get("period")) if nss_orb else None
        nss_sig = ffloat(nss_orb.get("significance")) if nss_orb else (ffloat(nss_acc.get("significance")) if nss_acc else None)

        d_pc = etz["dist_pc"]
        # Heuristic pre-DR4 discovery potential score (for Stage 1 pre-indexing only)
        score = 0.0
        if etz["etz_any_5kyr"]:
            score += 500.0
        if etz["etz_now"]:
            score += 300.0
        if pre_dr4_exo:
            score += 220.0
        if dr3_nss_any or (ruwe is not None and ruwe >= 1.4):
            score += 180.0
        if item["has_parkes_s_name"]:
            score += 120.0
        if d_pc is not None and d_pc > 0:
            score += min(250.0, 400.0 / max(1.0, d_pc))
        if cov_any:
            score -= 1000.0

        row_out = {
            "star": item["star"],
            "bl_query_target": item["bl_query_target"],
            "common_name": common_name,
            "hip_id": item["hip_id"],
            "dr3_source_id": sid,
            "has_gbt_name": item["has_gbt_name"],
            "has_parkes_s_name": item["has_parkes_s_name"],
            "ra_deg": round(ra, 6),
            "dec_deg": round(dec, 6),
            "gaia_ecl_lon_deg": round(ecl_lon, 5) if ecl_lon is not None else "",
            "gaia_ecl_lat_deg": round(ecl_lat, 5) if ecl_lat is not None else "",
            "parallax_mas": round(plx, 4) if plx is not None else "",
            "parallax_error_mas": round(plx_err, 4) if plx_err is not None else "",
            "dist_pc": d_pc if d_pc is not None else "",
            "pmra_masyr": round(pmra, 3) if pmra is not None else "",
            "pmdec_masyr": round(pmdec, 3) if pmdec is not None else "",
            "rv_kms": round(rv, 3) if rv is not None else "",
            "phot_g_mean_mag": round(gmag, 3) if gmag is not None else "",
            "bp_rp": round(bprp, 3) if bprp is not None else "",
            "ruwe": round(ruwe, 3) if ruwe is not None else "",
            "dr3_non_single_star": nss_flag,
            "dr3_nss_any": dr3_nss_any,
            "dr3_nss_period_d": round(nss_period_d, 3) if nss_period_d is not None else "",
            "dr3_nss_sig": round(nss_sig, 2) if nss_sig is not None else "",
            "pre_dr4_exoplanet_host": pre_dr4_exo,
            "pre_dr4_n_exoplanets": pre_dr4_pnum,
            "sp_type": sp_type,
            "etz_beta_now_deg": etz["etz_beta_now_deg"],
            "etz_min_abs_beta_deg": etz["etz_min_abs_beta_deg"],
            "etz_best_yr": etz["etz_best_yr"],
            "etz_now": etz["etz_now"],
            "etz_past_5kyr": etz["etz_past_5kyr"],
            "etz_future_5kyr": etz["etz_future_5kyr"],
            "etz_any_5kyr": etz["etz_any_5kyr"],
            "etz_corridor_1deg_now": etz["etz_corridor_1deg_now"],
            "etz_rv_assumed_zero": etz["etz_rv_assumed_zero"],
            "covered_n22_waterhole": cov_n22,
            "covered_n23_subms": cov_n23,
            "covered_any_prior_radio": cov_any,
            "pre_dr4_priority_score": round(score, 2),
        }
        catalog_rows.append(row_out)

        compact = {
            "star": item["star"],
            "bl_query_target": item["bl_query_target"],
            "common_name": common_name,
            "hip_id": item["hip_id"],
            "dr3_source_id": sid,
            "has_gbt_name": item["has_gbt_name"],
            "has_parkes_s_name": item["has_parkes_s_name"],
            "pre_dr4_exoplanet_host": pre_dr4_exo,
            "pre_dr4_n_exoplanets": pre_dr4_pnum,
            "dr3_nss_any": dr3_nss_any,
            "dr3_ruwe": round(ruwe, 3) if ruwe is not None else None,
            "covered_n22_waterhole": cov_n22,
            "covered_n23_subms": cov_n23,
            "covered_any_prior_radio": cov_any,
        }
        lookup_by_dr3[str(sid)] = compact
        if item["hip_id"] > 0:
            lookup_by_hip[str(item["hip_id"])] = compact

    med_ecl_err = statistics.median(ecl_diffs)
    assert med_ecl_err < 0.01, f"Ecliptic self-check failed: median_err={med_ecl_err}"
    print(f"[N24 Stage 0] Ecliptic self-check PASSED: median |beta_calc - gaia_ecl_lat| = {med_ecl_err:.6f} deg over {len(ecl_diffs)} stars", flush=True)

    catalog_rows.sort(key=lambda r: (-float(r["pre_dr4_priority_score"]), float(r["dist_pc"]) if r["dist_pc"] != "" else 99999.0))
    cat_path = WS24 / "results/N24_BL_MASTER_GAIA_CATALOG.csv"
    fieldnames = list(catalog_rows[0].keys())
    with cat_path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=fieldnames)
        w.writeheader()
        w.writerows(catalog_rows)

    lookup_obj = {
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "total_matched_stars": len(catalog_rows),
        "prior_radio_coords": [{"star": s, "ra_deg": r, "dec_deg": d, "campaign": c} for s, r, d, c in prior_coords],
        "by_dr3_source_id": lookup_by_dr3,
        "by_hip_id": lookup_by_hip,
    }
    (INP24 / "n24_bl_master_lookup.json").write_text(json.dumps(lookup_obj), encoding="utf-8")

    untouched = [r for r in catalog_rows if not r["covered_any_prior_radio"]]
    def dist_le(r, lim):
        return r["dist_pc"] != "" and float(r["dist_pc"]) <= lim

    summary = {
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "elapsed_s": round(time.time() - t0, 2),
        "raw_bl_target_strings": len(raw_targets),
        "unique_bl_hip_targets": len(hip_records),
        "bl_gaia_dr3_matched_total": len(catalog_rows),
        "ecliptic_self_check_median_err_deg": round(med_ecl_err, 6),
        "pre_dr4_exoplanet_hosts_matched": sum(1 for r in catalog_rows if r["pre_dr4_exoplanet_host"]),
        "dr3_nss_any_matched": sum(1 for r in catalog_rows if r["dr3_nss_any"]),
        "dr3_high_ruwe_ge_1p4_total": sum(1 for r in catalog_rows if r["ruwe"] != "" and float(r["ruwe"]) >= 1.4),
        "dr3_high_ruwe_ge_1p4_le_50pc_untouched": sum(1 for r in untouched if r["ruwe"] != "" and float(r["ruwe"]) >= 1.4 and dist_le(r, 50.0)),
        "etz_now_total": sum(1 for r in catalog_rows if r["etz_now"]),
        "etz_now_untouched": sum(1 for r in untouched if r["etz_now"]),
        "etz_past_5kyr_total": sum(1 for r in catalog_rows if r["etz_past_5kyr"]),
        "etz_future_5kyr_total": sum(1 for r in catalog_rows if r["etz_future_5kyr"]),
        "etz_any_5kyr_total": sum(1 for r in catalog_rows if r["etz_any_5kyr"]),
        "etz_any_5kyr_untouched": sum(1 for r in untouched if r["etz_any_5kyr"]),
        "etz_corridor_1deg_now_total": sum(1 for r in catalog_rows if r["etz_corridor_1deg_now"]),
        "parkes_s_matched_total": sum(1 for r in catalog_rows if r["has_parkes_s_name"]),
        "parkes_s_le_50pc_untouched": sum(1 for r in untouched if r["has_parkes_s_name"] and dist_le(r, 50.0)),
        "covered_n22_count": sum(1 for r in catalog_rows if r["covered_n22_waterhole"]),
        "covered_n23_count": sum(1 for r in catalog_rows if r["covered_n23_subms"]),
        "covered_any_prior_radio_count": sum(1 for r in catalog_rows if r["covered_any_prior_radio"]),
        "untouched_stars_total": len(untouched),
    }
    (WS24 / "results/N24_STAGE0_SUMMARY.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print("[N24 Stage 0] DONE:", json.dumps(summary, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
