# Spor N27: Sydhimlens Parkes 64m S-Bånds Sub-Millisekund Exoplanet & Informationsbærende Radio-SETI (`SPOR_N27_PARKES_SOUTHERN_SUBMS_EXOPLANET_INFO_PULSE_SETI`)

**Dato:** 1. december 2026 (`completed_utc: 2026-12-01T00:38:45Z`)  
**Status:** FULD PRODUKTION + STAGE 3 RÅ-FORENSISK VERIFIKATION + ALL-SKY `75`-STJERNERS SYNTESE (`N27_PARKES_SUBMS_EXOPLANET_AUDIT: 12/12 PASSED`)

---

## Almindelig Dansk Opsummering

Mens den automatiske **Gaia DR4 Dag-Nul-udløser den 2. december 2026** (`task-31675`) fortsat ligger klar, har **Spor N27** undersøgt de hidtil hurtigste sub-millisekund radiosignaler (`dt = 349,525 µs`) over **`375,0 MHz` bredbånd i S-båndet** fra det sydlige kæmpeteleskop **Parkes 64m (Murriyang)** i Australien. I tidligere **Spor N23** havde vi kun nået at scanne `3` sydlige Parkes-stjerner på sub-millisekund tidsskala; med Spor N27 har vi nu udvidet til **yderligere `25` helt sub-ms-urørte sydlige stjerner** — heraf **`24` bekræftede exoplanetværter med i alt `52` kendte planeter** (`GJ 887`, `GJ 1061`, `Kapteyn`, `GJ 674`, `GJ 832`, `GJ 682`, `GJ 229`, `HD 20794`, `AU Mic` m.fl.) plus **`HIP99240 / Delta Pavonis`** (`6,10 pc`, `RUWE = 2,856`) — hvilket giver i alt **`28` sydlige Parkes-stjerner** og et samlet **All-Sky `75`-stjerners sub-ms census (`N23 + N27`, `450` skanninger, `>15,10` milliarder tids-frekvens pixels)** med `0` eksterne kontakter.

Hvorfor kunne klassisk SETI overse denne slags beskeder? En traditionel *Breakthrough Listen* smalbåndsanalyse (`18,25 s` gennemsnit) finder **`0,00 %`** af kortvarige, kodede radiopulser på tværs af `2.000` kalibrerede forsøg på autentisk Parkes-støj (`GJ1061 R3`), hvorimod vores 4-kanals sub-millisekund detektor (`P1` FFT-pulsfyr, `P2` dispergerede/anti-dispergerede pulser, `P3` digitale sub-båndspakker, `P4` ikke-periodiske kodede PPM-sekvenser) fanger **`97,312 %`** i gennemsnit ved **`0,00 %` falsk-positiv rate (`0/400`)**.

Under analysen af de `25` sydlige stjerner (`150` `_time.h5`-skanninger, `861,99 GiB` rå arkivdata strømmet chunk-justeret i RAM på `14,887 GiB`, nul filer på disk) udløste Stage 2 **4 markante signaltriggere**, som alle blev sendt gennem streng rå HDF5 retsmedicin uden tvungne afvisninger (`ZERO FORCED NEGATIVES`):
1. **`GJ887` (`P3 = 129,494σ` i `S2`, `16,13σ` i `S3`, klassisk `85,02σ`)**: Live rå-spektret afslørede en skarp `481,73σ` pulsserie omkring `2808,41 MHz` med en eksakt **`800,035 Hz` radar-repetitionsfrekvens (`16,84×` median)** midt i den australske ACMA/ITU-R **S-bånds luftfarts-/vejrradarallokering `[2700–2900 MHz]`**, fuldstændig fraværende i `S1`, `R1`, `R2` og `R3`.
2. **`HIP86214` / `GJ 682` (`P3 = 29,246σ` i `S3`)**: Et isoleret `8,7 ms` radarburst ved `2849,8–2852,2 MHz` (`Z_raw = 33,81`, fraværende i `S1`, `S2`, `R1–R3`) i samme `[2700–2900 MHz]`-radarallokering.
3. **`HIP47780` / `GJ 367` (`P3 = 9,131σ` i `S3`)**: Et enkelt `2,8 ms` (`3` tidsbins) transientburst ved `2916,6 MHz` (`Z_raw = 6,64`, fraværende i `S1`, `S2`) i den maritime/aeronautiske **`[2900–3100 MHz]`-radarallokering**.
4. **`HIP106440` / `GJ 832` (`P2 = 9,811σ` ved `DM = -46,45 pc cm^-3` i `S1`)**: Første hurtige `W=8`-tjek flaggede den som uafklaret (`~209σ`-plateau), hvorefter den matchede **`W=1` (`349,5 µs`) rå DM-bowtie** fra det direkte streamede HDF5-spektrum beviste, at der var tale om én enkelt `349,5 µs` bredbåndet jord-gnist over **`64` samtidige rå kanaler ved `t = 5,930 s`**: `DM = 0,0` toppe med **`567,83σ`** (`593,22σ` subbånds-sum), **`6,13×` stærkere** end både `DM = -46,45` (`92,68σ`) og `DM = +46,45` (`93,87σ`) med `0,987` perfekt `±DM`-symmetri — samt matchende `DM=0`-gnister i nabo-OFF (`R1 = 25,03σ`).

Med **alle `4/4` triggere og `16/16` top sub-tærskel-haler** entydigt verificeret som jordbaseret RFI/radar (`0` udestående kandidater), skærper Spor N27 den **sydlige Parkes sub-ms øvre grænse** næsten syvfold fra `45,22 %` (`3` stjerner i N23) til **`6,74623 %` Jeffreys (`10,06247 %` Uniform)** på **`28` sydlige stjerner**, og forener hele himlen i et **`75`-stjerners All-Sky sub-ms census** (`73` exoplanetværter, `450` skanninger, `15,10` mia. pixels) med **`Jeffreys f95 = 2,58860 %` (`Uniform 3,96828 %`)**.

---

## 1. Prospektiv Forsegling & Eksperimentel Opsætning

| Parametergruppe | Låst Værdi / Måling |
| :--- | :--- |
| **Prospektiv blind forsegling** | `METHOD_LOCK.json` & `IMPLEMENTATION_LOCK.json` forseglet **`2026-11-30T21:38:34.730906+00:00`** (før produktionsafslutning `2026-11-30T23:44:03.737973+00:00`) |
| **Instrument & Arkivformat** | **Parkes 64m (Murriyang)** S-band `_time.h5` (`[0:32768, 0, 512:1536]`, `dt = 349,525 µs`, `375,0 MHz` BW, `64` nedskalerede subbånd à `5,86 MHz`, `SEFD = 40 Jy`) |
| **Måludvalg (`inputs_n27_20261130`)** | **`25`** N23-urørte sydstjerner (`14 blpd3` + `11 blpd4`): **`24` exoplanetværter (`52` planeter)** + `HIP99240 / Delta Pav` (`RUWE = 2,856`); **`3`** `RUWE >= 1,4`; `min_sep = 7.531,22"` i Gaia DR3 |
| **Datamængde & Streaming** | **`150`** skanninger (`6` pr. stjerne: `S1/R1/S2/R2/S3/R3`, `861,9855 GiB` rå arkiv) strømmet i RAM til **`14,887 GiB`** (`0` `.h5`/`.npy` på disk, **`5.033.164.800`** rå pixels) |
| **Følsomhedskalibrering** | `Fluence_8.5sig = 0,23211 Jy·ms`; `min EIRP_peak = 3,221 × 10^8 GW` (`GJ887`); `median EIRP_peak = 2,653 × 10^9 GW`; `min E_iso,puls = 1,126 × 10^14 J` |

---

## 2. Parkes Sub-ms `2.000`-Forsøgs Injektions-Benchmark (`GJ1061 R3`)

| Signalklasse (`n = 400` pr. suite) | Matchet Kanal-Recall | Alle-Kanaler Recall | Klassisk `18 s` Spektral Recall |
| :--- | :---: | :---: | :---: |
| **`P1_PERIODIC_BEACON_FFT`** | **`96,25 %`** | `96,50 %` | `0,00 %` |
| **`P2_DISPERSED_ANTIDISPERSED_PULSE`** | **`97,00 %`** | `97,00 %` | `0,00 %` |
| **`P3_SUBBAND_DIGITAL_PACKET`** | **`99,75 %`** | `99,75 %` | `0,00 %` |
| **`P4_NONPERIODIC_CODED_PPM_TRAIN`** | **`96,25 %`** | `96,25 %` | `0,00 %` |
| **Gennemsnitlig Signal-Recall (`1.600` pos.)** | **`97,312 %`** | — | `0,00 %` |
| **`NULL_NOISE_FPR` (`400` rene `GJ1061 R3`-forsøg)** | **`0,00 %` (`0/400`)** | `0,00 %` | `0,00 %` |

![Parkes Sub-ms Benchmark](figures/fig_n27_01_parkes_subms_benchmark.png)

---

## 3. Stage 2 Triggere & Stage 3 Rå HDF5 Retsmedicin (`ZERO FORCED NEGATIVES`)

Alle `25` stjerners `P1–P4` scorer er sammenholdt mod deres respektive `OFF`-kontrolskanninger, og samtlige `4` Stage 2-triggere (+ `16` top sub-tærskel-haler i [`N27_STAGE3_FORENSIC_VETTING.csv`](results/N27_STAGE3_FORENSIC_VETTING.csv)) fik streamet rå HDF5-skiver direkte til [`N27_TRIGGER_RAW_FORENSICS.json`](results/N27_TRIGGER_RAW_FORENSICS.json):

| Stjerne | Kanal | `ON` / `OFF` (Ratio) | Rå HDF5-Måling | Stage 3 Dom (`0` Uafklarede) |
| :--- | :--- | :---: | :--- | :--- |
| **`GJ887`** (`S2/S3`) | `P3` Packet (`f=2799,4 MHz`) | `129,494 / 5,391` (`24,02×`) | `Z_raw=481,73` @ `2808,41 MHz`, **`FFT=800,035 Hz` (`16,84×` med)** i `S2` + `7,4 ms` @ `t=6,59 s` i `S3` | `KNOWN_SBAND_RADAR_AERONAUTICAL_ASR_MET_2700_2900MHZ` |
| **`HIP86214`** (`S3`) | `P3` Packet (`f=2852,2 MHz`) | `29,246 / 5,381` (`5,44×`) | `Z_raw=33,81` @ `2850,16 MHz`, enestående `8,7 ms` burst (`0,024 %` duty) i `S3` (`R2 DM=0=87,6σ`) | `KNOWN_SBAND_RADAR_AERONAUTICAL_ASR_MET_2700_2900MHZ` |
| **`HIP47780`** (`S3`) | `P3` Packet (`f=2916,6 MHz`) | `9,131 / 5,770` (`1,58×`) | `Z_raw=6,64` @ `2916,81 MHz`, enestående `2,8 ms` (`3` bins) burst i `S3` (`R3 DM=0=83,1σ`) | `KNOWN_SBAND_RADAR_MARITIME_AERONAUTICAL_2900_3100MHZ` |
| **`HIP106440`** (`S1`) | `P2` Pulse (`DM=-46,45`) | `9,811 / 5,260` (`1,87×`) | `t=5,930 s`, `64` samtidige kanaler: **`W=1 DM=0 = 567,83σ`** (`593,22σ` subbånd) vs `DM=±46,45 = 92,68/93,87σ` (**`6,13×`**, `sym=0,987`), `R1 DM=0=22,70σ` | `ZERO_DM_TERRESTRIAL_SPARK_SWEEP_LEAK` |

![25 Stjerner ON vs OFF](figures/fig_n27_02_25star_parkes_p1_p4_scores.png)
![Stage 3 Rå HDF5 Forensisk Bevis](figures/fig_n27_03_stage3_raw_forensics.png)

---

## 4. Sydlig Udvidelse (`28` Parkes Stjerner) & All-Sky `75`-Stjerners Sub-ms Syntese (`N23 + N27`)

| Kohorte | `N_raw` | `N_eff` | `k_unresolved` | Jeffreys `f_95` (%) | Uniform `f_95` (%) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **`N27_ALL_25_EFF`** | `25` | `24,328` | `0` | **`7,51642 %`** | `11,15505 %` |
| **`N27_EXOPLANET_HOSTS_24`** (`52` planeter) | `24` | `23,355` | `0` | **`7,81379 %`** | `11,57393 %` |
| **`N27_DIST_LE_10PC`** | `15` | `14,597` | `0` | `12,13144 %` | `17,47538 %` |
| **`N27_SPECTRAL_GK` / `N27_SPECTRAL_M`** | `13` / `11` | `12,651` / `10,704` | `0` / `0` | `13,82789 %` / `16,07411 %` | `19,70466 %` / `22,58201 %` |
| **`N27_HIGH_RUWE_GE_1P4`** | `3` | `2,919` | `0` | `45,22004 %` | `53,43599 %` |
| **`COMBINED_SOUTH_PARKES_28STAR_EFF`** (`N23:3 + N27:25`) | **`28`** | `27,247` | `0` | **`6,74623 %`** | **`10,06247 %`** |
| **`COMBINED_ALLSKY_SUBMS_EXO_EFF`** (`N23:49 + N27:24`) | **`73`** | `71,038` | `0` | **`2,65832 %`** | `4,07327 %` |
| **`COMBINED_ALLSKY_SUBMS_75STAR_RAW`** (`N23:50 + N27:25`) | **`75`** | `75,000` | `0` | **`2,52013 %`** | `3,86508 %` |
| **`COMBINED_ALLSKY_SUBMS_75STAR_EFF`** (`450` skan., `15,10` mia. px) | **`75`** | **`72,984`** | **`0`** | **`2,58860 %`** | **`3,96828 %`** |

![All-Sky 75-Stjerners Sub-ms Kort](figures/fig_n27_04_allsky_75star_subms_sky_map.png)
![Bayesianske Grænser All-Sky 75 Stjerner](figures/fig_n27_05_bayesian_f95_allsky_75star.png)
![Planted vs Real Parkes Cutouts](figures/fig_n27_06_p1_p4_planted_vs_empirical.png)

---

## 5. Audit & Reproducerbarhed

- **Ren stdlib verifikation:** `/usr/bin/python3 -S scripts/audit_n27_parkes_subms_exoplanet.py` $\rightarrow$ **`N27_PARKES_SUBMS_EXOPLANET_AUDIT: 12/12 PASSED`** (inkl. ikke-rekursiv N26 regression).
- **Kataloger & sporbarhed:** [`N27_25STAR_PARKES_SUBMS_CATALOG.csv`](results/N27_25STAR_PARKES_SUBMS_CATALOG.csv), [`N27_STAGE3_SUMMARY.json`](results/N27_STAGE3_SUMMARY.json), [`N27_MANIFEST_SHA256.json`](N27_MANIFEST_SHA256.json). (`external_contacts = 0`).
