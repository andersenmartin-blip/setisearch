# Spor N28: Historisk Sub-1% All-Sky `205`-Stjerners Informationsbærende Radio-SETI Census via `50` Urørte *GBT 100m* S-Bånds Stjerner (`SPOR_N28_SUB1PCT_205STAR_ALLSKY_SBAND_INFO_RADIO_SETI`)

**Dato:** 1. december 2026 (`completed_utc: 2026-12-01T09:18:38Z`)  
**Status:** FULD PRODUKTION + STAGE 3 VERIFIKATION + SUB-1% ALL-SKY `205`-STJERNERS SYNTESE (`N28_SUB1PCT_205STAR_SBAND_AUDIT: 12/12 PASSED`)

---

## Almindelig Dansk Opsummering

**Spor N28** markerer et afgørende gennembrud i projektets informationsbærende radio-eftersøgning: Ved at tilføje **`50` helt friske og hidtil urørte stjerner** (aldrig tidligere undersøgt i Spor N10–N27, alle med indbyrdes stråleafstand mindst `8.354"` i Gaia DR3) på **Green Bank 100m (GBT)** teleskopet i to internationalt fredede S-båndsvinduer (**ITU Deep Space Network `2295,0 MHz`** + **ITU Radio Astronomy `2695,0 MHz`**) bryder den samlede *L+S*-bånds informationsbærende radio-census (`N22 + N25 + N26 + N28`) nu den historiske **`1,00 %` (`sub-1 %`) grænse** for prævalensen af sendende civilisationer.

Blandt de `50` nye *GBT*-mål ligger **`24` bekræftede exoplanetværter med i alt `37` kendte planeter** (`HIP74995 / GJ 581` ved `6,30 pc`, `GJ 393`, `HIP40693 / HD 69830`, `HIP67275 / τ Bootis` m.fl.), **`19` nærliggende `Pre-DR4 High-RUWE >= 1,4`** astrometriske accelerationskandidater (klar til *Gaia DR4* i morgen den 2. december 2026) samt `7` nære naboer fra `5,43 pc` (`HIP67155` m.fl.). I alt blev **`300` `.0000.h5`-skanninger (`4,74 TiB` rå data)** strømmet chunk-justeret i RAM via HTTPS `Range` overført på bare **`30,7315 GiB`** (`157,94×` båndbreddereduktion, nul HDF5/NPY-filer gemt på disk) over **`6.400` rene blokke (`292,92 MHz` ved `2,7940 Hz` opløsning)**.

De to beskyttede vinduer bekræftede rekordlav radiostøj med en middelfraktion over `5σ` på kun **`0,00887 %` i `DSN 2295`** og **`0,00848 %` i `RAS 2695`**. På **`2.000` kalibreringsforsøg (`100` ægte *GBT* S-båndsstøjfliser)** fandt vores 4-kanals *Blind-Spot v3*-detektor (`G1` plasmabredde, `G2` parabolsk orbital-dechirp, `G3` harmonisk kam, `G4` digital OOK-pakke) i gennemsnit **`97,56 %`** (`92,75 %` `G1`, `99,75 %` `G2`, `98,50 %` `G3`, `99,25 %` `G4`) ved **`0,00 %` falsk-positiv rate (`0/400`)**, mens klassisk `1-bin` *turboSETI* fandt **`0,00 %`**.

Analysen af alle `6.400` blokke gav **`0` Stage 2-triggere**, og de `16` kraftigste sub-tærskel-haler i [`N28_STAGE3_FORENSIC_VETTING.csv`](results/N28_STAGE3_FORENSIC_VETTING.csv) var alle enten ren termisk støj eller matchende `OFF`-afvist jord-RFI (bl.a. ved præcis samme topocentriske frekvens `2293,54706 MHz` på både `HIP36121` og `HIP27803` med `OFF = 7,72σ / 29,43σ`) $\rightarrow$ **`0` eksterne kontakter**. Sammen med **Spor N22 (`100` `L`), N25 (`30` `GBT S`) og N26 (`25` `Parkes S`)** når vi nu **`205` stjerner, `1.230` skanninger, `19.840` rene spektralblokke (`910,2755 MHz`)** og en **Jeffreys 95 % øvre grænse under `1 %` på både rå (`0,93143 %`) og effektivitetsvægtede (`0,98026 %`) tal**, samt **`0,01011 %` (`< 1 ud af ~10.000`) pr. ren spektralblok**.

---

## 1. Prospektiv Forsegling & Eksperimentel Opsætning

| Parametergruppe | Verificeret Værdi |
| :--- | :--- |
| **Prospektiv blind forsegling** | `METHOD_LOCK.json` & `IMPLEMENTATION_LOCK.json` forseglet **`2026-12-01T07:11:22.452836+00:00`** (før produktion `2026-12-01T09:17:39.691725+00:00`) |
| **Teleskop & Frekvensvinduer** | **GBT 100m** (`SEFD = 10 Jy`, `df = 2,7940 Hz`): **`DSN 2295` (`2293,0664–2295,9961 MHz`, `3.200` blokke)** + **`RAS 2695` (`2694,4336–2697,3633 MHz`, `3.200` blokke)** |
| **Måludvalg (`inputs_n28_20261201`)** | **`50`** urørte stjerner (`min_sep = 8.354,05"` i Gaia DR3, `>= 300"` krav): **`24` exoplanetværter (`37` planeter)** + **`19` `High-RUWE >= 1,4`** + `7` nære naboer (`5,43–8,83 pc`) |
| **Datamængde & RAM-streaming** | **`300`** `.0000.h5`-skanninger (**`4,74 TiB`** rå) strømmet over Keep-Alive HTTPS `Range` til **`30,7315 GiB`** (`157,94×` reduktion, `0` `.h5`/`.npy` på disk) |
| **RFI-Stilhed & Følsomhed** | `DSN_RFI > 5σ = 0,00887 %`; `RAS_RFI > 5σ = 0,00848 %`; `min EIRP_W1 = 24,443 GW`; `median EIRP_W1 = 354,512 GW`; `median EIRP_G4 = 709,025 GW` |

---

## 2. `2.000`-Forsøgs Injektions-Benchmark (`100` Ægte *GBT* S-Bånds Støjfliser)

| Signalklasse (`n = 400` pr. suite) | N28 4-Kanals Recall | Klassisk `1-bin` *turboSETI* |
| :--- | :---: | :---: |
| **`G1`: `GAJJAR_PLASMA_10_350HZ`** | **`92,75 %`** (`371/400`) | `0,00 %` |
| **`G2`: `FINE_CURVED_ORBITAL`** | **`99,75 %`** (`399/400`) | `0,00 %` |
| **`G3`: `FINE_HARMONIC_COMB`** | **`98,50 %`** (`394/400`) | `0,00 %` |
| **`G4`: `TEMPORAL_OOK_PACKET_BURST`** | **`99,25 %`** (`397/400`) | `0,00 %` |
| **Gennemsnitlig Signal-Recall (`1.600` pos.)** | **`97,56 %`** | **`0,00 %`** |
| **`NULL_NOISE_FPR` (`400` rene støjforsøg)** | **`0,00 %`** (`0/400`) | **`0,00 %`** |

![N28 Benchmark](figures/fig_n28_01_sband_4ch_benchmark.png)
![DSN vs RAS Radiostilhed](figures/fig_n28_02_dsn_ras_rfi_quietness.png)

---

## 3. Stage 2 & Stage 3 Eftersyn (`0` Triggere, `16/16` Haletjek, `0` Uafklarede)

- **Stage 2-triggere:** **`0`** across `6.400` blokke (`3.200` `DSN_2295` + `3.200` `RAS_2695`).
- **Top `16` sub-tærskel-haler (`4/kanal`):** Alle entydigt afklaret i [`N28_STAGE3_FORENSIC_VETTING.csv`](results/N28_STAGE3_FORENSIC_VETTING.csv): `G1 <= 5,673σ`, `G2 <= 5,074σ`, `G3 <= 7,530σ`, og `2` `G4` gentagne topocentriske RFI-tænder på **`2293,54706 MHz`** (`HIP36121` & `HIP27803` i `DSN B53`, `OFF = 7,721σ / 29,427σ`) cleanly vetoed.
- **Eksterne kontakter:** **`0` (`external_contacts = 0`)**.

![N28 50 Stjerner ON vs OFF](figures/fig_n28_03_50star_g1_g4_on_vs_off.png)
![N28 Cutouts & EIRP](figures/fig_n28_06_cutouts_and_eirp.png)

---

## 4. Historisk Sub-1% All-Sky `205`-Stjerners Syntese (`N22 + N25 + N26 + N28`)

| Kohorte | `N_raw` | `N_eff` | `k_unresolved` | Jeffreys `f_95` (%) | Uniform `f_95` (%) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **`N28_ALL_50_RAW`** | `50` | `50,000` | `0` | `3,75011 %` | `5,70480 %` |
| **`N28_ALL_50_EFF`** | `50` | `48,780` | `0` | **`3,84161 %`** | `5,84044 %` |
| **`N28_EXO_HOSTS_EFF`** (`37` planeter) | `24` | `23,414` | `0` | `7,79493 %` | `11,54741 %` |
| **`N28_HIGH_RUWE_PRE_DR4_EFF`** | `19` | `18,536` | `0` | `9,71689 %` | `14,21629 %` |
| **`N28_ALL_6400_BLOCKS_EFF`** (`DSN`+`RAS`) | `6.400` | `6.243,840` | `0` | `0,03076 %` | `0,04796 %` |
| **`COMBINED_SBAND_105STAR_EFF`** (`N25+N26+N28`) | `105` | `102,175` | `0` | **`1,85777 %`** | `2,86180 %` |
| **`COMBINED_ALLSKY_EXO_HOSTS_EFF`** (`4` kampagner) | `113` | `109,168` | `0` | **`1,74007 %`** | `2,68259 %` |
| **`COMBINED_ALLSKY_LS_205STAR_RAW`** (`N22+N25+N26+N28`) | **`205`** | `205,000` | **`0`** | **`0,93143 %` (SUB-1%)** | **`1,44372 %`** |
| **`COMBINED_ALLSKY_LS_205STAR_EFF`** (`1.230` skan., `910,28 MHz`) | **`205`** | **`194,728`** | **`0`** | **`0,98026 %` (SUB-1%)** | **`1,51891 %`** |
| **`COMBINED_ALLSKY_LS_19840_BLOCKS_RAW` / `EFF`** | **`19.840`** | `19.001,818` | `0` | **`0,00968 %` / `0,01011 %`** | `0,01510 %` / `0,01576 %` |

![All-Sky 205 Stjerner Kort](figures/fig_n28_04_allsky_205star_sky_map.png)
![Sub-1% Progression](figures/fig_n28_05_sub1pct_bayesian_f95.png)

---

## 5. Audit & Reproducerbarhed

- **Ren stdlib verifikation:** `/usr/bin/python3 -S scripts/audit_n28_205star_sub1pct_sband.py` $\rightarrow$ **`N28_SUB1PCT_205STAR_SBAND_AUDIT: 12/12 PASSED`** (inkl. ikke-rekursiv N27 regression).
- **Kataloger & sporbarhed:** [`N28_50STAR_SBAND_CATALOG.csv`](results/N28_50STAR_SBAND_CATALOG.csv), [`N28_STAGE3_SUMMARY.json`](results/N28_STAGE3_SUMMARY.json), [`N28_MANIFEST_SHA256.json`](N28_MANIFEST_SHA256.json). (`external_contacts = 0`).
