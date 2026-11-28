# Spor N15 — 1.500-Stjerners *NASA TESS* `20-Sekunders` Sub-Minut Optisk Laser-, Super-Nyquist Kam- & Occulter-Søgning (`SPOR_N15_1500STAR_TESS_20SEC_SUBMINUTE_LASER_AND_PULSE_TRAIN`)

> **Konklusion (28. november 2026):** **Under `0,10 %` rå / `0,1811 %` effektiv Bayesiansk grænse tværs over `2.058` Mælkevejsstjerner (`N7 + N15`), `147.855.895` målinger og `52.425,38` stjernedage (`0` verificerede ETI).** Prospektivt låst før dataindhentning streamede vi **`22.342.878.720 B` (`20,808 GiB`)** rå `*_fast-lc.fits` (`20 s` ultrahurtig kadence) direkte gennem arbejdshukommelsen fra *MAST* på **`1.500` helt nye rene Mælkevejsstjerner** (`0` overlap med Spor N7's `558` stjerner, ekskl. LMC/SMC og `CROWDSAP < 0,70`) fordelt jævnt over *TESS* Sektor `64–70` (**`139.216.912` gyldige `QUALITY == 0` `20 s`-målinger**, median `σ_MAD = 887,75 ppm`, median `10σ 40 s` lysglimt-grænse = **`6.277,35 ppm`**). Over `1.400` realdata-injektionsforsøg (`25` virkelige `20 s`-stjerner) opnår Spor N15 **`81,00 %` (`324/400`)** genfinding af `40–80 s` sub-minut optiske lasere (`F1`, mod `43,75 %` klassisk `2-min`), **`45,00 %` (`180/400`)** af ikke-sinusformede `370–1.700 c/d` super-Nyquist-pulstog (`F2`), og **`11,00 %` (`22/200`)** af korte `4–20 min` asymmetriske formørkelser (`F3`) ved kun **`0,50 %` (`1/200`)** `FRED`-stjerneflare-FPR og **`0,00 %` (`0/100`)** kosmisk stråle- samt **`0,00 %` (`0/100`)** ren sinus-FPR — hvorimod den klassiske `2-min`-baseline overvældes af **`100,00 %` flare-FPR**, **`39,00 %` 1-ramme CR-FPR**, **`89,00 %` ren sinus-FPR** samt ren fold-down Nyquist-aliasing af `>360 c/d`-signaler. På alle `139,22M` virkelige målinger opstår præcis **`20` Stage 2-triggere (`19 F1 + 0 F2 + 1 F3`; `1` ren sinusoide-pulsator allerede bortsorteret)**, og **samtlige `20/20` opklares entydigt i Stage 3** inkl. `SIMBAD`, rå `QUALITY`-bitflag (`bit 64/1024`), `SAP_BKG`, centroideforskydning og **`10` uafhængige 2.-sektors `20 s`-tjek**: **`5`** *TESS* `bit 64/1024` Argabrightening/Impulsive Outliers, **`4`** sub-minut M-dværg/aktive `SIMBAD`-flares (`1RXS X`, `LP 933-37`, `Em*`), **`4`** off-center aperturglimt/bevægelseskilder ($\Delta r_{\mathrm{MOM}} \ge 0{,}025\,\text{px}$), **`2`** kendte formørkende dobbeltstjerner (`SIMBAD EB*`), **`2`** baggrunds-/fuld-apertur spredt-lys glimt (`TIC 9666700`, `TIC 308454245 +295σ` med $\Sigma Z_{\mathrm{bkg}}=+8{,}4$ & `bit 1024`), **`2`** solitære 2-rammers ikke-gentagne stråler/passager, og **`1`** `F3` termisk nedlink-gab rampe (`5,15 t` orbit-gab) $\rightarrow$ **`0` verificerede ETI**. Forenet med Spor N7 (`558` stjerner) når det samlede **`2.058`-stjerners Mælkevejs-*TESS*-census** en **Jeffreys `95 %`-grænse på `0,0933 %` rå (`0,1811 %` effektiv; Uniform `0,1454 %` rå / `0,2821 %` eff.)** samt **`0,00366 %` (`3,66e-5`) pr. stjernedag** (`52.425,38` d). `AUDIT: 12/12 PASSED`, `external_contacts = 0`.

---

### Kort opsummering på almindeligt dansk

De normale lyseffektsmålinger fra NASA's *TESS*-rumteleskop måler en stjerne hvert `2.` minut. Det gør det næsten umuligt at skelne et ægte **sub-minut optisk laserblink (`40–80` sekunder)** fra almindelige hurtige stjerneudbrud (`flares`) eller kosmiske stråler, og alt hurtigere end `4` minutter (`>360` svingninger i døgnet) bliver foldet sammen af Nyquist-grænsen. I **Spor N15** hentede vi i stedet **`1.500` helt nye Mælkevejsstjerners `20-sekunders` ultrahurtige data** direkte fra NASA/MAST ind i arbejdshukommelsen (`20,81 GiB` i RAM, ingen tunge arkiver gemt på disken):
- Det gav **`139,22 millioner`** målinger fra det tværsnit af stjerner, vi aldrig tidligere har undersøgt på `20 s` tidsskala (`0` overlap med de `558` stjerner i Spor N7).
- Over `1.400` stress-tests viste `20-sekunders` metoden **`81,0 %`** genfinding af `40–80 s` laserblink med kun **`0,50 %`** fejl fra hurtige stjerneflares og **`0,00 %`** fra enkelt-ramme kosmiske stråler og sinusformede stjerner (hvor `2-min` metoden gav `39–100 %` fejlalarmer).
- Tværs over alle `139,22 millioner` virkelige `20 s`-målinger kom kun **`20` triggere** igennem Stage 2 (`19` hurtige blink, `0` super-Nyquist pulstog, `1` kort formørkelse). **Alle `20` blev opklaret entydigt i Stage 3** ved hjælp af NASA's egne kvalitetsflag (`Argabrightening`/`Impulsive Outlier` inden for få minutter), stjernekataloget `SIMBAD` (`2` dobbeltstjerner, aktive M-dværge), baggrundslys/bevægelseskilder på sensoren samt tjek af **`10` uafhængige ekstra *TESS*-sektorer**: **Resultat: `0` aliensignaler.**
- Sammen med Spor N7 dækker vores rene Mælkevejs-*TESS*-søgning nu **`2.058` stjerner (`147,86 millioner` målinger / `52.425` stjernedage)** med en ny øvre `95 %`-grænse på **`0,0933 %` rå (`0,1811 %` korrigeret)** — dvs. højst under 1 ud af 550 stjerner udsender sådanne sub-minut- eller megastruktur-signaler i deres observationsmåned.

---

## 1. Prospektiv Forsegling & Ultrahurtig `20 s` Mælkevejsdækning

| Kontrolelement | Verificeret Værdi |
| --- | --- |
| **Metode-lås (`METHOD_LOCK.json`)** | SHA-256 `c351a99c7f9622d0fdce9ce1eaaaf56438ea3b75d2389bcee9ba91d993fc68d8` |
| **Implementerings-lås (`IMPLEMENTATION_LOCK.json`)** | SHA-256 `dcb623f824c0abfa44c3abe1bfc7cc81a90115c828d477f670bcefbde024f9f0` (`pre_acquisition_blind_lock: true`, `2026-11-28T16:09:13.242258+00:00`) |
| **Katalog-lås (`n15_target_catalog.json`)** | SHA-256 `cd34683f3048515aa059324afd0ee9add63182eade1e27dcf0e54ec05629aa93` (`2.400` pool ud af `8.729` opdagede ikke-N7 *TESS* `fast-lc` TICs) |
| **Overlap med Spor N7 (`558` rene MW / `563` TICs)** | **`0` af `1.500`** (`156` N7-URLs frasorteret i Stage 0) |
| **Strømmet datamængde (kun RAM)** | **`22.342.878.720 B` (`20,808 GiB`)** i `4.368,36 s` (`0` rå FITS på disk) |
| **Sektor- & Hygiejnefordeling (`1.500` stjerner)** | Sektor `64–70`: `229 / 186 / 207 / 222 / 233 / 214 / 209` (`97` LMC/SMC + `296` `CROWDSAP/hygiejne` afvist før analyse) |
| **Fysiske stjerneparametre (`1.500`)** | $T_{\mathrm{eff}} = 2.821\text{–}11.404\,\mathrm{K}$ (med. `5.238 K`), $R_\star = 0{,}13\text{–}24{,}93\,R_\odot$ (med. `1,22`), $T = 3{,}67\text{–}14{,}11\,\mathrm{mag}$ (med. `8,14`), `139.216.912` `20 s` målinger (`37.241,60` stjernedage) |
| **Fysisk pulsfølsomhed** | Median $20\text{ s}$ støj `887,75 ppm`, median $10\sigma$ `40 s` blinktærskel **`6.277,35 ppm`** (`828,5 ppm` bedste), `D_tx=10 m` `10 pc` reference `4.224–4.008.357 kW` (med. `30.738 kW`) |

---

## 2. `1.400`-Forsøgs `20 s` vs. Klassisk `2-min` Benchmark

| Testmorfologi | Forsøg (`N`) | Spor N15 (`20 s`) | Klassisk `2-min` (`120 s`) | Fysisk Konklusion |
| --- | ---: | ---: | ---: | --- |
| **`F1_SUBMINUTE_LASER` (`40–80 s`)** | `400` | **`324 / 400` (`81,00 %`)** | `175 / 400` (`43,75 %`) | `20 s` næsten fordobler sub-minut genfinding |
| **`F2_SUPER_NYQUIST_PULSE_TRAIN` (`370–1.700 c/d`)** | `400` | **`180 / 400` (`45,00 %`)** | `400 / 400` (`100,0 %*`) | `*2-min` detekterer kun blind *Nyquist-aliasing* (uskillelig fra `89 %` sinus-FPR) |
| **`F3_ASYMMETRIC_OCCULTER` (`4–20 min`)** | `200` | **`22 / 200` (`11,00 %`)** | `138 / 200` (`69,00 %`) | Streng asymmetri-tærskel `|A_asym|>=0,35` undertrykker symmetriske transit |
| **`FRED_STELLAR_FLARE` (`τ = 120–400 s`) FPR** | `200` | **`1 / 200` (`0,50 %` FPR)** | `200 / 200` (`100,00 %` FPR) | **`200×`** lavere falsk-positiv rate mod stjerneflares |
| **`CR_1PX` (`1` ramme kosmisk stråle) FPR** | `100` | **`0 / 100` (`0,00 %` FPR)** | `39 / 100` (`39,00 %` FPR) | Multi-ramme `20 s`-krav eliminerer enkelt-ramme stråler `100 %` |
| **`PURE_SINUSOID` (`410–1.650 c/d`) FPR** | `100` | **`0 / 100` (`0,00 %` FPR)** | `89 / 100` (`89,00 %` FPR) | Harmonisk rigdom + fuld Nyquist eliminerer `89 %` pulsations-FPR |

---

## 3. Stage 3 Forensisk Opklaring (`139,22M` -> `20` Triggere -> `0` ETI)

| Stage 3 Veto-Kategori | Antal | Verificeret Fysisk / Instrumentel Årsag |
| --- | ---: | --- |
| **`TESS_ARGABRIGHTENING_OR_IMPULSIVE_OUTLIER_BIT64_1024`** | `5` | Rå *TESS* telemetry `QUALITY bit 64` (Argabrightening) / `bit 1024` (Impulsive Outlier) inden for `±100–480 s` (`TIC 310806059`, `TIC 31814200`, `TIC 91034347` inkl. Sek. 27 `+120s Q=1024`, `TIC 98060854`, `TIC 94014283`). |
| **`SUBMINUTE_STELLAR_FLARE_TAIL_OR_ACTIVE_HOST`** | `4` | Klassisk forlænget stjerneflare-hale (`+1..+15 min`) og/eller aktiv vært i `SIMBAD` (`TIC 25200252` `1RXS X`, `TIC 12931952` `LP 933-37 M4`, `TIC 114953216 M4`, `TIC 319652833 Em*`). |
| **`OFFCENTER_APERTURE_GLINT_OR_MOVING_SOURCE_CENTROID`** | `4` | Enkeltstående apertur-centroidehop $\Delta r_{\mathrm{MOM}} \ge 0{,}025\,\text{px}$ (`0,0307–0,0343 px`) præcis på spidsrammerne (`TIC 25132314`, `TIC 47354815`, `TIC 129143301`, `TIC 107284659`), `0` gentagelser i Stage 3. |
| **`KNOWN_ECLIPSING_BINARY`** | `2` | Bekræftede formørkende dobbeltstjerner i `SIMBAD` (`EB*`: `TIC 207603413`, `TIC 289984622`), ingen `F1`-gentagelse i Sektor `39` / `64`. |
| **`SCATTERED_LIGHT_OR_FULL_APERTURE_GLINT`** | `2` | Kraftigt baggrundslys (`TIC 9666700` $Z_{\mathrm{bkg}}=84{,}0$, `Q=16/1024`) og fuld-apertur optisk glimt (`TIC 308454245` `+295σ` med $\Sigma Z_{\mathrm{bkg}}=+8{,}4$, `d_mom=0,0049 px`, `Q=1024`, ikke-gentaget i Sektor `35`). |
| **`ISOLATED_NONREPEATING_2FRAME_COSMIC_OR_SOLAR_SYSTEM_CROSSING`** | `2` | Isoleret 1-hændelses 2-rammers eksponering (`n_rep=0`, `TIC 9787111` afkræftet i Sektor `69`, `TIC 121475795` med `SkyBoT` asteroide `2024 QU6` i feltet). |
| **`ORBIT_DOWNLINK_GAP_THERMAL_RAMP`** | `1` | Eneste `F3`-trigger (`TIC 258101273`), placeret direkte ved kanten af `18.560 s` (`5,15 t`) orbit-nedlink-gab, fraværende i Sektor `65`. |
| **Verificerede ETI-kandidater (`10` uafhængige 2.-sektortjek)** | **`0`** | **Ingen gentagende eller uforklarede smaltids-lasere, pulstog eller occultere.** |

---

## 4. Forenet `2.058`-Stjerners Bayesiansk Grænse (`0` ETI)

| Omfang | Rå / Eff. Antal (`N_eff`) | Jeffreys `f_95` | Uniform `f_95` | Bemærkning |
| --- | ---: | ---: | ---: | --- |
| **Spor N15 alene (`1.500` nye `20 s` stjerner, rå)** | `1.500,0` | **`0,1279 %`** | `0,1994 %` | Nul-overlap med Spor N7 |
| **Spor N15 alene (`1.500` nye, effektivt)** | `685,0` | **`0,2799 %`** | `0,4357 %` | Justeret for `45,67 %` 3-kanals middelfuldstændighed |
| **Forenet *TESS* Mælkevej (`N7 + N15`, rå)** | **`2.058,0`** | **`0,0933 %`** | **`0,1454 %`** | **Under `0,10 %` rå** tværs over `147,86M` målinger |
| **Forenet *TESS* Mælkevej (`N7 + N15`, effektivt)** | **`1.059,29`** | **`0,1811 %`** | **`0,2821 %`** | Forener `374,292` (N7) + `685,0` (N15) eff. stjerner |
| **Forenet Stjernedag-eksponering** | **`52.425,38 d`** | **`0,00366 %`** | **`0,00571 %`** | Pr.-stjernedag øvre duty-cycle grænse (`3,66e-5`) |

---

## 5. Leverancer, Visuel Kvalitetskontrol (`6/6`) & Reproducerbarhed

- **Visuelle figurer (`6/6` inspiceret `PASSED` i `VISUAL_REVIEW_N15.json`):** `figN15_01_1500star_hr_and_cadence_census.png`, `figN15_02_head_to_head_20s_vs_2min_benchmark.png`, `figN15_03_super_nyquist_pulse_train_showcase.png`, `figN15_04_subminute_flare_vs_laser_and_stage3.png`, `figN15_05_bayesian_f95_scaling_2058_tess.png`, `figN15_06_milky_way_blindspot_heptalogy.png`.
- **Revision & Arkiv:** `audit_n15_1500star_tess20s.py` (`/usr/bin/python3 -S`) bestod `12/12 PASSED`; fuld metadata-, resultat- og figurpakke gemt i `/home/martin/SETI_Fortsaettelse_2026-11-14/archives_n15/SETI_N15_1500STAR_TESS20S_BLINDSPOT_2026-11-28.zip`.
