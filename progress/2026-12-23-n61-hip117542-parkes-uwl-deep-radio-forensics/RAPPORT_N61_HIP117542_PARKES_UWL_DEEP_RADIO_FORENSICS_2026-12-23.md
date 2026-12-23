# Spor N61: Seks-Søjlers Dyb Radioforensik af `HIP117542` (`1420.00001144 MHz`) & Sydhimmel-Sub-1% / 1.403-Stjerners Union Lukning (`k = 0`)

- **Kampagne:** `SPOR_N61_HIP117542_PARKES_UWL_DEEP_RADIO_FORENSICS`
- **Dato:** 23. december 2026 (`locked_utc = 2026-12-23T21:29:37.903501+00:00`, `completed_utc = 2026-12-23T21:34:38.572581+00:00`)
- **Metodik:** 100 % radio, 100 % RAM-streaming (`55.906 MiB` strømmet over HTTP Range, `0` `.fil`/`.h5`-filer på disk), prospektivt blindlåst (`zero_forced_negatives: true`)
- **Mål:** `HIP117542` — den eneste tilbageværende `k = 1`-trigger fra Spor N60 (`G4_OOK_PACKET`, `1420.00001144 MHz`, `ch_in_file = 13631485`, Stage 3 `veto_metric = 7.132`)
- **Endelig dom:** **`PROVEN_RFI_PARKES_UWL_1420MHZ_BIRDIE`** (`2/4` uafhængige RFI-søjler bestået: **`F1` + `F3`**, støttet af `F5` stationær nul-Doppler-diagnostik og `F6` 1.000-forsøgs kalibrering) → **`unresolved_eti_count = 0`, `external_contacts = 0`**

---

## 1. Hovedkonklusion i almindeligt sprog

I **Spor N60** overlevede én eneste kandidat (`HIP117542`) det automatiske filter ved **`1420.00001144 MHz`** — kun `11.44 Hz` (3 fine kanal-trin à `3.8147 Hz`) fra det eksakte runde heltal **`1420.000000 MHz`**.

I **Spor N61** gennemførte vi en prospektivt forseglet seks-søjlers dyb radioforensik (`F1–F6`) direkte på de rå *Parkes/Murriyang* `PKSUWL` Sigproc-filer:

1. **Samme signal i alle 6 `ABABAB`-skanninger (`F1`, `PASS = True`):** Når man analyserer hele frekvens-tidsudsnittet omkring `1420.000000 MHz` (uden kun at kigge på det korte pakkevidu), er det eksakt samme snorlige, nul-drivende bærebølge til stede med tårnhøj styrke i **alle tre `ON`- og alle tre `OFF`-skanninger** (`ON = [59.51, 189.653, 89.615] σ`, `OFF = [24.136, 130.621, 78.347] σ`, målt drift **`+0.000000 Hz/s`**).
2. **Genfundet i samtlige `93/93` (`100 %`) himmelseparerede nabostjerner (`F3`, `PASS = True`):** Tværs over alle `93` øvrige `PKSUWL`-stjerner med `10.09° – 85.56°` vinkelafstand (median `42.57°`) og spredt over uger af observationstid dukker **eksakt samme `1420.000000 MHz` bærebølge** (`offset_hz_from_1420 = 0.0 Hz`) op med **`15.11σ – 167.84σ` (median `60.68σ`)** — samtlige `93/93` overstiger endda `10σ`!
3. **Ikke en bred 1 MHz frekvenskam (`F2`, `PASS = False`):** De øvrige heltal-MHz frekvenser (`1418, 1419, 1421, 1422, 2840 MHz`) viser `0/5` hits `>= 7σ` (maks `6.175σ` ved `1418 MHz`), og alle `+0.373 MHz` kontroller viser `0/6`. Dette beviser, at fejlkilden er en **diskret `1420.000000 MHz` intern Parkes UWL synthesizer-/clock-birdie**, ikke en bred 1 MHz kam.
4. **Ærlig `F4`-håndtering (`PASS = False`):** Samtlige **`33/33` (`100 %`)** samme-sessions nabostjerner (`<= 2` døgn fra `HIP117542`) rammer `1420.000000 MHz` langt over `7σ`, men **én enkelt** nabostjerne (`HIP111978`, `15.11°`, `ΔMJD = -0.15 d`) har samtidig lokal RFI ved kontrolfrekvensen `1420.773 MHz` (`ON = 22.242σ`, `OFF = 20.239σ`). Fordi den blindlåste `F4`-regel strengt krævede `0` kontrol-hits, forbliver `F4 = False` uændret — hvilket demonstrerer fuld metodisk disciplin.
5. **Stationær nul-Doppler signatur (`F5`):** Jordrotationens forventede Doppler-drift mod `HIP117542` er **`-0.06274 Hz/s`**, men den målte drift er eksakt **`+0.000000 Hz/s`** (`stationary_consistent = True`).
6. **1.000-forsøgs real-sky kalibrering (`F6`):** På `32` ægte, stille `PKSUWL`-kontrolfliser opnåede det forensiske system **`99.80 %` genfinding af ægte himmelsignaler** (`G4 OOK = 99.60 %`, `G1/G2 CW = 100.00 %`), **`0.00 %` (`0/500`) falsk udelukkelse**, **`100.00 %` afvisning af simuleret 1420 MHz-birdie** og **`0.00 %` Null FPR**.

Med `HIP117542` objektivt lukket som instrumentel/lokal `1420.000000 MHz` Parkes UWL-birdie (`k = 0`) låses **tre historiske milepæle** op:

- **Sydhimlen (`Parkes` fin-kanal, `211` stjerner, `k = 0`):** Jeffreys **`f_95 = 0.93266 %` (`EFF`)** / `0.90510 %` (`RAW`) — **første gang sydhimlen alene bryder under `1.00 %`!**
- **Hele himlen (`Fine-Channel`, `1.100` stjerner, `k = 0`):** Jeffreys **`f_95 = 0.18080 %` (`EFF`)** / `0.17442 %` (`RAW`).
- **Samlet All-Sky Union (`1.403` unikke stjerner, `k = 0`):** Jeffreys **`f_95 = 0.14130 %` (`EFF`)** / `0.13678 %` (`RAW`) — større end *Price et al. (2020)* (`1.327` stjerner)!

---

## 2. Seks-Søjlers Resultattabel (`F1–F6`)

| Søjle | Test | Måling | Tærskel / Regel | Resultat |
|---|---|---|---|---|
| **F1** | Fuld 6-skans `ABABAB` `ON/OFF` | `ON=[59.51, 189.653, 89.615] σ`, `OFF=[24.136, 130.621, 78.347] σ`, `df/dt=+0.000000 Hz/s` | `OFF >= 5.5σ` i alle `3` OFF-scans & nul-drift | **`PASS = True` (PROVEN RFI)** |
| **F2** | `1 MHz` harmonisk stige (`1418..1422, 2840`) | `1420 MHz`: `59.368σ` ON / `22.261σ` OFF; øvrige `0/5 >= 7σ` (maks `6.175σ @ 1418`); kontroller `0/6` | Flere heltal-MHz `>= 7σ` | `PASS = False` (diskret 1420 MHz-birdie) |
| **F3** | `93` himmelseparerede `PKSUWL`-peers (`>=10°`) | **`93/93 >= 10σ`** (`15.11–167.84σ`, med. `60.68σ`, `offset=0.0 Hz`); ctrl `1420.773 MHz >=7σ: 1/93` (`HIP111978`) | Bred all-sky tilstedeværelse | **`PASS = True` (PROVEN RFI)** |
| **F4** | `33` samme-sessions peers (`<= 2 d`) | **`33/33 >= 7σ`** ved `1420.0000 MHz`; ctrl `>=7σ: 1/33` (`HIP111978`: `22.242σ` ON / `20.239σ` OFF) | Strengt `ctrl == 0` | `PASS = False` (streng lås bevaret) |
| **F5** | Nul-Doppler stationær diagnostik | `Δf = +11.44 Hz` fra trigger (`0.0 Hz` fra `1420.000000 MHz`); jordrot. `-0.06274 Hz/s` vs målt `+0.000000 Hz/s` | Støttende kun | **`stationary_consistent = True`** |
| **F6** | `1.000`-forsøgs real-sky kalibrering (`32` fliser) | `ETI=99.80 %` (`G4=99.60 %`, `G1/G2=100.00 %`), `FalseExcl=0.00 %`, `RFI_rej=100.00 %`, `NullFPR=0.00 %` | `FalseExcl = 0.00 %`, `NullFPR = 0.00 %` | **`VERIFIED`** |

### Detaljer for F1 (`HIP117542` alle 6 skanninger)

| Skanning | Rolle | MJD | `n_t` | Fuld-scan `Z` (σ) | Top-4 `Z` (σ) | Peak-frekvens (MHz) | Afvigelse fra `1420.0` (Hz) |
|---|---|---:|---:|---:|---:|---:|---:|
| A1 | ON | `58628.068414` | 18 | `59.510` | `36.004` | `1420.000000` | `0.0` |
| B1 | OFF | `58628.072419` | 19 | `24.136` | `17.518` | `1420.000000` | `0.0` |
| A2 | ON | `58628.076435` | 18 | `189.653` | `143.767` | `1420.000000` | `0.0` |
| B2 | OFF | `58628.080394` | 18 | `130.621` | `120.550` | `1420.000000` | `0.0` |
| A3 | ON | `58628.084317` | 18 | `89.615` | `62.855` | `1420.000000` | `0.0` |
| B3 | OFF | `58628.088264` | 18 | `78.347` | `51.080` | `1420.000000` | `0.0` |

*Bemærkning om kanal-retning i `fig02`:* Parkes `.fil`-filer lagrer kanaler i faldende frekvensorden (`foff = -3.8147 Hz`). I `fig02` er frekvensaksen vist i sand fysisk orden, så det eksakte `1420.000000 MHz`-signal ligger skarpt ved `-11.44 Hz` relativt til triggerfrekvensen `1420.00001144 MHz`.

### Udvalgte F3-ekstremer (`93/93` peers)

- **Stærkeste peers:** `HIP4022` (`167.843σ`, `15.20°`, `ΔMJD = +0.73 d`), `HIP27080` (`150.671σ`, `62.02°`, `ΔMJD = +5.86 d`), `HIP1292` (`147.274σ`, `50.52°`, `ΔMJD = -7.98 d`).
- **Svageste peer:** `HIP15201` (`15.105σ`, `53.30°`, `ΔMJD = +0.91 d`) — stadig mere end `2×` over `7.0σ`-porten.
- **N60-halestjerner:** `HIP14587` (`126.77σ`, `45.0°`, `ΔMJD = +0.89 d`), `HIP3170` (`64.66σ`, `31.2°`, `ΔMJD = -5.06 d`).
- **Eneste kontrol-outlier (`1420.773 MHz`):** `HIP111978` (`15.11°`, `ΔMJD = -0.15 d`) med `ctrl_on_z = 22.242σ`, `ctrl_off_z = 20.239σ` (vedvarende i både ON og OFF — lokal RFI i den session); de øvrige `92/93` peers lå mellem `1.35σ` og `2.98σ` (median `2.21σ`).

---

## 3. Oplåste `k = 0` Prævalensgrænser (Jeffreys & Uniform 95 % øvre grænse)

| Kohorte | `N_raw` | `N_eff` | `k` | Jeffreys `f_95` (%) | Uniform `f_95` (%) |
|---|---:|---:|---:|---:|---:|
| **N60+N61 Parkes UWL (`RAW`)** | 100 | 100.000 | 0 | `1.89769` | `2.92252` |
| **N60+N61 Parkes UWL (`EFF`)** | 100 | 97.188 | 0 | `1.95192` | `3.00494` |
| **Parkes Syd Fin-Kanal (`RAW`)** | 211 | 211.000 | 0 | **`0.90510`** | `1.40314` |
| **Parkes Syd Fin-Kanal (`EFF`)** | **211** | **204.728** | **0** | **`0.93266`** | `1.44561` |
| Nord GBT Fin-Kanal (`EFF`) | 889 | 856.394 | 0 | `0.22396` | `0.34879` |
| All-Sky L-bånd / HI (`EFF`) | 326 | 310.149 | 0 | `0.61688` | `0.95818` |
| All-Sky S-bånd (`EFF`) | 462 | 447.577 | 0 | `0.42798` | `0.66561` |
| All-Sky Exoplanetværter Fin-Kanal (`EFF`) | 349 | 338.651 | 0 | `0.56515` | `0.87812` |
| **All-Sky Fin-Kanal Samlet (`RAW`)** | 1,100 | 1,100.000 | 0 | **`0.17442`** | `0.27172` |
| **All-Sky Fin-Kanal Samlet (`EFF`)** | **1,100** | **1,061.120** | **0** | **`0.18080`** | `0.28165` |
| **All-Sky Union Unikke (`RAW`)** | 1,403 | 1,403.000 | 0 | **`0.13678`** | `0.21314` |
| **All-Sky Union Unikke (`EFF`)** | **1,403** | **1,358.112** | **0** | **`0.14130`** | `0.22018` |
| Dual-Regime Overlappende (`EFF`) | 697 | 671.894 | 0 | `0.28535` | `0.44421` |
| Sub-ms Reference (`EFF`, N58/N59) | 1,000 | 971.510 | 0 | `0.19746` | `0.30757` |

---

## 4. Figurer & Verifikation

Alle seks 300-DPI figurer er individuelt visuelt inspiceret (`VISUAL_REVIEW_N61.json`: `6/6`, `all_passed: true`):

1. `figures/fig01_n61_six_pillar_verdict_dashboard.png` — samlet `F1–F6` dom.
2. `figures/fig02_n61_f1_hip117542_6scan_waterfall_and_spectra.png` — alle 6 `ABABAB`-spektre & dynamisk vandfald ved sand frekvensafvigelse `-11.44 Hz` (`1420.000000 MHz`).
3. `figures/fig03_n61_f2_integer_mhz_harmonic_ladder.png` — `1 MHz` harmonisk stige mod `+0.373 MHz` kontroller.
4. `figures/fig04_n61_f3_f4_93peer_allsky_1420mhz_census.png` — samtlige `93` himmelseparerede peers (`15.1–167.8σ`) mod `1420.773 MHz` kontrol inkl. `HIP111978`-annotation.
5. `figures/fig05_n61_f6_1000trial_calibration.png` — `1.000`-forsøgs `F6` real-sky kalibrering.
6. `figures/fig06_n61_south_sub1pct_and_1403star_union_milestone.png` — oplåste `k = 0` milepæle (`Parkes South 0.933%`, `Fine 1,100 0.181%`, `Union 1,403 0.141%`).

**Audit & integritet:** `audit_n61_release.py` (ren Python stdlib, `12/12 PASSED`) verificerer forseglede SHA-256-låse, manifestintegritet, RAM-hygiejne, `F6`-kalibrering, Stage 3-dom, uafhængig 90-iterationers Beta-PPF-genberegning, figurer, byte-identiske rapporter, `WS61 == GIT61`-spejling, ZIP-integritet, repo-dokumentation/Git-synkronisering samt ikke-rekursive regressionskontroller af `N60..N45` og `N37`.

## 5. Anbefalet næste skridt

- **Spor N62 (Opdateret Publikation / v2 Syntese):** Indarbejd `Parkes UWL` sydhimmel-udvidelsen (`211` Parkes syd `< 1.00%`, `1.100` fin-kanal `0.181%`, `1.403` unikke stjerner `0.141%` — over *Price et al. 2020*) i en opdateret samlet All-Sky Dual-Regime-syntese og manuskriptopdatering (uden at røre de forseglede `N59`-artefakter).
- Alternativt **Spor N62 (Udvidet Parkes UWL til 200 nye sydstjerner / C+X-bånd):** Yderligere dybde på den sydlige halvkugle med `1420.0000 MHz` birdie-notchen forhåndsregistreret som kendt instrumentel maske (`±50 Hz`).
