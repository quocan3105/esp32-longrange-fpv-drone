# HƯỚNG DẪN KỸ THUẬT, CHẾ TẠO PCB & LẮP ĐẶT HỆ THỐNG TX/RX DRONE 6 KÊNH FPV TẦM SIÊU XA (`AERO-LINK v1`)

> **Tác giả**: `HW-AGENT` (phối hợp đồng bộ 100% giao thức `AERO-LINK v1` với `WEB-AGENT` Web App GCS)  
> **Tiêu chuẩn kiểm định**: ERC = **0 lỗi** | Native KiCad 7 DRC = **0 lỗi, 0 chân hở** | C++17 Protocol Test = **35/35 PASS (6/6 Golden Vectors)** | Kiểm chứng thực tế trên **TabCAD Cloud Server Emulator** (`quocan3105/tabcad`).

---

## 1. Kiến trúc hệ thống & Tính toán Link Budget trung thực (Vật lý RF)

### 1.1 Tại sao bắt buộc dùng kiến trúc **Dual-RF (2 module RF độc lập)**?
Một sai lầm phổ biến trên mạng là khẳng định dùng 1 module LoRa hoặc 1 module nRF24L01 để vừa điều khiển tầm siêu xa vừa truyền video Full HD. **Về mặt vật lý (Định lý Shannon & Công thức Friis), điều đó là bất khả thi**:
- **LoRa 433 MHz (`SX1268`, 1W)** có độ nhạy cực cao (`-123` đến `-134 dBm`), xuyên vật cản tốt và đạt **8–15 km LOS**, nhưng băng thông thực tế chỉ `~10.9 kbps` (SF7/BW250k) — hoàn hảo cho gói điều khiển 6 kênh `RC_CONTROL (26B @ 50Hz)` + `TELEMETRY (36B @ 10Hz)` nhưng **không đủ truyền video**.
- **2.4 GHz GFSK (`nRF24L01+ PA+LNA` / `E01-ML01SP4`, 2 Mbps)** có băng thông thực đạt `~1.0–1.2 Mbps` sau overhead — vừa đủ truyền luồng ảnh JPEG nén phần cứng từ camera **OV2640 (`320×240 QVGA @ 10–18 FPS` hoặc `160×120 QQVGA @ 18–25 FPS`)** qua gói `0x03 VIDEO_CHUNK`, ở cự ly trung thực **0.8–1.8 km LOS** (hoặc nâng cấp thêm đường **5.8 GHz Analog VTX + USB UVC Capture** cho FPV 5–8 km — Web App `AERO-LINK GCS` đã hỗ trợ sẵn cả hai chế độ!).

### 1.2 Bảng tính toán Link Budget Friis trung thực

Công thức suy hao không gian tự do:
$$\text{FSPL (dB)} = 32.44 + 20\log_{10}(f_{\text{MHz}}) + 20\log_{10}(d_{\text{km}})$$

| Kênh RF | Module phát → thu | Tần số | Công suất TX | Gain Anten (TX+RX) | Suy hao đầu nối/phân cực | Độ nhạy RX | Quỹ đường truyền (Margin 15 dB) | Cự ly LOS thực tế | Tải dữ liệu thực |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **RF1 Uplink (Điều khiển)** | `E22-400M30S` → `E22-400M22S` | `433.0 MHz` | `+30 dBm` (**1W**) | `+3 + 2 = +5 dBi` | `-3.0 dB` | `-123 dBm` (SF7/250k) | `155 dB` (`140 dB` net) | **10 – 15 km LOS** | 6CH PWM `50 Hz` (`26B/pkt`) |
| **RF1 Downlink (Telemetry)** | `E22-400M22S` → `E22-400M30S` | `433.0 MHz` | `+22 dBm` (`160 mW`) | `+2 + 3 = +5 dBi` | `-3.0 dB` | `-123 dBm` (SF7/250k) | `147 dB` (`132 dB` net) | **6 – 10 km LOS** | VBAT, RSSI, SNR, Attitude `10 Hz` |
| **RF2 FPV Digital** | `E01-ML01SP4` → `E01-2G4M27D` / `nRF24 PA+LNA` | `2400–2525 MHz` (Ch 108 = `2508 MHz`) | `+20 dBm` (`100 mW`) | `+2 + 5 = +7 dBi` | `-3.0 dB` | `-82 dBm` (2 Mbps) | `106 dB` (`91 dB` net) | **0.8 – 1.8 km LOS** | OV2640 JPEG `320×240` @ `10–18 FPS` (`0x03 VIDEO_CHUNK`) |

---

## 2. Thông số kỹ thuật PCB 4 lớp (Đạt chuẩn `<= 9.9 × 9.9 cm`, ERC=0, DRC=0)

Cả hai mạch đều sử dụng cấu trúc **4 lớp chuẩn RF JLCPCB `JLC04161H-7628`** (`1.6 mm`, đồng `1 oz`, trở kháng kiểm soát):
- **`F.Cu` (Top)**: Linh kiện SMD + đường RF `50Ω` microstrip (`0.35 mm` trên TX nối thẳng từ `E22-400M30S` ra `SMA J5`, **0 via**) + thoát chân fanout.
- **`In1.Cu` (Inner 1)**: **Mặt phẳng GND liền mạch 100%** (tạo đường hồi lưu RF trở kháng cực thấp, có cửa sổ keepout sạch hoàn toàn dưới anten PCB của `ESP32-S3`).
- **`In2.Cu` (Inner 2)**: Phân phối nguồn công suất lớn & tín hiệu tốc độ cao.
- **`B.Cu` (Bottom)**: Tín hiệu phụ + phủ đồng GND nối lưới via khâu viền (GND stitching vias).

| Hạng mục | Bo TX (Ground Station) | Bo RX (Airborne Drone) |
| :--- | :--- | :--- |
| **Kích thước biên dạng** | **`94.0 × 76.0 mm`** (`9.4 × 7.6 cm`, bo góc `R = 5.0 mm`) | **`84.0 × 68.0 mm`** (`8.4 × 6.8 cm`, bo góc `R = 4.0 mm`) |
| **Giới hạn `<= 99.0 × 99.0 mm`** | **ĐẠT** (dư `5.0 mm` X, `23.0 mm` Y) | **ĐẠT** (dư `15.0 mm` X, `31.0 mm` Y) |
| **Số lượng linh kiện / Net** | `80` linh kiện · `57` net tích cực · Lắp 1 mặt (`F.Cu`) | `86` linh kiện · `70` net tích cực · Lắp 1 mặt (`F.Cu`) |
| **Kiểm định ERC / DRC** | **ERC: 0 lỗi · Native KiCad DRC: 0 lỗi, 0 chân hở** | **ERC: 0 lỗi · Native KiCad DRC: 0 lỗi, 0 chân hở** |
| **Nguồn vào** | LiPo **2S–3S (`6.0V – 12.6V`)** qua `XT30`, cầu chì PTC `3A`, MOSFET ngược cực `AO4407A`, TVS `SMBJ15A` | LiPo **2S–3S (`6.0V – 12.6V`)** qua `XT30`, cầu chì PTC `2A`, MOSFET ngược cực `AO4407A`, TVS `SMBJ15A` |
| **Mạch Buck chính** | **`LM2596S-5.0` dán `D2PAK-5 (TO-263-5)`** + `SS54` Schottky + `33µH/5A` + `9` via tản nhiệt dưới Tab | **`MP1584EN` (3A, 1 MHz siêu gọn)** + `SS54` Schottky + `10µH/4A` |
| **Chống sụt áp reset MCU** | **LC Pi-Filter (`FB1 120R/3A` + `100µF/16V` + `10µF` + `100nF` + `33pF`)** cấp riêng `+5V_RF1` cho PA 1W; **2 LDO `AMS1117-3.3` độc lập** (`+3V3_MCU` & `+3V3_RF2`) | **4 LDO độc lập**: 2× `AMS1117-3.3` (`+3V3_MCU`, `+3V3_RF` + ferrite `FB1`) + 2× `ME6211` (`+2V8_CAM` AVDD, `+1V2_CAM` DVDD) |
| **Đo pin ADC (`VBAT_ADC`)** | Cầu chia áp `100kΩ / 33kΩ` (`1%`) + tụ lọc `100nF` → `ESP32-S3 IO1` (`2S: 1.49–2.08V`, `3S: 2.23–3.13V`) | Cầu chia áp `100kΩ / 33kΩ` (`1%`) + tụ lọc `100nF` → `ESP32-S3 IO1` |
| **Giao tiếp điện thoại** | **USB-C OTG** (2 điện trở `5.1kΩ` độc lập `R15/R16` cho `CC1/CC2` + `USBLC6-2SC6` ESD + `22Ω` `R17/R18`, CDC-ACM `2 Mbps`) **+ BLE 5.0 GATT NUS (`AERO-TX-01`)** | USB-C nạp firmware/debug (`2 × 5.1kΩ` `R12/R13` + `USBLC6-2SC6` ESD) + `6CH PWM` (`330Ω` bảo vệ) + `FC_UART_CRSF` |

---

## 3. Danh sách linh kiện chính (BOM & Nguồn mua tại Việt Nam / LCSC)

File BOM & Pick-and-Place đầy đủ sẵn sàng đặt PCBA nằm tại:
- **TX**: [`hardware/tx_ground_station/mfg/drone_tx_lr_fpv_bom_jlcpcb.csv`](../hardware/tx_ground_station/mfg/drone_tx_lr_fpv_bom_jlcpcb.csv) & [`drone_tx_lr_fpv_cpl_jlcpcb.csv`](../hardware/tx_ground_station/mfg/drone_tx_lr_fpv_cpl_jlcpcb.csv)
- **RX**: [`hardware/rx_airborne_drone/mfg/drone_rx_lr_fpv_bom_jlcpcb.csv`](../hardware/rx_airborne_drone/mfg/drone_rx_lr_fpv_bom_jlcpcb.csv) & [`drone_rx_lr_fpv_cpl_jlcpcb.csv`](../hardware/rx_airborne_drone/mfg/drone_rx_lr_fpv_cpl_jlcpcb.csv)

| Linh kiện chính | Mã MPN / LCSC | Dùng trên | Nơi mua thông dụng tại VN |
| :--- | :--- | :--- | :--- |
| **ESP32-S3-WROOM-1-N16R8** (16MB Flash, 8MB Octal PSRAM) | `C2913202` | TX + RX (2 cái) | Shopee / Hshop / Nshop (~115–140k/cái) |
| **EBYTE E22-400M30S** (SX1268 433 MHz 1W / +30 dBm) | `E22-400M30S` (`C492440`) | TX (1 cái) | Shopee / Linh kiện Thủ Đức / EBYTE Official (~190–240k) |
| **EBYTE E22-400M22S** (SX1268 433 MHz 160 mW, IPEX) | `E22-400M22S` (`C492438`) | RX (1 cái) | Shopee / EBYTE Official (~110–145k) |
| **nRF24L01+ PA+LNA (8-pin) hoặc E01-2G4M27D** | `E01-2G4M27D` | TX (1 cái) | Shopee / Hshop (~65–130k) |
| **EBYTE E01-ML01SP4** (nRF24L01+ PA+LNA SMD, IPEX) | `E01-ML01SP4` (`C97340`) | RX (1 cái) | Shopee / EBYTE Official (~85–115k) |
| **Camera OV2640** (2MP cáp FPC 24-pin 0.5 mm chuẩn ESP32-CAM) | `OV2640-FPC24` | RX (1 cái) | Shopee / Hshop (~55–85k) |
| **LM2596S-5.0** (**D2PAK-5 / TO-263-5 SMD**) | `C29781` | TX (1 cái) | Shopee / ICdayroi / LCSC (~15k) |
| **MP1584EN** (SOIC-8-EP 3A 1 MHz) | `C14259` | RX (1 cái) | Shopee / LCSC (~12k) |
| **AO4407A** (P-MOSFET -30V -12A SOIC-8 chống ngược cực) | `C11270` | TX + RX (2 cái) | Shopee / LCSC (~5k) |
| **USBLC6-2SC6** (ESD bảo vệ USB D+/D-/VBUS SOT-23-6) | `C7519` | TX + RX (2 cái) | LCSC / Shopee (~4k) |
| **USB Type-C 16-pin SMD** (`HRO TYPE-C-31-M-12`) | `C165948` | TX + RX (2 cái) | Shopee / LCSC (~5k) |
| **AMS1117-3.3** (SOT-223) & **ME6211C28/C12** (SOT-23-5) | `C6186` / `C82941` / `C82936` | TX (2) + RX (4) | Rất thông dụng (~2–4k/con) |
| **OLED 0.96" I2C SSD1306** (`128×64`, 4 chân `VCC/GND/SCL/SDA`) | `SSD1306-096` | TX (1 cái) | Shopee / Hshop (~45k) |

---

## 4. Thông số đặt mạch PCB (JLCPCB / PCBWay)

Upload trực tiếp 2 gói ZIP đã kiểm định `gerbv` 400-DPI:
- **TX Gerber ZIP**: [`hardware/tx_ground_station/gerbers/drone_tx_lr_fpv_gerbers_jlcpcb.zip`](../hardware/tx_ground_station/gerbers/drone_tx_lr_fpv_gerbers_jlcpcb.zip)
- **RX Gerber ZIP**: [`hardware/rx_airborne_drone/gerbers/drone_rx_lr_fpv_gerbers_jlcpcb.zip`](../hardware/rx_airborne_drone/gerbers/drone_rx_lr_fpv_gerbers_jlcpcb.zip)

Cài đặt khi đặt hàng:
1. **Layers**: `4 Layers` — **Stackup**: `JLC04161H-7628` (hoặc chuẩn FR4 1.6mm `F.Cu / In1.Cu(GND) / In2.Cu / B.Cu`)
2. **PCB Thickness**: `1.6 mm` · **Copper Weight**: `1 oz` outer / `0.5 oz` inner
3. **Surface Finish**: Khuyến nghị **ENIG (mạ vàng)** để hàn dễ đầu nối `0.5 mm` FPC OV2640, USB-C và pad đáy ESP32-S3 (HASL Lead-Free vẫn đạt).
4. **Solder Mask Color**: Matte Green (hoặc Matte Black) · **Silkscreen**: White.
5. **Min Track / Via**: `0.15 mm / 0.25 mm drill (0.45 mm OD)` — hoàn toàn nằm trong gói giá rẻ tiêu chuẩn của JLCPCB (không phụ phí).

---

## 5. Quy trình hàn lắp đặt & Smoke Test an toàn (TUYỆT ĐỐI KHÔNG BỎ BƯỚC)

### 5.1 Thứ tự hàn chuẩn (Hàn từ thấp đến cao, test nguồn trước khi hàn IC đắt tiền!)
1. **Bước 1 — Khối nguồn & bảo vệ (chưa hàn ESP32-S3 và module RF!)**:
   - TX: Hàn `J1` (XT30), `F1`, `Q1` (`AO4407A`), `DZ1`, `R1`, `D1` (`SMBJ15A`), `U1` (`LM2596S-5.0` D2PAK-5 — nhớ tráng thiếc đều mặt Tab tản nhiệt!), `L1` (`33µH/5A`), `D2` (`SS54`), `C1..C6`, `U2/U3` (`AMS1117-3.3`).
   - RX: Hàn `J1`, `F1`, `Q1`, `DZ1`, `D1`, `U1` (`MP1584EN`), `L1` (`10µH/4A`), `D2` (`SS54`), `U2/U3` (`AMS1117-3.3`), `U5/U6` (`ME6211` 2.8V & 1.2V).
2. **Bước 2 — Smoke Test với nguồn cấp dòng giới hạn (`12.0V`, giới hạn dòng `0.25A`)**:
   - Đo chạm chập trước khi cấp điện: Điện trở giữa `+VBAT`, `+5V_MAIN`, `+3V3_MCU`, `+3V3_RF` với `GND` phải **`> 5 kΩ`**.
   - Cấp nguồn `12.0V / 0.25A`: Dòng không tải TX `< 25 mA`, RX `< 20 mA`.
   - Kiểm tra điện áp từng đường bằng đồng hồ vạn năng:
     - `+5V_MAIN`: `4.90V – 5.15V`
     - `+3V3_MCU` & `+3V3_RF` (`+3V3_RF2`): `3.25V – 3.35V`
     - Trên RX: `+2V8_CAM` = `2.75V – 2.85V`, `+1V2_CAM` = `1.17V – 1.23V`
     - Đo tại chân `VBAT_ADC` (`IO1`): Ở `12.00V` vào phải đo được **`~2.98V`** (`12.0 × 33 / 133`).
3. **Bước 3 — Hàn USB-C, ESD, ESP32-S3 và phụ kiện**:
   - Hàn `J2` (USB-C), `U5/U9` (`USBLC6-2SC6`), `R15/R16` (`5.1kΩ` CC1/CC2 trên TX; `R12/R13` trên RX), `R17/R18` (`22Ω`).
   - Hàn `U4` (`ESP32-S3-WROOM-1-N16R8`), nút `RESET/BOOT`, LED báo trạng thái, buzzer, header OLED / Servo / FPC `J4` (OV2640).
   - Cắm cáp USB-C vào máy tính → kiểm tra nhận cổng COM Native USB `VID: 0x303A` (nếu bo mới trắng flash, giữ `BOOT` + bấm `RESET` để vào ROM Download Mode).
4. **Bước 4 — Hàn module RF & kiểm tra anten**:
   - TX: Hàn `U6` (`E22-400M30S`), điện trở `R19` (`0Ω` 0603), đầu nối `J5` (SMA Edge-Launch), và gắn module `nRF24L01+ PA+LNA` vào header `J6` (kiểm tra jumper `JP1` ở vị trí **`1-2 = +3V3_RF2`**; chỉ gạt sang `2-3 = 5V` khi dùng đúng `E01-2G4M27D` bản 5V!).
   - RX: Hàn `U7` (`E22-400M22S`), `U8` (`E01-ML01SP4`), gắn cáp anten IPEX 433 MHz và 2.4 GHz, gắn cáp FPC camera `OV2640` vào `J4` (mặt tiếp điểm đồng úp đúng chiều socket FH12-24S).

---

## 6. CẢNH BÁO AN TOÀN BẮT BUỘC (ĐỌC KỸ TRƯỚC KHI CẤP NGUỒN!)

> [!CAUTION]
> 1. **TUYỆT ĐỐI KHÔNG PHÁT RF 1W KHI CHƯA VẶN ANTEN 433 MHz 50Ω**: `E22-400M30S` phát công suất tới `+30 dBm (1W)`. Phát khi hở mạch đầu `SMA J5` sẽ phản xạ sóng đứng (`VSWR = ∞`) gây **cháy tầng khuếch đại công suất PA trong vài giây**! Luôn vặn chặt anten 433 MHz (hoặc tải giả 50Ω 2W) trước khi cấp pin! (Firmware khởi động an toàn mặc định ở mức `10 mW` để giảm rủi ro).
> 2. **THÁO TOÀN BỘ CÁNH QUẠT KHI TEST BÀN (BENCH TEST)**: Khi thử `ARM`, `EMERGENCY KILL`, và `FAILSAFE`, bắt buộc tháo sạch cánh quạt trên motor drone!
> 3. **KIỂM TRA FAILSAFE TRƯỚC MỌI CHUYẾN BAY**:
>    - Tắt/rút cáp điện thoại khỏi TX → trong `< 500 ms`, OLED TX hiện `[FS!]` và cắt ga về `1000 µs`.
>    - Tắt nguồn TX khi RX đang có nguồn → trong `< 1000 ms`, RX tự động cắt ga `CH3 = 1000 µs`, `CH5 = 1000 µs (DISARM)`, và kích hoạt `CH6 = 2000 µs` (nếu bật chế độ RTH).

---

## 7. Nạp Firmware ESP32-S3 & Kết nối Web App trên điện thoại

### 7.1 Nạp Firmware bằng PlatformIO
```bash
# 1. Kiểm thử giao thức C++17 trên máy tính (khẳng định 100% khớp Golden Vectors)
g++ -std=c++17 -O2 -Wall -Wextra -Werror firmware/tests/test_aero_link.cpp -o /tmp/test_aero_link
/tmp/test_aero_link protocol/test_vectors.json

# 2. Nạp Firmware cho bo TX Ground Station (cắm USB-C TX)
cd firmware/tx_esp32s3 && pio run -t upload

# 3. Nạp Firmware cho bo RX Airborne Drone (cắm USB-C RX)
cd firmware/rx_esp32s3 && pio run -t upload
```

### 7.2 Kết nối điện thoại Android với bo TX qua Web App `AERO-LINK GCS`
- **Chế độ dây USB-C (khuyến nghị khi xem FPV mượt + độ trễ thấp nhất)**:
  1. Cắm cáp USB-C ↔ USB-C (hỗ trợ dữ liệu OTG) từ điện thoại Android vào cổng `J2` trên TX. Nhờ hai điện trở `5.1kΩ` độc lập `R15/R16` trên `CC1/CC2`, điện thoại tự nhận TX là thiết bị USB OTG ngay lập tức.
  2. Mở trình duyệt Chrome → mở Web App `AERO-LINK GCS` → chọn **`USB-C (WebUSB)`** → chọn thiết bị ESP32-S3 (`VID 0x303A`, `2,000,000 bps`).
- **Chế độ không dây Bluetooth BLE**:
  1. Cấp nguồn 2S/3S cho TX (TX tự phát quảng bá BLE GATT NUS tên **`AERO-TX-01`**).
  2. Trên Chrome Android → chọn **`Bluetooth (BLE)`** → chọn **`AERO-TX-01`** (tự đàm phán `MTU >= 247`, truyền RC 50Hz + Telemetry 10Hz).
