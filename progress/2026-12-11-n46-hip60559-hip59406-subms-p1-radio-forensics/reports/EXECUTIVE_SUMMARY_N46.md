# Spor N46 — Executive Summary (Dansk)

- **Kampagne:** `SPOR_N46_HIP60559_HIP59406_SUBMS_P1_EXHAUSTIVE_RADIO_FORENSICS` (`2026-12-11`)
- **Formål:** Prospektivt forseglet seks-søjlers (`Q1–Q6`) dybdeforensik af de to sidste uafklarede `P1`-kandidater fra Spor N45 (`HIP 60559` @ `11,176 Hz` og `HIP 59406` @ `7,247 Hz`, `AGBT16A_999_238`).
- **Kalibrering (`Q6`, `1.000` forsøg på ægte GBT L-støj):** **`100,0 %` (`500/500`)** genfinding, **`0,0 %` (`0/500`)** falsk udelukkelse, **`0,0 %` (`0/500`)** Null FPR.
- **Objektive domme (`zero_forced_negatives: true`):** Begge er **`PROVEN_RFI`**:
  - **`HIP 60559` (`Q1+Q4`, støttet af `Q2/Q5`):** `3/3` OFF-scanninger `11,1–20,3σ`, `12/36` uafhængige nætter op til `14,29σ`, `4/6` `HIP 60866` samme nat, `1624,7 MHz` Iridium `831–1617σ` i `.0002.h5`.
  - **`HIP 59406` (`Q3+Q4`, støttet af `Q1 B1=50,96σ`):** `8,71×` zero-DM-kollaps (`51,19σ @ DM=0` mod `5,87σ @ |DM|>=5`), `7/36` uafhængige nætter op til `52,34σ` (`GJ 1002` OFF), plus `B1 OFF = 50,96σ`.
- **Samlet `400`-stjerners sub-ms lukning (`k = 0`):** Jeffreys **$f_{95} = \mathbf{0,49186\,\%}$ (`eff`)** (`0,47873 %` `rå`), **`< 0,50 %`-målet brudt!** (`100` Parkes Syd `k=0` = **`1,94742 %`**; `161` Exo `k=0` = **`1,21596 %`**).
