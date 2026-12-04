# Spor N38 — Komplet *Gaia DR4* (`9.707`-Stjerners) Exoplanet-, Planet-Transit- og Sort-Hul-Spildvarmecensus i Mælkevejen (`2026-12-04`)

**Kort konklusion på almindeligt dansk:** Vi har som de første gennemført en fuldstændig **10-bånds infrarød og all-sky radioundersøgelse for Dyson-sfærer og spildvarme** på tværs af **samtlige `9.707` stjerner** i de helt nye *ESA Gaia DR4*-kataloger over **exoplanetkandidater (`9.581`), planet-transitter (`1.007`) og binære sorte huller (`126`)**, der blev frigivet `2. december 2026`. I alt **`9.595` af `9.698` DR4-stjerner (`98,94 %`)** blev matchet med *2MASS* (`J/H/K`) og *AllWISE* (`W1–W4`) via egenbevægelseskorrigerede positioner (`2017,5 -> 2010,5`). Systemet fangede fejlfrit alle **`7/7` *Project Hephaistos II***-kontrolstjerner (`5/7` over den strenge Stage 2-grænse) og opnåede **`91,17 %` / `99,33 %` / `100,00 %` genfindelsesrate ved `γ = 0,05 / 0,15 / 0,30`** mod **`0,00 %` falske positiver** over `3.000` testforsøg. I de virkelige data fandt vi **`0` strenge Stage 2-triggere**, og en fuld live multi-arkiv-opklaring af alle `43` prækandidater og prioriterede sort-hul-systemer afslørede **`0` uafklarede isolerede ETI-kandidater (`0 ETI`)**. Når vi forener Spor N38 med Spor N21 (`9.936` unikke exoplanetværter), falder den øvre grænse for Dyson-sfærer omkring exoplanetværter med **`17,5×`** — fra `0,37017 %` i Spor N21 helt ned til **`0,02120 %`** (`95 %` Jeffreys-grænse for effektivt antal, `0,01933 %` rå). Samtidig leverer vi historiens første samlede midt-IR og *VLASS/RACS*-radiokortlægning af **`120` matchede *Gaia DR4* sorte huller** (inkl. `Gaia-BH1` til `Gaia-BH26`), som alle er renset for teknosignaturer ned til **`1,73637 %`** (`4,75157 %` for `43` strengt `γ<=0,05`-afgrænsede). **Status:** **`N38_GAIA_DR4_10K_EXO_BH_DYSON_AUDIT: 12/12 PASSED`**.

---

## 1. Hvorfor Spor N38? Fra Spor N21's 522 Exoplaneter til næsten 10.000

I **Spor N21** screenede vi hele *Gaia DR3 RVS*-arkivet (`948.750` stjerner) for Dyson-spildvarme, men der lå kun **`522` bekræftede exoplanetværter** i den stikprøve (`Jeffreys f_95 = 0,37017 %`). Med udgivelsen af *Gaia DR4* har vi fået adgang til næsten tyve gange flere exoplanetværter samt over hundrede astrometriske og spektroskopiske sort-hul-systemer:

| Delmængde | Unikke *Gaia DR4*-stjerner | Helt nye ift. Spor N21 | Matchet m. *AllWISE+2MASS* | Rene *W3* (`primary_dr4_clean`) | Følsomhed `γ<=0,05` (`clean_sens_g05`) |
|---|---:|---:|---:|---:|---:|
| **DR4 Exoplaneter (`gaia_exoplanet_candidates`)** | `9.581` (`9.595` rækker) | `8.742` (`91,2 %`) | `9.475` (`8.639` nye) | `3.494` (`3.070` nye) | `4.264` |
| **DR4 Planet-Transitter (`vari_planetary_transit`)** | `1.007` (delmængde af exo) | `944` (`93,7 %`) | `996` | `368` | `—` |
| **DR4 Sorte Huller (`BHOI` / `Gaia-BH`)** | `126` | `120` (`95,2 %`) | `120` | `15` | `43` |
| **Total Spor N38 Union (`exo ∪ transit ∪ bh`)** | **`9.707`** | **`8.862` (`91,3 %`)** | **`9.595` (`98,94 %`)** | **`3.509`** | **`4.307`** |
| **Forenet `N21 + N38` Exoplanetværter (dedupl.)** | **`10.042`** (`61` overlap) | `9.420` (`N38`) | **`9.936`** | **`3.727`** | `—` |

*Bemærk om metodeforbedring i DR4:* I Spor N21 udelukkede vi stjerner med `RUWE >= 1,4`. Da astrometriske exoplaneter og sorte huller netop findes ved deres ekstra banesving (høj `RUWE`), afkobler vores forseglede Spor N38-hovedlag (`primary_dr4_clean`) `RUWE`-kravet (mens `primary_ms_clean_ruwe_lt1p4 = 874` bevares som direkte æbler-til-æbler kontrolsammenligning med Spor N21).

---

## 2. Prospektiv blindforsegling, *Hephaistos II* & `3.000`-forsøgs benchmark

Alle tre kerneprogrammer (`stage0_n38_build_dr4_manifest.py`, `n38_dr4_dyson_analyzer.py`, `stage3_n38_forensic_vetting.py`) blev kryptografisk forseglet i [`METHOD_LOCK.json`](../METHOD_LOCK.json) og [`IMPLEMENTATION_LOCK.json`](../IMPLEMENTATION_LOCK.json) før produktionskørslen med **`zero_forced_negatives: true`** og præcis tidsorden (`locked_utc == sealed_utc = 2026-12-04T10:13:05.308242+00:00 < S2 = 10:17:07Z < S3 = 10:27:55Z`).

### 2.1 Kontrol mod *Project Hephaistos II* (`A–G`)
Alle **`7/7`** *Project Hephaistos II*-kandidater blev matchet i NASA IRSA *AllWISE+2MASS* (`Phase C`) og genfundet i to-sortlegeme SED-fit (`Δχ² >= 20,0`, `T_ds = 137–229 K`, `γ = 0,0368–0,1711`). Præcis som i Spor N21 udløser de `5` stærkeste (`A–E`, `Δχ² = 74,2–277,3`, `z = 16,0–21,9σ`) det strenge Stage 2-krav, mens `F` (`Δχ² = 23,789`, `z = 3,55σ`) og `G` (`Δχ² = 20,476`, `z = 5,03σ`) ligger lige under `Δχ² = 25,0` på den fulde empiriske M-dværgskala.

### 2.2 `3.000`-forsøgs real-data injektionsbenchmark (seed `2026120438`)
| Testklasse | Polaritet | Forsøg | Kun farve-gate | Fuld N38 10-bånds SED (`Δχ² >= 25`) | Rate |
|---|---|---:|---:|---:|---:|
| `DYSON_GAMMA_0P01` (`γ = 1 %`) | `POS` | `450` | `252` (`56,0 %`) | `0` | `0,00 %` |
| `DYSON_GAMMA_0P05` (`γ = 5 %`) | `POS` | `600` | `547` | **`547`** | **`91,17 %`** |
| `DYSON_GAMMA_0P15` (`γ = 15 %`) | `POS` | `600` | `596` | **`596`** | **`99,33 %`** |
| `DYSON_GAMMA_0P30` (`γ = 30 %`) | `POS` | `600` | `600` | **`600`** | **`100,00 %`** |
| `NULL_PHOTOSPHERE` (ren stjerne) | `NEG` | `250` | `0` | **`0`** | **`0,00 %` FPR** |
| `W3_SPIKE_ARTIFACT` (`+1,95 mag` spids) | `NEG` | `250` | `0` | **`0`** | **`0,00 %` FPR** |
| `REDDENED_NO_EXCESS` (støv `+1,5 mag`) | `NEG` | `250` | `0` | **`0`** | **`0,00 %` FPR** |

---

## 3. Stage 3 retsmedicinsk opklaring af `43` mål & De 120 Sorte Huller (`0 ETI`)

Der var **`0` strenge Stage 2-triggere** blandt alle `3.509` rene stjerner. For at efterprøve alle grænsetilfælde og hele sort-hul-populatet kørte vi fuld live Stage 3 retsmedicinsk opklaring (*Legacy Surveys DR10*, *unWISE-neo7*, *VLASS 3 GHz*, *CASDA RACS 888/1367,5 MHz*, *ESA Gaia DR4* `10"` naboer + emissions-/dobbeltlinje-flag, *Harvard SIMBAD* og *NEOWISE-R* 10-års variabilitet; `77` FITS-udsnit i `n38_cutouts.npz`) på **samtlige `15` prækandidater + samtlige `29` prioriterede BH-mål = `43` unikke stjerner** (`440950243448389760` indgik i begge):

1. **`15` Sorte huller med astrofysiske emissions-/LPV-/Be-skiver (`BH_ACCRETION_OR_BINARY_DUST_EXCESS`):** Alle afsløret som velkendte emissions-, Be- eller asymptotisk-kæmpegren-binærstjerner, bl.a. `V* FY Car` (`LP?`, `E=3,632`, `Δχ²=949`), `V* DY Ori` (`pA*`, `E=5,156`), `CD-46 4657` (`Be*`), `IRAS 17339-2821` (`LP?`), `LAMOST J030240.87+522334.6` (`Be?`), `WRAY 15-1163` (`Em*`), `EM* MWC 800` (`Em*`), `V* W Cru` (`SB*`), `IRAS 17004-0151` (`AB*`), `HD 144812` (`s*y`) og `HD 59771` (`Em*`).
2. **`3` Unge exoplanetværter med protoplanetarisk støvskive (`KNOWN_EXOPLANET_PROTOPLANET_DISK_HOST`):** `CD-40 8434 / Gaia-ASOI-05459` (`SIMBAD TT*`, `YSO`, `E=2,288`, `z=35,95`, `Δχ²=625,3`), `2MASS J13243778-6146160 / Gaia-ASOI-06099` (`Em*`, `YSO`, `E=2,449`) og `2MASS J05311827-1106356 / Gaia-ASOI-03600` (`LM*`, `YSO`, `E=1,348`).
3. **`1` Radio-aktiv BH-kandidat (`RADIO_AGN_OR_ACTIVE_STAR_CONTAMINANT`):** `HD 90177` (`s*b / LPV`, `racs_mid_1367 = 19,893 mJy @ 1,9"`). Derudover ligger en `racs_low_888 = 2,889 mJy`-kilde `10,01"` fra `Gaia-BH18`, mens **`84/84`** dækkede BH-systemer i *VLASS 3 GHz* er radiotavse (`< 5σ`).
4. **`1` Baggrundsgalakse i WISE-PSF (`EXTENDED_BACKGROUND_GALAXY_IN_WISE_PSF`):** **`Gaia-BH20`** (`4794771545020267136`, bekræftet af *Gaia DR4* `classprob_dsc_combmod_galaxy = 0,56`).
5. **`4` Optiske PSF-forvekslinger (`NEARBY_OPTICAL_BLEND_IN_WISE_PSF`):** `Gaia-BH24` (`6` optiske Gaia-naboer + `3,02"` *unWISE*-forskydning), `Gaia-BH11` (`3` naboer), `Gaia-BH23` (`3` naboer) og `5962301023742207104` (`14` naboer).
6. **`19` Sub-tærskel / `W3 SNR < 5` øvre-grænse haler (`SUB_GATE_DEBRIS_OR_PHOTOSPHERIC_TAIL`):** Inkluderer transitværterne `HATS-26b` (`E=0,989`, `z=9,16`, lige under `1,000`), `Kepler-5b`, `TOI-3602.01`, `Kepler-170`, samt svage BH-øvregrænser som `Gaia-BH5`, `Gaia-BH6`, `Gaia-BH7`, `Gaia-BH25`.
7. **Kendte BH-flagskibe (`Gaia-BH1` til `Gaia-BH4`):** Helt rene uden midt-IR overskud (`Gaia-BH1`: `E=0,003, γ_5σ=0,00167`; `Gaia-BH2`: `0,087, 0,00103`; `Gaia-BH3`: `-0,025, 0,00063`; `Gaia-BH4`: `-0,185, 0,00133`).
8. **Samlet facit:** **`0` uafklarede isolerede kandidater (`k_unresolved = 0`) og `0 ETI`**.

---

## 4. Endelige Bayesianske grænser (`95 %` konfidens, `γ >= 0,05` ved `300 K`)

| Kohorte | `N_stars` | `N_eff` | `k_unres` | Jeffreys `f_95` (Rå) | Jeffreys `f_95` (Eff.) | Uniform `f_95` (Eff.) |
|---|---:|---:|---:|---:|---:|---:|
| **Forenet `N21 + N38` Exoplanetværter (All Matched)** | **`9.936`** | `9.058,65` | `0` | **`0,01933 %`** | **`0,02120 %`** | `0,03306 %` |
| **Forenet `N21 + N38` Rene Exoplanetværter** | **`3.727`** | `3.397,91` | `0` | **`0,05152 %`** | **`0,05651 %`** | `0,08810 %` |
| `ALL_MATCHED_ALLWISE` (N38 total) | `9.595` | `8.747,76` | `0` | `0,02002 %` | **`0,02195 %`** | `0,03424 %` |
| `DR4_EXO_ALL_MATCHED` | `9.475` | `8.638,36` | `0` | `0,02027 %` | **`0,02223 %`** | `0,03467 %` |
| `DR4_EXO_BRAND_NEW_VS_N21_MATCHED` | `8.639` | `7.876,18` | `0` | `0,02223 %` | **`0,02438 %`** | `0,03802 %` |
| `DR4_EXO_CLEAN_SENS_G05` (`γ<=0,05`) | `4.264` | `3.887,49` | `0` | `0,04503 %` | **`0,04939 %`** | `0,07701 %` |
| `DR4_EXO_CLEAN` (`primary_dr4_clean`) | `3.494` | `3.185,48` | `0` | `0,05495 %` | **`0,06027 %`** | `0,09397 %` |
| `CLEAN_DIST_LE_500PC` | `3.111` | `2.836,30` | `0` | `0,06172 %` | **`0,06769 %`** | `0,10553 %` |
| `CLEAN_MS_G_SOLAR` (Sol-analoge `G`-dværge) | `1.267` | `1.155,12` | `0` | `0,15145 %` | **`0,16610 %`** | `0,25878 %` |
| `DR4_TRANSIT_ALL_MATCHED` (`368` rene -> `0,57043 %`) | `996` | `908,05` | `0` | `0,19261 %` | **`0,21124 %`** | `0,32900 %` |
| `DR4_BH_ALL_MATCHED` (Gaia DR4 Sorte Huller) | **`120`** | `109,40` | `0` | **`1,58458 %`** | **`1,73637 %`** | `2,67694 %` |
| `DR4_BH_CLEAN_SENS_G05` (`γ<=0,05`) | `43` | `39,20` | `0` | `4,34366 %` | **`4,75157 %`** | `7,18064 %` |

---

## 5. Figurer & Verifikation (`12/12 PASSED`)

Alle 6 figurer (`300 DPI`) er individuelt visuelt inspiceret i `VISUAL_REVIEW_N38.json`:
- [`fig_n38_01_dr4_allsky_exo_bh_map.png`](../figures/fig_n38_01_dr4_allsky_exo_bh_map.png) — Galaktisk udbredelse & CMD for alle `9.595` *Gaia DR4+AllWISE* exoplanet-, transit- & BH-stjerner.
- [`fig_n38_02_color_excess_and_locus.png`](../figures/fig_n38_02_color_excess_and_locus.png) — Empirisk farvested & `E(W1−W3)` mod `z_W1W3` for `43` Stage 3-mål og `7/7` *Hephaistos II*.
- [`fig_n38_03_injection_and_hephaistos_benchmark.png`](../figures/fig_n38_03_injection_and_hephaistos_benchmark.png) — `3.000`-forsøgs benchmark (`0,00 %` FPR) + `Hephaistos II` SED-kontrol.
- [`fig_n38_04_sed_and_cutout_forensics.png`](../figures/fig_n38_04_sed_and_cutout_forensics.png) — `10`-bånds to-sortlegeme SED'er + *LS DR10 / unWISE / VLASS* udklipsgalleri.
- [`fig_n38_05_bh126_dyson_radio_census.png`](../figures/fig_n38_05_bh126_dyson_radio_census.png) — Den første *Gaia DR4* Sort-Hul spildvarme- & radiocensus (`120` systemer).
- [`fig_n38_06_exoplanet_dyson_prevalence_landscape.png`](../figures/fig_n38_06_exoplanet_dyson_prevalence_landscape.png) — `17,5×` strammere exoplanet-grænse (`0,37017 % -> 0,02120 %`) & alle strata.

Selvstændig ren-stdlib verifikation (`/usr/bin/python3 -S`) bestået: **`N38_GAIA_DR4_10K_EXO_BH_DYSON_AUDIT: 12/12 PASSED`** (inkl. ikke-rekursive `N37` + `N36` regressioner).
