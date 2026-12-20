# EXECUTION_LOG_N56 — Spor N56

**Campaign:** `SPOR_N56_830STAR_171B_SUBMS_CX419_EXO405_RADIO`  
**Started:** `2026-12-19` · **Completed:** `2026-12-20T05:25:24.307824+00:00`

## Timeline

1. **Stage 0 Manifest (`stage0_n56_build_manifest.py`):**
   - Excluded all `720` prior sub-ms stars (`738` coords, `1,035` aliases across `11` manifests `N23..N55`).
   - Added `N36` to `DUAL_SOURCE_FINE_MANIFESTS`, lifted `deferred_cx` / `_try_add_or_defer` above Phase 2, and probed up to `6` sessions per target.
   - Exited `0` in `5003.09s` (`1h23m23s`): `110` stars (`46 GBT_C`, `64 GBT_X`), `660` scans, `1,320` unique `.0001.h5` URLs (`110/110 PER_NODE_PAIR_2X512`), `61` exoplanet hosts (incl. `GJ15A` at `3.5623 pc`), `18` Dual-Regime, `min_beam_separation_arcsec=1234.06`, `min_sep_from_prior_720_arcsec=340.3`, `skipped_count=1` (`HIP66840`, `BEAM_LT_300_97.8`).

2. **Pipeline Adaptation, Dry-Run, Purge, Lock:**
   - Adapted `n56_subms_info_pulse_analyzer.py` (`base_seed=2026121956`) and `stage3_n56_forensic_vetting.py` (chaining from `N55_STAGE3_SUMMARY.json`, dynamic per-channel unresolved `k`).
   - 4-star dry-run (`30m38s`): Stage 2 (`814.6s`, `98.75%` recall, `0.00%` Null FPR, `0.00%` Classical 18s, `1` trigger `HIP83389`), Stage 3 live-tested and resolved `HIP83389` via `S6_R4_0002_CARRIER` (`OFF=18.77σ`, `exit 0`).
   - Purged `14` transient dry-run/pycache artifacts.
   - Sealed `METHOD_LOCK.json` and `IMPLEMENTATION_LOCK.json` at `2026-12-19T23:31:35.629753+00:00`.

3. **Full Production (`Stage 2 + Stage 3`):**
   - Exited `0` in `5h53m43s` total.
   - Stage 2 completed `2026-12-20T02:53:44.253491+00:00` (`elapsed_s=12122.63`, `calibration=1556.16s`, `total_rx_gib=82.563`, `npz_bytes=4698356`, `stage2_triggers_total=11`, `mean_signal_recall_pct=97.25`, `null_fpr_pct=0.0`).
   - Stage 3 completed `2026-12-20T05:25:24.307824+00:00` (`forensics_bytes_streamed=32978422661`, `11/11` triggers objectively resolved: `4 S2 + 1 S4 + 2 S5_R1 + 4 S6_R4`, `unresolved_eti_stars_n56=0`, `external_contacts_830=0`).

4. **Figures & Visual QA:**
   - Generated 6 300-DPI PNGs via `.venv/bin/python -B scripts/plot_n56_figures.py`.
   - Visually inspected all 6 PNGs individually; zero overlaps or clipping; wrote `results/VISUAL_REVIEW_N56.json` (`6/6`, `all_passed: true`).

5. **Reporting, Mirror, Archive, Push, Audit:**
   - Wrote main Danish report (5 byte-identical copies) + 3 aux docs.
   - Updated `setisearch/README.md` (row 62), `setisearch/CONTINUE_SETI.md` (item 73), and `SETI_ACTIVE_CONTINUATION.json` (`phase: "SPOR_N56"`).
   - Built `N56_MANIFEST_SHA256.json`, mirrored `WS56 -> GIT56`, built `archives_n56/SETI_N56_830STAR_171B_SUBMS_CX419_EXO405_RADIO_2026-12-19.zip`, pushed to `origin/main`, and passed pure-stdlib `audit_n56_release.py` (`12/12 PASSED`).
