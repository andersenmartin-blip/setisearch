# Spor N48 — Verifikationslog & Løbende Kontrol

## 1. Stage 0 & 4-Stjernet Tørkørsel (Før Blindlås)
- **Stage 0 (`stage0_n48_build_manifest.py`):** `100` stjerner, `600` scanninger, `0` sprang over, `20.132.659.200` nye rå pixels, `min_sep = 2.285,94"` internt / `1.834,7"` mod `N23–N45` (`400` stjerner).
- **Tørkørsel (`--dry-run --max-stars 4`):** `LHS138_S` (`PARKES_S`), `TIC243185500` (`GBT_X`), `TIC138819293` (`GBT_C PER_NODE_PAIR`), `TIC52005579` (`GBT_X PER_NODE_PAIR`) — `95,00%` genfinding (`P1=90%`, `P2=100%`, `P3=90%`, `P4=100%`), `0,00%` (`0/20`) `NULL_NOISE_FPR`, `0,00%` `CLASSICAL_18S`, `0` triggere -> `0` uafklarede i Stage 3 dry-run. Alle `dry_*`- og cache-filer slettet bagefter.

## 2. Forseglede Låste Filer (`IMPLEMENTATION_LOCK.json`)
| Fil | Størrelse (bytes) | SHA-256 |
|---|---:|---|
| `stage0_n48_build_manifest.py` | `48.712` | `3a48880f8eb6971ca1bb9566f505d6f67ff1d52f7024cf8c204edb4affb326d9` |
| `n48_subms_info_pulse_analyzer.py` | `66.163` | `21e1ff04604b871a7a48c6524aed056fde311187c0ffd5130a0ddcf303ebe068` |
| `stage3_n48_forensic_vetting.py` | `23.231` | `a04439dba65efd79a5646b0e84ca1d4a5c5d4a285da5f978e8dd33fb23205506` |
| `n48_100star_500subms_exo_cx_manifest.json` | `503.725` | `bb4aa9f13739a7ea8d62a81816f1c2041a7877281dcdbb7bc00f4786adc97d99` |

## 3. Fuldkørsel, Kalibrering & Hygiejne
- **Produktionstid (genoptaget med LRU-1024):** `2.553,21 s` (`42m34s`), `64,685 GiB` HTTP Range-trafik i RAM (`0` rå `.h5`/`.hdf5`-filer på disk; `results/checkpoints/` slettet automatisk før opsummering). `N48_CALIBRATION_AND_SUMMARY.npz`: `3.571.937` bytes (`3,572 MB <= 95 MiB`).
- **2.000-forsøgs multi-bånd kalibrering (`PARKES_S + GBT_C + GBT_X + GBT_S + GBT_L`):**
  - `P1_PERIODIC_BEACON_FFT`: `96,75%` egen (`97,00%` vilkårlig), `0,00%` `CLASSICAL_18S`
  - `P2_DISPERSED_ANTIDISPERSED_PULSE`: `96,00%` egen (`96,00%` vilkårlig), `0,00%` `CLASSICAL_18S`
  - `P3_SUBBAND_DIGITAL_PACKET`: `99,25%` egen (`99,25%` vilkårlig), `0,00%` `CLASSICAL_18S`
  - `P4_NONPERIODIC_CODED_PPM_TRAIN`: `96,75%` egen (`96,75%` vilkårlig), `0,00%` `CLASSICAL_18S`
  - **Gennemsnitlig signalgenfinding:** **`97,188%`**
  - **`NULL_NOISE_FPR` (`0/400`):** **`0,00%`**

## 4. Visuel Inspektion (6/6 PNG @ 300 DPI)
Samtlige 6 figurer inspiceret individuelt i billedviser (`VISUAL_REVIEW_N48.json`: `all_passed = true`). Fire figurer (`fig_01`, `fig_02`, `fig_04`, `fig_05`) fik justeret titel-afstand, aksegrænser og callout-placering efter første gennemsyn og blev genlæst som rene.
