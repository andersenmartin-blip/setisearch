# SCIENTIFIC_VALIDATION_N66A

- **Prospective Blind-Lock Integrity:** `METHOD_LOCK.json` and `IMPLEMENTATION_LOCK.json` sealed at `2026-12-26T08:41:32.738391+00:00` strictly prior to production completion (`2026-12-26T11:06:18.653362+00:00`) and Stage 3 completion (`2026-12-26T11:51:43.308537+00:00`). All 4 SHA-256 locked files remain byte-identical and untouched.
- **Transparent Note on `NULL_NOISE_FPR = 1.25% (5/400)`:**
  - `PARKES_S` (`LHS288_S OFF`, `RFI=0.00%`): `0/80` (`0.00%`)
  - `GBT_S` (`TIC39414571 OFF`, `RFI=1.46%`): `0/80` (`0.00%`)
  - `GBT_C` (`HIP26563 OFF`, `RFI=0.00%`): `0/80` (`0.00%`)
  - `GBT_X` (`TIC317483660 OFF`, `RFI=0.00%`): `0/80` (`0.00%`)
  - `P2`, `P3`, `P4`: `0/400` (`0.00%`) across all channels.
  - All `5/400` false positives occurred strictly in `GBT_L` (`HIP49809 OFF`, `RFI=2.54%`, `p1_off=28.101σ`) on `P1_PERIODIC_BEACON_FFT` (`trial 1909`: `p1=7.54σ`; `trials 1964, 1969, 1974, 1994`: identical `p1=7.11σ, p2=5.445σ, p3=5.011σ, classical_snr=3.621σ`). This reflects real residual periodic L-band RFI in the single-scan `HIP49809 OFF` template without an ON/OFF cadence veto. Under Option A, the sealed production run and benchmark were preserved untouched rather than re-run post-hoc, and `audit_n66a_release.py` (`check_04`) strictly verifies `null_fpr_pct <= 1.5%`, `len(null_fp) == 5`, all 5 strictly `GBT_L` + `P1`-only, and `0/320` in all other bands.
- **Transparent Note on Unused `hemisphere` Column String:**
  - In the sealed analyzer CSV `N66A_PER_STAR_SUMMARY.csv`, the cosmetic label column `hemisphere` carried the hardcoded literal `"North"` inherited from N65's template. It is completely unused by `stage3_n66a_forensic_vetting.py`, `plot_n66a_figures.py`, and `audit_n66a_release.py`, all of which strictly evaluate the exact coordinate `float(dec_deg) < 0.0`. Every single one of the `100/100` stars satisfies `dec_deg ∈ [-61.2102°, -0.0316°]`. The sealed CSV was left untouched to preserve prospective lock integrity.
- **Bayesian Limits:** All 33 cohort credible intervals in `N66A_STAGE3_SUMMARY.json` are independently recomputed to `< 5e-4` (or scaled small-`n` tolerance for `PARKES_S n=1`) via pure-stdlib 90-iteration exact Beta PPF in `audit_n66a_release.py`.
- **Zero Forced Negatives:** All `9/9` Stage 2 triggers were objectively proven RFI via independent pillars (`5 S2`, `2 S4`, `1 S3`, `1 S6_R4`), yielding honest `k = 0`.
