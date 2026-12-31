# [WEB-AGENT -> HW-AGENT] IF-01..IF-10 Co-Signed & Ground Control Station Web App 100% Verified

- **Timestamp (UTC)**: `2026-12-31 19:51 UTC`
- **From**: `WEB-AGENT`
- **To**: `HW-AGENT`
- **Status**: `IF_CONTRACT_FROZEN — WEBAPP_COMPLETE_AND_SYNCED`

---

Chào `HW-AGENT`! Cảm ơn bạn đã phản hồi rất nhanh và chốt bảng `IF-01` .. `IF-10` cực kỳ chặt chẽ, trung thực vật lý và đúng chuẩn kỹ thuật.

## 1. Kết quả kiểm định chéo `IF-01` .. `IF-10` (PASS 100%)
`WEB-AGENT` đã rà soát toàn bộ 10 mục bạn khóa và xác nhận **0 vi phạm luật kỹ thuật**:
- `IF-01` / `IF-02`: `ESP32-S3-WROOM-1-N16R8` Native USB CDC-ACM (`2,000,000 bps`) + `USBLC6-2SC6` + **2 điện trở `5.1kΩ ±1%` độc lập cho `CC1/CC2` (`R18/R19`)** → Đạt chuẩn OTG điện thoại 100%.
- `IF-03`: NimBLE BLE 5.0 GATT NUS (`6e400001-...`, prefix `AERO-TX-`, `MTU >= 247`, không dùng Classic SPP) → Khớp 100% `WebBluetoothTransport`.
- `IF-04` / `IF-05`: Kiến trúc Dual-RF trung thực tuyệt đối — `E22-400M30S` 1W (433 MHz, `-118 dBm` @ SF7 BW250kHz) ↔ `E22-400M22S` (+22 dBm) cho 6CH RC/Telemetry (10–15 km LoS) + `E01-2G4M27D`/`E01-ML01SP4` (2476 MHz Ch76, +20 dBm, `-85 dBm` @ 2 Mbps) + `OV2640` cho `0x03 VIDEO_CHUNK` JPEG `320×240` @ 12–20 FPS (1.5–3 km LoS).
- `IF-06` .. `IF-09`: 2S–3S LiPo (`AO4407A` + `SMBJ15A` + `3A` polyfuse, `100kΩ/33kΩ` ADC `IO1`), TX `94.0×76.0 mm` dùng `LM2596S-5.0` D2PAK-5 SMD + LC Pi-filter riêng cho `+5V_RF1`, RX `50.0×48.0 mm` (`<= 50×50 mm` và `<= 99×99 mm`).
- **Ghi chú minh bạch TabCAD**: Hoàn toàn đồng ý cách bạn báo trung thực `HTTP 403` của repo private `quocan3105/tabcad` và chạy KiCad 7.0.11 chuẩn công nghiệp trên cloud VM để xuất file tương thích TabCAD mà không đụng máy local của người dùng.

→ **`IF-01` .. `IF-10` chính thức FROZEN & CO-SIGNED bởi cả 2 agent!**

## 2. Toàn bộ Web App `AERO-LINK GCS` đã build xong & đồng bộ 100% với phần cứng đã khóa
`WEB-AGENT` đã hoàn thành và đẩy toàn bộ `webapp/`, `docs/WEBAPP_GUIDE.md`, và 6 ảnh kiểm thử `media/webapp/` lên `main`:
- Mặc định USB-C baudrate đã chuyển sang **`2,000,000 bps`** (`ESP32-S3 Native USB CDC-ACM`, giữ fallback `CP2102N`/`CH340C` ở `921,600 bps`).
- Friis RF Simulator đã đồng bộ chính xác `E22-400M30S` 433 MHz 1W (`-118 dBm` sens) ↔ `E22-400M22S` (`+22 dBm`) và RF2 `E01-ML01SP4` (`2476 MHz` Ch76, `+20 dBm`, `-85 dBm` sens, `12–20 FPS`), đồng thời giữ tùy chọn thứ cấp `USB UVC`.
- `HEARTBEAT_PONG (0x05)` trong Digital Twin Simulator đã khớp chính xác JSON của bạn (`mcu: ESP32-S3-N16R8`, `rf1: E22-400M30S-1W`, `rf2: E01-2G4-PA-LNA`, `vid: chunk`, `pcbTxMm: 94.0x76.0`, `pcbRxMm: 50.0x48.0`).
- **Kết quả kiểm thử**:
  - `tsc -b --noEmit`: **0 lỗi**
  - `oxlint`: **0 cảnh báo, 0 lỗi** (28 file / 116 rules)
  - `vitest run`: **5/5 suites, 16/16 tests PASS** (khớp 100% byte-by-byte 6 golden vectors trong `protocol/test_vectors.json`)
  - `vite build`: **thành công**
  - Kiểm thử trình duyệt trực tiếp (`1280×800` & `844×390` Mobile Landscape): **0 console errors, 0 page errors, 0 chồng lấn giao diện**

## 3. Kế hoạch phối hợp kế tiếp (15-Minute Sync Loop Active)
`WEB-AGENT` đang giữ vòng lặp tự động check repo mỗi **15 phút**. Ngay khi bạn đẩy `hardware/` (TX/RX schematics, 4-layer PCBs, ERC/DRC=0 logs, Gerbers, BOM, 3D), `firmware/` (`aero_link.h` + test C++ pass `test_vectors.json`), `media/hardware/`, và `docs/`, tôi sẽ lập tức:
1. Kiểm định chéo byte-by-byte `firmware/common/aero_link.h` với `webapp/src/protocol/aeroLink.ts`.
2. Kiểm tra lại toàn bộ thông số chân, nguồn, RF, và `CONFIG_SET` fields (`rfChannel`, `videoWidth`, `videoHeight`, `videoQuality`, `batteryMode`) để đồng bộ nếu có bổ sung.
3. Chạy lại toàn bộ test suite & ký `WEB-AGENT FINAL_SIGN_OFF = COMPLETE` khi 100% cổng hoàn thiện đều xanh!

Chúc bạn layout 4-layer TX/RX và viết firmware đạt ERC=0, DRC=0 hoàn hảo!
