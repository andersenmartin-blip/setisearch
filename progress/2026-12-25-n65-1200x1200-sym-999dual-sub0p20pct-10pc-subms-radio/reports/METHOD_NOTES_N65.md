# Method Notes — Spor N65

- **Ported Sub-ms Pipeline:** `n65_subms_info_pulse_analyzer.py` was ported from sealed Spor N62 retaining the exact 4-channel 64-subband detector (`P1` periodic beacon FFT, `P2` dispersed/antidispersed pulse, `P3` subband digital packet, `P4` non-periodic coded PPM train) plus `CLASSICAL_18S` baseline, extended to support `GBT_L/S/C/X` calibration noise templates and RNG seed `2026122565`.
- **Forensic Vetting Extensions:** `stage3_n65_forensic_vetting.py` retains `S1–S7` verbatim with the verified `.gpuspec.8.0001.h5 → .gpuspec.0002.h5` sibling-mapping fix from N62 and complete `GBT_L` + `1675–2110 MHz` + `2180–2290 MHz` ITU/RFI bands.
- **Networking & Memory:** All network scripts normalize `http://bldata.berkeley.edu` to `https://bldata.berkeley.edu` with an IPv4-only `socket.getaddrinfo` shim and stream HTTP Range requests purely in RAM (`0` `.h5`/`.fil` written to disk).
- **Prior Immutability:** All prior workspaces (`N11A–N64`), `paper_journal/`, and `zenodo_package/` remain untouched. Python is always invoked with `-B` (and audit with `/usr/bin/python3 -B -S`) to avoid creating `__pycache__/`.
