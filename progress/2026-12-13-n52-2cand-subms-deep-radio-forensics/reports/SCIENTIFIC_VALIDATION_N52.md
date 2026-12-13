# SCIENTIFIC VALIDATION — Spor N52 (`R1–R6` & 610-Stjerners Census)

## 1. Kalibrering af Metodens Pålidelighed (`R6`, N = 1.000)
Alle kalibreringsforsøg blev udført direkte på rene real-sky `0,00 %`-RFI OFF-scanninger (`TIC 301235044 B1` i `GBT_X` og `HIP 70497 B1` i `GBT_C`):
- **`500` Injicerede ETI ON-only forsøg (`P2`, `P3`, `P4`):** **`93,00 %`** (`465/500`) Stage 2-genfinding, **`0,00 %` (`0/500`) falsk RFI-udelukkelse** — dokumenterer at de låste forensiske R1–R5 tærskler ikke kan udelukke ægte astrofysiske eller teknologiske ON-only signaler.
- **`250` RFI kontrolforsøg (`RFI_OFF_PERSISTENT`, `RFI_ZERODM_IMPULSE`, `RFI_PEER_MATCH`):** **`94,00 %`** (`235/250`) genkendelse.
- **`250` Rene støj-forsøg (`NULL`):** **`0,00 %` (`0/250`) falsk positiv rate**.

## 2. Fysisk Fortolkning af De To Løste N51-Kandidater
- **`HIP 106400` (`GBT_X` `11.626,8–12.001,5 MHz`):** Den oprindelige `A1 t0=0s` `P2`-hændelse (`12,067σ` @ `DM = -24.073,47`, ledsaget af `P3 = 33,596σ` @ `11.664,73 MHz` og `DM=0 = 21,455σ`) gentog sig ikke i `A1(60–240s)`, `A2` eller `A3`, mens fin-spektret (`.0002.h5`) afdækkede massiv `C1 OFF`-bærebølge (`25,175σ` @ `11.951,8204 MHz`) og `B1 OFF` (`8,842σ`), samt præcist `9,675σ` OFF-ekko i den samme `366,2 kHz` råkanal i Ku-båndet (`11,7–12,2 GHz`).
- **`HIP 84862` (`GBT_C` `7.876,8–8.251,5 MHz`):** Ud over `3/3` `.0002.h5` OFF-scanninger `>= 7,0σ` (`B1 OFF = 13,530σ` @ `8.250,9413 MHz` direkte modsvarende `A1 ON = 13,828σ` @ `8.250,8898 MHz` ved node-kanten) og `9,440σ` i samme `366,2 kHz` råkanal, bekræfter peer-ekkoerne i `R3` (`HIP 85157` samme-session `10,178σ`; `TIC 198153540` `8,800σ` @ `39,66°`; `HIP 90979` `8,131σ` @ `47,41°`), at C-bånds-segmentet bærer bredt udbredt menneskeskabt interferens.

## 3. Uafhængig Beta-PPF Kontrol
Alle `15` kohorter i `N52_STAGE3_SUMMARY.json` er kontrolleret uafhængigt med 90-iterations eksakt fortsat-brøk Beta-PPF (< `5e-4` tolerance). Alle `610` cumulative sub-ms stjerner (`n_eff = 593,385`) har nu `k = 0` (`f95 = 0,32303 %` Jeffreys / `0,50274 %` Uniform).
