# Scientific Validation — Spor N60

- **Radio-Only & Zero-Disk Purity:** All `100` `PKSUWL` stars (`600` scans × `2` slabs = `1,200` remote Sigproc `.fil` URLs, `2.699 TiB` raw) were streamed strictly in RAM (`18.750 GiB`, `0` `.fil`/`.h5` files written to disk).
- **Beam Independence:** `min_sep_prior_arcsec = 1,933.3"` (`> 0.53°`) against all `1,000` prior Fine-Channel stars; `min_sep_internal_arcsec = 1,880.5"` (`> 0.52°`) pairwise among N60 targets — both far above the `600"` threshold.
- **Zero Forced Negatives (`k = 1`):** `HIP117542` (`G4_OOK_PACKET`, `1420.00001144 MHz`, `ON_min3=7.151σ`, `ON_2nd=7.707σ`, `OFF_max=3.733σ`, Stage 3 `veto_metric=7.132`) was NOT forced to negative after surviving all `5` locked pillars. It is explicitly retained as `UNRESOLVED_ETI_CANDIDATE` (`k = 1`) for Spor N61 deep cross-sky peer forensics across all `99` remaining `PKSUWL` stars, motivated by exact `1420.0000 MHz` tail coincidences on `HIP3170` (`9.935σ`) and `HIP14587` (`8.820σ`).
- **Calibration Rigor:** `2,000` real-sky injection trials across `24` quiet `PKSUWL` tiles yield `97.1875%` mean recall (`G1=92.50%`, `G2=100.00%`, `G3=98.00%`, `G4=98.25%`), `0.00%` Null FPR, and `0.00%` classical `1`-bin recovery.
- **Bayesian Consistency:** Pure-stdlib 90-iteration Beta PPF verification confirms all `22/22` cohorts within the exact `N_eff ±0.0005` rounding band.
- **Prior Campaign Immutability:** Non-recursive `importlib` execution verifies `N59..N45` (`check_01..08,10`) and `N37` JSON remain untouched.
