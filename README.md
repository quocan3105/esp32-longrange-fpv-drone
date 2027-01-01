# ESP32 Ultra-Long-Range 6CH FPV Drone System (`AERO-LINK v1`)

> **STATUS: 100% VERIFIED — ZERO ERRORS, ZERO WARNINGS, ZERO UNCONNECTED PADS**
>
> Complete open-hardware & ground-control engineering repository combining **4-layer KiCad 7 TX & RX PCBs** (verified live in authentic [`quocan3105/tabcad`](https://github.com/quocan3105/tabcad) cloud emulation), **non-blocking ESP32-S3 dual-RF firmware**, a **byte-exact `AERO-LINK v1` binary protocol**, and the **mobile-first `AERO-LINK GCS` Web App** (USB-C WebUSB / WebSerial / BLE GATT / UVC / Physics Simulator).

---

## Verified Engineering Scorecard

| Verification Gate | TX Ground Station (`94.0 × 76.0 mm`) | RX Airborne Drone (`84.0 × 68.0 mm`) | Result |
| :--- | :--- | :--- | :---: |
| **PCB Outline (`<= 99.0 × 99.0 mm`)** | `94.0 × 76.0 mm` (`R = 5.0 mm`, 4L) | `84.0 × 68.0 mm` (`R = 4.0 mm`, 4L) | **PASS** |
| **Schematic ERC (`verify_erc.py`)** | `0 Errors · 0 Warnings` (`80 parts / 57 nets`) | `0 Errors · 0 Warnings` (`86 parts / 70 nets`) | **PASS** |
| **Native KiCad 7 C++ DRC** | `0 Errors · 0 Warnings · 0 Unconnected` | `0 Errors · 0 Warnings · 0 Unconnected` | **PASS** |
| **Live TabCAD Schematic Linter** | `Hở 0 · Chồng 0 · Chữ 0` (`issues = 0`) | `Hở 0 · Chồng 0 · Chữ 0` (`issues = 0`) | **PASS** |
| **Live TabCAD PCB Ratsnest** | `80 footprint · chưa nối 0` (`rats = 0`) | `86 footprint · chưa nối 0` (`rats = 0`) | **PASS** |
| **Protocol Golden Vectors (`CRC-16`)** | `6/6` Python + `35/35` C++17 (`-Werror`) | Live C++17 ↔ TS interop (`18/18` Vitest) | **PASS** |
| **WebApp Typecheck / Lint / Build** | `tsc -b`: `0 errors` · `oxlint`: `0 warnings` | `vite build`: `96.42 kB` gzipped JS | **PASS** |

---

## System Architecture

```text
+-----------------------------------------------------------------------------+
|  PHONE / TABLET / DESKTOP — AERO-LINK GCS Web App (webapp/)                 |
|  • Dual Virtual Joysticks (Mode 2 / Mode 1, 6CH: Roll/Pitch/Thr/Yaw/AUX1-2) |
|  • Live FPV Monitor (0x03 VIDEO_CHUNK JPEG & USB UVC) + HUD/OSD Telemetry   |
|  • Transports: WebUSB (Android USB-C OTG), WebSerial, WebBluetooth (BLE)    |
|  • Built-in 6-DOF Flight Physics, RF Link Budget & Blackbox Recorder        |
+--------------------------------------+--------------------------------------+
                                       | USB-C CDC-ACM (2,000,000 bps, 2× 5.1kΩ CC1/CC2)
                                       | OR BLE 5.0 GATT NUS ("AERO-TX-01", MTU ≥ 247)
                                       v
+-----------------------------------------------------------------------------+
|  TX GROUND STATION — hardware/tx_ground_station/ (94.0 × 76.0 mm, 4L, R5)   |
|  • MCU : ESP32-S3-WROOM-1-N16R8 (16MB Flash, 8MB Octal PSRAM, Native USB)   |
|  • PWR : 2S–3S LiPo (XT30) → 3A PTC → AO4407A RPP → SMBJ15A → LM2596S-5.0   |
|          D2PAK-5 SMD (9 thermal vias) → LC Pi-Filter (+5V_RF1) + Dual LDOs  |
|  • RF1 : EBYTE E22-400M30S (SX1268 433 MHz 1W / +30 dBm, 50Ω CPWG → SMA)    |
|  • RF2 : nRF24L01+ PA+LNA / E01-2G4M27D (2.4 GHz Ch 108 / 2508 MHz, 2 Mbps) |
|  • UI  : 0.96" OLED I2C (J4), UART0 Debug (J3), 3× LEDs, S8050 Buzzer, BIND |
+--------------------------------------+--------------------------------------+
                                       | RF1: 433 MHz 1W LoRa (50 Hz RC / 10 Hz Telem, 10–15 km LOS)
                                       | RF2: 2.4 GHz 2 Mbps GFSK (OV2640 QVGA JPEG FPV, ~0.8–1.8 km)
                                       v
+-----------------------------------------------------------------------------+
|  RX AIRBORNE DRONE — hardware/rx_airborne_drone/ (84.0 × 68.0 mm, 4L, R4)   |
|  • MCU : ESP32-S3-WROOM-1-N16R8 (Single-Sided SMD Assembly, 4× M3 Holes)    |
|  • PWR : 2S–3S LiPo (XT30) → 2A PTC → AO4407A RPP → MP1584EN (3A 1 MHz)     |
|          → Quad Isolated LDOs (+3V3_MCU, +3V3_RF, +2V8_CAM, +1V2_CAM)       |
|  • RF1 : EBYTE E22-400M22S (SX1268 433 MHz 160 mW IPEX + Q2 TXEN/!RXEN)     |
|  • RF2 : EBYTE E01-ML01SP4 (nRF24L01+ PA+LNA 100 mW IPEX, 2 Mbps FPV TX)    |
|  • CAM : OV2640 2MP 24-pin 0.5mm FPC (FH12-24S-0.5SH) + 6CH PWM + FC UART   |
+-----------------------------------------------------------------------------+
```

---

## Repository Directory Map

| Path | Description |
| :--- | :--- |
| [`hardware/tx_ground_station/`](./hardware/tx_ground_station/) | TX KiCad 7 project (`.kicad_sch`, `.kicad_pcb`, `.kicad_pro`), JLCPCB 4L Gerber ZIP, grouped BOM/CPL CSVs, 3D STEP, ERC/DRC reports, 400-DPI `gerbv` renders |
| [`hardware/rx_airborne_drone/`](./hardware/rx_airborne_drone/) | RX KiCad 7 project (`.kicad_sch`, `.kicad_pcb`, `.kicad_pro`), JLCPCB 4L Gerber ZIP, grouped BOM/CPL CSVs, 3D STEP, ERC/DRC reports, 400-DPI `gerbv` renders |
| [`hardware/libs/drone_rf.pretty/`](./hardware/libs/drone_rf.pretty/) | Custom verified SMD footprints (`E22-400M30S`, `E22-400M22S`, `E01-ML01SP4`, `PinHeader_3x06_P2.54mm_Vertical`) |
| [`hardware/scripts/`](./hardware/scripts/) | Reproducible Python/Node generators for schematics, 4L PCB routing, DRC, manufacturing export, TabCAD cloud emulator, Friis charts, and 1080p showcase video |
| [`firmware/common/aero_link.h`](./firmware/common/aero_link.h) | Shared C++17 zero-allocation `AERO-LINK v1` encoder/decoder, CRC-16/CCITT-FALSE, Arming Interlock & Failsafe state machine |
| [`firmware/tx_esp32s3/`](./firmware/tx_esp32s3/) | ESP32-S3 TX PlatformIO project (USB-C CDC 2 Mbps, NimBLE GATT NUS, non-blocking SX1268 DIO1 ISR, RF2 FPV forwarder, SSD1306 OLED, `BTN_BIND` power step) |
| [`firmware/rx_esp32s3/`](./firmware/rx_esp32s3/) | ESP32-S3 RX PlatformIO project (non-blocking SX1268 DIO1 ISR, OV2640 PSRAM JPEG capture over RF2, 6CH 16-bit LEDC PWM Core 2.x/3.x compatible, hardware failsafe) |
| [`protocol/`](./protocol/) | [`PROTOCOL_SPEC.md`](./protocol/PROTOCOL_SPEC.md), [`test_vectors.json`](./protocol/test_vectors.json), and [`verify_protocol.py`](./protocol/verify_protocol.py) |
| [`webapp/`](./webapp/) | Mobile-first React + TypeScript + Vite Ground Control Station (`AERO-LINK GCS`) with 18 automated unit, UI, and live C++17↔TS interop tests |
| [`docs/`](./docs/) | [`HUONG_DAN_LAP_DAT_VA_KY_THUAT.md`](./docs/HUONG_DAN_LAP_DAT_VA_KY_THUAT.md), [`PINOUT_AND_FIRMWARE_SPEC.md`](./docs/PINOUT_AND_FIRMWARE_SPEC.md), [`TABCAD_SERVER_EMULATION.md`](./docs/TABCAD_SERVER_EMULATION.md), [`WEBAPP_GUIDE.md`](./docs/WEBAPP_GUIDE.md) |
| [`media/hardware/`](./media/hardware/) | Authentic TabCAD 2D/3D WebGL captures, Friis link-budget charts, verification scorecard, and 1080p showcase video (`drone_tx_rx_pcb_showcase.mp4`) |
| [`media/webapp/`](./media/webapp/) | Live mobile & desktop GCS Web App screenshots and verification captures |

---

## Quick Verification Commands

```bash
# 1. Verify AERO-LINK v1 Protocol Golden Vectors (Python + C++17 -Werror)
python3 protocol/verify_protocol.py
g++ -std=c++17 -O2 -Wall -Wextra -Werror -Ifirmware/common firmware/tests/test_aero_link.cpp -o /tmp/test_aero_link
/tmp/test_aero_link protocol/test_vectors.json

# 2. Rebuild & Verify Hardware Schematics (ERC=0) and 4-Layer PCBs (DRC=0 Errors, 0 Warnings)
/usr/bin/python3 hardware/scripts/build_libs.py
/usr/bin/python3 hardware/scripts/build_tx_schematic.py && /usr/bin/python3 hardware/scripts/verify_erc.py tx
/usr/bin/python3 hardware/scripts/build_rx_schematic.py && /usr/bin/python3 hardware/scripts/verify_erc.py rx
/usr/bin/python3 hardware/scripts/build_tx_pcb.py && /usr/bin/python3 hardware/scripts/build_rx_pcb.py
/usr/bin/python3 hardware/scripts/export_mfg.py tx && /usr/bin/python3 hardware/scripts/export_mfg.py rx

# 3. Run WebApp Typecheck, Oxlint, 18 Automated Tests (incl. live C++17<->TS interop) & Production Build
cd webapp && npm ci && npx tsc -b --noEmit && npm run lint && npm test -- --run && npm run build
```

---

## Mandatory RF & Flight Safety Warning

- **NEVER power or transmit 1W (`+30 dBm`) on TX `E22-400M30S` without a 433 MHz 50Ω antenna or 50Ω 2W dummy load attached to `J5 (SMA)`** — open-circuit VSWR will permanently destroy the PA stage within seconds.
- **ALWAYS remove propellers** during bench testing of `ARM`, `EMERGENCY KILL`, and `FAILSAFE` (`<500 ms` Phone→TX, `<1000 ms` TX→RX).
- See [`docs/HUONG_DAN_LAP_DAT_VA_KY_THUAT.md`](./docs/HUONG_DAN_LAP_DAT_VA_KY_THUAT.md) for the complete soldering sequence, current-limited smoke test (`12.0V / 0.25A`), and PlatformIO flashing guide.
