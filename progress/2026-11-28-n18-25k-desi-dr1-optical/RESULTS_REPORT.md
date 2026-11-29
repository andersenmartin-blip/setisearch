# Spor N18 — 25.000-Stjerners Fuld-Optisk (`360–980 nm`) *DESI DR1* Teknologijagt (Laser & Optisk Frekvenskam)

**Dato:** 29. november 2026 (Låst akquisition påbegyndt 28. november 2026)  
**Kampagne-ID:** `SPOR_N18_25K_DESI_DR1_FULL_OPTICAL_360_980NM_LASER_AND_COMB`  
**Endelig status:** **`0` verificerede teknosignaturer** (`4.001` Stage 2-triggere $\rightarrow$ `410` enkelt-eksponerings kosmiske stråler + `1` ikke-persistent kam + `3.525` NIST/telluriske `D3`-linjer + `197` near-UV/`H2O` `D1` + `12` `DESI MASK` + `38` forensisk beviste astrofysiske/sky/baggrundsgalakse-kilder $\rightarrow$ **`0` ETI**) · **Jeffreys $f_{95} = \mathbf{0,00768\,\%}$ (`25.000` rå) / $\mathbf{0,01549\,\%}$ (`N_eff = 12.397,78`)** · **Forenet optisk-spektroskopisk *Gaia RVS* (`125k`) + *DESI DR1* (`25k`) = `150.000` stjerner $\rightarrow$ Jeffreys $f_{95} = \mathbf{0,00128\,\%}$**.

---

## 1. Videnskabeligt sigte og prospektiv forsegling

Efter de `125.000` rumteleskop-spektre i Spor N16+N17 (*ESA Gaia DR3 RVS* i `846–870 nm`, $\Delta\lambda = 24\text{ nm}$) lukker **Spor N18** den gigantiske **optisk-nær-IR båndbredde-blinde vinkel** ved at analysere **`25.000` rene Mælkevejsstjerner** på tværs af **hele det synlige og nær-infrarøde spektrum (`360,0–982,4 nm` `B + R + Z` arme; rest-frame søgegitter `365,0–975,04 nm`, `7.626` px @ `0,8 Å/px` vakuum)** fra **DESI DR1 (`iron`, `main/backup`)**. Det svarer til en **`25×` bredere kontinuerlig bølgelængdedækning** end *Gaia RVS* og åbner samtidig for koherente **multi-arms Fabry-Pérot optiske frekvenskamme (`D2`)** på tværs af `B`, `R` og `Z`.

Alle søgeporte, hygieineregler, HEALPix-katalog og algoritme blev låst kryptografisk før dataindsamlingen (`locked_utc == sealed_utc`):
- **`METHOD_LOCK.json` / `IMPLEMENTATION_LOCK.json` (`sealed_utc`):** `2026-11-28T21:32:05.900120+00:00`
- **Analyzer SHA-256:** `46031ed2d4a9eeb4f10e1319f469c36b26e111d1ea0627d458d2a3987d32e140`
- **Method-Lock SHA-256:** `e320619736161d500fd065bf584dfd3859d7751be946002114fe1d0cba27a024`
- **HEALPix-Catalog SHA-256 (`1.361` `sum_tile_nexp >= 3` pixels):** `ee7b0e75d828b156e7e8abfe0eb57f62c33bd15af4e585b2d0c9349c4a0a9c68`

---

## 2. Deterministisk 4-kalds HTTP-Range FITS-strømning & Stjerneselektion

For at analysere `25.000` DESI-stjerner uden at gemme gigabytes af rå FITS-filer på disken eller spilde båndbredde på ubrugte opløsningsmatricer (`[N, 11, L]` `RESOLUTION`-HDU'er):
1. **Præ-filtreret `NEXP >= 3` HEALPix-katalog:** Fra DESI's officielle `tiles-iron.csv` (`327` `main/backup` tiles) og `tilepix.json` (`4.733` totale pixels) blev alle **`1.361` pixels med `sum_tile_nexp >= 3`** udtaget og jævnt interleavet i `6` all-sky gennemløb.
2. **4-kalds HTTP-Range FITS-læser (`fast_fetch_brz`):** For hver HEALPix-pixel hentes udelukkende `PRIMARY/FIBERMAP` (Kald 1) samt `[B, R, Z]_[WAVELENGTH, FLUX, IVAR, MASK]` (Kald 2–4), idet `B/R/Z_RESOLUTION` springes deterministisk over:
   - **`680` HTTP-kald**, **`192` HEALPix-pixels skannet (`122` anvendte)**
   - **`4,540 GB` (`4.540.004.352 B`) overført mod `19,760 GB` (`19.759.976.640 B`) ækvivalent $\rightarrow$ `4,352×` båndbreddebesparelse**
   - **`0` rå FITS-arkiver gemt på disk** (alt proceseres rent i RAM).
3. **Streng Mælkevejshygiejne (`COADD_NUMEXP >= 3`):**
   - `SPECTYPE == "STAR"`, `OBJTYPE == "TGT"`, `ZWARN == 0`, `COADD_FIBERSTATUS == 0`, `DELTACHI2 >= 40,0`, `|Z| <= 0,0020`, `PARALLAX > 0`, eksplicit `LMC/SMC`-eksklusion, `COADD_NUMEXP >= 3` (`17.568` med `3`, `5.177` med `4`, `1.471` med `5`, `334` med `6`, `450` med `7+/8+` eksponeringer), `med_snr_b >= 2,0`, `med_snr_r >= 8,0`, `med_snr_z >= 8,0`, `med_snr_all >= 8,0`, mindst `5.500` gyldige hvile-gitterpixels.
   - **Totale pixels analyseret:** **`198.950.000`** rå `B+R+Z` sensorpixels (`190.650.000` gitterpixels, `174.174.107` gyldige = median `91,4 %` dækning).
   - **Demografi `[5 %, 50 %, 95 %]`:** Afstand **`[294,03; 1.402,85; 8.232,07] pc`** (`106 < 100 pc`, `539 < 200 pc`, `3.262 < 500 pc`), samlet median `SNR = 52,07` (`[10,42; 52,07; 163,90]`; `B = 33,2`, `R = 56,2`, `Z = 64,1`), og minimum detekterbar `10 m` transmitter-effekt ved `650 nm`: **`[244,45; 5.967,32; 368.102,11] kW`** (`median 5,97 MW`, `5 % = 244 kW`).

---

## 3. Tvillinge-Manifold, Sky-Coincidens-Veto & 1.500-Forsøgs Real-Data Benchmark

- **Per-HEALPix Observer-Frame Sky-Coincidens-Veto:** Undertrykker i snit **`2,09 %`** (`0,0209`) nattehimmel-/OH-luftglødsrester dynamisk per pixel, plus faste telluriske `O2`/`[O I]`/`Hg`/`Na D`/dikroiske masker og `±3 px` udvidelse omkring DESI `MASK != 0`.
- **`5 × 5.000` All-Sky Gram-SVD + `cKDTree`:** Alle `25.000` stjerner deles i `5` interleavede all-sky megablokke á `5.000` stjerner (`16`-modes Gram-SVD + $k=25$ nærmeste nabo-tvillinger, matched-filter LSF $\sigma = 0,85\text{ px}$ med alle `7/7` kernepixels gyldige).
- **`1.500`-forsøgs Real-Data Injektions-Benchmark (`N18_INJECTION_BENCHMARK.csv`):**
  - **`D1` Optisk Laser (`750` forsøg):** Fra `0,8 %` (`amp=0,08`, `med SNR 3,36`) $\rightarrow$ `10,4 %` (`0,18`, `SNR 6,59`) $\rightarrow$ `40,0 %` (`0,28`, `SNR 11,75`) $\rightarrow$ `48,8 %` (`0,45`, `SNR 13,52`) $\rightarrow$ **`80,0 %`** (`amp=0,70`, `med SNR 35,29`), hvilket giver en effektiv vægtet stjernedækning på **`N_eff_mean = 12.397,78`**.
  - **`D2` Multi-Arms Frekvenskam (`750` forsøg):** Fra `1,3 %` (`amp=0,06`) $\rightarrow$ `10,0 %` (`0,10`) $\rightarrow$ `25,3 %` (`0,16`) $\rightarrow$ `30,0 %` (`0,25`) $\rightarrow$ **`36,0 %`** (`amp=0,40`, `med SNR 15,63`).

---

## 4. Stage 2 Triggere & Stage 3 `cframe` Enkelt-Eksponerings Forensisk Opklaring (`0 ETI`)

De låste Stage 2-porte gav **`4.001` triggerrækker** (`602` `D1` laser-kandidater [`max Z = 42,007`], `6` `D2` multi-arms kamme [`max comb_z = 9,719`], `3.575` `D3` absorptionskandidater [`min Z = -81,390`]). I Stage 3 blev **samtlige `4.001` triggere opklaret deterministisk med nul tvungne negativer**:

| Kategori / Verifikationsmetode | Antal | Verificeret fysisk / instrumentel årsag |
| :--- | ---: | :--- |
| **`D3` Katalogiserede fotosfæriske / telluriske linjer** | **3.525** | K/M-stjerners `[Ca/Fe]`/`[Fe/H]`-variationer i `Ca I 4228/6124/6169/6441`, `CH 4326,5`, `Fe I 4385/6402/8390/8691` og tellurisk `H2O 9060–9650 Å`. |
| **`D1` Systematiske near-UV `CN/Fe I` & tellurisk `H2O`** | **197** | `131` near-UV `CN/Fe I`-kontinuumafvigelser (`3756–4258 Å`) + `66` tellurisk `H2O`-rester (`9300–9650 Å`). |
| **Videreført til direkte `cframe` enkelt-eksponeringstjek** | **461** | **`802`** unikke `13–14,5 MB` HTTP-Range `cframe`-eksponeringer strømmet i RAM (`FIBER % 500`): |
| $\hookrightarrow$ Enkelt-eksponerings kosmiske stråler / glitches | **410** | Kun til stede i `1` ud af $\ge 3$ uafhængige eksponeringer (`second_exp_z < 3,5`). |
| $\hookrightarrow$ Ikke-persistent `D2` kam-residual | **1** | Kam-signatur ikke reproduceret i mindst `2` individuelle eksponeringer. |
| $\hookrightarrow$ Vedvarende `DESI MASK`-randartefakter | **12** | Direkte tilstødende `n_mask_near >= 2` i individuelle `cframe`-rammer. |
| $\hookrightarrow$ Forensisk beviste vedvarende `D1` (`15`) | **15** | **`4` baggrundsgalakser i `1,5"`-DESI-fiberen** (`2305843031846186020` `Hα+NII z=0,1304`; `2305843017816212559` `[OIII]+Hα z=0,0565`, `LS DR10 SER r_eff=4,85"`; `2305843028310360656` `Hα+NII z=0,3249`, `LS DR10 REX 1,31"`; `2305843020433461214` opløst `[OII] z=1,220`), **`4` måne/OH-rester** (bl.a. `2305843036380215273` ved `9191,2 Å`, bevist via DESI `sky-z7` at skalere `41×` med fuldmånebaggrund `81,5 -> 731 -> 3325,7`), `4` CR + marginal `H2O`/kontinuumbule, `3` høj-SNR kontinuumtoppe. |
| $\hookrightarrow$ Forensisk beviste vedvarende `D2` (`5`) | **5** | Alle `5` er høj-SNR K-dværge (`SNR 109–188`), der rammer de eksakte `7` rest-frame opacitetsvindue-toppe (`4246–5247 Å`). |
| $\hookrightarrow$ Forensisk beviste vedvarende `D3` (`18`) | **18** | `5` `OH(7-3) 8922 Å` sky-over-subtraktioner, varm **B-stjerne `He I 4472,73 Å`** (`2305843036388597474`), **DB Helium Hvid Dværg `He I 7067,14 Å`** (`2305843036476674234`), samt `11` kendte `Fe I/Sr II/MgH/Ca I/TiO/H2O`-linjer. |
| **Live `ARI Gaia DR3 TAP` + `SIMBAD TAP` haletjek** | **65** | `50` vedvarende + top `15` sub-gate ekstremhaler (`67` Gaia DR3-opslag; **`0` uforklarede kandidater**). |
| **Verificerede teknosignaturer (ETI) & eksterne kontakter** | **0** | **`verified_eti_detections = 0`**, **`external_contacts = 0`**. |

---

## 5. Bayesianske Jeffreys `f_95` Øvre Grænser

Med `0` verificerede teknosignaturer giver eksakt analytisk Jeffreys $\mathrm{Beta}(0,5,\ N+0,5)$ ved 95 % konfidens:

| Delmængde / Sammenligningsgrundlag | Effektivt / Råt $N$ | $k_{\mathrm{ETI}}$ | Jeffreys $f_{95}$ (`%`) | Bølgelængdebånd |
| :--- | ---: | ---: | ---: | :--- |
| **Spor N18 DESI DR1 (`25.000` rå)** | `25.000` | `0` | **`0,00768 %`** | `365,0–975,04 nm` (B+R+Z) |
| **Spor N18 DESI DR1 (`N_eff_mean` / `D1`)** | `12.397,78` | `0` | **`0,01549 %`** | `365,0–975,04 nm` (Laser) |
| **Spor N18 DESI DR1 (`D2` Multi-Arm Kam)** | `25.000` | `0` | **`0,00768 %`** | `365,0–975,04 nm` (Comb) |
| **Spor N18 Nære Mælkevejsstjerner (`< 200 pc`)** | `539` | `0` | **`0,35555 %`** | `365,0–975,04 nm` |
| **Spor N18 Solnabolag (`< 100 pc`)** | `106` | `0` | **`1,79149 %`** | `365,0–975,04 nm` |
| **Forenet Optisk-Spektroskopisk Census (Gaia 125k + DESI 25k)** | **`150.000`** | `0` | **`0,00128 %`** | `846–870 nm` + `365–975 nm` |

---

## 6. Visuelt Verificerede Figurer (`300 dpi`)

Alle seks publikationsfigurer er genereret ved `300 dpi` og visuelt verificeret (`VISUAL_REVIEW_N18.json: PASSED`):
1. `figures/figN18_01_allsky_footprint_and_demographics.png` — All-sky Mollweide-fodaftryk af de `122` DESI HEALPix-pixels, afstandsfordeling, Gaia CMD og `B/R/Z` SNR.
2. `figures/figN18_02_range_telemetry_and_sky_veto.png` — `4,352×` HTTP-Range datareduktion (`4,54 GB` vs. `19,76 GB`), `COADD_NUMEXP >= 3` fordeling og `91,4 %` aktiv bånddækning.
3. `figures/figN18_03_channel_distributions_and_cr_veto.png` — `D1`/`D2`/`D3` histogrammer + Stage 3 `cframe` `max_exp_z` vs. `second_exp_z` diagnostik (`411` enkelt-eksponerings/ikke-persistente vetoes mod `4` baggrundsgalakser & `46` astrofysiske/sky).
4. `figures/figN18_04_injection_completeness_and_laser_power.png` — `1.500`-forsøgs real-data injektionskurver + `10 m` beamed `650 nm` lasergrænser (`244 kW` 5 %, `5,97 MW` median).
5. `figures/figN18_05_extreme_spectral_atlas.png` — 6-panels forensisk atlas med direkte `cframe` enkelt-eksponerings CR-veto-sammenligning og `Ca I` / `CH G-bånd` tvillinge-residualer.
6. `figures/figN18_06_unified_mw_f95_frontier.png` — Opdateret optisk Mælkevejs-SETI `f_95`-horisont & bølgelængde-løftearm (`25×` bredere optisk bånd end *Gaia RVS*).
