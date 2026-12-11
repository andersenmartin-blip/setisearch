# Spor N46 — Videnskabelig Validering & Forbehold

1. **Streng prospektiv lås (`2026-12-11T07:19:20.129553+00:00`):** Alle tærskler for `Q1–Q6` og alle tre kernescripts blev SHA-256-forseglet før produktionskørslen. Ingen efterjustering fandt sted efterfølgende.
2. **Falsk-udelukkelsestest (`Q6` = `0,0 %`, `0/500`):** Inklusionen af den bredbåndede zero-DM-regel i `Q3` (`DM=0 >= 2× |DM|>=5` og `sym >= 0,85`) blev testet eksplicit mod `500` syntetiske spredte ON-only periodiske signaler (`DM ∈ [3, 18] pc cm^-3`) på ægte GBT L-støj (`HIP 25110`) med **`0,00 %` (`0/500`)** falsk udelukkelse og **`100,00 %`** genfinding.
3. **Uafhængig stjerneseparation i `Q4`:** Alle `36` kontrolnætter ligger mindst **`21,13°`** (`21,1°–161,6°`) fra `HIP 60559` og `HIP 59406` og er taget fra `OFF`-scanninger på `36` særskilte MJD-døgn (`MJD 57436–57754`), hvilket udelukker enhver astronomisk punktkilde-sidebeam.
4. **Afrundingssporing fra Spor N45:** `N46_STAGE3_SUMMARY.json` læser `n_eff = 97,415` fra `N45_STAGE3_SUMMARY.json`, hvilket giver `1,94742 %` for Parkes `100` vs. `1,94743 %` med fuld float-præcision (`97,41475`) i N45 — en ren 5.-decimal-afrunding (`10^-5`).
