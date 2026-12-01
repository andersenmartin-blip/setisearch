# Spor N29 — 100-Stjerners All-Sky Sub-Millisekund (`< 2,00 %`) Informationsbærende Radio-SETI Census (`25` Urørte GBT 100m Stjerner / `150` Skanninger / `>20,13` Mia. Rå Pixels Forenet)

**Kampagne:** `SPOR_N29_100STAR_SUB2PCT_ALLSKY_SUBMS_INFO_PULSE_SETI`  
**Dato:** `2026-12-01`  
**Teleskop & Arkiv:** *Green Bank Telescope (GBT 100m)* L-bånd (`15` stjerner, `1,31–1,74 GHz`) og S-bånd (`10` stjerner, `2,16–2,53 GHz`) i Breakthrough Listen hurtigtids-arkiv (`.0001.h5`, `dt = 349,525 µs`, `375,0 MHz` bredbånd) + forenet med **Spor N23 (`50` stjerner)** og **Spor N27 (`25` sydlige Parkes 64m stjerner)** $\rightarrow$ **`100` stjerner / `600` skanninger / `20.132.659.200` rå pixels (`>20,13` mia.)**  
**Revisionstatus:** `N29_100STAR_SUB2PCT_SUBMS_AUDIT: 12/12 PASSED`  
**Eksterne Kontakter (`external_contacts`):** `0`  

---

## Almindelig Dansk Opsummering

Mens vi venter på de friske **Gaia DR4-data i morgen den 2. december 2026** (hvor vores automatiske udløser `task-31675` står klar kl. `11:15`, `11:45`, `12:15`, `12:45`, `13:15` og `13:45`), har vi med **Spor N29** taget det afgørende næste skridt i sub-millisekund-sporet efter hurtige, informationsbærende radiosignaler:

1. **Hvad vi søgte efter og hvorfor det betyder noget:** Traditionelle SETI-analyser lægger data sammen over mange sekunder og ser derfor *bort* fra både lynkorte kodepulser under et millisekund, hurtige periodiske fyr og stærkt spredte signalpakker (`0,00 %` genfinding i vores benchmark!). Her leder vi direkte efter signaler, der teknisk kan bære tæt information — hurtige periodiske fyr (`P1`), interstellart spredte enkeltpulser (`P2`), bredbåndede digitale pakkeudbrud (`P3`) og kodede ikke-periodiske pulstog (`P4`).
2. **25 helt friske, urørte stjerner fra GBT 100m (`375 MHz` ved `349,5 µs`):** Ingen af disse `25` stjerner var tidligere undersøgt i vores sub-ms-række (**Spor N23** eller **Spor N27**), og alle ligger mindst `1,27°` (`4.585,1"`) fra hinanden og mindst `3,73°` (`13.423,8"`) fra alle `75` tidligere sub-ms-stjerner. Udvalget blev håndplukket med præ-DR4 videnskabelig prioritet:
   - **`4` Earth Transit Zone (`ETZ ±5 kyr`) stjerner** (`HIP13258`, `HIP33537`, `HIP22715`, `HIP13601`) — stjerner, hvor en observatør kan se Jorden passere foran Solen;
   - **`20` bekræftede exoplanet-værter** med i alt **`36` planeter** (`GJ 251` på `5,58 pc`, `HN Lib`, `GJ 581`, `GJ 393`, `GJ 514`, `Gl 49`, `υ And` med `RUWE = 7,25`, `HD 190360`, `TOI-5789` med `4` planeter m.fl.);
   - **`3` høje astrometri-afvigelser (`RUWE >= 1,4`)** inkl. `HIP96100` på `5,76 pc` (`RUWE = 1,682`), `HIP71253 / HN Lib` (`RUWE = 1,443`) og `HIP7513 / υ And` (`RUWE = 7,247`).
3. **100 % RAM-streaming uden skrammelfiler:** Alle `150` scanninger (`159,22 GiB` på serveren) blev streamet direkte i arbejdshukommelsen (`3,394 GiB` via `HTTP Range`) = **`5.033.164.800` rå sub-ms pixels (`>5,03` mia.)**, uden at efterlade `.h5`- eller `.npy`-filer på harddisken.
4. **Høj præcision i `2.000` blindtests:** På ægte støjbaggrund fra `HIP65859 D1` (`1,37 %` RFI) fangede algoritmen **`96,56 %` af de indsprøjtede informationssignaler** (`P1=96,75 %`, `P2=96,00 %`, `P3=98,25 %`, `P4=95,25 %`) med **`0,00 %` falske positiver (`0/400`)**, mens den klassiske 18-sekunders-reference lå på **`0,00 %`**.
5. **Fuld Stage 3-gennemgang (`0` uopklarede teknosignaturer):** Alle `25` stjerner gav **`0` Stage 2 ABACAD-triggere** (de `16` stærkeste under-tærskel-haler i `P1–P4` matchede identisk jordisk støj i `OFF`-scanningerne). Resultat: **`0` eksterne kontakter (`0 ETI`)**.
6. **Historisk `< 2,00 %` (`sub-2%`) All-Sky milepæl på `100` stjerner:** Ved at forene **Spor N23 (`50`) + Spor N27 (`25`) + Spor N29 (`25`)** dækker vores sub-millisekund-eftersøgning nu **`100` uafhængige stjerner** (`72` nord/GBT + `28` syd/Parkes, **`93` exoplanetværter**, **`600` scanninger**, **`20.132.659.200` rå pixels = over `20,13` milliarder pixels**). Den øvre Bayesianske 95%-grænse falder dermed for første gang **under `2,00 %`** på begge opgørelsesmål:
   - **Fuldstændighedsvægtet (`n_eff = 97,124`, `k = 0`):** **Jeffreys $f_{95} = \mathbf{1,95318\,\%}$** (`Uniform = 3,00686 %`) — **SUB-2%!**
   - **Rå optælling (`N = 100`, `k = 0`):** **Jeffreys $f_{95} = \mathbf{1,89769\,\%}$** (`Uniform = 2,92252 %`) — **SUB-2%!**
   Sammen med **Spor N28 (`205` stjerner, `0,980 %` sub-1% i smalbånds L+S)** står hele Breakthrough Listen-pipelinen knivskarpt klar til **Gaia DR4 i morgen den 2. december 2026**.

---

## 1. Stage 0 — Målsætning, Stråle-Uafhængighed og Prospektiv Forsegling

*Script:* [`scripts/stage0_n29_build_gbt_subms_manifest.py`](scripts/stage0_n29_build_gbt_subms_manifest.py)  
*Låst manifest:* [`inputs_n29_20261201/n29_gbt_subms_manifest.json`](../../inputs_n29_20261201/n29_gbt_subms_manifest.json)

Alle `75` tidligere sub-ms-stjerner (`50` i N23 + `25` i N27, `167` navnevarianter) blev indlæst og strengt ekskluderet både på navn og vinkelafstand (`>= 300"`). Fra `N24_PREINDEXED_PRIORITY_RADIO.csv` og `N24_BL_MASTER_GAIA_CATALOG.csv` blev `4.983` GBT-kandidater prioriteret i fire lag (`T1 ETZ ±5 kyr`, `T2 Exoplanet Hosts`, `T3 High-RUWE >= 1.4 / NSS`, `T4 Nearby FGKM`), og de første `25` live HTTP `HEAD 200` + `Accept-Ranges: bytes` + HDF5 chunk-verificerede (`chunks=(2048,1,512)`, `tsamp=349.525 us`, `32768 x 1024`) `ABACAD`-kadencer blev låst:

- **Antal stjerner / skanninger:** `25` GBT 100m stjerner (`15` L-bånd + `10` S-bånd) / `150` `.0001.h5` skanninger (`159,22 GiB` remote, `5.033.164.800` rå sub-ms pixels)
- **Videnskabelige kohorter i N29:** `4` `ETZ ±5 kyr`, `20` exoplanetværter (`36` planeter), `3` med Gaia DR3 `RUWE >= 1,4` (`HIP7513 = 7,247`, `HIP96100 = 1,682`, `HIP71253 = 1,443`), afstand `5,5846–26,7894 pc`
- **Stråle-uafhængighed (Gaia DR3):**
  - Mindste indbyrdes par-afstand i N29: **`4.585,10"`** (`1,274°`, krav `>= 300"`)
  - Mindste afstand fra alle `25` N29-stjerner til alle `75` N23+N27-stjerner: **`13.423,80"`** (`3,729°`, krav `>= 300"`)
- **Prospektiv blindforsegling:**
  - Dry-run (`HIP33537` S-bånd + `HIP13258` L-bånd + `400` forsøg) leverede **`95,00 %` middel-genfinding**, **`0,00 %` Null FPR (`0/80`)**, **`0,00 %` Classical 18s**.
  - Herefter blev [`METHOD_LOCK.json`](METHOD_LOCK.json) og [`IMPLEMENTATION_LOCK.json`](IMPLEMENTATION_LOCK.json) kryptografisk forseglet (`2026-12-01T12:02:44.698499+00:00`, strengt før produktionens afslutning `2026-12-01T13:01:23.996773+00:00`), og ingen låst fil blev ændret bagefter.

---

## 2. Stage 1 & 2 — 4-Kanals Sub-ms Signalgenkendelse & `2.000`-Forsøgs Benchmark

*Script:* [`scripts/n29_gbt_subms_info_pulse_analyzer.py`](scripts/n29_gbt_subms_info_pulse_analyzer.py)  
*Opsummering:* [`results/N29_SUBMS_SUMMARY.json`](results/N29_SUBMS_SUMMARY.json)

Samtlige `100` stjerner i N23 (`50`), N27 (`25`) og N29 (`25`) er kørt gennem præcis samme blinde `64`-subbånds-pipeline (`1.024` RFI-rensede rå kanaler $\rightarrow$ `64 x 5,859375 MHz`, `375,0 MHz` ved `dt = 349,525 µs`):

| Kanal / Klasse | Beskrivelse | `N29` GBT Genfinding (`400` forsøg hver) | Klassisk `18 s` Genfinding |
| :--- | :--- | :---: | :---: |
| **`P1_PERIODIC_BEACON_FFT`** | Wilson-Hilferty harmonisk-summeret FFT (`0,5–1.000 Hz`, spredningskorrigeret) | **`96,75 %`** | `0,00 %` |
| **`P2_DISPERSED_ANTIDISPERSED_PULSE`** | Eatough Zero-DM renset `8×8` subbånds dedispersion (`DM` `+` & `-`) | **`96,00 %`** | `0,00 %` |
| **`P3_SUBBAND_DIGITAL_PACKET`** | Lokaliseret 2D telemetripakke (`1,4–22,4 ms` $\times$ `5,86–46,9 MHz`) | **`98,25 %`** | `0,00 %` |
| **`P4_NONPERIODIC_CODED_PPM_TRAIN`** | Spredt aperiodisk kodet PPM / sparsom multi-puls sekvens | **`95,25 %`** | `0,00 %` |
| **Gennemsnit (Signal-klasser `P1–P4`)** | Kalibreret på ægte støjskabelon `HIP65859 D1` (`1,37 %` RFI) | **`96,562 %`** | **`0,00 %`** |
| **`NULL_NOISE_FPR`** | Ren bootstrap-støj uden indsprøjtning (`400` kadence-forsøg) | **`0,00 %` (`0/400`)** | `0,00 %` (`0/400`) |

- **Fysisk følsomhed (`SEFD = 10 Jy` på GBT 100m, `4×` dybere end Parkes `40 Jy`):**
  - `8,5σ` sub-ms puls-fluens: **`0,05803 Jy ms`** (ensartet for alle `25` GBT-stjerner)
  - `8,5σ` Peak EIRP-grænse: **`2,323 × 10^8 GW`** (`HIP33226 / GJ 251`, `5,58 pc`, `E_iso = 81,20 TJ`) til median **`1,984 × 10^9 GW`** (`693,3 TJ`)
- **RFI-hygiejne & Klassisk komparator-note:** L-båndets rensede skanninger havde typisk kun `1,4–5,2 %` maskerede kanaler (med enkelte høj-RFI-retninger op til `62,5 %` på `HIP29432`), mens S-bånd lå på `9,7–27,3 %`. Den klassiske `18 s`-komparator registrerede ét enkeltstjernetilfælde (`classical_triggers_total = 1`, `HIP29432` pga. en enlig `A3`-spids `10,173σ` med `A1=1,62σ`, `A2=6,26σ`), mens `N29` ABACAD sub-ms-pipeline havde **`0` Stage 2-triggere**.

---

## 3. Stage 3 — Zero-Forced-Negatives Eftersyn & `100`-Stjerners (`< 2,00 %`) All-Sky Milepæl

*Script:* [`scripts/stage3_n29_forensic_vetting.py`](scripts/stage3_n29_forensic_vetting.py)  
*Resultater:* [`results/N29_STAGE3_SUMMARY.json`](results/N29_STAGE3_SUMMARY.json) · [`results/N29_SUBGATE_TAIL_AUDIT.csv`](results/N29_SUBGATE_TAIL_AUDIT.csv) · [`results/N29_PREVALENCE_COHORTS.csv`](results/N29_PREVALENCE_COHORTS.csv)

- **Stage 2-triggere:** **`0`** (verificeret i `N29_TRIGGER_RAW_FORENSICS.json = {}`).
- **Top `16` sub-tærskel-haler (`4` pr. kanal `P1–P4`):** Samtlige `16/16` (`HIP33226`, `HIP33537`, `HIP7513`, `HIP99452`, `HIP51317`, `HIP89474`, `HIP38228`, `HIP22715`, `HIP81375`, `HIP29432`, `HIP98698`) udviste stærk symmetrisk `OFF`-tilstedeværelse (`OFF = 10,40–698,15σ`) $\rightarrow$ `SUB_GATE_OFF_VETTED_RFI`.
- **Uopklarede ETI-kandidater:** **`0`** (`external_contacts = 0`).

### Bayesiansk 95%-Øvre Grænse (`Jeffreys Beta(0.5, n_eff + 0.5)` & `Uniform Beta(1, n_eff + 1)`)

| Kohorte | `N_raw` | `N_eff` | `k` | Jeffreys $f_{95}$ | Uniform $f_{95}$ |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **`N29_ALL_25_EFF`** (Nye GBT `15 L + 10 S`) | `25` | `24,140` | `0` | **`7,57195 %`** | `11,23339 %` |
| `N29_EXOPLANET_HOSTS` (`36` planeter) | `20` | `19,312` | `0` | **`9,35020 %`** | `13,71228 %` |
| `N29_DIST_LE_15PC` | `10` | `9,656` | `0` | **`17,61372 %`** | `24,50666 %` |
| `N29_ETZ_5KYR` | `4` | `3,862` | `0` | **`37,19357 %`** | `45,99489 %` |
| `N29_HIGH_RUWE_GE_1P4` | `3` | `2,897` | `0` | **`45,45205 %`** | `53,64103 %` |
| **`COMBINED_NORTH_GBT_72STAR_EFF`** (`N23 47 + N29 25`) | `72` | `69,877` | `0` | **`2,70170 %`** | `4,13856 %` |
| **`COMBINED_SOUTH_PARKES_28STAR_EFF`** (`N23 3 + N27 25`) | `28` | `27,247` | `0` | **`6,74623 %`** | `10,06247 %` |
| **`COMBINED_ALLSKY_SUBMS_EXO_EFF`** (All-Sky Exoplanetværter) | `93` | `90,350` | `0` | **`2,09767 %`** | `3,22620 %` |
| **`COMBINED_ALLSKY_SUBMS_100STAR_EFF` (SUB-2% VÆGTET)** | **`100`** | **`97,124`** | **`0`** | **`1,95318 %`** | **`3,00686 %`** |
| **`COMBINED_ALLSKY_SUBMS_100STAR_RAW` (SUB-2% RÅ)** | **`100`** | **`100,000`** | **`0`** | **`1,89769 %`** | **`2,92252 %`** |

---

## 4. Visuelle Figurer (300 DPI, 6/6 Verificeret)

Alle `6` figurer i [`figures/`](figures) er manuelt inspiceret via `read_file` og godkendt i [`results/VISUAL_REVIEW_N29.json`](results/VISUAL_REVIEW_N29.json) (`PASSED`, `6/6`):

- [`fig1_n29_100star_allsky_subms_map.png`](figures/fig1_n29_100star_allsky_subms_map.png) (`681.948 B`) — All-Sky Aitoff-kort over alle `100` sub-ms-stjerner (`N23 + N27 + N29 = 600` skanninger, `20,13` mia. pixels).
- [`fig2_n29_benchmark_p1_p4_vs_classical.png`](figures/fig2_n29_benchmark_p1_p4_vs_classical.png) (`354.030 B`) — `2.000`-forsøgs benchmark (`96,56 %` snit vs `0,00 %` klassisk, `0,00 %` Null FPR) + `N23/N27/N29`-konsistens.
- [`fig3_n29_100star_sub2pct_prevalence_milestone.png`](figures/fig3_n29_100star_sub2pct_prevalence_milestone.png) (`431.759 B`) — Bayesiansk stige fra `N23 (50)` over `N23+N27 (75)` til **`100`-stjerners `< 2,00 %` milepælen (`1,953 %` eff / `1,898 %` rå)**.
- [`fig4_n29_stage2_trigger_and_tail_distributions.png`](figures/fig4_n29_stage2_trigger_and_tail_distributions.png) (`748.306 B`) — ON vs OFF fordeling over alle `25` GBT-stjerner i `P1–P4` og de `16` eftersete sub-tærskel-haler.
- [`fig5_n29_eirp_fluence_and_rfi_budget.png`](figures/fig5_n29_eirp_fluence_and_rfi_budget.png) (`519.517 B`) — Peak EIRP vs afstand over alle `100` stjerner (`Parkes 40 Jy` vs `GBT 10 Jy`) samt `N29` kanalmaskering.
- [`fig6_n29_pre_dr4_readiness_synthesis.png`](figures/fig6_n29_pre_dr4_readiness_synthesis.png) (`441.363 B`) — Samlet Præ-Gaia-DR4 dual-mode status: **`205`-stjerners smalbånds (`0,980 %`)** + **`100`-stjerners sub-ms (`1,953 %`)**.

---

## 5. Arkivhygiejne, Reproduktion & `12/12` Revision

- Ren Python stdlib-revision: `/usr/bin/python3 -S scripts/audit_n29_100star_sub2pct_subms.py` $\rightarrow$ **`N29_100STAR_SUB2PCT_SUBMS_AUDIT: 12/12 PASSED`** (inkl. ikke-rekursiv regression på Spor `N28`).
- Nul `.h5`, nul `.npy`, nul `checkpoints/`, nul `dry_*`, og nul `setisearch/reports/`.
- Kryptografisk filfortegnelse i [`N29_MANIFEST_SHA256.json`](N29_MANIFEST_SHA256.json) samt komplet ZIP-arkiv `archives_n29/SETI_N29_100STAR_SUB2PCT_SUBMS_PULSE_2026-12-01.zip`.
