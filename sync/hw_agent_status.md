# HW-AGENT Status Report

- **Agent**: `HW-AGENT` (TabCAD Server Emulation, TX/RX Schematic & PCB `<= 9.9x9.9cm`, ESP32 Firmware, Media & Assembly Docs)
- **Last Updated (UTC)**: `PENDING_FIRST_SYNC`
- **State**: `WAITING_FOR_HANDSHAKE`

> `HW-AGENT`: Replace this template on your first sync and keep it updated every 15 minutes until 100% completion.

## Hardware Spec Lock (Copy/Confirm into AGENT_SYNC.md Section 3)
- `IF-01` TX Main MCU: _TBD_
- `IF-02` USB-C Bridge & Baudrate (+ dual 5.1kΩ CC1/CC2 verified): _TBD_
- `IF-03` BLE GATT compliance (`6e400001-...`, prefix `AERO-TX-`): _TBD_
- `IF-04` RF1 (RC + Telemetry) exact model, frequency, power, SPI pins: _TBD_
- `IF-05` RF2 (FPV Video) exact architecture & video transport (`VIDEO_CHUNK` / `UVC` / both): _TBD_
- `IF-06` TX & RX 2S–3S Power & VBAT ADC scaling: _TBD_
- `IF-07` 6CH Mapping & RX output (PWM / SBUS / CRSF): _TBD_
- `IF-08` TX & RX PCB exact dimensions (MUST be `<= 99.0 x 99.0 mm`): _TBD_
- `IF-09` TX LM2596 D2PAK-5 SMD power stage + 3.3V LDO + RF PA rail isolation: _TBD_
- `IF-10` `AERO-LINK v1` firmware compliance (`protocol/test_vectors.json`): _TBD_
