# Spor N52 — Seks-Søjlers (`R1–R6`) Dybradio-Forensik af Spor N51's To Uafklarede Sub-ms Kandidater (`HIP 106400` & `HIP 84862`) $\rightarrow$ Komplet `610`-Stjerners Sub-ms (`< 0,33 %`) & Sub-`1,00 %` C/X-Lukning (`k = 0`)

**Kampagne-ID:** `SPOR_N52_2CAND_SUBMS_DEEP_RADIO_FORENSICS`  
**Dato (UTC):** 2026-12-13 (`14:29:05Z`)  
**Domæne & Datadisciplin:** 100 % Radio-Only (`GBT_X` 11,6–12,0 GHz & `GBT_C` 7,9–8,3 GHz) · 100 % RAM-Only HTTP/HTTPS Range Streaming (`0` HDF5 diskfiler) · Prospektivt forseglet under `zero_forced_negatives: true`  

---

## 1. Hovedkonklusion

I **Spor N51** blev `110` hidtil uberørte GBT C/X-stjerner (`660` ABACAD-scanninger, `22,15` mia. nye rå pixels) gennemlyst ved `349,525 µs` tidsopløsning, hvilket bragte den kumulative sub-ms-stikprøve op på `610` stjerner (`126.835.752.960` rå pixels). Otte af ti Stage 2-triggere blev objektivt afvist som menneskeskabt radiointerferens (`PROVEN_RFI`), mens præcis **to kandidater uden kendte exoplaneter** (`k_exo = 0`) bestod Spor N51's indledende kontroller og blev bevaret som `UNRESOLVED_ETI_CANDIDATE`:

1. **`HIP 106400`** (`GBT_X`, `AGBT23A_999_46_101`, `d = 23,2866 pc`, Gaia DR4 `RUWE = 0,986`, `11.626,83–12.001,46 MHz`): `A1` (`t0 = 0 s`) udløste **`P2 = 12,067σ`** ved `DM = -24.073,47 pc cm⁻³` (`p2_at_dmcand_z = 11,136σ`), ledsaget af `P3 = 33,596σ` @ `11.664,73 MHz` og `DM=0 = 21,455σ`.
2. **`HIP 84862`** (`GBT_C`, `AGBT23A_999_41_29`, `d = 14,5739 pc`, Gaia DR4 `RUWE = 0,887`, `7.876,83–8.251,46 MHz`): `A1` (`P2 = 7,743σ`) & `A2` (`P2 = 7,816σ`, `p2_at_dmcand_z = 8,702σ` @ `DM = -956,48 pc cm⁻³`).

**Spor N52** udsatte begge bevarede kandidater for en fuldstændig prospektivt forseglet seks-søjlers radioforensik (`R1–R6`, uden brug af optiske arkiver og uden efterfølgende tærskeljustering), med **`12,0023 GiB`** direkte RAM-streamede data over `60` tidsvinduer (`0–240 s`), `40` uafhængige referencestjerner (`20` samme-session + `20` cross-sky `>= 10°`), `12` finfrekvens `.0002.h5`-scanninger (`2,86 kHz`, `299,6 s`) og `1.000` real-sky kalibreringsforsøg:

- **Begge `2/2` kandidater objektivt identificeret som `PROVEN_RFI` (hver på `2` uafhængige søjler: `R4_0002_CARRIER` og `R5_ITU_CORROBORATED`):**
  - **`HIP 106400`**: `.0002.h5` fuld-scannings spektralanalyse (`R4`) påviste stærke bærebølger i `2/3` OFF-scanninger (`C1 OFF = 25,175σ` @ `11.951,8204 MHz`, `B1 OFF = 8,842σ` @ `11.656,6687 MHz`) mod `ON maks = 7,105σ`, samt (`R5`) et præcist **`9,675σ`** OFF-ekko i den nøjagtig samme `366,2 kHz` råkanal i ITU Ku-bånds satellitallokationen (`11,7–12,2 GHz`).
  - **`HIP 84862`**: `.0002.h5` (`R4`) afslørede signaler `>= 7,0σ` i samtlige `3/3` OFF-scanninger (`B1 OFF = 13,530σ` @ `8.250,9413 MHz`, der direkte spejler `A1 ON = 13,828σ` @ `8.250,8898 MHz` nær node-kanten, plus `C1 = 7,459σ` og `D1 = 7,589σ`), samt (`R5`) **`9,440σ`** OFF-ekko i den samme `366,2 kHz` råkanal i ITU C/X-båndet (`7,75–8,4 GHz`) — yderligere støttet af under-tærskel peer-ekkoer i `R3` (`HIP 85157` samme-session `10,178σ`; cross-sky `TIC 198153540` `8,800σ` og `HIP 90979` `8,131σ`).
- **`R6` 1.000-Forsøgs Real-Sky Kalibrering (`GBT_X` `TIC 301235044 B1` & `GBT_C` `HIP 70497 B1` med `0,00 %` RFI):** **`93,00 %`** ETI-genfinding (`500` forsøg), **`0,00 %` (`0/500`) falsk udelukkelse af ægte ON-only ETI**, **`94,00 %`** RFI-genkendelse (`250` forsøg) og **`0,00 %` (`0/250`) Null FPR**.
- **Historisk Lukning af Den Samlede `610`-Stjerners (`126,84` Mia. Pixels) Sub-ms Census (`k = 0`):**
  - **All-Sky Sub-ms (`610` stjerner, `n_eff = 593,385`, `3.780` scanninger, `k = 0`):** Jeffreys $f_{95} = \mathbf{0,32303\,\%}$ (`Uniform 0,50274 %`; `rå 0,31425 %` — **UNDER `0,33 %`!**)
  - **All-Sky Sub-ms Exoplanetværter (`296` værter, `n_eff = 287,950`, `k = 0`):** Jeffreys $f_{95} = \mathbf{0,66424\,\%}$ (`Uniform 1,03141 %`)
  - **Kombineret Sub-ms GBT C/X (`199` stjerner, `n_eff = 193,583`, `k = 0`):** Jeffreys $f_{95} = \mathbf{0,98602\,\%}$ (`Uniform 1,52777 %` — **første sub-`1,00 %` sub-ms C/X-grænse!**)

---

## 2. Prospektiv Forsegling & Streaming-Optimeret (`LRU-8192`) Arkitektur

Før produktionskørslen blev hele metoden og koden forseglet med SHA-256 i `METHOD_LOCK.json` og `IMPLEMENTATION_LOCK.json` (`zero_forced_negatives: true`, `radio_only: true`, `ram_only_streaming: true`).

For at eliminere den voldsomme HDF5 B-tree-læseforstærkning på chunkede `.0001.h5`-filer (`(1024, 1, 8)` chunks), som tidligere kostede næsten 4 timer i Spor N51, implementerede Spor N52 en **enkelt-åbning multi-vindues streamer** (`_stream_url_multiwindows` med `KeepAliveRangeFile(block_sz=32768, max_cache=8192)`): hvert `.0001.h5`-filobjekt åbnes **én gang** pr. scanning, lokaliserer byte-spændet mellem de to hjørne-chunks for hvert af de 5 vinduer (`t0 = 0, 60, 120, 180, 240 s`) og prefetcher det samlede span i 6 parallelle tråde, mens HDF5 chunk B-træet forbliver varmt i RAM. Dette nedbragte B-tree-trafikken markant (~`574–581 MB` i alt pr. 5-vindues scanning mod ~`4,7 GB` tidligere) og gennemførte hele 2-kandidatproduktionen på `4.741,91 s` (`1 t 19 m`) med `0` fejl og `0` diskfiler.

---

## 3. Seks-Søjlers Forensisk Resultattabel (`R1–R6`)

| Kandidat (`Bånd`) | Trigger i N51 (`f_cand` / `DM_cand`) | R1 (`5×6` Vinduer ON / OFF) | R2 (`DM=0` / Bowtie / RFI) | R3 (`10` Sess + `10` Sky Peers) | R4 (`.0002.h5` `2,86 kHz` `299,6 s`) | R5 (`366,2 kHz` Råkanal & ITU) | Udløste Søjler & Endelig Dom |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **`HIP 106400`** (`GBT_X`) | `P2 = 12,067σ` (`11.664,73 MHz`, `-24.073,47 pc cm⁻³`) | `Ej udløst` (`ON=12,067σ`, `OFF=7,569σ` `C1 240s`, `1/3 >=7σ`) | `Ej udløst` (`ON DM0=21,455σ`, `OFF=10,470σ`, `0,0%` RFI) | `Ej udløst` (`0/10` sess `<=5,55σ`, `0/10` sky `<=7,16σ`) | **UDLØST** (`ON=7,105σ`, **`OFF C1=25,175σ`**, `B1=8,842σ`, `2/3>=7σ`) | **UDLØST** (`Ku-bånd FSS/BSS`, **`raw_off=9,675σ`**, `edge=17ch`) | **`R4_0002_CARRIER; R5_ITU_CORROBORATED` $\rightarrow$ `PROVEN_RFI`** |
| **`HIP 84862`** (`GBT_C`) | `P2 = 7,816σ` (`8,702σ` @ eksakt `DM = -956,48`, `7.908,87 MHz`) | `Ej udløst` (`ON=7,816σ`, `OFF=5,696σ`, `0/3 >=7σ`) | `Ej udløst` (`ON DM0=7,916σ`, `OFF=8,019σ`, `8,961%` RFI) | `Ej udløst` (`1/10` sess `10,178σ`, `2/10` sky `8,800σ` / `8,131σ`) | **UDLØST** (`ON=13,828σ`, **`OFF B1=13,530σ`**, `C1=7,459σ`, `D1=7,589σ`) | **UDLØST** (`C/X Fixed/MetSat`, **`raw_off=9,440σ`**, `edge=13ch`) | **`R4_0002_CARRIER; R5_ITU_CORROBORATED` $\rightarrow$ `PROVEN_RFI`** |

### Detaljeret forensisk evidens pr. søjle
- **R1 (Tidsmæssig ON-persistens vs. OFF):** Hverken `HIP 106400` (`A1 0s = 12,067σ`, alle `A1(60–240s)` og `A2/A3` `<= 5,65σ`) eller `HIP 84862` (`A1 0s = 7,743σ`, `A2 0s = 7,816σ`, `A3` `<= 5,22σ`) viste gentagen sub-ms aktivitet senere i de 300-sekunders scanninger, mens `HIP 106400`'s `C1 OFF (240s)` nåede `7,569σ` (`1/3` OFF-scanninger — ærligt under R1-kravet på `>= 2` OFF-scanninger).
- **R2 (`DM=0` & Bowtie):** Begge kandidater havde flade/symmetriske DM-kurver (`bowtie sym = 0,996` og `0,980`), men lå under R2's strenge `DM=0 >= 25,0σ`-tærskel (`21,455σ` hhv. `7,916σ`).
- **R3 (Samme-session & Cross-sky `>= 10°`):** `HIP 106400` viste ingen `>= 8σ` peer-signaler (højeste cross-sky `TIC 219875976` `7,157σ` ved `P2`, trods stærk `P3 = 455,182σ` uden for `f_cand`). `HIP 84862` udviste derimod tydelige, ikke-lokaliserede C-bånds peer-ekkoer (`HIP 85157` i samme `AGBT23A_999_41`-session: `P2 = 10,178σ`, `dm0 = 23,396σ`; plus to fjerne himmel-peers `TIC 198153540` @ `39,66°` = `8,800σ` og `HIP 90979` @ `47,41°` = `8,131σ`), hvilket bekræfter regional C-bånds interferens selvom R3 formelt forblev `False` (`1/10 < 2`, `2/10 < 3`).
- **R4 (Høj opløsning `.0002.h5` ved `2,86 kHz` over `299,6 s`):** Leverede entydigt bevis for menneskeskabt interferens for begge stjerner: `HIP 106400` viste `25,175σ` smalbånds-bærebølge i `C1 OFF` (`11.951,8204 MHz`) plus `8,842σ` i `B1 OFF` (`11.656,6687 MHz`), `3,5×` stærkere end nogen ON-scanning; `HIP 84862` viste stærk node-kant-bærebølge (`bin 201` / `183`) i både `A1 ON = 13,828σ` (`8.250,8898 MHz`) og `B1 OFF = 13,530σ` (`8.250,9413 MHz`) samt yderligere OFF-toppe i `C1` (`7,459σ`) og `D1` (`7,589σ`) — altså `3/3` OFF-scanninger over tærsklen.
- **R5 (Rå `366,2 kHz` kanalkontrol & ITU-allokering):** I begge stjerner faldt kandidaterne inden for primære ITU-R Region 2 satellit-/radar-allokeringer (`11,7–12,2 GHz` FSS/BSS hhv. `7,75–8,4 GHz` Fixed/MetSat) tæt ved `512`-kanals nodegrænser (`edge = 17` hhv. `13` kanaler), og **OFF-scanninger i den eksakt samme `366,2 kHz` råkanal nåede `9,675σ` (`HIP 106400`) og `9,440σ` (`HIP 84862`)** (begge klart over `7,0σ`-grænsen).

---

## 4. Opdateret `610`-Stjerners Sub-ms & `800`-Stjerners Fin-Kanal Census (`N52_STAGE3_SUMMARY.json`)

| Kohorte | `N_raw` | `N_eff` | `k` (Uafklarede) | Jeffreys 95 % $f_{95}$ | Uniform 95 % $f_{95}$ | Bemærkning |
| :--- | ---: | ---: | ---: | ---: | ---: | :--- |
| **`N51 + N52` Alle Nye GBT C/X (`EFF`)** | `110` | `106,907` | `0` | `1,77646 %` | `2,73803 %` | Rå: `1,72706 %` / `2,66276 %` |
| `N51 + N52` Exoplanetværter (`EFF`) | `55` | `53,453` | `0` | `3,51329 %` | `5,35291 %` | Ingen udløste exoplanetværter |
| `N51 + N52` GBT C-Bånd / X-Bånd (`EFF`) | `56` / `54` | `54,425` / `52,482` | `0` / `0` | `3,45192 %` / `3,57681 %` | `5,26155 %` / `5,44740 %` | Begge C/X-kandidater bevist RFI |
| **Samlet All-Sky Sub-ms `610` (`EFF`)** | **`610`** | **`593,385`** | **`0`** | **`0,32303 %`** | **`0,50274 %`** | **UNDER `0,33 %` (`3.780` scans, `126,84 mia.` px)** |
| Samlet All-Sky Sub-ms `610` (`RÅ`) | `610` | `610,000` | `0` | `0,31425 %` | `0,48910 %` | `0` uafklarede af `610` stjerner |
| Samlet Nord GBT Sub-ms (`EFF`) | `502` | `488,196` | `0` | `0,39246 %` | `0,61051 %` | N37 + N45 + N47 + N48 + N51/N52 |
| Samlet Syd Parkes Sub-ms (`EFF`) | `108` | `105,190` | `0` | `1,80513 %` | `2,78168 %` | N45 + N48 (Parkes arkiv udtømt) |
| **Samlet All-Sky Sub-ms Exoplanetværter (`EFF`)** | **`296`** | **`287,950`** | **`0`** | **`0,66424 %`** | **`1,03141 %`** | **`< 0,70 %` sub-ms exoplanet-grænse** |
| **Samlet Sub-ms GBT C/X-Bånd (`EFF`)** | **`199`** | **`193,583`** | **`0`** | **`0,98602 %`** | **`1,52777 %`** | **Første sub-`1,00 %` sub-ms C/X-grænse!** |
| Samlet Ren RFI `<= 80 %` Sub-ms (`EFF`) | `575` | `559,294` | `0` | `0,34268 %` | `0,53324 %` | Sub-sample uden højstøjs-kadencer |
| *Reference (Spor N50):* All-Sky Fin-Kanal (`EFF`) | `800` | `769,433` | `0` | `0,24924 %` | `0,38808 %` | `2,794 Hz` (`98.496` blokke, `4.515,06 MHz`) |
| *Reference (Spor N50):* Fin-Kanal Exo (`EFF`) | `254` | `246,295` | `0` | `0,77603 %` | `1,20409 %` | Dual-regime `< 0,80 %` |
| *Reference (Spor N50):* Fin-Kanal C/X (`EFF`) | `232` | `225,480` | `0` | `0,84728 %` | `1,31402 %` | Dual-regime `< 0,85 %` |

---

## 5. Visuel Inspektion & Uafhængig Reproducerbarhed

Alle seks 300-DPI figurer i `figures/` blev inspiceret individuelt (herunder korrektion af en oprindelig y-etiket-ombytning på `fig01`, signatur-placering på `fig06` og segmenteret chunk-plotning på `fig05`), godkendt `6/6` i `results/VISUAL_REVIEW_N52.json` og auditeret rent under `/usr/bin/python3 -B -S scripts/audit_n52_release.py` (`12/12 PASSED`, inkl. ikke-rekursiv regression af `N51`, `N50`, `N49`, `N48`, `N47`, `N46`, `N45` og `N37`).
