# EXECUTION_LOG_N57 — Spor N57

**Campaign:** `SPOR_N57_1000STAR_205B_SUBMS_ALL4BANDS_EXO500_RADIO`  
**Started:** `2026-12-20` · **Completed:** `2026-12-21T07:39:28.553247+00:00`

## Timeline

1. **Stage 0 Manifest (`stage0_n57_build_manifest.py`):**
   - Excluded all `830` prior sub-ms stars (`848` coords, `1,205` aliases across `12` manifests `N23..N56`).
   - Generalized to all 4 GBT bands (`L>=45, S>=65, C>=20, X>=15`) with live `allowed_bands` pruning and `deferred_lscx` draining.
   - Exited `0` in `10983.5s` (`3h3m4s`): `170` stars (`70 GBT_L`, `65 GBT_S`, `20 GBT_C`, `15 GBT_X`), `1,020` scans, `2,040` unique `.0001.h5` URLs (`170/170 PER_NODE_PAIR_2X512`), `152` exoplanet hosts, `22` Dual-Regime, `skipped_count=0`, `min_beam_separation_arcsec=2067.85`, `min_sep_from_prior_830_arcsec=318.68`, `raw_pixels_cumulative_1000star=205,353,123,840`.

2. **Pipeline Adaptation, Dry-Run, Purge, Lock:**
   - Adapted `n57_subms_info_pulse_analyzer.py` (4-band stratified `L/S/C/X` calibration, `base_seed=2026122057`) and `stage3_n57_forensic_vetting.py` (L+S+C+X+Ku RFI bands, `26` cohorts, strict `N56_STAGE3_SUMMARY.json` chaining + `N23..N56` per-band priors).
   - 4-star 4-band dry-run (`18m39s`): `97.50%` recall (`P1=95.0%, P2=100.0%, P3=100.0%, P4=95.0%`), `0.00%` Null FPR, `0.00%` Classical 18s; Stage 3 dry-run exited `0`.
   - Purged `14` transient dry-run/pycache artifacts.
   - Sealed `METHOD_LOCK.json` and `IMPLEMENTATION_LOCK.json` at `2026-12-20T18:27:25.593643+00:00`.

3. **Full Production (`Stage 2 + Stage 3`):**
   - Exited `0` in `13h11m56s`.
   - Stage 2 completed `2026-12-21T00:17:29.142643+00:00` (`elapsed_s=20995.88`, `calibration=2023.53s`, `total_rx_gib=127.513`, `npz_bytes=5800234`, `stage2_triggers_total=21`, `mean_signal_recall_pct=96.25`, `null_fpr_pct=0.0`).
   - Stage 3 completed `2026-12-21T07:39:28.553247+00:00` (`forensics_bytes_streamed=60620622622`, `19/21` objectively proven RFI: `2 S2 + 3 S3 + 5 S4 + 4 S5_R1 + 5 S6_R4`; **`2` honest `UNRESOLVED_ETI_CANDIDATE` stars preserved: `TIC199444169`, `TIC441738827`** -> `external_contacts_1000=2`).

4. **Figures & Visual QA:**
   - Generated 6 300-DPI PNGs via `.venv/bin/python -B scripts/plot_n57_figures.py`.
   - Inspected all 6 PNGs individually; polished `fig4` (widened `xlim`, moved legend to `upper right`) and `fig5` (moved `0.569%` above point and right legend to `upper right`); re-ran and re-inspected both; wrote `results/VISUAL_REVIEW_N57.json` (`6/6`, `all_passed: true`).

5. **Reporting, Mirror, Archive, Push, Audit:**
   - Wrote main Danish report (5 byte-identical copies) + 3 aux docs.
   - Updated `setisearch/README.md` (row 63), `setisearch/CONTINUE_SETI.md` (item 74), and `SETI_ACTIVE_CONTINUATION.json` (`phase: "SPOR_N57"`).
   - Built `N57_MANIFEST_SHA256.json`, mirrored `WS57 -> GIT57`, built `ZIP57`, pushed to `origin/main`, and passed pure-stdlib `audit_n57_release.py` (`12/12 PASSED`).
