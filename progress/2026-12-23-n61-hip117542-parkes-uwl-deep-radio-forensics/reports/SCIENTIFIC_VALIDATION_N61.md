# SCIENTIFIC_VALIDATION_N61

## Verdict Robustness
- **`F1` (Full 6-Scan ABABAB Temporal Persistence):** Every ON and OFF scan contains the identical zero-drift narrowband carrier (`df/dt = +0.000000 Hz/s`, `offset = 0.0 Hz` from `1420.000000 MHz`): `ON = [59.51, 189.653, 89.615] σ`, `OFF = [24.136, 130.621, 78.347] σ`. Off-source detection at `24–131σ` in all 3 OFF scans conclusively rules out a point-source celestial origin localized to `HIP117542`.
- **`F2` (1 MHz Harmonic Ladder):** Other integer-MHz lines (`1418, 1419, 1421, 1422, 2840 MHz`) remain `< 7σ` (`0/5`, max `6.175σ @ 1418 MHz`), and `+0.373 MHz` controls are `0/6` (max `3.052σ`). This discriminates a discrete `1420.000000 MHz` synthesizer/LO birdie from a broadband 1 MHz comb.
- **`F3` (93-Peer All-Sky Census `>= 10°`):** `93/93` (`100%`) independent sky pointings (`10.09° – 85.56°`, median `42.57°`) contain the identical carrier at `1420.000000 MHz` (`15.11σ – 167.84σ`, median `60.68σ`, `offset = 0.0 Hz`). Only `1/93` peer (`HIP111978`, `15.11°`, `ΔMJD = -0.15 d`) exceeded `7σ` at the `1420.773 MHz` continuum control (`ON = 22.242σ`, `OFF = 20.239σ`, persistent local session RFI).
- **`F4` (33 Same-Session Peers `<= 2 d`):** Although `33/33` (`100%`) hit `1420.000000 MHz >= 7σ`, the blind-locked `ctrl == 0` gate honestly keeps `F4 = False` due to `HIP111978`. No post-hoc threshold loosening was applied.
- **`F5` (Zero-Doppler Stationary Check):** Measured drift `+0.000000 Hz/s` vs expected Earth-rotation drift `-0.06274 Hz/s` toward `HIP117542`; carrier sits `0.0 Hz` from exact integer `1420.000000 MHz` (`-11.44 Hz` from trigger frequency `1420.00001144 MHz`).
- **`F6` (1,000-Trial Real-Sky Calibration):** Across `32` real quiet `PKSUWL` control tiles: `ETI = 99.80%` (`G4 OOK = 99.60%`, `G1/G2 CW = 100.00%`), `FalseExcl = 0.00%` (`0/500`), `RFI_rej = 100.00%`, `NullFPR = 0.00%`.

## Bayesian Upper Limits Verification
All `14` reported cohort `jeffreys_f95_pct` and `uniform_f95_pct` values in `N61_STAGE3_SUMMARY.json` are independently recomputed by `audit_n61_release.py` (`N61_06`) using a pure-stdlib 90-iteration bisection Beta PPF over the exact `N_eff ±0.0005` rounding band.
