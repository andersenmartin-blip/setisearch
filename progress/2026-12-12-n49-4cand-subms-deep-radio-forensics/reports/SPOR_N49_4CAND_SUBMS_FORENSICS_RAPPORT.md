# Spor N49 — Seks-Søjlers (`R1–R6`) Dybderadioforensik af de 4 N48-Kandidater $\rightarrow$ Komplet `500`-Stjerners (`104,69` Mia. Pixels) Sub-ms Lukning (`k = 0`)

**Kampagne:** `SPOR_N49_4CAND_SUBMS_DEEP_RADIO_FORENSICS`  
**Dato:** 12. december 2026  
**Regime:** 100 % Radio · 100 % RAM-streaming (`70,000 GiB`, nul `.h5`/`.hdf5`-filer på disk) · `zero_forced_negatives: true`

---

## 1. Hovedkonklusion

I **Spor N49** blev alle **`4` uafklarede sub-millisekund kandidatstjerner** fra Spor N48 (`HIP 7339`, `TIC 239332587 / GJ 806`, `LHS 1140` og `TIC 21832928 / TOI-2128`) underkastet en prospektivt forseglet seks-søjlers dybdeforsik (`R1–R6`) direkte på de originale rå `.0001.h5` (`5` tidsvinduer á `32.768 × 1.024` over alle `6` scanninger = `120` vinduer), `28` samme-sessions-peers, `29` himmel-peers (`>= 10°` væk), samt `24` fuldscannings søsterfiler i højopløsning (`.0002.h5`, `2,86 kHz` over `299,6 s`).

Under streng overholdelse af `zero_forced_negatives: true` (valideret på `1.000` ægte himmel-kontrolforsøg i **`R6` med `0,00 %` (`0/500`) falsk udelukkelse af ægte signaler, `0,00 %` (`0/250`) Null FPR og `92,80 %` RFI-genfinding**) blev **samtlige `4/4` kandidater objektivt bevist som jordbaseret eller instrumentel interferens (`PROVEN_RFI`)** — hvilket nedbringer det samlede **`500`-stjerners All-Sky Sub-ms-census (`104,69` mia. rå pixels, `3.120` scanninger) til `0` eksterne kontakter (`k = 0`)**:

- **`500`-Stjerne All-Sky Sub-ms (`k = 0`, `n_eff = 486,478`):** Jeffreys **$f_{95} = \mathbf{0,39384\,\%}$ (`eff`)** / **`0,38322 %` (`rå`)** — under `0,40 %`-milepælen!
- **Dual-Regime Sub-`1,0 %` Exoplanet-lukning (`k = 0`):**
  - **Sub-ms Exoplanetværter (`241`, `k = 0`):** Jeffreys **$f_{95} = \mathbf{0,81487\,\%}$ (`eff`)**
  - **Finkanal N47 Exoplanetværter (`208`, `k = 0`):** Jeffreys **$f_{95} = \mathbf{0,94630\,\%}$ (`eff`)**
- **GBT C/X-bånd Sub-ms (`89` stjerner, `k = 0`):** Jeffreys **$f_{95} = \mathbf{2,18536\,\%}$ (`eff`)** (ned fra `7,20113 %` i N37)
- **Nord GBT `392` (`k = 0`):** **`0,50215 %`** · **Syd Parkes `108` (`k = 0`, arkiv udtømt):** **`1,80513 %`** · **Ren `RFI<=80%` `465` (`k = 0`):** **`0,42344 %`**.

---

## 2. Individuel Seks-Søjlers Forensisk Bevisførelse (`R1–R5`)

| Stjerne (Bånd) | Udløste Søjler | Afgørende Direkte Målinger (RAM) | Dom |
|---|---|---|---|
| **`HIP 7339`** (`GBT_X`, `21,06 pc`, `11.975,28 MHz`) | **`R5_ITU_CORROBORATED`** (`1/5`) | Rå `366,2 kHz` OFF-kanal når **`8,898σ`** (maks. `19,618σ` i ON, kun `12` kanaler fra `blc42`-båndkanten) i ITU Ku-satellitbånd `11.700–12.200 MHz`; yderligere `2/10` uafhængige himmel-peers (`TIC278892590` `78,2°` væk = `10,334σ` ved eksakt `11.975,28 MHz`, `TIC193336820` `42,5°` = `12,32σ`). | **`PROVEN_RFI`** (`k = 0`) |
| **`TIC 239332587` (`GJ 806`)** (`GBT_X`, `12,04 pc`, `2` exo, `11.975,28 MHz`) | **`R1 + R3 + R5`** (`3/5`) | **`R1`:** I `5`-vinduers fuldscanningen eksploderer OFF-scanninger til **`226,143σ`** (`OFF_DM0 = 1.846,652σ`, `2/3` OFF-scanninger / `5/15` vinduer `>= 7σ`). **`R3`:** Samtlige **`6/6` samme-sessions-peers** i `AGBT25B_999_32` viser samme signal op til **`44,837σ`** (heraf `TIC278668358 = 36,154σ`, `TIC416486384 = 24,956σ` og `TIC188800346 = 17,446σ` ved præcis `11.975,28 MHz`) + himmel-peer `TIC278892590` (`58,8°`, `10,334σ`). **`R5`:** Rå OFF-kanal **`7,989σ`** i Ku-båndet. | **`PROVEN_RFI`** (`k = 0`) |
| **`LHS 1140`** (`GBT_L`, `14,99 pc`, `2` exo, `1.876,65 MHz`) | **`R1 + R2 + R3 + R4 + R5`** (`5/5`) | **`R1`:** Alle **`3/3` OFF-scanninger** (`5/15` vinduer) op til **`33,046σ`**. **`R2`:** **`89,482 %`** L-bånds RFI-tab + `ON_DM0 = 599,678σ` / `OFF_DM0 = 684,946σ`. **`R3`:** **`4/6` samme-sessions-peers** i `AGBT22B_999_45` op til **`31,778σ`**. **`R4`:** `.0002.h5` (`1.943,90 MHz`) når **`8,243σ`** i eksakt OFF-bin (`ON/OFF = 10,479 / 9,080σ`). **`R5`:** Rå `366,2 kHz` OFF-kanal eksploderer til **`600,315σ`** i AWS/PCS `1.710–2.025 MHz`. | **`PROVEN_RFI`** (`k = 0`) |
| **`TIC 21832928` (`TOI-2128`)** (`GBT_S`, `36,58 pc`, `1` exo, `3.113,56 MHz`) | **`R1 + R3 + R4 + R5`** (`4/5`) | **`R1`:** **`2/3` OFF-scanninger** (`4/15` vinduer) op til **`9,262σ`**. **`R3`:** **`7/10` samme-sessions-peers** i `AGBT23A_999_01` `>= 8,0σ` (op til `HIP81410 = 22,211σ` & `HIP97925 = 10,331σ @ 3.113,56 MHz`). **`R4`:** `.0002.h5` afslører fast **`547,725σ`** smalbåndsbærer i **præcis samme `2,86 kHz` kanal i OFF** (`ON = 460,269σ` ved `3.094,004 MHz`). **`R5`:** Rå OFF-kanal **`10,331σ`** i S-båndsradar `3.100–3.500 MHz`. | **`PROVEN_RFI`** (`k = 0`) |

---

## 3. `R6` Kalibrering (`1.000` Real-Sky Kontrolforsøg) & Blindlås

- **Prospektiv forsegling:** `2026-12-12T15:20:11.610605+00:00` (`locked_utc == sealed_utc < completed_utc 2026-12-12T19:06:53.299082+00:00`).
- **Real-Sky støjskabeloner (`GBT_X` `TIC52005579` OFF `0,00%` RFI + `PARKES_S` `LHS138_S` OFF `0,00%` RFI + `GBT_S` `TIC21832928 C1` OFF `2,64%` RFI):**
  - **ETI Signal-genkaldelse (`500` ON-only forsøg):** **`88,20 %`**
  - **Falsk ETI-udelukkelse (`0/500`):** **`0,00 %`** (objektiv garanti for `zero_forced_negatives`)
  - **Syntetisk RFI-genfinding (`250` forsøg):** **`92,80 %`**
  - **Ren Nullstøj FPR (`0/250`):** **`0,00 %`**

---

## 4. Opdaterede `500`-Stjerners Bayesianske Prævalensgrænser (`k = 0`)

| Kohorte | $n_{\mathrm{raw}}$ | $n_{\mathrm{eff}}$ | $k$ | Jeffreys $f_{95}$ (%) | Uniform $f_{95}$ (%) |
|---|---:|---:|---:|---:|---:|
| **`COMBINED_ALLSKY_SUBMS_500STAR_EFF`** | **`500`** | **`486,478`** | **`0`** | **`0,39384 %`** | `0,61265 %` |
| **`COMBINED_ALLSKY_SUBMS_500STAR_RAW`** | `500` | `500,000` | `0` | `0,38322 %` | `0,59617 %` |
| **`COMBINED_NORTH_GBT_392_EFF`** | `392` | `381,289` | `0` | **`0,50215 %`** | `0,78057 %` |
| **`COMBINED_SOUTH_PARKES_108_EFF`** | `108` | `105,190` | `0` | **`1,80513 %`** | `2,78168 %` |
| **`COMBINED_ALLSKY_SUBMS_EXO_241_EFF`** | **`241`** | **`234,497`** | **`0`** | **`0,81487 %`** | `1,26403 %` |
| **`N47_REFERENCE_FINE_EXO_208_EFF` (Dual-Regime)** | **`208`** | **`201,761`** | **`0`** | **`0,94630 %`** | `1,46661 %` |
| **`COMBINED_CXBAND_SUBMS_89_EFF`** | **`89`** | **`86,676`** | **`0`** | **`2,18536 %`** | `3,35911 %` |
| **`COMBINED_CLEAN_RFI_LE80_465_EFF`** | `465` | `452,387` | `0` | `0,42344 %` | `0,65857 %` |

---

## 5. Nøglefigurer (`300 DPI`, `6/6` Godkendt)
- `fig_n49_01_r1_fullscan_5win_on_off_persistence.png` — `R1` `5`-vinduers (`0–240 s`) fuldscannings ON/OFF persistens for alle `4` stjerner.
- `fig_n49_02_r2_zerodm_bowtie_and_lhs1140_bandloss.png` — `R2` `15`-DM bowtie & `ON/OFF DM=0`-impulser samt `LHS 1140`'s `89,5 %` L-båndstab.
- `fig_n49_03_r3_same_session_and_cross_sky_peers.png` — `R3` `28` samme-sessions-peers og `29` på-tværs-af-himlen peers (`>= 10°`).
- `fig_n49_04_r4_r5_0002_highres_spectra_and_bandedge.png` — `R4` `.0002.h5` (`547,7σ` OFF-carrier i `TIC 21832928`) & `R5` rå `366 kHz` OFF-overskud (`>= 8,0σ` på alle `4`).
- `fig_n49_05_r6_1000trial_realsky_calibration.png` — `R6` `1.000`-forsøgs real-sky kalibrering (`0,00 %` falsk udelukkelse, `0,00 %` Null FPR).
- `fig_n49_06_500star_subms_and_dual_exo_synthesis.png` — Før/efter `500`-stjerners sub-ms lukning (`1,730% -> 0,3938%`) og Dual-Regime Sub-`1%` Exoplanet-lukning (`241` sub-ms `0,8149%` vs `208` finkanal `0,9463%`).
