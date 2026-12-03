# Spor N33: Historisk Sub-`1,00 %` `200`-Stjerners *Gaia DR4* All-Sky Sub-Millisekund (`dt = 349,525 µs`, `BW = 375 MHz`) Radio-SETI-Census — Dobbelt-Regime All-Sky Lukning

**Kampagne-ID:** `SPOR_N33_GAIA_DR4_200STAR_SUB1PCT_ALLSKY_SUBMS_INFO_PULSE_SETI`  
**Afsluttet (UTC):** `2026-12-03T13:18:44Z`  
**Forbindelse til tidligere spor:** Udvider `N23 (50) + N27 (25) + N29 (25) + N32 (50) = 150` stjerner med **`50` helt urørte, stråle-uafhængige *Gaia DR4*-stjerner** (`12` GBT L + `28` GBT S + `10` Parkes S; `300` nye skanninger, `10.066.329.600` nye pixels) til en komplet **`200`-stjerners all-sky sub-millisekund-census (`150` GBT Nord + `50` Parkes Syd, `1.200` HDF5-skanninger, `40.265.318.400` / `> 40,27 mia.` rå pixels)**.  
**Hovedresultat:** **`0` uafklarede ETI-signaler (`k = 0`)** tværs over alle **`3/3`** Stage 2-triggere (`16/16` sub-gate-haler) ved **`97,062 %` gennemsnitlig signal-recall** (`0,00 %` Null-FPR på `400` forsøg; `0,00 %` klassisk `18,25 s`). Sammen med finkanal-sporet (`N31`: `305` stjerner på **`0,65435 %`**) bryder hele sub-ms-sporet nu **under `1,00 %` (`SUB-1,00 %`)** med **Jeffreys $f_{95} = \mathbf{0,97969\,\%}$** (`n_eff = 194,842`, `Uniform = 1,51803 %`; rå `N = 200`: Jeffreys `0,95458 %`). Det markerer fuld **Dobbelt-Regime Sub-1% All-Sky Lukning** i både smalbånds-/finkanal- og bredbånds sub-millisekund-SETI.

---

## 1. Resumé & Dobbelt-Regime Sub-1% Gennembrud

| Forskningsspor / Kohorte | `N_raw` | `N_eff` | Skanninger / Datapunkter | `k` | Jeffreys `f_95` (%) | Uniform `f_95` (%) |
| --- | --- | --- | --- | --- | --- | --- |
| **Spor N33 (nye *Gaia DR4* sub-ms)** | `50` | `48,531` | `300` skanninger / `10,07 mia.` px | `0` | `3,86083 %` | `5,86893 %` |
| **Forenet Nord GBT Sub-ms** | `150` | `146,085` | `900` skanninger | `0` | **`1,30398 %`** | `2,01614 %` |
| **Forenet Syd Parkes Sub-ms** | `50` | `48,758` | `300` skanninger | `0` | **`3,84328 %`** | `5,84293 %` |
| **Forenet Sub-ms Exoplanetværter** | `134` | `130,330` | — | `0` | **`1,46015 %`** | `2,25526 %` |
| **Ren `<= 80 %` RFI Følsomhedskohorte** | `192` | `186,988` | (`49/50` rene i N33) | `0` | `1,02058 %` | `1,58095 %` |
| **`COMBINED_ALLSKY_SUBMS_200STAR_RAW`** | **`200`** | `200,000` | `1.200` skanninger / **`40,27 mia.` px** | **`0`** | **`0,95458 %`** | `1,47936 %` |
| **`COMBINED_ALLSKY_SUBMS_200STAR_EFF`** | **`200`** | **`194,842`** | **`1.200` skanninger / `40,27 mia.` px** | **`0`** | **`0,97969 %` (`< 1,00 %`)** | **`1,51803 %`** |
| *Reference: Finkanal All-Sky (`N31`)* | *`305`* | *`292,323`* | *`1.830` skanninger / `32.640` blokke* | *`0`* | ***`0,65435 %` (`< 0,70 %`)*** | *`1,01611 %`* |

---

## 2. Prospektiv Forsegling & Måludvælgelse (Stage 0)

Før fuldproduktionen af de `50` stjerner blev alle `3` centrale filer prospektivt forseglet med identiske tidsstempler i `METHOD_LOCK.json` og `IMPLEMENTATION_LOCK.json` (`2026-12-03T11:28:00.757740+00:00`) efter bestået `3`-stjerners `--dry-run` benchmark (`mean_recall = 97,19 %`, `NULL_FPR = 0,00 %`):

- `stage0_n33_build_dr4_subms_manifest.py` (`sha256: c71a9b6611da53bc68e41cab94b1872bdeee5154c4f5a84e7a63a23fd5074254`, `37.406 B`)
- `n33_dr4_subms_info_pulse_analyzer.py` (`sha256: 3e72ef628c483897077cd1457757a33ff2d331080bd052b141d09b948c9a39e4`, `59.893 B`)
- `n33_dr4_50star_subms_manifest.json` (`sha256: 9a21e3c3913e2ef635c9805edf5e719566f008d9ec1cbdd506cdf82d047da23a`, `243.063 B`)

Alle `50` nye stjerner er stråle-uafhængige af både hinanden (`min_beam_separation_arcsec = 2.386,6"`) og alle `150` tidligere sub-ms-stjerner (`min_sep_from_prior_150_arcsec = 2.091,8"`): **`27` exoplanetværter** (`TIER1_EXOPLANET_HOST`), **`13` *Gaia DR4* nye `NSS`-banestjerner** (`TIER3_DR4_NEW_NSS`) og **`10` sydlige *Parkes* `64m` S-bånds mål** mellem `8,60 pc` og `12,35 pc` (`TIER4_HIGH_RUWE_NEARBY`, plus `9` `RUWE >= 1,4` samlet i N33).

![Spor N33 All-Sky Kort & Fordeling](../figures/fig_n33_03_200star_allsky_and_tiers.png)

---

## 3. 2.000-Forsøgs Stratificeret Injektions-Benchmark

Alle `300` skanninger (`572,05 GiB` fjernfiler) blev strømmet direkte via HTTP `Range` i RAM (`10,669 GiB` overført; **`53,62×` reduktion**, `0` `.h5`/`.npy` på disk). De `2.000` stratificerede forsøg kørte på rene støjskabeloner tværs over alle tre bånd (`GBT_L: HIP85365 OFF` `RFI=1,37 %`, `GBT_S: HIP91973 OFF` `RFI=9,77 %`, `PARKES_S: HIP1599 OFF` `RFI=0,00 %`):

| Kanal / Suite | Forsøg (`N`) | N33 Recall / FPR (`%`) | Klassisk `18,25 s` (`%`) |
| --- | --- | --- | --- |
| `P1_PERIODIC_BEACON_FFT` | `400` | **`97,00 %`** | `0,00 %` |
| `P2_DISPERSED_ANTIDISPERSED_PULSE` | `400` | **`97,00 %`** | `0,00 %` |
| `P3_SUBBAND_DIGITAL_PACKET` | `400` | **`100,00 %`** | `0,00 %` |
| `P4_NONPERIODIC_CODED_PPM_TRAIN` | `400` | **`94,25 %`** | `0,00 %` |
| **Gennemsnitlig signal-recall** | `1.600` | **`97,062 %`** | `0,00 %` |
| `NULL_NOISE_FPR` | `400` | **`0,00 %` (`0/400`)** | `0,00 %` |

![Spor N33 Benchmark](../figures/fig_n33_01_dr4_subms_4ch_benchmark.png)

---

## 4. Stage 2 & Stage 3 Zero-Forced-Negatives Rå HDF5-Forensik (`3/3 -> 0 ETI`)

Samtlige `3` rå Stage 2-triggere (`18` rå skanningsskiver) samt `16` top sub-gate-haler blev efterprøvet live direkte på de rå HDF5-spektrogrammer:

1. **`HIP13389` (`PARKES_S`, `P3`, `25,66σ`, `OFF=5,48σ`, `f=2770,1 MHz` i `S2`):** Enkelt-skanning (`1/3 ON`) smalbåndsradar i ACMA's allokerede luftrumsradar-bånd `[2700,0–2900,0 MHz]` (`DM=0 ON=41,0σ / OFF=12,2σ`, `FFT=1.359,88 Hz @ 4,0× med`) $\rightarrow$ **`KNOWN_SBAND_RADAR_AERONAUTICAL_ASR_MET_2700_2900MHZ` (`0` ETI)**.
2. **`HIP15330` (`PARKES_S`, `P3`, `36,75σ`, `OFF=4,93σ`, `f=3039,7 MHz` i `S1`):** Enkelt-skanning (`1/3 ON`) i ACMA's maritime/aeronautiske radarbånd `[2900,0–3100,0 MHz]` (`DM=0 ON=4,4σ / OFF=31,6σ`, `FFT=2,36 Hz @ 21,1× med`) $\rightarrow$ **`KNOWN_SBAND_RADAR_MARITIME_AERONAUTICAL_2900_3100MHZ` (`0` ETI)**.
3. **`HIP74981` (`GBT_L`, `P2`, `39,53σ`, `OFF=6,29σ`, `DM=+6,63 pc cm^-3`, `W=16` ved `t=6,749 s` i `A3`):** Udløste et selvstændigt plan-stop og rå HDF5 sub-bånds-dissektion. Denne afslørede et lærebogseksempel på et **Eatough Zero-DM Negativt-Dropout Inversions-Artefakt (`ZERO_DM_NEGATIVE_DROPOUT_ZDM_INVERSION_ARTIFACT`)**:
   - På tidspunktet `t = 6,749 s` i `A3` ligger det **rå (pre-ZDM) signal samlet negativt (`raw_mean_at_zdm_peak = -1,525σ`)** tværs over de `58` gyldige subbånd: `7` ud af `8` subbånd er ren `0,00 ± 0,15σ`-støj, mens **kun ét enkelt Iridium-bånd centreret ved `1624,69 MHz` udviser et `-12,803σ` negativt modtager-/højpas-dropout** lige ved siden af en `54,45σ` Iridium-burst (`11,089 Hz`, `49,4×` FFT-median; også til stede i OFF-skanningerne `B1=44,2×` og `D1=39,3×`).
   - Når Eatough Zero-DM-subtraktionen (`_make_zdm_clean`) trækker kanal-middelværdien fra ved hver tidsprøve, inverteres dette `-1,525σ` negative dropout til `+1,525σ` positivt kunstigt signal samtidig i alle `58` bånd, hvilket skaber en **fuldstændig symmetrisk post-ZDM `W=16` bowtie med strengt maksimum nøjagtigt ved `DM = 0,00` (`43,35σ`) > `DM = -6,63` (`41,45σ`) > `DM = +6,63` (`40,90σ`) (`sym = 0,987`)**, mens den rå (pre-ZDM) `W=8` bowtie er flad (`~14σ`). Der er derfor **`0` astrofysisk dispersion (`0` ETI)**.

![Spor N33 ON/OFF Diagnostik](../figures/fig_n33_02_on_off_diagnostic_4ch.png)

![Spor N33 Stage 3 Rå Forensik](../figures/fig_n33_05_stage3_raw_forensics.png)

---

## 5. Prævalensgrænser, RFI-Følsomhed & Fysisk Følsomhed (`Jy·ms`, `EIRP`, `E_iso`)

- **All-Sky `200` Stjerner (`40,27 mia.` pixels):** **Jeffreys $f_{95} = \mathbf{0,97969\,\%}$ (`eff`) / $\mathbf{0,95458\,\%}$ (`rå`)**, `Uniform = 1,51803 %`.
- **RFI-renhed & Følsomhedsnote:** `49/50` stjerner i Spor N33 har `<= 80 %` RFI-maskering (kun `HIP25486` ligger på `82,96 %`, mens gennemsnittet er `38,09 %` for `GBT_L`, `32,74 %` for `GBT_S` og `0,000 %` for samtlige `10` *Parkes S*-stjerner). Ekskluderes alle `> 80 %`-RFI-stjerner tværs over hele `200`-stjerners prøven (`N = 192` rene stjerner, `n_eff = 186,988`), er den konservative grænse **`1,02058 %` Jeffreys** (`1,58095 %` Uniform).
- **Fysiske pulsenergier (`BW = 375 MHz`, `dt = 349,525 µs`):** Over N33-afstandene `8,1628–791,7634 pc` (median `23,4048 pc`) når `8,5σ` fluence-gulvet **`0,05803 Jy·ms`** (*GBT*, `SEFD = 10 Jy`) og **`0,23211 Jy·ms`** (*Parkes*, `SEFD = 40 Jy`). Stærkeste fysiske følsomhed opnås hos exoplanetværten **`HIP86287`** (`8,1628 pc`, *GBT S-band*) med **`E_iso >= 173,48 TJ`** (`EIRP_peak >= 4,963×10^8 GW`), og medianen ligger på **`1.508,12 TJ`** (`4,315×10^9 GW`).

![Spor N33 Prævalens Sub-1%](../figures/fig_n33_04_200star_sub1pct_prevalence.png)

![Spor N33 Cutouts & E_iso](../figures/fig_n33_06_pulse_cutouts_and_eiso.png)
