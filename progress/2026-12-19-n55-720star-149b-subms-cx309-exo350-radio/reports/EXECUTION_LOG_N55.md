# EXECUTION_LOG_N55 — Spor N55

**Campaign:** `SPOR_N55_720STAR_149B_SUBMS_CX309_EXO350_RADIO`  
**Date:** `2026-12-19`

## Timeline

1. **Stage 0 Manifest (`stage0_n55_build_manifest.py`):**
   - Run 1 exited `1` at `105/110` (`GBT_X` skipped while `GBT_C < 45`). Fixed with `deferred_cx` queue, `known_cx_sessions` / `fine_tags_by_star` prioritization, and `Phase 4b` fallback.
   - Run 2 hit `NameError` (`fine_sessions`). Renamed to `known_cx_sessions` / `fine_tags_by_star`.
   - Run 3 exited `0` in `2911.65s` (`48m32s`): `110` stars (`45 GBT_C`, `65 GBT_X`), `660` scans, `1,314` unique `.0001.h5` URLs (`109 PER_NODE_PAIR_2X512`, `1 SINGLE_SLICE_1024`), `67` exoplanet hosts, `110/110` Dual-Regime, `skipped_count=0`, `min_beam_separation_arcsec=3989.56`, `min_sep_from_prior_610_arcsec=1406.71`, `remote_gib_raw=1804.2983`.

2. **Pipeline Adaptation, Dry-Run, Purge, Lock:**
   - Created `n55_subms_info_pulse_analyzer.py` (`66,821` B, `base_seed=2026121955`) and `stage3_n55_forensic_vetting.py` (`43,109` B, adding in-line N52 `S5_R1` LRU-8192 + `S6_R4` `.0002.h5` + `S7_R5` raw OFF ITU).
   - Fixed `h5py` import ordering in `stage3_n55_forensic_vetting.py` (moved below `import n55_subms_info_pulse_analyzer as an`).
   - 4-star dry-run (`594.4s`): `97.50%` recall, `0.00%` Null FPR, `0.00%` Classical 18s, `0` triggers; Stage 3 dry-run exited `0`.
   - Purged `dry_*`, `checkpoints/`, `__pycache__/`, `.pyc`.
   - Sealed `METHOD_LOCK.json` and `IMPLEMENTATION_LOCK.json` at `2026-12-19T12:08:06.818662+00:00`.

3. **Full Production (`Stage 2 + Stage 3`):**
   - Executed `n55_subms_info_pulse_analyzer.py --workers 4 && stage3_n55_forensic_vetting.py` -> exit `0`.
   - Stage 2 completed `2026-12-19T15:06:33.414360+00:00` (`elapsed_s = 10689.98`, `calibration elapsed_s = 1612.75`, `total_rx_gib = 79.517`, `npz_bytes = 4113041`, `stage2_triggers_total = 1`).
   - Stage 3 completed `2026-12-19T15:17:56.319513+00:00` (`forensics_bytes_streamed = 4562252345`, `1` trigger `TIC417948359` resolved as `PROVEN_RFI_S6_R4_0002_CARRIER`, `unresolved_eti_stars_n55 = 0`, `external_contacts_720 = 0`).

4. **Figures & Visual QA:**
   - Generated 6 300-DPI PNGs via `.venv/bin/python -B scripts/plot_n55_figures.py`.
   - Visually inspected all 6 PNGs individually; polished `fig1` (`n=610` legend + annotation offset) and `fig5` (`0.274%` off bottom axis spine + white-backed bar labels); re-generated and re-inspected both; wrote `results/VISUAL_REVIEW_N55.json` (`6/6`, `all_passed: true`).

5. **Reporting, Mirror, Archive, Push, Audit:**
   - Wrote main Danish report (5 byte-identical copies) + 3 aux docs.
   - Updated `setisearch/README.md` (row 61), `setisearch/CONTINUE_SETI.md` (item 72), and `SETI_ACTIVE_CONTINUATION.json` (`phase: "SPOR_N55"`).
   - Built `N55_MANIFEST_SHA256.json`, mirrored `WS55 -> GIT55`, built `archives_n55/SETI_N55_720STAR_149B_SUBMS_CX309_EXO350_RADIO_2026-12-19.zip`, pushed to `origin/main`, and passed pure-stdlib `audit_n55_release.py` (`12/12 PASSED`).
