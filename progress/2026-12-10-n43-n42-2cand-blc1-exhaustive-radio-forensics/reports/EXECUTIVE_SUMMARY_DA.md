# Spor N43 — Ledelsesresumé (Executive Summary)

**Kampagne:** `SPOR_N43_N42_2CAND_BLC1_EXHAUSTIVE_RADIO_FORENSICS` (`10. december 2026`)

1. **Formål:** Prospektivt blindlåst, `100 %` radio-baseret `BLC1/N41`-opfølgning med `zero_forced_negatives: true` af samtlige `3` uafklarede GBT L-bånds-triggere fra Spor N42 (`HIP43726_A`, `HIP43726_B`, `HIP108156`).
2. **Datamængde & RAM-hygiejne:** `23,56 GB` (`23.555.171.299 bytes`) strømmet direkte via HTTP `Range` + HDF5 chunk-prefetch i RAM fra *Breakthrough Listen* `.0000.h5`, `.0002.h5` og `.8.0001.h5` (`349,53 µs`) samt `38` 2016 *JPL Horizons*-rumfartøjer (`0` forbudte diskfiler).
3. **Kalibrering (`P6`):** `1.000` real-støj kalibreringsforsøg (`500` injektioner + `500` støj) opnåede **`98,40 %` signalgenfinding**, **`0,00 %` (`0/500`) falske udelukkelser** og **`0,00 %` (`0/500`) falske nul-triggere**.
4. **Resultater:**
   - **`HIP43726_A` & `HIP43726_B` (`1417,966 MHz`):** Entydigt bevist RFI gennem **4 uafhængige søjler (`P1+P2+P3+P4`)** — `8` og `13` direkte peer-hits op til `22,60σ`, `349,5 µs` `ON+OFF` zero-DM pulstog (`13,56σ/28,92σ`) + `1,75–1,79 Hz` Welch FFT-koincidens (`394,8σ/73,9σ`), `3` `2,9297 MHz`-kam-lookalikes med `r = 0,79–0,87`, og `11,73σ` drift-projiceret `OFF`-emission.
   - **`HIP108156` (`1420,005 MHz`):** Entydigt bevist RFI gennem **2 uafhængige søjler (`P1+P4`)** — `4/59` peer-hits (inkl. `HIP22263` @ `14,89σ` & `Hip109822` @ `12,04σ`) og `13,07σ` (`B1`) / `10,92σ` (`D1`) lineær drift-projiceret `OFF`-emission.
5. **Opdaterede `600`-stjerners All-Sky grænser:** Antallet af uafklarede stjerner falder fra `3` til **`1`** (kun N41's `HIP44722` i GBT S-bånd). All-Sky `600`-stjerners Jeffreys `95 %` øvre grænse skærpes fra `1,21869 %` til **`0,67768 %` (`eff`) / `0,64938 %` (`rå`)**, All-Sky L-bånd (`225` stjerner) falder til `k=0` (**`0,90088 %`**), og Exoplanetværter (`164`) falder til `k=0` (**`1,20073 %`**).
