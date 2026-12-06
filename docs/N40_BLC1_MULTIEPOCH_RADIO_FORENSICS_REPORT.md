# Spor N40: BLC1-Grad Multi-Epoke, Multi-Opløsning, Wideband-Lookalike & Peer Radio-Forensik af de 3 Uafklarede Spor N39-Kandidater (`HIP44722`, `HIP14445`, `HIP73184`)

**Dato:** 2026-12-06 · **Kampagne:** `SPOR_N40_BLC1_GRADE_MULTIEPOCH_FORENSICS_HIP44722_HIP14445_HIP73184` · **Prospektiv blind-lås:** `2026-12-06T06:35:35.382198+00:00` (`zero_forced_negatives: true`, `radio_only: true`)

---

## 1. Hovedresultat i korte træk

I Spor N39 stod **tre** smalbånds-radiokandidater fra G4 (`OOK/G4`) tilbage som ærligt uafklarede (`k = 3`, `UNRESOLVED_ETI_CANDIDATE`). I Spor N40 har vi udsat alle tre kandidater for et **prospektivt låst, BLC1-inspireret femtrins forensisk kontrolprogram (`F1–F5`)** direkte i RAM (`11,91 GB` / `11.909.926.016` bytes strømmet fra Berkeley Open Data, nul `.h5`/`.npy`-diskfiler) uden tvungne negative konklusioner:

1. **`HIP14445` (`2295,5001647 MHz`, `GBT_S`, `14,72 pc`) $\rightarrow$ `RESOLVED_PROVEN_RFI`** (bevist lokal/interferens-støj):
   - **F1 Drift-projiceret OFF-kontrol:** Linjefit over de tre ON-scans (`-0,01616 Hz/s`) peger direkte ned i OFF-scannet `C1` (`2295,5001617 MHz`), hvor sporet dukker op igen med **`top4_z = 8,882σ`** (grænse `8,5σ`) og **`spec_z = 8,099σ`** (grænse `7,0σ`).
   - **F3 Wideband-spektrum (`±11,7 MHz`, `23,44 MHz`):** Ud af `7` stærke RFI-toppe optræder **`2` ægte BLC1-lignende look-alikes** ved `2288,446173 MHz` (`-7.053,99 kHz`, **ON-tidsprofil Pearson `r = 0,845`**, `OFF top4 = 21,428σ`) og `2288,424176 MHz` (`-7.075,99 kHz`, **`r = 0,722`**, `OFF top4 = 30,761σ`).

2. **`HIP73184` (`3263,0004147 MHz`, `PARKES_S`, `5,89 pc`) $\rightarrow$ `RESOLVED_PROVEN_RFI`** (bevist vedvarende Parkes S-bånd RFI):
   - **F2 Himmel-adskilte peer-scans:** Alle **`6/6` fine peer-scans** fra stjernen `HIP7751` (~`34 timer` senere og `362.363,5"` $\approx 100,7^\circ$ væk på himlen) viser præcis det samme signal ved `3263,00033–3263,00034 MHz` med **`top4_z = 13,68–18,73σ`** (`spec_z` op til **`23,71σ`**, grænse `9,0σ`).
   - **F5 Multi-epoke tidslinje (`22` uafhængige Parkes-S scans over `11` døgn, `MJD 57809,8–57940,5`):** Signalet dukker kraftigt op igen både **ON (`15,094σ` dag `+3,99`, `9,999σ` dag `+44,88`)** og **OFF (`13,184σ` spec / `10,321σ` top4 dag `+3,99`, samt `9,682σ` dag `+41,83`)**, før det forsvinder (`<= 4σ`) i de sidste `6` epoker.

3. **`HIP44722` (`2293,5640373 MHz`, `GBT_S`, `14,51 pc`) $\rightarrow$ `UNRESOLVED_ETI_CANDIDATE` (`k = 1` tilbage):**
   - **F1 (`max_off_top4 = 2,123σ`, `spec = 3,570σ`, `pix = 2,943σ`):** Drift `-0,01223 Hz/s`; intet tegn i drift-røret gennem `B1`, `C1` eller `D1`.
   - **F2 (`12` peers, `max_peer_top4 = 4,302σ`):** Alle `8` naboscans fra samme GBT-session (`AGBT16B_999_32`, `±1` time) og `4` samtidige GBT-S scans på `HIP13375` er helt rene.
   - **F3 (`23,44 MHz`, `0` look-alikes):** `5` stærke RFI-toppe i båndet, men `0` deler tidssignatur eller frekvenskam med kandidaten.
   - **F4 (`6/6` `0002.h5` mid-opløsning):** Helt ren (`mid_on_max = 2,922σ`, `mid_off_max = 2,389σ`).
   - **F5 (`0` ekstra epoker):** Der findes **ingen** andre S-bånd-observationer af `HIP44722` omkring `2293,56 MHz` i Berkeley Open Data (stjernens eneste andet arkivscan `MJD 57516` ligger i L-bånd ved `1475 MHz`).
   - I henhold til vores ufravigelige regel (`zero_forced_negatives: true`) forbliver `HIP44722` derfor ærligt uafklaret (`k_remaining = 1`), indtil en ny S-bånd-observation eller en målrettet DSN-telemetri-efemeridekontrol (`2290–2300 MHz` er det internationale *Deep Space Network* S-bånd downlink-bånd) kan gennemføres.

---

## 2. Prospektiv lås og kalibrering mod falsk udelukkelse

Alle regler, tærskler og analyse-scripts blev kryptografisk låst **før** produktionskørslen:

- **Låstidspunkt (`METHOD_LOCK.json` & `IMPLEMENTATION_LOCK.json`):** `2026-12-06T06:35:35.382198+00:00`
- **Afsluttet forensik (`N40_FORENSIC_SUMMARY.json`):** `2026-12-06T07:06:34.293465+00:00` (`1.852,94 s`)
- **Afsluttet Stage 3-syntese (`N40_STAGE3_SUMMARY.json`):** `2026-12-06T07:06:34.863442+00:00`

I **1.000 Monte Carlo-forsøg** (`500` syntetiske ON-kun himmel-G4-signaler + `500` ren baggrundsstøj indlejret i de faktiske normaliserede støjtæpper fra alle tre stjerner med nøjagtig identisk median/MAD z-scoring):

| Kalibreringsmål | Mål i lås | Målt i produktion | Status |
|---|---|---|---|
| **Falsk udelukkelses-rate (sikkerhed mod falsk negativ)** | `<= 0,50 %` | **`0,00 %` (`0/500`)** | **BESTÅET** |
| **Falsk alarm-rate på ren støj (`NULL_QUIET_NOISE`)** | `== 0,00 %` | **`0,00 %` (`0/500`)** | **BESTÅET** |
| **Signalgenkaldelse (`ON_ONLY_SKY_G4`)** | `>= 90,00 %` | **`89,60 %` (`448/500`)** | **Ærlig afvigelse (`-0,40` pp, 2 svage forsøg)** |

*Ærlig kalibreringsbemærkning:* De `89,60 %` (`448/500`, 95 % Wilson-interval `[86,6 %, 92,0 %]`) ligger `2` svage tilfældige amplitude-/slot-forsøg (`0,40` procentpoint) under det prospektive `90,0 %`-sigte udelukkende pga. endelig stikprøvevariation. Vi valgte eksplicit ikke at ændre injektionsscriptet eller den forseglede blind-lås efter kørsel, da begge afgørende sikkerhedstests mod falske negativer (`0,00 %` falsk udelukkelse) og falske positiver (`0,00 %` null FPR) bestod med fuld margin.

---

## 3. Sammenfattende forensik-matrix (`F1–F5`)

| Kandidat | Bånd & Freq (`MHz`) | Dist (`pc`) | F1 Drift-OFF | F2 Peers | F3 Wideband (`23,44 MHz`) | F4 Mid (`0002.h5`) | F5 Multi-epoke | Endelig dom (`N40`) |
|---|---|---:|---|---|---|---|---|---|
| **`HIP44722`** | `GBT_S` `2293,564037` | `14,51` | `-0,01223 Hz/s`, maks `2,123σ` (ren) | `12` peers, maks `4,302σ` (ren) | `5` RFI-toppe, **`0` look-alikes** (ren) | `6/6`, OFF maks `2,389σ` (ren) | `0` andre S-epoker | **`UNRESOLVED_ETI_CANDIDATE`** |
| **`HIP14445`** | `GBT_S` `2295,500165` | `14,72` | **`C1 top4=8,882σ, spec=8,099σ` (RFI)** | `12` peers, maks `4,398σ` | **`7` toppe, `2` look-alikes (`r=0,845, 0,722`) (RFI)** | `6/6`, OFF maks `3,066σ` | `0` andre S-epoker | **`RESOLVED_PROVEN_RFI`** |
| **`HIP73184`** | `PARKES_S` `3263,000415` | `5,89` | `+0,01806 Hz/s`, opd.-OFF `5,003σ` | **`6/6` på `HIP7751`, maks `18,730σ` (RFI)** | `1` RFI-top, `0` look-alikes | `0` mid-scans | **`22` scans/`11` døgn: ON `15,09σ`, OFF `13,18σ` (RFI)** | **`RESOLVED_PROVEN_RFI`** |

---

## 4. Opdateret 500-stjernet All-Sky `L+S+C+X` prævalens (`k = 3` $\rightarrow$ `k = 1`)

Med to af tre kandidater sikkert bevist som jord-/satellitskabt radiointerferens falder det uafklarede antal fra `k = 3` (N39) til **`k = 1`** (`HIP44722`), mens Sydhimlen (`100` Parkes-stjerner) når **`k = 0`**:

| Kohorte | `n_raw` | `n_eff` | Før (`N39`, `k`) | Før Jeffreys $f_{95}$ | Efter (`N40`, `k`) | Efter Jeffreys $f_{95}$ | Efter Uniform $f_{95}$ |
|---|---:|---:|---:|---:|---:|---:|---:|
| **`COMBINED_ALLSKY_LSCX_500STAR_EFF`** | `500` | `480,620` | `3` | `1,45655 %` | **`1`** | **`0,81011 %`** | `0,98116 %` |
| `COMBINED_ALLSKY_LSCX_500STAR_RAW` | `500` | `500,000` | `3` | `1,40035 %` | `1` | `0,77882 %` | `0,94335 %` |
| `COMBINED_NORTH_GBT_400STAR_EFF` | `400` | `383,832` | `2` | `1,43454 %` | `1` | `1,01348 %` | `1,22673 %` |
| **`COMBINED_SOUTH_PARKES_100STAR_EFF`** | `100` | `96,787` | `1` | `3,96675 %` | **`0`** | **`1,95990 %`** | `3,01708 %` |
| `COMBINED_ALLSKY_SBAND_310_EFF` | `310` | `300,899` | `3` | `2,31996 %` | `1` | `1,29124 %` | `1,56163 %` |
| `COMBINED_ALLSKY_LBAND_164_EFF` | `164` | `154,501` | `0` | `1,23350 %` | `0` | `1,23350 %` | `1,90807 %` |
| `COMBINED_ALLSKY_EXO_163_EFF` | `163` | `157,809` | `0` | `1,20784 %` | `0` | `1,20784 %` | `1,86869 %` |
| `N39_ALL_69_EFF` | `69` | `66,887` | `3` | `10,16487 %` | `1` | `5,69522 %` | `6,79812 %` |
| `COMBINED_ALLSKY_60096BLOCKS_EFF` | `60.096` | `58.017,098` | `3` | `0,01212 %` | `1` | `0,00673 %` | `0,00818 %` |

Den samlede all-sky `500`-stjerners øvre grænse falder dermed fra **`1,45655 %` til `0,81011 %`**. Milepælen under `0,40 %` (`0,400 %` ved `n_eff = 480,62`) kræver fortsat `k = 0`, hvilket afhænger direkte af fremtidig afklaring af **`HIP44722` (`2293,5640373 MHz`)**.

---

## 5. Visuel dokumentation (`6` figurer ved `300 DPI`)

Alle seks diagnostiske figurer i `figures/` er inspiceret individuelt via `read_file` og logget i `results/VISUAL_REVIEW_N40.json` (`PASSED`):
1. `fig_n40_01_hip44722_blc1_forensics.png` — `HIP44722` (`ABACAD` zoom, ren `F1`-drift, `12` rene peers og ren `F4` mid-res).
2. `fig_n40_02_hip14445_blc1_forensics.png` — `HIP14445` (`C1` OFF `8,882σ`-gennembrud på `-0,01616 Hz/s` driftlinjen + `2` wideband look-alikes).
3. `fig_n40_03_hip73184_multiepoch_forensics.png` — `HIP73184` (svejpende RFI-bånd, `6/6` `HIP7751` peers op til `18,73σ` og `22`-scans/`11`-døgns `F5`-tidslinje).
4. `fig_n40_04_wideband_lookalikes_and_peers.png` — Fuld `23,44 MHz` wideband-oversigt og peer-profiler for alle tre kandidater.
5. `fig_n40_05_false_exclusion_calibration.png` — `1.000`-forsøgs median/MAD-kalibrering (`0,00 %` falsk udelukkelse, `0,00 %` null FPR, `89,60 %` genkaldelse).
6. `fig_n40_06_500star_updated_prevalence.png` — Opdaterede `500`-stjerners prævalensgrænser (`k=3` $\rightarrow$ `k=1`) og historik `N34 → N40`.
