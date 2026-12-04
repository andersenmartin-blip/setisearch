# Spor N37: GBT C/X-bånd (`3,95–11,10 GHz`) Sub-Millisekund (`349,5 µs`) SETI på 26 TESS-Exoplanetværter — Forenet `276`-Stjerners `L+S+C+X` Lukning Under `0,72 %`

**Status:** FULD PRODUKTION, LIVE RÅ-HDF5 STAGE 3 FORENSICS OG STATISTISK LUKNING GENNEMFØRT (`2026-12-04`)  
**Kampagne:** `SPOR_N37_GBT_CXBAND_4_11GHZ_SUBMS_INFO_PULSE_SETI`  
**Observatorium & Bånd:** Green Bank Telescope (`GBT 100 m`), C-bånd (`CH3OH_6668_SUBMS`, `6.668,52 MHz`, `SEFD = 10 Jy`, `21` kadencer) og X-bånd (`RAS_10650_SUBMS`, `10.650,00 MHz`, `SEFD = 15 Jy`, `25` kadencer)  
**Tidslig / Spektral Opløsning:** Sub-millisekund `349,525 µs` over `375,0 MHz` (`1.024` rå kanaler $\rightarrow$ `64` rensede delbånd, `ABACAD` `6` scans pr. kadence)  
**Prøveomfang (Spor N37 alene):** `46` kadencer (`21` `GBT_C` + `25` `GBT_X`), `276` `.0001.h5` scans (`1.670,15 GiB` fjern $\rightarrow$ `9,42 GiB` i RAM), **`26` unikke TESS-exoplanetværter** (`20` dual C+X på samme stjerne, `100 %` urørte vs. de `250` tidligere sub-ms stjerner med `min_sep = 1.030,99"`), `9.261.023.232` rå pixels  
**Forenet Sub-ms Census (`N23–N35 + N37`):** **`276` distinkte stjerner** tværs over **`1,1–11,1 GHz`** (`L+S+C+X`, `201` nord GBT + `75` syd Parkes, **`1.776` scans**, **`59.592.671.232` rå pixels**, **`160` exoplanetværter**) med **`0` uopklarede ETI-signaler**  
**Prospektiv Blind-Lås:** `locked_utc == sealed_utc = 2026-12-04T06:57:45.922812+00:00`  

---

## Almindelig Dansk Opsummering

Efter at **Spor N35** nåede `250` stjerner under `0,80 %` og **Spor N36** udvidede fin-spektral SETI op i `4–11 GHz`, gennemfører **Spor N37** verdens første systematisk kalibrerede **sub-millisekund (`0,35 ms`) eftersøgning efter hurtige, kodede radiopulser i C- og X-båndet (`6,67 GHz` metanol-vinduet og `10,65 GHz` beskyttet ITU radioastronomibånd)**.

Ved at rykke op fra `1,4 GHz` til `6,67` og `10,65 GHz` bliver interstellær spredning af ultrakorte impulser (`∝ ν^{-4}`) **`486×` til `3.164×` svagere**, samtidig med at den kosmiske dispersionsforsinkelse falder kraftigt. Vi undersøgte alle **`46` ABACAD-måleserier** (`276` `.0001.h5`-scans, **`9,26 milliarder` rå tids-frekvenspixels**) mod **`26` hidtil sub-ms-uundersøgte *Gaia DR4*-afstandsmålt *TESS*-exoplanetværter** (`36,81–6.050,55 pc`), hvoraf **`20` stjerner** blev aflyttet i både C- og X-båndet.

Hovedfund kort fortalt:
- **`97,88 %` genfinding mod `0,00 %` klassisk baseline:** I `2.000` kalibreringsforsøg på virkelige C/X-bånd-baggrunde opfangede vores fire-kanals detektor (`P1–P4`) **`97,875 %`** af alle signaler (`P1: 97,00 %`, `P2: 98,50 %`, `P3: 99,50 %`, `P4: 96,50 %`) ved **`0,00 %` falsk-positiv-rate (`0/400`)**, mens den klassiske `18,25 s` tidskollapsede metode opfangede **`0,00 %`**.
- **Én reel Stage 2-trigger fuldt opklaret via rå HDF5-bevis (`0 ETI`):** `45/46` kadencer gav nul alarmer. Én C-bånd-kadence (**`TIC281731203_GBT_C`**, `215,9 pc`) udløste en `P1`-alarm (`ON2 = 8,439σ`, `A1 = 14,24σ` ved `f0 = 2,794 Hz, DM = 0,00, H = 16`). Live retsmedicinsk kontrol af alle `6` rå HDF5-scans + kontrolmålinger ved `4.462 MHz` (`2,2 GHz` længere nede) beviste deterministisk fire uafhængige forhold:
  1. Frekvensen **`2,79397 Hz`** er nøjagtig **`1 / (1.024 × 0,000349525 s) = 1 / 0,357914 s`** — dvs. bloklængden af stykvis middel-subtraktion (`32 × 1.024`), der fremkalder savtak-svingninger på stærk `DM = 0` `1/f`-kontinuumdrift (`NO-HP p@0,52 Hz = 3.979–172.282`).
  2. **Eatough Zero-DM-subtraktion (`DM = 0` fjernelse)** sletter signalet øjeblikkeligt fra **`14,24σ → 1,66σ`** (`A1`, hvor `h = 1`-effekten falder **`8.178×`** fra `736,05` til `0,09`), `4,90σ → 2,29σ` (`A2`, `1.565×`) og `8,44σ → 1,90σ` (`A3`, `6.776×`).
  3. Den samme `DM = 0` `1/f`- og `1,40/2,794 Hz`-modulation ses endnu stærkere på uafhængige `OFF`-nabostjerner (**`OFF B1 HIP53072`: `p@2,794 = 791,26 > ON A1 685,99`**; **`OFF C1 HIP53123`: `p@0,52 = 172.282,4 / p@2,794 = 9.141,45` = `13,3×` kraftigere end `ON`** — så voldsom drift at `64/64` delbånd i `C1` blev maskeret bort, hvilket skjulte `C1` for OFF-vetoet).
  4. Præcis samme `DM = 0` kontinuumdrift og `1,397/2,794 Hz` svingning gentager sig identisk `2,2 GHz` længere nede ved `4.462 MHz` (`C1 NO-HP p@0,52 Hz = 172.412,0`, `A1 P1 = 10,35σ @ 1,397 Hz`). Konklusion: **`ZERO_DM_CONTINUUM_BLOCK_HIGHPASS_RINGING` (`0` uopklarede ETI)**.
- **Ny samlet rekord under `0,72 %` (`1,1–11,1 GHz`):** Forenet med `N23–N35` dækker vi nu **`276` stjerner** (`59,59 mia.` pixels). Den bayesianske `95 %` øvre grænse falder til **`0,71039 %` (`eff`) / `0,69287 %` (`rå`)** globalt (`< 0,72 %`), **`0,97409 %` (`eff`)** for `201` nordlige GBT-stjerner (`< 1,00 %`), **`1,22347 %` (`eff`)** for `160` sub-ms exoplanetværter (`< 1,25 %`), og **`0,73713 %` (`eff`)** for `266` rene `<= 80 %`-RFI stjerner (`< 0,75 %`).

---

## 1. Måludvælgelse & 100 % Live Vinduesverifikation (Stage 0)

Scriptet [`stage0_n37_build_cxband_subms_manifest.py`](../scripts/stage0_n37_build_cxband_subms_manifest.py) udelukkede strengt alle `250` tidligere sub-ms stjerner fra `N23 + N27 + N29 + N32 + N33 + N35` (`0` navneoverlap, mindste vinkeladskillelse **`1.030,99"`** mod krav `>= 300"`) og verificerede via `8` parallelle OS-processer live `HEAD 200` + `[100, 0, c0:c1]` på samtlige `276` `.0001.h5`-skanninger (`min_live = 1,0000`, `min_std = 1,257`):

| Båndfamilie | Vinduesnavn | Centerfrekvens (`MHz`) | Rå Kanalslice (`1.024 ch = 375 MHz`) | `SEFD` (`Jy`) | Kadencer | Stjerner (inkl. 20 dual) | Følsomhed `8,5σ` (`Jy ms`) |
|---|---|---:|---|---:|---:|---:|---:|
| **`GBT_C`** | `CH3OH_6668_SUBMS` | `6.668,5192` | `[3674:4698]` | `10,0` | `21` | `21` | `0,05803` |
| **`GBT_X`** | `RAS_10650_SUBMS` | `10.650,0000` | `[722:1746]` | `15,0` | `25` | `25` | `0,08704` |
| **Samlet N37** | `C + X` | `6,67 & 10,65 GHz` | `dt = 349,525 µs` | `10–15` | **`46`** | **`26`** unikke | `0,05803–0,08704` |

*(Fjernarkivet udgjorde `1.670,1458 GiB`, hvoraf blot `9,4192 GiB` blev strømmet selektivt i RAM uden `.h5` eller midlertidige filer på disk.)*

---

## 2. Prospektiv Blind-Lås & `2.000`-Forsøgs C/X Kalibrering (Stage 2)

Før produktionsstart blev parametre og kode låst i `METHOD_LOCK.json` og `IMPLEMENTATION_LOCK.json` (`locked_utc == sealed_utc = 2026-12-04T06:57:45.922812+00:00`) efter bestået `2`-kadencers dry-run (`mean_recall = 98,125 %`, `NULL_FPR = 0,00 %`):

| Testsuite (`400` stratificerede C+X forsøg hver) | N37 Egen-Kanal (`recall_own`) | Alle N37 Kanaler (`recall_any`) | Klassisk `18,25 s` Tidskollaps | Baggrunds-skabeloner (`2 GBT_C + 2 GBT_X` OFF) |
|---|---:|---:|---:|---|
| **`P1_PERIODIC_BEACON_FFT`** | **97,00 %** | 97,00 % | **0,00 %** | `TIC154089169_C`, `TIC158002130_C` |
| **`P2_DISPERSED_ANTIDISPERSED_PULSE`** | **98,50 %** | 98,50 % | **0,00 %** | `TIC160268701_X`, `TIC198213332_X` |
| **`P3_SUBBAND_DIGITAL_PACKET`** | **99,50 %** | 99,50 % | **0,00 %** | Alle 4 ved `0,00 %` rå RFI |
| **`P4_NONPERIODIC_CODED_PPM_TRAIN`** | **96,50 %** | 96,50 % | **0,00 %** | `50:50` `GBT_C` vs. `GBT_X` |
| **Gennemsnit (`1.600` signaler)** | **97,875 %** (`>= 94 %` mål) | **97,875 %** | **0,00 %** | Vægt $w_{\mathrm{eff}} = 0,97875$ |
| **`NULL_NOISE_FPR` (`400` ren støj)** | — | **FPR = 0,00 % (`0/400`)** | `0,00 %` | Streng nul-falsk-alarm rate |

Fysisk pulsenergi-rækkevidde (`8,5σ` pr. `349,5 µs` over `375 MHz`): mindst **`E_iso >= 3,527 × 10^15 J`** (`min E_peak = 1,009 × 10^10 GW` ved `36,81 pc`), median **`E_iso = 9,778 × 10^16 J`** (`median E_peak = 2,798 × 10^11 GW`).

---

## 3. Stage 3 Rå HDF5-Forensik (`Zero Forced Negatives`)

Alle `46` kadencer gav **`0` klassiske triggers** (`10σ`), **`0` Stage 2 triggers på `25/25` X-bånd** og **`1` Stage 2 trigger på `21` C-bånd-kadencer** (`TIC281731203_GBT_C`), som er dokumenteret fuldt i `N37_TRIGGER_RAW_FORENSICS.json`:

- **`TIC281731203_GBT_C`** (`A1: 14,24σ`, `A3: 8,44σ`, `A2: 4,90σ` ved `f0 = 2,79397 Hz, DM = 0,00, H = 16`): Bevist som **`ZERO_DM_CONTINUUM_BLOCK_HIGHPASS_RINGING` (`0 ETI`)** — `1 / (1.024 × tsamp) = 2,79397 Hz` stykvis højpas-ringning oven på stærk bredbåndet `DM = 0` `1/f`-kontinuumdrift, som kollapser til `1,66–2,29σ` under Zero-DM subtraktion, er stærkere i `OFF`-referencestjerner (`B1 = 791,26 > ON A1 = 685,99`, `C1 = 9.141,45`) og gentager sig identisk ved `4.462 MHz`.
- **`16/16` Top Sub-Gate Haler (`P1–P4`):** Max ikke-triggede scorer lå sikkert under tærsklerne (`P1: 6,53σ < 7,0`, `P2: 6,28σ < 8,4`, `P3: 7,77σ < 8,8`, `P4: 2,85σ < 6,5`) med `26/26` stjerner rene ved `mean_rfi <= 80 %` (`0` over `80 %`, højeste kadence `16,57 %`).

---

## 4. Statistisk Lukning: `276` Stjerner Over `1,1–11,1 GHz` (`L+S+C+X`)

| Kohorte | $N_{\mathrm{raw}}$ | $N_{\mathrm{eff}}$ | $k_{\mathrm{ETI}}$ | Jeffreys $f_{95}$ (%) | Uniform $f_{95}$ (%) | Milepæl |
|---|---:|---:|---:|---:|---:|---|
| **`COMBINED_ALLSKY_SUBMS_276STAR_RAW`** | `276` | `276,000` | `0` | **`0,69287 %`** | `1,07566 %` | Rå grænse (`59,59 mia.` px) |
| **`COMBINED_ALLSKY_SUBMS_276STAR_EFF`** | **`276`** | **`269,165`** | **`0`** | **`0,71039 %`** | `1,10273 %` | **Bryder `< 0,72 %` (`L+S+C+X`)** |
| **`COMBINED_CLEAN_RFI_LE80_266STAR_EFF`** | `266` | `259,356` | `0` | **`0,73713 %`** | `1,14404 %` | **Bryder `< 0,75 %`** (`26/26` rene i N37) |
| **`COMBINED_NORTH_GBT_201STAR_EFF`** | **`201`** | **`195,970`** | **`0`** | **`0,97409 %`** | `1,50940 %` | **Bryder `< 1,00 %` Nord-GBT** |
| **`COMBINED_ALLSKY_SUBMS_EXO_160STAR_EFF`** | **`160`** | **`155,778`** | **`0`** | **`1,22347 %`** | `1,89268 %` | **Bryder `< 1,25 %` Exoplaneter** |
| `COMBINED_SOUTH_PARKES_75STAR_EFF` | `75` | `73,196` | `0` | `2,58123 %` | `3,95717 %` | Sydlige *Parkes* reference (`N23–N35`) |
| `N37_ALL_CX_26STAR_EFF` (kun N37) | `26` | `25,448` | `0` | `7,20113 %` | `10,70913 %` | Alle `26` C/X *TESS*-værter |
| `N37_GBT_X_25STAR_EFF` (`10,65 GHz`) | `25` | `24,469` | `0` | `7,47528 %` | `11,09696 %` | Første `10,65 GHz` sub-ms grænse |
| `N37_GBT_C_21STAR_EFF` (`6,67 GHz`) | `21` | `20,554` | `0` | `8,81784 %` | `12,97623 %` | Første `6,67 GHz` sub-ms grænse |
| `N37_DUAL_CX_20STAR_EFF` (Dual C+X) | `20` | `19,575` | `0` | `9,23230 %` | `13,54971 %` | Samtidig C+X på samme stjerne |

---

## 5. Visuelle Figurer & Post-Push Audit

Alle `6` figurer (`300 DPI`) i `figures/` er visuelt inspiceret enkeltvis i `results/VISUAL_REVIEW_N37.json` (`all_passed: true`):
- `fig_n37_01_cxband_subms_4ch_benchmark.png`, `fig_n37_02_on_off_diagnostic_4ch.png`, `fig_n37_03_276star_lscx_subms_sky_and_bands.png`, `fig_n37_04_276star_lscx_subms_prevalence.png`, `fig_n37_05_stage3_forensics_and_rfi.png`, `fig_n37_06_pulse_cutouts_and_eiso_cx.png`.

Pure-stdlib post-push verifikation kørt med `/usr/bin/python3 -S scripts/audit_n37_release.py`: **`N37_GBT_CXBAND_SUBMS_AUDIT: 12/12 PASSED`** (inkl. non-rekursiv regression af `N36` og `N35`).
