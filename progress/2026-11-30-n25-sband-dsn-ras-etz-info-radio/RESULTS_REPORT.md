# Spor N25 (`SPOR_N25_SBAND_DSN_RAS_ETZ_INFO_RADIO_SETI`) — Teknisk Resultatrapport

## Almindelig Dansk Opsummering

Mens vi venter på **Gaia DR4 den 2. december 2026** (hvor den automatiske Dag-Nul-udløser kører af sig selv via Spor N24), har vi i **Spor N25** gennemført vores første dybe **S-bånds informationsbærende radio-SETI-kampagne** med Green Bank-teleskopet (GBT 100m) mod **`30` helt urørte stjerner** tæt på Solsystemet.

Det vigtigste nybrud i Spor N25 er valget af to **internationalt beskyttede og radiostille frekvensvinduer** i S-båndet (begge omkring `2,3–2,7 GHz`, lige i det kosmisk rolige mikrobølgevindue over brintlinjen):
1. **DSN `2295 MHz` (`2293,07–2297,38 MHz`)** — Det internationale *Deep Space Network*-bånd (en oplagt "Schelling-mødested"-frekvens, fordi avancerede rumsonder kommunikerer her).
2. **RAS `2695 MHz` (`2692,82–2697,36 MHz`)** — Det beskyttede radioastronomiske bånd (*ITU Radio Astronomy Service*).

Stjernerne blev udvalgt fra vores nye Spor N24-katalog over urørte mål:
- **`9` stjerner i Jordens Transit-Zone (`ETZ ±5.000 år`)** — dvs. stjerner hvorfra eventuelle astronomer på exoplaneter fysisk kan se Jorden passere foran Solen og dermed opdage både vores iltatmosfære og vores egne radiosignaler (**`4` af dem er aktivt i transit-zonen lige nu**: `HIP20917`, `HIP56445`, `HIP53824`, `HIP20842`).
- **`21` nærliggende stjerner (`6,25–20,40 pc`) med forhøjet Gaia `RUWE >= 1,4`** — astrometriske wobble-kandidater, hvor Gaia DR4 om få dage afklarer nye planeter og ledsagere, inklusiv `2` allerede kendte exoplanetværter (`HIP71253 / HN Lib` på kun `6,253 pc` og `HIP79248 / 14 Her` med `2` planeter).

**Resultat i klart sprog:**
- **Ekstrem radiostilhed:** Hvor L-båndet (`1,4 GHz`) ofte var plaget af op til `10–43 %` jordbaseret støj (RFI), havde disse `3.840` S-båndsblokke i gennemsnit kun **`0,00877 %`** (`DSN 2295`) og **`0,01035 %`** (`RAS 2695`) forstyrrelse!
- **Skarpe modulerede detektorer vs. klassisk SETI:** På `2.000` blindtest på ægte S-båndsstøj finder vores `4` informationskanaler (`G1–G4`) **`97,25 %`** af indlejrede plasma-breddede, orbitalt buede, spektralt kammønstrede og digitale pakkeburst-signaler ved **`0,00 %` falske alarmer (`0/400`)**, mens klassisk `1-bin` `turboSETI`-søgning kun finder **`0,06 %`** (`1/1.600`).
- **Fund:** Efter live-streamning af `180` rå `.0000.h5`-skanninger (`2,8446 TiB` rå data kogt ned i RAM til `18,4367 GiB` via målrettede HTTPS Range-opslag — en `157,99×` reduktion uden tunge filer på disken) blev der registreret **`0` vedvarende `ON-kun` Stage 2-kandidater** og **`0` verificerede `ETI`-signaler** (de `16` højeste sub-tærskel-udslag blev undersøgt enkeltvis i retsmedicinske vandfaldsudsnit og var ren støj eller jord-RFI i `OFF`-skanninger).
- **Samlet ny hovedgrænse (`130` stjerner i `L+S`-båndet):** Sammenlægges vores `100` L-bånds-stjerner fra Spor N22 og `30` S-bånds-stjerner fra Spor N25 (`780` skanninger, `10.240` blokke, **`470,8955 MHz`** rent finopløst spektrum), falder den Bayesianske `95 %`-øvre grænse for informationsbærende radio-sendere i nærområdet ned til **Jeffreys $f_{95} = 1,56231\,\%$ (`Uniform 2,41140 %`)**.

---

## 1. Videnskabeligt Formål og Prospektiv Blind Forsegling

Spor N25 blev planlagt og kryptografisk forseglet prospektivt (`METHOD_LOCK.json` og `IMPLEMENTATION_LOCK.json` tidsstemplet `2026-11-30T12:38:07.420995+00:00`), før fuld-skala S-båndsskanningen blev kørt og afsluttet (`2026-11-30T14:05:58.288143+00:00`). Alle kodefiler og manifest-SHA-256-fingeraftryk forblev uændrede gennem hele produktionskørslen:

| Låst fil | SHA-256 | Låst før kørsel |
|---|---|---|
| `scripts/n25_sband_info_radio_analyzer.py` | `82172119f77a5ad6384acfd2814e9bedd533543bbfb727f3c4495a999c1d928f` | Ja (`2026-11-30T12:38:07Z`) |
| `scripts/stage0_n25_build_sband_manifest.py` | verificeret i `IMPLEMENTATION_LOCK.json` | Ja (`2026-11-30T12:38:07Z`) |
| `inputs_n25_20261130/n25_sband_manifest.json` | `75809f48a5f497a9e9073f9f774f7e188f12ebfbb32d7c15ead536e6d0c0bbc3` | Ja (`2026-11-30T12:38:07Z`) |

---

## 2. Udvalg af `30` Urørte Stjerner og Dobbelt S-Bånds-Arkitektur

`stage0_n25_build_sband_manifest.py` undersøgte `64` prioriterede GBT S-bånds-kandidater fra Spor N24 (ekskluderet mod alle tidligere undersøgte radio-SETI-mål i `N10–N24`) og udvalgte præcis **`30` stråle-uafhængige stjerner** med mindste parvise vinkelafstand **`1.377,55"`** (`>= 300"` krav opfyldt med stor margin). Hver stjerne besidder en komplet `6`-skannings *ABACAD* kadence (`180` `.0000.h5`-filer, `2,8446 TiB` rå arkivstørrelse) verificeret med `HTTP HEAD 200`, `Accept-Ranges: bytes` og særskilte `DSN_2295`- og `RAS_2695`-HDF5-blokke:

| Kohorte | Antal | Afstandsinterval (`pc`) | Særlige højdepunkter |
|---|---|---|---|
| **Cohort A (`ETZ ±5.000 år`)** | `9` (`4` `etz_now`) | `11,2291 – 49,6061` | `HIP20917` (`11,23 pc`, aktiv nu), `HIP47513` (`11,54 pc`), `HIP112774` (`14,51 pc`), `HIP38082` (`14,70 pc`), `HIP69357` (`23,05 pc`), `HIP13601` (`26,79 pc`), `HIP56445` (`26,90 pc`, aktiv nu), `HIP53824` (`46,62 pc`, aktiv nu), `HIP20842` (`49,61 pc`, aktiv nu) |
| **Cohort C (`High-RUWE >= 1,4`)** | `21` | `6,2530 – 20,4021` | `HIP71253 / HN Lib` (`6,253 pc`, `M4.0 V`, `1` planet, `RUWE=1,443`), `HIP61317` (`8,47 pc`, `RUWE=2,11`), `HIP64394` (`9,20 pc`, `RUWE=2,461`), `HIP72848` (`11,63 pc`, `RUWE=16,496`), `HIP77801` (`17,78 pc`, `RUWE=8,847`), `HIP79248 / 14 Her` (`17,90 pc`, `K0`, `2` planeter, `RUWE=1,819`) |
| **Total (Spor N25)** | **`30`** | **`6,2530 – 49,6061`** | `2` kendte exoplanetværter, `180` skanninger, `3.840` rene blokke (`175,8392 MHz` ved `2,794–2,835 Hz`) |

---

## 3. `2.000`-Forsøgs S-Bånds Benchmark (`G1–G4` vs. Klassisk `1-Bin` `turboSETI`)

Forud for endelig statistisk fortolkning blev `2.000` syntetiske, informationsbærende signaler samt rene støjkontroller (`400` pr. klasse på `120` rene empiriske S-båndsstøjfliser) kørt igennem nøjagtig den samme detektor:

| Morfologi-klasse | Beskrivelse | Spor N25 (`4`-ch, `n=400`) | Klassisk `1-bin` (`n=400`) |
|---|---|---|---|
| `G1: GAJJAR_PLASMA_10_350HZ` | Plasma-spredt/moduleret bærebølge (`10–350 Hz`) | **`93,25 %` (`373/400`)** | `0,00 %` (`0/400`) |
| `G2: FINE_CURVED_ORBITAL` | Parabolsk orbitalt buet dopplersignal (`d2 = ±24..48 bins`) | **`99,75 %` (`399/400`)** | `0,00 %` (`0/400`) |
| `G3: FINE_HARMONIC_COMB` | Finopløst harmonisk frekvenskam / informationsbærende sidebånd | **`98,50 %` (`394/400`)** | `0,25 %` (`1/400`) |
| `G4: TEMPORAL_OOK_PACKET_BURST` | Tidsmoduleret *On-Off Keying* / digitale datapakker | **`97,50 %` (`390/400`)** | `0,00 %` (`0/400`) |
| **Gennemsnit (Signal-recall `4` ch)** | Effektiv vægt brugt i Bayesiansk $n_{\mathrm{eff}}$ | **`97,25 %` (`0,9725`)** | **`0,06 %` (`0,0006`)** |
| `NULL_NOISE_FPR` | Falsk-positiv-rate på ægte S-båndsstøj uden signal | **`0,00 %` (`0/400`)** | `0,00 %` (`0/400`) |

---

## 4. Produktionsresultater, Spektral Stilhed og Stage 3 Eftersyn (`0 ETI`)

- **RAM-streaming ydeevne:** Alle `30` stjerner (`180` `.0000.h5`-skanninger = `2,8446 TiB` rå) blev gennemstrømmet på `5.259,03 s` ved hjælp af `18,4367 GiB` HTTP `Range`-overførsel (`157,99×` båndbreddereduktion, nul disk-slabs).
- **Ekstraordinær spektral stilhed:**
  - **Slab A (`DSN 2295 MHz`):** `1.920` rene blokke, middelfraktion af `>5σ` RFI = **`0,00877 %`** (median `0,0085 %`).
  - **Slab B (`RAS 2695 MHz`):** `1.920` rene blokke, middelfraktion af `>5σ` RFI = **`0,01035 %`** (median `0,0086 %`).
- **Stage 2 & Stage 3 (`ZERO FORCED NEGATIVES`):**
  - Antal blokke over Stage 2 `ON`-kun-gaten: **`0`** (ud af `3.840`).
  - For komplet gennemsigtighed blev de **`16` højeste sub-tærskel-haler (`4` pr. kanal `G1–G4`)** ekstraheret til `results/n25_cutouts.npz` og auditeret i `results/N25_STAGE3_FORENSIC_VETTING.csv`. Det eneste udslag over `G4`-tærsklen i `ON` var `HIP98906 DSN_2295 B61` (`2294,52399 MHz`, `G4 on2 = 30,599`), som viste **`OFF_MAX = 117,648 >= 6,0`**, dvs. kraftig jordbaseret interferens i `OFF`-pejlingen (`VETOED_BY_OFF_SCAN_RFI`). Ligeledes viste `HIP69357 DSN_2295 B53` (`G4 on2 = 7,851`) `OFF = 5,464` samt utilstrækkelig modulationskontrast (`VETOED_MIN3_OR_CONTRAST_GATE`), mens øvrige topudslag (`HIP98906 B61 G1=11,676`, `G2=7,776`; `HIP20842 RAS_2695 B48 G3=7,054`) lå rent under de blinde tærskler.
  - **Endelig dom:** **`0` uafklarede ETI-kandidater (`unresolved_eti_count = 0`, `external_contacts = 0`)**.
- **Følsomhedsgrænser (`10σ` `EIRP`):**
  - Minimum `EIRP` (`W=1`): **`32,3556 GW`** (`HIP71253 / HN Lib`, `6,253 pc`) og **`64,7111 GW`** for `G4` `4`-slots datapakke-burst.
  - Nærmeste aktive `ETZ`-stjerne (`HIP20917`, `11,2291 pc`): **`104,3427 GW`** (`W=1`) / **`208,6854 GW`** (`G4`).
  - Median på tværs af de `30` stjerner: **`186,962 GW`** (`W=1`) / **`373,923 GW`** (`G4`).

---

## 5. Bayesianske `95 %` Prævalensgrænser & Samlet `130`-Stjerners `L+S`-Band Census

| Kohorte | Råt antal ($N_{\mathrm{raw}}$) | Effektivt antal ($n_{\mathrm{eff}}$) | Uafklarede ($k$) | Jeffreys $f_{95}$ (`%`) | Uniform $f_{95}$ (`%`) |
|---|---|---|---|---|---|
| `N25_ALL_30_RAW` | `30` | `30,000` | `0` | `6,15167 %` | `9,21141 %` |
| `N25_ALL_30_EFF` | `30` | `29,175` | `0` | **`6,31856 %`** | **`9,45096 %`** |
| `N25_ETZ_5KYR_EFF` | `9` | `8,752` | `0` | `19,19797 %` | `26,44787 %` |
| `N25_ETZ_NOW_EFF` | `4` | `3,890` | `0` | `37,00067 %` | `45,80731 %` |
| `N25_HIGH_RUWE_PRE_DR4_EFF` | `21` | `20,422` | `0` | `8,87125 %` | `13,05031 %` |
| `N25_DSN_2295_BLOCKS_EFF` | `1.920` | `1.867,200` | `0` | `0,10280 %` | `0,16023 %` |
| `N25_RAS_2695_BLOCKS_EFF` | `1.920` | `1.867,200` | `0` | `0,10280 %` | `0,16023 %` |
| `N25_ALL_3840_BLOCKS_EFF` | `3.840` | `3.734,400` | `0` | **`0,05142 %`** | **`0,08017 %`** |
| `CH_G1_GAJJAR` (`93,25 %`) | `30` | `27,975` | `0` | `6,57812 %` | `9,82250 %` |
| `CH_G2_DECHIRP` (`99,75 %`) | `30` | `29,925` | `0` | `6,16648 %` | `9,23268 %` |
| `CH_G3_COMB` (`98,50 %`) | `30` | `29,550` | `0` | `6,24159 %` | `9,34055 %` |
| `CH_G4_OOK_PACKET` (`97,50 %`) | `30` | `29,250` | `0` | `6,30301 %` | `9,42867 %` |
| **`COMBINED_LS_130STAR_RAW`** (`N22+N25`) | `130` | `130,000` | `0` | `1,46382 %` | `2,26087 %` |
| **`COMBINED_LS_130STAR_EFF`** (`N22+N25`) | `130` | `121,728` | `0` | **`1,56231 %`** | **`2,41140 %`** |
| **`COMBINED_LS_10240_BLOCKS_EFF`** (`N22+N25`) | `10.240` | `9.657,818` | `0` | **`0,01989 %`** | **`0,03101 %`** |

---

## 6. Visuelle Figurer (`6/6` inspiceret og godkendt i `results/VISUAL_REVIEW_N25.json`)

1. `figures/fig_n25_01_sband_benchmark_vs_classical.png` — `2.000`-forsøgs `4`-kanals S-bånds benchmark (`97,25 %`) vs. klassisk `1-bin` (`0,06 %`), `0,00 %` Null FPR.
2. `figures/fig_n25_02_etz_sky_and_sband_eirp.png` — Himmelfordeling for alle `130` `L+S`-bånds-stjerner omkring ekliptikas `ETZ`-bælte samt `EIRP`-følsomhed (`32,36 GW` ved `HIP71253`).
3. `figures/fig_n25_03_dsn_vs_ras_rfi_and_scores.png` — Sammenligning af `>5σ` RFI-fraktion mellem `DSN 2295` og `RAS 2695` (`1.920+1.920` blokke) samt `4`-kanals `ON` vs. `OFF`-fordelinger.
4. `figures/fig_n25_04_flagship_etz_waterfalls.png` — Retsmedicinske `6×16` `ABACAD`-vandfald af `HIP112774`, top sub-tærskel-haler (`HIP112774_DSN_2295_G2_B9`, `HIP13601_DSN_2295_G4_B47`) og indlejret reference.
5. `figures/fig_n25_05_bayesian_f95_and_ls_frontier.png` — Bayesianske `95 %`-øvre grænser samt den samlede `130`-stjerners `L+S` Schelling-dækning (`470,9 MHz`).
6. `figures/fig_n25_06_planted_vs_empirical_vetting.png` — `2D`-beslutningsgrænser for `G2 vs. G4` og `G1 vs. G3` mellem alle `3.840` empiriske S-båndsblokke og de `1.600` indlejrede signalskud.

---

## 7. Verification Ledger

`N25_SBAND_DSN_RAS_ETZ_AUDIT: 12/12 PASSED` (`/usr/bin/python3 -S scripts/audit_n25_sband_dsn_ras_etz.py`, inklusive ikke-rekursiv regression af Spor N24 `N24_01..N24_09, N24_11`).
