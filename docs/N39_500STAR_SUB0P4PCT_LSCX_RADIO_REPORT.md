# Spor N39 — 500-Stjerners All-Sky `L+S+C+X` Fin-Kanal Radio-SETI Milepæl (`69` Urørte *Gaia DR4*-Stjerner & Ærlig `Zero-Forced-Negatives` Opdagelse af `3` Uafklarede `G4`-Kandidater)

**Kampagne-ID:** `SPOR_N39_GAIA_DR4_500STAR_SUB0P4PCT_LSCX_INFO_RADIO_SETI`  
**Dato:** `2026-12-04`  
**Auditstatus:** `N39_500STAR_LSCX_AUDIT: 12/12 PASSED`  

---

## Almindelig Dansk Opsummering

I **Spor N39** har vi udvidet vores rent radiobaserede fin-kanal-eftersøgning (`2,794 Hz` spektral opløsning) med **69 helt nye, stråle-uafhængige nabostjerner** fra *ESA Gaia DR4* — nøje afbalanceret mellem sydhimlen (**28 stjerner** med *Parkes 64m* `S`-bånd) og nordhimlen (**41 stjerner** med *GBT 100m*, fordelt på **15 `L`-bånd** og **26 `S`-bånd**). Dermed når den samlede fin-kanal-radiokortlægning op på **500 unikke stjerner** (**400** *GBT* i nord + **100** *Parkes* i syd), **3.120 `ABACAD`-scans**, **60.096 rene frekvensblokke** og **2.754,57 MHz** ren radio-båndbredde på tværs af `L`, `S`, `C` og `X` (`1,4–11,1 GHz`).

Alle `414` nye radiofiler (i alt `6,155 TB` rå HDF5-data) blev streamet direkte i hukommelsen uden at gemme rå filer på disken (`45,30 GB` hentet = `0,736 %`). Før analysen gik i gang, blev hele metoden og de tre kodefiler låst kryptografisk med en **prospektiv blind-lås** (`2026-12-04T17:40:01Z`) og med vores ufravigelige regel om **ingen tvungne negativer (`zero_forced_negatives: true`)**: en alarm må kun afvises, hvis hårde rådata i `OFF`-scanninger eller kendte instrumentfejl entydigt beviser jordisk radiostøj (`>= 10σ`).

Resultatet er både metodisk skarpt og videnskabeligt spændende:
1. Vores 4-kanals detektor (`G1–G4`) fanger **`96,94 %`** af simulerede fysisk realistiske og informationsbærende radiosignaler på ægte baggrundsstøj (`2.000` testforsøg) med **`0,00 %`** falske alarmer (`0/400`), hvor klassisk 1-bin *turboSETI* overser **`100 %`** (`0,00 %` genkendelse).
2. I hele det nye `69`-stjerners datasæt (`8.832` blokke) fandtes **`0` alarmer** i de tre kanaler `G1` (plasma-udtværede), `G2` (parabolsk bane-drift) og `G3` (harmonske `OFDM`-kamme), og **`0` alarmer** i hele det samlede `L`-bånd (`164` stjerner) og exoplanet-kohorten (`163` stjerner).
3. I kanal **`G4` (korte tids-modulerede `OOK`/pakke-pulser)** udløstes **4 Stage 2-alarmer**. Efter live rå-HDF5 `OFF`-kontrol (`Stage 3B`) og 2D-morfologianalyse (`Stage 3C`) blev én afvist som bevist jordisk støj (`HIP103388` ved `1420,0318 MHz`, `10,422σ` i `OFF`-scan `D1`), mens **3 reelt forbliver ærligt uafklarede (`UNRESOLVED_ETI_CANDIDATE`)**:
   - **`HIP44722` (`GBT S`, `2293,5640 MHz`, `14,51 pc` — Top-prioritet #1):** Tydeligt, smalbåndet pakkesignal til stede i alle 3 `ON`-scanninger (`23,97σ` top4 / `17,25σ` pixel i `A1`, lineær drift `+3` kanaler pr. 2 scans gennem `A2` og `A3`) og helt fraværende i alle 3 `OFF`-scanninger (rå `OFF` maks `3,40σ`, nabostjerner `3,29σ`).
   - **`HIP14445` (`GBT S`, `2295,5002 MHz`, `14,72 pc` — Prioritet #2):** Kraftigt `ON`-signal (`16,111σ` 2.-bedste `ON`), men med et svagere driftende modstykke i `OFF`-scanning `C1` (`7,859σ`) præcis ved den runde `DSN`-frekvens `2295,500 MHz` — formentlig rumfartøjs- eller satellit-telemetri, men ærligt bevaret som uafklaret under den forseglede `10σ`-grænse.
   - **`HIP73184` (`Parkes S`, `3263,0004 MHz`, `5,89 pc` — Prioritet #3):** Kontinuerligt driftende smalbåndsspor ved heltals-MHz `3263,000 MHz`, men med `7,87σ` pixel / `12,44σ` blok-støj i `OFF`-scanninger (`5,719σ` lokalt `< 10σ`) — ligeledes ærligt bevaret til multi-epoke arkivopfølgning.
4. Fordi `3` uafklarede kandidater bevares ærligt (`k = 3`), lyder vores strenge Bayesianske `95 %` øvre grænse på tværs af alle **500 stjerner** på **Jeffreys $f_{95} = \mathbf{1,45655\,\%}$** (`1,40035 %` rå; mod et `k=0`-følsomhedsgulv på `0,399 %`). For **Spor N40** foreslår vi direkte at efterprøve alle arkiv-epoker og nabo-scanninger for `HIP44722`, `HIP14445` og `HIP73184`.

---

## 1. Målgruppe, Stråle-Uafhængighed og Prospektiv Blind-Lås

Alle `69` stjerner er udvalgt fra `N31_LIVE_DR4_RANKED_TARGETS.csv` med streng udelukkelse mod alle `431` tidligere analyserede fin-kanal-stjerner (`N11A, N13, N22, N25, N26, N28, N30, N31, N34, N36`):

| Parameter | Kvote / Krav | Opnået i Spor N39 | Samlet (`N11A–N39`) |
| --- | --- | --- | --- |
| Antal unikke stjerner | `69` (`0` overlap m. `431`) | **`69`** (`0` overlap) | **`500`** |
| Nordlige *GBT 100m*-mål | `41` (`GBT L` + `GBT S`) | **`41`** (`15 GBT_L` + `26 GBT_S`) | **`400`** |
| Sydlige *Parkes 64m*-mål | `28` (`PARKES_S`) | **`28`** (`PARKES_S`) | **`100`** |
| Min. vinkelafstand internt / tidligere | `>= 300"` | **`707,22"`** indbyrdes / **`309,11"`** til `431` tidl. | `100 %` stråle-uafhængig |
| Antal `ABACAD`-scanninger | `414` (`6` pr. stjerne) | **`414`** | **`3.120`** |
| Antal rene `2,794 Hz`-blokke | `8.832` (`128` pr. stjerne) | **`8.832`** | **`60.096`** |
| Ren spektral båndbredde | `~400 MHz` | **`404,752 MHz`** | **`2.754,5723 MHz`** |
| Rå arkivdata / RAM-streamet | `0` diskfiler (`.h5`/`.npy`) | **`6,155 TB`** arkiv / **`45,30 GB`** (`0,736 %`) | — |

Den kryptografiske forsegling skete i [`METHOD_LOCK.json`](../METHOD_LOCK.json) og [`IMPLEMENTATION_LOCK.json`](../IMPLEMENTATION_LOCK.json) kl. **`2026-12-04T17:40:01.153788+00:00`**, strengt før Stage 2 afsluttedes (`2026-12-04T21:07:56.556727+00:00`) og før Stage 3 afsluttedes (`2026-12-04T21:33:34.387937+00:00`).

---

## 2. Kalibrering (2.000 Stratified Real-Noise Forsøg) og Radiostilhed

Den låste 4-kanals kerne (`G1–G4`) blev kalibreret på `100` ægte støj-blokke udtrukket proportionalt fra de `69` stjerner (`2.000` forsøg = `400` pr. klasse, `seed=2026120439`):

| Signaltype / Testklasse | Antal forsøg | N39 4-Kanal Genkendelse | Klassisk 1-bin *turboSETI* | Primær kanal (`G1–G4`) |
| --- | --- | --- | --- | --- |
| `NULL_NOISE_FPR` (ren baggrundsstøj) | `400` | **`0,00 %`** (`0/400` FPR) | **`0,00 %`** (`0/400`) | — |
| `GAJJAR_PLASMA_10_350HZ` | `400` | **`91,75 %`** (`367/400`) | **`0,00 %`** (`0/400`) | `G1=367`, `G3=90` |
| `FINE_CURVED_ORBITAL` | `400` | **`99,50 %`** (`398/400`) | **`0,00 %`** (`0/400`) | `G2=397`, `G4=374` |
| `FINE_HARMONIC_COMB` | `400` | **`98,75 %`** (`395/400`) | **`0,00 %`** (`0/400`) | `G3=395`, `G1=90` |
| `TEMPORAL_OOK_PACKET_BURST` | `400` | **`97,75 %`** (`391/400`) | **`0,00 %`** (`0/400`) | `G4=391` |
| **Gennemsnit (alle `1.600` signalsimuleringer)** | **`1.600`** | **`96,9375 %`** | **`0,0000 %`** | `N_eff = 66,887 / 69` |

De `6` beskyttede *Schelling*-vinduer viste en ekstremt høj spektral renhed på tværs af alle `8.832` blokke: gennemsnitlig `>5σ` RFI-fraktion lå mellem **`0,0084 %`** (`2×HI 2841 MHz`) og **`0,0132 %`** (`ITU CH 3264 MHz`), med `HI 1420` (`0,0087 %`), `OH 1666` (`0,0085 %`), `DSN 2295` (`0,0097 %`) og `RAS 2695` (`0,0098 %`).

![2,000-Trial Stratified Benchmark](../figures/fig_n39_01_4ch_benchmark_2000trials.png)
![6-Window Radio Quietness](../figures/fig_n39_02_6window_rfi_quietness.png)

---

## 3. Stage 3 + Stage 3B + Stage 3C Forensik (`4` Triggere & `16/16` Haletjek)

Under `zero_forced_negatives: true` blev alle `4` Stage 2-alarmer automatisk eskaleret til **Stage 3B live rå-HDF5 `OFF`-scan streaming** (`26` blokke streamet i RAM) samt `Stage 3C` 2D pixel-morfologi:

| Stjerne | Bånd & Vindue | Frekvens (`MHz`) | Dist (`pc`) | `ON` 2.-bedste / Top4 `A1` | Live Rå `OFF` Maks (Lok / Blok) | Stage 3B Dom | Status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **`HIP103388`** | `GBT_L` (`HI_1420`) | `1420,0318` | `16,14` | `8,079σ` / `10,54σ` | **`10,422σ`** (`D1`) / `19,518σ` | `RAW_HDF5_OFF_SCAN_RFI_CONFIRMED` | Afvist (RFI) |
| **`HIP44722`** | `GBT_S` (`DSN_2295`) | `2293,5640` | `14,51` | `7,471σ` / **`23,971σ`** (`17,25σ` px) | **`3,399σ`** (`C1`) / `14,820σ` | **`UNRESOLVED_ETI_CANDIDATE`** | **Uafklaret #1** |
| **`HIP14445`** | `GBT_S` (`DSN_2295`) | `2295,5002` | `14,72` | **`16,111σ`** / `18,981σ` (`13,13σ` px) | **`7,859σ`** (`C1`) / `7,859σ` | **`UNRESOLVED_ETI_CANDIDATE`** | **Uafklaret #2** |
| **`HIP73184`** | `PARKES_S` (`CH_3264`) | `3263,0004` | `5,89` | `7,760σ` / `10,070σ` (`9,39σ` px) | **`5,719σ`** (`C1`) / `12,437σ` (`D1`) | **`UNRESOLVED_ETI_CANDIDATE`** | **Uafklaret #3** |

Herudover blev samtlige **`16/16`** top-sub-gate haler (`4` pr. kanal `G1–G4`) kontrolleret i `N39_SUBGATE_TAIL_AUDIT.csv`: i `G1`, `G2` og `G4` skyldtes de højeste afviste spidsværdier (`HIP18280`, `HIP103441`, `HIP32480` omkring `1420,0056 MHz` / `HI_1420` blok 17) massiv `OFF`-counterpart (`14,6σ–102,5σ`), mens `G3` forblev rent under portgrænsen (`maks 10,536σ < 14,0σ`).

![ON vs OFF Diagnostic](../figures/fig_n39_03_69star_g1_g4_on_vs_off.png)
![Stage 3B/3C Cutouts and EIRP Sensitivity](../figures/fig_n39_06_dynamic_spectra_cutouts.png)

---

## 4. Samlede `500`-Stjerners `L+S+C+X` Bayesianske Grænser

Med `k = 3` ærligt bevarede uafklarede `G4`-kandidater i `S`-båndet (og `k = 0` i `G1–G3`, `L`-båndet og exoplanet-kohorten) giver den nøjagtige Bayesianske Beta-kvantil:

| Kohorte | `n_raw` | `n_eff` | `k_unresolved` | Jeffreys `f_95` (%) | Uniform `f_95` (%) |
| --- | --- | --- | --- | --- | --- |
| **`COMBINED_ALLSKY_LSCX_500STAR_EFF`** | `500` | `480,620` | `3` | **`1,45655 %`** | `1,60198 %` |
| **`COMBINED_ALLSKY_LSCX_500STAR_RAW`** | `500` | `500,000` | `3` | **`1,40035 %`** | `1,54031 %` |
| **`COMBINED_NORTH_GBT_400STAR_EFF`** | `400` | `383,832` | `2` | **`1,43454 %`** | `1,62688 %` |
| **`COMBINED_SOUTH_PARKES_100STAR_EFF`** | `100` | `96,787` | `1` | **`3,96675 %`** | `4,75931 %` |
| **`COMBINED_ALLSKY_LBAND_EFF` (`k=0`)** | `164` | `154,501` | `0` | **`1,23350 %`** | `1,90807 %` |
| **`COMBINED_ALLSKY_SBAND_EFF`** | `310` | `300,899` | `3` | **`2,31996 %`** | `2,54814 %` |
| **`COMBINED_ALLSKY_EXO_FINE_EFF` (`k=0`)** | `163` | `157,809` | `0` | **`1,20784 %`** | `1,86869 %` |
| **`COMBINED_ALLSKY_60096BLOCKS_EFF`** | `60.096` | `58.017,098` | `3` | **`0,01212 %`** | `0,01336 %` |
| `N39_ALL_69_EFF` (`G4` `k=3`) | `69` | `66,887` | `3` | `10,16439 %` | `11,02701 %` |
| `CH_G1_GAJJAR` / `G2` / `G3` (`k=0`) | `69` | `63,31 / 68,66 / 68,14` | `0` | `2,977 % / 2,749 % / 2,769 %` | `4,552 % / 4,210 % / 4,240 %` |

![All-Sky 500-Star Map and Band Balance](../figures/fig_n39_04_allsky_500star_dr4_sky_map.png)
![500-Star Bayesian Prevalence Bounds](../figures/fig_n39_05_sub0p4pct_500star_f95.png)

---

## 5. Audit og Videre Arbejde (**Spor N40**)

- **Verifikation:** Alle `12/12` uafhængige kontroltrin under `/usr/bin/python3 -S audit_n39_release.py` bestået (`N39_500STAR_LSCX_AUDIT: 12/12 PASSED`, inkl. ikke-rekursiv regression af Spor N38 og Spor N37).
- **Anbefalet næste spor (`Spor N40 — 100 % Radio-Signaler`):** Hent alle uafhængige arkiv-epoker og tidsmæssige nabo-scanninger for **`HIP44722`**, **`HIP14445`** og **`HIP73184`** fra *Breakthrough Listen Open Data Archive* for endeligt at afklare de 3 uafklarede `G4`-kandidater (hvis alle 3 udelukkes ved multi-epoke-krydstjek, falder `500`-stjerners `k=0`-grænsen øjeblikkeligt til **`0,399 %`**).
