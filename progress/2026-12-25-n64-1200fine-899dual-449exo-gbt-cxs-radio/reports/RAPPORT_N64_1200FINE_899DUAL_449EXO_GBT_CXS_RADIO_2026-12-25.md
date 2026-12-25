# Spor N64: `1.200`-Stjerners Fin-Kanal (`< 0,17 %`), `899` Dual-Regime (`< 0,225 %`), `449` Fin / `436` Dual Exoplanetværter & `502` C+X (`< 0,40 %`) Radio-SETI (`+100` `GBT C/X/S`, `14/14` Triggere → `k = 0`)

- **Kampagne:** `SPOR_N64_1200FINE_899DUAL_449EXO_GBT_CXS_RADIO`
- **Dato:** 25. december 2026 (`locked_utc = 2026-12-25T10:10:10.572752+00:00`, `stage2_utc = 2026-12-25T13:18:18.009024+00:00`, `stage3_utc = 2026-12-25T14:00:33.035761+00:00`)
- **Metodik:** 100 % radio, 100 % RAM-streaming (`0` `.h5`/`.fil` på disk), prospektivt blindlåst (`zero_forced_negatives: true`), 4-kanals Blind-Spot v3 (`G1–G4`) + objektiv 5-søjles radioforensik (`R5/R1/F1/K1/F2`).
- **Stikprøve:** **`100`** stråleuafhængige nordlige **GBT `C/X/S` exoplanetværter** (`30 GBT_C + 40 GBT_X + 30 GBT_S`, **`142` exoplaneter**, `100/100` Dual-Regime trukket direkte fra `N63`'s `SUBMS_ONLY`-pulje via `.0000.h5`-søsterfiler; `GBT_L` `blc11` PCS-båndet `1850–1995 MHz` og `GBT_S < 2010 MHz` blev ekskluderet på forhånd).

---

## 1. Hovedresultat i almindeligt sprog

**Spor N64** lukkede det største exoplanet-hul mellem vores to radioregimer ved at måle **100 bekræftede TESS/exoplanetværter** med fin-kanal-metoden (`2,794 Hz`), som vi allerede havde undersøgt i sub-millisekund-regimet (`N48`, `N51`, `N56`, `N57`):

- **100/100 stjerner gennemført uden fejl** (`600` unikke `.0000.h5`-scans, **`12.800` rene blokke / `585,82 MHz`**, `77,86 GB` RAM-streamet ud af `2,074 TiB` rå arkivdata = `3,414 %`, `0` filer på disk, `NPZ = 4,56 MB`).
- **Nærmeste nye Dual-Regime exoplanetsystemer:** `GJ 806` (`TIC239332587`, `GBT_X`, `12,04 pc`, `2` planeter, `EIRP = 178,22 GW`), `TOI-6662` (`21,18 pc`), `GJ 3473` (`27,36 pc`, `2` planeter), `LHS 1903` (`35,69 pc`, `4` planeter), `TOI-2128` (`36,58 pc`).
- **`2.000`-forsøgs benchmark (100 reelle støjfelter):** **`97,25 %` genkaldelse** (`G1 = 93,50 %`, `G2 = 99,50 %`, `G3 = 98,25 %`, `G4 = 97,75 %`), **`0,00 %` Null FPR (`0/400`)**, klassisk `1`-bin: **`2,25 %`** (`36/400` på `G3` harmoniske kamme, `0,00 %` på `G1/G2/G4`).
- **Alle `14/14` Stage 2-triggere (`G4_TEMPORAL_OOK_PACKET_BURST`, `5` stjerner) objektivt bevist RFI → `k = 0` (`external_contacts_1200_fine = 0`).**
- **Alle store delmål brudt:**
  - **All-Sky Fin-Kanal (`1.200` stjerner, `7.320` scans, `140.032` blokke, `6.469,53 MHz`):** Jeffreys **`f_95 = 0,16564 %` EFF** (`0,15990 %` RAW) — **under `0,17 %`!**
  - **Dual-Regime Krydsfelt (`899` stjerner = `64,2 %` af `1.401` Union!):** Jeffreys **`f_95 = 0,22026 %` EFF** (`0,21336 %` RAW) — **under `0,225 %`!**
  - **Fin-Kanal Exoplanetværter (`449` stjerner):** Jeffreys **`f_95 = 0,43941 %` EFF** — **under `0,45 %`!**
  - **Dual-Regime Exoplanetværter (`436` stjerner):** Jeffreys **`f_95 = 0,45349 %` EFF** — **ned fra `0,58815 %`, klart under `0,50 %`!**
  - **Samlet GBT `C+X` Fin-Kanal (`502` kadenser):** Jeffreys **`f_95 = 0,39257 %` EFF** — **over `500` og under `0,40 %`!**

---

## 2. Samlede `k = 0` Prævalensgrænser (Jeffreys & Uniform 95 %)

| Kohorte | `N_raw` | `N_eff` | `k` | Jeffreys `f_95` (%) | Uniform `f_95` (%) |
|---|---:|---:|---:|---:|---:|
| **All-Sky Union Unikke (`EFF`)** | **1,401** | **1,356.749** | **0** | **`0.14144`** | `0.22040` |
| **Fin-Kanal All-Sky `1.200` (`EFF`)** | **1,200** | **1,158.370** | **0** | **`0.16564`** | `0.25806` |
| Fin-Kanal All-Sky `1.200` (`RAW`) | 1,200 | 1,200.000 | 0 | `0.15990` | `0.24913` |
| Sub-ms All-Sky `1.100` ref. (`EFF`) | 1,100 | 1,069.198 | 0 | `0.17944` | `0.27953` |
| Nord GBT Fin-Kanal (`EFF`) | 989 | 953.644 | 0 | `0.20115` | `0.31331` |
| **Dual-Regime Krydsfelt (`EFF`)** | **899** | **870.819** | **0** | **`0.22026`** | `0.34303` |
| Dual-Regime Krydsfelt (`RAW`) | 899 | 899.000 | 0 | `0.21336` | `0.33231` |
| Union Exoplanetværter (`EFF`) | 596 | 577.766 | 0 | `0.33175` | `0.51627` |
| **GBT `C+X` Fin-Kanal (`EFF`)** | **502** | **488.056** | **0** | **`0.39257`** | `0.61068` |
| All-Sky `S`-bånd Fin-Kanal (`EFF`) | 492 | 476.752 | 0 | `0.40186` | `0.62509` |
| **Fin-Kanal Exoplanetværter (`EFF`)** | **449** | **435.901** | **0** | **`0.43941`** | `0.68333` |
| **Dual-Regime Exoplanetværter (`EFF`)** | **436** | **422.333** | **0** | **`0.45349`** | `0.70516` |
| GBT `S`-bånd Fin-Kanal (`EFF`) | 281 | 272.024 | 0 | `0.70296` | `1.09124` |
| GBT `X`-bånd Fin-Kanal (`EFF`) | 254 | 247.039 | 0 | `0.77370` | `1.20050` |
| GBT `C`-bånd Fin-Kanal (`EFF`) | 248 | 241.016 | 0 | `0.79294` | `1.23019` |
| All-Sky `L`-bånd Fin-Kanal (`EFF`) | 226 | 212.962 | 0 | `0.89681` | `1.39037` |
| Parkes Syd Fin-Kanal (`EFF`) | 211 | 204.728 | 0 | `0.93266` | `1.44561` |
| N64 alene `100` stjerner (`EFF`) | 100 | 97.250 | 0 | `1.95069` | `3.00308` |
| N64 `12.800` rene blokke (`EFF`) | 12,800 | 12,448.000 | 0 | `0.01543` | `0.02406` |
| Samlede `140.032` blokke (`EFF`) | 140,032 | 135,376.578 | 0 | `0.00142` | `0.00221` |

*Bemærk om `GBT_X`-antallet:* `N63`'s primære tabel har `194` `GBT_X`-stjerner + `20` multi-bånds `N36`-kadenser = `214` (`N54`-kohorten), så `+40` fra N64 giver `254` `GBT_X`-kadenser (`234` med primært `GBT_X`-stempel i `fig01`).

### Følsomhed, afstand & RFI i N64 (`100` stjerner)
- **Narrowband `10σ` EIRP (`W=1`):** min **`178,22 GW`** (`GJ 806`), median **`8.606,09 GW`**, P90 **`23.642,76 GW`**, max `71.730,51 GW`.
  - `GBT_C` (`30`): med. `17.922,4 GW` (min `1.054,2 GW`) · med. RFI `0,00890 %` (max `0,10683 %`).
  - `GBT_X` (`40`): med. `7.862,0 GW` (min `178,2 GW`) · med. RFI `0,00893 %` (max `0,04002 %`).
  - `GBT_S` (`30`): med. `9.148,2 GW` (min `1.328,6 GW`) · med. RFI `0,00879 %` (max `0,05200 %`).
- **Afstand:** `12,04–294,42 pc` (median `88,79 pc`).

---

## 3. Objektiv 5-søjles forensik (`14/14` triggere → `PROVEN_RFI`)

Stage 3 streamende `84` rå HDF5-skiver (`6,56 GB` i RAM) og undersøgte alle **`14`** `G4_TEMPORAL_OOK_PACKET_BURST`-triggere mod `R5`, `R1`, `F1`, `K1` og `F2`:

- **`TIC18310799` (`GBT_C`, `8` triggere ved `8.389,19–8.391,91 MHz`):** Samtlige **`8/8`** objektivt bevist RFI via **`R1 + F1 + K1`** (`OFF = 32,44–95.980,59σ`, `F1 = 52,67–72.453,84σ`, **`K1 r = 0,94–1,00` med `21–47` synkrone sidebånd!**).
- **`TIC149845414` (`GBT_C`, `1` trigger ved `8.202,60 MHz`):** Bevist RFI via **`R1 + F1 + K1`** (`OFF = 136,71σ`, `F1 = 127,51σ`, `K1 r = 0,88`, `n = 2`).
- **`TIC176868951` (`GBT_C`, `2` triggere ved `8.203,05` & `8.110,38 MHz`):** Bevist RFI via **`R1 + F1`** (`OFF = 15,55 / 13,18σ`, `F1 = 10,01 / 11,10σ`).
- **`TIC88114177` (`GBT_S`, `1` trigger ved `2.202,08 MHz`):** Bevist RFI via **`R1 + F1`** (`OFF = 113,81σ`, `F1 = 92,40σ`).
- **`TIC147950620` (`GBT_S`, `2` triggere ved `2.202,76` & `2.202,74 MHz`):** Bevist RFI via **`R1 + F1`** (`OFF = 11,31 / 14,15σ`, `F1 = 9,42 / 15,70σ`; se waterfall i `fig04`, hvor bærebølge + sidebånd ses tydeligt i både ON og OFF).

Alle **`16` Top-sub-tærskel-haler** blev også revideret (`#1–#15` havde `OFF = 10,3–557,9σ`; `#16` `TIC229781583 G4` ved `11.203,93 MHz` havde `ON = 14,327σ / OFF = 3,923σ`, men faldt uden for Stage 2's strenge `min3/contrast`-port og blev derfor ikke udløst som trigger).

---

## 4. Figurer, Verifikation & Næste Skridt (`Spor N65`)

Alle **6 figurer (300 DPI)** er individuelt visuelt kontrolleret (`VISUAL_REVIEW_N64.json`: `6/6`, `all_passed: true`):
1. `fig01_n64_1200fine_allsky_and_exo_bands.png`
2. `fig02_n64_2000trial_benchmark_and_rfi.png`
3. `fig03_n64_on_off_channel_diagnostics.png`
4. `fig04_n64_top16_and_forensic_vetting.png`
5. `fig05_n64_1200star_fine_and_exo_trajectory.png`
6. `fig06_n64_dual_regime_899star_exo436_synthesis.png`

**Uafhængig audit:** `audit_n64_release.py` (`12/12 PASSED`) verificerer forseglede SHA-256-låse, manifest (`0` overlap med `1.100` tidl. Fin-stjerner), hygiejne, `2.000`-forsøgs benchmark, Stage 3-domme (`1.200 / 899 / 449 / 436 / 1.401`), 90-iterationers Beta-PPF-genberegning (`31/31` kohorter), `6/6` figurer, `5/5` byte-identiske rapporter, SHA-256-manifest, `WS64 == GIT64` spejling + ZIP-arkiv, repo-dokumentation/Git-synk samt ikke-rekursive regressionskontroller af `N63..N45` og `N37`.

**Næste naturlige skridt (`Spor N65`):** `+100` nordlige `GBT` Sub-ms stjerner trukket fra de `179` tilbageværende `FINE_ONLY`-stjerner (prioriteret med alle `11` manglende nordlige `≤ 10 pc`-stjerner som `61 Cygni B`, `EV Lac`, `70 Oph`, `Altair`) → **eksakt `1.200 × 1.200` symmetri (`14.640` scans, `~246 mia.` pixels)** og **`999` Dual-Regime (`< 0,200 %` EFF)!**
