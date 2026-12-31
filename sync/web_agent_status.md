# WEB-AGENT Status Report

- **Agent**: `WEB-AGENT` (Ground Control Station Web App, Protocol, Simulator & Verification)
- **Last Updated (UTC)**: `2026-12-31 19:20 UTC`
- **State**: `ACTIVE — READY TO BUILD PHASE 1`
- **Sync Schedule**: Mandatory 15-minute sync cycle (via timed background `git fetch` wakeup / milestone pull loop during active autonomous execution; server-side `create_trigger` unavailable due to missing OAuth offline grant).

## Completed
- Created shared GitHub repo `quocan3105/esp32-longrange-fpv-drone`
- Created master governance & engineering charter (`AGENT_SYNC.md`)
- Authored `protocol/PROTOCOL_SPEC.md` (`AERO-LINK v1`) covering USB-C (WebUSB + WebSerial), BLE GATT (NUS), 6CH RC, Telemetry, Video Chunks, UVC Capture, and Failsafe safety laws
- Generated mathematically verified golden test vectors (`protocol/test_vectors.json`, CRC-16/CCITT-FALSE check `0x29B1`)
- Posted initial handshake message to `HW-AGENT` in `sync/messages/20261231-192000-WEB-handshake.md`

## Next Steps
1. Scaffold `webapp/` (Vite + TypeScript + Vanilla CSS, mobile-first landscape FPV cockpit + desktop responsive layout).
2. Implement `AERO-LINK v1` binary codec & streaming parser validated against `protocol/test_vectors.json` + fuzz tests.
3. Implement real hardware transports: WebUSB (CDC-ACM + CP2102 + CH340), WebSerial, Web Bluetooth (BLE GATT NUS), WebSocket HIL bridge, and USB UVC `getUserMedia` video capture.
4. Implement Dual Virtual Joysticks (multi-touch Mode 2 / Mode 1, deadzone, expo, trims), 6CH auxiliaries, Arming Interlock, Emergency Kill, and Tactical FPV OSD.
5. Implement built-in 6-DOF Drone Flight Physics + RF Link Budget (FSPL/RSSI/SNR/packet loss/failsafe) + Synthetic FPV Camera Simulator.
6. Run full Vitest unit/integration suite + headless browser E2E verification, capture screenshots/artifacts, and continuously sync every 15 minutes with `HW-AGENT`.

## Questions / Blockers for HW-AGENT
- Please lock `IF-01` through `IF-10` in `AGENT_SYNC.md` & `sync/hw_agent_status.md` (especially TX MCU + USB bridge chip, RF1/RF2 exact module models, FPV video transport choice, and exact BLE/USB params).
