# Spor N45 — 400-Stjerners All-Sky Sub-Millisekund Radio-SETI (`+124` Gaia DR4-Mål), 100-Stjerners Sydlig Parkes-Milepæl (`< 2,0 %`) & Ærlig Blindlåst Opfølgning (`HIP 60559` + `HIP 59406`)

**Dato:** 2026-12-11  
**Kampagne:** `SPOR_N45_GAIA_DR4_400STAR_SUB0P5PCT_ALLSKY_SUBMS_INFO_PULSE_SETI`  
**Observatorier & bånd:** Green Bank Telescope (`GBT 100m`, L-bånd `~1,5 GHz` & S-bånd `~2,3 GHz`, `SEFD = 10 Jy`) + Parkes Murriyang (`64m`, S-bånd `~3,0 GHz`, `SEFD = 40 Jy`) — **100 % radio**, `dt = 349,525 µs`, `BW = 375,0 MHz` (`1.024` kanaler `[0:32768, 0, 512:1536]`)  
**Prospektiv blindlås:** [`METHOD_LOCK.json`](../METHOD_LOCK.json) & [`IMPLEMENTATION_LOCK.json`](../IMPLEMENTATION_LOCK.json) forseglet **`2026-12-11T05:12:24.786988+00:00`** (`zero_forced_negatives: true`, `radio_only: true`, `ram_only_no_h5_on_disk: true`)

---

## 1. Resumé i almindeligt dansk

I **Spor N45** udvider vi den direkte sub-millisekund (`349,525 µs`) informationsbærende radio-SETI-census med **`124` nye, stråle-uafhængige *Gaia DR4*-stjerner (`744` scanninger)**, så det samlede all-sky sub-ms katalog nu når **`400` unikke stjerner (`2.520` scanninger, `84.557.168.640` rå pixels = `84,56 milliarder` pixels)**. Alle nye data er strømmet direkte i arbejdshukommelsen (RAM) fra Breakthrough Listen Open Data (`26,403 GiB` hentet over HTTPS/HTTP range-kald uden en eneste `.h5`-, `.hdf5`- eller midlertidig datafil skrevet til disk).

De vigtigste, ærligt rapporterede resultater under den prospektivt forseglede N45-lås er:

1. **100-stjerners Sydlige Parkes-milepæl nået med `0` kandidater (`< 2,0 %` brudt!):** Med `+25` nye Parkes S-båndsstjerner når den sydlige halvkugle præcis **`100` unikke Parkes-stjerner** (`N23+N27+N32+N33+N35+N45`) med **`k = 0` uafklarede signaler** $\rightarrow$ effektiv Jeffreys 95 %-grænse **$f_{95} = \mathbf{1,94743\,\%}$** (`n_eff = 97,415`, uniform `2,99812 %`).
2. **All-sky exoplanet-sub-ms-kohorte med `0` kandidater:** Samlet **`161` exoplanetværter** i sub-ms census (`k = 0`, `n_eff = 156,747`) giver Jeffreys **$f_{95} = \mathbf{1,21596\,\%}$**. Kanalerne `P2` (dispergeret/anti-dispergeret enkeltpuls), `P3` (delbånds digital pakke) og `P4` (ikke-periodisk kodet PPM-tog) har alle **`k = 0`** uafklarede triggere i hele Spor N45 (`1,60136 %`, `1,54931 %`, `1,58498 %`).
3. **2.000-forsøgs blindbenchmark bekræfter fuld overlegenhed over klassisk smalband-SETI:** På ægte N45-baggrundsstøj fra alle tre modtagere (`GBT_L` `HIP8070`, `GBT_S` `HIP12777`, `PARKES_S` `HIP84405`) opnår 4-kanalsdetektoren **`96,875 %` gennemsnitlig genkaldelse (`1550/1600`)** og **`0,00 %` (`0/400`) falsk positivrate på ren støj**, mens den klassiske `18 s` smalbandsbaseline (`>= 10σ`) genfinder **`0,00 %` (`0/1600`)** af alle indsprøjtede sub-ms signaler.
4. **Ærlig zero-forced-negatives Stage 3-status (`2` nye GBT L-bånds `P1`-triggere holdes åbne til Spor N46):** Ud af `5` Stage 2-triggere blev `3` straks objektivt udelukket af den forseglede Stage 3-kontrol som kendt radar-/WiFi-RFI (`HIP 73184`, `HIP 32366`, `HIP 23512`). De sidste **`2` periodiske `P1`-triggere (`HIP 60559` ved `f0 = 11,176 Hz` og `HIP 59406` ved `f0 = 7,247 Hz`, begge `GBT_L` fra samme observationsnat `MJD 57583,95–57584,00`)** overlevede det fastlåste Stage 3-filter og er derfor **ærligt fastholdt som `UNRESOLVED_CANDIDATE_FOLLOWUP_REQUIRED` (`k = 2`, `external_contacts = 2`)** — selv om opfølgende data i `N45_SCAN_DIAGNOSTICS.csv` viser stærke tegn på jordbunden/satellit-TDMA-RFI (`11,176 Hz` ses i `61` scanninger på `30` stjerner, svarende til Iridium `90 ms`-pulsing, og `7,247 Hz` ses i `19` scanninger på `13` stjerner inkl. OFF-scanninger). Fordi `zero_forced_negatives: true` forbyder enhver efterjustering af Stage 3-låsen, står den officielle blindlåste `400`-stjerners grænse på **$f_{95} = \mathbf{1,41453\,\%}$ (`eff`, `k = 2`)** (`1,37685 %` `rå`), og en målrettet **Spor N46**-forfølgning på `HIP 60559` + `HIP 59406` indstilles før en eventuel `k = 0` sub-`0,50 %`-lukning (**`0,49186 %`** ved `k = 0`, `n_eff = 389,29`).

---

## 2. Eksperimentelt design, udvælgelse og datadækning (`Stage 0`)

- **Kildeudvælgelse & stråleuafhængighed:** [`stage0_n45_build_dr4_subms_manifest.py`](scripts/stage0_n45_build_dr4_subms_manifest.py) udvalgte `124` nye mål fra det rangerede *Gaia DR4*-katalog med skrap eksklusion (`>= 300"`) mod alle `276` tidligere sub-ms stjerner (`N23+N27+N29+N32+N33+N35+N37`) og indbyrdes:
  - Minimum intern stjerne-til-stjerne-afstand i N45: **`731,52"`** (krav `>= 300"`).
  - Minimum afstand til alle `276` tidligere sub-ms stjerner: **`2.180,53"`** (krav `>= 300"`).
- **Teleskop- og båndfordeling (`124` nye stjerner / `744` scanninger):**
  - `PARKES_S` (`64m`, `http://blpd*.ssl.berkeley.edu/..._time.h5`): **`25`** stjerner (`150` scanninger), nærmeste stjerne **`HIP 57367`** ved `4,64 pc`.
  - `GBT_L` (`100m`, `https://bldata.berkeley.edu/...0001.h5`): **`40`** stjerner (`240` scanninger).
  - `GBT_S` (`100m`, `https://bldata.berkeley.edu/...0001.h5`): **`59`** stjerner (`354` scanninger), nærmeste GBT-stjerne **`HIP 26857`** ved `5,79 pc`.
  - Særlige *Gaia DR4*-kategorier i N45: `1` exoplanetvært (`HIP 45908`), `2` nye `DR4` ikke-enkelte baner (`new_vs_dr3_nss`: `HIP 2`, `HIP 114379`), `3` `NSS`-systemer i alt, `3` høje `RUWE >= 1,4` og `119` stjerner med gennemsnitlig RFI-maskering `<= 80 %`.
- **Samlet forenet census (`400` stjerner):**
  - `300` GBT Nord (`201` tidligere + `99` N45) + `100` Parkes Syd (`75` tidligere + `25` N45) = **`400` stjerner**, **`2.520` scanninger**, **`84.557.168.640` rå pixels**, **`161` exoplanetværter**, **`385` lav-RFI (`<= 80 %`) stjerner**.
- **RAM-only strømning & pladshygiejne:** Alle `744` scanninger i N45 (`1.462,29 GiB` fuld arkivstørrelse) blev selektivt chunk-streamet via HTTP/HTTPS `Range`-kald (`26,403 GiB` læst i RAM under produktion). Den komprimerede cutout-fil [`n45_pulse_cutouts.npz`](results/n45_pulse_cutouts.npz) fylder **`5,231 MB`** (godt under `95 MB`-grænsen), og arbejdsmapperne indeholder nul `.h5`-, `.hdf5`- eller `.npy`-filer.

---

## 3. Metode, låst kronologi & 2.000-forsøgs kalibrering

For at udelukke efterrationalisering blev alle grænseværdier og hele kildekoden forseglet kryptografisk før produktionskørslen:

| Milepæl | Tidspunkt (UTC) | Nøgledata / verifikation |
|---|---|---|
| **Stage 0 manifestbygning** | `2026-12-11T05:06:57Z` (`872,43 s`) | `124` stjerner, `744` scanninger, `manifest_sha256 = 2ef4cfcd...` |
| **3-stjerners dry-run** | `~05:10 UTC` (`228,0 s`) | `HIP2` (`GBT_L`), `HIP114379` (`GBT_S`), `HIP84405` (`PARKES_S`), `100`-forsøgs benchmark `96,25 %` recall, `0,00 %` Null FPR, `dry_*` slettet bagefter |
| **Prospektiv forsegling (`METHOD_LOCK` & `IMPLEMENTATION_LOCK`)** | **`2026-12-11T05:12:24.786988+00:00`** | Identisk `locked_utc == sealed_utc`, SHA-256 på alle 3 kernescripts + manifest |
| **Fuld 124-stjerners produktion + 2.000-forsøgs benchmark** | **`2026-12-11T06:17:04.851374+00:00`** (`3.875,99 s`) | `124/124` stjerner, `744/744` scanninger, `24.964.497.408` rå pixels |
| **Stage 3 rå HDF5-verifikation** | **`2026-12-11T06:19:41.696560+00:00`** | `5` Stage 2-triggere (`30` rå scan-udsnit strømmet) + `16/16` sub-gate haler |

### Resultater af det 2.000-forsøgs stratificerede benchmark (`400` forsøg pr. arm)

| Benchmark-arm (`n = 400` pr. arm) | 4-Kanals Egen-Gate | 4-Kanals Enhver Gate | Klassisk `18 s` (`>= 10σ`) | Krav |
|---|---:|---:|---:|---|
| `P1_PERIODIC_BEACON_FFT` | **`96,00 %`** | `96,00 %` | `0,00 %` | Opfyldt |
| `P2_DISPERSED_ANTIDISPERSED_PULSE` | **`95,75 %`** | `95,75 %` | `0,00 %` | Opfyldt |
| `P3_SUBBAND_DIGITAL_PACKET` | **`99,00 %`** | `99,00 %` | `0,00 %` | Opfyldt |
| `P4_NONPERIODIC_CODED_PPM_TRAIN` | **`96,75 %`** | `96,75 %` | `0,00 %` | Opfyldt |
| **Gennemsnitlig signal-genkaldelse** | **`96,875 %`** (`1550/1600`) | `96,875 %` | **`0,00 %`** | `>= 90,0 %` opfyldt |
| **`NULL_NOISE_FPR` (ren baggrund)** | **`0,00 %`** (`0/400`) | `0,00 %` (`0/400`) | **`0,00 %`** | `== 0,0 %` opfyldt |

---

## 4. Stage 3 Rå HDF5-verifikation: 3 RFI-vetoer & 2 ærlige `P1`-kandidater

Alle `5` Stage 2-triggere samt de `16` højeste sub-gate haler (`4` pr. kanal `P1–P4`) blev undersøgt i [`stage3_n45_forensic_vetting.py`](scripts/stage3_n45_forensic_vetting.py). Alle `16/16` sub-gate haler var `SUB_GATE_OFF_VETTED_RFI` (domineret af tilsvarende `OFF`-signaler eller under Stage 2-tærsklen). Blandt de `5` egentlige Stage 2-triggere gælder:

| Stjerne | Bånd | Kanal | ON (2nd/max) | OFF max | Primær parameter | Stage 3-dom | `unresolved_eti` |
|---|---|---|---:|---:|---|---|---:|
| **`HIP 73184`** | `PARKES_S` | `P3` | `19,493σ` | `6,185σ` | `f = 2852,2 MHz`, `wt=16`, `wf=5,86 MHz` | `KNOWN_SBAND_RADAR_AERONAUTICAL_ASR_MET_2700_2900MHZ` | `0` |
| **`HIP 32366`** | `PARKES_S` | `P3` | `10,244σ` | `5,107σ` | `f = 2852,2 MHz`, `wt=16`, `wf=5,86 MHz` | `KNOWN_SBAND_RADAR_AERONAUTICAL_ASR_MET_2700_2900MHZ` | `0` |
| **`HIP 23512`** | `GBT_S` | `P3` | `150,037σ` | `0,000σ` | `f = 2413,4 MHz`, `wt=4`, `wf=5,86 MHz` | `KNOWN_SBAND_ISM_WIFI_BLUETOOTH_2400_2483MHZ` | `0` |
| **`HIP 60559`** | `GBT_L` | `P1` | `8,061σ` / `14,840σ` | `9,388σ` | `f0 = 11,176 Hz`, `DM=0,00`, `H=16` | **`UNRESOLVED_CANDIDATE_FOLLOWUP_REQUIRED`** | **`1`** |
| **`HIP 59406`** | `GBT_L` | `P1` | `8,460σ` / `51,191σ` | `11,673σ` | `f0 = 7,247 Hz`, `DM=0,00`, `H=16` | **`UNRESOLVED_CANDIDATE_FOLLOWUP_REQUIRED`** | **`1`** |

### Hvorfor `HIP 60559` og `HIP 59406` holdes ærligt åbne til Spor N46

- **`HIP 60559` (`8,88 pc`, `GBT_L`, `MJD 57583,97824–57583,99792`):** Viste `P1 = 11,611σ @ 11,089 Hz` i `A1` og `14,840σ @ 11,176 Hz` i `A2` (`on_2nd = 8,061σ` efter `ON`-harmonisk gate), men **`D1` OFF viste samme frekvens `11,176 Hz` ved `9,388σ`**, og **`B1` OFF viste `4×`-harmoniken `44,442 Hz` ved `7,982σ`**. Tværs gennem N45-datasættet optræder `11,176 Hz` (`±0,4 Hz` eller `2×/4×`, klassisk Iridium `90 ms` TDMA-pulsing ved `~11,111 Hz`) i **`61` scanninger fordelt på `30` uafhængige stjerner**. Den automatiske forseglede Stage 3-regel (`CROSS_STAR_AND_OFF_SATELLITE_TDMA_CLOCK`) krævede imidlertid `>= 2` fundamentale `OFF`-match i selve kadencens `p1_best_f0_hz` og fangede derfor kun `D1` (`1/3`) fordi `B1` toppede på `4×`-harmoniken `44,442 Hz`.
- **`HIP 59406` (`12,76 pc`, `GBT_L`, `MJD 57583,95463–57583,97425`, observeret 5,7 min før `HIP 60559`):** Viste `P1 = 51,191σ @ 7,247 Hz` i `A1` og `12,210σ @ 11,089 Hz` i `A2` (`on_2nd = 8,460σ`). Den præcise pulsperiode `7,247 Hz` (og `4× ≈ 28,99 Hz`) genfindes i **`19` scanninger på `13` uafhængige stjerner** — herunder kraftige `OFF`-scanninger som `HIP 24813 B1` (`23,75σ @ 7,247 Hz`), `HIP 51459 C1` (`17,80σ @ 7,247 Hz`) og `HIP 22263 D1` (`40,27σ @ 7,247 Hz`). I `HIP 59406`'s egne OFF-scanninger (`B1/C1/D1`) blev den maksimale `P1`-top dog domineret af andre perioder (`2,008 Hz`, `500,03 Hz`, `44,44 Hz`), så den forseglede Stage 3-regel udløste ikke veto.
- **Konsekvens under `zero_forced_negatives: true`:** Begge stjerner beholdes fuldt gennemsigtigt som **`UNRESOLVED_CANDIDATE_FOLLOWUP_REQUIRED`** (`k = 2`) i Spor N45 og udpeges direkte til en dedikeret, ny-forseglet **Spor N46** dybdeforensik (fulde `.8.0001.h5` / `.0000.h5`-spektre, harmonik- og frekvenslokalisering mod L-bånds-RFI i `MJD 57583` `B1/C1/D1` samt uafhængige epoker).

---

## 5. Bayesianske prævalensgrænser & fysisk energikalibrering

Alle kohorteberegninger kommer direkte fra [`N45_STAGE3_SUMMARY.json`](results/N45_STAGE3_SUMMARY.json) og [`N45_PREVALENCE_COHORTS.csv`](results/N45_PREVALENCE_COHORTS.csv):

| Kohorte | `n_raw` | `n_eff` | `k` (uafkl.) | Jeffreys $f_{95}$ | Uniform $f_{95}$ | Status |
|---|---:|---:|---:|---:|---:|---|
| **`COMBINED_SOUTH_PARKES_100STAR_EFF`** | **`100`** | `97,415` | **`0`** | **`1,94743 %`** | `2,99812 %` | **`< 2,0 %` Parkes-mål nået!** |
| **`COMBINED_ALLSKY_SUBMS_EXO_EFF`** | **`161`** | `156,747` | **`0`** | **`1,21596 %`** | `1,88116 %` | Alle `161` exo-værter |
| **`COMBINED_ALLSKY_SUBMS_400STAR_EFF`** | **`400`** | `389,290` | **`2`** | **`1,41453 %`** | `1,60425 %` | Ærlig blindlåst N45-grænse |
| `COMBINED_ALLSKY_SUBMS_400STAR_RAW` | `400` | `400,000` | `2` | `1,37685 %` | `1,56163 %` | Rå uden recall-vægtning |
| `COMBINED_NORTH_GBT_300STAR_EFF` | `300` | `291,876` | `2` | `1,88337 %` | `2,13393 %` | Afventer Spor N46 |
| `COMBINED_CLEAN_RFI_LE80_EFF` | `385` | `374,637` | `2` | `1,46956 %` | `1,66647 %` | Lav-RFI (`<= 80 %`) |
| `N45_ALL_124_EFF` | `124` | `120,125` | `2` | `4,53117 %` | `5,10636 %` | Kun N45 |
| `N45_PARKES` | `25` | `24,219` | `0` | `7,54868 %` | `11,20056 %` | Kun N45 Parkes |
| `P2_DISPERSED_ANTIDISPERSED_PULSE` | `124` | `118,730` | `0` | `1,60136 %` | `2,47103 %` | Kun N45 `P2` |
| `P3_SUBBAND_DIGITAL_PACKET` | `124` | `122,760` | `0` | `1,54931 %` | `2,39154 %` | Kun N45 `P3` |
| `P4_NONPERIODIC_CODED_PPM_TRAIN` | `124` | `119,970` | `0` | `1,58498 %` | `2,44601 %` | Kun N45 `P4` |

- **Betinget reference (`k = 0` efter Spor N46):** Såfremt Spor N46 objektivt påviser, at både `HIP 60559` og `HIP 59406` skyldes jordbunden/satellit-RFI, bliver den nøjagtige `400`-stjerners Jeffreys 95 %-grænse **$f_{95} = \mathbf{0,49186\,\%}$ (`eff`)** (`0,47873 %` `rå`), hvilket bryder under `0,50 %`-tærsklen.
- **Kalibreret `8,5σ` energi- og fluensfølsomhed (`N45` `124` stjerner):**
  - Fluensgrænse: **`0,05803 Jy ms`** (GBT `SEFD = 10 Jy`), **`0,23211 Jy ms`** (Parkes `SEFD = 40 Jy`).
  - Mindste peak-EIRP-grænse: **`2,498 × 10^8 GW`** (`HIP 26857`, `5,79 pc`, `GBT_S`); median **`1,243 × 10^9 GW`**.
  - Mindste isotrope sub-ms pulsenergi $E_{\mathrm{iso}}$: **`8,730 × 10^13 J`** (`HIP 26857`); median **`4,343 × 10^14 J`**.

---

## 6. Visuelle figurer & verifikationslog

Alle 6 figurer (`300 DPI`) er genereret af [`plot_n45_figures.py`](scripts/plot_n45_figures.py) og inspiceret individuelt (dokumenteret i [`VISUAL_REVIEW_N45.json`](results/VISUAL_REVIEW_N45.json), `all_passed: true`, `6/6`):

1. [`fig_n45_01_4ch_2000trial_benchmark.png`](figures/fig_n45_01_4ch_2000trial_benchmark.png) — `2.000`-forsøgs benchmark vs. klassisk `18 s` smalband samt stratificeret pr. modtager.
2. [`fig_n45_02_on_off_diagnostic_4ch.png`](figures/fig_n45_02_on_off_diagnostic_4ch.png) — `P1–P4` `ON` vs. `OFF` diagnostisk spredningsplot for alle `124` stjerner.
3. [`fig_n45_03_400star_allsky_subms_sky_and_bands.png`](figures/fig_n45_03_400star_allsky_subms_sky_and_bands.png) — All-sky kort over alle `400` unikke sub-ms stjerner (`300` GBT + `100` Parkes).
4. [`fig_n45_04_400star_sub0p5pct_prevalence_bounds.png`](figures/fig_n45_04_400star_sub0p5pct_prevalence_bounds.png) — Udvikling af Jeffreys `f95` fra `N23 (50)` til `N45 (400)` inkl. `100`-stjerners Parkes `< 2,0 %` og `k=0`-reference.
5. [`fig_n45_05_stage3_forensics_and_rfi_profiles.png`](figures/fig_n45_05_stage3_forensics_and_rfi_profiles.png) — Stage 3-forensik over de `3` RFI-vetoer og tværstjerneprofilerne af `HIP 60559` + `HIP 59406`.
6. [`fig_n45_06_pulse_cutouts_and_eiso_limits.png`](figures/fig_n45_06_pulse_cutouts_and_eiso_limits.png) — Dynamiske spektrumudsnit (`P2`, `P4`, `HIP 60559`, `HIP 59406`, `HIP 23512`) og kalibrerede $E_{\mathrm{iso}}$-grænser.

---

## 7. Reproducerbarhed & videre arbejde (Spor N46)

- Den uafhængige pure-stdlib release-audit [`audit_n45_release.py`](scripts/audit_n45_release.py) verificerer alle 12 porte (`N45_01..12` inkl. låse, kronologi, diskhygiejne, Beta-PPF, alle 6 PNG-filer, de 6 byte-identiske rapporter, spejling mod Git, zip-arkiv og ikke-rekursiv regression af `N44`, `N43`, `N37` og `N38`) med **`N45_GAIA_DR4_400STAR_SUB0P5PCT_SUBMS_AUDIT: 12/12 PASSED`**.
- **Anbefalet næste spor (Spor N46):** Prospektivt forseglet sekventiel radio-forensik på **`HIP 60559` (`11,176 Hz`)** og **`HIP 59406` (`7,247 Hz`)** (tværsessionskontrol, fuld harmonisk + båndopløst Iridium/RFI-spektralanalyse direkte i de rå `.0001.h5`/`.0000.h5`-data), som enten endegyldigt udelukker begge som RFI og sænker den forenede `400`-stjerners all-sky sub-ms grænse til **`0,49186 % (< 0,50 %)`**, eller isolerer en ægte astrofysisk/teknosignaturkandidat.
