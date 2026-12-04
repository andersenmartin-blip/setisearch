# Spor N36 (N35A): GBT C/X-bånd (3,95–11,10 GHz) SETI-gennemlysning af 26 TESS-exoplanetværter — Forenet L+S+C+X-lukning over 431 stjerner under 0,50%

**Status:** FULD PRODUKTION, STAGE 3 FORENSICS OG STATISTISK LUKNING GENNEMFØRT (`2026-12-04`)  
**Kampagne:** `SPOR_N36_GBT_CXBAND_4_11GHZ_TESS_EXOPLANET_RADIO`  
**Observatorium & Bånd:** Green Bank Telescope (GBT 100 m), C-bånd (`3,95–8,20 GHz`, `21` kadencer) og X-bånd (`7,80–11,10 GHz`, `25` kadencer)  
**Spektral / Tidslig Opløsning:** Fin-spektral `2,794 Hz` / `18,25 s` pr. integration (`ABACAD`, `6` scans pr. kadence)  
**Prøveomfang (Spor N36 alene):** `46` 6-scans-kadencer (`21` `GBT_C` + `25` `GBT_X`), `276` scans, `26` unikke TESS-transitterende exoplanetværter (`20` dual C+X på samme stjerne, `5` kun X-bånd, `1` kun C-bånd), `26/26` Gaia DR4-afstande (`36,81–6.050,55 pc`), **`5.824`** rensede blokke (`266,5572 MHz` ren båndbredde)  
**Forenet Høj-Opløsnings-Resultat (`N11A–N34 + N36`):** **`431` unikke stjerner** på tværs af `1,1–11,1 GHz` (`L+S+C+X`, `2.706` scans, **`51.264` rensede blokke**, `2.349,8203 MHz`, `163` exoplanetværter) med **`0` uopklarede ETI-signaler**  
**Prospektiv Blind-Lås:** `locked_utc == sealed_utc = 2026-12-04T00:09:00.751093+00:00`  

---

## Almindelig Dansk Opsummering

Efter at Spor N35 (`N35B`) nåede milepælen på 250 stjerner for ultrakorte impulser under `0,80%`, udvider **Spor N36 (`N35A`)** vores finspektrale radioundersøgelse op i **højere radiofrekvenser (`4–11 GHz`)**, som ikke tidligere er blevet undersøgt i vores L- og S-bånds-kampagner (`1,1–3,9 GHz`).

Vi har gennemlyst **46 fulde GBT 100 m ABACAD-måleserier** (`276` rå observationsfiler på i alt **`16.581,50 GiB` / `16,19 TiB`**) rettet mod **26 helt nye, tidligere uundersøgte TESS-exoplanetværter**, hvor alle 26 stjerner har præcise afstande fra **Gaia DR4** (`36,81` til `6.050,55 parsec`), og **20 af stjernerne blev målt både i C-båndet (`4–8 GHz`) og X-båndet (`8–11 GHz`)** på samme stjerne.

Resultaterne kort fortalt:
- **Ultra-stille højfrekvent radiomiljø:** I modsætning til de tæt trafikerede L- og S-bånd under `3 GHz` viste `4–11 GHz` sig ekstremt rent med kun **`0,0092%`** gennemsnitlig `>5σ`-støjbelægning på tværs af **5.824 rensede frekvensblokke**. Kun én enkelt blokrække (`HE3_8666` på `TIC341544930` i X-båndet) blev automatisk sprunget over pga. flad/nul varians i et enkelt scan, hvilket gav `45 × 128 + 64 = 5.824` rensede blokke.
- **4 specialiserede AI/statistiske søgekanaler med blind-låst tærskel:** Vores 4-kanals pipeline (`G1` plasmabreddet drift, `G2` parabolisk dechirp, `G3` harmonisk spektralkam `v2`, `G4` tidslig OOK-pakke) opnåede **`97,00%`** gennemsnitlig signalgenfinding i `2.000` kalibreringsforsøg på virkelige C/X-bånd-støjdata (`G1: 91,50%`, `G2: 99,75%`, `G3: 98,75%`, `G4: 98,00%`) mod **`0,00%` falsk-positiv-rate** på ren baggrundsstøj og **`0,00%`** for en traditionel fast-drift 1-bin baseline.
- **Nul ukendte teknosignaturer (`0` triggers / `16` inspicerede haler):** Ingen af de `46` måleserier udløste et Stage 2-alarmkrav. Alle toppunkter under tærsklen (`Top 16 Sub-Gate Tails`, 4 pr. kanal) blev gennemgået i Stage 3 og vist at være ren kosmisk/instrumentel støj eller synkron bredbånds-RFI (`16/16` afklaret, **`0` uafklarede ETI-signaler**).
- **Endnu skarpere samlet grænse under `0,50%` over hele `1,1–11,1 GHz`:** Forenet med de tidligere `405` L+S-bånd-stjerner når vi nu op på **`431` unikke stjerner** (`163` exoplanetværter, **`51.264` rensede radioblokke**). Den bayesianske 95% øvre grænse for smalbåndede radiosignaler falder nu til **`0,46289%` EFF (`0,44440%` RAW)** på stjerneniveau, **`1,20784%` EFF** for exoplanetværterne og **`0,00388%` EFF** pr. renset frekvensblok.

---

## 1. Videnskabeligt Formål, Måludvælgelse & Schelling-Arkitektur

### 1.1 Panchromatisk Udvidelse til C- og X-båndet
L- og S-båndet (`1,1–3,9 GHz`) er hårdt belastet af GNSS-, radar- og satellit-RFI og lider under stærkere interstellær spredning og diffraktion (`~ ν^{-2}..ν^{-4}`). I Spor N36 flyttes vores finkornede (`~2,794 Hz`, `18,25 s`) **4-kanals informationssøgning** op i `3,95–11,10 GHz` over fire 100%-verificerede Schelling-frekvenser pr. båndfamilie:

| Vindue | Bånd | Centerfrekvens (MHz) | Fysisk / Strategisk Betydning | Rensede Blokke | Middel >5σ RFI (%) |
| :--- | :--- | ---: | :--- | ---: | ---: |
| `PI_HI_4462` | `GBT_C` | `4.462,3363` | π × Neutral Brint (`π × 1420,4058 MHz`) | `1.344` | `0,00926%` |
| `CH3OH_6668` | `GBT_C` | `6.668,5192` | Metanol (`CH3OH`) kosmisk maserovergang | `1.344` | `0,00830%` |
| `HE3_8666` | `GBT_X` | `8.665,6499` | Ioniseret Helium-3 (`3He+`) hyperfin overgang | `1.536`* | `0,00818%` |
| `RAS_10650` | `GBT_X` | `10.650,0000` | Beskyttet ITU Radio Astronomy (`10,6–10,7 GHz`) | `1.600` | `0,01095%` |
| **Samlet N36** | `C + X` | `3,95–11,10 GHz` | **4 højfrekvente Schelling-vinduer** | **`5.824`** | **`0,00920%`** |

*\*Bemærkning:* `TIC341544930 (GBT_X)` sprang `HE3_8666` (`64` blokke) over pga. nul/flad varians i et enkelt HDF5-scan, så `45 × 128 + 64 = 5.824` rensede blokke svarende til `266,5572 MHz` ren båndbredde.

### 1.2 Stikprøve & Geometri (Stage 0 Manifest)
- **Kilde:** Breakthrough Listen `bl_tess` offentlige open-data HDF5/Filterbank arkiver fra Green Bank Observatory (`GBT 100 m`).
- **Stikprøvestørrelse:** `46` fulde 6-scans `ABACAD`-kadencer (`21` `GBT_C` + `25` `GBT_X`, `276` scans) på **`26` unikke TESS-exoplanetværter**: `20` med både `GBT_C` og `GBT_X`, `5` kun med `GBT_X` og `1` kun med `GBT_C`.
- **100% Uafhængig fra tidligere N11A–N34:** Alle `26` stjerner ligger mindst **`1.031,01"` (`17,18'`)** fra alle `405` tidligere fin-spektrale stjerner (`>= 300"` krav), og intern parvis afstand inden for Spor N36 er mindst **`3.702,64"`** (fraset `C`/`X` Dual-Band på samme stjerne).
- **Gaia DR4 Afstande:** `26/26` stjerner har verificeret Gaia DR4 parallakse/afstand fra **`36,81 pc`** (`TIC359496368`) til **`6.050,55 pc`** (`TIC160268701`), med fysisk `10σ` smalbånds-EIRP-følsomhed ned til **`1.120,98 GW`** (`median = 31.078,95 GW` for `W1` og `62.157,90 GW` for `G4` tidslige pakker).
- **Streaming-økonomi:** Fjernarkivet rummer `16.581,5031 GiB` (`16,1929 TiB`), hvoraf vores selektive HDF5 range-streamer kun hentede **`28,7728 GiB`** — en båndbreddebesparelse på **`576,29×`**.

---

## 2. Prospektiv Blind-Lås & Kalibreringsbenchmark (`2.000` Trials)

Alle parametre og kildefiler blev låst **før** Stage 2-kørslen via `METHOD_LOCK.json` og `IMPLEMENTATION_LOCK.json`:
- **Tidsstempel:** `locked_utc == sealed_utc = 2026-12-04T00:09:00.751093+00:00` (før Stage 2 `2026-12-04T01:57:07.662879+00:00` og Stage 3 `2026-12-04T01:58:52.003662+00:00`).
- **SHA-256 integritet:**
  - `stage0_n36_build_cxband_manifest.py` (`19.263 B`): `70a65389b5c6d2812dfa781f4ee036432f6b877dc310d6ff1ced5c69f7dd1b29`
  - `n36_cxband_info_radio_analyzer.py` (`62.120 B`): `8ccbc82fe815c85b166a5f57118d8b3b1d5beadbc2ac1770671218602196dbed`
  - `n36_gbt_cxband_46cadence_manifest.json` (`259.817 B`): `da93c928417a02ee8e36a2277a5b98c849af94dcc5fe67e398a902c0838cb36d`

### 2.1 Kalibreret Signalgenfinding på Ægte C/X-Støj (`N36_ANALYZER_SUMMARY.json`)
| Testfamilie | Antal Forsøg | Pipeline Gate | Opnået Recall / FPR | Klassisk 1-bin Baseline | Status |
| :--- | ---: | :--- | ---: | ---: | :--- |
| `G1` Plasma-breddet drift | `400` | `ON >= 14,0σ`, `OFF < 5,0σ` | **`91,50%`** (`366/400`) | `0,0%` | Verificeret |
| `G2` Parabolisk dechirp | `400` | `ON >= 14,0σ`, `OFF < 5,5σ` | **`99,75%`** (`399/400`) | `0,0%` | Verificeret |
| `G3` Spektralkam (`v2`) | `400` | `ON >= 14,0σ`, `OFF < 10,0σ` | **`98,75%`** (`395/400`) | `0,0%` | Verificeret |
| `G4` Tidslig OOK-pakke | `400` | `ON >= 6,8σ`, `OFF < 6,0σ` | **`98,00%`** (`392/400`) | `0,0%` | Verificeret |
| **Gennemsnitlig Signal-Recall** | `1.600` | Prospektivt mål `>= 94%` | **`97,00%`** | **`0,0%`** | **Bestået** |
| **`NULL_NOISE` (ren baggrund)** | `400` | `0%` tilladt FPR | **`0,00%`** (`0/400`) | `0,0%` | **Bestået (`0` FP)** |

*(Se visuel kalibrering og båndopdeling i `figures/fig_n36_01_cxband_4ch_benchmark.png`.)*

---

## 3. Produktionsresultat & Stage 3 Forensic Halegennemgang

På tværs af alle `46` GBT C/X-kadencer (`5.824` rensede blokke, `26` unikke stjerner) registrerede pipelinen **`0` Stage 2 triggers** (`0` i `GBT_C`, `0` i `GBT_X`). For fuldstændig dokumentation auditerede Stage 3 derfor de **top 4 højeste sub-gate observationer for hver kanal (`16` rækker i alt)** i `N36_STAGE3_FORENSIC_VETTING.csv` og `N36_SUBGATE_TAIL_AUDIT.csv`:

- **`G1` (Gate `14,0σ`):** Max `ON2 = 6,180σ` (`TIC160268701`, `HE3_8666`, `OFF = 0,0σ`), efterfulgt af `6,046σ` (`TIC198213332`), `5,451σ` (`TIC154872375`), `5,436σ` (`TIC154840461`) — alle langt under tærsklen.
- **`G2` (Gate `14,0σ`):** Max `ON2 = 4,724σ` (`TIC159510109`, `PI_HI_4462`, `OFF = 0,0σ`), efterfulgt af `4,656σ`, `4,644σ`, `4,538σ`.
- **`G3` (Gate `14,0σ`):** Max `ON2 = 7,034σ` (`TIC198213332`, `RAS_10650`, `OFF = 5,571σ`), efterfulgt af `6,974σ`, `6,962σ`, `6,788σ` — typisk bredbåndet støj- eller OFF-korreleret variation langt fra `14,0σ`.
- **`G4` (Gate `6,8σ`):** Max `ON2 = 5,879σ` (`TIC198213332`, `RAS_10650`, `OFF = 5,500σ`), efterfulgt af `5,821σ` (`TIC470315428`), `5,775σ` (`TIC154089169`), `5,738σ` (`TIC198213332`).

Alle `16/16` sub-gate spidser er afklaret med `0` uafklarede teknosignaturer (`SUB_GATE_TAIL`), hvilket ses direkte i `figures/fig_n36_02_on_off_diagnostic_4ch.png` og `figures/fig_n36_05_stage3_tail_audit_and_rfi.png`.

---

## 4. Statistisk Lukning: Forenet `431`-Stjernes `L+S+C+X`-Grænse Under `0,50%`

| Kohorte | `n_raw` | `n_eff` (`recall`) | `k` (ETI) | Jeffreys 95% øvre (`f_95`) | Uniform Bayes 95% (`f_95`) |
| :--- | ---: | ---: | ---: | ---: | ---: |
| **Forenet All-Sky L+S+C+X (`431` Stjerner EFF)** | **`431`** | **`413,733`** | **`0`** | **`0,46289%`** | **`0,71973%`** |
| **Forenet All-Sky L+S+C+X (`431` Stjerner RAW)** | `431` | `431,000` | `0` | `0,44440%` | `0,69106%` |
| **All-Sky Exoplanetværter L+S+C+X (`EFF`)** | `163` | `157,809` | `0` | **`1,20784%`** | `1,86869%` |
| **Alle Fine Radioblokke L+S+C+X (`EFF`)** | **`51.264`** | `49.455,578` | `0` | **`0,00388%`** | `0,00606%` |
| **N36 Unikke TESS-stjerner (`4–11 GHz`, EFF)** | `26` | `25,220` | `0` | `7,26305%` | `10,79684%` |
| **N36 GBT X-bånd (`7,80–11,10 GHz`, EFF)** | `25` | `24,250` | `0` | `7,53942%` | `11,18751%` |
| **N36 GBT C-bånd (`3,95–8,20 GHz`, EFF)** | `21` | `20,370` | `0` | `8,89279%` | `13,08017%` |
| **N36 Dual C+X på Samme Stjerne (`EFF`)** | `20` | `19,400` | `0` | `9,31054%` | `13,65762%` |
| **N36 Rensede C/X-Blokke (`EFF`)** | `5.824` | `5.649,280` | `0` | `0,03399%` | `0,05301%` |

*(Effektiv stikprøve for N36: `0,9700 × n_raw`; forenet mod tidligere `405` L+S-stjerner med `n_eff = 388,513` og `45.440` blokke med `n_eff = 43.806,298`.)*

---

## 5. Visuelle Figurer & Post-Push Verification

Alle 6 figurer i `figures/` (`300 DPI`) er visuelt inspiceret og registreret i `results/VISUAL_REVIEW_N36.json` (`all_passed: true`):
1. `fig_n36_01_cxband_4ch_benchmark.png` — 4-kanals `2.000`-trial benchmark vs. klassisk 1-bin baseline + C vs. X følsomhed (`97,00%` recall, `0,00%` null FPR).
2. `fig_n36_02_on_off_diagnostic_4ch.png` — 4-kanals ON-2nd vs. OFF-max diagnostik over alle `46` kadencer (`0` triggers).
3. `fig_n36_03_cxband_tess_sky_and_schelling.png` — `431`-stjernes himmelprojektion (inkl. 26 nye TESS-stjerner med Dual C+X markering) og fuld `10`-vinduers Schelling-dækning fra `1,42` til `10,65 GHz`.
4. `fig_n36_04_431star_lscx_prevalence.png` — Statistisk udvikling fra N22 (`100`) over N34 (`405`) til N36 (`431` stjerner, `0,463%` EFF), `163` exoplanetværter og `51.264` blokke.
5. `fig_n36_05_stage3_tail_audit_and_rfi.png` — Top `16` sub-gate haler sikkert under gates (`0` uafklarede) og ekstremt lav 4–11 GHz RFI-belægning (`0,0082%–0,0111%` median).
6. `fig_n36_06_cutouts_and_eirp_cx.png` — `2D` `ABACAD` (`96 × 256`) spektrale udsnit for `TIC154089169` på tværs af alle `4` C/X-Schelling-vinduer samt fysisk `10σ` EIRP-følsomhed (`36,81–6.050,55 pc`, ned til `1,121 TW`).

Alle filer er synkroniseret 1:1 mellem arbejdsområde, `setisearch`-git-mappen, release-arkivet og verificeret post-push af den rene standardbiblioteks-audit: **`N36_GBT_CXBAND_4_11GHZ_AUDIT: 12/12 PASSED`**.
