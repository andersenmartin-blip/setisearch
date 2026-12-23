# Method Notes — Spor N59

## 1. Lineage Indexing & Cryptographic Sealing
`stage0_n59_build_lineage_manifest.py` reads the authoritative summary JSONs and final star catalogs of all `37` completed radio-SETI campaigns (`16` fine-channel surveys `N11A–N54`, `13` sub-ms surveys `N23–N57`, `8` deep-forensic campaigns `N40, N41, N43, N44, N46, N49, N52, N58`), recording exact byte sizes and SHA-256 digests for `123` source files. Both `METHOD_LOCK.json` and `IMPLEMENTATION_LOCK.json` were sealed prior to production execution (`2026-12-23T18:21:59.009525+00:00`).

## 2. Deduplication & Coordinate Cross-Matching
Within each regime, canonical identifiers (`HIP`, `TIC`, `GJ`, `HD`, `TOI`) are unique across all `1,000` stars. Across regimes, `n59_dual_regime_master_synthesizer.py` matches exact canonical identifiers (`692` pairs) and then performs great-circle angular matching within `60"` (`1` additional match: `TIC332064670 = HIP43587`, separation `0.87"`). This produces `693` dual-regime stars and `1,307` deduplicated unique stars.

## 3. Exact Beta-Binomial Credible Upper Limits
For each cohort with `N_raw` unique stars, completeness-weighted effective sample size `N_eff = sum(C_i)`, and `k = 0` unresolved candidates, one-sided 95% credible upper limits are evaluated as the exact 0.95 quantile of `Beta(k + a, N_eff - k + b)` under both the Jeffreys prior (`a = b = 0.5`) and Uniform prior (`a = b = 1.0`), verified independently in `audit_n59_release.py` via pure-stdlib continued-fraction incomplete Beta bisection (`90` iterations).

## 4. Publication Packaging
`stage3_n59_build_publication_bundle.py` exports `table1–table5` in CSV, verified FITS binary table (`astropy.io.fits`), and VizieR fixed-width MRT formats plus `VizieR_ReadMe.txt`. `build_n59_preprint_and_arxiv.py` builds the AAS/AJ-structured LaTeX source, renders an 8-page two-column PDF preprint via headless `chromium` embedding all six 300-DPI PNG figures, and packages a deterministic arXiv tarball with normalized metadata and timestamps.
