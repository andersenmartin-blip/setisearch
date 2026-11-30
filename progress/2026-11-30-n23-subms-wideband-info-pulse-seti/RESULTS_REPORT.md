# Spor N23 — Sub-Millisekund Bredbånds Informationsbærende Radio-SETI Tværs Over Begge Himmelhalvkugler (`50` Stjerner / `300` Skanninger / `>10,07` Mia. Sub-ms Pixels)

**Kampagne:** `SPOR_N23_SUBMS_WIDEBAND_INFO_PULSE_SETI`  
**Dato:** `2026-11-30`  
**Status:** **AFSLUTTET OG VERIFICERET (`N23_SUBMS_WIDEBAND_INFO_PULSE_AUDIT: 12/12 PASSED`)**  
**Resultat:** **`0` uafklarede ETI-kandidater (`0` bekræftede teknosignaturer / `1 -> 0` efter forensisk DM-bowtie Stage 3-opklaring)**  
**Bayesiansk 95 % øvre grænse (`N23_ALL_50`, $N_{\mathrm{eff}} = 48{,}656$):** **Jeffreys $f_{95} = 3{,}85116\,\%$** | **Uniform $f_{95} = 5{,}85459\,\%$**  

---

## Almindelig Dansk Opsummering

I **Spor N23** tog vi skridtet ud af det smalle, langsomme vandhul fra Spor N22 og åbnede en helt ny fysisk akse i jagten på **informationsbærende radiosignaler fra andre civilisationer**: vi strømmede over **10,07 milliarder (`10.066.329.600`) rå sub-millisekund radiopixels** ved `349,525 µs` tidsopløsning og `375,0 MHz` samtidig båndbredde — **52.224 gange finere i tid og 126 gange bredere i frekvens** end klassiske 18,25-sekunders midlede SETI-søgninger — direkte i RAM via HTTP/HTTPS Range uden at gemme tunge rå `.h5`-filer på disken (`7,583 GiB` hentet ud af `344,37 GiB` rå arkivdata).

1. **Både den sydlige og nordlige himmel dækket (`50` uafhængige stjerner / `300` `ABACAD`-skanninger):** Vi kombinerede `3` sydlige flagskibe fra **Parkes 64m S-band** (`Proxima Centauri` med 2 planeter i `1,30 pc`, `Alpha Centauri A/B` i `1,34 pc`, og `Tau Ceti / HIP 8102` med 4 planeter i `3,65 pc`) med `47` nordlige og ækvatoriale exoplanetværter fra **Green Bank Telescope 100m L-band** (bl.a. `Barnard's Star / GJ 699` med 4 planeter i `1,83 pc`). I alt har `49` af `50` stjerner bekræftede exoplaneter (`83` planeter i alt), alle inden for `25 pc` og adskilt med mindst `8.924,85 buesekunder` (`2,48°`), så ingen nabostjerner deler teleskopstråle.
2. **Hvorfor klassisk SETI var blind — og hvad vores 4 nye kanaler fanger (`97,31 %` mod `0,00 %`):** Når man midler radioobservationer over `18,25 sekunder` som i klassisk smalbands-SETI, udviskes hurtige sub-millisekund informationspulser fuldstændigt (`0,00 %` genfindelse på tværs af `1.600` realistiske signaltest på autentisk *Breakthrough Listen* `GJ699 D1` OFF-støj). Vores prospektivt forseglede 4-kanals detektor (`P1–P4`) genfandt til sammenligning **`96,75 %` (`P1` periodiske FFT-fyrtårne)**, **`97,75 %` (`P2` dispergerede/anti-dispergerede pulser)**, **`99,25 %` (`P3` smalbåndede digitale pakker)** og **`95,50 %` (`P4` ikke-periodiske kodede PPM-pulstog)** — dvs. **`97,312 %` gennemsnitlig detektion** med **`0,00 %` falske positiver (`0/400`)** over `2.000` blindtest.
3. **Én eneste Stage 2-alarm — afgjort entydigt mod Jord-RFI i Stage 3:** Kun én stjerne udløste Stage 2 i den blinde produktion: den røde dværgstjerne **`HIP 109388` (`GJ 849`, `8,80 pc`, `2` planeter)** i kanal `P4_NONPERIODIC_CODED_PPM_TRAIN` (`ON_2nd = 18,852`, `ON_max = 45,295`, `OFF_max = 4,858`). En målrettet forensisk **DM-bowtie analyse** direkte på de rå skanninger (`A1, B1, A3, C1`) beviste imidlertid uden tvivl, at signalet er **Eatough Zero-DM filter-ringning fra et bredbåndet jordbaseret lyn-/elektronikglimt (`DM = 0`)**: signalet er næsten spejlsymmetrisk omkring `DM = 0` (`sym_a1 = 0,950`, `sym_a3 = 0,943`), har `2,64×` kraftigere udslag ved `DM = ±1` end ved det nominelle `DM = ±6,63` (`A3(±1) = 89,196 / 83,544` mod `A3(±6,63) = 45,295 / 42,712`), og optræder endda i stjernekontrolskanningen `C1 OFF` med `Z = 33,323` ved `DM = -1`. Dermed står **`0` uafklarede ETI-kandidater** tilbage (`ZERO_DM_TERRESTRIAL_BOWTIE_RFI_CONFIRMED`).
4. **Hvad det betyder fysisk:** Ingen af de `50` nærliggende stjerner udsendte vedvarende eller gentagne (`>=2` af `3` `ON`-skanninger, `ON > OFF`) sub-millisekund informationspulser over detektionsgrænsen under de observerede minutter (`0,05803 Jy·ms` ved `8,5σ` for GBT L-band, svarende til `8.702 GJ` / `2,49 × 10⁷ GW` på Barnard's Star). Det sætter for hele `50`-stjernesættet en Bayesiansk 95 %-grænse på **`f95 = 3,85 %` (`Jeffreys`) / `5,85 %` (`Uniform`)** og **`3,93 %`** blandt de `49` exoplanetværter.

---

## 1. Prospektiv Forsegling & Eksperimentelt Design

Før produktionen blev alle parametre, tærskler og analysemetoder kryptografisk låst i [`METHOD_LOCK.json`](METHOD_LOCK.json) og [`IMPLEMENTATION_LOCK.json`](IMPLEMENTATION_LOCK.json) (`locked_utc = sealed_utc = 2026-11-30T09:01:15.327634+00:00`, før produktionens `completed_utc`):

- **Analysekode (forseglet):** `scripts/n23_subms_info_pulse_analyzer.py` (`SHA-256: eafa5e51d6725bc900b3f801516f347cbf881d6d00854eca3ed2ae5942cc4dcc`)
- **Målmanifest (forseglet):** `n23_subms_manifest.json` (`SHA-256: 6e1e3fa2c088a6b1ed2c122ced0fb2dcd79038ea8c718c2b94ad599922d29441`)
- **Strømmet datafangst:** `50` stjerner (`3` Parkes 64m S-band `_time.h5` + `47` GBT 100m L-band `.0001.h5`) × `6` `ABACAD` skanninger = **`300` skanninger** (`344,3674 GiB` rå arkivdata reduceret via HTTP Range i RAM til `7,583 GiB`; `0` `.h5`/`.npy`-filer efterladt på disk).
- **Signalbehandling pr. skanning:** `64` frekvenssubbånd (`5,859375 MHz/kanal`, samlet `375,0 MHz` pr. stjerne) ved `dt = 349,525 µs` → `10.066.329.600` analyserede tid-frekvens pixels; Eatough Zero-DM fratrækning (`DM = 0`) + `±5,5σ` winsorization mod kraftige RFI-glimt før kohærent dedispersion og 4-kanals søgning.

| Kanal | Fysisk Signaltype & Detektor | Stage 2 Gate (`>=2/3 ON > OFF`) | Benchmark Recall (`N=400`) | Klassisk `18,25 s` Recall | Null FPR (`N=400`) |
|---|---|---|---|---|---|
| **`P1_PERIODIC_BEACON_FFT`** | Periodisk sub-ms fyrtårn (Wilson-Hilferty harmonisk FFT-sum `H=(1,2,4,8,16)`) | `ON_2nd >= 8,5` & `> OFF_max` | **`96,75 %`** | `0,00 %` | `0,00 %` |
| **`P2_DISPERSED_ANTIDISPERSED_PULSE`** | Dispergeret & anti-dispergeret kunstig pulsar-puls tværs over `375 MHz` | `ON_2nd >= 8,5` & `> OFF_max` | **`97,75 %`** | `0,00 %` | `0,00 %` |
| **`P3_SUBBAND_DIGITAL_PACKET`** | Bredbåndet frekvenskodet/kanaliseret kort datapakke i `64` subbånd | `ON_2nd >= 8,5` & `> OFF_max` | **`99,25 %`** | `0,00 %` | `0,00 %` |
| **`P4_NONPERIODIC_CODED_PPM_TRAIN`** | Aperiodisk puls-positionsmoduleret (PPM) informations-pulstog | `ON_2nd >= 8,5` & `> OFF_max` | **`95,50 %`** | `0,00 %` | `0,00 %` |
| **Samlet / Gennemsnit** | **Alle 4 ortogonale sub-ms kanaler (`2.000` autentisk-støj test på `GJ699 D1`)** | **Zero Forced Negatives** | **`97,312 %`** | **`0,00 %`** | **`0,00 %` (`0/400`)** |

---

## 2. Udvalgte Flagskibsstjerner & Stage 3 Forensisk Opklaring af `HIP 109388`

Udvalgte højdepunkter fra det fulde 50-stjerners katalog (`results/N23_50STAR_SUBMS_CATALOG.csv`):

- **`PROXCEN` (Proxima Centauri, Parkes S-band, `1,3019 pc`, `2` planeter):** `0` triggers (`P1=4,731`, `P2=5,742`, `P3=5,168`, `P4=2,254`), `8,5σ` fluencegrænse `0,23211 Jy·ms` (`E_iso = 17,65 TJ` / `5,050 × 10⁷ GW`), `0,0 %` maskeret RFI.
- **`ALPHACEN` (Alpha Centauri A/B, Parkes S-band, `1,339 pc`):** `0` triggers (`P1=4,429`, `P2=5,017`, `P3=5,884`, `P4=1,826`), `E_iso = 18,67 TJ` (`5,342 × 10⁷ GW`), `0,0 %` maskeret RFI.
- **`GJ699` (Barnard's Star, GBT L-band, `1,8282 pc`, `4` planeter):** `0` triggers, dybeste energigrænse i hele undersøgelsen: `0,05803 Jy·ms` → **`E_iso = 8,702 TJ` (`8.702 GJ` / `2,490 × 10⁷ GW`)**.
- **`HIP8102` (Tau Ceti, Parkes S-band, `3,65 pc`, `4` planeter):** `0` triggers (`E_iso = 138,74 TJ` / `3,970 × 10⁸ GW`), `0,0 %` maskeret RFI.
- **`HIP109388` (`GJ 849`, GBT L-band, `8,8006 pc`, `2` planeter) — ENESTE Stage 2-trigger:** Udløste i `P4_NONPERIODIC_CODED_PPM_TRAIN` (`ON_2nd = 18,852`, `ON_max = 45,295`, `OFF_max = 4,858`, nominel `P2_best_dm = +6,63`, høj `mean_rfi_pct = 54,704 %`).

### Live Rå-HDF5 DM-Bowtie Verifikation på `HIP 109388` (`N23_HIP109388_FORENSIC_DM_BOWTIE.json`)

For at afgøre om `HIP 109388` stammede fra rummet (`DM = +6,63`) eller var et biprodukt af Zero-DM-filtrering af et jordbaseret `DM = 0` bredbåndsglimt, hentede `scripts/stage3_n23_forensic_vetting.py` de rå skanninger `A1, B1, A3, C1` live og testede `P4_Z` som funktion af `DM ∈ {-12, -6.63, -3, -1, 0, +1, +3, +6.63, +12}`:

1. **Symmetrisk `DM`-sløjfe:** `sym_a1 = 0,950` og `sym_a3 = 0,943` (`A3(-6,63) = 45,295` vs. `A3(+6,63) = 42,712`), hvor et ægte kold-plasma radiosignal med `DM = +6,63` ville bryde sammen ved `DM = -6,63`.
2. **Stærkt fald fra `DM = ±1` ud mod `DM = ±6,63`:** Ved `A1` er `|DM|=1` **`2,6371×`** stærkere end `DM = ±6,63`, og ved `A3` topper responsen ved **`DM = -1/+1` (`89,196 / 83,544`)**, falder til **`5,572`** præcis ved `DM = 0` (pga. Zero-DM subtraktion) og aftager mod **`45,295 / 42,712`** ved `DM = ±6,63` (`dm1_over_dm6p63_a3 = 1,9692`).
3. **Direkte tilstedeværelse i `OFF`-skanninger ved `DM = ±1`:** `B1(-1/+1) = 13,604 / 11,167` og `C1(-1/+1) = 33,323 / 31,355` (`max_off_dm1_z = 33,323`).

**Konklusion Stage 3:** `HIP 109388` er entydigt afvist som **`ZERO_DM_TERRESTRIAL_BOWTIE_RFI_CONFIRMED`**, og alle `16` sub-gate ekstremhaler (`4` kanaler × top `4`) blev ligeledes verificeret (`4` sub-gate RFI- eller `OFF > ON`-fænomener + `12` normale baggrundshalefluktuationer). Antal uafklarede ETI-kandidater: **`0`**.

---

## 3. Bayesianske Prævalensgrænser (`f95`) Tværs Over Delkohortser

Med `k = 0` uafklarede ETI-kandidater og fuldstændighedsvægtning fra `2.000`-forsøgs benchmark (`N_eff = sum(w_i)`):

| Kohorte / Kanal | Antal ($N_{\mathrm{raw}}$) | Effektivt antal ($N_{\mathrm{eff}}$) | Uafklarede ($k$) | Jeffreys $f_{95}$ (%) | Uniform $f_{95}$ (%) |
|---|---:|---:|---:|---:|---:|
| **`N23_ALL_50` (Alle `50` stjerner)** | `50` | `48,656` | `0` | **`3,85116 %`** | **`5,85459 %`** |
| **`EXOPLANET_HOSTS` (Bekræftede exoplanetværter)** | `49` | `47,683` | `0` | **`3,92778 %`** | **`5,96806 %`** |
| **`NORTHERN_GBT` (GBT L-band)** | `47` | `45,737` | `0` | `4,09055 %` | `6,20871 %` |
| **`SOUTHERN_PARKES` (Parkes S-band)** | `3` | `2,919` | `0` | `45,22004 %` | `53,43599 %` |
| **`DIST_LE_10PC` ($d \le 10$ pc)** | `17` | `16,543` | `0` | `10,80522 %` | `15,69801 %` |
| **`DIST_LE_25PC` ($d \le 25$ pc)** | `50` | `48,656` | `0` | `3,85116 %` | `5,85459 %` |
| **`SPECTRAL_M` (M-dværge)** | `25` | `24,328` | `0` | `7,51642 %` | `11,15505 %` |
| **`SPECTRAL_GK` (G/K-dværge)** | `23` | `22,382` | `0` | `8,13563 %` | `12,02545 %` |
| **`P1_PERIODIC_BEACON_FFT`** | `50` | `48,375` | `0` | `3,87297 %` | `5,88691 %` |
| **`P2_DISPERSED_ANTIDISPERSED_PULSE`** | `50` | `48,875` | `0` | `3,83432 %` | `5,82965 %` |
| **`P3_SUBBAND_DIGITAL_PACKET`** | `50` | `49,625` | `0` | `3,77777 %` | `5,74582 %` |
| **`P4_NONPERIODIC_CODED_PPM_TRAIN`** | `50` | `47,750` | `0` | `3,92240 %` | `5,96009 %` |

---

## 4. Visuelle Resultater (6 Reproducerbare 300-DPI Figurer)

1. `figures/fig_n23_01_benchmark_subms_vs_classical.png` — `2.000`-forsøgs benchmark: `95,50–99,25 %` recall (`P1–P4`) vs. `0,00 %` klassisk `18,25 s` ved `0,00 %` `NULL_NOISE_FPR`.
2. `figures/fig_n23_02_dual_hemisphere_sky_and_sensitivity.png` — All-sky dual-hemisfære dækning (`47` GBT + `3` Parkes) & enkeltpuls-energigrænse `E_iso` vs. afstand.
3. `figures/fig_n23_03_4channel_on_off_distributions.png` — `ON` vs. `OFF` fordelinger for alle `4` sub-ms kanaler med markering af `HIP 109388`.
4. `figures/fig_n23_04_flagship_dynamic_spectra_and_dm.png` — Dynamiske spektre for flagskibene samt `HIP 109388` `DM`-bowtie beviset for jordbaseret `DM = 0` RFI.
5. `figures/fig_n23_05_bayesian_f95_and_sensitivity_frontier.png` — Bayesianske `f95` prævalensgrænser & `52.224×` tids- × `126×` båndbreddeforbedringen over Spor N22.
6. `figures/fig_n23_06_planted_subms_vs_stage3_vetting.png` — Adskillelse mellem plantede sub-ms signaler, observerede `ON_2nd/ON_max` scorer og Stage 3-opklaring.

**Uafhængig ren-stdlib verifikation:** `N23_SUBMS_WIDEBAND_INFO_PULSE_AUDIT: 12/12 PASSED` (inkl. ikke-rekursiv regression på `N22_100STAR_WATERHOLE_RADIO_AUDIT`).
