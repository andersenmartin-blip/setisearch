# METHOD NOTES — Spor N54 (`RAM-Only LRU-1024 Fin-Kanal Streaming` & Datakvalitetskontrol)

## 1. RAM-Only HTTP/HTTPS Range Streaming (`OrderedDict LRU-1024`)
Breakthrough Listen `.0000.h5`-arkiver (`~16–32 GiB` stykket, `2,794 Hz`) streames via `KeepAliveRangeFile` med `512 KiB`-blokke (`OrderedDict LRU-1024`) og nul lokal `.h5`/`.hdf5`/`.fil`-diskskrivning. Af de **`21,23 TB` (`19,31 TiB`)** katalogiserede fjerndata blev **`74,42 GB` (`0,351 %`)** overført selektivt over de `12.736` rene `N54`-spektralblokke (`582,9108 MHz`, efter ét rent slab på `TIC 232612416`).

## 2. Afbrudt-Scanning Kvalitetssikring (`HIP 49868 -> HIP 59378`)
Hvis én scanning i en ABACAD-kadence er afbrudt på serveren til `n_t = 1` (`HIP 49868 D1 OFF = (1, 1, 67108864)`), vil `min(sl.shape[0]) = 1` kollapse hele kadencen til 1 tidsskridt og udløse `ValueError` i `G4`'s `np.partition(bx, -4, axis=0)`. Udskiftning af den ene afbrudte stjerne med `HIP 59378` (verificeret `n_t >= 16` i alle 6 HDF5-headere) og checkpoint-genoptagelse af de øvrige `99` stjerner bevarede fuld metodisk ensartethed uden kodeændringer.
