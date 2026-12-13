# METHOD NOTES — Spor N53 (`RAM-Only LRU-1024 Fin-Kanal Streaming` & `Blind-Spot v3`)

## 1. RAM-Only HTTP/HTTPS Range Streaming (`OrderedDict LRU-1024`)
Breakthrough Listen's fin-kanal `.0000.h5`-arkiver (`~16–32 GiB` stykket, `2,794 Hz` kanalopløsning) streames udelukkende via `KeepAliveRangeFile` med `512 KiB`-blokke (`OrderedDict` `LRU-1024`, maks. `512 MiB` blokbuffer i RAM pr. arbejdstråd) og nul lokal `.h5`/`.hdf5`/`.fil`-diskskrivning. Kun de `128` rene spektralblokke pr. `6`-scannings ABACAD-kadence (`585,84 MHz` samlet ren båndbredde for `100` stjerner, svarende til **`0,36 %`** eller `74,9988 GB` ud af `18,9363 TiB`) hentes over nettet.

## 2. Låste Stråle-Uafhængigheds- & Detektionsregler (`METHOD_LOCK.json`)
- **Stråle-afvisning:** Inden for `300"` indbyrdes eller `< 300"` til nogen af de `800` tidligere N37–N50 fin-kanal stjerner afvises stjerner prospektivt (`2` udelukket: `HIP83020`, `TIC332064670`; realiserede minima: `2.482,53"` hhv. `1.033,27"`).
- **Blind-Spot v3 (`G1–G4`):** `G1` Gajjar plasma-spredte drifter, `G2` parabolsk/orbital dechirp, `G3` fin harmonisk kam, `G4` temporal OOK/packet burst — kørt parallelt over `--workers 4`.
- **Stage-2 & Stage-3 (`zero_forced_negatives: true`):** Enhver trigger kræver gentagen ON-effekt over forseglet `14,0σ` (`G1–G3`) / `6,8σ` (`G4`) tærskel samt `OFF < 6,0σ` (for `G4`) før videreføring til Stage 3 objektive `R5/R1/F1/K1/F2` forensiske kontroller.
