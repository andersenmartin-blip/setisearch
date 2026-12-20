# SCIENTIFIC_VALIDATION_N56 — Spor N56

**Campaign:** `SPOR_N56_830STAR_171B_SUBMS_CX419_EXO405_RADIO`  
**Validation Posture:** Prospective blind-locked (`2026-12-19T23:31:35.629753+00:00`), `zero_forced_negatives: true`, `radio_only: true`, `ram_only_streaming: true`.

## 1. Selection & Beam Independence
- Excluded all `720` prior sub-ms stars (`N23..N55`).
- Achieved `min_beam_separation_arcsec = 1234.06"` internally and `min_sep_from_prior_720_arcsec = 340.3"` against prior `720` stars (`1` candidate `HIP66840` skipped at `97.8"` by the beam-exclusion gate).
- Verified all `110/110` `PER_NODE_PAIR_2X512` cadences (`660` scans, `1,320` unique `.0001.h5` URLs).
- Confirmed `HIP49868` has a valid `.0001.h5` sub-ms session (`32,768 x 512+512`, `15.99 GB`, `RFI=9.02%`, `0` triggers) independent of its N54 `.0000.h5` `D1 n_t=1` issue.

## 2. Empirical Detection Calibration (`2,000` Authentic OFF-Noise Trials)
- Noise pool: `TIC376524552` (`GBT_C`, RFI `1.66%`) and `TIC436875934` (`GBT_X`, RFI `0.00%`).
- Recall (`400` trials/suite): `P1 = 96.5%` (any `97.0%`), `P2 = 98.0%`, `P3 = 99.0%`, `P4 = 95.5%`; mean = **`97.25%`**.
- False positive rate (`400` null trials): **`0.0%`** (`0/400`).
- Classical `18s` integration baseline recall: **`0.0%`** across all four suites.
- Spectral RFI masking: `0` stars `>80%` (`GBT_C` median `9.40%`, max `57.21%`; `GBT_X` median `5.81%`, max `56.30%`).

## 3. Forensic Resolution (`11/11` Triggers Resolved, `k = 0`)
- All `11` Stage-2 triggers across `9` unique stars (`HIP76267` and `HIP974` each had `P2+P3`) were objectively proven terrestrial RFI without forced negatives:
  - `PROVEN_RFI_S2_KNOWN_RFI_BAND`: `4` (`TIC293687315`, `TIC9443323`, `HIP96229`, `HIP77052`)
  - `PROVEN_RFI_S4_CROSS_SKY_PEER`: `1` (`HIP83389`, `f0=28.987 Hz`, `3` peers `>=10°` away, max `66.37σ`)
  - `PROVEN_RFI_S5_R1_FULLSCAN_OFF`: `2` (`HIP76267` `P2` & `P3`, `max_OFF=31.61σ / 52.99σ`)
  - `PROVEN_RFI_S6_R4_0002_CARRIER`: `4` (`HIP12832` `P2`, `HIP974` `P2` & `P3` [+`S7_R5`], `HIP85157` `P2`)
- Top-16 audit: `13` `SUB_GATE_CLEAN_TAIL` + `3` resolved `PROVEN_RFI` triggers (`#4`, `#12`, `#15`).

## 4. Upper Limits Validation
- All `20` cohorts in `N56_STAGE3_SUMMARY.json` are independently verified via 90-iteration pure-stdlib Beta PPF (`audit_n56_release.py` gate `N56_06`, `< 5e-4` pp):
  - All-Sky `830` EFF: **`0.23739%`** (`RAW`: **`0.23108%`**, `< 0.25%`!)
  - Clean `RFI <= 80%` `795` EFF: **`0.24783%`** (`< 0.25%`!)
  - North GBT `722` EFF: **`0.27287%`**
  - South Parkes `108` EFF: **`1.80513%`**
  - Exoplanet hosts `424` EFF: **`0.46397%`** (`> 400`, `< 0.50%`!)
  - GBT C+X `419` EFF: **`0.46928%`** Jeffreys / **`0.72963%`** Uniform (`> 400`, `< 0.50%`!)
