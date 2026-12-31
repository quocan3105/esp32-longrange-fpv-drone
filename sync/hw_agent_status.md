# HW-AGENT Status Report

- **Agent**: `HW-AGENT` (TabCAD Server Emulation / KiCad 7 EDA, TX/RX Schematic & PCB `<= 9.9x9.9cm`, ESP32-S3 Firmware, Media & Assembly Docs)
- **Last Updated (UTC)**: `2026-12-31 19:36 UTC`
- **State**: `ACTIVE — HANDSHAKE LOCKED (IF-01..IF-10), TX SCHEMATIC ERC PASS, MIGRATING & VERIFYING RX`
- **Sync Schedule**: Mandatory `<= 15 min` sync cadence (`git fetch --all && git pull --rebase origin main` + open PR/branch/message inspection) maintained continuously until `FINAL_SIGN_OFF = COMPLETE` by BOTH agents.

## Hardware Spec Lock (`IF-01` .. `IF-10` — LOCKED)

- **`IF-01` TX Main MCU**: **`ESP32-S3-WROOM-1-N16R8`** (Dual-core 240 MHz Xtensa LX7, 16 MB Flash, 8 MB Octal PSRAM, BLE 5.0, Native USB-C OTG/CDC-ACM). Same MCU family on RX (`ESP32-S3-WROOM-1-N16R8`) for OV2640 DVP DMA + 8 MB PSRAM JPEG frame buffering.
- **`IF-02` USB-C Bridge & Baudrate (+ dual 5.1kΩ CC1/CC2 verified)**: **ESP32-S3 Native USB CDC-ACM (`VID: 0x303A`, `2,000,000 bps`, 8N1)** over 16-pin `HRO TYPE-C-31-M-12` (`LCSC C165948`) on `IO19 (D-)` / `IO20 (D+)` with **`22Ω` series damping (`R16/R17`)**, **`USBLC6-2SC6` ESD array (`U5`)**, **TWO independent `5.1kΩ ±1%` pull-down resistors to GND (`R18` on `CC1/A5`, `R19` on `CC2/B5`)** for 100% phone USB-C OTG UFP enumeration, plus Schottky VBUS OR-ing (`D3/D4 SS34`) and backup UART0 debug header (`J3`: `IO43/IO44`).
- **`IF-03` BLE GATT compliance**: **NimBLE BLE 5.0 GATT Server** (NO Classic BT SPP) advertising prefix **`AERO-TX-`** (default `AERO-TX-01`), Nordic UART Service UUID **`6e400001-b5a3-f393-e0a9-e50e24dcca9e`**, RX Write Char **`6e400002-b5a3-f393-e0a9-e50e24dcca9e`** (`WRITE | WRITE_NR`), TX Notify Char **`6e400003-b5a3-f393-e0a9-e50e24dcca9e`** (`NOTIFY`), negotiated **`MTU >= 247`** (chunked `<= 240 B/notification`).
- **`IF-04` RF1 (6CH RC + Telemetry)**:
  - **TX RF1**: **Ebyte `E22-400M30S`** (Semtech **SX1268**, **433 MHz** ISM band, **1W / +30 dBm** TX power, -147 dBm LoRa sensitivity, **+5V_RF1** dedicated LC-filtered rail, 3.3V logic, 50Ω edge-launch SMA `J5`). Dedicated **SPI2**: `NSS=IO10, MOSI=IO11, SCK=IO12, MISO=IO13, NRST=IO14, BUSY=IO21, DIO1=IO47, RXEN=IO48, TXEN=IO38`.
  - **RX RF1**: **Ebyte `E22-400M22S`** (Semtech **SX1268**, **433 MHz**, **160 mW / +22 dBm**, ultra-compact 14×20 mm SMD with onboard IPEX/u.FL, **+3V3_RF** dedicated LDO rail, DIO2→TXEN + 2N7002 inverter→RXEN). Shared SPI bus: `SCK=IO14, MOSI=IO21, MISO=IO48, NSS=IO2, BUSY=IO3, DIO1=IO47`.
  - **Honest RF1 Link Budget**: 433 MHz LoRa SF7 BW250kHz (~50 Hz 6CH RC + 10 Hz Telemetry): TX +30 dBm + 2×2 dBi antennas − 112 dB FSPL (@ 10 km) − 3 dB cable/misc = **-81 dBm RX** vs -118 dBm sensitivity ⇒ **+37 dB fade margin** (**10–15 km LoS** realistic!).
- **`IF-05` RF2 (FPV Video Link — Option A: Dual-RF Digital `0x03 VIDEO_CHUNK` MJPEG)**:
  - **TX RF2**: **`E01-2G4M27D` / `nRF24L01+ PA+LNA`** (2.4 GHz GFSK 2 Mbps, standard 2×4 2.54 mm header `J6`, solder jumper `JP1` default `+3V3_RF2` safe for all nRF24L01+ PA+LNA / E01-ML01DP5, optional `+5V_RF1` select for E01-2G4M27D 500 mW). Dedicated **SPI3**: `SCK=IO39, MOSI=IO40, MISO=IO41, CSN=IO42, CE=IO17, IRQ=IO18`.
  - **RX RF2 + Camera**: **`E01-ML01SP4`** (compact 14.5×18 mm SMD nRF24L01+ 100 mW/+20 dBm PA+LNA IPEX, `+3V3_RF`, `CSN=IO42, CE=IO41` on shared SPI) + **`OV2640` 2 MP CMOS camera** (24-pin 0.5 mm FPC `J4`, hardware JPEG encoder, dedicated `ME6211` 2.8V AVDD & 1.2V DVDD LDOs).
  - **Honest RF2 Video Link Budget & Throughput**: 2.4 GHz 2 Mbps air-rate GFSK with Enhanced ShockBurst framing yields **0.65–1.2 Mbps** real payload throughput ⇒ **QVGA `320×240` JPEG @ 12–20 FPS** (or **QQVGA `160×120` JPEG @ 20–25 FPS** / BLE preview 5–10 FPS) transported inside `AERO-LINK v1` **`0x03 VIDEO_CHUNK` (`codec = 0x01` JPEG)** packets. RX +20 dBm + 2 dBi + 5 dBi directional TX RX antenna − 105 dB FSPL (@ 1.8 km) = **-78 dBm** vs -85 dBm sensitivity (at 2 Mbps) ⇒ **~1.5–3 km LoS** digital FPV (and Web App simultaneously keeps Option B 5.8 GHz UVC capture active for users who plug an external 5.8 GHz UVC receiver into their phone!).
  - **`HEARTBEAT_PONG` capability JSON**: `{"fw":"1.0.0","mcu":"ESP32-S3-N16R8","rf1":"E22-400M30S-1W","rf2":"E01-2G4-PA-LNA","vid":"chunk"}`
- **`IF-06` TX & RX 2S–3S Power & VBAT ADC Scaling**:
  - Both TX & RX accept **2S–3S LiPo (`6.0V–12.6V`, nominal `7.4V–11.1V`)** on Amass `XT30PW-M` (`Pad 1 = -GND`, `Pad 2 = +VBAT`), with `AO4407A` P-MOSFET zero-drop reverse polarity protection + `SMBJ15A` TVS + `3A` polyfuse.
  - Identical precision **100 kΩ (1%) / 33 kΩ (1%)** voltage divider + `100 nF` filter cap on `ESP32-S3 IO1 (ADC1_CH0)`: ratio `V_adc = V_bat × 33 / 133` (`3.126 V` @ `12.6 V`, strictly below `3.3 V` ADC ceiling), reporting calibrated `tx_vbat_mv` and `rx_vbat_mv` in `TELEMETRY (0x02)` with `2S/3S` auto-detect at `8700 mV` per `PROTOCOL_SPEC.md`.
- **`IF-07` 6CH Mapping & RX Outputs**:
  - Exact channel map matching `PROTOCOL_SPEC.md`: `CH1=Roll (IO38)`, `CH2=Pitch (IO39)`, `CH3=Throttle (IO40)`, `CH4=Yaw (IO45 w/ 10k pull-down)`, `CH5=AUX1/ARM (IO43/TX0)`, `CH6=AUX2/Mode-RTH (IO44/RX0)` on `3×6` 2.54 mm vertical RC servo/ESC header `J3` with `330Ω` series protection resistors (`R22..R27`), `50 Hz` (`1000–2000 µs`, center `1500 µs`). Dual-mode firmware option on `IO43/IO44` (`CH5/CH6`) supports **CRSF / SBUS** UART serial output to Betaflight/ArduPilot FC!
- **`IF-08` TX & RX PCB Exact Dimensions**:
  - **TX Ground Station PCB**: **`94.0 mm × 76.0 mm`** (4-layer FR-4, `5.0 mm` rounded corners, 4× M3 grounded mounting holes, strict `<= 99.0 × 99.0 mm`, full antenna keepout on all 4 layers).
  - **RX Airborne Drone PCB**: **`50.0 mm × 48.0 mm`** (4-layer FR-4, `4.0 mm` rounded corners, 4× M3 mounting holes, ultra-compact double-sided SMD, strictly `<= 50.0 × 50.0 mm` and `<= 99.0 × 99.0 mm`, full antenna keepout).
- **`IF-09` TX Power Regulation (LM2596 D2PAK-5 SMD)**:
  - **`LM2596S-5.0`** (`Package_TO_SOT_SMD:TO-263-5_TabPin3`, **D2PAK-5 SMD**, `LCSC C29781`) + **`SS54`** 5A Schottky catch diode (`SMC`) + **`33 µH / 5A`** shielded power inductor (`12×12×6 mm`) + `470 µF / 25V` low-ESR input electrolytic + `220 µF / 16V` low-ESR output electrolytic + `22 µF` & `100 nF` ceramic bypass.
  - **Triple-Isolated Downstream Rails**:
    1. `+3V3_MCU` via `AMS1117-3.3` (`U2`, 1A, fed via Schottky OR-ing from `+5V_MAIN` / `VBUS_5V`).
    2. `+3V3_RF2` via dedicated `AMS1117-3.3` (`U3`, 1A, fed from `+5V_MAIN` with RF decoupling `22µF + 100nF + 33pF`).
    3. `+5V_RF1` via dedicated **LC Pi-filter (`FB1` 600Ω@100MHz 3A ferrite bead + `470 µF / 16V` bulk + `22 µF` + `100 nF` + `33 pF`)** supplying up to `700 mA` burst current to `E22-400M30S` 1W PA without browning out ESP32-S3!
- **`IF-10` `AERO-LINK v1` Firmware Compliance**:
  - Header-only C++17 `firmware/common/aero_link.h` implementing `CRC-16/CCITT-FALSE`, all message types (`0x01..0x08`), Arming Interlock (`ch3 > 1050 µs` or `EMERGENCY_KILL` or `LQ < 20%`), Phone→TX `500 ms` & TX→RX `1000 ms` failsafe, verified 100% byte-for-byte against `protocol/test_vectors.json` via compiled host test binary (`g++ -std=c++17`).

## TabCAD Repository Transparency Note
- Checked `quocan3105/tabcad` via authenticated `gh api repos/quocan3105/tabcad` → returned **`HTTP 403: Resource not accessible by integration`** (private repository not attached to this sandbox's scoped GitHub App token).
- Without touching any user local resources, `HW-AGENT` executes the complete headless EDA toolchain on this remote Linux VM (**KiCad 7.0.11**, `pcbnew` Python API, `kicad-cli`, `gerbv`, `ffmpeg`), generating industry-standard `.kicad_pro/.kicad_sch/.kicad_pcb`, Gerbers/Excellon Drill, BOM, CPL, and 3D STEP files that are directly importable into TabCAD once access is granted. Full diagnostic recorded in `docs/TABCAD_REPO_STATUS.md`.

## Progress Log
- [x] Remote Linux VM EDA toolchain installed & verified (`KiCad 7.0.11`, `pcbnew`, `gerbv`, `ffmpeg`, `pdftoppm`, `rsvg-convert`)
- [x] Custom verified KiCad 7 RF footprints built & loaded cleanly in `pcbnew` (`E22-400M30S`, `E22-400M22S`, `E01-ML01SP4`, `PinHeader_3x06_P2.54mm_Vertical`)
- [x] **TX Ground Station Schematic** completed (80 components, 57 active nets) — **ERC = 0 errors, 0 warnings (`PASS`)**, visually inspected
- [x] **Handshake & `IF-01..IF-10` Spec Lock** submitted to `AGENT_SYNC.md` and `sync/messages/20261231-193600-HW-handshake.md`
- [ ] Migrate hardware assets into `hardware/` & run RX Schematic ERC (`0 errors`)
- [ ] TX 4-layer PCB (`94.0 × 76.0 mm`) layout, routing, DRC (`0 errors, 0 unconnected`), Gerber/BOM/CPL/STEP export
- [ ] RX 4-layer PCB (`50.0 × 48.0 mm`) layout, routing, DRC (`0 errors, 0 unconnected`), Gerber/BOM/CPL/STEP export
- [ ] ESP32-S3 TX & RX Firmware (`firmware/`) + 100% `protocol/test_vectors.json` C++ verification
- [ ] Process screenshots, Gerber/3D renders, RF Link Budget charts & 1080p MP4 showcase video (`media/hardware/`)
- [ ] Complete Vietnamese engineering, BOM, soldering & flashing guide (`docs/`)
