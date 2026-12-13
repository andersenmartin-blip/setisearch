# SCIENTIFIC VALIDATION — Spor N53 (`Blind-Spot v3` & `900`-Stjerners Census)

## 1. Kalibrering af Metodens Pålidelighed (`2.000` Real-Noise Forsøg)
Alle kalibreringsforsøg blev udført direkte på `100` empirisk udtrukne stille frekvensfliser fra Spor N53's egne `GBT_C`/`GBT_X` data (`zero_forced_negatives: true`):
- **`400` Rene støj-forsøg (`NULL_NOISE_FPR`):** **`0,00 %` (`0/400`) falsk positiv rate**.
- **`400` `G1` Gajjar Plasma (`10–350 Hz` spredte/driftede pulser):** **`90,75 %` (`363/400`)** genfindelse (klassisk 1-bin: `0,00 %`).
- **`400` `G2` Fin parabolsk / orbital dechirp:** **`100,00 %` (`400/400`)** genfindelse (klassisk 1-bin: `0,00 %`).
- **`400` `G3` Fin harmonisk kam (`v2`):** **`99,00 %` (`396/400`)** genfindelse (klassisk 1-bin: `0,00 %`).
- **`400` `G4` Temporal OOK / packet burst:** **`97,50 %` (`390/400`)** genfindelse (klassisk 1-bin: `0,00 %`).
- **Samlet 4-kanal gennemsnit:** **`96,8125 %`** -> `n_eff = 96,8125` for `N53`'s `100` stjerner.

## 2. Fysisk Fortolkning af `0` Triggere & Top-16 Sub-Tærskel Halen
Alle `100` stjerner bestod uden et eneste uafklaret signal:
- Rank `#1–#8` i `N53_TOP16_FORENSIC_VETTING.csv` repræsenterer kendte faste terrestriske bærebølger i metanol-/OH-/He3-vinduer (`6.667,49 MHz` ved `HIP 49809`, `4.461,91 MHz` ved `HIP 64725`, `8.666,02 MHz` ved `HIP 1086`), som alle samtidig viste massiv effekt i OFF-scanningerne (`21,0σ` til `1.761,292σ` >> `6,0σ` OFF-grænsen).
- Rank `#9` (`HIP 1086` `G2`: `11,902σ`) og de rene termiske støjhaler `#10–#16` (`TIC 262715204` m.fl., `7,137σ–7,491σ`) lå alle under den forseglede `14,0σ` 2.-laveste Stage-2 port.

## 3. Uafhængig Beta-PPF Kontrol (`29` Kohorter)
Alle `29` kohorter i `N53_STAGE3_SUMMARY.json` er kontrolleret uafhængigt med 90-iterations eksakt fortsat-brøk Beta-PPF (`< 5e-4` tolerance). Alle `900` kumulative fin-kanal stjerner (`n_eff = 866,245`), `300` exoplanetværter (`n_eff = 290,829`) og `332` C+X stjerner (`n_eff = 322,293`) har **`k = 0`**.
