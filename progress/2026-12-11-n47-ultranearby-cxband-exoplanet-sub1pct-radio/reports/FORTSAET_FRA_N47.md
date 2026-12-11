# Fortsæt fra Spor N47 — Næste Skridt for Radio-SETI Programmet

Efter Spor N47 har det samlede `100 % radio`-program nu lukket **begge hovedregimer på `k = 0`**:
- **Finkanal (`2,794 Hz`, `G1–G4` Blind-Spot v3):** **`700` unikke stjerner** (`589` GBT Nord + `111` Parkes Syd), **`85.696` blokke**, **`3.929,22 MHz`**, **`208` exoplanetværter** (`f95 = 0,94630 %`), samlet all-sky Jeffreys **`f95 = 0,28505 %`** (`k = 0`).
- **Sub-millisekund (`349,525 µs`, `P1–P4`):** **`400` unikke stjerner** (`300` GBT Nord + `100` Parkes Syd), `84,56 mia.` rå pixels, samlet all-sky Jeffreys **`f95 = 0,49186 %`** (`k = 0`).

---

## Oplagte næste radio-spor fra `N47`

1. **Spor N48 — Fuld 800-Stjerners All-Sky Finkanal Census (`f95 < 0,25 %`):**  
   Tilføj `100` nye urørte Breakthrough Listen `L/S/C/X`-stjerner (fx fokus på yderligere `PARKES_S` `<= 25 pc` og dybe `GBT C/X` exoplanetværter for at presse C- og X-båndsgrænserne under `2,0 %` samt skubbe samlet all-sky Jeffreys $f_{95}$ ned under **`0,25 %`** (`< 1 i 400`)).
2. **Spor N49 — Sub-Millisekund Udvidelse til 500 Stjerner (`400 -> 500`, `f95 < 0,40 %`):**  
   Udvid sub-ms (`349,525 µs`) sporet med `+100` urørte GBT C/X og Parkes S *Gaia DR4*-stjerner (inklusiv `PROXCEN_S`, `LHS292` og nye exoplanetværter) for at presse sub-ms `f95` fra `0,492 %` ned under **`0,40 %`** og sub-ms exoplaneter under **`1,00 %`**.
3. **Målrettet Genobservation af Legacy Filterbank-Mål (`LHS 1140` m.fl.):**  
   Byg en dedikeret ram-streamet `.fil` (SIGPROC filterbank) læser som separat blindlåst modul, så historiske *Breakthrough Listen*-stjerner uden HDF5 (fx `LHS 1140` i beboelig zone) kan analyseres med fuld `G1–G4` + `P1–P4` Blind-Spot-dækning.
