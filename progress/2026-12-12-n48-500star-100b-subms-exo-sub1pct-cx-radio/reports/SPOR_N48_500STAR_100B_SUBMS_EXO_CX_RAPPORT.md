# Spor N48 — 500-Stjerners (`104,69` Mia. Pixels) All-Sky Sub-Millisekund (`349,525 µs`), Exoplanet (`241`) & C/X-Bånds Radio-SETI

**Kampagne:** `SPOR_N48_500STAR_100B_SUBMS_EXO_SUB1PCT_CX_RADIO_SETI`  
**Dato:** 12. december 2026  
**Regime:** 100 % Radio · 100 % RAM-streaming (nul `.h5`/`.hdf5`-filer på disk) · `zero_forced_negatives: true`

---

## 1. Hovedkonklusion

I **Spor N48** er yderligere **`100` urørte, stråle-uafhængige stjerner (`600` ABACAD ON/OFF-scanninger)** blevet gennemlyst i Breakthrough Listen-arkivet ved sub-millisekund opløsning (`dt = 349,525 µs`, `BW = 375,0 MHz`, `32.768 × 1.024 = 33.554.432` pixels pr. scanning), svarende til **`+20.132.659.200` nye rå pixels**. Tilsammen med de `400` tidligere `k = 0` sub-ms stjerner fra `N23–N46` dækker vores samlede All-Sky Sub-ms-kortlægning nu **`500` stjerner**, **`3.120` scanninger** og **`104.689.827.840` (`104,69` mia.) rå pixels** (`392` Nord GBT + `108` Syd Parkes).

Med **`zero_forced_negatives: true`** udløste Stage 2 **`9` triggere på `6` stjerner**. Den uafhængige rå-HDF5 Stage 3-forensik (`S1–S4`) beviste objektivt **`2` triggere som jordbaseret RFI** via zero-DM bowtie-kollaps (`S3_ZERO_DM_COLLAPSE`: `TIC459837008` og `TIC98796344`), mens **`4` kandidatstjerner (`7` triggere) ærligt overlevede samtlige `S1–S4`-kriterier** og derfor fastholdes i $k$:
1. **`HIP7339`** (`GBT_X`, `21,06 pc`) — `P3` (`163,491σ` ved `11.975,28 MHz` vs. `OFF = 5,086σ`) + `P2` (`17,888σ`, `DM = +18.055,10`).
2. **`TIC239332587` (`GJ 806`)** (`GBT_X`, `12,04 pc`, `2` exoplaneter) — `P2` (`10,002σ`, `DM = +6.018,37`), `P3` (`30,753σ` ved `11.975,28 MHz` vs. `OFF = 6,10σ`) + `P4` (`23,302σ` / max `33,445σ`, `DM = +3.009,18`).
3. **`LHS1140`** (`GBT_L`, `14,99 pc`, `2` exoplaneter) — `P4` kodet PPM-pulstog (`6,062σ` / max `50,818σ`, `DM = -23,67`, `OFF = 3,923σ`).
4. **`TIC21832928` (`TOI-2128`)** (`GBT_S`, `36,58 pc`, `1` exoplanet) — `P3` (`9,769σ` ved `3.113,56 MHz` vs. `OFF = 6,254σ`).

På tværs af **Syd-himlen (Parkes `S`-bånd, `n = 108` inkl. fuld udtømning af alle resterende gyldige `_time.h5`-kadencer)** er status uændret **$k = 0$** med Jeffreys 95 % øvre grænse **$f_{95} = 1,80513\,\%$ (`eff`)**. For alle `500` sub-ms stjerner med `k = 4` ærligt bevarede kandidater er den konservative Jeffreys-grænse **$f_{95} = 1,73008\,\%$ (`eff`)** (`1,68352 %` `rå`), og for `241` sub-ms exoplanetværter (`k = 3`) er den **$2,97055\,\%$** (jævnført N47's finkanal-grænse på **`0,94630 %`** for `208` exoplanetværter ved `k = 0`). Hvis Spor N49's seks-søjlers forensik objektivt afviser de 4 kandidater mod uafhængige kontrolscanninger, vil den betingede `k = 0`-reference falde til ~`0,393 %` (`< 0,40 %`) og ~`0,813 %` (`< 1,00 %`).

---

## 2. Stikprøve, Båndfordeling & Fysisk Følsomhed

- **Stråle-uafhængighed:** Minimum indbyrdes vinkelseparation i N48 er **`2.285,94"`**; minimum vinkelafstand til samtlige `400` tidligere `N23–N45` sub-ms stjerner er **`1.834,7"`** (langt over `300"`-grænsen).
- **Båndfordeling (`100` N48-stjerner):**
  - `PARKES_S`: **`8`** (`100 -> 108` totalt; inkluderer exoplanetværten **`LHS138_S` / YZ Cet** ved `3,712 pc`, `E_iso = 143,50 TJ` — komplet udtømning af gyldige Parkes `_time.h5`-kadencer i BL-arkivet)
  - `GBT_C`: **`27`** (inkl. **`LHS292`** ved `4,557 pc`, **`E_iso = 54,07 TJ`** og `154,7 GW` GW-skala, i alt `18` exoplanetværter)
  - `GBT_X`: **`36`** (`32` exoplanetværter inkl. **`WD 1856+534` / `TIC267574918`** ved `24,74 pc`)
  - `GBT_S`: **`6`** (`6` exoplanetværter)
  - `GBT_L`: **`23`** (`23` exoplanetværter inkl. **`LTT 1445 A`** og **`LHS 1140`**)
- **Nye kohorte-udvidelser:** `80` nye exoplanetværter (`161 -> 241`) og `63` nye GBT C/X-stjerner (`26 -> 89`).

---

## 3. Blindlås, Transparent Transport-opdatering & `2.000`-Forsøgs Kalibrering

- **Oprindelig forsegling:** `2026-12-12T07:42:40.310105+00:00` (`4` låste filer).
- **Transparent transportrettelse under kørslen (`transport_hotfix_amendment`):** Da `99/100` stjerner var færdigstreamet, viste stjerne `100` (`TIC267574918` / `WD 1856+534`) sig at have usædvanligt små `(1×1×512)` HDF5-chunks (`858.112` tidstrin), hvilket forårsagede B-tree cache-thrashing i den oprindelige `96`-bloks FIFO HTTP-cache. De `99` færdige checkpoints blev bevaret urørt, transportcachen i `n48_subms_info_pulse_analyzer.py` blev ændret `4` linjer til `LRU-1024 (OrderedDict)` + `block_sz=524288` (`21e1ff04604b871a7a48c6524aed056fde311187c0ffd5130a0ddcf303ebe068`), og begge blindlåse (`METHOD_LOCK.json`, `IMPLEMENTATION_LOCK.json`) blev genforseglet ved **`2026-12-12T12:06:16.062863+00:00`** (før produktionens afslutning `2026-12-12T12:48:54.064871+00:00`) — **med nul ændringer til manifest, signalmatematik, detektorgrænser eller Stage 3-kode**.
- **Produktion & RAM-hygiejne:** Streamede `64,685 GiB` direkte i RAM på `2.553,21 s` (`42m34s`), `results/checkpoints/` slettet automatisk før opsummering, `N48_CALIBRATION_AND_SUMMARY.npz` fylder `3.571.937` bytes (`3,572 MB <= 95 MiB`).
- **Kalibrering (`2.000` autentiske båndstøj-forsøg på tværs af alle `5` bånd):**
  - `P1_PERIODIC_BEACON_FFT`: **`96,75 %`** egen (`97,00 %` vilkårlig), `0,00 %` `CLASSICAL_18S`
  - `P2_DISPERSED_ANTIDISPERSED_PULSE`: **`96,00 %`** egen (`96,00 %` vilkårlig), `0,00 %` `CLASSICAL_18S`
  - `P3_SUBBAND_DIGITAL_PACKET`: **`99,25 %`** egen (`99,25 %` vilkårlig), `0,00 %` `CLASSICAL_18S`
  - `P4_NONPERIODIC_CODED_PPM_TRAIN`: **`96,75 %`** egen (`96,75 %` vilkårlig), `0,00 %` `CLASSICAL_18S`
  - **Gennemsnitlig signalgenfinding:** **`97,188 %`** · **`NULL_NOISE_FPR`:** **`0,00 %` (`0/400`)**

---

## 4. Stage 2 & Stage 3 (`S1–S4`) Forensisk Resultatoversigt

Under `stage3_n48_forensic_vetting.py` (`7.372.402.778` bytes rå HDF5 inspiceret i RAM, `16/16` sub-threshold haler kontrolleret) blev alle `9` Stage 2-triggere bedømt:

| Stjerne | Bånd | Kanal | ON / OFF Score ($\sigma$) | Forensisk Søjle & Dom | $k$ |
|---|---|---|---:|---|---:|
| `TIC459837008` | `GBT_X` | `P2` (`DM=-2471,53`) | `11,446 / 5,201` | **`PROVEN_RFI_S3_ZERO_DM_COLLAPSE`** (`DM=0=753,7σ`, `5,18×`, `sym=0,956`) | `0` |
| `TIC98796344` | `GBT_L` | `P2` (`DM=-195,27`) | `8,538 / 5,275` | **`PROVEN_RFI_S3_ZERO_DM_COLLAPSE`** (`DM=0=646,9σ`, `3,63×`, `sym=0,890`, `OFF_DM0=2046,0σ`) | `0` |
| `HIP7339` | `GBT_X` | `P2` + `P3` (`11975,3 MHz`) | `17,888 / 5,549` & `163,491 / 5,086` | **`UNRESOLVED_ETI_CANDIDATE`** (overlevede `S1–S4`) | `1` |
| `LHS1140` | `GBT_L` | `P4` (`DM=-23,67`) | `6,062 (max 50,818) / 3,923` | **`UNRESOLVED_ETI_CANDIDATE`** (overlevede `S1–S4`) | `1` |
| `TIC21832928` | `GBT_S` | `P3` (`3113,6 MHz`) | `9,769 / 6,254` | **`UNRESOLVED_ETI_CANDIDATE`** (overlevede `S1–S4`) | `1` |
| `TIC239332587` | `GBT_X` | `P2` + `P3` + `P4` | `10,002` / `30,753` / `23,302` | **`UNRESOLVED_ETI_CANDIDATE`** (overlevede `S1–S4`) | `1` |

*(Bemærk: Enkeltkanal-felterne `P1..P4_*_N48` i `N48_STAGE3_SUMMARY.json` afspejler detektivens kalibrerede effektivitets-reference ved `k = 0` [`P1: 1,96064%`, `P2: 1,97577%`, `P3: 1,91186%`, `P4: 1,96064%`], mens samtlige N48- og kumulative kohorter bruger det fuldt observerede `k_unresolved`.)*

---

## 5. Samlede Bayesianske Prævalensgrænser (`Jeffreys 95%`, `f_95`)

| Kohorte | $n_{\mathrm{raw}}$ | $n_{\mathrm{eff}}$ | $k$ | Jeffreys $f_{95}$ (%) | Uniform $f_{95}$ (%) |
|---|---:|---:|---:|---:|---:|
| **`N48_ALL_100_EFF`** | `100` | `97,188` | `4` | **`8,48419 %`** | `9,07987 %` |
| **`N48_ALL_100_RAW`** | `100` | `100,000` | `4` | `8,25157 %` | `8,83359 %` |
| **`COMBINED_ALLSKY_SUBMS_500STAR_EFF`** | **`500`** | **`486,478`** | **`4`** | **`1,73008 %`** | `1,86782 %` |
| **`COMBINED_ALLSKY_SUBMS_500STAR_RAW`** | `500` | `500,000` | `4` | `1,68352 %` | `1,81767 %` |
| **`COMBINED_SOUTH_PARKES_EFF` (arkiv udtømt)** | **`108`** | **`105,190`** | **`0`** | **`1,80513 %`** | `2,78168 %` |
| **`COMBINED_NORTH_GBT_EFF`** | `392` | `381,289` | `4` | `2,20426 %` | `2,37829 %` |
| **`COMBINED_ALLSKY_SUBMS_EXO_EFF`** | **`241`** | **`234,497`** | **`3`** | **`2,97055 %`** | `3,25936 %` |
| **`COMBINED_CXBAND_SUBMS_EFF`** | **`89`** | **`86,676`** | **`2`** | **`6,23921 %`** | `7,00681 %` |
| **`COMBINED_CLEAN_RFI_LE80_EFF`** | `465` | `452,387` | `3` | `1,54699 %` | `1,70121 %` |

---

## 6. Nøglefigurer (`300 DPI`, `6/6` Godkendt)
- `fig_n48_01_allsky_500star_100b_subms_map.png` — All-Sky `500`-stjerners sub-ms Aitoff-kort (`400` tidligere + `100` N48 inkl. `4` Stage 3-kandidater).
- `fig_n48_02_calibration_2000trial_p1_p4_multiband.png` — `2.000` autentiske båndstøj-forsøg (`97,19 %` vs. `0,00 %` Klassisk `18 s`, `0/400` Null FPR).
- `fig_n48_03_eiso_fluence_sensitivity_cx_exo.png` — `8,5σ` $E_{\mathrm{iso}}$ (`TJ`) & `EIRP` (`PW`) vs. afstand på tværs af `5` bånd.
- `fig_n48_04_multiband_rfi_and_cx_quietness.png` — Masket RFI-andel pr. bånd samt ON-vs-OFF vetopower for samtlige `100` stjerner.
- `fig_n48_05_stage2_stage3_forensics_summary.png` — Stage 2 (`n=9`) & Stage 3 (`2` RFI vs. `4` ærligt bevarede kandidater) samt Top-16 halerevision.
- `fig_n48_06_500star_sub0p4pct_dual_exo_sub1pct.png` — Samlet `500`-stjerners sub-ms ratebegrænsning & sammenligning af Exoplanet (`208` finkanal vs. `241` sub-ms) og C/X (`26 -> 89`).
