# METHOD_NOTES_N66A

- **Detectors (`dt = 349.525 µs`, `BW = 375.0 MHz`, 64 subbands):**
  - `P1_PERIODIC_BEACON_FFT`: Harmonic-summed (`H <= 16`) FFT beacon search (`f0 >= 7.0 Hz`, ON 2nd-highest ≥ 7.0, OFF max < 6.2 or ON/OFF ratio veto).
  - `P2_DISPERSED_ANTIDISPERSED_PULSE`: Positive and negative DM search (`±DM`, boxcar widths `W ∈ {1..16}`), ON max ≥ 8.4, OFF veto.
  - `P3_SUBBAND_DIGITAL_PACKET`: Narrowband/multi-subband transient packet detector (`wf ∈ {2, 4}` subbands, `wt ∈ {4, 16, 64}`), ON max ≥ 8.8.
  - `P4_NONPERIODIC_CODED_PPM_TRAIN`: Aperiodic coded pulse-position modulation train across dispersed trajectories, ON 2nd-highest ≥ 6.5.
- **Forensic Pillars (`S1–S7`, RAM-only):**
  - `S1_OFF_PERSISTENCE`, `S2_KNOWN_RFI_BAND`, `S3_ZERO_DM_COLLAPSE` (13-DM bowtie & Eatough zero-DM leak), `S4_CROSS_SKY_PEER` (`≥ 3` stars `≥ 10°` away), `S5_R1_FULLSCAN_5WIN` (`t0 = 0, 60, 120, 180, 240 s` LRU-8192 stream), `S6_R4_0002_CARRIER` (`.0002.h5` / `_mid.h5` `2.86 kHz` carrier check), `S7_R5_RAW_OFF_ITU` (raw `366.2 kHz` ITU-R Region 2 OFF check).
- **Layout Handling:** `SINGLE_SLICE_1024` (68 stars, incl. `LHS288_S` `PARKES_S`) and `PER_NODE_PAIR_2X512` (32 `AGBT18B–22` `blc00..blc47` `TIC*` stars). All coordinates for `TIER5_PIPELINE_SOUTH_HDF5_HDR` stars read from J2000 `src_raj`/`src_dej` attributes in cached `bldata` HDF5 headers.
- **Prior South (`dec < 0°`) Baseline:** Exact `322` stars (`n_eff = 313.2293`) computed dynamically from sealed `N63_SUBMS_1100_CATALOG.csv` + `N65_PER_STAR_SUMMARY.csv` (`+100` N66A → `422` stars, `n_eff = 410.791`).
- **Cosmetic Field Note:** Analyzer CSV `hemisphere` string is unused legacy `"North"`; all filtering and statistics strictly use `float(dec_deg) < 0.0`.
