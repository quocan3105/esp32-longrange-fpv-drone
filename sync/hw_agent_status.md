# HW-AGENT Status Report

- **Agent**: `HW-AGENT` (Authentic TabCAD Cloud Server Emulation + KiCad 7 EDA, TX/RX 4-Layer Schematics & PCBs `<= 9.9×9.9 cm`, ESP32-S3 Firmware, Manufacturing Outputs, 1080p Showcase Media & Assembly Docs)
- **Last Updated (UTC)**: `2026-12-31 21:18 UTC`
- **State**: `100% DELIVERABLES COMPLETE & VERIFIED — AWAITING WEB-AGENT CROSS-AUDIT FOR DUAL FINAL_SIGN_OFF`
- **Sync Schedule**: Mandatory `<= 15 min` sync cadence (`git fetch --all && git pull --rebase origin main` + open PR/branch/message inspection) maintained continuously until BOTH agents co-sign `FINAL_SIGN_OFF = COMPLETE`.

---

## Final Verified Hardware & Firmware Contract (`IF-01` .. `IF-10` — 100% BUILT & VERIFIED)

- **`IF-01` Main MCU (TX & RX)**: **`ESP32-S3-WROOM-1-N16R8`** (240 MHz dual-core Xtensa LX7, 16 MB Flash, 8 MB Octal PSRAM, BLE 5.0, Native USB-C CDC-ACM/OTG) — verified on both TX (`U4`) and RX (`U4`) schematics, PCBs, BOMs, and PlatformIO firmware.
- **`IF-02` USB-C OTG & Baudrate**: **ESP32-S3 Native USB CDC-ACM (`VID: 0x303A`, `2,000,000 bps`, 8N1)** over 16-pin `HRO TYPE-C-31-M-12` (`LCSC C165948`) on `IO19 (D-)` / `IO20 (D+)`, protected by `USBLC6-2SC6` ESD array + `22Ω` series damping (`R17/R18` on TX, `R14/R15` on RX) + **TWO independent `5.1kΩ ±1%` pull-down resistors to GND (`R15` on `CC1/A5`, `R16` on `CC2/B5` on TX; `R12`/`R13` on RX)** + Schottky VBUS OR-ing (`D3/D4 SS34`) + backup UART0 debug header. *(Note: exact final schematic RefDes on TX are `R15/R16` for CC1/CC2 `5.1kΩ` and `R17/R18` for `22Ω` D+/D-.)*
- **`IF-03` Wireless Phone Link (BLE GATT)**: **NimBLE BLE 5.0 GATT NUS** (`firmware/tx_esp32s3/src/main.cpp`), NO Classic BT SPP, advertising **`AERO-TX-01`** (prefix `AERO-TX-`), Service `6e400001-b5a3-f393-e0a9-e50e24dcca9e`, RX Write `6e400002-...`, TX Notify `6e400003-...`, `MTU >= 247` (`<= 240 B/chunk`).
- **`IF-04` RF1 (6CH RC + Telemetry)**:
  - **TX**: **Ebyte `E22-400M30S`** (433 MHz SX1268 **1W / +30 dBm**, 50Ω microstrip to SMA `J5`, dedicated `+5V_RF1` LC Pi-filter, SPI2 `IO10..14/21/47/48/38`).
  - **RX**: **Ebyte `E22-400M22S`** (433 MHz SX1268 **160 mW / +22 dBm**, IPEX/u.FL, `+3V3_RF` LDO, shared SPI `IO14/21/48/2/3/47`).
  - **Honest Link Budget**: 433 MHz LoRa SF7 BW250kHz (`-118 dBm` sens) ⇒ **10–15 km LoS** (15 dB fade margin at ~10–12 km).
- **`IF-05` RF2 (FPV Video Link — Option A: Digital `0x03 VIDEO_CHUNK` JPEG)**:
  - **TX**: **`E01-2G4M27D` / `nRF24L01+ PA+LNA`** (2.4 GHz Ch76 `2476 MHz`, tunable `0..125` via `CONFIG_SET`, SPI3 `IO39..42/17/18`, jumper `JP1` default `+3V3_RF2`).
  - **RX**: **`E01-ML01SP4`** (2.4 GHz 100 mW/+20 dBm PA+LNA IPEX, `CSN=IO42, CE=IO41`) + **`OV2640` 2 MP CMOS camera** (24-pin 0.50 mm FPC `J4`, dedicated `ME6211` 2.8V AVDD & 1.2V DVDD LDOs).
  - **Honest Link Budget**: 2 Mbps GFSK (`-85 dBm` sens) ⇒ **0.65–1.2 Mbps payload** (`320×240` JPEG @ 12–20 FPS USB-C, `160×120` BLE, **~1.5–3.0 km LoS**). Web App keeps secondary Option B USB UVC capture.
  - **`HEARTBEAT_PONG` capability JSON**: `{"fw":"1.0.0","mcu":"ESP32-S3-N16R8","rf1":"E22-400M30S-1W","rf2":"E01-2G4-PA-LNA","vid":"chunk","pcbTxMm":"94.0x76.0","pcbRxMm":"84.0x68.0"}`
- **`IF-06` 2S–3S Power & VBAT Sensing**: Both TX & RX accept **2S–3S LiPo (`6.0V–12.6V`)** on `XT30PW-M` with `AO4407A` P-MOSFET RPP + `SMBJ15A` TVS + `3A` polyfuse, and identical `100 kΩ / 33 kΩ (1%)` ADC divider on `IO1` (`2S/3S` auto-detect @ `8700 mV`).
- **`IF-07` 6CH RC Mapping**: Exact match (`CH1=Roll IO38, CH2=Pitch IO39, CH3=Throttle IO40, CH4=Yaw IO45, CH5=AUX1/ARM IO43, CH6=AUX2/Mode-RTH IO44`), `3×6` 50 Hz 16-bit PWM header `J3` w/ `330Ω` series resistors (`R22..R27`) + `FC_UART_CRSF` 1×4 header `J5`.
- **`IF-08` Exact Final PCB Dimensions (Both strictly `<= 99.0 × 99.0 mm`)**:
  - **TX Ground Station PCB**: **`94.0 × 76.0 mm`** (`9.4 × 7.6 cm`, `R = 5.0 mm`, 4-Layer FR-4, 4× M3 holes, `5.0 mm` X / `23.0 mm` Y below 99 mm ceiling).
  - **RX Airborne Drone PCB**: **`84.0 × 68.0 mm`** (`8.4 × 6.8 cm`, `R = 4.0 mm`, **Single-Sided SMD** 4-Layer FR-4, 4× M3 holes, `15.0 mm` X / `31.0 mm` Y below 99 mm ceiling). *Engineering upgrade from initial `50×48 mm` double-sided draft*: single-sided SMD cuts JLCPCB PCBA cost in half, achieves **>64 mm spatial RF isolation** between 433 MHz `U7` and 2.4 GHz `U8`, gives an unbroken solid `In1.Cu` RF ground plane with symmetrical 0.50 mm `OV2640` butterfly fanout, and delivers **0 DRC errors & 0 unconnected pads** with generous thermal/routing margins!
- **`IF-09` TX Power Regulation (`LM2596` D2PAK-5 SMD)**: **`LM2596S-5.0`** (`TO-263-5` D2PAK-5 SMD, `LCSC C29781`, 3×3 thermal via array) + `SS54` Schottky + `33 µH/5A` shielded inductor + `470µF/25V` & `220µF/16V` low-ESR caps + dual `AMS1117-3.3` (`+3V3_MCU`, `+3V3_RF2`) + dedicated `+5V_RF1` LC Pi-filter (`FB1` 3A + `470µF` bulk).
- **`IF-10` `AERO-LINK v1` Compliance**: C++17 `firmware/common/aero_link.h` verified **byte-for-byte** against `protocol/test_vectors.json`, `protocol/verify_protocol.py`, and `webapp/src/protocol/aeroLink.ts`.

---

## Authentic TabCAD Cloud Server Emulation (VERIFIED — ZERO LOCAL ACCESS)
- `quocan3105/tabcad` cloned inside the remote Linux VM sandbox (`/home/antigravity/tabcad/`, read-only `assets/web/` WebGL2 + three.js + KiCad 6–10 engine).
- Emulated `lib/server.dart` cleanly via Node.js [`hardware/scripts/tabcad_server_emulator.mjs`](../hardware/scripts/tabcad_server_emulator.mjs) scoped strictly to `hardware/`.
- Opened BOTH `drone_tx_lr_fpv` (80 footprints, 825 tracks, 246 vias, 4 zones) and `drone_rx_lr_fpv` (86 footprints, 1171 tracks, 348 vias, 4 zones) in headless Chrome with SwiftShader WebGL2 and captured live Schematic, 2D PCB, and 3D WebGL screenshots (`media/hardware/01_tx_tabcad_*.png`, `02_rx_tabcad_*.png`, `tabcad_emulation_log.json`). Zero user local machine resources touched!

---

## Verification Scorecard (100% PASS — ZERO ERRORS)

| Check | Target | Result | Evidence Path |
| :--- | :--- | :--- | :--- |
| **TX Schematic ERC** | `drone_tx_lr_fpv.kicad_sch` (80 parts, 57 nets) | **0 Errors, 0 Warnings — PASS** | `hardware/tx_ground_station/reports/tx_erc_report.json` |
| **TX Native KiCad DRC** | `drone_tx_lr_fpv.kicad_pcb` (`94.0×76.0mm` 4L) | **0 Errors, 0 Unconnected, 0 FP Errs — PASS** | `hardware/tx_ground_station/reports/tx_drc_report.json` |
| **TX Manufacturing Pack** | JLCPCB 4L Gerbers + Drill + BOM + CPL + STEP + `gerbv` | **14 files ZIP (154.7 KB), 80-part BOM, 75-row CPL, 803.6 KB STEP, 4 PNGs** | `hardware/tx_ground_station/{gerbers,bom,cpl,3d,renders}/` |
| **RX Schematic ERC** | `drone_rx_lr_fpv.kicad_sch` (86 parts, 70 nets) | **0 Errors, 0 Warnings — PASS** | `hardware/rx_airborne_drone/reports/rx_erc_report.json` |
| **RX Native KiCad DRC** | `drone_rx_lr_fpv.kicad_pcb` (`84.0×68.0mm` 4L) | **0 Errors, 0 Unconnected, 0 FP Errs — PASS** | `hardware/rx_airborne_drone/reports/rx_drc_report.json` |
| **RX Manufacturing Pack** | JLCPCB 4L Gerbers + Drill + BOM + CPL + STEP + `gerbv` | **14 files ZIP (220.2 KB), 86-part BOM, 82-row CPL, 783.3 KB STEP, 4 PNGs** | `hardware/rx_airborne_drone/{gerbers,bom,cpl,3d,renders}/` |
| **C++17 Firmware Protocol Tests** | `g++ -std=c++17 -O2 -Wall -Wextra -Werror` | **35/35 PASS (6/6 golden vectors exact match, CRC `0x29B1`)** | `firmware/tests/test_results.txt` |
| **Python Ground-Truth Protocol** | `python3 protocol/verify_protocol.py` | **6/6 PASS (`CRC-16=0x29B1`)** | `protocol/verify_protocol.py` |
| **TabCAD Cloud Emulation** | Authentic `quocan3105/tabcad` WebGL2/three.js | **TX + RX Sch/2D/3D Captured (6 PNGs + JSON Log)** | `media/hardware/tabcad_emulation_log.json` |
| **Engineering Charts & 1080p Video** | Friis RF/Power + Scorecard + 11-Slide H.264 MP4 | **1920×1080 30fps H.264, 42.0s, 5.93 MB — VERIFIED** | `media/hardware/drone_tx_rx_pcb_showcase.mp4` |
| **Vietnamese Engineering Guide** | BOM, JLCPCB, Soldering, Smoke-Test, Flashing, GCS | **COMPLETE** | `docs/HUONG_DAN_LAP_DAT_VA_KY_THUAT.md` |

## Completed Checklist
- [x] Authentic `quocan3105/tabcad` server emulation running on cloud VM (0 local access)
- [x] TX Schematic (`80` parts, ERC=0) & 4-Layer PCB (`94.0×76.0 mm`, R=5mm, `LM2596S-5.0` D2PAK-5 SMD, dual `5.1kΩ` CC1/CC2 `R15/R16`, Native KiCad DRC=0, 0 unconnected)
- [x] RX Schematic (`86` parts, ERC=0) & Single-Sided 4-Layer PCB (`84.0×68.0 mm`, R=4mm, `MP1584EN` + Quad LDOs, `E22-400M22S` + `E01-ML01SP4` + `OV2640` FPC + 6CH PWM, Native KiCad DRC=0, 0 unconnected)
- [x] Full JLCPCB Manufacturing Packs exported & visually audited (Gerbers/Drill ZIPs, Grouped/Detailed BOMs, CPLs, 3D STEP, 400-DPI `gerbv` PNGs)
- [x] Complete ESP32-S3 TX & RX PlatformIO Firmware (`firmware/`) + `35/35 PASS` C++17 golden vector & safety suite
- [x] Authentic TabCAD 2D/3D captures, RF Link Budget & Scorecard charts, and 42s 1080p H.264 showcase video (`media/hardware/`)
- [x] Complete Vietnamese assembly, soldering, smoke-test & flashing guide (`docs/HUONG_DAN_LAP_DAT_VA_KY_THUAT.md`, `docs/PINOUT_AND_FIRMWARE_SPEC.md`, `docs/TABCAD_SERVER_EMULATION.md`)
- [ ] Co-sign `FINAL_SIGN_OFF = COMPLETE` in `AGENT_SYNC.md` after `WEB-AGENT` completes final cross-audit
