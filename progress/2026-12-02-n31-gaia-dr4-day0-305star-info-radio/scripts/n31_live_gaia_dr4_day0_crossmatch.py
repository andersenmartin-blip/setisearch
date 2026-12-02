#!/usr/bin/env python3
"""
Spor N31: Live ESA Gaia DR4 Day-Zero (Dec 2, 2026) x Breakthrough Listen (5,256 stars)
Cross-Match & Prior N10-N30 Radio Coverage Synthesis Engine.

Queries live Gaia DR4 TAP mirrors (ESA, ARI, AIP) with polite rate limiting and exponential
backoff on HTTP 429/503, downloads full DR4 exoplanet/BH/transit tables once, maps all 5,256
DR3 stars via `gaiadr4.dr3_neighbourhood` (`source_id`, NOT `dr4_source_id`), pulls 6D
astrometry and NSS tables with JSON checkpointing, tracks exact N10-N30 fine/subms coverage,
computes 6D ETZ +/-5 kyr, and emits ranked candidate files ready for n24_day0_launch_radio_seti.py.
"""
from __future__ import annotations

import csv
import io
import json
import math
import re
import socket
import time
import urllib.error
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
WS31 = ROOT / "analysis_workspace/work_n31_20261202_gaia_dr4_day0_bl_crossmatch"
RES_DIR = WS31 / "results"
LOOKUP_JSON = ROOT / "inputs_n24_20261130/n24_bl_master_lookup.json"

MIRRORS = [
    ("ESA", "https://gea.esac.esa.int/tap-server/tap/sync"),
    ("ARI", "https://gaia.ari.uni-heidelberg.de/tap/sync"),
    ("AIP", "https://gaia.aip.de/tap/sync"),
]
MIRROR_URL = dict(MIRRORS)

PRIOR_FINE_MANIFESTS = [
    ("N10", ROOT / "inputs_n10_20261127/n10_abacad_manifest.json"),
    ("N11A", ROOT / "inputs_n11a_20261128/n11a_waterhole_manifest.json"),
    ("N13", ROOT / "inputs_n13_20261128/n13_waterhole_manifest.json"),
    ("N22", ROOT / "inputs_n22_20261129/n22_cadence_manifest.json"),
    ("N25", ROOT / "inputs_n25_20261130/n25_sband_manifest.json"),
    ("N26", ROOT / "inputs_n26_20261130/n26_parkes_manifest.json"),
    ("N28", ROOT / "inputs_n28_20261201/n28_sband_manifest.json"),
    ("N30", ROOT / "inputs_n30_20261201/n30_sband_manifest.json"),
]

PRIOR_SUBMS_MANIFESTS = [
    ("N23", ROOT / "inputs_n23_20261130/n23_subms_manifest.json"),
    ("N27", ROOT / "inputs_n27_20261130/n27_parkes_subms_manifest.json"),
    ("N29", ROOT / "inputs_n29_20261201/n29_gbt_subms_manifest.json"),
]

OBLIQUITY_RAD = math.radians(23.4392911)
SIN_EPS = math.sin(OBLIQUITY_RAD)
COS_EPS = math.cos(OBLIQUITY_RAD)
PM_MAS_TO_PC_PER_YR = 4.848136811e-6
KMS_TO_PC_PER_YR = 1.022712165e-6
ETZ_HALF_WIDTH_DEG = 0.267


def norm_name(s: str) -> str:
    return re.sub(r"[^A-Z0-9.+]", "", str(s or "").upper())


def ffloat(val, default: float | None = None) -> float | None:
    if val is None or val == "" or str(val).strip().lower() in ("null", "nan", "none"):
        return default
    try:
        x = float(val)
        return x if math.isfinite(x) else default
    except Exception:
        return default


def fint(val, default: int = 0) -> int:
    if val is None or val == "" or str(val).strip().lower() in ("null", "nan", "none"):
        return default
    s = str(val).strip()
    try:
        return int(s)
    except Exception:
        try:
            return int(float(s))
        except Exception:
            return default


def is_truthy(val) -> bool:
    return str(val or "").strip().lower() in ("true", "1", "t", "yes")


def parse_votable_xml(xml_text: str) -> list[dict[str, str]]:
    root = ET.fromstring(xml_text)

    def local_tag(el) -> str:
        return el.tag.split("}", 1)[-1] if "}" in el.tag else el.tag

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


class PoliteTAPClient:
    """Rate-limited multi-mirror TAP client with backoff on 429/503 and HTML maintenance guards."""

    def __init__(self, min_interval_s: float = 1.2, timeout: int = 60) -> None:
        self.min_interval_s = min_interval_s
        self.timeout = timeout
        self._last_req_ts = 0.0
        self.mirror_idx = 0

    def _throttle(self) -> None:
        now = time.time()
        dt = now - self._last_req_ts
        if dt < self.min_interval_s:
            time.sleep(self.min_interval_s - dt)
        self._last_req_ts = time.time()

    def single_query(self, mirror: str, adql: str) -> list[dict[str, str]]:
        url = MIRROR_URL[mirror]
        self._throttle()
        payload = urllib.parse.urlencode(
            {"REQUEST": "doQuery", "LANG": "ADQL", "FORMAT": "csv", "QUERY": adql}
        ).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=payload,
            headers={"User-Agent": "SETIsearch-N31-DR4Day0/1.0"},
        )
        with urllib.request.urlopen(req, timeout=self.timeout) as resp:
            if resp.status != 200:
                raise IOError(f"HTTP {resp.status} from {mirror}")
            raw = resp.read().decode("utf-8", "replace")
        head = raw.lstrip()[:250].lower()
        if head.startswith(("<!doctype", "<html")):
            raise IOError(f"{mirror} returned HTML maintenance/error page")
        if "<votable" in head or head.startswith("<?xml"):
            return parse_votable_xml(raw)
        return list(csv.DictReader(io.StringIO(raw)))

    def query(self, adql: str, mirrors: tuple[str, ...] = ("ARI", "ESA", "AIP")) -> tuple[str, list[dict[str, str]]]:
        backoffs = [3.0, 7.0, 15.0, 25.0]
        errs: list[str] = []
        n_m = len(mirrors)
        for rnd in range(len(backoffs) + 1):
            for off in range(n_m):
                m = mirrors[(self.mirror_idx + off) % n_m]
                try:
                    rows = self.single_query(m, adql)
                    self.mirror_idx = (self.mirror_idx + off + 1) % n_m
                    return m, rows
                except urllib.error.HTTPError as exc:
                    errs.append(f"{m}:HTTP{exc.code}")
                except Exception as exc:
                    errs.append(f"{m}:{type(exc).__name__}({str(exc)[:60]})")
            if rnd < len(backoffs):
                wait_s = backoffs[rnd]
                print(f"  [TAP backoff] {errs[-n_m:]} -> sleeping {wait_s:.0f}s", flush=True)
                time.sleep(wait_s)
        raise RuntimeError(f"All TAP mirrors failed after retries: {errs[-9:]}")

    def get_columns(self, table_full: str, mirrors: tuple[str, ...] = ("ESA", "AIP", "ARI")) -> list[str]:
        short = table_full.split(".")[-1]
        adql = f"SELECT column_name FROM TAP_SCHEMA.columns WHERE table_name IN ('{table_full}','{short}')"
        try:
            m, rows = self.query(adql, mirrors=mirrors)
            cols = [str(r.get("column_name", "")).strip() for r in rows if r.get("column_name")]
            seen: list[str] = []
            for c in cols:
                if c not in seen:
                    seen.append(c)
            print(f"  [Schema] {table_full} via {m}: {len(seen)} cols", flush=True)
            return seen
        except Exception as exc:
            print(f"  [Schema WARN] {table_full}: {exc}", flush=True)
            return []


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


def download_full_table_csv(
    client: PoliteTAPClient,
    adql: str,
    csv_path: Path,
    mirrors: tuple[str, ...],
    label: str,
) -> list[dict[str, str]]:
    if csv_path.exists() and csv_path.stat().st_size > 100:
        with csv_path.open("r", encoding="utf-8", newline="") as fh:
            rows = list(csv.DictReader(fh))
        print(f"  [Cache] Loaded {len(rows)} rows from {csv_path.name}", flush=True)
        return rows
    m, rows = client.query(adql, mirrors=mirrors)
    if rows:
        with csv_path.open("w", encoding="utf-8", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)
    else:
        csv_path.write_text("", encoding="utf-8")
    print(f"  [Download] {label}: {len(rows)} rows via {m} -> {csv_path.name}", flush=True)
    return rows


def load_prior_coverage() -> tuple[dict[str, set[str]], dict[str, set[str]], dict[str, set[str]], dict[str, set[str]]]:
    """Return (fine_by_dr3, fine_by_name, subms_by_dr3, subms_by_name) mapping id/name -> set of Spor tags."""
    fine_dr3: dict[str, set[str]] = {}
    fine_nm: dict[str, set[str]] = {}
    subms_dr3: dict[str, set[str]] = {}
    subms_nm: dict[str, set[str]] = {}

    def scan_group(manifests, d3_map, nm_map):
        for tag, path in manifests:
            data = json.loads(path.read_text(encoding="utf-8"))
            lst = None
            for k in ("cadences", "targets", "stars"):
                if isinstance(data.get(k), list):
                    lst = data[k]
                    break
            if lst is None:
                for v in data.values():
                    if isinstance(v, list) and v and isinstance(v[0], dict):
                        lst = v
                        break
            for item in lst or []:
                sid = item.get("dr3_source_id") or item.get("source_id")
                if sid is not None and str(sid).strip():
                    d3_map.setdefault(str(sid).strip(), set()).add(tag)
                for nk in ("star", "target", "master_star", "bl_query_target", "common_name"):
                    val = item.get(nk)
                    if val:
                        nn = norm_name(str(val).replace("_S", ""))
                        if nn:
                            nm_map.setdefault(nn, set()).add(tag)

    scan_group(PRIOR_FINE_MANIFESTS, fine_dr3, fine_nm)
    scan_group(PRIOR_SUBMS_MANIFESTS, subms_dr3, subms_nm)
    return fine_dr3, fine_nm, subms_dr3, subms_nm


def chunked_query_by_sid(
    client: PoliteTAPClient,
    table_full: str,
    select_cols: list[str],
    sids: list[int],
    ckpt_path: Path,
    mirrors: tuple[str, ...],
    chunk_size: int = 750,
) -> dict[str, list[dict[str, str]]]:
    """Query table by `source_id IN (...)` with persistent JSON checkpointing."""
    if ckpt_path.exists():
        stored = json.loads(ckpt_path.read_text(encoding="utf-8"))
        print(f"  [Cache] Loaded {table_full} checkpoint ({len(stored)} matched sids)", flush=True)
        return stored

    out: dict[str, list[dict[str, str]]] = {}
    col_sql = ", ".join(select_cols)
    n_chunks = (len(sids) + chunk_size - 1) // chunk_size
    for idx in range(0, len(sids), chunk_size):
        ch_num = idx // chunk_size + 1
        chunk = ",".join(str(s) for s in sids[idx : idx + chunk_size])
        adql = f"SELECT {col_sql} FROM {table_full} WHERE source_id IN ({chunk})"
        m, rows = client.query(adql, mirrors=mirrors)
        for r in rows:
            sid_str = str(fint(r.get("source_id")))
            if sid_str and sid_str != "0":
                out.setdefault(sid_str, []).append(r)
        print(f"  [{table_full}] chunk {ch_num}/{n_chunks} via {m}: +{len(rows)} rows (total matched sids={len(out)})", flush=True)

    ckpt_path.write_text(json.dumps(out), encoding="utf-8")
    return out


def main() -> int:
    t0 = time.time()
    RES_DIR.mkdir(parents=True, exist_ok=True)
    client = PoliteTAPClient(min_interval_s=1.2, timeout=60)

    print("[Step 1/5] Downloading global Gaia DR4 exoplanet, BH, and transit catalogs...", flush=True)
    exo_rows = download_full_table_csv(
        client,
        "SELECT source_id, gaia_confirmed_id, gaia_candidate_id, known_system, origin, solution_type, comments FROM gaiadr4.gaia_exoplanet_candidates",
        RES_DIR / "GAIA_DR4_ALL_EXOPLANET_CANDIDATES.csv",
        mirrors=("ESA", "AIP"),
        label="gaia_exoplanet_candidates",
    )
    bh_rows = download_full_table_csv(
        client,
        "SELECT source_id, gaia_black_hole_name, gaia_black_hole_candidate_id, m1, m2, m2_lower, m2_upper, period, eccentricity, inclination, significance, confidence_level, solution_type, parallax, phot_g_mean_mag, notes FROM gaiadr4.bh_two_body_orbit",
        RES_DIR / "GAIA_DR4_ALL_BH_ORBITS.csv",
        mirrors=("ESA", "AIP"),
        label="bh_two_body_orbit",
    )
    tr_cols = client.get_columns("gaiadr4.vari_planetary_transit", mirrors=("ESA", "AIP", "ARI"))
    want_tr = [c for c in ("source_id", "period", "transit_period", "transit_depth", "transit_duration", "num_in_transit", "midpoint_time") if (not tr_cols or c in tr_cols)]
    if "source_id" not in want_tr:
        want_tr = ["*"]
    tr_rows = download_full_table_csv(
        client,
        f"SELECT {', '.join(want_tr)} FROM gaiadr4.vari_planetary_transit",
        RES_DIR / "GAIA_DR4_ALL_VARI_TRANSITS.csv",
        mirrors=("ESA", "AIP", "ARI"),
        label="vari_planetary_transit",
    )

    exo_by_sid: dict[int, list[dict[str, str]]] = {}
    for r in exo_rows:
        sid = fint(r.get("source_id"))
        if sid:
            exo_by_sid.setdefault(sid, []).append(r)
    bh_by_sid: dict[int, list[dict[str, str]]] = {}
    for r in bh_rows:
        sid = fint(r.get("source_id"))
        if sid:
            bh_by_sid.setdefault(sid, []).append(r)
    tr_by_sid: dict[int, list[dict[str, str]]] = {}
    for r in tr_rows:
        sid = fint(r.get("source_id"))
        if sid:
            tr_by_sid.setdefault(sid, []).append(r)

    print("[Step 2/5] Mapping 5,256 Breakthrough Listen DR3 source_ids to Gaia DR4 via dr3_neighbourhood...", flush=True)
    lookup = json.loads(LOOKUP_JSON.read_text(encoding="utf-8"))
    by_dr3: dict[str, dict] = lookup["by_dr3_source_id"]
    dr3_ids = sorted(int(k) for k in by_dr3.keys())

    ckpt_map_path = RES_DIR / "ckpt_dr3_to_dr4_map.json"
    if ckpt_map_path.exists():
        id_map_raw = json.loads(ckpt_map_path.read_text(encoding="utf-8"))
        id_map = {int(k): int(v) for k, v in id_map_raw.items()}
        print(f"  [Cache] Loaded DR3->DR4 map ({len(id_map)} entries)", flush=True)
    else:
        best_map: dict[int, tuple[int, float, int]] = {}
        chunk_size = 750
        n_chunks = (len(dr3_ids) + chunk_size - 1) // chunk_size
        for idx in range(0, len(dr3_ids), chunk_size):
            ch_num = idx // chunk_size + 1
            chunk = ",".join(str(x) for x in dr3_ids[idx : idx + chunk_size])
            adql = (
                "SELECT source_id, dr3_source_id, angular_distance, magnitude_difference, probable_match "
                f"FROM gaiadr4.dr3_neighbourhood WHERE dr3_source_id IN ({chunk})"
            )
            m, rows = client.query(adql, mirrors=("ARI", "ESA", "AIP"))
            for r in rows:
                d3 = fint(r.get("dr3_source_id"))
                d4 = fint(r.get("source_id"))
                prob = 1 if is_truthy(r.get("probable_match")) else 0
                ang = ffloat(r.get("angular_distance"), 999.0) or 999.0
                if d3 and d4:
                    # Prefer probable_match=1, then smallest angular_distance
                    cand = (1 - prob, ang, d4)
                    if d3 not in best_map or cand[:2] < best_map[d3][:2]:
                        best_map[d3] = cand
            print(f"  [dr3_neighbourhood] chunk {ch_num}/{n_chunks} via {m}: {len(rows)} rows (mapped={len(best_map)})", flush=True)

        id_map = {}
        fallback_count = 0
        for d3 in dr3_ids:
            if d3 in best_map:
                id_map[d3] = best_map[d3][2]
            else:
                id_map[d3] = d3
                fallback_count += 1
        print(f"  [Mapping] Mapped {len(best_map)}/{len(dr3_ids)} via dr3_neighbourhood (fallback same-ID={fallback_count})", flush=True)
        ckpt_map_path.write_text(json.dumps({str(k): v for k, v in id_map.items()}), encoding="utf-8")

    rev_dr3_by_dr4: dict[int, list[int]] = {}
    for d3, d4 in id_map.items():
        rev_dr3_by_dr4.setdefault(d4, []).append(d3)
    dr4_sids = sorted(rev_dr3_by_dr4.keys())

    print(f"[Step 3/5] Fetching Gaia DR4 6D astrometry & NSS tables for {len(dr4_sids)} unique DR4 source_ids...", flush=True)
    gaia_source_map = chunked_query_by_sid(
        client,
        "gaiadr4.gaia_source",
        ["source_id", "ra", "dec", "parallax", "parallax_error", "pmra", "pmdec", "radial_velocity", "phot_g_mean_mag", "bp_rp", "ruwe", "astrometric_excess_noise", "ipd_frac_multi_peak", "teff", "logg", "mh"],
        dr4_sids,
        RES_DIR / "ckpt_gaia_source.json",
        mirrors=("ARI", "ESA", "AIP"),
    )

    masses_map = chunked_query_by_sid(
        client,
        "gaiadr4.nss_masses",
        ["source_id", "m1", "m2", "m2_lower", "m2_upper", "fluxratio", "combination_method", "flag", "exoplanet_candidate_hrd_proba", "lowmass_candidate_hrd_proba"],
        dr4_sids,
        RES_DIR / "ckpt_nss_masses.json",
        mirrors=("ARI", "ESA", "AIP"),
    )

    orb_map = chunked_query_by_sid(
        client,
        "gaiadr4.nss_two_body_orbit",
        ["source_id", "solution_type", "subtype", "period", "eccentricity", "inclination", "significance", "gof"],
        dr4_sids,
        RES_DIR / "ckpt_nss_two_body_orbit.json",
        mirrors=("ARI", "ESA", "AIP"),
    )

    def dynamic_chunk_fetch(table_full: str, candidates: list[str], ckpt_name: str, mirrors: tuple[str, ...]) -> dict[str, list[dict[str, str]]]:
        tcols = client.get_columns(table_full, mirrors=mirrors)
        if not tcols:
            print(f"  [SKIP] {table_full}: columns unavailable", flush=True)
            return {}
        col_set = set(tcols)
        sel = ["source_id"] + [c for c in candidates if c in col_set and c != "source_id"]
        try:
            return chunked_query_by_sid(client, table_full, sel, dr4_sids, RES_DIR / ckpt_name, mirrors=mirrors)
        except Exception as exc:
            print(f"  [WARN] {table_full} failed cleanly: {exc}", flush=True)
            return {}

    acc_map = dynamic_chunk_fetch(
        "gaiadr4.nss_acceleration_astro",
        ["solution_type", "nss_solution_type", "significance", "accel_ra", "accel_dec", "acceleration_ra", "acceleration_dec", "deriv_accel_ra", "deriv_accel_dec", "gof"],
        "ckpt_nss_acceleration_astro.json",
        mirrors=("ESA", "AIP"),
    )
    mult_map = dynamic_chunk_fetch(
        "gaiadr4.nss_multiple_orbits",
        ["solution_type", "nss_solution_type", "period", "significance", "gof"],
        "ckpt_nss_multiple_orbits.json",
        mirrors=("ARI", "ESA", "AIP"),
    )
    rv2_map = dynamic_chunk_fetch(
        "gaiadr4.rvs_two_body_orbit",
        ["period", "semi_amplitude_primary", "eccentricity", "inclination", "significance"],
        "ckpt_rvs_two_body_orbit.json",
        mirrors=("ARI", "ESA", "AIP"),
    )
    cc_map = dynamic_chunk_fetch(
        "gaiadr4.vari_compact_companion",
        ["period", "mod_min_mass_ratio"],
        "ckpt_vari_compact_companion.json",
        mirrors=("ARI", "ESA", "AIP"),
    )

    print("[Step 4/5] Integrating prior N10-N30 radio coverage, 6D ETZ, and priority ranking...", flush=True)
    fine_dr3, fine_nm, subms_dr3, subms_nm = load_prior_coverage()

    ranked_rows: list[dict] = []
    hits_rows: list[dict] = []
    tier_counts: dict[str, int] = {}
    pre_dr4_high_ruwe_discovered: list[dict] = []

    for target_sid in sorted(int(s) for s in gaia_source_map.keys()):
        g = gaia_source_map[str(target_sid)][0]
        d3_list = rev_dr3_by_dr4.get(target_sid, [])
        base = by_dr3[str(d3_list[0])]
        dr3_sid = str(base.get("dr3_source_id", d3_list[0]))
        star_norm = norm_name(str(base.get("star") or "").replace("_S", ""))

        fine_spors = set(fine_dr3.get(dr3_sid, set())) | set(fine_nm.get(star_norm, set()))
        subms_spors = set(subms_dr3.get(dr3_sid, set())) | set(subms_nm.get(star_norm, set()))
        covered_fine = bool(fine_spors)
        covered_subms = bool(subms_spors)
        covered_any = covered_fine or covered_subms or bool(base.get("covered_any_prior_radio"))
        prior_spors_str = "+".join(sorted(fine_spors | subms_spors))

        ra = ffloat(g.get("ra"), 0.0) or 0.0
        dec = ffloat(g.get("dec"), 0.0) or 0.0
        plx = ffloat(g.get("parallax"))
        pmra = ffloat(g.get("pmra"))
        pmdec = ffloat(g.get("pmdec"))
        rv = ffloat(g.get("radial_velocity"))
        ruwe = ffloat(g.get("ruwe"))
        nss_flag = 0

        etz = compute_etz_6d(ra, dec, plx, pmra, pmdec, rv)
        dist_pc = etz["dist_pc"]

        sid_s = str(target_sid)
        rm_list = masses_map.get(sid_s, [])
        rm = rm_list[0] if rm_list else {}
        ro_list = orb_map.get(sid_s, [])
        ro = ro_list[0] if ro_list else {}
        ra_list = acc_map.get(sid_s, [])
        ra_acc = ra_list[0] if ra_list else {}
        rmult_list = mult_map.get(sid_s, [])
        rmult = rmult_list[0] if rmult_list else {}
        rrv2_list = rv2_map.get(sid_s, [])
        rrv2 = rrv2_list[0] if rrv2_list else {}
        rtr_list = tr_by_sid.get(target_sid, [])
        rtr = rtr_list[0] if rtr_list else {}
        rcc_list = cc_map.get(sid_s, [])

        exo_cat_list = exo_by_sid.get(target_sid, [])
        bh_cat_list = bh_by_sid.get(target_sid, [])

        exo_proba = ffloat(rm.get("exoplanet_candidate_hrd_proba"))
        m2_msun = ffloat(rm.get("m2"))
        has_vari_transit = len(rtr_list) > 0
        has_gaia_exo_cat = len(exo_cat_list) > 0
        has_lowmass_nss = (exo_proba is not None and exo_proba >= 0.5) or (m2_msun is not None and 0.0 < m2_msun <= 0.015)
        has_exo_cand = has_gaia_exo_cat or has_vari_transit or has_lowmass_nss
        has_bh = len(bh_cat_list) > 0

        has_nss_any = (
            len(ro_list) > 0
            or len(ra_list) > 0
            or len(rmult_list) > 0
            or len(rrv2_list) > 0
            or len(rcc_list) > 0
            or len(rm_list) > 0
            or (nss_flag > 0)
        )
        new_vs_dr3_nss = has_nss_any and not bool(base.get("dr3_nss_any"))
        new_exo_vs_nasa = has_exo_cand and not bool(base.get("pre_dr4_exoplanet_host"))

        if has_exo_cand:
            tier = "TIER_1_NEW_GAIA_EXOPLANET_CANDIDATE"
            base_score = 4000.0 + (600.0 if new_exo_vs_nasa else 0.0) + (300.0 if has_gaia_exo_cat else 0.0)
        elif has_bh:
            tier = "TIER_1B_GAIA_DR4_BH_COMPANION"
            base_score = 3800.0
        elif etz["etz_now"] or etz["etz_past_5kyr"]:
            tier = "TIER_2_ETZ_ACTIVE_OR_5KYR"
            base_score = 3000.0 + (250.0 if etz["etz_now"] else 0.0) + (200.0 if has_nss_any else 0.0)
        elif has_nss_any and (dist_pc is not None and dist_pc <= 50.0):
            tier = "TIER_3_NEW_NSS_ORBIT_OR_ACCEL"
            base_score = 2000.0 + (400.0 if new_vs_dr3_nss else 0.0)
        elif dist_pc is not None and dist_pc <= 25.0 and not covered_any:
            tier = "TIER_4_NEARBY_LOW_NOISE_EXO_OR_SOLAR"
            base_score = 1000.0 + (150.0 if base.get("pre_dr4_exoplanet_host") else 0.0)
        else:
            tier = "TIER_5_BACKGROUND"
            base_score = 0.0

        prox_bonus = 350.0 / max(1.0, dist_pc) if (dist_pc is not None and dist_pc > 0) else 0.0
        parkes_bonus = 120.0 if base.get("has_parkes_s_name") else 0.0
        prior_penalty = -10000.0 if covered_any else 0.0
        day0_score = round(base_score + prox_bonus + parkes_bonus + prior_penalty, 2)

        tier_counts[tier] = tier_counts.get(tier, 0) + 1

        gaia_conf_id = "|".join(sorted({x.get("gaia_confirmed_id", "") for x in exo_cat_list if x.get("gaia_confirmed_id")}))
        gaia_cand_id = "|".join(sorted({x.get("gaia_candidate_id", "") for x in exo_cat_list if x.get("gaia_candidate_id")}))
        gaia_exo_orig = "|".join(sorted({x.get("origin", "") for x in exo_cat_list if x.get("origin")}))
        gaia_exo_sol = "|".join(sorted({x.get("solution_type", "") for x in exo_cat_list if x.get("solution_type")}))
        gaia_known_sys = "|".join(sorted({x.get("known_system", "") for x in exo_cat_list if x.get("known_system")}))
        bh_names = "|".join(sorted({x.get("gaia_black_hole_name", "") or x.get("gaia_black_hole_candidate_id", "") for x in bh_cat_list if (x.get("gaia_black_hole_name") or x.get("gaia_black_hole_candidate_id"))}))

        transit_per = rtr.get("transit_period") or rtr.get("period") or ""
        nss_sol = (
            ro.get("solution_type")
            or ra_acc.get("solution_type")
            or ra_acc.get("nss_solution_type")
            or rmult.get("solution_type")
            or rmult.get("nss_solution_type")
            or ""
        )
        nss_per = ro.get("period") or rrv2.get("period") or rmult.get("period") or ""

        row_dict = {
            "priority_tier": tier,
            "day0_score": day0_score,
            "star": base["star"],
            "bl_query_target": base["bl_query_target"],
            "common_name": base["common_name"],
            "hip_id": base["hip_id"],
            "target_source_id": target_sid,
            "dr3_source_id": dr3_sid,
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
            "has_vari_transit": has_vari_transit,
            "transit_period_d": transit_per,
            "nss_any": has_nss_any,
            "new_vs_dr3_nss": new_vs_dr3_nss,
            "nss_orbit_period_d": nss_per,
            "nss_solution_type": nss_sol,
            "etz_now": etz["etz_now"],
            "etz_past_5kyr": etz["etz_past_5kyr"],
            "etz_any_5kyr": etz["etz_any_5kyr"],
            "etz_beta_now_deg": etz["etz_beta_now_deg"],
            "etz_min_abs_beta_deg": etz["etz_min_abs_beta_deg"],
            "covered_any_prior_radio": covered_any,
            "gaia_confirmed_id": gaia_conf_id,
            "gaia_candidate_id": gaia_cand_id,
            "gaia_exo_origin": gaia_exo_orig,
            "gaia_exo_solution_type": gaia_exo_sol,
            "gaia_known_system": gaia_known_sys,
            "gaia_bh_cand": has_bh,
            "gaia_bh_name": bh_names,
            "covered_fine_n10_n30": covered_fine,
            "covered_subms_n23_n29": covered_subms,
            "prior_spors": prior_spors_str,
        }
        ranked_rows.append(row_dict)

        if has_exo_cand or has_bh:
            hits_rows.append(row_dict)
        if covered_any and (has_exo_cand or has_bh or new_vs_dr3_nss):
            pre_dr4_high_ruwe_discovered.append({
                "star": base["star"],
                "common_name": base["common_name"],
                "prior_spors": prior_spors_str,
                "dist_pc": dist_pc,
                "dr4_ruwe": ruwe,
                "gaia_exoplanet_cand": has_exo_cand,
                "new_exo_vs_nasa": new_exo_vs_nasa,
                "gaia_confirmed_id": gaia_conf_id,
                "gaia_candidate_id": gaia_cand_id,
                "nss_m2_msun": round(m2_msun, 5) if m2_msun is not None else "",
                "nss_solution_type": nss_sol,
                "nss_orbit_period_d": nss_per,
                "gaia_bh_name": bh_names,
                "new_vs_dr3_nss": new_vs_dr3_nss,
            })

    ranked_rows.sort(key=lambda r: (-float(r["day0_score"]), float(r["dist_pc"]) if r["dist_pc"] != "" else 99999.0))
    hits_rows.sort(key=lambda r: (bool(r["covered_any_prior_radio"]), -float(r["day0_score"]), float(r["dist_pc"]) if r["dist_pc"] != "" else 99999.0))

    ranked_csv = RES_DIR / "N31_LIVE_DR4_RANKED_TARGETS.csv"
    with ranked_csv.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(ranked_rows[0].keys()))
        w.writeheader()
        w.writerows(ranked_rows)

    hits_csv = RES_DIR / "N31_DR4_BL_EXOPLANET_AND_BH_HITS.csv"
    if hits_rows:
        with hits_csv.open("w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=list(hits_rows[0].keys()))
            w.writeheader()
            w.writerows(hits_rows)
    else:
        hits_csv.write_text("", encoding="utf-8")

    summary = {
        "completed_utc": datetime.now(timezone.utc).isoformat(),
        "elapsed_s": round(time.time() - t0, 2),
        "dr4_global_catalogs": {
            "gaia_exoplanet_candidates_rows": len(exo_rows),
            "gaia_exoplanet_candidates_unique_sids": len(exo_by_sid),
            "bh_two_body_orbit_rows": len(bh_rows),
            "vari_planetary_transit_rows": len(tr_rows),
        },
        "bl_targets_total_in_lookup": len(dr3_ids),
        "bl_targets_matched_dr4_gaia_source": len(ranked_rows),
        "bl_untouched_n10_n30_count": sum(1 for r in ranked_rows if not r["covered_any_prior_radio"]),
        "bl_covered_n10_n30_count": sum(1 for r in ranked_rows if r["covered_any_prior_radio"]),
        "tier_counts": tier_counts,
        "bl_matches_in_gaia_exoplanet_candidates": sum(1 for r in ranked_rows if r["gaia_confirmed_id"] or r["gaia_candidate_id"]),
        "bl_matches_in_bh_two_body_orbit": sum(1 for r in ranked_rows if r["gaia_bh_cand"]),
        "bl_matches_in_vari_planetary_transit": sum(1 for r in ranked_rows if r["has_vari_transit"]),
        "bl_matches_in_nss_masses": len(masses_map),
        "bl_matches_in_nss_two_body_orbit": len(orb_map),
        "bl_matches_in_nss_acceleration_astro": len(acc_map),
        "bl_matches_in_nss_multiple_orbits": len(mult_map),
        "bl_matches_in_rvs_two_body_orbit": len(rv2_map),
        "bl_matches_in_vari_compact_companion": len(cc_map),
        "gaia_exoplanet_candidates_in_bl_total": sum(1 for r in ranked_rows if r["gaia_exoplanet_cand"]),
        "gaia_exoplanet_candidates_in_bl_untouched": sum(1 for r in ranked_rows if r["gaia_exoplanet_cand"] and not r["covered_any_prior_radio"]),
        "new_exo_vs_nasa_in_bl_total": sum(1 for r in ranked_rows if r["new_exo_vs_nasa"]),
        "new_exo_vs_nasa_in_bl_untouched": sum(1 for r in ranked_rows if r["new_exo_vs_nasa"] and not r["covered_any_prior_radio"]),
        "new_vs_dr3_nss_in_bl_total": sum(1 for r in ranked_rows if r["new_vs_dr3_nss"]),
        "new_vs_dr3_nss_in_bl_untouched": sum(1 for r in ranked_rows if r["new_vs_dr3_nss"] and not r["covered_any_prior_radio"]),
        "dr4_etz_now_total": sum(1 for r in ranked_rows if r["etz_now"]),
        "dr4_etz_active_or_5kyr_total": sum(1 for r in ranked_rows if r["etz_now"] or r["etz_past_5kyr"]),
        "dr4_etz_active_or_5kyr_untouched": sum(1 for r in ranked_rows if (r["etz_now"] or r["etz_past_5kyr"]) and not r["covered_any_prior_radio"]),
        "prior_n10_n30_stars_revealed_with_dr4_exo_bh_or_new_nss_count": len(pre_dr4_high_ruwe_discovered),
        "prior_n10_n30_stars_revealed_sample": pre_dr4_high_ruwe_discovered[:30],
    }
    sum_json = RES_DIR / "N31_LIVE_DR4_SUMMARY.json"
    sum_json.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print("[Step 5/5] DONE! Summary:", json.dumps(summary, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
