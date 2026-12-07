# Spor N42: 600-Stjerners All-Sky `L+S+C+X` Fin-Kanal Radio-SETI & Inline Stage 3B BLC1-Forensisk Rapport

**Dato:** 7. december 2026  
**Kampagne:** `SPOR_N42_GAIA_DR4_600STAR_ALLSKY_LSCX_BLC1_INFO_RADIO` (100 % radio-SETI, `zero_forced_negatives: true`)  
**Prospektiv blind forsegling:** `2026-12-07T06:09:29.114182+00:00` (`METHOD_LOCK.json` & `IMPLEMENTATION_LOCK.json`)  
**Stage 3 netværks-genforsøgs-hotfix forseglet:** `2026-12-07T09:20:24.464764+00:00` (`d8cb04f5fbef06f7ea19282f558255a72a49d89b629787c251c722eb0835ccd8`, nul ændringer af tærskler eller matematik)

---

## 1. Resumé og Videnskabeligt Hovedresultat

Spor N42 udvider vores all-sky fin-kanal radio-SETI-kortlægning (`~2,794 Hz` opløsning) med **100 nye, uafhængige *Gaia DR4*-stjerner** (**600** `.0000.h5`-scanninger, **12.800** rene finkanal-blokke, **588,8041 MHz** ren båndbredde) hentet og analyseret direkte i RAM via HTTP Range-streaming fra `https://bldata.berkeley.edu/pipeline/`. Forenet med de **500** tidligere finkanal-stjerner fra Spor `N11A–N41` (hvor `HIP44722` efter N40/N41-forensik stod som eneste uafklarede kandidat, `k_prior = 1`) når den samlede radio-kortlægning nu **600 unikke stjerner over hele himlen (`500` nordlige GBT + `100` sydlige Parkes, `3.720` scanninger, `72.896` blokke, `3.343,38 MHz` ren båndbredde, heraf `164` exoplanetværter)**.

De vigtigste nøgletal under streng prospektiv låsning og `zero_forced_negatives: true` er:

1. **Teknisk gennemførelse og datakeglethed (nul diskfiler):**  
   Da `seti.berkeley.edu/opendata/api/` returnerede `HTTP 502 Bad Gateway` / timeout under Stage 0, skiftede manifestbygningen direkte til Breakthrough Listen's åbne arkivindeks på `https://bldata.berkeley.edu/pipeline/` (`1.285` GBT-sessioner, `22.707` mål). Alle **100** mål består stråleuafhængighedskravet ($\ge 300''$) med stor margen (`min_sep = 4.015,84"` indbyrdes og `1.406,78"` til alle `500` tidligere stjerner), spænder **61 GBT L-bånd**, **38 GBT S-bånd** og **1 GBT C-bånd** (`HIP57757`), omfatter **20** stjerner på den sydlige himmelhalvkugle (`dec < 0°`), **1** ny *Gaia DR4*-exoplanetkandidat (`HIP43726` på `16,87 pc`) og **4** nye NSS-baner. Under hovedkørslen blev **85,104 GB** (`0,881 %` af `9,661 TB` rå fjerndata) strømmet direkte i RAM uden én eneste midlertidig `.h5`/`.npy`-fil på disken.

2. **2.000-forsøgs blind kalibrering (`100` rolige GBT-felter):**  
   - **Samlet 4-kanals signalgenkaldelse (`mean_4ch_recall`):** **`94,25 %`** (`G1 Gajjar Plasma = 89,00 % [356/400]`, `G2 Parabolic Dechirp = 96,75 % [387/400]`, `G3 Spectral Comb v2 = 95,75 % [383/400]`, `G4 OOK Packet Burst = 95,50 % [382/400]`).
   - **Null-støj falsk-positiv rate (`null_noise_fpr`):** **`0,00 %` (`0/400`)**.
   - **Klassisk 1-bin (`>=10σ`) komplethed:** **`0,00 %` (`0/1.600`)**.

3. **Stage 2 og inline Stage 3B BLC1-forensik (`35` triggere $\rightarrow$ `32` sikkert bevist RFI, `3` ærligt uafklarede hos `2` stjerner):**  
   Alle **35** Stage 2-triggere lå i GBT L-båndet (`9 G1, 3 G2, 0 G3, 23 G4`), mens **alle 38 GBT S-bånds-stjerner og 1 GBT C-bånds-stjerne gik 100 % fri**. Hver eneste trigger blev strømmet råt i RAM (`252` HDF5-scanninger, `10,004 GB`) og vurderet med N40-kalibrerede `0,00 %` falsk-udelukkelses-grænser:
   - **`20` (`57,1 %`)** sikkert udelukket via **`RAW_HDF5_OFF_SCAN_RFI_CONFIRMED`** (`>=10σ` direkte i B1/C1/D1 OFF-scanninger, bl.a. ved 1420 MHz HI og 1666,99 MHz OH).
   - **`8` (`22,9 %`)** sikkert udelukket via **`BLC1_F1_DRIFT_PROJECTED_OFF_RFI`** (F1 lineær ON-drift projekteret ind i B1/C1/D1 OFF op til `26,064σ`).
   - **`4` (`11,4 %`)** sikkert udelukket via **`BLC1_F2_SKY_SEPARATED_PEER_RFI`** (`HIP43726` i `AGBT16A_999_153` genfundet hos 6 nabomål fra samme session op til `16,114σ`).
   - **`3` (`8,6 %`, `2` stjerner)** bestod alle låste kontroller uden gyldig OFF-/F1-/F2-/F5-udelukkelse og bevares derfor ærligt som **`UNRESOLVED_ETI_CANDIDATE`**:
     - **`HIP43726`** (*Gaia DR4* exoplanetkandidat, `GBT_L`, `HI_1420` blok 61): `2` svage G4-triggere (`1417,9659686 MHz` ved `7,660σ ON 2nd`, OFF `3,423σ`, F1 `3,517σ`, F2-peers `5,430σ`; samt `1417,9661473 MHz` ved `7,227σ ON 2nd`, F2-peers `5,784σ`), i umiddelbar spektral forlængelse af de 7 RFI-udlukkede triggere omkring `1417,967–1417,971 MHz`.
     - **`HIP108156`** (`20,38 pc`, `GBT_L`, `HI_1420` blok 51): `1` G4-trigger (`1420,0051108 MHz` midt i det galaktiske 21 cm HI-bånd, `12,346σ ON 2nd`, rå Fixed-OFF `9,652σ` lige under `10,0σ`-kravet, F1 `5,193σ`, F2 `5,891σ`).

4. **Samlet 600-stjerners Bayesiansk øvre grænse (`k = 3`: `HIP44722`, `HIP43726`, `HIP108156`):**
   - **All-Sky `L+S+C+X` (`600` stj., `n_eff = 574,870`, `k = 3`):** Jeffreys $f_{95} = \mathbf{1,21869\,\%}$ (Uniform $1,34088\,\%$; rå `600`: Jeffreys $1,16784\,\%$ / Uniform $1,28503\,\%$).
   - **Blok-opløsning (`72.896` blokke, `n_eff = 70.081,098`, `k = 3`):** Jeffreys $f_{95} = \mathbf{0,01004\,\%}$ (Uniform $0,01106\,\%$).
   - **Sydlige Parkes (`100` stj., `n_eff = 96,787`, `k = 0`):** Jeffreys $f_{95} = \mathbf{1,95990\,\%}$ (Uniform $3,01708\,\%$).
   - **Nordlige GBT (`500` stj., `n_eff = 478,082`, `k = 3`):** Jeffreys $f_{95} = \mathbf{1,46424\,\%}$ (Uniform $1,61043\,\%$).
   - **All-Sky Exoplanetværter (`164` stj., `n_eff = 158,751`, `k = 1`):** Jeffreys $f_{95} = \mathbf{2,43507\,\%}$ (Uniform $2,93496\,\%$).

---

## 2. Kronologi og Kryptografisk Integritet

| Trin | Tidspunkt (UTC) | Bevis / Kontrolelement | Resultat |
|---|---|---|---|
| **Prospektiv blind lås** | `2026-12-07T06:09:29.114182+00:00` | `METHOD_LOCK.json` & `IMPLEMENTATION_LOCK.json` | 3/3 kerneskripter forseglet med SHA-256 (`locked_utc == sealed_utc`) |
| **Stage 0 Manifest (`bldata`)** | `2026-12-07T05:48:27.873720+00:00` | `n42_dr4_100star_fine_manifest.json` | 100 nye DR4-stjerner, 600 scans, 12.800 blokke (`8,7863 TiB`), `min_sep = 1.406,78"` vs. 500 tidl. |
| **Hovedanalyse (Stage 2 + Benchmark)** | `2026-12-07T09:00:53.568060+00:00` | `N42_ANALYZER_SUMMARY.json` | 100/100 stjerner i RAM (`85,104 GB`), `94,25 %` recall, `0,00 %` Null FPR, `35` triggere |
| **Stage 3 netværks-hotfix** | `2026-12-07T09:20:24.464764+00:00` | `IMPLEMENTATION_LOCK.json` (`d8cb04f5...`) | Kun retry-placering omkring `KeepAliveRangeFile` + RAM-slice-cache (nul tærskelændring) |
| **Stage 3B BLC1-forensik** | `2026-12-07T10:12:45.844988+00:00` | `N42_STAGE3_SUMMARY.json` | `252` rå scans (`10,004 GB`), `32` bevist RFI, `3` ærligt uafklarede (`k_total = 3`) |

Streng kronologi `locked_utc == sealed_utc < analyzer_utc < stage3_network_hotfix_sealed_utc < stage3_utc` er verificeret automatisk, og ingen `.h5`, `.hdf5`, `.npy`, `.tmp`, `checkpoints/` eller `dry_*` findes tilbage på disken.

---

## 3. Kanalvis Kalibrering & Følsomhed

| Morfologi / Kanal | Antal forsøg | N42 Detekteret | N42 Genkaldelse | Klassisk 1-bin (`>=10σ`) |
|---|---:|---:|---:|---:|
| `NULL_NOISE_FPR` (ren støj) | 400 | 0 | **0,00 %** | 0,00 % |
| `GAJJAR_PLASMA_10_350HZ` | 400 | 356 | **89,00 %** | 0,00 % |
| `FINE_CURVED_ORBITAL` | 400 | 387 | **96,75 %** | 0,00 % |
| `FINE_HARMONIC_COMB` | 400 | 383 | **95,75 %** | 0,00 % |
| `TEMPORAL_OOK_PACKET_BURST` | 400 | 382 | **95,50 %** | 0,00 % |
| **Samlet 4-kanals signalgennemsnit** | **1.600 signaler** | **1.508** | **94,25 %** | **0,00 %** |

---

## 4. Samlede Bayesianske Prævalensgrænser (`600` Stjerner)

| Kohorte | `n_raw` | `n_eff` | `k` (uafkl.) | Jeffreys $f_{95}$ (%) | Uniform $f_{95}$ (%) |
|---|---:|---:|---:|---:|---:|
| `N42_ALL_100_RAW` | 100 | 100,000 | 2 | 5,42471 | 6,10221 |
| `N42_ALL_100_EFF` | 100 | 94,250 | 2 | 5,74859 | 6,46227 |
| `N42_GBT_L_EFF` | 61 | 57,492 | 2 | 9,29588 | 10,37490 |
| `N42_GBT_S_EFF` | 38 | 35,815 | 0 | 5,18613 | 7,81499 |
| `N42_GBT_C_EFF` | 1 | 0,943 | 0 | 78,60240 | 78,60910 |
| `N42_SOUTH_DEC_NEG_EFF` (`dec < 0°`) | 20 | 18,850 | 1 | 18,95409 | 21,75869 |
| `COMBINED_NORTH_GBT_500STAR_EFF` | 500 | 478,082 | 3 | 1,46424 | 1,61043 |
| `COMBINED_SOUTH_PARKES_100STAR_EFF` | 100 | 96,787 | 0 | **1,95990** | 3,01708 |
| `COMBINED_ALLSKY_LBAND_EFF` | 225 | 211,994 | 2 | 2,58632 | 2,92619 |
| `COMBINED_ALLSKY_SBAND_EFF` | 348 | 336,714 | 1 | 1,15459 | 1,39694 |
| `COMBINED_ALLSKY_CBAND_EFF` | 22 | 21,312 | 0 | 8,52127 | 12,56395 |
| `COMBINED_ALLSKY_XBAND_EFF` | 25 | 24,250 | 0 | 7,53942 | 11,18751 |
| `COMBINED_ALLSKY_EXO_FINE_EFF` | 164 | 158,751 | 1 | 2,43507 | 2,93496 |
| `COMBINED_ALLSKY_LSCX_600STAR_RAW` | 600 | 600,000 | 3 | 1,16784 | 1,28503 |
| `COMBINED_ALLSKY_LSCX_600STAR_EFF` | **600** | **574,870** | **3** | **1,21869** | **1,34088** |
| `COMBINED_ALLSKY_72896BLOCKS_EFF` | 72.896 | 70.081,098 | 3 | **0,01004** | 0,01106 |

---

## 5. Visuelle Figurer (Alle 6 Inspiceret Enkeltvis i 300 DPI)

- `figures/fig_n42_01_allsky_600star_footprint.png` — All-sky Aitoff-kort over alle 600 fin-kanalstjerner + bånd/teleskop-fordeling.
- `figures/fig_n42_02_injection_benchmark_4ch.png` — 2.000-forsøgs blind kalibrering (`94,25 %` vs `0,00 %` klassisk & `0,00 %` Null FPR).
- `figures/fig_n42_03_stage3b_blc1_vetting_matrix.png` — Stage 3B BLC1-forensik (`20` Fixed-OFF, `8` F1-drift, `4` F2 same-session peers, `3` ærligt uafklarede).
- `figures/fig_n42_04_subgate_tail_distribution.png` — 12.800-blok-halefordeling og top-16 sub-tærskel-haler på tværs af `G1–G4`.
- `figures/fig_n42_05_prevalence_trajectory_600star.png` — Bayesiansk prævalenskurve fra `N22` (`100`) gennem `N41` (`500`) til `N42` (`600`).
- `figures/fig_n42_06_hemispheric_and_band_progress.png` — Fysisk `EIRP_min`-følsomhed (ned til `33,30 GW` for `HIP26857` på `5,79 pc`) og spektral renhed (`0,0084–0,0092 %` RFI).

---

## 6. Næste Anbefalede Radio-Spor (`N43`)

1. **Dyb BLC1-opfølgning på `HIP43726` (`1417,966 MHz`) og `HIP108156` (`1420,005 MHz`):** Kør N41-niveau 2D NCC, nabofrekvens-intermodulation og fuld GBT L-båndssessions-peer-undersøgelse på de to svage N42 G4-kandidater (særligt `1417,966 MHz` L-båndsklyngen omkring `HIP43726`, hvor `7/9` nabokanaler allerede er bevist som same-session/F1 RFI).
2. **Sydlig Parkes-ekspansion når `seti.berkeley.edu/opendata/api/` genoprettes:** Udbyg de sydlige Parkes S-båndskadenser (`100` stjerner, `k=0`) mod `125–150` sydlige stjerner.
