# Fortsæt fra Spor N48 (Prioriteter for Spor N49+)

Spor N48 udvidede det samlede sub-millisekund radio-SETI-census til `500` stråle-uafhængige stjerner (`104,69` mia. rå pixels), dokumenterede komplet udtømning af resterende gyldige Parkes `_time.h5`-kadencer (`108` stjerner, `k = 0`, Jeffreys $f_{95} = 1,80513\,\%$), bragte sub-ms exoplanetværter fra `161 -> 241` og GBT C/X-båndet fra `26 -> 89` stjerner — og bevarede under `zero_forced_negatives: true` ærligt **`4` uafklarede Stage 3-kandidatstjerner (`7` triggere)** efter `S1–S4`:

1. **`HIP 7339` (`GBT_X`, `21,06 pc`)** — Stærkeste N48-kandidat med både `P3` (`163,491σ` ved `11.975,28 MHz` vs. `OFF = 5,086σ`) og `P2` (`17,888σ` ved `DM = +18.055,10`).
2. **`TIC 239332587` (`GJ 806`, `GBT_X`, `12,04 pc`, `2` exoplaneter)** — Triple-kanal trigger i `P2` (`10,002σ`, `DM = +6.018,37`), `P3` (`30,753σ` ved `11.975,28 MHz` vs. `OFF = 6,10σ`) og `P4` (`23,302σ` / max `33,445σ`, `DM = +3.009,18`).
3. **`LHS 1140` (`GBT_L`, `14,99 pc`, `2` exoplaneter)** — `P4` kodet PPM-trigger (`6,062σ` / max `50,818σ`, `DM = -23,67`, `48` aktive slots, `12` halv-bånds enighed; `RFI = 89,45%` i L-bånd).
4. **`TIC 21832928` (`TOI-2128`, `GBT_S`, `36,58 pc`, `1` exoplanet)** — `P3` (`9,769σ` ved `3.113,56 MHz` vs. `OFF = 6,254σ`).

## Anbefalet næste spor (`Spor N49`)
- **Dybdeforensik af de 4 uafklarede N48-kandidater (`HIP 7339`, `TIC 239332587`, `LHS 1140`, `TIC 21832928`):** Samme seks-søjlers tilgang som Spor N46 (`Q1–Q6`) direkte i RAM på fulde scanninger (`293,5 s` vs. `11,45 s`), tværsessions-tjek ved `11.975,28 MHz` (`blc22/blc42`-rørledningsspids i `GBT_X`), `.0002.h5` / `.0000.h5`-opløsning og `DM`-sweep-diagnostik for `LHS 1140` + `TIC 21832928`. Hvis alle fire afvises objektivt mod nye uafhængige kontrolscanninger, falder den samlede `500`-stjerners sub-ms `k = 0`-grænse til **`0,393 %` (`eff`) < `0,40 %`**, og `241` sub-ms exoplanetværter falder til **`0,813 %` < `1,00 %`** (ægte *Dual-Regime Sub-1% Exoplanet Closure*).
- **Sideordnet udvidelse (`Spor N50`):** `800`-stjerners all-sky finkanal `L+S+C+X` (`+100` urørte stjerner ud fra `N47`, mål `< 0,25 %` `f95`).
