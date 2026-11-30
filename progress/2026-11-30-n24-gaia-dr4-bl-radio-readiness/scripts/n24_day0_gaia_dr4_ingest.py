#!/usr/bin/env python3
"""Day-Zero Gaia DR4 Ingestion & Cross-Match Engine for Spor N24.

Supports three CLI modes:
  --mode probe-dr4   Probe all 4 Gaia TAP mirrors (ESA, ARI, AIP, VIZIER) for gaiadr4 readiness
  --mode dryrun-dr3  Full end-to-end verification against live gaiadr3 NSS/astrometry tables
  --mode live-dr4    Live Dec 2, 2026 Gaia DR4 ingestion (dr3_neighbourhood + exoplanets + NSS + ETZ)

Handles both CSV and VOTABLE XML responses, dynamically inspects TAP_SCHEMA.tables
and TAP_SCHEMA.columns to handle schema differences (e.g. DR3 accel_ra vs DR4 acceleration_ra),
and cleanly rejects HTML maintenance pages.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import math
import socket
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

_orig_getaddrinfo = socket.getaddrinfo


def _ipv4_only(*a, **k):
    res = _orig_getaddrinfo(*a, **k)
    return [r for r in res if r[0] == socket.AF_INET] or res


socket.getaddrinfo = _ipv4_only

ROOT = Path("/home/martin/SETI_Fortsaettelse_2026-11-14")
WS24 = ROOT / "analysis_workspace/work_n24_20261130_gaia_dr4_bl_radio_readiness"
LOOKUP_JSON = ROOT / "inputs_n24_20261130/n24_bl_master_lookup.json"

MIRRORS = [
    ("ESA", "https://gea.esac.esa.int/tap-server/tap/sync"),
    ("ARI", "https://gaia.ari.uni-heidelberg.de/tap/sync"),
    ("AIP", "https://gaia.aip.de/tap/sync"),
    ("VIZIER", "https://tapvizier.cds.unistra.fr/TAPVizieR/tap/sync"),
]

# Official ESA Gaia DR4 tables from gaia-dr4-prerelease-draft-data-model_2026-06-26.pdf
TARGET_TABLE_NAMES = (
    "gaia_source",
    "dr3_neighbourhood",
    "hipparcos2_best_neighbour",
    "nss_masses",
    "nss_two_body_orbit",
    "nss_acceleration_astro",
    "nss_multiple_orbits",
    "rvs_two_body_orbit",
    "vari_planetary_transit",
    "vari_compact_companion",
)

OBLIQUITY_RAD = math.radians(23.4392911)
SIN_EPS = math.sin(OBLIQUITY_RAD)
COS_EPS = math.cos(OBLIQUITY_RAD)
PM_MAS_TO_PC_PER_YR = 4.848136811e-6
KMS_TO_PC_PER_YR = 1.022712165e-6
ETZ_HALF_WIDTH_DEG = 0.267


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


def parse_votable_xml(xml_text: str) -> list[dict[str, str]]:
    """Parse standard IVOA VOTABLE XML (<FIELD>/<TR>/<TD>) using pure stdlib."""
    root = ET.fromstring(xml_text)

    def local_tag(el) -> str:
        return el.tag.split("}", 1)[-1] if "}" in el.tag else el.tag

    # Check for QUERY_STATUS ERROR
    for info in root.iter():
        if local_tag(info) == "INFO" and info.attrib.get("name") == "QUERY_STATUS" and info.attrib.get("value") == "ERROR":
            raise RuntimeError(f"TAP ERROR: {info.text or info.attrib}")

    fields: list[str] = []
    rows: list[dict[str, str]] = []
    for table in root.iter():
        if local_tag(table) != "TABLE":
            continue
        fields = [f.attrib.get("name", f"col_{idx}") for idx, f in enumerate(table) if local_tag(f) == "FIELD"]
        for child in table.iter():
            if local_tag(child) == "TR":
                tds = [td.text if td.text is not None else "" for td in child if local_tag(td) == "TD"]
                if len(tds) == len(fields):
                    rows.append(dict(zip(fields, tds)))
        if fields:
            break
    return rows


class TAPMirrorClient:
    """Ordered 4-mirror Gaia TAP client with HTML-maintenance guard & CSV/VOTABLE support."""

    def __init__(self, mirrors=MIRRORS, timeout: int = 35) -> None:
        self.mirrors = list(mirrors)
        self.timeout = timeout

    def query_single_mirror(self, name: str, url: str, adql: str) -> list[dict[str, str]]:
        payload = urllib.parse.urlencode(
            {"REQUEST": "doQuery", "LANG": "ADQL", "FORMAT": "csv", "QUERY": adql}
        ).encode("utf-8")
        req = urllib.request.Request(url, data=payload, headers={"User-Agent": "SETIsearch-N24-DR4Ingest/1.0"})
        with urllib.request.urlopen(req, timeout=self.timeout) as resp:
            if resp.status != 200:
                raise IOError(f"HTTP {resp.status} from {name}")
            raw = resp.read().decode("utf-8", "replace")
        head = raw.lstrip()[:220].lower()
        if head.startswith(("<!doctype", "<html")):
            raise IOError(f"{name} returned HTML maintenance page")
        if "<votable" in head or head.startswith("<?xml"):
            return parse_votable_xml(raw)
        return list(csv.DictReader(io.StringIO(raw)))

    def query(self, adql: str, preferred_mirrors: list[str] | None = None) -> list[dict[str, str]]:
        ordered = self.mirrors
        if preferred_mirrors:
            pref = [m for m in self.mirrors if m[0] in preferred_mirrors]
            rest = [m for m in self.mirrors if m[0] not in preferred_mirrors]
            ordered = pref + rest
        errs: list[str] = []
        for name, url in ordered:
            for att in range(1, 3):
                try:
                    return self.query_single_mirror(name, url, adql)
                except Exception as exc:
                    errs.append(f"{name}#{att}:{type(exc).__name__}({str(exc)[:80]})")
                    time.sleep(0.8 * att)
        raise RuntimeError(f"All TAP mirrors failed: {errs}")

    def discover_schema(self, schema_name: str) -> tuple[list[str], str, dict[str, set[str]]]:
        """Return (tables_list, working_mirror_name, table_columns_map)."""
        adql_tbl = f"SELECT table_name FROM TAP_SCHEMA.tables WHERE schema_name = '{schema_name}'"
        for name, url in self.mirrors:
            try:
                rows = self.query_single_mirror(name, url, adql_tbl)
                tables = sorted({str(r.get("table_name", "")).split(".")[-1] for r in rows if r.get("table_name")})
                if tables:
                    cols_map: dict[str, set[str]] = {}
                    interest = [
                        t for t in tables
                        if t in TARGET_TABLE_NAMES or "exoplanet" in t.lower() or t.startswith("nss_")
                    ]
                    if interest:
                        full_names = ",".join(f"'{schema_name}.{t}'" for t in interest[:30])
                        short_names = ",".join(f"'{t}'" for t in interest[:30])
                        adql_col = (
                            "SELECT table_name, column_name FROM TAP_SCHEMA.columns "
                            f"WHERE table_name IN ({full_names},{short_names})"
                        )
                        try:
                            crows = self.query_single_mirror(name, url, adql_col)
                            for cr in crows:
                                tn = str(cr.get("table_name", "")).split(".")[-1]
                                cn = str(cr.get("column_name", "")).strip()
                                if tn and cn:
                                    cols_map.setdefault(tn, set()).add(cn)
                        except Exception:
                            pass
                    return tables, name, cols_map
            except Exception:
                continue
        return [], "", {}


def compute_etz_6d(
    ra_deg: float,
    dec_deg: float,
    plx_mas: float | None,
    pmra_masyr: float | None,
    pmdec_masyr: float | None,
    rv_kms: float | None,
) -> dict:
    a, d = math.radians(ra_deg), math.radians(dec_deg)
    ca, sa, cd, sd = math.cos(a), math.sin(a), math.cos(d), math.sin(d)
    rx, ry, rz = cd * ca, cd * sa, sd
    ex_a, ey_a, ez_a = -sa, ca, 0.0
    ex_d, ey_d, ez_d = -sd * ca, -sd * sa, cd

    if plx_mas is None or plx_mas <= 0.1:
        beta0 = math.degrees(math.asin(max(-1.0, min(1.0, -ry * SIN_EPS + rz * COS_EPS))))
        return {
            "dist_pc": None,
            "etz_beta_now_deg": round(beta0, 5),
            "etz_min_abs_beta_deg": round(abs(beta0), 5),
            "etz_best_yr": 0.0,
            "etz_now": abs(beta0) <= ETZ_HALF_WIDTH_DEG,
            "etz_past_5kyr": abs(beta0) <= ETZ_HALF_WIDTH_DEG,
            "etz_future_5kyr": abs(beta0) <= ETZ_HALF_WIDTH_DEG,
            "etz_any_5kyr": abs(beta0) <= ETZ_HALF_WIDTH_DEG,
        }

    dist_pc = 1000.0 / plx_mas
    r0x, r0y, r0z = dist_pc * rx, dist_pc * ry, dist_pc * rz
    va = ((pmra_masyr or 0.0) / plx_mas) * PM_MAS_TO_PC_PER_YR
    vd = ((pmdec_masyr or 0.0) / plx_mas) * PM_MAS_TO_PC_PER_YR
    vr = (rv_kms or 0.0) * KMS_TO_PC_PER_YR
    vx = vr * rx + va * ex_a + vd * ex_d
    vy = vr * ry + va * ey_a + vd * ey_d
    vz = vr * rz + va * ez_a + vd * ez_d

    def beta_at(t: float) -> float:
        x, y, z = r0x + vx * t, r0y + vy * t, r0z + vz * t
        n = math.sqrt(x * x + y * y + z * z)
        return math.degrees(math.asin(max(-1.0, min(1.0, (-y * SIN_EPS + z * COS_EPS) / max(1e-9, n)))))

    beta_now = beta_at(0.0)
    min_past = abs(beta_now)
    min_fut = abs(beta_now)
    best_abs = abs(beta_now)
    best_t = 0.0
    for t in range(-5000, 5025, 25):
        b = abs(beta_at(float(t)))
        if t <= 0 and b < min_past:
            min_past = b
        if t > 0 and b < min_fut:
            min_fut = b
        if b < best_abs:
            best_abs = b
            best_t = float(t)
    t_cur = max(-5000.0, best_t - 30.0)
    t_hi = min(5000.0, best_t + 30.0)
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
    }


def run_probe_dr4(client: TAPMirrorClient) -> int:
    probe_results: list[dict] = []
    any_dr4 = False
    detected_dr4_tables: list[str] = []

    for name, url in client.mirrors:
        entry = {"mirror": name, "url": url, "has_gaiadr4": False, "has_gaiadr3": False, "dr4_tables": [], "error": None}
        for schema, flag_key in (("gaiadr4", "has_gaiadr4"), ("gaiadr3", "has_gaiadr3")):
            try:
                rows = client.query_single_mirror(name, url, f"SELECT table_name FROM TAP_SCHEMA.tables WHERE schema_name = '{schema}'")
                tbls = sorted({str(r.get("table_name", "")).split(".")[-1] for r in rows if r.get("table_name")})
                if tbls:
                    entry[flag_key] = True
                    if schema == "gaiadr4":
                        entry["dr4_tables"] = tbls
                        any_dr4 = True
                        if len(tbls) > len(detected_dr4_tables):
                            detected_dr4_tables = tbls
            except Exception as exc:
                if schema == "gaiadr4":
                    entry["error"] = f"{type(exc).__name__}: {str(exc)[:140]}"
        probe_results.append(entry)
        print(f"  [Probe {name}] gaiadr4={entry['has_gaiadr4']} gaiadr3={entry['has_gaiadr3']} err={entry['error']}", flush=True)

    out = {
        "probed_utc": datetime.now(timezone.utc).isoformat(),
        "dr4_live": any_dr4,
        "target_dr4_tables_expected": list(TARGET_TABLE_NAMES),
        "detected_dr4_tables": detected_dr4_tables,
        "mirrors": probe_results,
    }
    p = WS24 / "results/N24_DR4_ENDPOINT_PROBE.json"
    p.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(f"[N24 probe-dr4] Saved {p} (dr4_live={any_dr4})", flush=True)
    return 0


def run_ingest(client: TAPMirrorClient, schema: str, mode_label: str) -> int:
    t0 = time.time()
    tables, mirror_used, cols_map = client.discover_schema(schema)
    if not tables:
        print(f"[N24 {mode_label}] ERROR: schema '{schema}' not live on any mirror yet! Run --mode probe-dr4 to verify.", flush=True)
        return 2
    print(f"[N24 {mode_label}] Using mirror={mirror_used} schema={schema} ({len(tables)} tables discovered)", flush=True)

    lookup = json.loads(LOOKUP_JSON.read_text(encoding="utf-8"))
    by_dr3: dict[str, dict] = lookup["by_dr3_source_id"]
    dr3_ids = sorted(int(k) for k in by_dr3.keys())

    # Map DR3 source_id -> target release source_id
    id_map: dict[int, int] = {}
    if schema == "gaiadr3":
        id_map = {sid: sid for sid in dr3_ids}
    elif "dr3_neighbourhood" in tables:
        print(f"[N24 {mode_label}] Mapping {len(dr3_ids)} DR3 source_ids to {schema} via dr3_neighbourhood...", flush=True)
        for i in range(0, len(dr3_ids), 800):
            chunk = ",".join(str(x) for x in dr3_ids[i : i + 800])
            adql = (
                "SELECT dr3_source_id, dr4_source_id, angular_distance, magnitude_difference "
                f"FROM {schema}.dr3_neighbourhood WHERE dr3_source_id IN ({chunk})"
            )
            best_for_dr3: dict[int, tuple[float, int]] = {}
            for r in client.query(adql, preferred_mirrors=[mirror_used]):
                d3 = fint(r.get("dr3_source_id"))
                d4 = fint(r.get("dr4_source_id") or r.get("source_id"))
                dist_a = ffloat(r.get("angular_distance"), 999.0) or 999.0
                if d3 and d4 and (d3 not in best_for_dr3 or dist_a < best_for_dr3[d3][0]):
                    best_for_dr3[d3] = (dist_a, d4)
            for d3, (_, d4) in best_for_dr3.items():
                id_map[d3] = d4
    else:
        id_map = {sid: sid for sid in dr3_ids}

    target_sids = sorted(set(id_map.values()))
    rev_dr3_by_target: dict[int, list[int]] = {}
    for d3, dt in id_map.items():
        rev_dr3_by_target.setdefault(dt, []).append(d3)

    # Fetch 6D astrometry from <schema>.gaia_source
    gs_cols = cols_map.get("gaia_source", set())
    want_gs = ["source_id", "ra", "dec", "parallax", "parallax_error", "pmra", "pmdec", "radial_velocity", "phot_g_mean_mag", "bp_rp", "ruwe", "non_single_star"]
    sel_gs = [c for c in want_gs if (not gs_cols or c in gs_cols)]
    gaia_by_sid: dict[int, dict] = {}
    for i in range(0, len(target_sids), 800):
        chunk = ",".join(str(s) for s in target_sids[i : i + 800])
        adql = f"SELECT {', '.join(sel_gs)} FROM {schema}.gaia_source WHERE source_id IN ({chunk})"
        for r in client.query(adql, preferred_mirrors=[mirror_used]):
            gaia_by_sid[fint(r["source_id"])] = r
    print(f"[N24 {mode_label}] Retrieved astrometry for {len(gaia_by_sid)}/{len(target_sids)} target sources.", flush=True)

    # Helper for batched NSS / Exoplanet / Transit table queries
    def fetch_table_by_sid(tbl: str, candidates: list[str]) -> dict[int, dict]:
        if tbl not in tables:
            return {}
        tcols = cols_map.get(tbl, set())
        sel = ["source_id"] + [c for c in candidates if (not tcols or c in tcols) and c != "source_id"]
        if len(sel) == 1 and not tcols:
            return {}
        out: dict[int, dict] = {}
        for i in range(0, len(target_sids), 900):
            chunk = ",".join(str(s) for s in target_sids[i : i + 900])
            adql = f"SELECT {', '.join(sel)} FROM {schema}.{tbl} WHERE source_id IN ({chunk})"
            try:
                for r in client.query(adql, preferred_mirrors=[mirror_used]):
                    sid = fint(r.get("source_id"))
                    if sid:
                        out[sid] = r
            except Exception as exc:
                print(f"  [WARN] {schema}.{tbl} query fallback: {exc}", flush=True)
                break
        return out

    masses_map = fetch_table_by_sid("nss_masses", ["m1", "m2", "fluxratio", "combination_method", "flag", "exoplanet_candidate_hrd_proba", "lowmass_candidate_hrd_proba"])
    orb_map = fetch_table_by_sid("nss_two_body_orbit", ["solution_type", "nss_solution_type", "period", "eccentricity", "inclination", "semi_major_axis", "significance", "goodness_of_fit", "gof"])
    acc_map = fetch_table_by_sid("nss_acceleration_astro", ["solution_type", "nss_solution_type", "significance", "accel_ra", "accel_dec", "acceleration_ra", "acceleration_dec"])
    mult_map = fetch_table_by_sid("nss_multiple_orbits", ["solution_type", "nss_solution_type", "period", "significance"])
    rv2_map = fetch_table_by_sid("rvs_two_body_orbit", ["period", "semi_amplitude_primary", "eccentricity", "inclination"])
    tr_map = fetch_table_by_sid("vari_planetary_transit", ["transit_period", "transit_depth", "transit_duration", "num_in_transit"])
    cc_map = fetch_table_by_sid("vari_compact_companion", ["period", "mod_min_mass_ratio"])

    # Any additional *exoplanet* tables dynamically released in DR4
    extra_exo_map: dict[int, dict] = {}
    for tbl in tables:
        if "exoplanet" in tbl.lower() and tbl not in ("nss_masses",):
            res_ex = fetch_table_by_sid(tbl, ["source_id"])
            extra_exo_map.update(res_ex)

    ranked_rows: list[dict] = []
    tier_counts: dict[str, int] = {}

    for target_sid in sorted(gaia_by_sid.keys()):
        g = gaia_by_sid[target_sid]
        d3_list = rev_dr3_by_target.get(target_sid, [])
        base = by_dr3[str(d3_list[0])] if d3_list else {"star": f"GAIA_{target_sid}", "common_name": "", "bl_query_target": f"GAIA_{target_sid}", "hip_id": 0, "has_gbt_name": False, "has_parkes_s_name": False, "pre_dr4_exoplanet_host": False, "pre_dr4_n_exoplanets": 0, "dr3_nss_any": False, "covered_any_prior_radio": False}

        ra = ffloat(g.get("ra"), 0.0) or 0.0
        dec = ffloat(g.get("dec"), 0.0) or 0.0
        plx = ffloat(g.get("parallax"))
        pmra = ffloat(g.get("pmra"))
        pmdec = ffloat(g.get("pmdec"))
        rv = ffloat(g.get("radial_velocity"))
        ruwe = ffloat(g.get("ruwe"))
        nss_flag = fint(g.get("non_single_star"), 0)

        etz = compute_etz_6d(ra, dec, plx, pmra, pmdec, rv)
        dist_pc = etz["dist_pc"]

        rm = masses_map.get(target_sid, {})
        ro = orb_map.get(target_sid, {})
        ra_acc = acc_map.get(target_sid, {})
        rmult = mult_map.get(target_sid, {})
        rrv2 = rv2_map.get(target_sid, {})
        rtr = tr_map.get(target_sid, {})
        rcc = cc_map.get(target_sid, {})

        exo_proba = ffloat(rm.get("exoplanet_candidate_hrd_proba"))
        m2_msun = ffloat(rm.get("m2"))
        has_transit = target_sid in tr_map
        has_extra_exo = target_sid in extra_exo_map
        has_exo_cand = (
            (exo_proba is not None and exo_proba >= 0.5)
            or (m2_msun is not None and 0.0 < m2_msun <= 0.015)
            or has_transit
            or has_extra_exo
        )
        has_nss_any = (target_sid in orb_map) or (target_sid in acc_map) or (target_sid in mult_map) or (target_sid in rrv2) or (target_sid in cc_map) or (nss_flag > 0)
        new_vs_dr3_nss = has_nss_any and not bool(base.get("dr3_nss_any"))
        new_exo_vs_nasa = has_exo_cand and not bool(base.get("pre_dr4_exoplanet_host"))

        if has_exo_cand:
            tier = "TIER_1_NEW_GAIA_EXOPLANET_CANDIDATE"
            base_score = 4000.0 + (600.0 if new_exo_vs_nasa else 0.0)
        elif etz["etz_now"] or etz["etz_past_5kyr"]:
            tier = "TIER_2_ETZ_ACTIVE_OR_5KYR"
            base_score = 3000.0 + (250.0 if etz["etz_now"] else 0.0) + (200.0 if has_nss_any else 0.0)
        elif has_nss_any and (dist_pc is not None and dist_pc <= 50.0):
            tier = "TIER_3_NEW_NSS_ORBIT_OR_ACCEL"
            base_score = 2000.0 + (400.0 if new_vs_dr3_nss else 0.0)
        elif dist_pc is not None and dist_pc <= 25.0 and not base.get("covered_any_prior_radio"):
            tier = "TIER_4_NEARBY_LOW_NOISE_EXO_OR_SOLAR"
            base_score = 1000.0 + (150.0 if base.get("pre_dr4_exoplanet_host") else 0.0)
        else:
            tier = "TIER_5_BACKGROUND"
            base_score = 0.0

        prox_bonus = 350.0 / max(1.0, dist_pc) if (dist_pc is not None and dist_pc > 0) else 0.0
        parkes_bonus = 120.0 if base.get("has_parkes_s_name") else 0.0
        prior_penalty = -10000.0 if base.get("covered_any_prior_radio") else 0.0
        day0_score = round(base_score + prox_bonus + parkes_bonus + prior_penalty, 2)

        tier_counts[tier] = tier_counts.get(tier, 0) + 1
        ranked_rows.append({
            "priority_tier": tier,
            "day0_score": day0_score,
            "star": base["star"],
            "bl_query_target": base["bl_query_target"],
            "common_name": base["common_name"],
            "hip_id": base["hip_id"],
            "target_source_id": target_sid,
            "dr3_source_id": base.get("dr3_source_id", target_sid),
            "ra_deg": round(ra, 6),
            "dec_deg": round(dec, 6),
            "dist_pc": dist_pc if dist_pc is not None else "",
            "ruwe": round(ruwe, 3) if ruwe is not None else "",
            "has_gbt_name": base.get("has_gbt_name", False),
            "has_parkes_s_name": base.get("has_parkes_s_name", False),
            "pre_dr4_exoplanet_host": base.get("pre_dr4_exoplanet_host", False),
            "pre_dr4_n_exoplanets": base.get("pre_dr4_n_exoplanets", 0),
            "gaia_exoplanet_cand": has_exo_cand,
            "new_exo_vs_nasa": new_exo_vs_nasa,
            "exoplanet_hrd_proba": exo_proba if exo_proba is not None else "",
            "nss_m2_msun": round(m2_msun, 5) if m2_msun is not None else "",
            "has_vari_transit": has_transit,
            "transit_period_d": rtr.get("transit_period", ""),
            "nss_any": has_nss_any,
            "new_vs_dr3_nss": new_vs_dr3_nss,
            "nss_orbit_period_d": ro.get("period", rrv2.get("period", "")),
            "nss_solution_type": (ro.get("solution_type") or ro.get("nss_solution_type") or ra_acc.get("solution_type") or ra_acc.get("nss_solution_type") or rmult.get("solution_type") or rmult.get("nss_solution_type") or ""),
            "etz_now": etz["etz_now"],
            "etz_past_5kyr": etz["etz_past_5kyr"],
            "etz_any_5kyr": etz["etz_any_5kyr"],
            "etz_beta_now_deg": etz["etz_beta_now_deg"],
            "etz_min_abs_beta_deg": etz["etz_min_abs_beta_deg"],
            "covered_any_prior_radio": base.get("covered_any_prior_radio", False),
        })

    ranked_rows.sort(key=lambda r: (-float(r["day0_score"]), float(r["dist_pc"]) if r["dist_pc"] != "" else 99999.0))
    prefix = "N24_DRYRUN_DR3" if mode_label == "dryrun-dr3" else "N24_LIVE_DR4"
    csv_out = WS24 / f"results/{prefix}_RANKED_TARGETS.csv"
    with csv_out.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(ranked_rows[0].keys()))
        w.writeheader()
        w.writerows(ranked_rows)

    summary = {
        "completed_utc": datetime.now(timezone.utc).isoformat(),
        "elapsed_s": round(time.time() - t0, 2),
        "mode": mode_label,
        "schema_queried": schema,
        "mirror_used": mirror_used,
        "tables_available_count": len(tables),
        "targets_matched": len(ranked_rows),
        "untouched_targets_matched": sum(1 for r in ranked_rows if not r["covered_any_prior_radio"]),
        "tier_counts": tier_counts,
        "nss_masses_matches": len(masses_map),
        "nss_two_body_orbit_matches": len(orb_map),
        "nss_acceleration_matches": len(acc_map),
        "vari_planetary_transit_matches": len(tr_map),
        "gaia_exoplanet_candidates_total": sum(1 for r in ranked_rows if r["gaia_exoplanet_cand"]),
        "new_exo_vs_nasa_untouched": sum(1 for r in ranked_rows if r["new_exo_vs_nasa"] and not r["covered_any_prior_radio"]),
        "etz_active_or_5kyr_untouched": sum(1 for r in ranked_rows if (r["etz_now"] or r["etz_past_5kyr"]) and not r["covered_any_prior_radio"]),
        "output_csv": str(csv_out.relative_to(WS24)),
    }
    sum_out = WS24 / f"results/{prefix}_SUMMARY.json"
    sum_out.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(f"[N24 {mode_label}] DONE:", json.dumps(summary, indent=2), flush=True)
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Spor N24 Day-Zero Gaia DR4 Ingestion & Cross-Match Engine")
    ap.add_argument("--mode", choices=("probe-dr4", "dryrun-dr3", "live-dr4"), default="live-dr4")
    args = ap.parse_args()

    client = TAPMirrorClient()
    if args.mode == "probe-dr4":
        return run_probe_dr4(client)
    if args.mode == "dryrun-dr3":
        return run_ingest(client, "gaiadr3", "dryrun-dr3")
    return run_ingest(client, "gaiadr4", "live-dr4")


if __name__ == "__main__":
    raise SystemExit(main())
