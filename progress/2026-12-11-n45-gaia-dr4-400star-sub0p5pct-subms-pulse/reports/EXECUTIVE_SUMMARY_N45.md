# Spor N45 — Executive Summary (Dansk)

- **Kampagne:** `SPOR_N45_GAIA_DR4_400STAR_SUB0P5PCT_ALLSKY_SUBMS_INFO_PULSE_SETI` (`2026-12-11`)
- **Omfang:** `+124` nye, stråle-uafhængige (`>= 300"`) *Gaia DR4*-stjerner (`744` scanninger, `24.964.497.408` rå pixels, `26,403 GiB` strømmet direkte i RAM uden HDF5-filer på disk): `25` sydlige Parkes S-bånd + `40` nordlige GBT L-bånd + `59` nordlige GBT S-bånd.
- **Forenet sub-ms census:** **`400` stjerner** (`300` GBT Nord + `100` Parkes Syd), **`2.520` scanninger**, **`84.557.168.640` rå pixels**, **`161` exoplanetværter**.
- **2.000-forsøgs blindbenchmark:** **`96,875 %` gennemsnitlig genkaldelse** (`P1=96,00 %`, `P2=95,75 %`, `P3=99,00 %`, `P4=96,75 %`), **`0,00 %` (`0/400`) Null FPR**, **`0,00 %` (`0/1600`) klassisk `18 s` smalband**.
- **Opnåede milepæle & ærlig blindlåst status (`zero_forced_negatives: true`):**
  - **100-stjerners Sydlige Parkes (`k=0`):** Jeffreys **$f_{95} = \mathbf{1,94743\,\%}$ (`< 2,0 %` brudt)**.
  - **161-stjerners Exoplanet-sub-ms (`k=0`):** Jeffreys **$f_{95} = \mathbf{1,21596\,\%}$**.
  - **`400`-stjerners samlet blindlåst grænse (`k=2` [`HIP 60559` + `HIP 59406` ærligt uafklarede til Spor N46]):** Jeffreys **$f_{95} = \mathbf{1,41453\,\%}$** (`1,37685 %` `rå`), med `0,49186 % (< 0,50 %)` betinget grænse hvis Spor N46 afklarer begge som RFI.
