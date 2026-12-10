# Spor N43 — Metode, Prospektive Tærskler og Begrænsninger

## 1. De Seks Forensiske Søjler (`P1–P6`)

Alle kriterier blev låst i [`METHOD_LOCK.json`](file:///home/martin/SETI_Fortsaettelse_2026-11-14/analysis_workspace/work_n43_20261210_n42_2cand_blc1_exhaustive_radio_forensics/METHOD_LOCK.json) før produktionskørsel under `zero_forced_negatives: true`:
- **`P1` (Sessions- & samtidige L-bånd peers):** Alle non-target `.0000.h5` filer i samme *GBT*-session (`24` for `HIP43726`, `53` for `HIP108156`) plus op til `12` samtidige (`>1°`, `|Δt| <= 3,5 d`) L-bånd peers vurderes inden for `±0,5 kHz` omkring både fast og drift-ekstrapoleret frekvens (`|Δt| <= 3,0 t`). Eksklusion kræver `spec_z >= 8,0` eller `top4_z >= 9,0` eller `pix_z >= 9,5`.
- **`P2` (Sub-millisekund `349,53 µs` `.8.0001.h5`):** Alle `6/6` opdagelsesscanninger (`ch_cand ± 16`) blok-normaliseres med middel/spredning over `4096` prøver (eftersom `2-bit`-kvantiserede værdier har `MAD = 0`) efter zero-DM bredbåndsreference-subtraktion (`|Δch| >= 2`). Eksklusion ved sammensat `ON+OFF` boxcar-burst (`w = 16..256 >= 8,5σ`) eller fælles Welch FFT-top (`>= 9,0σ` inden for `0,05 Hz` ved `0,1–89,4 Hz` eller `1,0 Hz` ved `50–500 Hz`).
- **`P3` (`8`-chunks bredbånd `~23,5 MHz` & harmoniske LO-kamme):** `8` grove `1M`-bins chunks omkransende kandidaten (plus op til `20` bånd-gyldige harmonik/kam-spots) normaliseres med `MAD` og maskerede grovkanalkanter/DC-bins. Eksklusion kræver mindst `2` uafhængige lookalikes uden for `±100 kHz` med `score >= 8,0σ` og `ON`-tidsprofil Pearson `r >= 0,70`.
- **`P4` (`±25 kHz` 2D NCC + lineær drift-projektion til `OFF`):** Vektoriseret 2D-pixel NCC over `18.425` positioner i `B1, C1, D1` (`P4a`: `NCC >= 0,78` og `OFF top4 >= 8,5σ`) kombineret med symmetrisk lineær drift-ekstrapolation af `(A1, A2, A3)` ind i `B1, C1, D1` inden for `±0,5 kHz` (`P4b`: `drift_proj_top4 >= 9,0σ` eller `drift_proj_spec >= 8,0σ`).
- **`P5` (`1 s` Mid-opløsning `.0002.h5` & `JPL Horizons`):** Tjekker `6/6` `.0002.h5`-skanninger for kohærente `1 s` bredbåndsimpulser (`ON/OFF >= 9,0σ`, `r >= 0,70`) og `38` aktive 2016 *JPL Horizons*-rumfartøjer (`<= 15°`, matchende L-bånd-kapacitet og Doppler-drift `<= 0,005 Hz/s`).
- **`P6` (`1.000` kalibreringsforsøg):** `500` syntetiske *OOK/G4*-injektioner + `500` støjfliser på faktiske rolige `GBT_L`-spektre fra begge stjerner validerer, at `P1+P3+P4` giver præcis `0,00 %` falsk eksklusion.

## 2. Kendte Begrænsninger

1. **Ingen arkivalske multi-epoke L-bånd-gentagelser ved præcis `1417,97` / `1420,01 MHz`:** Stage 0 fandt `0` yderligere `.0000.h5`-skanninger adskilt med `>= 0,25 d` i disse præcise bånd i *Berkeley OpenData*; bevisførelsen hviler derfor udelukkende på de originale opdagelsessessioner og samtidige L-bånd-naboscanninger.
2. **Særskilte bølgelængde-skalaer:** Spor N43 omfatter udelukkende radiofrekvenser; det rokker ikke ved `HIP44722` (S-bånd, `2293,564 MHz`), der forbliver eneste uafklarede radiokandidat (`k=1`) blandt alle `600` All-Sky-stjerner.
