# SCIENTIFIC_VALIDATION_N55 — Spor N55

**Campaign:** `SPOR_N55_720STAR_149B_SUBMS_CX309_EXO350_RADIO`  
**Validation Posture:** Prospective blind-locked (`2026-12-19T12:08:06.818662+00:00`), `zero_forced_negatives: true`, `radio_only: true`, `ram_only_streaming: true`.

## 1. Statistical Independence & Selection Integrity
- Excluded all `610` prior sub-ms stars across `10` manifests (`N23..N51`).
- Enforced `>= 300"` beam independence: achieved `min_beam_separation_arcsec = 3989.56"` internally and `min_sep_from_prior_610_arcsec = 1406.71"` against all prior sub-ms stars.
- Verified all `6` (or `12`) `.0001.h5` scan headers for `n_t >= 32,768`; `skipped_count = 0`; `1,314` unique `.0001.h5` URLs (`109 PER_NODE_PAIR_2X512`, `1 SINGLE_SLICE_1024` `TIC411608801`).
- Achieved `110/110` (`100%`) Dual-Regime overlap with fine-channel campaigns (`N47/N50/N53/N54`) and `67` confirmed exoplanet hosts (`19 GBT_C`, `48 GBT_X`).

## 2. Empirical Detection Calibration (`2,000` Authentic OFF-Noise Trials)
- Stratified authentic noise pool: `HIP106147` (`GBT_C`, RFI `8.69%`) and `TIC384984325` (`GBT_X`, RFI `0.00%`).
- Signal recall (`400` trials per channel): `P1 = 98.0%`, `P2 = 96.75%`, `P3 = 99.25%`, `P4 = 97.0%`; mean = **`97.75%`**.
- False positive rate (`400` null trials): **`0.0%`** (`0/400`).
- Classical `18s` integration baseline recall: **`0.0%`** across all four pulse classes.
- Spectral RFI masking: `0` stars `>80%` (`GBT_C` median `9.52%`, max `63.66%`; `GBT_X` median `29.88%`, max `52.28%`).

## 3. Forensic Trigger Resolution (`zero_forced_negatives: true`)
- Total Stage-2 triggers: `1` (`TIC417948359`, `TOI-1272`, `GBT_C`, `P3_SUBBAND_DIGITAL_PACKET`, `on_score = 14.039`, `off_max_score = 5.453`, `f = 8149.1 MHz`, `wt = 64`, `wf = 11.72 MHz`).
- In-line objective resolution: `S6_R4_0002_CARRIER` queried `.0002.h5` mid-resolution data (`2.86 kHz` / `299.6 s`), finding `OFF = 8.36σ` (`3/3 >= 7σ`), `exOFF = 2.18σ`, and `ON = 7.92σ` -> **`PROVEN_RFI_S6_R4_0002_CARRIER` (`unresolved_eti = 0`)**.
- Independent Top-16 cross-check: rank `#15` (`TIC306955329`, `GBT_C`, `P3`) sits at `f = 8149.11 MHz` with `OFF = 32.177σ`, reinforcing terrestrial carrier origin at `8149.1 MHz`.
- All `16/16` Top-16 sub-threshold tails audited cleanly as `SUB_GATE_CLEAN_TAIL`.

## 4. Upper Limits Validation
- All `20` cohorts in `N55_STAGE3_SUMMARY.json` are independently recomputed in pure stdlib (`audit_n55_release.py` gate `N55_06`, 90-iteration Beta PPF) to `< 5e-4` percentage points (`Jeffreys` and `Uniform` priors, `k = 0`).
- Key combined sub-ms milestones (`720` stars, `4,440` scans, `148.98B` pixels):
  - All-Sky `720` EFF: `0.27356%` (`RAW`: `0.26632%`)
  - Clean `RFI <= 80%` `685` EFF: `0.28752%`
  - North GBT `612` EFF: `0.32177%`
  - South Parkes `108` EFF: `1.80513%`
  - Exoplanet hosts `363` EFF: `0.54158%` (beats N54 Fine `340` @ `0.58008%`)
  - GBT C+X `309` EFF: `0.63533%` Jeffreys / `0.98671%` Uniform
