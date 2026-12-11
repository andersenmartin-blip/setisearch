# Executive Summary — Spor N44 (`HIP 44722` Deep Forensics & 600-Star Closure)

* **`HIP 44722` (`2293,5640373 MHz`, GBT S-band, `29. sep 2016` / `MJD 57660`)** — den allersidste uafklarede radiokandidat ud af alle `600` All-Sky-stjerner — er objektivt bevist som menneskeskabt/instrumentel RFI (**`PROVEN_RFI`**) på **3 uafhængige søjler (`K1`, `K3`, `K4`)** under prospektiv SHA-256-forsegling og `zero_forced_negatives: true`.
* **Søjle K1:** De-driftning (`-0,01223 Hz/s`) afdækker en `~62 Hz` modulationskam, som genfindes direkte i OFF-scanningen `B1` (`HIP 43726`) ved `+318,51 Hz` (`9,067σ`) og `-243,08 Hz` (`7,289σ`) med `r(A1, B1) = +0,5503`.
* **Søjle K3:** Tværsessions-sweep over `48/48` GBT S-båndsscanninger på `46` uafhængige sessioner (`>1°` væk) genfinder `2293,5640373 MHz` i **3 uafhængige sessioner** (`16,808σ` `HIP 89962`, `11,717σ` `HIP 69357`, `8,667σ` `GJ 876`).
* **Søjle K4:** Fuld `102,528 MHz` ITU S-båndskanning (`2200–2300 MHz`, `35` chunks) afdækker **`36` strenge drift-tvillinger** (`-0,0102` til `-0,0122 Hz/s`, op til `471,68σ` ved `2200,926 MHz`).
* **Søjle K5:** Jordrotationsdrift (`-0,18197 Hz/s`) er `31,1×` større end observeret, og NASA's S-båndssatellit **`SDO`** stod kun **`1,06°`** fra `HIP 44722` under `MJD 57660,646528`.
* **Søjle K6:** `1.000` injektionsforsøg på ægte `HIP 44722`-støj giver `0,00 %` (`0/500`) falsk udelukkelse, `0,00 %` (`0/500`) nul-FPR og `100,00 %` (`500/500`) signalgenfinding.
* **Samlet 600-stjerners `L+S+C+X` (`72.896` blokke, `3.343,38 MHz`):** **`external_contacts_600 = 0`** · **Jeffreys $f_{95} = 0,33341\,\%$ (`eff`) / `0,31948 %` (`rå`)** · **Uniform $0,51886\,\%$ (`eff`)**.
