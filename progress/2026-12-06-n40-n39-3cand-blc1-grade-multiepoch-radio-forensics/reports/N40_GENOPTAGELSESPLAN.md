# Spor N40 — Genoptagelsesplan efter `k = 1` (`HIP44722`)

**Status pr. 2026-12-06:** Spor N40 har nedbragt de uafklarede G4 radio-kandidater fra `3` til **`1` (`HIP44722` @ `2293,5640373 MHz`)** og sænket den samlede `500`-stjerners Jeffreys 95 %-grænse fra `1,45655 %` til **`0,81011 %`**.

## Næste videnskabelige skridt for at afklare `HIP44722` (`2293,5640373 MHz`)

1. **DSN Deep-Space Telemetri- & Satellit-Efemeridekontrol (`2290–2300 MHz`):**
   - `2293,564 MHz` ligger midt i ITU's allokerede *Deep Space Network (DSN)* S-bånd downlink-bånd (`2290–2300 MHz`, `Space Research deep space downlink`).
   - Næste logiske kontrol uden tvungne gæt er at krydstjekke GBT's pegeretning mod `HIP44722` (`MJD 57660,6386`, `AGBT16B_999_32`) mod NASA JPL Horizons-ephemerider og Space-Track/CelesTrak TLE-arkiver for aktive dybrumssonder eller jordomkredsende satellitters sidelober på tidspunktet for `A1/A2/A3` (evt. også rå krydspolarisations-/stokesdata hvis tilgængelige).
2. **Ny GBT S-bånd `ABACAD`-genobservation af `HIP44722`:**
   - Da Berkeley Open Data ikke indeholder nogen andre S-bånd-observationer af `HIP44722`, kan kun en ny S-bånd-observation (`F5` uafhængig epoke) enten afvise signalet som en engangs-RFI/rumsonde-overflyvning (hvilket bringer `500`-stjerners census til `k = 0`, Jeffreys $f_{95} = \mathbf{0,400\,\%}$) eller bekræfte en gentaget ON-kun detektion.
3. **Udvidelse af radio-census (`N41+`):**
   - Med `HIP73184` afvist når Sydhimlen (`100` Parkes-stjerner) allerede `k = 0` (`1,9599 %`). Yderligere Parkes/GBT-stjerner ud over de `500` vil presse den globale grænse endnu længere ned sideløbende med opfølgningen på `HIP44722`.
