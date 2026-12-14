# SCIENTIFIC VALIDATION — Spor N54 (`Blind-Spot v3` & `1.000`-Stjerners Census)

## 1. Kalibrering af Metodens Pålidelighed (`2.000` Real-Noise Forsøg)
Alle kalibreringsforsøg blev udført direkte på `100` empirisk udtrukne stille frekvensfliser fra Spor N54's egne `GBT_C`/`GBT_X` data (`zero_forced_negatives: true`):
- **`400` Rene støj-forsøg (`NULL_NOISE_FPR`):** **`0,00 %` (`0/400`) falsk positiv rate**.
- **`400` `G1` Gajjar Plasma (`10–350 Hz`):** **`94,00 %` (`376/400`)** genfindelse (klassisk 1-bin: `0,00 %`).
- **`400` `G2` Fin parabolsk / orbital dechirp:** **`99,75 %` (`399/400`)** genfindelse (klassisk 1-bin: `0,00 %`).
- **`400` `G3` Fin harmonisk kam (`v2`):** **`99,00 %` (`396/400`)** genfindelse (klassisk 1-bin: `0,00 %`).
- **`400` `G4` Temporal OOK / packet burst:** **`98,00 %` (`392/400`)** genfindelse (klassisk 1-bin: `0,00 %`).
- **Samlet 4-kanal gennemsnit:** **`97,6875 %`** -> `n_eff = 97,6875` for `N54`'s `100` stjerner.

## 2. Fysisk Fortolkning af `0` Triggere & Top-16 Sub-Tærskel Halen
- Rang `#1–#12` i `N54_TOP16_FORENSIC_VETTING.csv` (`HIP 43970`, `HIP 18907`, `HIP 44001`) skyldes kendt fast terrestrisk RFI i `6.667,46 MHz` (metanol-bånd) og `4.461,91 / 4.462,51 MHz`, alle med kraftige samtidige OFF-ekkoer (`9,71σ` til `121,57σ`).
- Rang `#13–#16` (`HIP 43970` `8,361σ`, `HIP 61212` `7,869σ`, `HIP 83207` `7,571σ`, `HIP 22498` `7,325σ`) lå alle langt under den forseglede `14,0σ` 2.-laveste port.

## 3. Uafhængig Beta-PPF Kontrol (`29` Kohorter)
Alle `29` kohorter i `N54_STAGE3_SUMMARY.json` er kontrolleret uafhængigt med 90-iterations eksakt fortsat-brøk Beta-PPF (`< 5e-4` tolerance). Alle `1.000` kumulative fin-kanal stjerner (`n_eff = 963,933`) opnår **`0,19901 %`** (`EFF`) ved **`k = 0`**, med alle 4 GBT-bånd individuelt `< 1,00 %` (`L = 0,89681 %`, `S = 0,54628 %`, `C = 0,90153 %`, `X = 0,91747 %`).
