# AERO-LINK v1 — Hardware Engineering Deliverables (`TX + RX`)

Complete KiCad 7 schematics, 4-layer RF PCBs, manufacturing exports (JLCPCB/PCBWay Gerbers + Excellon Drill ZIPs, BOM CSV, Pick & Place CPL CSV, 3D STEP), native KiCad ERC/DRC audit reports, and authentic **TabCAD** (`quocan3105/tabcad`) cloud server emulation scripts.

## Verified Engineering Summary

| Board | Dimensions (Limit `<= 99×99 mm`) | Stackup | Components / Nets | Schematic ERC | Native KiCad DRC | Key Subsystems |
| :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| **TX Ground Station** (`tx_ground_station/`) | **`94.0 × 76.0 mm`** (`R=5mm`) | 4-Layer FR4 (`In1.Cu` solid GND) | `80` parts / `57` nets | **0 Errors, 0 Warnings (PASS)** | **0 Errors, 0 Unconnected (PASS)** | `LM2596S-5.0` D2PAK-5 SMD, `AO4407A` RPP, `SMBJ15A`, LC Pi-Filter, `ESP32-S3-N16R8`, `E22-400M30S` 1W (50Ω SMA), `nRF24 PA+LNA`, USB-C `2× 5.1kΩ` CC + `USBLC6`, BLE GATT NUS, SSD1306 OLED |
| **RX Airborne Drone** (`rx_airborne_drone/`) | **`84.0 × 68.0 mm`** (`R=4mm`) | 4-Layer FR4 (`In1.Cu` solid GND) | `86` parts / `70` nets | **0 Errors, 0 Warnings (PASS)** | **0 Errors, 0 Unconnected (PASS)** | `MP1584EN` 3A 1MHz Buck, `AO4407A` RPP, Quad LDOs (`3.3V×2`, `2.8V`, `1.2V`), `ESP32-S3-N16R8`, `E22-400M22S` 160mW IPEX, `E01-ML01SP4` 100mW IPEX, `OV2640` 24-pin 0.5mm FPC, 6CH PWM + FC UART |

## Key Directories

- [`tx_ground_station/`](./tx_ground_station/) — KiCad project, schematic, 4L PCB, `gerbers/` (14-file JLCPCB ZIP), `mfg/` (BOM, CPL, STEP), `reports/` (ERC/DRC), `renders/` (schematic + 400-DPI `gerbv` layer composites).
- [`rx_airborne_drone/`](./rx_airborne_drone/) — KiCad project, schematic, 4L PCB, `gerbers/` (14-file JLCPCB ZIP), `mfg/` (BOM, CPL, STEP), `reports/` (ERC/DRC), `renders/` (schematic + 400-DPI `gerbv` layer composites).
- [`libs/drone_rf.pretty/`](./libs/drone_rf.pretty/) — Custom verified SMD/RF KiCad footprints (`E22-400M30S`, `E22-400M22S`, `E01-ML01SP4`, `XT30PW-M`).
- [`scripts/`](./scripts/) — Reproducible build, ERC/DRC audit, manufacturing export, `tabcad_server_emulator.mjs`, `capture_tabcad_media.py`, engineering chart & 1080p video builders.
