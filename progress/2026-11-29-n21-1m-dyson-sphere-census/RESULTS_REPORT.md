# Spor N21 — Teknisk Resultatrapport: Million-Skala Mælkevejssøgning efter Dyson-Sfærer & Infrarød Spildvarme (`957.989` *Gaia DR3 RVS*-Stjerner $\rightarrow$ `948.750` Matchet med *2MASS + AllWISE*, Krydset med All-Sky Radiodata)

**Dato (UTC):** `2026-11-29`  
**Kampagne-ID:** `SPOR_N21_1M_MILKY_WAY_DYSON_SPHERE_AND_RADIO_CENSUS`  
**Auditstatus:** `N21_1M_DYSON_CENSUS_AUDIT: 12/12 PASSED` (`/usr/bin/python3 -S`)  
**Verificerede ETI-fund:** **`0`** (tværs over **`948.750`** matchede *Gaia+2MASS+AllWISE*-stjerner & **`202.219`** rene hovedseriestjerner; `2` ærligt uafklarede, radio-stille, *Legacy DR10*-ublandede `F`-stjerner flagget til *JWST/ALMA*-opfølgning; `external_contacts == 0`).

---

## Almindelig Dansk Opsummering (Uden Fagsprog)

Efter at have færdigscannet samtlige knap 1 million stjerner fra rumteleskopet *Gaia* efter lasersignaler, valgte vi i **Spor N21** at bruge de samme stjerner til at lede efter noget endnu sværere for en civilisation at skjule: **spildvarme fra kæmpe energihøst-strukturer ("Dyson-sværme")**. Hvor en laser kun ses, hvis nogen sigter mod Jorden, lyser overskudsvarme i det infrarøde lys ud i *alle* retninger.

- **Næsten én million stjerner krydstjekket i 10 bølgelængder:** Vi koblede alle **`957.989`** stjerner fra vores *Gaia*-katalog sammen med infrarøde målinger fra *2MASS* og NASA's rumteleskop *WISE*. Vi fik et rent match på **`948.750` stjerner (`99,04 %`)**, hvoraf **`469.778`** bestod alle tekniske kvalitetskrav og **`202.219`** var rene, velforståede hovedseriestjerner ligesom vores Sol.
- **Kun `14` alarmer — og `12` af dem blev opklaret med det samme:** Ud af de `202.219` rene stjerner udløste kun **`14`** vores strenge Dyson-alarm:
  - **`9`** viste sig at være unge stjerner, som stadig er omgivet af deres naturlige fødselssky af støv og gas (bl.a. i *Orion*-området).
  - **`1`** var den berømte unge exoplanet-stjerne **`PDS 70`**, hvor astronomer allerede har taget direkte billeder af nyfødte planeter i en støvskive.
  - **`2`** afslørede vores dybe billedtjek fra *Legacy Survey DR10* som **baggrundsgalakser**, der tilfældigvis lå lige bag stjernen i *WISE*-kikkertens bredere synsfelt.
- **To helt rene, uafklarede stjerner tilbage (kræver *JWST* eller *ALMA*):** De sidste **`2`** stjerner (`Gaia DR3 5403198948634826752` og `Gaia DR3 2865304731933162624`, begge lidt varmere end Solen ca. `2.500–2.560` lysår væk) viste sig ved levende efterforskning at være helt isolerede på dybe billeder, stabile i 10 års *NEOWISE*-overvågning og tavse i radiobølger. De har kold infrarød overskudsvarme (~`105–108 K`, svarende til `~8 %` af stjernens lys). I tråd med projektets ærlighedsprincip (**nul tvungne afvisninger**) tvinger vi dem ikke væk, men noterer dem ærligt som **uafklarede høj-prioritets mål**, der kræver skarpere opløsning med *James Webb* (*JWST*) eller *ALMA* for at skelne en usædvanlig kold støvskive fra en fjern, skjult galakse — eller noget mere eksotisk.
- **Hvad med de `522` kendte exoplanet-stjerner og vores eget solnaboskab?** Ingen sol-lignende `G`-stjerner (`86.793` stjerner), ingen `K`- eller `M`-dværge og **ingen stjerner inden for `500 pc` (~`1.630` lysår; `138.521` stjerner)** stod tilbage som uafklarede kandidater. Alle `522` undersøgte exoplanet-værter (undtagen den allerede kendte protoplanet-stjerne `PDS 70`) var fri for Dyson-spildvarme og blev samtidig tjekket i radiokort (*RACS* og *VLASS 3 GHz*).
- **Statistisk grænse (`95 %` sikkerhed):** På vores egne sol-lignende `G`-stjerner (`86.793` stk.) er forekomsten af kraftige Dyson-sværme (`>= 5 %` af stjernens lys) nu bevist til at være **under `0,00223 %` (`< 1 ud af 44.000` stjerner)** — og set over hele prøven (`202.219` rene hovedseriestjerner / `948.750` *AllWISE*-matchede, inkl. ærligt indregnet de `2` uafklarede stjerner) ligger grænsen på **`0,00276 %`** / **`0,00059 %`**.

---

## 1. Datamatchning, Egenbevægelse & Kontrolstjerner (`957.989` $\rightarrow$ `948.750`)

Fra det komplette *Gaia DR3 RVS*-katalog (`N16 + N17 + N19 + N20 = 957.989` unikke stjerner; manifest SHA-256 `69054090f806da643ef921fdbb17ab3273b3a758da8c46992353dbb7b7553e5f`) blev alle 10 fotometriske bånd (`Gaia BP, G, RP + 2MASS J, H, K + AllWISE W1, W2, W3, W4`) strømmet i RAM via *NOIRLab Data Lab* samt *ARI Gaia DR3* høj-egenbevægelsesgenopfangning:

| Størrelse / Trin | Antal / Måling | Kommentar |
| :--- | ---: | :--- |
| **Input fra komplet *Gaia DR3 RVS* (`N16–N20`)** | **`957.989`** | `192` blokke á `5.000`; `26` overlap m. N1B DDF (`260` stj.) |
| **Phase A: Direkte *NOIRLab* `x1p5` match** | `946.004` | `4` tråde i `2.199,7 s` (`~430` stjerner/s) |
| **Phase B1: *ARI* `allwise_best_neighbour` (`PM` opfangst)** | `+2.727` | Ud af `11.985` umatch.; spatial boks-opslag |
| **Phase B2: *NASA Exoplanet* PM-tilbageskrivning (`2016->2010`)** | `+19` | Bringer exoplanetværts-dækningen op på **`522 / 523`** |
| **Samlet *Gaia+2MASS+AllWISE* match** | **`948.750 (99,036 %)`** | Samlet produktions-kørselstid: `2.795,29 s` (`0` bulkfiler) |
| **Bestået streng 10-bånds hygiejne (`PASS_HYGIENE`)** | **`469.778`** | `cc_flags="000..."`, `ext_flg=0`, `nb<=2`, `na=0`, `w3rchi2<3`, `ruwe<1,4` |
| **Primær ren Hovedserie (`PRIMARY_MS_CLEAN`)** | **`202.219`** | Hovedserie i CMD, `\|b\| >= 5 deg`, `A_G <= 1,0` |
| **Rene Kæmpestjerner (`GIANTS_CLEAN`)** | **`223.498`** | Separat empirisk farve-lokus i `(BP-RP)_0` |
| **Pre-kandidater m. fuld 10-bånds SED-tilpasning** | **`1.041`** | Plus alle `522` exoplanetværter & `7/7` *Hephaistos II* |
| **Strenge Stage 2 Dyson-triggere** | **`14` (`0,0069 %`)** | `E>=1,0`, `Z>=8,0`, `d_chi2>=25`, `100<=T_ds<=700K`, `gamma>=0,02` |

![All-Sky & CMD](figures/fig1_n21_1m_dyson_allsky_and_cmd.png)

### Prospektive Blinde Låse (`sealed_utc == locked_utc`)
- **`sealed_utc == locked_utc`:** `2026-11-29T16:43:03.885637+00:00`
- **`n21_dyson_sphere_analyzer.py` SHA-256:** `fdcb4921990d5a1d4656c3cefd6c9e073ac7f19959992ec3a3529d401af17a5e`
- **`METHOD_LOCK.json` SHA-256:** `ea85d3bd0b830d358b870485bf3c3c7de6363b883385efb9096c0e944be69cbe`
- **`n21_master_manifest.json` SHA-256:** `69054090f806da643ef921fdbb17ab3273b3a758da8c46992353dbb7b7553e5f`

---

## 2. *Project Hephaistos II* (`A–G`) Kontrol-Ankring & `3.000`-Forsøgs Real-Data Benchmark

Alle 7 *Project Hephaistos II*-M-dværge (`A–G`, Suazo et al. 2024) blev hentet live og tilpasset mod Spor N21's hovedserie-lokus:
- **Strenge Stage 2-triggere (`5/7` = `A–E`):** `A` ($\Delta\chi^2=272{,}01$, $\gamma=0{,}1046$, $Z=25{,}34$), `B` ($\Delta\chi^2=115{,}22$, $\gamma=0{,}0749$, $Z=28{,}45$), `C` ($\Delta\chi^2=95{,}40$, $\gamma=0{,}1719$, $Z=25{,}93$), `D` ($\Delta\chi^2=93{,}37$, $\gamma=0{,}1650$, $Z=25{,}15$), `E` ($\Delta\chi^2=74{,}10$, $\gamma=0{,}0710$, $Z=19{,}48$).
- **Fysisk SED-genfinding (`7/7` med $\Delta\chi^2 \ge 20{,}0$, $\gamma \ge 0{,}036$):** `F` ($\Delta\chi^2=23{,}85$, $\gamma=0{,}0362$, $Z=4{,}28$) og `G` ($\Delta\chi^2=20{,}25$, $\gamma=0{,}0512$, $Z=5{,}69$) genfindes i nøje overensstemmelse med Spor N1A.

![Color Excess & SEDs](figures/fig2_n21_color_excess_and_hephaistos.png)

### `3.000`-Forsøgs Real-Data Injektions-Benchmark (`RNG 2026112921`)
| Klasse / Kontrol | Polaritet | Forsøg | N21 Fuld Pipeline | Kun Farveoverskud | Fysisk Konklusion |
| :--- | :---: | ---: | ---: | ---: | :--- |
| **`DYSON_GAMMA_0P01`** | Positiv | `450` | `0/450 (0,00 %)` | `283/450 (62,89 %)` | Under $\Delta\chi^2 \ge 25$ & $\gamma \ge 0{,}02$ |
| **`DYSON_GAMMA_0P05`** | Positiv | `600` | **`595/600 (99,17 %)`** | `595/600 (99,17 %)` | Nær-komplet genfinding fra `5 %` dækning |
| **`DYSON_GAMMA_0P15`** | Positiv | `600` | **`600/600 (100,00 %)`** | `600/600 (100,00 %)` | Fuldstændig detektion (`150–500 K`) |
| **`DYSON_GAMMA_0P30`** | Positiv | `600` | **`600/600 (100,00 %)`** | `600/600 (100,00 %)` | Fuldstændig detektion (`150–500 K`) |
| **`NULL_PHOTOSPHERE`** | Negativ | `250` | **`0/250 (0,00 %)`** | `0/250 (0,00 %)` | `0 %` støj-FPR på rene fotosfærer |
| **`W3_SPIKE_ARTIFACT`** | Negativ | `250` | **`0/250 (0,00 %)`** | `0/250 (0,00 %)` | Hygiejneporte blokerer `100 %` spikes |
| **`REDDENED_NO_EXCESS`** | Negativ | `250` | **`0/250 (0,00 %)`** | `0/250 (0,00 %)` | Støvekstinktions-port blokerer `100 %` |

![3000-Trial Benchmark](figures/fig3_n21_benchmark_3000_trials.png)

---

## 3. Stage 3 Live Multi-Arkiv & Radiovetting (`14` Stage 2-Triggere + `15` Sub-Gate Haler)

Alle `14` Stage 2-triggere samt de `15` nærmeste hovedserie-haler under alarmgrænsen (`29` mål i alt) blev efterforsket live mod *NOIRLab Legacy DR10 Tractor*, *ARI Gaia DR3* (`10"` naboer + `astrophysical_parameters`), *Harvard SIMBAD*, *IRSA NEOWISE-R* (`10`-års enkelteksp.) samt *CASDA RACS* (`888/1367,5 MHz`) og *VLASS 1.2* (`3 GHz`) FITS-udsnit:

| Stage 2 Dom (`14` Triggere i alt) | Antal | Eksempler & Bevisgrundlag (`ZERO FORCED NEGATIVES`) |
| :--- | ---: | :--- |
| **`KNOWN_YSO_EMISSION_OR_YOUNG_STAR`** | **`9`** | `IRAS 02528+4350` (`pA?`), `IRAS 04171+2756` (`TT*`), `IRAS 05117-0142` (`Y*O`, `TTauri` $\text{H}\alpha=-0{,}519$), `TYC 114-2239-1` (`Or*`), `IRAS 05256+0125` (`Y*O`), `Kiso A-0904 52` (`TT*`, $\text{H}\alpha=-0{,}771$), `TYC 5360-573-1` (`NEOWISE ptp=0,282 mag`), `V* BH Ori` (`Or*`), `UCAC4 496-013474` (`Y*O`, `NEOWISE ptp=0,300 mag`) |
| **`KNOWN_EXOPLANET_PROTOPLANET_DISK_HOST`** | **`1`** | `Gaia DR3 6110141563309613056` = **`PDS 70`** (`CD-40 8434`, `TT*`, `112,39 pc`, `NEOWISE ptp=0,875 mag`, direkte afbildede protoplaneter) |
| **`EXTENDED_BACKGROUND_GALAXY_IN_WISE_PSF`** | **`2`** | `3213010956206021248` (`dr10_ext=1` @ `6,94"`, `w3_ratio=0,744`) & `995221442350407168` (`dr10_ext=1` @ `1,75"`, `w3_ratio=9,722`) |
| **`UNRESOLVED_ISOLATED_IR_EXCESS_NEEDS_JWST_ALMA`** | **`2`** | Se detaljetabel herunder (**ærligt uafklarede til *JWST/ALMA***) |

- **Top-15 Sub-Gate Haler (`15/15` opklaret):** `11` viste sig at være svage støvskive-/fotosfæriske haler (`gamma < 0,02`), `1` var en ung *SIMBAD* `Y*O`-stjerne (`3220681527278197888`), og **`3` havde tydelig *RACS/VLASS*-radiodetektion** (`3565232874734100352` ved **`VLASS 19,72σ` + `RACS 4,595 mJy`**, `6817214057784409344` ved `RACS 1,83 mJy`, og `5735083986561044864` ved `RACS 1,646 mJy`).

### De `2` Ærligt Uafklarede Isolerede `F`-Stjerner (`JWST/ALMA`-Opfølgning)
| Gaia DR3 `source_id` | Afstand [`pc`] | $T_{\mathrm{eff}}$ [`K`] / Alder | $(W1-W3)_0$ / $Z$ | $T_{\mathrm{DS}}$ [`K`] / $\gamma$ / $\Delta\chi^2$ | *DR10* Naboer / *Gaia* `<=10"` | *NEOWISE-R* (`10` år) | Radio (*VLASS* / *RACS*) |
| :--- | ---: | :--- | ---: | :--- | :--- | :--- | :--- |
| **`5403198948634826752`** | `771,92` | `6.775 K` (`F`), $\log g=4{,}90$ | `1,411` / `13,41` | `107,5 K` / `0,0803` / `69,83` | `DR10=Ja`: `0` naboer / `0` gal. / `0` Gaia | `312` eksp., `ptp=0,064` | `2,77σ` (`0` *RACS*) |
| **`2865304731933162624`** | `784,02` | `6.156,5 K` (`F`), **`7,99 Gyr`** | `1,130` / `9,90` | `105,3 K` / `0,0814` / `42,76` | `DR10=Ja`: `0` naboer / `0` gal. / `0` Gaia | `304` eksp., `ptp=0,076` | `2,47σ` (`0` *RACS*) |

Begge har svag `W4` (`SNR = 2,8` & `2,4`), intet *SIMBAD*-opslag og flad `10`-års *NEOWISE*-lyskurve; *JWST MIRI* eller *ALMA* behøves for at adskille koldt eksotisk støv fra en sub-buesekund støvskjult baggrundsgalakse lige bag stjernen.

![Stage 3 Cutout Gallery](figures/fig4_n21_stage3_forensic_gallery.png)

---

## 4. Stratificerede Bayesianske Prævalensgrænser & `522` Exoplanet-Værter i Radio

Alle øvre `95 %`-grænser er beregnet eksakt via $\mathrm{Beta}(k + 0{,}5,\, N_{\mathrm{eff}} - k + 0{,}5)$ (Jeffreys) med benchmark-effektivitet `0,9917` ($\gamma \ge 0{,}05$):

| Population / Stratum | Antal Stjerner ($N$) | $N_{\mathrm{eff}}$ | Uafklarede ($k$) | Jeffreys `f_95` (eff.) | Uniform `f_95` (eff.) | Median $\gamma_{5\sigma}(300\,\mathrm{K})$ |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| **Alle *AllWISE*-matchede** | **`948.750`** | `940.875,4` | `2` | **`0,00059 %`** | `0,00067 %` | `0,00098` |
| **Bestået 10-bånds hygiejne** | **`469.778`** | `465.878,8` | `2` | **`0,00119 %`** | `0,00135 %` | `0,00095` |
| **Primær Ren Hovedserie** | **`202.219`** | `200.540,6` | `2` | **`0,00276 %`** | `0,00314 %` | `0,00078` |
| **Rene Kæmpestjerner** | **`223.498`** | `221.643,0` | **`0`** | **`0,00087 %`** | `0,00135 %` | `0,00102` |
| **MS `d <= 500 pc`** | **`138.521`** | `137.371,3` | **`0`** | **`0,00140 %`** | `0,00218 %` | `0,00073` |
| **MS `d <= 250 pc`** | **`51.416`** | `50.989,3` | **`0`** | **`0,00377 %`** | `0,00587 %` | `0,00077` |
| **MS `d <= 100 pc`** | **`7.714`** | `7.650,0` | **`0`** | **`0,02510 %`** | `0,03915 %` | `0,00145` |
| **MS `d <= 50 pc`** | **`1.892`** | `1.876,3` | **`0`** | **`0,10230 %`** | `0,15945 %` | `0,00180` |
| **MS `d <= 25 pc`** | **`125`** | `124,0` | **`0`** | **`1,53442 %`** | `2,36880 %` | `0,00180` |
| **Sol-lignende `G`-stjerner** | **`86.793`** | `86.072,6` | **`0`** | **`0,00223 %`** | `0,00348 %` | `0,00084` |
| **`F`-stjerner** | **`78.552`** | `77.900,0` | `2` | **`0,00711 %`** | `0,00808 %` | `0,00059` |
| **`K`-stjerner** | **`20.529`** | `20.358,6` | **`0`** | **`0,00943 %`** | `0,01471 %` | `0,00121` |
| **`M`-dværge** | **`5.091`** | `5.048,7` | **`0`** | **`0,03803 %`** | `0,05931 %` | `0,00176` |
| **Bekræftede Exoplanet-værter** | **`522`** | `517,7` | **`0`** (`PDS 70`=YSO) | **`0,37017 %`** | `0,57592 %` | `0,00074` |

### *NASA Exoplanet Archive* (`522` Værter) + All-Sky Radio (*CASDA RACS* & *VLASS*)
- Tværs over alle `522` matchede exoplanetværter udløste kun **`PDS 70`** (`d = 112,39 pc`, kendt protoplanet-skive) vores IR-port. Alle øvrige var radio- og IR-stille på nær `7` *RACS*-kilder (primært kendte aktive stjerner som `GJ 896 A` ved **`VLASS 6,23σ` / `RACS 3,77 mJy`** samt tilfældige feltkilder som `Kepler-1513` @ `12,35"`, `334,1 mJy`) og `2` `>= 4σ` *VLASS*-punkter blandt `57` prioriterede *VLASS*-værter.

![Stratified Limits & Exoplanets](figures/fig5_n21_stratified_f95_and_exoplanets.png)

---

## 5. Historisk Skalering (`3.649×` Flere Stjerner end `N1B`)

Fra `260` stjerner i `N1B` (`0,7427 %`) $\rightarrow$ `1.083` i `N5` (`0,1772 %`) skalerer **Spor N21** nu Dyson-søgningen til **`202.219` rene hovedseriestjerner (`f_95 = 0,00276 %`)** og **`948.750` *AllWISE*-matchede Mælkevejsstjerner (`f_95 = 0,00059 %`)** — over **`3.649×`** større stikprøve.

![Historic Progression](figures/fig6_n21_historic_dyson_progression.png)

---

## 6. Artefakter & Verifikation

- **Workspace:** `analysis_workspace/work_n21_20261129_1m_dyson_sphere_census/` (`scripts/`, `results/`, `figures/`)
- **Git-spejl:** `setisearch/progress/2026-11-29-n21-1m-dyson-sphere-census/`
- **Komprimeret arkiv:** `archives_n21/SETI_N21_1M_DYSON_SPHERE_CENSUS_2026-11-29.zip`
- **4 byte-identiske rapporter:** `WS21/RESULTS_REPORT.md`, `GIT21/RESULTS_REPORT.md`, `setisearch/docs/N21_1M_DYSON_SPHERE_CENSUS_REPORT.md`, `reports/N21_1M_DYSON_SPHERE_CENSUS_REPORT.md`
- **12-punkts ren-stdlib audit (`/usr/bin/python3 -S`):** `N21_1M_DYSON_CENSUS_AUDIT: 12/12 PASSED` (inkl. ikke-rekursiv `N21_12` regressionstest af Spor N20).
