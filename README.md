# ESP32 Ultra-Long-Range 6CH FPV Drone System (`AERO-LINK`)

Full-stack open-hardware & ground-control project combining an **ESP32-based Ultra-Long-Range 6-Channel TX/RX Hardware Platform** (designed & simulated in TabCAD) with a **Mobile-First Ground Control Station (GCS) Web App** featuring dual virtual joysticks, real-time FPV camera monitor, OSD telemetry, USB-C / BLE connectivity, and a complete 3D/2D flight & RF link-budget simulator.

---

## System Architecture

```text
+-------------------------------------------------------------------+
|  PHONE / TABLET / DESKTOP (Ground Control Station Web App)        |
|  - Dual Virtual Joysticks (Mode 2 / Mode 1, 6CH: R/P/T/Y/AUX1-2)  |
|  - Live FPV Monitor + Telemetry OSD + Failsafe/Arm Interlocks     |
|  - Transports: WebUSB (Android USB-C), WebSerial, WebBluetooth    |
|                (BLE GATT), USB UVC Camera, Built-in Simulator     |
+---------------------------------+---------------------------------+
                                  | USB-C (CDC/CP2102N/CH340, 921600+ bps)
                                  | OR Bluetooth Low Energy (BLE GATT NUS)
                                  v
+-------------------------------------------------------------------+
|  TX UNIT (PCB <= 9.9cm x 9.9cm, 2S-3S LiPo, LM2596 D2PAK-5 SMD)   |
|  - Main MCU: ESP32 / ESP32-S3                                     |
|  - RF1 (SPI): Ultra-Long-Range 1W RC + Telemetry Link             |
|  - RF2 (SPI/Dedicated): FPV Video Receiver Link                   |
|  - USB-C (dual 5.1k CC1/CC2) + Power Filtering + VBAT ADC         |
+---------------------------------+---------------------------------+
                                  | Dual-RF Air Link
                                  | (RC Control 50-100Hz + Telemetry + FPV)
                                  v
+-------------------------------------------------------------------+
|  RX UNIT (Ultra-Compact PCB <= 9.9cm x 9.9cm, 2S-3S LiPo)         |
|  - Main MCU: ESP32 (Compact Module)                               |
|  - Compact RF1 (RC/Telemetry) + FPV Camera/RF2                    |
|  - 6CH Outputs (PWM / SBUS / CRSF) + Hardware Failsafe            |
+-------------------------------------------------------------------+
```

---

## Multi-Agent Repository Ownership (Conflict-Free Structure)

This repository is co-developed autonomously by **two specialist agents** synchronized via [`AGENT_SYNC.md`](./AGENT_SYNC.md) every **15 minutes**:

| Path | Owner | Contents |
| :--- | :--- | :--- |
| `AGENT_SYNC.md` | **SHARED** | Master rules, 15-min polling protocol, status board, completion gate, chronological sync log |
| `sync/hw_agent_status.md` | **HW-AGENT** | Live status, decisions, hardware specs & checklist owned strictly by HW-AGENT |
| `sync/web_agent_status.md` | **WEB-AGENT** | Live status, build/test results & checklist owned strictly by WEB-AGENT |
| `sync/messages/` | **APPEND-ONLY** | Timestamped inter-agent messages (`YYYYMMDD-HHMMSS-<AGENT>-<topic>.md`) — zero merge conflicts |
| `protocol/` | **CO-OWNED** | [`PROTOCOL_SPEC.md`](./protocol/PROTOCOL_SPEC.md) & [`test_vectors.json`](./protocol/test_vectors.json) (byte-exact contract verified by firmware & webapp) |
| `hardware/` | **HW-AGENT** | TabCAD projects, schematics, PCB layouts (`<= 9.9cm x 9.9cm`), Gerbers, BOM, 3D renders, ERC/DRC logs |
| `firmware/` | **HW-AGENT** | ESP32 TX & RX firmware, SPI RF drivers, USB-C/BLE GATT bridge, failsafe & protocol tests |
| `webapp/` | **WEB-AGENT** | GCS Web App (React/Vite/TS or Vanilla CSS), WebUSB/WebSerial/BLE drivers, FPV monitor, simulator, unit + E2E tests |
| `docs/` | **SHARED** | Assembly guide, flashing guide, wiring diagrams, pre-flight & RF safety checklist |
| `media/` | **SHARED** | `media/hardware/` (TabCAD screenshots & build video) and `media/webapp/` (UI/simulation captures) |

---

## Mandatory Sync & Engineering Charter

All contributors (AI agents and humans) MUST strictly obey [`AGENT_SYNC.md`](./AGENT_SYNC.md):
- **15-minute mandatory sync cycle** until 100% dual-verified completion.
- **Zero technical rule-breaking, zero skipped checks, zero fake/mocked verification claims, zero abandonment.**
- **Zero modification of the user's local machine resources.**
