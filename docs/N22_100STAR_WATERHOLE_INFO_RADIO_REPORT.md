# Spor N22 — `100`-Stjerners Skaleret *Breakthrough Listen* Vandhuls- & Informationsbærende Radio-SETI (`SPOR_N22_100STAR_WATERHOLE_MODULATED_INFO_RADIO_SETI`)

**Dato:** 29. november 2026 · **Status:** **`N22_100STAR_WATERHOLE_RADIO_AUDIT: 12/12 PASSED`** · **`0` verificerede teknosignaturer (`0 ETI`, `external_contacts = 0`)**

---

## Almindelig Dansk Opsummering

* **Hvad ledte vi efter, og hvorfor?**
  Du bad om at gå videre med **informationsbærende klassiske radiosignaler**, fordi en Dyson-kugle i sig selv ikke overfører beskeder. I klassisk radio-SETI leder man typisk kun efter én enkelt, helt skarp og uforanderlig radiobærebølge — lidt som en ren fløjtetone, der står tændt hele tiden. Problemet er, at hvis en civilisation faktisk sender **information** (f.eks. digitale bit-pakker, morse-/tænd-sluk-signaler eller bredbånds-OFDM-data ligesom vores egne routere), så spredes energien ud over tid eller frekvens — og så bliver klassiske søgeprogrammer (`turboSETI`) blinde og misser signalet fuldstændigt (`0,00 %` detektion i vores test).
* **Hvor mange stjerner og hvor meget data?**
  Vi har nu skaleret vores mest finkornede Vandhuls-søgning (`1422–1428 MHz`, lige omkring brintlinjen med `2,79–2,84 Hz` frekvensopløsning) fra `33` stjerner op til præcis **`100` helt uafhængige Mælkevejsstjerner** (min. `466,5"` afstand mellem alle radio-stråler). Det skete ved at streame **`67` helt nye, urørte stjerner** — heraf **`57` bekræftede exoplanetværter** med **`96` planeter** (så det samlede Vandhuls-katalog nu dækker **`69` exoplanetværter og `123` kendte exoplaneter**!) — direkte i computerens arbejdshukommelse (RAM) fra **`402` arkivfiler** hos *Breakthrough Listen* på Green Bank-teleskopet (`5,430 TiB` rå data skåret ned til `20,66 GiB` via `HTTP-Range`, **`269,15×` besparelse** og **nul** midlertidige rådatafiler gemt på disken). Forenet med `N11A` (`9` stjerner) og `N13` (`24` stjerner) udgør det **`600` observationer / `~8,17 TiB` rå radioarkiv / `6.400` rene spektrale blokke (`295,06 MHz` ren båndbredde)**.
* **Den nye 4. informations-kanal (`G4`):**
  Ud over de 3 blinde plet-kanaler fra `N13` (`G1` plasma-udtværing, `G2` parabolisk acceleration fra en exoplanet i kredsløb, `G3` flerfrekvente digitale kamme) tilføjede vi en **splinterny 4. kanal (`G4_TEMPORAL_OOK_PACKET_BURST`)**, der specifikt genkender **digitale tænd/sluk-bitmønstre (*On-Off Keying*) og korte datapakker på `36–73` sekunder**. I vores blindtest over **`2.000` forsøg på ægte teleskopstøj** opfangede vores opgraderede `4`-kanals metode **`96,19 %` i snit** — og hele **`97,75 %` (`391/400`) på den nye `G4`-informationskanal** — ved **`0,00 %` falske alarmer (`0/400`)**, mens klassisk `turboSETI`-stil SETI opfangede **`0,00 %` (`0/1.600`)**.
* **Hvad fandt vi? (`9 -> 0 ETI`, ingen tvungne afvisninger):**
  Søgningsporten udløste præcis **`9` rå Stage 2-alarmer** tværs over de `67` nye stjerner og `4.288` frekvensblokke (`3` i `G2` og `6` i den nye `G4`). Hver eneste blev efterforsket fra bunden (`ZERO FORCED NEGATIVES`), og **alle `9`** viste sig at have håndfaste beviser for jordbaseret støj:
  1. `5` viste sig at være hurtigt drivende jord-/satellit-interferens (`10,6σ–528,8σ`), der fortsatte direkte ind i `OFF`-kontrolskanningerne (`HIP83043` ×2, `HIP64457`, `HIP12493`, `HIP106106`).
  2. `3` lå præcis i det velkendte, vedvarende Green Bank L-bånds-støjkompleks omkring **`1424,986–1425,001 MHz`** (`HIP49699`, `HIP113421`, `HIP98505`) — både med direkte modstykker i `OFF`-skanningerne (`4,30–5,05σ`) og bekræftet live op til `27,4σ` i andre urelaterede kontrolstjerner.
  3. Den sidste (`HIP12781 / VX Ari` @ `1425,29289 MHz`) havde i samme blok en kraftigere `OFF`-kontrolspids (`C1 = 8,50σ`, `g4_off = 10,49σ`) inden for `±4` kanaler.
  4. Derudover verificerede vi alle **`16`** yderste sub-gate-haler (`4` pr. kanal `G1–G4`). Konklusionen er **`0` uafklarede kandidater og `0` verificerede teknosignaturer**.
* **Hvad betyder grænsen?**
  Blandt **`100` stråle-uafhængige nærstjerner og exoplanetesystemer** udsender under **`2,05 %` (effektiv Bayesiansk `95 %` Jeffreys-grænse; `1,90 %` rå)** — og under **`2,93 %` blandt `69` bekræftede exoplanetværter** samt **`0,0324 %` pr. `46 kHz`-blok tværs over `6.400` blokke** — vedvarende eller informations-modulerede smalbånds-radiosignaler ned til **`2,8–94,5 GW` (`2,81 GW` ved Barnards Stjerne; `32,2 GW` ved nærmeste nye stjerne)** i Vandhullet under observationerne.

---

## 1. Prospektiv Blind Lås & RAM-Streamet Dataindsamling (`Stage 0 -> Stage 3`)

- **Prospektiv forsegling (før fuld produktion):** [`METHOD_LOCK.json`](METHOD_LOCK.json) og [`IMPLEMENTATION_LOCK.json`](IMPLEMENTATION_LOCK.json) blev kryprografisk forseglet med identisk tidsstempel (`locked_utc == sealed_utc = 2026-11-29T19:14:03.665062+00:00`), fuld SHA-256 af den urørte analysator [`n22_waterhole_info_radio_analyzer.py`](scripts/n22_waterhole_info_radio_analyzer.py) (`eb0112a94ae87ceb007fb1fa1728d29333ec7d1bfb67c0a63bc614b192022a63`) og manifestet `n22_cadence_manifest.json` (`c45da4cd411c531840495296f763162b8623104b21f3097005e340eec76b0879`), efter vellykket `--dry-run` (`96,56 %` på `400` forsøg, `0,96 GiB` RAM, `0,00 %` FPR).
- **Stråle-uafhængig udvælgelse (`Stage 0`):** [`stage0_n22_build_cadence_catalog.py`](scripts/stage0_n22_build_cadence_catalog.py) kombinerede *NASA Exoplanet Archive* (`pscomppars`) og *SIMBAD TAP* med *Breakthrough Listen* GBT L-bånd `list-targets` (`12.087` mål), udelukkede samtlige **`33` eksisterende `N11A+N13`-stjerner** ved både navn og vinkeladskillelse (`< 300"`), og verificerede live `HEAD 200 / Accept-Ranges: bytes` samt `1425,0 MHz` HDF5-headerdækning på alle `402` skanninger. Resultat: **`67` nye stjerner** (`min_beam_separation_arcsec = 466,5"`), heraf **`57` exoplanetværter (`96` planeter)** og **`10` `< 7,72 pc` nabostjerner**.
- **Ren RAM-streaming (`Zero Disk Slabs`):** I produktionskørslen (`11.261,66 s`) strømmede analysatoren præcis de `1.048.576` fin-kanaler omkring `1425,0 MHz` (`1422,3633–1427,5055 MHz`, `2,7940–2,8355 Hz/bin`, `16` tidsintegreringer à `~18 s`) direkte fra `402` fjern-HDF5-filer (`5,4299 TiB` rå) til kun **`20,6587 GiB`** overført (`269,15×` reduktion) med nul `.h5`/`.npy` lagret på disken.

| Samlet Vandhuls-Arkitektur | `N11A` (Baselinje) | `N13` (Opgrad. v2) | **`N22` (Ny 4-Kanals Info)** | **Forenet Vandhuls-Census** |
| --- | --- | --- | --- | --- |
| Antal unikke stråle-uafh. stjerner | `9` (`M`-dværge) | `24` (`A/G/K/M < 9,1 pc`) | **`67` (`57` værter / `10` `< 8 pc`)** | **`100` (`45 M, 36 K, 14 G, 2 F, 3 A`)** |
| Bekræftede exoplanetværter / planeter | `5 / 11` | `7 / 16` | **`57 / 96`** | **`69` værter / `123` planeter** |
| GBT `.0000.h5` `ABACAD`-skanninger | `54` (`0,76 TiB` rå) | `144` (`1,98 TiB` rå) | **`402` (`5,4299 TiB` rå)** | **`600` (`~8,17 TiB` rå)** |
| Rene spektrale blokke (`16.384` ch) | `576` (`26,4936 MHz`) | `1.536` (`70,6932 MHz`) | **`4.288` (`197,8695 MHz`)** | **`6.400` (`295,0563 MHz`)** |
| Detektor-arkitektur | `3` kanaler (`v1`) | `3` kanaler (`v2`) | **`4` kanaler incl. `G4 OOK`** | **Kombineret effektiv vægt `92,553`** |
| Afklarede Stage 2-triggere (`0 ETI`) | `0` | `0` | **`9 -> 0 ETI`** | **`9 -> 0 ETI`** |

---

## 2. Head-to-Head `2.000`-Forsøgs Real-Støj Benchmark vs. Klassisk SETI

Tværs over **`134` rigtige GBT Vandhuls-støjfliser** (udtaget fra alle `67` nye stjerner) blev `4` blind-spot-klasser + ren uinjektet støj (`400` forsøg hver = **`2.000` forsøg**) testet side om side mod klassisk `1`-bins fuld-skanning lineær `turboSETI`-analog:

| Signalmorfologi (Pr. 400 Real-Noise Forsøg) | Spor N22 `4`-Kanals Detektor | Klassisk `1`-Bin Lineær | Hvilke N22-Kanaler Bidrog? |
| --- | --- | --- | --- |
| **`G1`: Gajjar Plasma / Moduleret BW (`10–350 Hz`)** | **`365/400 (91,25 %)`** | `0/400 (0,00 %)` | `G1=365`, `G3=95`, `G4=1` |
| **`G2`: Parabolisk Accelereret Bane-Drift** | **`395/400 (98,75 %)`** | `0/400 (0,00 %)` | `G2=395`, `G4=368`, `G1=2` |
| **`G3`: Fin `OFDM` / Harmonisk Frekvenskam** | **`388/400 (97,00 %)`** | `0/400 (0,00 %)` | `G3=388`, `G1=56`, `G4=46` |
| **`G4` (NY): Temporal `OOK` / Digital Pakke-Burst** | **`391/400 (97,75 %)`** | `0/400 (0,00 %)` | **`G4=391`** (`0` fra `G1–G3`) |
| **Gennemsnit over `1.600` Signalforsøg** | **`96,19 %` (`1.539/1.600`)** | **`0,00 %` (`0/1.600`)** | `4`-kanals blind-spot lukning |
| **`NULL_NOISE_FPR` (`400` Uinjicerede Fliser)** | **`0/400 (0,00 %)`** | `0/400 (0,00 %)` | `0` falske positiver over alle `4` |

Bemærk især **`G4` (`TEMPORAL_OOK_PACKET_BURST`)**: `G1–G3` opfangede **`0/400`**, og klassisk `1`-bin `turboSETI` opfangede **`0/400`**, mens den nye `G4`-informationskanal (`top-4` bit-slot kohærens gated af 3.-lysstærkeste tidsrammes modulationskontrast `>= 2,8σ` over median) opfangede **`391/400 = 97,75 %`** ved `0,00 %` falsk-positiv-rate.

---

## 3. Stage 3 Forensisk Verifikation (`ZERO FORCED NEGATIVES`: `9 -> 0 ETI` + `16` Haletjek)

Alle **`9` Stage 2-triggere** (`3` `G2` + `6` `G4`) samt de **`16`** yderste sub-gate-haler (`4` højeste blokke pr. kanal `G1–G4` i `N22_BLOCK_DIAGNOSTICS.csv`) blev efterforsket deterministisk i [`stage3_n22_forensic_vetting.py`](scripts/stage3_n22_forensic_vetting.py) og [`N22_STAGE3_FORENSIC_VETTING.csv`](results/N22_STAGE3_FORENSIC_VETTING.csv):

| Stjerne | Kanal | Frekvens (`MHz`) | `ON_2ND` | Forensisk Klassifikation (`ZERO FORCED NEGATIVES`) | Konkret Målt Bevis (Cutout / Multi-Stjerne / OFF-Scan) |
| --- | --- | --- | --- | --- | --- |
| `HIP83043` #1 | `G2` | `1426,6295850` | `18,882` | `TERRESTRIAL_DRIFTING_OFF_RFI` | Del af `286,3σ` hurtigtdrivende RFI-spor på tværs af `A1..D1`; cutout `OFF_pix_max = 33,82σ` (`B1=33,8σ, C1=25,1σ, D1=19,8σ`), `OFF48 = 42,60σ`. |
| `HIP83043` #2 | `G2` | `1426,6298118` | `18,720` | `TERRESTRIAL_DRIFTING_OFF_RFI` | Sideflig af samme `286,3σ` RFI-spor med direkte `OFF_pix_max = 33,82σ`, `OFF48 = 42,60σ` i samme 256-bin cutout. |
| `HIP64457` | `G2` | `1426,7576849` | `53,860` | `TERRESTRIAL_DRIFTING_OFF_RFI` | Kraftigt `528,8σ` RFI-spor synligt i `B1 (498σ), A2 (517σ), C1 (495σ), A3 (526σ), D1 (529σ)`; `OFF48 = 1.026,50σ`. |
| `HIP12493` | `G4` | `1424,9948804` | `10,368` | `TERRESTRIAL_DRIFTING_OFF_RFI` | Hurtigtdrivende spor gennem alle 6 skanninger (`B1=11,9σ, C1=10,1σ, D1=19,2σ`; `OFF_pix_max = 19,24σ`) + kendt `1424,995 MHz` GBT-RFI. |
| `HIP106106` | `G4` | `1424,9948605` | `12,170` | `TERRESTRIAL_DRIFTING_OFF_RFI` | Identisk `1424,99487 MHz` (`19,9 Hz` væk fra `HIP12493`); spor i alle `OFF`-scans (`B1=10,5σ, C1=7,6σ, D1=7,2σ`, `OFF_pix_max = 10,55σ`). |
| `HIP49699` | `G4` | `1424,9862293` | `9,935` | `GBT_1425MHZ_RFI_COMPLEX_WITH_OFF` | Persistent GBT `1424,986 MHz` RFI (live i `HIP68469 A1=19,12σ` & `HIP83043 B1=8,51σ`, plus `HIP113421`) + direkte `OFF`-modstykke (`B1=5,05σ @ +4`, `D1 top4=8,03σ`). |
| `HIP113421` | `G4` | `1424,9857217` | `6,972` | `GBT_1425MHZ_RFI_COMPLEX_WITH_OFF` | Samme GBT `1424,986 MHz` RFI-kompleks (`507 Hz` fra `HIP49699`) + direkte `OFF`-modstykke (`B1=4,61σ @ +4`, `D1=3,70σ @ +5`, `C1 top4=4,66σ`). |
| `HIP98505` | `G4` | `1425,0011585` | `12,948` | `GBT_1425MHZ_RFI_COMPLEX_WITH_OFF` | GBT `1425,000 MHz` RFI-kompleks (live i `HIP53985 15,24σ`, `HIP77257 21,71σ/9,68σ`, `HIP31635 5,25σ`) + direkte `OFF`-modstykke (`C1=4,30σ`, `B1 top4=7,24σ`). |
| `HIP12781` | `G4` | `1425,2928922` | `7,499` | `MULTIWIDE_OFF_SCAN_RFI_COUNTERPART` | Fuld `G4`-bank i blok `47` måler `g4_off = 10,49σ` samt lokal `C1` `OFF`-modstykke (`8,50σ / c=3,93σ` i `idx±4` > `A2=7,50 / A3=4,85`; `B1/C1/D1` topper alle ved `@+10`). |

- **Sub-gate ekstremhaler (`16/16`):** Alle `4` øverste sub-gate-blokke pr. kanal (`G1` op til `755,2σ`, `G2` op til `477,3σ`, `G3` op til `156,9`, `G4` op til `979,1σ`) blev afvist korrekt af `ABACAD` `OFF`-veto (`g4_off`/`comb_off` op til hundrede-sigma terrestrisk RFI langs `1:1`-diagonalen). **`unresolved_candidates = 0`**, **`verified_eti_candidates = 0`**.

---

## 4. Forenet `100`-Stjerners Bayesianske Grænser (`Jeffreys Beta(0,5, N_eff+0,5)` & Uniform) & EIRP

| Kohorte / Delmængde | `N_raw` | `N_eff` | `k_unres` | Jeffreys `f_95 (%)` | Uniform `f_95 (%)` | Median `10σ W=1` EIRP (`GW`) |
| --- | --- | --- | --- | --- | --- | --- |
| **`N22` Nye Stjerner (Rå / `4`-Ch Eff.)** | `67` | `67,000 / 64,447` | `0` | **`2,8157 / 2,9251`** | `4,3099 / 4,4741` | `265,913 GW` (`min = 32,23 GW`) |
| **`N22` Kun Ny `G4 OOK/Pakke`-Kanal (`Eff`)** | `67` | `65,493` | `0` | **`2,8793`** | `4,4054` | `531,825 GW` (`4`-slot pakke) |
| **Forenet `100`-Stjerners Vandhul (`Rå`)** | **`100`** | `100,000` | **`0`** | **`1,8977`** | `2,9225` | **`94,530 GW`** (`min = 2,81 GW` `GJ 699`) |
| **Forenet `100`-Stjerners Vandhul (`Eff`)** | **`100`** | **`92,553`** | **`0`** | **`2,0484`** | **`3,1514`** | `2,81–1.407,7 GW` (`<45 pc`; `753 pc` `HIP1692`) |
| **Forenede Exoplanetværter (`123` planeter)** | **`69`** | `64,336` | `0` | **`2,9301`** | `4,4816` | Inkl. `HD 219134` (`6p`), `55 Cnc` (`7p`), `HR 8799` (`4p`) |
| **Forenet Solnabolag (`<= 10 pc` / `<= 25 pc`)** | `46 / 92` | `40,611 / 84,858` | `0` | **`4,5917 / 2,2315`** | `6,9464 / 3,4290` | `<= 10 pc`: `2,81–68,6 GW` |
| **Spektralklasser (`G/K` Sol-typer / `M` / `F/A`)** | `50 / 45 / 5` | `48,113 / 39,626 / 4,814` | `0` | `3,8935 / 4,7024 / 31,4935` | `5,9173 / 7,1086 / 40,2651` | `50` sol-typer + `45` M-dværge |
| **Forenede `6.400` Vandhuls-Blokke (`Rå / Eff`)** | **`6.400`** | **`5.923,418`** | `0` | **`0,03001 / 0,03242`** | `0,04679 / 0,05055` | Median `>5σ` RFI kun **`0,0086 %`** |

---

## 5. Visuelt Verificerede `300`-DPI Figurer (`VISUAL_REVIEW_N22: PASSED`)

1. [`fig_n22_01_4ch_benchmark_vs_classical.png`](figures/fig_n22_01_4ch_benchmark_vs_classical.png): Head-to-head `2.000`-forsøgs benchmark (`91,2 %` `G1`, `98,8 %` `G2`, `97,0 %` `G3`, **`97,8 %` `G4`**, `96,19 %` snit, `0,00 %` Null FPR mod `0,00 %` klassisk `turboSETI`).
2. [`fig_n22_02_injected_waterfalls_g1_g4.png`](figures/fig_n22_02_injected_waterfalls_g1_g4.png): `4 × 6` `ABACAD` real-støj vandfaldsgalleri for `G1–G4`, der bl.a. viser digitale `G4`-bit-slots i `ON`-skanningerne mod ren støj i `OFF`.
3. [`fig_n22_03_unified_100star_sky_and_eirp.png`](figures/fig_n22_03_unified_100star_sky_and_eirp.png): All-sky kort over alle `100` stråle-uafhængige Vandhuls-stjerner (`69` exoplanetværter) og `10σ` EIRP-følsomhed fra `2,81 GW` (`1,83 pc`) til `752,6 pc`.
4. [`fig_n22_04_waterhole_rfi_and_subgate_tails.png`](figures/fig_n22_04_waterhole_rfi_and_subgate_tails.png): Båndpas-renhed tværs over `4.288` blokke (median `>5σ` RFI = `0,0086 %`) og `ABACAD` `OFF`-vetoets eliminering af terrestriske RFI-kamme.
5. [`fig_n22_05_g4_ook_modulation_diagnostics.png`](figures/fig_n22_05_g4_ook_modulation_diagnostics.png): Zoomet beslutningsrum for `G4` (`mod_contrast` vs. `z_g4`), der adskiller alle `400` OOK/pakke-injektioner fra `400` nul-forsøg og himmelstøj, samt `96–99 %` detektion pr. SNR-kvartil.
6. [`fig_n22_06_unified_100star_bayesian_f95.png`](figures/fig_n22_06_unified_100star_bayesian_f95.png): Skaleringsprogression for Bayesianske Jeffreys & Uniform $f_{95}$-grænser fra `6` (`N10`) $\rightarrow$ `9` (`N11A`) $\rightarrow$ `33` (`N13`) $\rightarrow$ **`100` (`N22`: `1,898 %` rå / `2,048 %` eff)** samt **`6.400` blokke (`0,032 %` eff)**.

---

**Fuld reproducerbarhed:** [`N22_UNIFIED_100STAR_CATALOG.csv`](results/N22_UNIFIED_100STAR_CATALOG.csv) · [`N22_CADENCE_SUMMARY.csv`](results/N22_CADENCE_SUMMARY.csv) · [`N22_STAGE3_FORENSIC_VETTING.csv`](results/N22_STAGE3_FORENSIC_VETTING.csv) · [`audit_n22_100star_waterhole_radio.py`](scripts/audit_n22_100star_waterhole_radio.py) (`N22_100STAR_WATERHOLE_RADIO_AUDIT: 12/12 PASSED`).
