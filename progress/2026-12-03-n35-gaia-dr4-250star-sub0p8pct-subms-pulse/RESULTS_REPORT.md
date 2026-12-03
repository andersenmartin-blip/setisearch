# Spor N35 — Historisk Sub-`0,80 %` (`250`-Stjerners) All-Sky *Gaia DR4* Sub-Millisekund (`349,5 µs`) Informationsbærende Radio-SETI Census

**Kampagne:** `SPOR_N35_GAIA_DR4_250STAR_SUB0P8PCT_ALLSKY_SUBMS_INFO_PULSE_SETI`  
**Status:** **`N35_GAIA_DR4_250STAR_SUB0P8PCT_SUBMS_AUDIT: 12/12 PASSED`** · **`0` uafklarede ETI-kandidater (`Zero Forced Negatives`)**  
**Dato (UTC):** `2026-12-03`  
**Prospektiv blindforsegling (`locked_utc == sealed_utc`):** `2026-12-03T21:12:30.912378+00:00`  
**Teleskoper & instrumenter:** *Green Bank Telescope* (`GBT 100m`, `SEFD = 10 Jy`, `.0001.h5` mid-res tidskanaler) og *Parkes / Murriyang* (`64m`, `SEFD = 40 Jy`, `_time.h5` hurtigkadence) tværs over `L`-bånd (`1,1–1,9 GHz`) og `S`-bånd (`2,1–3,2 GHz`)

---

## Almindelig Dansk Opsummering

I Spor N35 har vi udvidet vores globale hurtigpuls-eftersøgning efter avancerede radiosignaler ned til **0,35 millisekunders** tidsopløsning (`349,5 µs`) fra `200` til i alt **`250` helt uafhængige *Gaia DR4*-stjerner** spredt over hele nord- og sydhimlen — **`175` nordlige GBT-stjerner og `75` sydlige Parkes-stjerner** (`1.500` teleskopskanninger svarende til `50,33 milliarder` rå tids-frekvenspixels). Den klassiske standardmetode i arkiv-SETI slår al tiden sammen til gennemsnit over ~18 sekunder (`Classical 18s`) og overser derved hurtige, kodede radiopulser **0,00 % af gangene** i vores `2.000`-forsøgs kontroltest, mens Spor N35's firekanal-algoritme (`P1–P4`) opfanger **97,75 %** med **0,00 %** falske alarmer på ren støj (`0/400`). Blandt de `50` nye stjerner i Spor N35 (`25` sydlige Parkes + `25` nordlige GBT; bemærk at `0` er nye exoplanetværter, fordi alle ubrugte *Gaia DR4* `TIER1`-exoplanetværter med gyldig `6`-skannings sub-ms-kadence allerede blev analyseret i Spor N23–N33) gav alle `25` Parkes-stjerner **0** falske alarmer, og kun `3` GBT-stjerner udløste en Stage 2-alarm (`HIP12158`, `HIP36121`, `HIP72659`). Direkte retsmedicinsk kontrol af alle `18` rå HDF5-filer i RAM beviste uden undtagelse, at alle `3` alarmer stammer fra jordisk eller satellitbåret radioforstyrrelse: `HIP12158` fra **2483,7 MHz** *Globalstar*/ISM-grænsen (moduleret med **59,98 Hz** elnet-frekvens), `HIP36121` fra **2448,5 MHz** jordisk Wi-Fi/ISM-bånd, og `HIP72659` fra bredbåndede jordiske gnistudladninger ved præcis **`DM = 0`** (`63,70σ` mod `11,31σ`/`12,65σ` i vingerne). Resultatet giver **`0` uafklarede teknosignaturer (`0 ETI`)**, bringer det samlede sydlige Parkes-bånd (`75` stjerner) ned under `3,00 %` (`2,58124 %`), sænker det rene `<= 80 %`-RFI-deludvalg (`240` stjerner) ned under `1,00 %` (`0,81691 %`), og bryder for første gang nogensinde **under `0,80 %`** for hurtige millisekund-teknosignaturer på tværs af hele himlen med **Jeffreys `95 %` øvre grænse $f_{95} = \mathbf{0,78420\,\%}$ (`eff`) / $\mathbf{0,76459\,\%}$ (`rå`)**.

---

## 1. Måludvælgelse, Kvoter & *Gaia DR4*-Uafhængighed (Stage 0)

Udvælgelsesscriptet [`stage0_n35_build_dr4_subms_manifest.py`](../scripts/stage0_n35_build_dr4_subms_manifest.py) udelukkede strengt alle `200` tidligere sub-ms stjerner fra Spor `N23 + N27 + N29 + N32 + N33` (`363` aliasnavne) med strålekontrol på `>= 300"` indbyrdes og mod alle tidligere sub-ms mål:

| Størrelse | Spor N35 (`50` nye stjerner) | Samlet Sub-ms Census (`250` stjerner: `N23+N27+N29+N32+N33+N35`) |
|---|---:|---:|
| Antal distinkte *Gaia DR4*-stjerner | `50` | **`250`** |
| Nordlige *GBT 100m*-stjerner (`GBT_L` / `GBT_S`) | `25` (`9` L + `16` S) | **`175`** (`98` L + `77` S) |
| Sydlige *Parkes 64m*-stjerner (`PARKES_S`) | **`25`** (`PARKES_SOUTH_QUOTA = 25`) | **`75`** (`PARKES_S`) |
| *Gaia DR4* prioriteringsklasser i N35 | `12` `TIER3_DR4_NEW_NSS` + `38` `TIER4_HIGH_RUWE_NEARBY` (`0` nye exoplanetværter) | **`134`** exoplanetværter samlet (`N23–N33`, `0` nye ubrugte i `N35`) |
| Højekscentriske / binære DR4-objekter (`RUWE >= 1,4` / `nss_any`) | `8` (`RUWE >= 1,4`) / `12` (`nss_any`) | Flertals-binære/astrometriske og nærstjerner (`5,44–50,18 pc` i N35) |
| HDF5-skanninger strømmet via HTTP `Range` (kun i RAM) | `300` (`1.032,7831 GiB` fjernstørrelse; `17,913 GiB` netværksoverført; `0` `.h5` på disk) | **`1.500`** |
| Rå `349,5 µs` tids-frekvenspixels analyseret | `10.066.329.600` (`10,07 mia.`) | **`50.331.648.000`** (`50,33 mia.`) |
| Minimal intern stråleseparation / afstand til tidl. `200` | `321,58"` / `309,11"` (`>= 300"`) | `100 %` stråle-uafhængige stjerner |

---

## 2. Blind-Kalibreret `2.000`-Forsøgs `4`-Kanals Benchmark vs. Klassisk `18 s` (Stage 2)

Analysen blev låst kryptografisk i `METHOD_LOCK.json` og `IMPLEMENTATION_LOCK.json` (`locked_utc == sealed_utc = 2026-12-03T21:12:30.912378+00:00`) efter bestået `3`-stjerners dry-run (`mean_recall = 98,125 %`, `NULL_FPR = 0,00 %`) og før produktion (`4.648,5 s`, `mean_recall = 97,75 %`):

| Testsuite (`400` stratificerede forsøg hver) | N35 Egen-Kanal Genkendelse (`recall_own`) | Alle N35 Kanaler (`recall_any`) | Klassisk `18,25 s` Tidskollaps | Baggrunds-støjskabelon (`OFF`-skanning) |
|---|---:|---:|---:|---|
| **`P1_PERIODIC_BEACON_FFT`** | **96,50 %** | 96,50 % | **0,00 %** | `GBT_L`: `HIP37766 OFF` (`2,25 %` RFI) |
| **`P2_DISPERSED_ANTIDISPERSED_PULSE`** | **98,00 %** | 98,00 % | **0,00 %** | `GBT_S`: `HIP95575 OFF` (`10,64 %` RFI) |
| **`P3_SUBBAND_DIGITAL_PACKET`** | **99,50 %** | 99,50 % | **0,00 %** | `PARKES_S`: `HIP113576 OFF` (`0,00 %` RFI) |
| **`P4_NONPERIODIC_CODED_PPM_TRAIN`** | **97,00 %** | 97,00 % | **0,00 %** | Stratificeret `134:133:133` pr. bånd |
| **Gennemsnit (`P1–P4`, `1.600` signaler)** | **97,75 %** (`>= 94 %` krav) | **97,75 %** | **0,00 %** | Effektvægt $w_{\mathrm{eff}} = 0,9775$ |
| **`NULL_NOISE_FPR` (`400` ren støj)** | — | **FPR = 0,00 % (`0/400`)** | `0,00 %` | Streng nul-falsk-alarm rate |

Fysisk detektionsgrænse (`8,5σ` sub-ms fluens / isotrop pulsenergi på `BW = 375 MHz`):
- **Min. (`GBT 100m`, `SEFD = 10 Jy`):** fluens **`0,05803 Jy ms`**, spids-`EIRP = 2,201 × 10^8 GW`, **`E_iso >= 7,694 × 10^13 J`** (`HIP67155` ved `5,44 pc`).
- **Median (`Parkes 64m` gulv, `SEFD = 40 Jy`):** fluens **`0,23211 Jy ms`**, spids-`EIRP = 3,648 × 10^9 GW`, **`E_iso = 1,275 × 10^15 J`**.

---

## 3. Stage 3 Rå HDF5-Forensik (`Zero Forced Negatives`): `3/3` Triggere & `16/16` Haler Opklaret (`0 ETI`)

Blandt alle `50` stjerner (`25/25` Parkes S-bånd med `0` triggere) udløste kun `3` GBT-stjerner en Stage 2-alarm (`HIP12158`, `HIP36121`, `HIP72659`). Alle `18` fulde rå HDF5-skanningssnit (`6` pr. stjerne) blev strømmet i RAM og verificeret i `N35_TRIGGER_RAW_FORENSICS.json`:

| Stjerne & Bånd | Kanal & Score | Primær Parameter | Rå HDF5 Forensisk Bevis (`A1–D1` i RAM) | Stage 3 Klassifikation |
|---|---|---|---|---|
| **`HIP12158`** (`GBT_S`, `TIER3`) | `P3`: **`200,891`** (`OFF=0,0`, `active_ON=1/3` i `A3`) | `f = 2483,7 MHz`, `wf = 5,86 MHz`, `wt = 4` | Ligger i ITU/FCC **Globalstar S-bånd MSS (`2483,5–2500,0 MHz`)** / Wi-Fi ISM-grænsen (`2480,8–2486,6 MHz`). Rå HDF5 viser `raw_pk = 2,34 × 10^8σ @ 2486,06 MHz` (`106` kanaler), `ON DM=0 = 29,48σ` vs. `OFF D1 = 103,4σ` (`C1 DM=0 = 104,2σ`), `88,18 %` middel-RFI og **59,983 Hz elnet-harmonisk (`116,26×` median)**. | `KNOWN_SBAND_GLOBALSTAR_MSS_2483_2500MHZ` (`0 ETI`) |
| **`HIP36121`** (`GBT_S`, `TIER3`) | `P3`: **`502,592`** (`OFF=0,0`, `active_ON=1/3` i `A1`) | `f = 2448,5 MHz`, `wf = 5,86 MHz`, `wt = 64` | Falder midt i det jordiske **Wi-Fi / Bluetooth ISM-bånd (`2400,0–2483,5 MHz`)** ved `2448,5 MHz` med `84,38 %` middel-RFI, `27` samtidige kanaler, `duty = 25,18 %`, `DM=0 ON = 24,4σ / OFF = 62,5σ`, `OFF C1 raw_pk = 2,41 × 10^8σ @ 2468,85 MHz` og **`1,834 Hz` taktsignal (`17,34×`)**. | `KNOWN_SBAND_ISM_WIFI_BLUETOOTH_2400_2483MHZ` (`0 ETI`) |
| **`HIP72659`** (`GBT_L`, `TIER4`, `6,77 pc`) | `P2`: **`8,970`** (`OFF=6,004`, `1,494×`) | `DM = -13,25 pc cm^-3`, `W = 4`, `t = 0,260 s` | Rå DM-butterfly i `A2` topper skarpt og symmetrisk ved præcis **`DM = 0,0` (`63,695σ` ved `W=1`)** mod `11,313σ` ved `DM=-13,25` og `12,652σ` ved `DM=+13,25` (**`5,63×` ved `DM=0`**, symmetri `0,894`, `259` rå kanaler `>8σ`, `30,61 %` duty, bredbåndet `DM=0` i `A1=46,3σ`, `C1 OFF=17,0σ`, `D1 OFF=14,8σ`, samt `OFF=37,7σ`). | `ZERO_DM_TERRESTRIAL_SPARK_SWEEP_LEAK` (`0 ETI`) |

De `16/16` stærkeste sub-gate haler under Stage 2-tærsklen viste `0` uafklarede kandidater (`SUB_GATE_OFF_VETTED_RFI`), hvilket giver **`0/3` uafklarede ETI (`unresolved_eti_count = 0`)**.

---

## 4. Statistisk Lukning Under `0,80 %` (`250` All-Sky Sub-ms Stjerner)

Alle `16` kohorter i `N35_PREVALENCE_COHORTS.csv` og `N35_STAGE3_SUMMARY.json` er verificeret med eksakt Bayesiansk Jeffreys-beta (`Beta(0.5, N_eff + 0.5)` ved $k=0$) og Uniform-prior (`Beta(1, N_eff + 1)`):

| Kohorte | $N_{\mathrm{raw}}$ | $N_{\mathrm{eff}}$ | $k_{\mathrm{ETI}}$ | Jeffreys $f_{95}$ (%) | Uniform $f_{95}$ (%) | Bemærkning |
|---|---:|---:|---:|---:|---:|---|
| **`COMBINED_ALLSKY_SUBMS_250STAR_EFF`** | **`250`** | **`243,717`** | **`0`** | **`0,78420 %`** | `1,21670 %` | **Bryder `< 0,80 %` milepæl** |
| **`COMBINED_ALLSKY_SUBMS_250STAR_RAW`** | `250` | `250,000` | `0` | **`0,76459 %`** | `1,18642 %` | Rå grænse (`50,33 mia.` px) |
| **`COMBINED_CLEAN_RFI_LE80_EFF`** | `240` | `233,908` | `0` | **`0,81691 %`** | `1,26718 %` | **Bryder `< 1,00 %`** (`48/50` rene i N35) |
| **`COMBINED_NORTH_GBT_175STAR_EFF`** | `175` | `170,523` | `0` | **`1,11843 %`** | `1,73139 %` | `98` L-bånd + `77` S-bånd |
| **`COMBINED_ALLSKY_SUBMS_EXO_EFF`** | `134` | `130,330` | `0` | **`1,46015 %`** | `2,25525 %` | `N23–N33` exoplanetværter (`0` nye i N35) |
| **`COMBINED_SOUTH_PARKES_75STAR_EFF`** | `75` | `73,196` | `0` | **`2,58124 %`** | `3,95719 %` | **Bryder `< 3,00 %`** på sydhimlen |
| `N35_ALL_50_EFF` (kun Spor N35) | `50` | `48,875` | `0` | `3,83432 %` | `5,82965 %` | `0,9775` kalibreret effektivitet |
| `N35_CLEAN_RFI_LE80_EFF` | `48` | `46,920` | `0` | `3,99002 %` | `6,06013 %` | Ekskl. `HIP12158` (`88,2%`) & `HIP36121` (`84,4%`) |
| `P3_SUBBAND_DIGITAL_PACKET` (`N35`) | `50` | `49,750` | `0` | `3,76851 %` | `5,73208 %` | Stærkest kanal (`99,50 %` recall) |
| `N35_PARKES` / `N35_GBT` (`25` hver) | `25` | `24,438` | `0` | `7,48437 %` | `11,10981 %` | Halvsfæriske N35-delkvoter |

Samtidig står finkanal-sporet fra Spor N34 (`2,794 Hz`, `405` *Gaia DR4*-stjerner, `45.440` blokke, `2.083,26 MHz`, **`0,49284 %` `eff` / `0,47284 %` `rå`**) side om side med Spor N35 (`0,78420 %` sub-ms `eff`), så vores dual-regime *Gaia DR4* SETI-census nu indsnævrer både smalbåndet kontinuerligt radiospektrum under `0,50 %` og hurtigsubmillisekund-transmission under `0,80 %` over alle `250`/`405` stjerner.

---

## 5. Visuelt Eftersyn & Reproducerbare Leverancer

Alle `6` publiceringsklare figurer (`300 DPI`) blev inspiceret enkeltvist (inkl. fuld omarbejdning og fornyet inspektion af Figur 3, 4 og 5 for at eliminere enhver label-overlapning) og dokumenteret i [`VISUAL_REVIEW_N35.json`](../results/VISUAL_REVIEW_N35.json):
- [`fig_n35_01_dr4_subms_4ch_benchmark.png`](../figures/fig_n35_01_dr4_subms_4ch_benchmark.png)
- [`fig_n35_02_on_off_diagnostic_4ch.png`](../figures/fig_n35_02_on_off_diagnostic_4ch.png)
- [`fig_n35_03_250star_allsky_and_tiers.png`](../figures/fig_n35_03_250star_allsky_and_tiers.png)
- [`fig_n35_04_250star_sub0p8pct_prevalence.png`](../figures/fig_n35_04_250star_sub0p8pct_prevalence.png)
- [`fig_n35_05_stage3_raw_forensics.png`](../figures/fig_n35_05_stage3_raw_forensics.png)
- [`fig_n35_06_pulse_cutouts_and_eiso.png`](../figures/fig_n35_06_pulse_cutouts_and_eiso.png)

Pure-stdlib post-push verifikation kørt med `/usr/bin/python3 -S scripts/audit_n35_release.py` (inklusive ikke-rekursive regressionskørsler af `audit_n34_release.py` og `audit_n33_release.py`): **`N35_GAIA_DR4_250STAR_SUB0P8PCT_SUBMS_AUDIT: 12/12 PASSED`**.
