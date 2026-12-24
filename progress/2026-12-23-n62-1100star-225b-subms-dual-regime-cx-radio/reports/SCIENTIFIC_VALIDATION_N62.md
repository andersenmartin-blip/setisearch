# SCIENTIFIC_VALIDATION_N62

- **Exact `1,100 × 1,100` Dual-Regime Symmetry:** Every single one of N62's `100` stars is present in `N59_FINE_1000_CATALOG.csv` and strictly beam-independent (`>= 852.97"`) from all `1,000` prior Sub-ms stars (pairwise `>= 975.63"`). Hidden alias/beam neighbor `HIP66840` (`97.83"`) was rejected at Stage 0.
- **Zero-Forced-Negatives Forensic Integrity:** All `3/3` Stage 2 triggers were conclusively refuted via high-resolution `.0002.h5` OFF-scan carriers (`S6_R4_0002_CARRIER`, previously calibrated at `0.00%` false exclusion across `500` ETI trials in N52/N58):
  - `HIP19205` (`GBT_C`, `P2_DISPERSED` `95.943σ` & `P3_PACKET` `24.005σ`): `.0002.h5 OFF = 1,465.76σ` (`3/3 >= 7σ`, `exOFF = 407.69σ`).
  - `GJ905` (`GBT_S`, `P1_PERIODIC_FFT` `9.743σ / 15.262σ`): `.0002.h5 OFF = 13,517.64σ` (`3/3 >= 7σ`, `exOFF = 134.52σ`).
- **RFI Cleanliness Honesty:** `98/100` N62 stars had `mean_rfi_pct <= 80%`; `GJ244` (`80.63%`) and `HIP19849` (`92.76%`) in `GBT_S` are transparently excluded from `COMBINED_CLEAN_RFI_LE80_EFF` (`1,001` stars, `0.19706%` EFF).
- **Independent Beta PPF Verification:** `audit_n62_release.py` (`N62_06`) independently recomputes all `26/26` cohort Jeffreys & Uniform 95% credible upper limits via 90-iteration bisection Beta PPF over the exact `N_eff ±0.0005` rounding band.
