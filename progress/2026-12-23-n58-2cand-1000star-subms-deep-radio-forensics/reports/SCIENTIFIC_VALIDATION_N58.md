# Scientific Validation — Spor N58

## Zero-Forced-Negatives Forensic Integrity
- Both candidates from Spor N57 (`TIC199444169` / `TOI-1410` and `TIC441738827` / `TOI-2084`) were tested against all 5 observational pillars (`R1–R5`) under prospectively sealed SHA-256 locks (`locked_utc = 2026-12-23T12:59:01.656760+00:00 < completed_utc = 2026-12-23T13:59:13.036375+00:00`).
- **Each candidate failed independently on 2 distinct observational pillars** (no single-pillar marginal exclusion):
  - `TIC199444169` (`TOI-1410`): `R4_0002_CARRIER` (`.0002.h5` `OFF = 383.102σ`, exact-bin `OFF = 383.102σ` vs `ON = 234.3σ`) and `R5_ITU_CORROBORATED` (`LBAND_US_PCS_CELLULAR_1850_1995MHZ`, same-channel `OFF = 8.036σ`).
  - `TIC441738827` (`TOI-2084`): `R2_ZERODM_BANDLOSS` (`mean_rfi_pct = 89.72%`, `ON DM=0 = 122.921σ`, `OFF DM=0 = 12.408σ`) and `R5_ITU_CORROBORATED` (`LBAND_US_PCS_CELLULAR_1850_1995MHZ`, same-channel `OFF = 7.325σ`).
- Non-triggering pillars were faithfully preserved as `0` (not forced): `R1 = 0` on both, `R2 = 0` on `TIC199444169` (`OFF DM0 = 10.745σ < 12.0σ`), `R3 = 0` on both, `R4 = 0` on `TIC441738827` (`OFF = 9.614σ`, `exOFF = 3.191σ`).

## R6 Real-Sky Calibration (`N = 1,000` Trials)
- Executed on `3` authentic N57 clean OFF templates (`GBT_L` `TIC287256467 C1` `54.49%` RFI, `GBT_S` `TIC129979528 C1` `1.27%` RFI, `GBT_C` `TIC229747848 B1` `0.00%` RFI; seed `2026122358`):
  - `ETI` recovery (`n = 500`, ON-only `P2/P3/P4`): **`87.40%`**
  - False exclusion of genuine ON-only `ETI`: **`0.00%`** (`0/500`)
  - `RFI` recall (`n = 250`): **`96.00%`**
  - `NULL` pure-noise FPR (`n = 250`): **`0.00%`** (`0/250`)

## Symmetric `1,000 + 1,000` Statistical Verification
- All `26` cohorts independently recomputed via pure-stdlib 90-iteration Beta PPF (`audit_n58_release.py`, `N58_06`).
- `COMBINED_ALLSKY_SUBMS_1000STAR_EFF`: `n_raw=1000`, `n_eff=971.51`, `k=0`, Jeffreys `f95 = 0.19746%` (Uniform `0.30757%`), RAW `0.19184%`.
- Beats `N54` Fine-Channel `1,000` (`0.19901%` EFF) and closes all 4 GBT bands individually below `1.00%` EFF (`L=0.85323%`, `S=0.95151%`, `C=0.91288%`, `X=0.75809%`).
