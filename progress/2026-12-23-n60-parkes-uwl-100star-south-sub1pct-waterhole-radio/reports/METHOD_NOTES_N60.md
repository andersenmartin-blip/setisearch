# Method Notes — Spor N60

## 1. Sigproc `.fil` RAM-Streaming Architecture
`PKSUWL` (`704–4,032 MHz`) data on `blpd2.ssl.berkeley.edu` are distributed as 32-bit float Sigproc filterbank (`.fil`) files (`~2.4 GB` per `128 MHz` subband per scan). `n60_parkes_uwl_radio_analyzer.py` parses each `A1` Sigproc header once (`bytes=0-1023`), extracts exact `header_bytes`, `nchans`, `fch1`, `foff` (`-3.8147 Hz`), and `tsamp` (`16.7772 s`), and streams only the exact `1.000 MHz` (`262,144` channels = `16` blocks of `16,384` ch) slab centered on **`1420.4058 MHz` (`UWL_HI_1420`)** and **`2840.8115 MHz` (`UWL_HI2_2841`)** row-by-row over persistent HTTP Keep-Alive connections (`192 MiB/star`, `18.750 GiB` total = `0.68%` of `2.699 TiB`).

## 2. Blind-Spot v3 Kernel & Galactic HI Suppression
Because `PKSUWL` has no 2.93 MHz PFB DC center spikes, coarse DC masking is disabled for `SIGPROC_FIL` slabs while keeping `64`-bin slab edge masks, NaN/zero bad-channel masks, `256`-ch piecewise median bandpass flattening (which cleanly removes Galactic 21-cm HI emission), and robust OFF-derived median/MAD z-normalization. The exact locked `G1–G4` + `CLASSICAL_1BIN` thresholds from `N54` were applied unchanged.

## 3. Forensic Vetting & Exact General-`k` Beta-Binomial Limits
All Stage 2 triggers are evaluated against raw RAM-streamed `.fil` data via `{R5, R1, F1, K1, F2}`. Surviving triggers remain in `k` (`zero_forced_negatives: true`). One-sided 95% credible upper limits use exact `Beta(k+0.5, N_eff-k+0.5)` (Jeffreys) and `Beta(k+1.0, N_eff-k+1.0)` (Uniform) quantiles. Note: `23` extra HIP stars missing from VizieR/SIMBAD/ARI during Stage 0 use a conservative `50.0 pc` distance fallback (`dist_source: CONSERVATIVE_FALLBACK_50PC`) for EIRP reporting only; this has zero effect on detection, vetting, or transmitter-rate limits `f_95`.
