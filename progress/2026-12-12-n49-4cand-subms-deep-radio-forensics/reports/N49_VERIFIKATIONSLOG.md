# Spor N49 — Verifikationslog & Løbende Kontrol

## 1. Stage 0 & Tørkørsel (Før Blindlås)
- **Stage 0 (`stage0_n49_build_forensic_manifest.py`):** `4` N48-kandidater, `24` målscanninger + `.0002`/`.0000` søskendefiler, `28` samme-sessions-peers og `29` himmel-peers (`>= 10°`, ren bånd- og frekvensdækning; `TIC21832928` med `10` ensartede `AGBT23A_999_01` peers efter verifikation af at ældre S-båndskadencer ikke dækkede `3.113,56 MHz`). I alt `198` HTTP HEAD-tjek.
- **Tørkørsel (`--dry-run` på `HIP7339` + `100` `R6`-forsøg):** `ETI_recall = 90,00%`, `False_Excl = 0,00% (0/50)`, `RFI_recall = 92,00%`, `Null_FPR = 0,00% (0/25)`, `NPZ = 0,52 MB`. Alle `dry_*`- og cache-filer renset før forsegling.

## 2. Fuld Produktionsforensik & `1.000`-Forsøgs `R6`-Kalibrering
- **Kørselstid (`task-39186`):** `13.591,03 s` (`3h46m32s`), `completed_utc = 2026-12-12T19:06:53.299082+00:00 > locked_utc = 2026-12-12T15:20:11.610605+00:00`.
- **RAM-streaming & Diskhygiejne:** `69,9999 GiB` strømmet direkte i RAM (`120` fuldscanningsvinduer + `57` peer-scanninger + `24` `.0002.h5` finkanalscanninger + `3` støjskabeloner); `0` rå `.h5`/`.hdf5`/`.npy`-filer på disk. `N49_FORENSIC_ARRAYS.npz` = `2,13 MB` (`<= 95 MiB`).
- **`R6`-kalibrering (`1.000` real-sky forsøg på `GBT_X`, `PARKES_S`, `GBT_S`):**
  - `ETI_recovery_pct`: **`88,20%`** (`500` forsøg)
  - `False_Exclusion_pct`: **`0,00%` (`0/500`)**
  - `RFI_recall_pct`: **`92,80%`** (`250` forsøg)
  - `Null_FPR_pct`: **`0,00%` (`0/250`)**

## 3. Visuel Kontrol (`6/6` PNG @ `300 DPI`)
Alle 6 figurer inspiceret individuelt i billedviser (`VISUAL_REVIEW_N49.json`: `all_passed = true`). Efter første gennemsyn blev legenden i `fig_n49_03_r3_same_session_and_cross_sky_peers.png` flyttet fra nederst til øverst i `HIP7339`-panelet så `TIC193336820 (12.3σ)` står helt frit; figuren blev genindlæst og godkendt.
