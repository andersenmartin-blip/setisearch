# METHOD_NOTES_N57 — Spor N57

**Campaign:** `SPOR_N57_1000STAR_205B_SUBMS_ALL4BANDS_EXO500_RADIO`

## Architecture & Changes vs. Spor N56
- Identical 64-subband `P1..P4` sub-ms kernel (`dt = 349.525333 µs`, `BW = 375.0 MHz`, `32,768 x 1,024`), `CLASSICAL_18S`, thresholds (`7.0, 8.4, 8.8, 6.5`), and `OrderedDict LRU-1024` RAM-only streaming (`base_seed = 2026122057`).
- **4-Band Expansion (`L+S+C+X`):** Stage 0 generalized with `classify_lscx_band_from_freq`, `allowed_bands` live quota pruning, and 4-band `deferred_lscx` draining.
- **4-Band Stratified Calibration:** `n57_subms_info_pulse_analyzer.py` draws authentic OFF-noise templates from all 4 GBT bands (`GBT_L`, `GBT_S`, `GBT_C`, `GBT_X`).
- **Stage 3 Chaining (`26` Cohorts):** Chains strictly from `N56_STAGE3_SUMMARY.json` (`830` stars, `k=0`) plus exact verified `N23..N56` per-band priors (`GBT_L 161/156.525`, `GBT_S 142/138.087`, `GBT_C 195/189.942`, `GBT_X 244/237.715`), and includes N48 L-band/S-band allocations in both `KNOWN_RADAR_SAT_BANDS_MHZ` and `ITU_BANDS_R5`.
- **Zero-Forced-Negatives Integrity:** Both `TIC199444169` and `TIC441738827` survived `S1..S7` and remain honestly in `k = 2` pending Spor N58 `R1–R6` deep radio forensics.
- **Audit:** `audit_n57_release.py` runs purely under `/usr/bin/python3 -B -S` with non-recursive `importlib` checks (`check_01..08, 10`) on `N56..N45` plus `N37` JSON integrity.
