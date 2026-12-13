# Spor N51 — Stage 3 Forensisk Dossier (`S1–S4` + `S5_R1`, `10` Triggere)

Samlet data strømmet direkte i RAM i Stage 3: **`89.716.098.852 B` (`83,555 GiB`)**, strengt under `zero_forced_negatives: true`.

| Stjerne | Bånd | Kanal | ON Score | OFF Max (`t0=0s`) | Primær Parameter | Dom (`S1–S5_R1`) | Bevisopsumming |
| --- | --- | --- | ---: | ---: | --- | --- | --- |
| `TIC91051152` | `GBT_X` | `P3` | `10,528σ` | `5,175σ` | `f=11647.2 MHz, wt=64` | `PROVEN_RFI_S5_R1_FULLSCAN_OFF` | `2/3` OFF-scanninger `>=7σ` i `2/15` vinduer, `max_OFF = 94,29σ` mod `max_ON = 10,53σ` |
| `HIP54426` | `GBT_X` | `P2` | `15,107σ` | `5,180σ` | `DM=-51156.12 pc cm^-3` | `PROVEN_RFI_S2_KNOWN_RFI_BAND` | Kendt Ku-FSS/BSS `11.700–12.200 MHz` (`11.950,2 MHz`, `DM0 = 13,9σ`) |
| `HIP54426` | `GBT_X` | `P3` | `72,811σ` | `5,405σ` | `f=11647.2 MHz, wt=64` | `PROVEN_RFI_S2_KNOWN_RFI_BAND` | Kendt X-satellit downlink `10.700–11.700 MHz` (`11.647,2 MHz`, `DM0 = 13,9σ`) |
| `HIP54426` | `GBT_X` | `P4` | `6,965σ` | `1,974σ` | `DM=+3009.18, active=9` | `PROVEN_RFI_S2_KNOWN_RFI_BAND` | Kendt Ku-FSS/BSS `11.700–12.200 MHz` (`11.950,2 MHz`, `DM0 = 13,9σ`) |
| `HIP106400` | `GBT_X` | `P2` | **`12,067σ`** | `5,243σ` | `DM=-24073.47 pc cm^-3` | **`UNRESOLVED_ETI_CANDIDATE`** | Overlevede alle `S1–S5_R1` rå HDF5 RFI-søjler; videreføres til **Spor N52** |
| `HIP4454` | `GBT_C` | `P3` | `9,036σ` | `6,050σ` | `f=8178.4 MHz, wt=4` | `PROVEN_RFI_S2_KNOWN_RFI_BAND` | Kendt Earth Exploration Sat `8.025–8.400 MHz` (`raw_pk = 426,4σ`, `DM0 = 15,1σ`) |
| `HIP63503` | `GBT_C` | `P3` | `181,841σ` | `5,680σ` | `f=8155.0 MHz, wt=16` | `PROVEN_RFI_S2_KNOWN_RFI_BAND` | Kendt Earth Exploration Sat `8.025–8.400 MHz` (`raw_pk = 1.265,2σ`, `DM0 = 43,1σ`) |
| `HIP84862` | `GBT_C` | `P2` | **`7,816σ`** | `5,330σ` | `DM=-956.48 pc cm^-3` | **`UNRESOLVED_ETI_CANDIDATE`** | Overlevede alle `S1–S5_R1` rå HDF5 RFI-søjler; videreføres til **Spor N52** |
| `HIP89348` | `GBT_X` | `P2` | `11,775σ` | `5,889σ` | `DM=+43633.16 pc cm^-3` | `PROVEN_RFI_S5_R1_FULLSCAN_OFF` | `2/3` OFF-scanninger `>=7σ` i `3/15` vinduer, `max_OFF = 13,83σ` mod `max_ON = 14,50σ` |
| `HIP89348` | `GBT_X` | `P3` | `30,132σ` | `5,383σ` | `f=11670.6 MHz, wt=64` | `PROVEN_RFI_S5_R1_FULLSCAN_OFF` | `1/3` OFF `>=7σ` med `max_OFF = 16,34σ` mod `max_ON = 30,13σ` (`ON/OFF = 1,84 <= 2,0`) |

## Top-16 Sub-Tærskel & Trigger Halerevision
Alle Top-16 haler uden for de 8 RFI-dømte og 2 bevarede kandidater viste enten `OFF >= ON` bredbånds-/satellit-RFI (bl.a. `TIC 219875976` `ON=455,2 / OFF=434,5σ` og `TIC 18310799` `ON=273,0 / OFF=928,3σ`) eller korreleret `OFF`-overskud under de prospektivt låste `Stage 2`-vetoer.
