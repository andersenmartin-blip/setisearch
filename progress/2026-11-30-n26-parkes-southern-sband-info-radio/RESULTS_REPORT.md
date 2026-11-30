# Spor N26 (`SPOR_N26_PARKES_SOUTHERN_SBAND_INFO_RADIO_SETI`) — Teknisk Resultatrapport

## Almindelig Dansk Opsummering

Mens den automatiske **Gaia DR4-udløser den 2. december 2026** (`task-31675`) fortsat ligger klar i baggrunden, har vi i **Spor N26** åbnet den **sydlige himmelhalvdel** med det australske **Parkes 64m radioteleskop (*Murriyang*)**. Med det har vi foretaget vores første dybe informationsbærende S-bånds-søgning (`2,7940 Hz` finspektral opløsning) mod **`25` helt urørte sydlige nabostjerner**.

For at dække både den nordlige og den sydlige himmelhalvdel gennemgås helt nye, urørte mål (`>= 600"` adskillelse fra hinanden og fra alle tidligere *N10–N25*-stjerner; faktisk mindst `7.531"` / over `2°` mellem alle mål):
- **`18` nærliggende sydlige exoplanetværter** (`3,29–12,89 pc`) med tilsammen **`39` bekræftede planeter**, bl.a. **`GJ 887`** (`3,288 pc`, `4` planeter), **`GJ 1061`** (`3,674 pc`, `3` planeter), **`Kapteyn` (`HIP24186`)** (`3,934 pc`), **`GJ 674`**, **`GJ 832`**, **`GJ 682`**, **`GJ 229`**, **`HD 20794` (`HIP15510`)** (`6,041 pc`, `4` planeter, høj `RUWE = 1,98`), **`GJ 433`**, **`GJ 367`**, **`GJ 357`**, **`AU Mic`** (`4` planeter) og **`GJ 86`** (`RUWE = 1,67`).
- **`7` astrometriske høj-`RUWE`-kandidater (`RUWE >= 1,4`)** mellem `6,10` og `19,49 pc` (i alt **`9` stjerner med `RUWE >= 1,4`** i Spor N26), bl.a. **`Delta Pavonis` (`HIP99240`, `6,10 pc`, `RUWE = 2,86`)**, **`HIP1599` (`8,61 pc`, `RUWE = 3,21`)** og **`HIP27072` (`8,91 pc`, `RUWE = 3,23`)**, hvor Gaia DR4 om få dage afklarer uopdagede ledsagere og exoplaneter.

Hver af de `150` Parkes `.h5`-skanninger (`S1–R1–S2–R2–S3–R3`, **`1,759 TiB` rå data**) blev streamet direkte i RAM via HTTP `Range` (`15,2697 GiB` overført = **`117,96×` reduktion**, nul tunge filer gemt) gennem **to nye kosmiske "Schelling-mødested"-frekvenser** på én gang:
1. **`2 × ν_HI` (`2840,8115 MHz`, vindue `2838,10–2843,57 MHz`)** — anden harmoniske tone af brintens `21 cm`-linje (`1,4204 GHz × 2`), en klassisk intergalaktisk/galaktisk fyrtårnsfrekvens i S-båndet.
2. **ITU `CH` (`3263,794 MHz`, vindue `3262,51–3265,83 MHz`)** — den beskyttede interstellare methylidin-linje (`CH`).

**Resultat i klart sprog:**
- **Ekstrem radiostilhed:** Parkes S-båndet viste rekordlav forstyrrelse: kun **`0,00831 %`** `>5σ` RFI i `2 × ν_HI` (`1.600` blokke) og **`0,00867 %`** i `CH 3264 MHz` (`1.600` blokke).
- **Blindtestet informations-SETI vs. klassisk søgning (`2.000` forsøg på `100` ægte Parkes-fliser):** Vores `4` informationsbærende kanaler (`G1–G4`) opfangede **`96,88 %`** (`G1=91,75 %`, `G2=99,75 %`, `G3=99,00 %`, `G4=97,00 %`) ved **`0,00 %` falske alarmer (`0/400`)**, hvor klassisk `1-bin` `turboSETI`-søgning fandt **`0,00 %` (`0/1.600`)**.
- **Retsmedicinsk kontrol (`0 ETI`):** Over alle **`3.200` rene blokke (`146,46 MHz` ren båndbredde)** fandt vi **`0` `ON-kun` Stage 2-kandidater (`0 ETI`)**. De `16` højeste sub-tærskel-udslag (`TAIL_..._B10`) blev efterset i rå `ABABAB`-vandfaldsbilleder: her så vi tydeligt en buet jordisk/satellit-bærebølge omkring `3262,99237 MHz` (`CH_3264`, blok `10`), som drev uafbrudt gennem både *ON*- og *OFF*-pejlingerne (`OFF` op til `63,33σ` vs. `ON = 24–41σ`) og derfor blev afvist sikkert af `OFF`-vetoet.
- **Samlet himmeldækkende `155`-stjerners `L+S`-Band Census (Nord + Syd):** Forener vi nu **Spor N22 (`100` GBT L-band) + Spor N25 (`30` GBT Nord S-band) + Spor N26 (`25` Parkes Syd S-band)**, har vi gennemlyst **`155` helt adskilte nabostjerner (`930` skanninger, `13.440` blokke, `617,3555 MHz` ren finopløsning over `5` kosmiske Schelling-vinduer: `1425 / 2295 / 2695 / 2841 / 3264 MHz`)** uden ét eneste vedvarende signal. Det sænker vores himmeldækkende `95 %`-øvre grænse til **Jeffreys $f_{95} = 1,30519\,\%$ (`Uniform 2,01799 %`)** og kun **`0,01505 %`** pr. spektral blok (`12.757,978` effektive blokke).

---

## 1. Videnskabeligt Formål og Prospektiv Blind Forsegling

Spor N26 udvider Breakthrough Listen informationsbærende radio-SETI-programmet fra Green Bank (`GBT 100m`, nordhimlen) til **Parkes 64m (*Murriyang*, Australien)** på sydhimlen. Alle metoder, tærskler og det `25`-stjerners urørte målmanifest blev kryptografisk låst forud for den fulde produktionskørsel (`METHOD_LOCK.json` og `IMPLEMENTATION_LOCK.json` forseglet **`2026-11-30T15:24:12.885774+00:00`** før produktionens afslutning **`2026-11-30T20:41:08.144793+00:00`**):

| Låst fil | SHA-256 | Låst før kørsel |
|---|---|---|
| `scripts/n26_parkes_sband_info_radio_analyzer.py` | `96a81293edfdfaeb4ab64c3508542feaf877a7caf2fbeb6d97977573a04a1e95` | Ja (`2026-11-30T15:24:12Z`) |
| `scripts/stage0_n26_build_parkes_manifest.py` | `c4da0e4bb9afcb3c71f9ab879a507a767b7f2070920bd5dbde5cad9b4a297d2d` | Ja (`2026-11-30T15:24:12Z`) |
| `inputs_n26_20261130/n26_parkes_manifest.json` | `bb34b67722f7973202afd363f3db541ef15c5342c32335952472689e2cefc8b9` | Ja (`2026-11-30T15:24:12Z`) |

---

## 2. Udvalg af `25` Urørte Sydlige Stjerner og Dobbelt S-Bånds-Arkitektur

`stage0_n26_build_parkes_manifest.py` gennemgik `36` top-prioriterede sydlige Parkes-kandidater (`A_exo=38, B_ruwe=25, C_solar=166` efter eksklusion mod alle `N10–N25` koordinater ved `600"`) og live-verificerede præcis **`25` stråle-uafhængige stjerner** (`min_beam_separation_arcsec = 7.531,22"` i Gaia DR3, `7.444,98"` i API-metadata). Alle `150` `.h5`-filer (`1,759 TiB` rå) bestod `HTTP HEAD 200`, `Accept-Ranges: bytes` og særskilte `HI2_2841` + `CH_3264` chunks (`1.048.576` fin-kanaler hver, `2,7940 Hz/bin`):

| Kohorte | Antal | Afstandsinterval (`pc`) | Nøglekandidater (`39` exoplaneter + høj-RUWE) |
|---|---|---|---|
| **Cohort A (`Exoplanetværter`)** | `18` | `3,2880 – 12,8923` | `GJ887` (`3,29 pc`, `4` pl.), `GJ1061` (`3,67 pc`, `3` pl.), `HIP24186 / Kapteyn` (`3,93 pc`), `HIP85523 / GJ 674` (`4,55 pc`), `HIP106440 / GJ 832` (`4,97 pc`), `HIP86214 / GJ 682` (`5,01 pc`, `2` pl.), `HIP29295 / GJ 229` (`5,76 pc`, `2` pl.), `HIP15510 / HD 20794` (`6,04 pc`, `4` pl., `RUWE=1,977`), `HIP102409 / AU Mic` (`9,71 pc`, `4` pl.), `HIP10138 / GJ 86` (`10,76 pc`, `RUWE=1,667`) |
| **Cohort B (`High-RUWE >= 1,4`)** | `7` | `6,0993 – 19,4867` | `HIP99240 / Delta Pav` (`6,10 pc`, `RUWE=2,856`), `HIP1599 / Zeta Tuc` (`8,61 pc`, `RUWE=3,211`), `HIP27072` (`8,91 pc`, `RUWE=3,232`), `HIP105858` (`9,26 pc`, `RUWE=2,164`), `HIP54532` (`10,78 pc`, `RUWE=1,411`), `HIP11964` (`11,55 pc`, `RUWE=2,261`), `HIP40702` (`19,49 pc`, `RUWE=1,665`) |
| **Total (Spor N26)** | **`25`** | **`3,2880 – 19,4867`** | **`18` værter / `39` planeter**, **`9` med `RUWE >= 1,4`**, `150` skanninger, `3.200` blokke (`146,46 MHz`) |

*Bemærkning om koordinathygiejne:* Under visuel inspektion af figur `fig_n26_02` blev det opdaget, at Parkes BL API-metadata for `HIP47103` (`GJ 357`) og `HIP40702` havde henholdsvis `0,0/0,0` og `-7504000,01°` i FITS-headerens `decl`-felt, hvorfor Stage 3-kataloget (`N26_25STAR_PARKES_CATALOG.csv`) og himmelkortet bruger de eksakte astrometriske **Gaia DR3-koordinater (`ra_deg_cat`, `dec_deg_cat`)** fra manifestet (`144,007485°, -21,665201°` og `124,633639°, -76,919248°`).

---

## 3. `2.000`-Forsøgs Parkes S-Bånds Benchmark (`G1–G4` vs. Klassisk `1-Bin`)

Kørt på `100` ægte, rolige Parkes S-båndsstøjfliser indsamlet direkte fra de `25` stjerner (`400` forsøg pr. klasse):

| Morfologi-klasse | Beskrivelse | Spor N26 (`4`-ch, `n=400`) | Klassisk `1-bin` (`n=400`) |
|---|---|---|---|
| `G1: GAJJAR_PLASMA_10_350HZ` | Plasma-breddet / spredt bærebølge (`10–350 Hz`) | **`91,75 %` (`367/400`)** | `0,00 %` (`0/400`) |
| `G2: FINE_CURVED_ORBITAL` | Parabolsk orbitalt buet dopplersignal (`d2 = ±24..48 bins`) | **`99,75 %` (`399/400`)** | `0,00 %` (`0/400`) |
| `G3: FINE_HARMONIC_COMB` | Finopløst harmonisk frekvenskam / informations-sidebånd | **`99,00 %` (`396/400`)** | `0,00 %` (`0/400`) |
| `G4: TEMPORAL_OOK_PACKET_BURST` | Tidsmoduleret *On-Off Keying* / digitale pakkebursts | **`97,00 %` (`388/400`)** | `0,00 %` (`0/400`) |
| **Gennemsnit (Signal-recall `4` ch)** | Effektiv vægt brugt i Bayesiansk $n_{\mathrm{eff}}$ | **`96,88 %` (`0,9688`)** | **`0,00 %` (`0/1.600`)** |
| `NULL_NOISE_FPR` | Falsk-positiv-rate på ægte Parkes-støj uden signal | **`0,00 %` (`0/400`)** | `0,00 %` (`0/400`) |

---

## 4. Produktionsresultater, Spektral Stilhed og Stage 3 Eftersyn (`0 ETI`)

- **RAM-streaming ydeevne:** `150` `_fine.h5`-skanninger (`1,759 TiB` rå) gennemstrømmet på `19.000,18 s` (`15,2697 GiB` via HTTP `Range` = **`117,96×`** reduktion, nul disk-slabs).
- **Ekstraordinær spektral stilhed:**
  - **`HI2_2841` (`2838,10–2843,57 MHz`):** `1.600` rene blokke, middelfraktion `>5σ` RFI = **`0,00831 %`** (median `0,0083 %`).
  - **`CH_3264` (`3262,51–3265,83 MHz`):** `1.600` rene blokke, middelfraktion `>5σ` RFI = **`0,00867 %`** (median `0,0085 %`).
- **Stage 2 & Stage 3 (`ZERO FORCED NEGATIVES`):**
  - Antal blokke over Stage 2 `ON`-kun-gaten: **`0`** ud af `3.200`.
  - Top **`16` sub-tærskel-haler (`4` pr. kanal)** udtrukket til `results/n26_cutouts.npz` og auditeret i `results/N26_STAGE3_FORENSIC_VETTING.csv`. I blok `10` af `CH_3264` (`3262,99237 MHz`) viste vandfaldsbilledet `TAIL_HIP11964_CH_3264_G1_B10` en kraftig buet bærebølge, der gik uafbrudt gennem både `ON` (`S1/S2/S3`) og `OFF` (`R1/R2/R3`) med `OFF`-værdi helt op til `63,328σ` (`HIP24186`), `52,303σ` (`HIP85523`) og `45,002σ` (`HIP11964`), hvorfor alle topudslag blev rent udelukket som jordisk/satellit-RFI eller sub-tærskel-støj (`0 ETI`, `external_contacts = 0`).
- **Parkes `64m` Følsomhed (`SEFD = 40 Jy`, `10σ` `EIRP`):**
  - Minimum `EIRP`: **`35,7846 GW`** (`W=1`) / **`71,5692 GW`** (`G4` pakkeburst) for nærmeste stjerne **`GJ 887`** (`3,288 pc`, `4` planeter), **`44,6870 GW`** for `GJ 1061` (`3,674 pc`) og **`51,2246 GW`** for `Kapteyn` (`3,934 pc`).
  - Median på tværs af alle `25` stjerner: **`272,708 GW`** (`W=1`) / **`545,416 GW`** (`G4`).

---

## 5. Bayesianske `95 %` Grænser: Sydhimlen & Samlet All-Sky `155`-Stjerners `L+S`-Census

| Kohorte | Råt antal ($N_{\mathrm{raw}}$) | Effektivt antal ($n_{\mathrm{eff}}$) | Uafklarede ($k$) | Jeffreys $f_{95}$ (`%`) | Uniform $f_{95}$ (`%`) |
|---|---|---|---|---|---|
| `N26_ALL_25_RAW` | `25` | `25,000` | `0` | `7,32394 %` | `10,88304 %` |
| `N26_ALL_25_EFF` | `25` | `24,220` | `0` | **`7,54831 %`** | **`11,20004 %`** |
| `N26_EXO_HOSTS_EFF` (`39` pl.) | `18` | `17,438` | `0` | `10,28769 %` | `14,99605 %` |
| `N26_HIGH_RUWE_PRE_DR4_EFF` | `9` | `8,719` | `0` | `19,26179 %` | `26,52524 %` |
| `N26_HI2_2841_BLOCKS_EFF` | `1.600` | `1.550,080` | `0` | `0,12381 %` | `0,19295 %` |
| `N26_CH_3264_BLOCKS_EFF` | `1.600` | `1.550,080` | `0` | `0,12381 %` | `0,19295 %` |
| `N26_ALL_3200_BLOCKS_EFF` | `3.200` | `3.100,160` | `0` | **`0,06193 %`** | **`0,09655 %`** |
| `CH_G1_GAJJAR` (`91,75 %`) | `25` | `22,938` | `0` | `7,94866 %` | `11,76338 %` |
| `CH_G2_DECHIRP` (`99,75 %`) | `25` | `24,938` | `0` | `7,34142 %` | `10,90777 %` |
| `CH_G3_COMB` (`99,00 %`) | `25` | `24,750` | `0` | `7,39439 %` | `10,98267 %` |
| `CH_G4_OOK_PACKET` (`97,00 %`) | `25` | `24,250` | `0` | `7,53942 %` | `11,18751 %` |
| **`COMBINED_SBAND_NS_55STAR_EFF`** (`N25+N26`) | `55` | `53,395` | `0` | **`3,51702 %`** | **`5,35846 %`** |
| **`COMBINED_ALLSKY_LS_155STAR_RAW`** (`N22+N25+N26`) | `155` | `155,000` | `0` | `1,22956 %` | `1,90202 %` |
| **`COMBINED_ALLSKY_LS_155STAR_EFF`** (`N22+N25+N26`) | `155` | `145,948` | `0` | **`1,30519 %`** | **`2,01799 %`** |
| **`COMBINED_ALLSKY_LS_13440_BLOCKS_EFF`** (`N22+N25+N26`) | `13.440` | `12.757,978` | `0` | **`0,01505 %`** | **`0,02348 %`** |

---

## 6. Visuelle Figurer (`6/6` inspiceret og godkendt i `results/VISUAL_REVIEW_N26.json`)

1. `figures/fig_n26_01_parkes_benchmark_vs_classical.png` — `2.000`-forsøgs `4`-kanals Parkes S-bånds benchmark (`96,88 %`) vs. klassisk `1-bin` (`0,00 %`), `0,00 %` Null FPR.
2. `figures/fig_n26_02_allsky_155_and_parkes_eirp.png` — Himmeldækkende `155`-stjerners `L+S` kort (Nord GBT + Syd Parkes) samt Parkes `64m` `EIRP`-følsomhed (`35,78 GW` ved `GJ 887`).
3. `figures/fig_n26_03_hi2_vs_ch_rfi_and_scores.png` — Sammenligning af `>5σ` RFI mellem `2 × ν_HI` (`2841 MHz`) og `CH` (`3264 MHz`) (`1.600+1.600` blokke) samt `4`-kanals `ON` vs. `OFF`-fordelinger.
4. `figures/fig_n26_04_flagship_parkes_waterfalls.png` — Retsmedicinske `ABABAB` (`S1–R3`) vandfald af `GJ 1061`, `HIP11964_CH_3264_G1_B10` (kontinuert ON+OFF-drivende jord-RFI) og indlejret reference.
5. `figures/fig_n26_05_bayesian_f95_and_5window_frontier.png` — Bayesianske `95 %`-øvre grænser og den samlede `5`-vinduers Schelling-dækning (`1425 / 2295 / 2695 / 2841 / 3264 MHz`, `617,4 MHz`).
6. `figures/fig_n26_06_planted_vs_empirical_vetting.png` — `2D`-beslutningsgrænser for `G2 vs. G4` og `G1 vs. G3` mellem `3.200` empiriske Parkes-blokke og `1.600` indlejrede signalskud.

---

## 7. Verification Ledger

`N26_PARKES_SOUTHERN_SBAND_AUDIT: 12/12 PASSED` (`/usr/bin/python3 -S scripts/audit_n26_parkes_southern_sband.py`, inklusive ikke-rekursiv regression af Spor N25 `N25_01..N25_09, N25_11`).
