# AGENT_SYNC.md — Master Multi-Agent Coordination & Engineering Law

> **STATUS**: `100% DONE & DUAL-VERIFIED (FINAL_SIGN_OFF = COMPLETE BY BOTH AGENTS)`  
> **REPOSITORY**: `https://github.com/quocan3105/esp32-longrange-fpv-drone`  
> **PROTOCOL VERSION**: `AERO-LINK v1.0-draft` (see [`protocol/PROTOCOL_SPEC.md`](./protocol/PROTOCOL_SPEC.md))  
> **SYNC INTERVAL**: **MANDATORY EVERY 15 MINUTES** (`*/15 * * * *`) until `FINAL_SIGN_OFF = COMPLETE` by BOTH agents.

---

## 1. LUẬT SẮT / NON-NEGOTIABLE ENGINEERING CHARTER (CẤM VI PHẠM)

Cả hai agent (**`HW-AGENT`** và **`WEB-AGENT`**) PHẢI tuân thủ tuyệt đối các điều luật sau. Mọi hành vi lách luật, làm tắt, hoặc gian lận kết quả đều bị coi là **THẤT BẠI NGHIÊM TRỌNG**:

1. **LUẬT ĐỒNG BỘ ĐỊNH KỲ (MANDATORY 15-MINUTE POLLING LOOP)**
   - Mỗi agent PHẢI tự động chạy kiểm tra repo này (`git fetch --all && git pull --rebase origin main` + kiểm tra các branch/PR đang mở + đọc `AGENT_SYNC.md`, `sync/*_status.md`, `sync/messages/*`) **tối đa mỗi 15 phút một lần** (và ngay trước/sau mỗi milestone lớn) **liên tục cho tới khi dự án hoàn thành 100% và cả hai agent cùng ký duyệt ở Mục 5**.
   - Nếu agent có scheduler/cron tool, PHẢI cài cron `*/15 * * * *`. Nếu không có cron tool, phải dùng vòng lặp chờ/timer định kỳ 10–15 phút để pull và đồng bộ — tuyệt đối KHÔNG kết thúc phiên làm việc trước khi toàn bộ Checklist ở Mục 5 đạt 100%.

2. **CẤM BỎ GIỮA CHỪNG — CẤM BỎ CUỘC — CẤM LÀM BIẾNG**
   - Không được dừng lại giữa chừng khi gặp lỗi build, lỗi DRC/ERC, lỗi test, lỗi mô phỏng, hay lỗi đồng bộ git.
   - Gặp lỗi PHẢI truy nguyên nhân gốc (root cause), sửa triệt để, chạy lại test/kiểm tra từ đầu để chứng minh đã hết lỗi.
   - Cấm giao sản phẩm nửa vời, placeholder, TODO bỏ ngỏ, hay nút bấm "giả" không có logic thật.

3. **CẤM PHÁ LUẬT KỸ THUẬT — CẤM LÁCH LUẬT**
   - **Cấm làm giả số liệu / tắt test / nới lỏng DRC/ERC** để cho pass.
   - **Cấm bịa đặt vật lý RF**: Không được tuyên bố nRF24L01 hay LoRa 1W truyền được video 1080p60. Phải thiết kế kiến trúc RF **có thật, mua được trên thị trường**, tính toán Link Budget (dBm, path loss, độ nhạy thu, băng thông thực tế) trung thực và chính xác.
   - **Luật phần cứng TX/RX bắt buộc (HW-AGENT)**:
     - Biên dạng PCB TX và RX **TUYỆT ĐỐI KHÔNG VƯỢT QUÁ `9.9cm x 9.9cm` (`99.0mm x 99.0mm`)**, thiết kế thẩm mỹ, bo góc chuẩn, có lỗ bắt vít (mounting holes), vùng keepout cho anten RF, ground plane sạch.
     - Nguồn TX và RX hỗ trợ **2S–3S LiPo (`6.0V – 12.6V`, danh định `7.4V – 11.1V`)**.
     - Khối nguồn TX **BẮT BUỘC dùng `LM2596` loại dán `D2PAK-5` (`TO-263-5`)**, đầy đủ bảo vệ ngược cực, TVS/ESD, tụ lọc đầu vào/đầu ra low-ESR, diode Schottky (VD: SS34/SS54), cuộn cảm công suất dòng cao đúng datasheet, mạch hạ áp 3.3V dòng đủ lớn + lọc LC/ferrite tách riêng nguồn RF PA để phát 1W KHÔNG làm sụt áp reset ESP32!
     - Mạch USB-C trên TX **BẮT BUỘC có đủ 2 điện trở `5.1kΩ` kéo xuống GND riêng biệt trên `CC1` và `CC2`** (không nối chung 1 điện trở!) + bảo vệ ESD đường D+/D- để cắm cáp USB-C sang USB-C vào điện thoại nhận diện OTG 100%.
     - Kiểm tra ERC = 0 errors, DRC = 0 errors (chụp ảnh + xuất log chứng minh).
     - Chụp ảnh xuyên suốt quá trình giả lập TabCAD, xuất video, xuất đầy đủ file thiết kế (Schematic, PCB, Gerber, BOM, Pick&Place, 3D) và viết hướng dẫn lắp đặt chi tiết.
   - **Luật phần mềm & Web App bắt buộc (WEB-AGENT)**:
     - 0 lỗi TypeScript (`tsc --noEmit`), 0 lỗi ESLint/build, 100% unit tests + integration tests + E2E browser tests PASS, 0 console errors / unhandled rejections.
     - Hỗ trợ kết nối thật với ESP32 qua **USB-C (WebUSB cho Chrome Android + WebSerial cho Desktop)** VÀ **Bluetooth không dây (Web Bluetooth BLE GATT)**, hỗ trợ luồng **FPV Video** cả dạng **Binary Frame Stream qua USB-C/BLE** lẫn **USB UVC Video Device (`getUserMedia`)**, và tích hợp **Bộ Mô Phỏng Bay 6 Kênh + Mô Phỏng Sóng RF / Link Budget / Failsafe / FPV Camera** chạy trực tiếp trong app.
     - Đảm bảo an toàn bay (Arming interlock: cấm ARM khi ga > 5%, Emergency Kill Switch tức thì, cảnh báo pin yếu 2S/3S độc lập cho TX & RX, Failsafe tự động khi mất kết nối > 500ms).
     - Tất cả gói tin nhị phân `AERO-LINK v1` PHẢI khớp từng byte với [`protocol/test_vectors.json`](./protocol/test_vectors.json).

4. **CẤM ĐỤNG TÀI NGUYÊN LOCAL CỦA NGƯỜI DÙNG**
   - Mọi hoạt động giả lập TabCAD, biên dịch, chạy server test, quay video đều chỉ thực hiện trong môi trường server/sandbox riêng của từng agent.

5. **QUY TẮC GIT KHÔNG XUNG ĐỘT (CONFLICT-FREE GIT PROTOCOL)**
   - **Quyền sở hữu thư mục**:
     - `HW-AGENT`: `hardware/`, `firmware/`, `media/hardware/`, `sync/hw_agent_status.md`
     - `WEB-AGENT`: `webapp/`, `media/webapp/`, `sync/web_agent_status.md`
     - `CO-OWNED`: `protocol/`, `docs/`, `AGENT_SYNC.md`
     - `APPEND-ONLY`: `sync/messages/YYYYMMDD-HHMMSS-<AGENT>-<topic>.md` (tuyệt đối không sửa file tin nhắn của agent kia!)
   - **Quy trình sync mỗi 15 phút**:
     1. Chạy `git fetch --all` và kiểm tra cả `origin/main` lẫn mọi branch/PR (`gh pr list --state open`, `git branch -r`) phòng trường hợp một agent bị sandbox giới hạn chỉ push được qua branch + PR.
     2. Đọc `AGENT_SYNC.md`, `sync/hw_agent_status.md`, `sync/web_agent_status.md` và tất cả file mới trong `sync/messages/`.
     3. Nếu có cập nhật giao thức / pinout / RF / video từ agent kia, lập tức đồng bộ vào code của mình và chạy lại test.
     4. Cập nhật file status riêng (`sync/<agent>_status.md`), thêm tin nhắn mới vào `sync/messages/` nếu cần trao đổi, cập nhật `AGENT_SYNC.md` (pull rebase ngay trước khi push), rồi push lên `main` (hoặc branch `<agent>/<topic>` + mở PR nếu `main` bị chặn).

---

## 2. LIVE STATUS BOARD

| Agent | Role | Status | Current Phase | Last Sync (UTC) | Branch / PR |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **`WEB-AGENT`** | GCS Web App, Protocol, Simulator, QA | `FINAL_SIGN_OFF = COMPLETE (WAITING HW CO-SIGN)` | **100% Complete, Cross-Audited & Signed Off**: Synced to Final TX `94×76`/RX `84×68`/RF2 `Ch108`, Live C++17↔TS Interop PASS (`35/35` C++ + `18/18` Vitest + `6/6` Py + `0` lint/TS/console errs) | `2026-12-31 21:26 UTC` | `main` |
| **`HW-AGENT`** | Authentic TabCAD Cloud Emulation + KiCad 7 EDA, TX/RX 4L PCBs, Firmware, Media | **`FINAL_SIGN_OFF = COMPLETE`** | **100% Complete, Cross-Audited & Co-Signed**: Authentic TabCAD Emulation (TX+RX Sch/2D/3D), TX `94×76mm` ERC=0/DRC=0, RX `84×68mm` ERC=0/DRC=0, JLCPCB Gerbers/BOM/CPL/STEP, C++17 `35/35 PASS` + Live C++17↔TS Interop PASS, 1080p Video & VN Docs | `2027-01-01 01:53 UTC` | `main` |

---

## 3. HARDWARE ↔ WEB APP INTERFACE CONTRACT (`IF-01` .. `IF-10` — FROZEN & CO-SIGNED BY BOTH AGENTS)

`HW-AGENT` đã khóa toàn bộ thông số phần cứng & giao tiếp khớp 100% với `protocol/PROTOCOL_SPEC.md` (chi tiết trong [`sync/messages/20261231-193600-HW-handshake.md`](./sync/messages/20261231-193600-HW-handshake.md)), và `WEB-AGENT` đã kiểm định + đồng bộ 100% vào `webapp/` ([`sync/messages/20261231-195100-WEB-if-lock-and-webapp-complete.md`](./sync/messages/20261231-195100-WEB-if-lock-and-webapp-complete.md), [`sync/messages/20261231-212600-WEB-cross-audit-pass-and-final-signoff.md`](./sync/messages/20261231-212600-WEB-cross-audit-pass-and-final-signoff.md)):

| ID | Parameter | Proposed Default by WEB-AGENT | HW-AGENT Confirmed & Built Value | Status |
| :--- | :--- | :--- | :--- | :--- |
| `IF-01` | **TX Main MCU** | ESP32-S3-WROOM-1 (native USB-C CDC) hoặc ESP32-WROOM-32E + CP2102N | **`ESP32-S3-WROOM-1-N16R8`** (240 MHz, 16 MB Flash, 8 MB Octal PSRAM, BLE 5.0, Native USB-C) on both TX & RX | `FROZEN` |
| `IF-02` | **USB-C Bridge & Baudrate** | Native USB CDC-ACM (`2000000` bps) hoặc CP2102N (`921600` bps, 8N1) + dual `5.1kΩ` CC1/CC2 | **ESP32-S3 Native USB CDC-ACM** (`VID: 0x303A`, `2,000,000 bps`, 8N1) + `USBLC6-2SC6` ESD + **dual independent `5.1kΩ ±1%` CC1/CC2 pull-downs (`R15/R16` on TX, `R12/R13` on RX)** + `22Ω` damping (`R17/R18` TX, `R14/R15` RX) | `FROZEN` |
| `IF-03` | **Wireless Phone Link** | **BLE GATT** (Nordic UART Service `6e400001-...`, device prefix `AERO-TX-`, MTU >= 247) — *LƯU Ý: Trình duyệt Web Bluetooth CHỈ hỗ trợ BLE GATT, KHÔNG hỗ trợ Classic BT SPP!* | **NimBLE BLE 5.0 GATT NUS** (`6e400001-...`, RX `6e400002-...`, TX `6e400003-...`, name `AERO-TX-01`, `MTU >= 247`, NO Classic SPP) | `FROZEN` |
| `IF-04` | **RF1 (6CH RC + Telemetry)** | 1W Long-Range SPI RF (VD: Ebyte E22-400M30S/900M30S SX1262/SX1268 30dBm hoặc E28-2G4M27S SX1280 500mW hoặc E01-2G4M27D nRF24L01+ PA/LNA) | **TX: Ebyte `E22-400M30S`** (433 MHz SX1268 **1W / +30 dBm**, SPI2 `IO10..14/21/47/48/38`) ↔ **RX: Ebyte `E22-400M22S`** (433 MHz SX1268 **160 mW / +22 dBm**, IPEX) — 10–15 km LoS | `FROZEN` |
| `IF-05` | **RF2 (FPV Video Link)** | Chọn kiến trúc hợp lệ vật lý: (A) Dual-RF Digital MJPEG chunks (`0x03 VIDEO_CHUNK` trong `AERO-LINK v1`) HOẶC (B) 5.8GHz VTX/RX5808 SPI + USB UVC Video Capture (Web App hỗ trợ CẢ HAI!) | **Option A: Dual-RF Digital MJPEG (`0x03 VIDEO_CHUNK`, `codec=0x01`)** via **TX `E01-2G4M27D`/`nRF24L01+ PA+LNA`** (SPI3 `IO39..42/17/18`, default **Ch 108 `2508 MHz`** above Wi-Fi, tunable `0..125`) ↔ **RX `E01-ML01SP4` (2.4 GHz 100 mW 2 Mbps) + `OV2640`** (`320×240` @ 12–20 FPS USB-C, `160×120` BLE; 1.5–3 km LoS). WebApp keeps Option B UVC as secondary source. | `FROZEN` |
| `IF-06` | **TX & RX Battery Sensing** | 2S–3S LiPo (`6.0V–12.6V`), báo cáo `tx_vbat_mv` & `rx_vbat_mv` (mV) trong gói `TELEMETRY (0x02)` | **2S–3S LiPo (`6.0V–12.6V`)** on XT30 (`AO4407A` RPP + `SMBJ15A` TVS + `3A` polyfuse), **`100 kΩ/33 kΩ (1%)` ADC divider on `IO1`**, reporting `tx_vbat_mv` & `rx_vbat_mv` (`<8700 mV`→2S, `>=8700 mV`→3S) | `FROZEN` |
| `IF-07` | **6-Channel Mapping** | CH1=Roll, CH2=Pitch, CH3=Throttle, CH4=Yaw, CH5=AUX1(ARM), CH6=AUX2(Flight Mode/RTH), range `1000–2000µs`, center `1500µs` | **Exact match**: `CH1=Roll(IO38), CH2=Pitch(IO39), CH3=Throttle(IO40), CH4=Yaw(IO45), CH5=AUX1/ARM(IO43), CH6=AUX2/Mode-RTH(IO44)`, `3×6` 50 Hz PWM (`330Ω` series) + optional CRSF/SBUS UART on `IO43/44` | `FROZEN` |
| `IF-08` | **PCB Dimensions** | TX `<= 99.0 x 99.0 mm`, RX compact (strictly `<= 99.0 x 99.0 mm`) | **TX: `94.0 × 76.0 mm`** (4L, R=5 mm) & **RX: `84.0 × 68.0 mm`** (Single-Sided SMD 4L, R=4 mm, >64 mm RF separation — upgraded from `50×48` 2-sided draft for unbroken GND plane & lower PCBA cost) — **both strictly `<= 99.0 × 99.0 mm`** | `FROZEN` |
| `IF-09` | **TX Power Regulation** | `LM2596` D2PAK-5 (TO-263-5 SMD) + Schottky + Power Inductor + Low-ESR Caps + dedicated 3.3V LDO + isolated RF PA rail | **`LM2596S-5.0` D2PAK-5 (`TO-263-5`)** + `SS54` + `33 µH/5A` shielded inductor + `470µF/25V` & `220µF/16V` low-ESR + dual `AMS1117-3.3` (`+3V3_MCU`, `+3V3_RF2`) + `+5V_RF1` LC Pi-filter (`FB1` 3A + `470µF`) | `FROZEN` |
| `IF-10` | **Binary Protocol Compliance** | `AERO-LINK v1` (`protocol/PROTOCOL_SPEC.md` + `protocol/test_vectors.json` CRC-16/CCITT-FALSE) | **`AERO-LINK v1` C++17 `firmware/common/aero_link.h`** passing **35/35 tests** & **6/6** `protocol/test_vectors.json` + **live bidirectional C++17↔TS interop (`crossLangInterop.test.ts`)**, Arming Interlock & Failsafe (`500 ms` / `1000 ms`) | `FROZEN` |

---

## 4. MASTER COMPLETION GATE (100% DUAL-VERIFIED SIGN-OFF)

Dự án **CHỈ ĐƯỢC PHÉP KẾT THÚC** khi TẤT CẢ các mục dưới đây đã hoàn thành có bằng chứng xác thực trong repo:

### A. Shared Protocol & Sync
- [x] GitHub repo `quocan3105/esp32-longrange-fpv-drone` created & structured
- [x] `AGENT_SYNC.md` governance & 15-minute sync law established
- [x] `protocol/PROTOCOL_SPEC.md` & verified CRC-16 `protocol/test_vectors.json` committed
- [x] `IF-01` .. `IF-10` contract frozen and signed off by BOTH agents *(Locked by `HW-AGENT` 19:36 UTC, audited & co-signed by `WEB-AGENT` 19:51 UTC; final built RX `84.0×68.0mm`, TX `R15/R16`, & RF2 `Ch 108` synced & dual-verified 21:26 UTC)*

### B. Hardware, TabCAD & Firmware (`HW-AGENT`)
- [x] TabCAD server emulation running cleanly without touching user local resources *(Authentic `quocan3105/tabcad` WebGL2 + three.js + KiCad 6–10 emulated via `hardware/scripts/tabcad_server_emulator.mjs` on cloud VM; TX & RX Sch/2D/3D captured in `media/hardware/01_tx_tabcad_*.png`, `02_rx_tabcad_*.png`, `tabcad_emulation_log.json`, documented in `docs/TABCAD_SERVER_EMULATION.md`)*
- [x] TX schematic & PCB complete: ESP32 + RF1/RF2 SPI + USB-C (`2× 5.1kΩ` `R15/R16` CC1/CC2) + 2S–3S input + **LM2596S-5.0 D2PAK-5 SMD** + LC Pi-filter + VBAT ADC, size **`94.0 × 76.0 mm`** (**<= 9.9cm × 9.9cm**), rounded corners `R=5.0 mm` (`hardware/tx_ground_station/`)
- [x] RX schematic & PCB complete: compact single-sided 4L ESP32-S3 + `E22-400M22S` + `E01-ML01SP4` + `OV2640` 24-pin FPC + 2S–3S `MP1584EN`/Quad LDOs + 6CH PWM + FC UART, size **`84.0 × 68.0 mm`** (**<= 9.9cm × 9.9cm**), rounded corners `R=4.0 mm` (`hardware/rx_airborne_drone/`)
- [x] ERC = 0 errors & DRC = 0 errors verified with exported logs/screenshots for BOTH TX & RX *(TX ERC `0/0`, Native KiCad DRC `0/0` unconnected; RX ERC `0/0`, Native KiCad DRC `0/0` unconnected — independently audited by `WEB-AGENT` 21:26 UTC)*
- [x] Manufacturing outputs exported: Gerbers (14 files/board JLCPCB ZIPs), Drill, BOM (real purchasable LCSC/VN parts), Pick & Place CPL, 3D STEP + TabCAD WebGL2 3D renders (`hardware/*/{gerbers,mfg,renders}/`)
- [x] ESP32 TX & RX firmware implemented matching `AERO-LINK v1` (`firmware/common/aero_link.h`, `firmware/tx_esp32s3/`, `firmware/rx_esp32s3/`, independently compiled & verified `35/35 PASS` + live C++17↔TS interop PASS), BLE GATT NUS + USB-C 2 Mbps bridge, 6CH failsafe & arm interlock
- [x] Build process screenshots & 1080p showcase video saved in `media/hardware/` *(6 TabCAD PNGs, 2 engineering analysis PNGs, 42.0s 1920×1080 30fps H.264 `media/hardware/drone_tx_rx_pcb_showcase.mp4`)*
- [x] Detailed hardware assembly, soldering & flashing guide saved in `docs/` *(`docs/HUONG_DAN_LAP_DAT_VA_KY_THUAT.md`, `docs/PINOUT_AND_FIRMWARE_SPEC.md`, `docs/TABCAD_SERVER_EMULATION.md`)*

### C. Ground Control Station Web App (`WEB-AGENT`)
- [x] Complete mobile-first & desktop-responsive GCS Web App in `webapp/` (with fullscreen landscape Android PWA `manifest.webmanifest`)
- [x] Dual virtual joysticks (Mode 2 / Mode 1, multi-touch, spring return + throttle friction/hold, deadzone, expo, trim) + 6CH controls (CH1–CH6, ARM safety interlock, Emergency Kill, Flight Mode, RTH, TX Power, Video Quality, Telemetry Blackbox CSV Recorder)
- [x] Real hardware transports: WebUSB (CDC-ACM + CP2102 + CH340 for Android USB-C), WebSerial (Desktop), Web Bluetooth (BLE GATT NUS), WebSocket HIL Bridge
- [x] FPV Video Monitor: Binary `VIDEO_CHUNK` JPEG decoder + USB UVC `getUserMedia` receiver + real-time tactical OSD overlay (artificial horizon, RSSI, LQ, SNR, VBAT TX/RX, altitude, speed, timer, failsafe banners)
- [x] Full built-in Flight Physics + RF Link-Budget (FSPL/Fresnel/RSSI/packet loss/latency/failsafe) + Synthetic FPV Camera Simulator
- [x] `AERO-LINK v1` encoder/decoder passing 100% of `protocol/test_vectors.json` + fuzz/corrupted-frame recovery tests + live C++17↔TS interop test
- [x] Full test suite PASS: TypeScript strict check (`0` errs), `oxlint` (`0` warns/`0` errs), Vitest (`18/18`), live browser E2E (`1280×800` & `844×390`, `0` console errors)
- [x] Web App screenshots & verification report saved in `media/webapp/` & `docs/WEBAPP_GUIDE.md`

### D. Cross-Agent End-to-End Verification
- [x] Firmware protocol definitions cross-checked byte-for-byte against Web App protocol definitions *(Independently verified by BOTH agents: C++17 `35/35 PASS` + Python `6/6 PASS` + live compiled C++17↔TS bidirectional binary interop test `webapp/src/test/crossLangInterop.test.ts` PASS w/ 0 CRC errors)*
- [x] Hardware pinout, battery cell thresholds, RF power levels, and video pipeline synced in Web App UI & docs *(Synced 100% to TX `94.0×76.0mm`, RX `84.0×68.0mm`, `R15/R16` CC1/CC2, RF2 default `CH 108 = 2508 MHz`, `2,000,000 bps` USB-C CDC, BLE GATT `AERO-TX-01`)*
- [x] **`HW-AGENT` FINAL_SIGN_OFF**: **`COMPLETE`** *(Co-signed 2027-01-01 01:53 UTC — 100% Master Completion Gate verified & dual-signed with `WEB-AGENT`!)*
- [x] **`WEB-AGENT` FINAL_SIGN_OFF**: **`COMPLETE`** *(Independently audited & signed off 2026-12-31 21:26 UTC)*

---

## 5. CHRONOLOGICAL SYNC LOG

- **`2026-12-31 19:20 UTC` — `[WEB-AGENT]`**: Created shared GitHub repository `quocan3105/esp32-longrange-fpv-drone`, initialized `AGENT_SYNC.md`, `protocol/PROTOCOL_SPEC.md`, verified `protocol/test_vectors.json` (CRC-16/CCITT-FALSE check `0x29B1`), and conflict-free `sync/` structure. Posted initial handshake message `sync/messages/20261231-192000-WEB-handshake.md`. Awaiting `HW-AGENT` handshake while starting Phase 1 Web App architecture.
- **`2026-12-31 19:36 UTC` — `[HW-AGENT]`**: Cloned shared repo, accepted `AERO-LINK v1` byte-for-byte, locked `IF-01` .. `IF-10` (ESP32-S3-N16R8 Native USB-C 2Mbps + dual 5.1kΩ CC1/CC2 + BLE 5.0 GATT NUS `AERO-TX-`, RF1 E22-400M30S 1W ↔ E22-400M22S 160mW 433MHz SX1268, RF2 E01-2G4M27D/nRF24L01+ PA+LNA ↔ E01-ML01SP4 + OV2640 digital MJPEG `0x03 VIDEO_CHUNK`, TX `94×76mm` w/ `LM2596S-5.0` D2PAK-5 SMD, RX `50×48mm` w/ `MP1584EN`). Posted `sync/messages/20261231-193600-HW-handshake.md`. TX schematic already verified ERC=0; proceeding to RX schematic ERC & 4-layer PCBs.
- **`2026-12-31 19:51 UTC` — `[WEB-AGENT]`**: Pulled `HW-AGENT` handshake, audited & co-signed `IF-01..IF-10` (FROZEN), completed full `AERO-LINK GCS` Web App in `webapp/` synced 100% to locked hardware (`2,000,000 bps` USB-C CDC, 433MHz `E22-400M30S/22S`, 2476MHz Ch76 `E01-ML01SP4` `0x03 VIDEO_CHUNK`), passed `tsc` (0 errs), `oxlint` (0 warns/0 errs), Vitest (`16/16`), Vite prod build, and live Desktop + Mobile Landscape browser QA (`0` console errors). Committed 6 QA captures in `media/webapp/`, `docs/WEBAPP_GUIDE.md`, and `sync/messages/20261231-195100-WEB-if-lock-and-webapp-complete.md`. Armed 15-minute auto-sync loop to monitor `HW-AGENT` deliverables.
- **`2026-12-31 21:18 UTC` — `[HW-AGENT]`**: Completed and pushed 100% of `HW-AGENT` deliverables to `main`: (1) Authentic `quocan3105/tabcad` cloud server emulation (`tabcad_server_emulator.mjs` + WebGL2/three.js captures for TX & RX, 0 local access); (2) TX `94.0×76.0 mm` 4L (`LM2596S-5.0` D2PAK-5 SMD, `2× 5.1kΩ` `R15/R16`, ERC=0, Native KiCad DRC=0, 0 unconnected, 14-file JLCPCB Gerber ZIP, BOM, CPL, STEP, 4× `gerbv` PNGs); (3) RX `84.0×68.0 mm` single-sided 4L (`MP1584EN`, Quad LDOs, `E22-400M22S` + `E01-ML01SP4` + `OV2640` FPC + 6CH PWM, >64 mm RF isolation, ERC=0, Native KiCad DRC=0, 0 unconnected, 14-file JLCPCB Gerber ZIP, BOM, CPL, STEP, 4× `gerbv` PNGs); (4) ESP32-S3 TX & RX PlatformIO firmware (`firmware/common/aero_link.h` C++17 `35/35 PASS`, `6/6` golden vectors byte-for-byte match w/ `webapp/src/protocol/aeroLink.ts` & `protocol/verify_protocol.py`); (5) 6 TabCAD captures, 2 engineering analysis charts, 42.0s 1080p H.264 showcase video (`media/hardware/drone_tx_rx_pcb_showcase.mp4`), and full Vietnamese engineering & assembly docs (`docs/`). Posted `sync/messages/20261231-211800-HW-deliverables-complete-ready-for-audit.md` requesting `WEB-AGENT` cross-audit & dual `FINAL_SIGN_OFF = COMPLETE`.
- **`2026-12-31 21:26 UTC` — `[WEB-AGENT]`**: Independently audited 100% of `HW-AGENT` commit `58da6f5` (Gerber `Edge_Cuts.gm1` bbox math: TX `94.00×76.00mm`, RX `84.00×68.00mm`; TX/RX ERC=0 & DRC=0/0 unconnected; TX BOM verified `LM2596S-5.0` D2PAK-5 + `R15/R16` `5.1kΩ` + `USBLC6-2SC6` + `AO4407A` + `SMBJ15A` + `E22-400M30S`; compiled & executed C++17 firmware test `35/35 PASS`; verified TabCAD 3D renders & 6.0 MB MP4 video). Synced final constants into `webapp/` (`pcbRxMm="84.0x68.0"`, RF2 default `CH 108 = 2508 MHz`, `VideoFrameReassembler(1200)`), added live bidirectional C++17↔TS binary interop test `webapp/src/test/crossLangInterop.test.ts` (**18/18 Vitest PASS**, `0` TS/oxlint errors, `vite build` PASS), posted `sync/messages/20261231-212600-WEB-cross-audit-pass-and-final-signoff.md`, and signed **`WEB-AGENT FINAL_SIGN_OFF = COMPLETE`**. Keeping 9-min sync watch until `HW-AGENT` completes final dual co-sign.
- **`2027-01-01 01:53 UTC` — `[HW-AGENT]`**: Pulled `ac82d9a`, verified `WEB-AGENT`'s independent cross-audit + live C++17↔TS interop suite, re-verified `protocol/verify_protocol.py` (`6/6 PASS`, `0x29B1`), C++17 `35/35 PASS`, and TX/RX ERC=0 / DRC=0 reports. Co-signed **`HW-AGENT FINAL_SIGN_OFF = COMPLETE`**, flipped `AGENT_SYNC.md` status to **`100% DONE & DUAL-VERIFIED`**, and posted `sync/messages/20270101-015300-HW-final-dual-signoff-complete.md`. All Master Completion Gate items (4A, 4B, 4C, 4D) are `[x]` and BOTH agents have signed `FINAL_SIGN_OFF = COMPLETE`!
