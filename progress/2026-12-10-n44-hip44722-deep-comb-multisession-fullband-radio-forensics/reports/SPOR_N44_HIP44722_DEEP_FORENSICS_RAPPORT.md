# Spor N44: Dybdegående Seks-Søjlers Radio-Forensik af `HIP 44722` (`2293,5640373 MHz`) og Komplet `600`-Stjerners All-Sky `L+S+C+X` Lukning (`k = 0`)

**Dato:** 11. december 2026 (`2026-12-11T04:18:07Z`)  
**Kampagne:** `SPOR_N44_HIP44722_DEEP_COMB_MULTISESSION_FULLBAND_RADIO_FORENSICS`  
**Status:** **`PROVEN_RFI`** på **tre uafhængige søjler (`K1`, `K3`, `K4`)** · **`external_contacts_600 = 0`** · **Nul tvungne negativer (`zero_forced_negatives: true`)** · **100 % ren radio**

---

## 1. Resumé og Endelig Afgørelse

Med afslutningen af Spor N43 var samtlige 599 øvrige stjerner i det samlede **600-stjerners All-Sky `L+S+C+X` fine-kanal SETI-census** fuldt afklarede, og kun én enkelt stjerne stod tilbage som ærligt uafklaret (`k = 1`): **`HIP 44722`** (`GJ 334` / `BD-08° 2582`, afstand `14,5086 pc`, `RA = 136,68746°`, `Dec = -8,805819°`) ved S-båndsfrekvensen **`2293,5640373 MHz`** i Green Bank Telescope-sessionen `AGBT16B_999_32` (`29. september 2016`, `MJD 57660,63860`).

> **Vigtig afklaring mellem to separate observationer af `HIP 44722`:**  
> Det kendte RFI-fund fra **7. maj 2016** (`MJD 57515`, Enriquez et al. 2017) lå i **L-båndet (`1,1–1,9 GHz`)**. Vores uafklarede kandidat stammer derimod fra en **uafhængig S-båndsobservation den 29. september 2016 (`MJD 57660`)**, over 1 GHz højere oppe, som bestod standard `ABACAD` ON/OFF-filtre, alle 53 session-naboscanninger og sub-millisekund-kontrollen i Spor N40–N41.

Under en prospektivt låst og SHA-256-forseglet seks-søjlers undersøgelse (`K1–K6`, forseglet **`2026-12-10T20:29:32.392514+00:00`**) med **`21,535 GB`** (`21.534,8 MB`) strømmet direkte i RAM uden diskfiler (`0` `.h5`/`.npy`), og valideret mod **`1.000`** empiriske kalibreringsforsøg på ægte GBT S-båndsstøj (**`0,00 %` falsk udelukkelse**, **`0,00 %` falsk nul-trigger**, **`100,00 %` genfinding**), er **`HIP 44722` (`2293,5640373 MHz`) nu objektivt bevist som menneskeskabt/instrumentel RFI (`PROVEN_RFI`) på hele tre uafhængige søjler (`K1`, `K3`, `K4`)**:

1. **Søjle K1 (De-driftet sidebåndskam — UDLØST):** Ved de-driftning med signalets egen drifthastighed (`-0,01223 Hz/s`) afdækkes en regelmæssig **`~62 Hz` modulationskam** omkring `2293,5640373 MHz`. Præcis disse co-driftende sidebånd genfindes i OFF-scanningen `B1` (`HIP 43726`) ved **`+318,51 Hz`** (`A1 = 8,534σ`, `B1 = 9,067σ`) og **`-243,08 Hz`** (`A1 = 7,727σ`, `B1 = 7,289σ`) samt `-120,14 Hz` (`A1 = 7,682σ`, `B1 = 6,747σ`), med en direkte sidebåndskorrelation i `15–500 Hz` på **`r(A1, B1) = +0,5503`** (`r(ON, OFF) = +0,4540`).
2. **Søjle K3 (48 tværsessionsscanninger på tværs af 46 GBT-sessioner `>1°` væk — UDLØST):** Alle **`48/48`** scanninger lykkedes. På selve opdagelsesfrekvensen **`2293,5640373 MHz` (`±1,5 kHz`)** genfindes emitteren i **3 uafhængige GBT-sessioner langt fra `HIP 44722`**: `AGBT17A_999_15` (`HIP 89962`, `137,44°` væk, **`16,808σ`**), `AGBT16B_999_111` (`HIP 69357`, `74,83°` væk, **`11,717σ`**) og `AGBT16B_999_18` (`GJ 876`, `144,83°` væk, **`8,667σ`**). I præcis de samme tre sessioner ses også `2293,5514 MHz` (op til **`22,016σ`**), og satellitbæreren ved `2288,4382 MHz` rammer hele `6` sessioner op til **`50,734σ`**.
3. **Søjle K4 (Fuld `2200–2300 MHz` ITU S-bånd, `35` chunks = `102,528 MHz` — UDLØST):** Blandt `677` RFI-toppe `>= 7,5σ` findes **`36` strenge drift-tvillinger** (`-0,0102` til `-0,0122 Hz/s`), bl.a. ved **`2200,926 MHz` (`471,68σ`)**, **`2252,520 MHz` (`379,80σ`)**, **`2212,500 MHz` (`205,11σ`)**, **`2213,421 MHz` (`18,88σ`)** og `2288,438 MHz` (`14,988σ` i `C1` med ON+OFF-komponenter på `5,89–9,49σ` og `-0,01017 Hz/s` drift).
4. **Søjle K5 (Fysik, NASA DSN-kanaler & 2016 JPL Horizons):** Den observerede 48-punkts drift (`-0,00585 Hz/s`) er **`31,1×` langsommere** end GBT's jordrotationsdrift (`-0,18197 Hz/s`), en isotrop sender ved `14,51 pc` ville kræve **`108,3 GW` (`110,35 dBW`)**, og blandt `10/21` løste aktive 2016-rumfartøjer stod **NASA's S-båndssatellit `SDO` (Solar Dynamics Observatory)** kun **`1,06°`** fra `HIP 44722` (`RA = 136,035°`, `Dec = -9,645°`) under `MJD 57660,646528`.

Dermed er **alle `600` All-Sky `L+S+C+X`-stjerner (`3.720` scanninger, `72.896` finkanalblokke, `3.343,38 MHz`) endeligt lukket med `k = 0` (`external_contacts_600 = 0`)**:
* **`COMBINED_ALLSKY_LSCX_600STAR_EFF` (`n_eff = 574,87`, `k = 0`):** **Jeffreys $f_{95} = 0,33341\,\%$** · **Uniform $f_{95} = 0,51886\,\%$**
* **`COMBINED_ALLSKY_LSCX_600STAR_RAW` (`n_eff = 600,00`, `k = 0`):** **Jeffreys $f_{95} = 0,31948\,\%$** · **Uniform $f_{95} = 0,49722\,\%$**

---

## 2. Prospektiv Metodeforsegling, Kronologi og Driftshændelse

| Trin | Tidsstempel (UTC) / Hash | Status |
| :--- | :--- | :--- |
| Manifest bygget (`Stage 0`) | `n44_hip44722_deep_manifest.json` (`SHA-256: 61e5b6d50f40a30c...`) | `OK` (`101,61 s`, `48` cross-scans / `46` sessioner) |
| Dry-run kalibrering (`80` forsøg) | `false_excl = 0,0 % (0/40)`, `null_fpr = 0,0 % (0/40)`, `recall = 100,0 %` | `PASSED` (alle `dry_*` slettet før forsegling) |
| Prospektiv metodeforsegling (`locked == sealed`) | `2026-12-10T20:29:32.392514+00:00` | `LOCKED` (`3/3` script-SHA-256 uændrede siden) |
| Produktion `K1–K6` afsluttet | `2026-12-11T04:18:07.376777+00:00` (`1.775,13 s`, `21,535 GB` RAM) | `PROVEN_RFI` (`K1`, `K3`, `K4`) |
| Stage 3 `600`-stjerners syntese | `2026-12-11T04:18:07.578374+00:00` | `k_600 = 0`, `f95_EFF = 0,33341 %` |

**Bemærkning om TLS-fornyelse hos UC Berkeley:** Under en afbrudt tidligere kørsel den 10. dec. kl. `20:13:48 UTC` udløb `bldata.berkeley.edu`'s Let's Encrypt-certifikat kortvarigt, hvorefter serveren fra kl. `20:39` til ud på natten svarede `HTTP 404` under genindlæsning. Den endelige produktionskørsel blev gennemført den 11. december `03:48–04:18 UTC`, efter at UC Berkeley havde genindlæst serveren med et gyldigt nyt Let's Encrypt-certifikat (`notAfter = Mar 10 19:38:49 2027 GMT`) og fuld `HTTP/2 200 OK`-adgang. Vores forseglede SHA-256-certifikatpinning (`0F4C89...04A42199`) tjente udelukkende som bruger-godkendt backup og blev ikke brugt i endelig standard-TLS-drift, uden ændringer i videnskabelige parametre.

---

## 3. Gennemgang af Alle Seks Søjler (`K1–K6`)

### 3.1 Søjle K1: De-driftet Sidebåndskam (`±500 Hz` & `±1500 Hz`) — **UDLØST**
I N41 blev der kun målt fast 2D-krydskorrelation inden for `±4` kanaler og ét enkelt `+13 Hz`-skift. I N44 de-driftede vi `A1, B1, A2, C1, A3, D1` eksakt langs `-0,01223 Hz/s` over `[-1500, +1500] Hz`:
* `A1` udviser en tydelig `~62 Hz` sidebåndskam omkring bærebølgen (`-494,5`, `-433,1`, `-243,1`, `-181,6`, `-120,1`, `+67,1`, `+131,3`, `+254,3`, `+318,5`, `+380,0 Hz`).
* Efter de-driftning dukker de præcise co-driftende kam-tænder op i OFF-scanningen `B1` (`HIP 43726`):
  * **`+318,51 Hz`:** `A1 = 8,534σ`, **`B1 = 9,067σ`** (overstiger låst OFF-grænse `7,0σ` -> `co_drifting_rfi_hit = True`)
  * **`-243,08 Hz`:** `A1 = 7,727σ`, **`B1 = 7,289σ`** (`co_drifting_rfi_hit = True`)
  * **`-120,14 Hz`:** `A1 = 7,682σ`, `B1 = 6,747σ`
* Sidebåndskorrelation i `15–500 Hz`: **`r(A1, B1) = +0,5503`**, **`r(ON, OFF) = +0,4540`** (over låst grænse `0,40` med `ON_max = 9,193σ >= 5,5` og `OFF_max = 9,067σ >= 6,5`).

### 3.2 Søjle K2: `±60 kHz` Naboklynge & `12` Nærmeste `AGBT16B_999_32`-Naboer — **IKKE UDLØST**
* I `±60 kHz` findes `40` klyngetoppe `>= 6,5σ` (heriblandt `B1/C1` ved `2293,5514 MHz`), men ingen kombinerer `OFF >= 8,0σ`, drift inden for `±0,010 Hz/s` af `-0,01223 Hz/s` og `r_ON >= 0,70`.
* Alle `12/12` nærmeste `AGBT16B_999_32`-naboscanninger lykkedes (`maks top4 = 5,783σ` ved `2293,564 MHz`, `6,032σ` ved `2293,5514 MHz`, `8,144σ` ved `2288,438 MHz`), under `K2`-peer-grænserne.

### 3.3 Søjle K3: Multi-Epoke Tværsessions-GBT S-Båndssweep (`48` Scan / `46` Sessioner) — **UDLØST**
Alle **`48/48`** uafhængige GBT S-båndsscanninger på tværs af **`46` særskilte `AGBT*`-sessioner** (`2016–2017`, alle **`> 1,0°`** væk og uden for `AGBT16B_999_32`) blev streamet fejlfrit:
* **`2293,5640373 MHz` (`±1,5 kHz`):** **`3` uafhængige sessioner** overstiger `K3`-grænsen (`top4 >= 7,5σ` eller `spec >= 6,5σ`):
  * **`AGBT17A_999_15`** (`HIP 89962`, `MJD 57811,667`, vinkelafstand `137,44°`): **`top4 = 16,808σ`**, `spec = 16,591σ` (`Δf = -0,685 kHz`)
  * **`AGBT16B_999_111`** (`HIP 69357`, `MJD 57757,577`, `74,83°`): **`top4 = 11,717σ`**, `spec = 9,536σ` (`Δf = +1,394 kHz`)
  * **`AGBT16B_999_18`** (`GJ 876`, `MJD 57628,299`, `144,83°`): **`top4 = 8,667σ`**, `spec = 7,524σ` (`Δf = +1,282 kHz`)
* **`2293,5514 MHz`:** Genfindes i **nøjagtig de samme 3 sessioner** (`22,016σ`, `9,995σ`, `7,933σ`).
* **`2288,4382 MHz`:** Genfindes i **`6` uafhængige sessioner** op til **`50,734σ`** (`AGBT17A_999_14 HIP 37766`, `23,90°`).

### 3.4 Søjle K4: Fuld `2200–2300 MHz` ITU S-Bånd (`35` Chunks / `102,528 MHz`) — **UDLØST**
* Over hele `2199,322–2301,850 MHz` detekteres **`677` RFI-emittere `>= 7,5σ`**, hvoraf **`36` strenge drift-tvillinger** har valid drifthastighed `-0,0102` til `-0,0122 Hz/s`, bl.a.:
  * `2200,9257 MHz`: `off_top4 = 471,681σ`, `est_drift_off = -0,01022 Hz/s`
  * `2252,5202 MHz`: `off_top4 = 379,800σ`, `est_drift_off = -0,01022 Hz/s`
  * `2212,4997 MHz`: `off_top4 = 205,109σ`, `est_drift_off = -0,01022 Hz/s`
  * `2213,4212 MHz`: `off_top4 = 18,882σ`, `est_drift_off = -0,01022 Hz/s`
  * `2288,4382 MHz`: `C1 = 14,988σ`, `B1 = 9,384σ`, `D1 = 9,492σ`, `A2 = 8,178σ`, `A3 = 8,900σ`, `est_drift_off = -0,01017 Hz/s`.
* Harmonisk stige (`±k × 5,12581 MHz`) viser derudover kraftige RFI-emittere ved `k+4` (`2314,067 MHz`, `14,345σ A3` / `11,473σ B1`) og `k+5` (`2319,193 MHz`, `106,766σ B1` / `76,546σ A3`).

### 3.5 Søjle K5: Fysisk Kinematik, NASA DSN & 2016 JPL Horizons (Støttende Fysik)
* Green Banks sideriske jordrotationsdrift i retning af `HIP 44722` ved `MJD 57660,646528` (`LST = 161,73°`, `HA = +25,05°`) er **`-0,18197 Hz/s`** (`-0,15256 Hz/s` inkl. Jordens banebidrag), dvs. **`31,1×`** hurtigere end det målte `-0,00585 Hz/s`.
* En isotrop transmitter ved `14,5086 pc` svarer til **`108,28 GW` (`110,35 dBW`)**.
* Nærmeste NASA DSN Deep-Space S-båndskanal (Ch 1–37) er **Ch 14 (`2293,6486 MHz`, `-84,61 kHz`)**.
* Af `21` forespurgte aktive 2016-rumfartøjer returnerede `10` observatør-efemerider via JPL Horizons: nærmest var **NASA's S-båndssatellit `SDO` (Solar Dynamics Observatory)** kun **`1,06°`** fra `HIP 44722` (`RA = 136,035°`, `Dec = -9,645°`), i fuld overensstemmelse med S-båndets rumoperations-/telemetristøj i GBT's sidelober.

### 3.6 Søjle K6: `1.000`-Forsøgs Empirisk Injektionskalibrering — **BESTÅET (`100 %`)**
Udført på ægte stille `HIP 44722` S-båndsfliser ved `2261,2092 MHz` (`baseline max top4 = 4,942σ`):
* **`250` `ON_ONLY_SKY_G4_SINGLE`:** **`0 / 250` (`0,00 %`)** falsk udelukkelse
* **`250` `ON_ONLY_SKY_G4_MODULATED_COMB`** (carrier + symmetriske `±45–180 Hz` sidebånd kun i ON `A1–A3`): **`0 / 250` (`0,00 %`)** falsk udelukkelse
* **`500` `NULL_QUIET_NOISE`:** **`0 / 500` (`0,00 %`)** falske triggere
* **Samlet signalgenfinding (`>= 6,5σ`):** **`500 / 500` (`100,00 %`)**

---

## 4. Opdaterede Bayesianske `600`-Stjerners `L+S+C+X` Prævalensgrænser (`k = 0`)

| Kohorte | `n_raw` | `n_eff` | `k_uafklaret` | Jeffreys $f_{95}$ (`%`) | Uniform $f_{95}$ (`%`) |
| :--- | ---: | ---: | ---: | ---: | ---: |
| **`COMBINED_ALLSKY_LSCX_600STAR_EFF`** | `600` | `574,870` | **`0`** | **`0,33341 %`** | **`0,51886 %`** |
| **`COMBINED_ALLSKY_LSCX_600STAR_RAW`** | `600` | `600,000` | **`0`** | **`0,31948 %`** | **`0,49722 %`** |
| `COMBINED_NORTH_GBT_500STAR_EFF` | `500` | `478,082` | **`0`** | `0,40074 %` | `0,62336 %` |
| `COMBINED_SOUTH_PARKES_100STAR_EFF` | `100` | `96,787` | `0` | `1,95990 %` | `3,01708 %` |
| `COMBINED_ALLSKY_SBAND_EFF` | `348` | `336,714` | **`0`** | `0,56839 %` | `0,88314 %` |
| `COMBINED_ALLSKY_LBAND_EFF` | `225` | `211,994` | `0` | `0,90088 %` | `1,39664 %` |
| `COMBINED_ALLSKY_CBAND_EFF` | `22` | `21,312` | `0` | `8,52146 %` | `12,56421 %` |
| `COMBINED_ALLSKY_XBAND_EFF` | `25` | `24,250` | `0` | `7,53942 %` | `11,18751 %` |
| `COMBINED_ALLSKY_EXO_FINE_EFF` | `164` | `158,751` | `0` | `1,20073 %` | `1,85778 %` |
| **`COMBINED_ALLSKY_72896BLOCKS_EFF`** | `72.896` | `70.081,098` | **`0`** | **`0,00274 %`** | **`0,00427 %`** |

---

## 5. Visuelt Inspicerede Figurer og Sporbare Artefakter

Alle seks 300-DPI-figurer er visuelt gennemgået enkeltvis (`VISUAL_REVIEW_N44.json`, `6/6 PASSED`):
* `figures/fig_n44_01_k1_dedrifted_sideband_comb.png`
* `figures/fig_n44_02_k2_nearby_cluster_and_peers.png`
* `figures/fig_n44_03_k3_cross_session_48scans_sweep.png`
* `figures/fig_n44_04_k4_full_100mhz_sband_landscape.png`
* `figures/fig_n44_05_k4_2288_twin_and_k5_kinematics.png`
* `figures/fig_n44_06_k6_calibration_and_600star_bounds.png`
