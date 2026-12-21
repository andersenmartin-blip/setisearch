# SCIENTIFIC_VALIDATION_N57 — Spor N57

**Campaign:** `SPOR_N57_1000STAR_205B_SUBMS_ALL4BANDS_EXO500_RADIO`  
**Validation Posture:** Prospective blind-locked (`2026-12-20T18:27:25.593643+00:00`), `zero_forced_negatives: true`, `radio_only: true`, `ram_only_streaming: true`.

## 1. Selection & Beam Independence
- Excluded all `830` prior sub-ms stars (`N23..N56`).
- Verified `170/170` `PER_NODE_PAIR_2X512` cadences (`1,020` scans, `2,040` unique `.0001.h5` URLs, `skipped_count=0`).
- `min_beam_separation_arcsec = 2067.85"`, `min_sep_from_prior_830_arcsec = 318.68"`.
- Band counts: `GBT_L = 70` (`62/70` `RFI > 80%`, med `89.9%`), `GBT_S = 65` (`0 > 80%`, med `25.1%`), `GBT_C = 20` (`0 > 80%`, med `1.5%`), `GBT_X = 15` (`0 > 80%`, med `29.9%`).

## 2. 4-Band Stratified Calibration (`2,000` Authentic OFF-Noise Trials)
- Noise pool: `GBT_L` (`TIC333657795`, `34.77%`), `GBT_S` (`TIC129979528`, `1.27%`), `GBT_C` (`TIC229747848`, `0.00%`), `GBT_X` (`TIC188570092`, `1.46%`).
- Recall (`400` trials/suite): `P1 = 95.25%`, `P2 = 97.0%`, `P3 = 97.0%`, `P4 = 95.75%`; mean = **`96.25%`**.
- False positive rate (`400` null trials): **`0.0%`** (`0/400`).
- Classical `18s` integration recall: **`0.0%`** across all four suites.

## 3. Forensic Resolution (`19/21` Proven RFI, `2` Honestly Preserved Candidates `k = 2`)
- `PROVEN_RFI_S2_KNOWN_RFI_BAND`: `2`
- `PROVEN_RFI_S3_ZERO_DM_COLLAPSE`: `3`
- `PROVEN_RFI_S4_CROSS_SKY_PEER`: `5`
- `PROVEN_RFI_S5_R1_FULLSCAN_OFF`: `4`
- `PROVEN_RFI_S6_R4_0002_CARRIER`: `5`
- **`UNRESOLVED_ETI_CANDIDATE` (`2`):**
  - `TIC199444169` (`TOI-1410`, `GBT_L` `1876.65 MHz`, `RFI=89.86%`, `P2`, `ON=11.835σ / OFF=4.058σ`, `DM=+248.53 pc cm^-3`, `W=16`, `t=8.641s`)
  - `TIC441738827` (`TOI-2084`, `GBT_L` `1876.65 MHz`, `RFI=89.52%`, `P2`, `ON=19.197σ / OFF=3.651σ`, `DM=+65.09 pc cm^-3`, `W=16`, `t=7.926s`)
- Top-16 sub-threshold tails: `16/16` `SUB_GATE_CLEAN_TAIL`.

## 4. Upper Limits (`26` Cohorts Verified `< 5e-4` pp)
- Clean `RFI <= 80%` (`903`, `k=0`): **`0.21852%`** EFF
- `GBT C+X` (`454`, `k=0`): **`0.43359%`** EFF (`0.67430%` Uniform)
- `GBT_X` (`259`, `k=0`): **`0.75809%`** EFF · `GBT_C` (`215`, `k=0`): **`0.91288%`** EFF · `GBT_S` (`207`, `k=0`): **`0.95151%`** EFF
- `1,000` All-Sky Sub-ms (`k=2`): **`0.56858%`** EFF / **`0.55241%`** RAW (theoretical `k=0` floor: **`0.19746%`** EFF / `0.19184%` RAW)
- `576` Sub-ms Exoplanet Hosts (`k=2`): **`0.98653%`** EFF (theoretical `k=0` floor: **`0.34282%`**)
- `231` `GBT_L` (`k=2`): **`2.45002%`** EFF (theoretical `k=0` floor: **`0.85323%`**)
