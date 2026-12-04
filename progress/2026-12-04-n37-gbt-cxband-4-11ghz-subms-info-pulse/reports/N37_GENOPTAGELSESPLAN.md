# Spor N37 Genoptagelsesplan & Panchromatisk SETI Status (`2026-12-04`)

Efter **Spor N36** (`431` fin-spektrale stjerner over `1,1–11,1 GHz`: **`0,46289 %` EFF**) og **Spor N37** (`276` sub-millisekund stjerner over `1,1–11,1 GHz`: **`0,71039 %` EFF**) dækker det fulde **Breakthrough Listen × Gaia DR4 Radio-program** nu over en dekade i radiofrekvens (`1,1–11,1 GHz`) i begge signalregimer med `0` uopklarede teknosignaturer:

1. **Fin-spektral (`2,794 Hz / 18,25 s`):** `431` distinkte stjerner (`51.264` rensede blokke, `2.349,82 MHz`, `163` exoplanetværter), Jeffreys `f_95 = 0,46289 %` EFF (`0,44440 %` RAW).
2. **Sub-millisekund (`349,5 µs / 375 MHz`):** `276` distinkte stjerner (`1.776` scans, `59,59 mia.` rå pixels, `201` nord GBT + `75` syd Parkes, `160` exoplanetværter), Jeffreys `f_95 = 0,71039 %` EFF (`0,69287 %` RAW), Nord-GBT `0,97409 %`, Exo `1,22347 %`, Clean `0,73713 %`.
3. **Metodisk forbedring ved næste sub-ms runde:** Erstatning af den faste stykvise `1.024`-sample blok-højpasning (`f_ring = 2,794 Hz`) med en lineær/glidende detrend eller altid at evaluere `P1` på `spec_zdm` for `DM=0`-kontinuumdrift vil fjerne `1/f`-savtak-ringning helt på forhånd.
4. **Reproducerbarhed:** Alle N37-artefakter er låst i `METHOD_LOCK.json`, `IMPLEMENTATION_LOCK.json`, `N37_MANIFEST_SHA256.json`, git-spejlet under `setisearch/progress/2026-12-04-n37-gbt-cxband-4-11ghz-subms-info-pulse/` og pakket i `archives_n37/SETI_N37_GBT_CXBAND_4_11GHZ_SUBMS_INFO_PULSE_2026-12-04.zip`.
