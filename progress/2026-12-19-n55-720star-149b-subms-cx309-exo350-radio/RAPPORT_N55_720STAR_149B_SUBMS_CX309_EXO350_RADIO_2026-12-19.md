# Spor N55 — 720-Stjerners (`148,98` Mia. Pixels) All-Sky Sub-Millisekund (`349,525 µs`), Exoplanet (`363`) & C/X-Bånds (`309`) Radio-SETI

**Kampagne:** `SPOR_N55_720STAR_149B_SUBMS_CX309_EXO350_RADIO`  
**Dato:** `2026-12-19`  
**Datagrundlag:** 100 % radio (`GBT C+X`), 100 % RAM-only streaming (`OrderedDict LRU-1024`, 0 disk-HDF5), prospektivt blindlåst (`zero_forced_negatives: true`)  
**Konklusion:** **`k = 0` uafklarede teknosignaturkandidater** tværs over hele den kumulative `720`-stjerners sub-ms-kortlægning (`4.440` scanninger, `148.981.678.080` rå pixels, `external_contacts_720 = 0`).

---

## 1. Hovedresultat i almindeligt sprog

Spor N55 udvider vores hurtige radio-undersøgelse (tidsopløsning `349,525 µs` — næsten tre tusindedele af et sekund pr. måling) fra `610` til **`720` stjerner** ved at tilføje **`110` helt nye, urørte stjerner** observeret i de højfrekvente `GBT C`- (`45` stjerner) og `GBT X`-bånd (`65` stjerner). Alle **`110/110` (`100 %`)** nye stjerner er samtidig blevet undersøgt i vores klassiske smalbånds-/finkanalspor (`Dual-Regime` overlap med `N47/N50/N53/N54`), og **`67`** af dem er kendte exoplanetværter (`19 GBT_C` og `48 GBT_X`).

Under analysen fandt den automatiske detektor **én eneste kandidat** over tærsklen: **`TIC417948359` (`TOI-1272`)** i `GBT_C` på `8.149,1 MHz` (`P3_SUBBAND_DIGITAL_PACKET`, `ON = 14,039σ`, `OFF = 5,453σ`). Fordi vi i Spor N55 byggede Spor N52's kalibrerede `.0002.h5`-bærebølgetest (`S6_R4_0002_CARRIER`) direkte ind i Stage 3, blev signalet **afklaret objektivt og uden et ekstra opfølgningsspor**: i den finere `.0002.h5`-optagelse dukkede den samme bærebølge op i **`3/3` tomme himmel-scanninger (`OFF = 8,36σ >= 7,0σ`, `exOFF = 2,18σ`, `ON = 7,92σ`)** — et klart bevis på jordbundet radioforstyrrelse (`PROVEN_RFI_S6_R4_0002_CARRIER`). Til sammenligning optræder `8.149,11 MHz` også i en anden stjerne i Top-16-halerne (`TIC306955329`, rank `#15`, `OFF = 32,177σ`).

Med **`k = 0`** uafklarede signaler i både de `110` nye og de `610` tidligere sub-ms-stjerner opnår projektet nye rekordgrænser:

- **Samlet All-Sky Sub-ms (`720` stjerner, `4.440` scanninger, `148,98` mia. pixels):** Jeffreys `f_95 = 0,27356 %` (`eff`) / `0,26632 %` (`rå`) — under `0,275 %`.
- **Nordlig GBT-halvkugle (`612` stjerner):** `f_95 = 0,32177 %` (`eff`) — under `0,33 %`.
- **Exoplanetværter sub-ms (`363` værter):** `f_95 = 0,54158 %` (`eff`) — under `0,55 %` (og nu **større dækning og skarpere grænse end finkanalsporets `340` værter ved `0,58008 %`** i Spor N54!).
- **Højfrekvent C+X sub-ms (`309` stjerner):** `f_95 = 0,63533 %` (`Jeffreys`) / `0,98671 %` (`Uniform`) — over `300` stjerner og begge under henholdsvis `0,65 %` og `1,00 %`.
- **Ren RFI-kohorte (`RFI <= 80 %`, `685` stjerner):** `f_95 = 0,28752 %` (`eff`).

---

## 2. Prospektiv forsegling og stikprøve (`Stage 0`)

Alle fire forseglede filer i `METHOD_LOCK.json` og `IMPLEMENTATION_LOCK.json` blev kryptografisk låst kl. **`2026-12-19T12:08:06.818662+00:00`**, før fuld `110`-stjerners produktion startede:

| Låst fil | Størrelse (bytes) | SHA-256 (præfiks) |
| --- | ---: | --- |
| `n55_110star_720subms_cx_exo_manifest.json` | `581.159` | `76ac28d0757568d3...` |
| `stage0_n55_build_manifest.py` | `52.050` | `2d9483418a4976a6...` |
| `n55_subms_info_pulse_analyzer.py` | `66.821` | `320a5a06a443a0c7...` |
| `stage3_n55_forensic_vetting.py` | `43.109` | `f2370a7078426066...` |

**Stikprøvedesign (`stage0_n55_log.json`):**
- **Antal nye stjerner / scanninger:** `110` stjerner (`660` scanninger, `skipped_count = 0`).
- **Båndfordeling:** `45 GBT_C` (`8,064–8,252 GHz`, `19` exoplanetværter) og `65 GBT_X` (`10,650–11,814 GHz`, `48` exoplanetværter).
- **Layout og unikke råfiler:** `109` `PER_NODE_PAIR_2X512` + `1` `SINGLE_SLICE_1024` (`TIC411608801`, `GBT_X`) = **`1.314` unikke `.0001.h5` URL'er** (`1.804,2983 GiB` / `1.937.350.519.667 B` total fjernstørrelse).
- **Dual-Regime og afstande:** **`110/110` (`100 %`) Dual-Regime**; afstand `15,11–302,82 pc`.
- **Stråle-uafhængighed:** mindste indbyrdes afstand **`3.989,56"`**; mindste afstand til alle `610` tidligere sub-ms-stjerner (`N23–N51`) **`1.406,71"`** (begge langt over kravet på `>= 300"`).
- **Datamængde:** `22.145.925.120` nye rå pixels → **`148.981.678.080`** kumulative pixels over `720` stjerner; **`79,517 GiB`** (`81.425,3 MB`) streamet direkte i RAM + **`4.562.252.345 B`** (`4,56 GB`) Stage 3-forensik.
- **Spektral RFI-kvalitet:** `0` stjerner over `80 %` masket RFI (`GBT_C` median `9,52 %`, interval `8,74–63,66 %`; `GBT_X` median `29,88 %`, interval `0,00–52,28 %`).

![Spor N55 720-stjerners all-sky kort og C/X Dual-Regime fordeling](../figures/fig1_n55_720star_sky_and_cx_bands.png)

---

## 3. Kalibrering (`2.000` autentiske OFF-støjforsøg)

Stage 2-kørslen (`N55_ANALYZER_SUMMARY.json`, afsluttet `2026-12-19T15:06:33.414360+00:00`, `elapsed_s = 10.689,98`) udførte en fuld `2.000`-forsøgs benchmark direkte i autentisk OFF-støj fra **`HIP106147` (`GBT_C`, RFI `8,69 %`)** og **`TIC384984325` (`GBT_X`, RFI `0,00 %`)** (`1.612,75 s`):

| Testsuite | Forsøg (`n`) | Egen detektion (`%`) | Vilkårlig P1–P4 (`%`) | Klassisk 18s (`%`) |
| --- | ---: | ---: | ---: | ---: |
| `P1_PERIODIC_BEACON_FFT` | `400` | **`98,00`** | `98,00` | `0,00` |
| `P2_DISPERSED_ANTIDISPERSED_PULSE` | `400` | **`96,75`** | `96,75` | `0,00` |
| `P3_SUBBAND_DIGITAL_PACKET` | `400` | **`99,25`** | `99,25` | `0,00` |
| `P4_NONPERIODIC_CODED_PPM_TRAIN` | `400` | **`97,00`** | `97,00` | `0,00` |
| `NULL_NOISE_FPR` | `400` | **`0,00`** (`0/400`) | `0,00` | `0,00` |
| **Samlet gennemsnit (`P1–P4`)** | **`1.600` + `400`** | **`97,75 %`** | **`97,75 %`** | **`0,00 %`** |

**Følsomhed (`8,5σ`):** `GBT_C` fluence `0,06 Jy·ms` (median peak EIRP `1,67e10 GW`, interval `1,70e9–6,83e11 GW`); `GBT_X` fluence `0,09 Jy·ms` (median peak EIRP `2,68e11 GW`, interval `2,63e9–9,89e11 GW`).

![Spor N55 2.000-forsøgs kalibrering og RFI-fordeling](../figures/fig2_n55_2000trial_benchmark_and_rfi.png)

---

## 4. Kanaldiagnostik og Stage 3 forensik (`S1–S7`)

På alle `110` stjerner genererede Stage 2 præcis **én** trigger over de låste tærskler (`P1 >= 7,0σ`, `P2 >= 8,4σ`, `P3 >= 8,8σ`, `P4 >= 6,5σ`):

| Stjerne | Bånd | Kanal | ON (`σ`) | OFF max (`σ`) | Parametre | Stage 3 søjle & dom | Uafklaret |
| --- | --- | --- | ---: | ---: | --- | --- | ---: |
| **`TIC417948359`** (`TOI-1272`) | `GBT_C` | `P3_SUBBAND_DIGITAL_PACKET` | `14,039` | `5,453` | `f = 8.149,1 MHz`, `wt=64`, `wf=11,72 MHz` | `S6_R4_0002_CARRIER` → **`PROVEN_RFI_S6_R4_0002_CARRIER`** | **`0`** |

**Forensisk bevis (`N55_STAGE3_FORENSIC_VERDICTS.csv`, afsluttet `2026-12-19T15:17:56.319513+00:00`):**
- `S6_R4` hentede de korresponderende `.0002.h5` mellemopløsningsdata (`2,86 kHz` / `299,6 s`) og målte den samme bærebølge ved `8.149,1 MHz` med **`OFF = 8,36σ` (`3/3 >= 7,0σ`), `exOFF = 2,18σ` og `ON = 7,92σ`**.
- **Krydstjek i Top-16-halerne (`N55_TOP16_FORENSIC_VETTING.csv`):** Rank `#15` (`TIC306955329`, `GBT_C`, `P3`) rammer praktisk talt nøjagtig samme frekvens **`f = 8.149,11 MHz`** med `ON = 15,444σ` og **`OFF = 32,177σ`** — yderligere uafhængig bekræftelse af, at `8.149,1 MHz` er en kendt jordbundet bærebølge i dette GBT C-båndsvindue.
- **Alle `16/16` Top-16 sub-tærskel-haler** er klassificeret `SUB_GATE_CLEAN_TAIL` (ingen uopdagede kandidater gemt under tærsklen; rank `#1` `HIP106147` `P3` har `ON = 1.724,148σ` / `OFF = 149,683σ`, `#2` `HIP33955` `P3` `ON = 233,136σ` / `OFF = 7,598σ`, `#3–#16` har `OFF = 7,289–63,914σ`).

![Spor N55 ON vs OFF kanaldiagnostik](../figures/fig3_n55_on_off_channel_diagnostics.png)

![Spor N55 Stage 3 forensik og Top-16 haler](../figures/fig4_n55_top16_and_forensic_vetting.png)

---

## 5. Komplet kohortetabel (alle `20` kohorter fra `N55_STAGE3_SUMMARY.json`)

Alle øvre `95 %` konfidensgrænser er beregnet med eksakt Beta-invers (Jeffreys `Beta(0,95; k+0,5, n_eff-k+0,5)` og Uniform `Beta(0,95; k+1, n_eff-k+1)`) uden tvungne negativer (`zero_forced_negatives: true`):

| Kohorte | `n_raw` | `n_eff` | `k` | Jeffreys `f_95` (`%`) | Uniform `f_95` (`%`) |
| --- | ---: | ---: | ---: | ---: | ---: |
| `N55_ALL_110_RAW` | `110` | `110,000` | `0` | `1,72706` | `2,66276` |
| `N55_ALL_110_EFF` | `110` | `107,525` | `0` | `1,76637` | `2,72266` |
| `N55_EXO_EFF` | `67` | `65,493` | `0` | `2,87928` | `4,40538` |
| `N55_CBAND_EFF` | `45` | `43,988` | `0` | `4,24880` | `6,44216` |
| `N55_XBAND_EFF` | `65` | `63,538` | `0` | `2,96620` | `4,53576` |
| `N55_DUAL_REGIME_EFF` | `110` | `107,525` | `0` | `1,76637` | `2,72266` |
| `P1_PERIODIC_FFT_N55` | `110` | `107,800` | `0` | `1,76191` | `2,71587` |
| `P2_DISPERSED_N55` | `110` | `106,425` | `0` | `1,78442` | `2,75015` |
| `P3_PACKET_N55` | `110` | `109,175` | `0` | `1,73997` | `2,68243` |
| `P4_CODED_PPM_N55` | `110` | `106,700` | `0` | `1,77987` | `2,74322` |
| **`COMBINED_ALLSKY_SUBMS_720STAR_RAW`** | **`720`** | **`720,000`** | **`0`** | **`0,26632`** | **`0,41463`** |
| **`COMBINED_ALLSKY_SUBMS_720STAR_EFF`** | **`720`** | **`700,910`** | **`0`** | **`0,27356`** | **`0,42589`** |
| **`COMBINED_NORTH_GBT_612_EFF`** | **`612`** | **`595,721`** | **`0`** | **`0,32177`** | **`0,50077`** |
| `COMBINED_SOUTH_PARKES_108_EFF` | `108` | `105,190` | `0` | `1,80513` | `2,78168` |
| **`COMBINED_ALLSKY_SUBMS_EXO_EFF`** | **`363`** | **`353,442`** | **`0`** | **`0,54158`** | **`0,84163`** |
| **`COMBINED_CXBAND_SUBMS_309_EFF`** | **`309`** | **`301,108`** | **`0`** | **`0,63533`** | **`0,98671`** |
| `COMBINED_CLEAN_RFI_LE80_EFF` | `685` | `666,819` | `0` | `0,28752` | `0,44758` |
| `N54_REFERENCE_ALLSKY_FINE_1000_EFF` | `1.000` | `963,933` | `0` | `0,19901` | `0,30998` |
| `N54_REFERENCE_FINE_EXO_340_EFF` | `340` | `329,904` | `0` | `0,58008` | `0,90123` |
| `N54_REFERENCE_FINE_CX_432_EFF` | `432` | `419,981` | `0` | `0,45602` | `0,70908` |

![Spor N55 720-stjerners sub-ms udvikling N23 til N55](../figures/fig5_n55_720star_subms_trajectory.png)

![Spor N55 Dual-Regime syntese mod N54 finkanal](../figures/fig6_n55_dual_regime_cx_exo_synthesis.png)

---

## 6. Næste skridt

1. **Udvid Sub-ms mod `800–850` stjerner** (sænker All-Sky sub-ms mod `< 0,25 %` og exoplanetværter mod `400+` / `< 0,50 %`).
2. **Sydlig halvkugle (Parkes `108` sub-ms / `111` finkanal):** kun hvis nye ikke-legacy `.0001.h5`/`.0000.h5` Syd-kadenser åbnes i arkivet, ellers fortsat GBT C/X og L/S Dual-Regime.
3. **Dobbelt-regime konsolidering / artikeludkast:** projektet har nu både **`1.000` finkanal-stjerner (`k = 0`, `f_95 = 0,19901 %`)** og **`720` sub-ms-stjerner (`k = 0`, `f_95 = 0,27356 %`)** uden én eneste uafklaret radiokandidat — et ideelt grundlag for en samlet Dual-Regime radio-SETI-publikation.

---

*Alle figurer (`6/6`, 300 DPI) er visuelt gennemgået (`results/VISUAL_REVIEW_N55.json`). Uafhængig ren-stdlib release-audit (`scripts/audit_n55_release.py`, `12/12 PASSED`) verificerer forseglede hashes, råmanifest, kalibrering, Stage 3-dom, Beta-PPF for alle `20` kohorter, SHA-256-manifest, spejling, ZIP-arkiv, git-synk og non-rekursiv regression på `N54–N45` + `N37`.*
