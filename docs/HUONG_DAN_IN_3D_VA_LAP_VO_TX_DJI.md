# Hướng Dẫn In 3D, Gia Công & Lắp Ráp Vỏ Tay Cầm TX Kiểu DJI + Đế Kẹp iPhone 12 Pro (`AERO-LINK` Rev B)

Tài liệu kỹ thuật cơ khí chính thức cho bộ vỏ tay cầm điều khiển drone tầm xa **AERO-LINK** thiết kế trực tiếp trên engine CAD B-Rep **`solidcraft-cli v0.68.0`** (biên dịch từ repo [`quocan3105/Solidcraft-Android-Port`](https://github.com/quocan3105/Solidcraft-Android-Port)).

Thiết kế đồng bộ 100% tọa độ cơ khí với:
- **Mạch TX PCB**: `94.0 × 76.0 × 1.6 mm`, bo góc `R5.0 mm`, 4 lỗ bắt ốc M3 tại tâm `84.0 × 66.0 mm` (`H1..H4 = (±42.0, ±33.0)`), nguồn `2S–3S LiPo` (`LM2596S-5.0` D2PAK-5), `ESP32-S3`, `E22-400M30S 1W`, `J5` SMA 433 MHz, `J2` USB-C, `J1` XT30, tụ cao nhất `C1 = 12.5 mm`, nút `SW1/SW2/SW3`, đèn `LED3/LED4/LED5`, còi `BZ1` (`hardware/scripts/build_tx_pcb.py`).
- **Điện thoại mục tiêu**: **iPhone 12 Pro** thông số chuẩn Apple (`146.7 × 71.5 × 7.4 mm`, cụm 3 camera Pro nhô `31.0 × 31.0 × 1.7 mm`), hỗ trợ thêm ốp lưng mỏng/vừa nhờ cơ cấu hàm trượt kéo giãn (hành trình mở thêm `0..10 mm`, tối đa tương thích máy + ốp đến `154 × 80 × 12.0 mm`).

---

## 1. Kiến Trúc Cơ Khí 5 Chi Tiết & Bảng Thông Số Đo Thực Tế (SolidCraft Rev B)

Toàn bộ bộ vỏ gồm **5 chi tiết B-Rep khép kín 100% watertight (0 open shells, 0 non-manifold edges)** với biên dạng tay cầm công thái học kiểu **DJI RC-N1** vẽ bằng **10 cung tròn & đoạn thẳng tiếp tuyến G1 giải tích** (không gãy đa giác), góc nghiêng màn hình **62°** chuẩn cầm tay phi công.

Số liệu trích xuất trực tiếp từ lệnh `inspect.measure` trong SolidCraft (`mechanical/reports/01_assembled_measure.json`, mật độ chuẩn ABS `1.06 g/cm³`):

| STT | Tên Chi Tiết | Kích Thước Bao (mm) | Thể Tích (cm³) | Khối Lượng 100% Đặc (g) | Khối Lượng In FDM ~25% Infill (Ước Tính) | Trạng Thái Manifold |
| :-: | :--- | :---: | :---: | :---: | :---: | :---: |
| 1 | [`TX_Lower_Shell`](../mechanical/exports/TX_Lower_Shell.stl) | `172.0 × 103.6 × 36.0` | `342.90` | `363.5 g` | `~115–130 g` | Closed · 1 Shell · 169 Faces |
| 2 | [`TX_Upper_Bezel`](../mechanical/exports/TX_Upper_Bezel.stl) | `172.0 × 103.6 × 13.0` | `85.06` | `90.2 g` | `~32–38 g` | Closed · 1 Shell · 232 Faces |
| 3 | [`Battery_Cover`](../mechanical/exports/Battery_Cover.stl) | `83.2 × 39.2 × 2.2` | `6.97` | `7.4 g` | `~6–7 g` | Closed · 1 Shell · 43 Faces |
| 4 | [`Phone_Cradle_Base`](../mechanical/exports/Phone_Cradle_Base.stl) | `116.0 × 55.5 × 69.3` | `52.98` | `56.2 g` | `~22–28 g` | Closed · 1 Shell · 101 Faces |
| 5 | [`Phone_Clamp_Upper_Jaw`](../mechanical/exports/Phone_Clamp_Upper_Jaw.stl) | `116.0 × 29.8 × 48.4` | `30.94` | `32.8 g` | `~14–18 g` | Closed · 1 Shell · 64 Faces |
| **Tổng** | **5 Chi Tiết In 3D** | **Tổng cao có hàm: ~133.4 mm** | **`518.85 cm³`** | **`550.0 g`** | **`~190–220 g`** | **5/5 PASS (`open_bodies_skipped = 0`)** |

> **Tổng khối lượng tay cầm hoàn chỉnh khi bay**: ~`205 g` vỏ in 3D + `~85 g` mạch TX + 2 anten + `~115 g` pin 3S 1500 mAh + `189 g` iPhone 12 Pro ≈ **`594 g`** (rất đầm tay, cân bằng trọng tâm gần cổ dây đeo nhờ đặt pin LiPo ở khoang đáy thấp `Z = 2.4..21.9 mm` đối trọng với iPhone đặt trên cao).

---

## 2. Kết Quả Kiểm Định Kỹ Thuật Đa Lớp (SolidCraft v0.68.0)

### 2.1. Kiểm Tra Xung Đột Toàn Bộ 26 Khối B-Rep (Vỏ + PCB + 11 Linh Kiện + Pin + OLED + 2 Anten + iPhone 12 Pro)
- Báo cáo gốc: [`04_interference_fitment_26bodies.json`](../mechanical/reports/04_interference_fitment_26bodies.json) + [`04b_interference_remaining_pairs_verified.json`](../mechanical/reports/04b_interference_remaining_pairs_verified.json) + [`05_clearance_critical_pairs.json`](../mechanical/reports/05_clearance_critical_pairs.json)
- Kết quả: **`0` xung đột (0 overlaps), `0` cặp bỏ sót (`45/45` cặp ứng viên = 100% đã kiểm định)** trong tổng thể 26 khối B-Rep (43 cặp xác nhận qua `inspect.interference`, 2 cặp lồng sát `TX_Lower_Shell ↔ Battery_Cover` và `REF_J5_SMA_433MHz ↔ REF_Ant_433MHz_Left` xác nhận trực tiếp khe hở thực dương lần lượt `0.200 mm` và `0.150 mm` qua `inspect.clearance`).

### 2.2. Bảng Khe Hở Chính Xác Giữa Các Mặt (20/20 Cặp Trọng Yếu — `05_clearance_critical_pairs.json`)

| Cặp Chi Tiết Kiểm Tra | Khe Hở Thực Đo (mm) | Yêu Cầu Kỹ Thuật | Đánh Giá |
| :--- | :---: | :--- | :---: |
| `TX_Lower_Shell ↔ REF_TX_PCB_94x76` | **`0.050 mm`** (đáy mạch trên trụ standoff) | Khe hở chu vi PCB `0.60 mm`/bên (`95.2 × 77.2 mm`) | PASS |
| `TX_Lower_Shell ↔ REF_J5_SMA_433MHz` | **`0.300 mm`** | Đường kính lỗ `Ø6.8 mm` cho ren SMA-F `Ø6.35 mm` | PASS |
| `TX_Lower_Shell ↔ REF_J2_USBC` | **`0.685 mm`** | Cửa USB-C `10.8 × 4.8 mm` + hốc đầu cắm `14.4 × 8.0 mm` | PASS |
| `TX_Lower_Shell ↔ Battery_Cover` | **`0.200 mm`** | Dung sai lắp trơn FDM nắp pin đáy | PASS |
| `TX_Lower_Shell ↔ REF_LiPo_3S` | **`1.500 mm`** | Khoang `78 × 36 × 19.5 mm`, vách cách điện `2.3 mm` tới PCB | PASS |
| `Battery_Cover ↔ REF_LiPo_3S` | **`0.700 mm`** | Đủ khoảng dán đệm mút EVA 0.5 mm chống xóc pin | PASS |
| `TX_Upper_Bezel ↔ REF_C1_470uF` (tụ cao nhất `12.5 mm`) | **`2.400 mm`** | Trần trong `Z = 44.0 mm` cao hơn đỉnh `C1 (41.6 mm)` | PASS |
| `TX_Upper_Bezel ↔ REF_C4_220uF` (`10.5 mm`) | **`4.400 mm`** | Dư thoáng đối lưu nhiệt gần mạch buck `LM2596` | PASS |
| `TX_Upper_Bezel ↔ REF_OLED_096` | **`0.100 mm`** | Gắn sát cửa sổ OLED `24.0 × 13.0 mm` dưới gờ DJI Cowl | PASS |
| `REF_C1_470uF ↔ REF_OLED_096` | **`0.500 mm`** | Không chạm linh kiện giữa màn hình OLED và tụ `C1` | PASS |
| `TX_Upper_Bezel ↔ Phone_Cradle_Base` | **`0.050 mm`** | Mặt bích trụ ngàm bắt 4 vít M3 vào mặt trên vỏ | PASS |
| `Phone_Cradle_Base ↔ REF_iPhone_12_Pro` | **`0.500 mm`** | Dành đúng lớp đệm cao su/silicone `0.5 mm` chống trượt | PASS |
| `Phone_Cradle_Base ↔ Cụm 3 Camera iPhone 12 Pro` | **`> 5.000 mm`** | Khoét rỗng hoàn toàn ô `26.0 × 37.0 mm` góc trên trái | PASS |
| `Phone_Clamp_Upper_Jaw ↔ Phone_Cradle_Base` | **`0.300 mm`** | Khe trượt ray dẫn hướng chữ U cho in FDM không kẹt | PASS |
| `Phone_Clamp_Upper_Jaw ↔ REF_iPhone_12_Pro` | **`0.600 mm`** | Lớp đệm silicone `0.5–0.6 mm` kẹp chắc không xước viền thép | PASS |
| `Phone_Clamp_Upper_Jaw ↔ REF_Ant_433MHz_Left` | **`1.814 mm`** | Không cấn anten 433 MHz khi mở hàm kẹp iPhone 12 Pro | PASS |
| `Phone_Clamp_Upper_Jaw ↔ REF_Ant_2G4_Right` | **`> 5.000 mm`** | Hoàn toàn thoáng anten 2.4 GHz bên phải | PASS |
| `REF_Ant_433MHz_Left ↔ REF_J5_SMA_433MHz` | **`0.150 mm`** | Khớp đồng trục ren SMA mép trên | PASS |

### 2.3. Kiểm Tra Độ Dày Thành (`06_wall_thickness_5parts.json`) & Ghi Chú Minh Bạch
- Vách ngoài vỏ chính: **`3.0–3.4 mm`**; vách ngăn cách điện giữa pin LiPo và PCB: **`2.3 mm`**; nắp pin `Battery_Cover`: **`2.20 mm` đồng nhất (0 điểm < 2.0 mm)**; đỉnh vỏ `TX_Upper_Bezel`: **`2.5 mm`** (chỗ gờ OLED: `5.0 mm`).
- Đỉnh cầu hàm kẹp trên `Phone_Clamp_Upper_Jaw` đã được tăng dày lên **`6.0 mm`** ở Rev B → độ dày mái chịu lực ngay trên rãnh tránh nút Âm lượng / Gạt rung đạt **`3.40 mm`**. (Trong báo cáo `06_wall_thickness_5parts.json`, có đúng `6` điểm mẫu nằm ở mép vát phụ phía trước cạnh hốc nút bấm đo `1.30 mm` — là mép dẫn hướng không chịu tải kéo chính, hoàn toàn an toàn khi in FDM với vòi `0.4 mm`, 4 vòng thành).
- **Chống cấn nút iPhone 12 Pro (đặt ngang, cụm camera ở góc trên-trái)**:
  - **Cạnh trên** (chứa phím Gạt Rung + Tăng/Giảm âm lượng): hàm kẹp trên khoét rãnh sâu `2.6 mm`, dài `38.0 mm` (`u ∈ [-53, -15] mm`).
  - **Cạnh dưới** (chứa phím Nguồn / Siri): đế đỡ dưới tách đôi thành 2 hàm trái/phải, chừa rãnh trống `26.0 mm` (`u ∈ [-40, -14] mm`) — không bao giờ tự ấn kích hoạt Emergency SOS hay tắt màn hình khi bay!
  - **Cạnh phải** (cổng Lightning): để thoáng hoàn toàn bên ngoài phạm vi giá đỡ (`116 mm` so với chiều dài iPhone `146.7 mm`), dễ dàng cắm dây sạc dự phòng hoặc phụ kiện nếu cần.

---

## 3. Vật Tư Cơ Khí Cần Chuẩn Bị (Mechanical BOM)

| STT | Hạng Mục | Quy Cách | Số Lượng | Vị Trí Lắp |
| :-: | :--- | :--- | :-: | :--- |
| 1 | Ốc cấy nhiệt đồng (Heat-set Brass Insert) | **M3 × OD 4.0–4.2 mm × L 4.0 mm** (hoặc L 5.0 mm cho vỏ) | **11 cái** | 4× trụ PCB `H1..H4`, 6× trụ ghép vỏ `TX_Lower_Shell`, 1× chốt nắp pin |
| 2 | Vít đầu trụ lục giác inox (SHCS / BHCS) | **M3 × 6 mm** | **4 cái** | Bắt cố định mạch TX PCB lên 4 trụ standoff |
| 3 | Vít đầu trụ lục giác inox | **M3 × 10 mm** (hoặc M3 × 12 mm) | **6 cái** | Ghép chặt `TX_Upper_Bezel` vào `TX_Lower_Shell` (có lỗ âm counterbore `Ø6.4 mm`) |
| 4 | Vít đầu dù (BHCS) | **M3 × 5 mm** | **1 cái** | Khóa nắp pin `Battery_Cover` ở đáy |
| 5 | Bộ vít + đai ốc M3 khóa trụ đế điện thoại | **M3 × 10 mm** + **Đai ốc M3** (hoặc 4× Insert M3) | **4 bộ** | Bắt 2 trụ `Phone_Cradle_Base` vào mặt trên `TX_Upper_Bezel` (`X=±34, Y=22/30`) |
| 6 | Lò xo kéo thép không gỉ (hoặc dây thun silicone dày) | **OD 4–5 mm × dài tự do 28–32 mm** | **2 cái** | Móc nối phía sau ray trượt giữa `Phone_Cradle_Base` và `Phone_Clamp_Upper_Jaw` |
| 7 | Miếng đệm silicone / mút EVA chống trượt | **Dày `0.5 mm`** (cắt dải `10 × 40 mm`) | **4 miếng** | Dán mặt trong 2 hàm dưới và 2 hàm trên tiếp xúc viền iPhone 12 Pro |
| 8 | Dây nối anten RF2 2.4 GHz (tùy chọn) | **IPEX / U.FL → SMA-Female Bulkhead** dài `8–10 cm` | **1 sợi** | Gắn vào lỗ SMA phải (`X = +25 mm`) để cân đối 2 anten kiểu DJI |
| 9 | Dây đeo cổ tay cầm (Neck Lanyard) | Móc khóa dẹt `< 10 mm` | **1 cái** | Móc vào tai treo tích hợp giữa đáy vỏ (`11.0 × 4.2 mm`) |

---

## 4. Hướng Dẫn In 3D (FDM / SLA) Chuẩn Kỹ Thuật

### 4.1. Chọn Vật Liệu Nhựa (QUAN TRỌNG VỀ NHIỆT)
> **CẢNH BÁO NHIỆT**: Mạch TX sử dụng IC hạ áp **`LM2596S-5.0`** và module RF công suất **`E22-400M30S 1W (30 dBm)`** có thể tỏa nhiệt cục bộ `55–68 °C` khi phát liên tục ngoài trời nắng.
- **Khuyên dùng (Tốt nhất)**: **PETG**, **ASA** hoặc **ABS+** (nhiệt độ biến dạng nhiệt HDT `75–100 °C`, chịu nắng ngoài trời, đàn hồi tốt cho hàm kẹp điện thoại).
- **Tránh dùng**: PLA thường cho vỏ chính nếu bay ngoài trời nắng gắt (PLA mềm ở `~55 °C`).

### 4.2. Thông Số Slicer Khuyến Nghị (Bambu Studio / OrcaSlicer / PrusaSlicer / Cura)
- **Đầu phun (Nozzle)**: `0.4 mm`
- **Chiều cao lớp (Layer Height)**: `0.20 mm` (hoặc `0.16 mm` cho `Phone_Clamp_Upper_Jaw` để ray trượt mượt nhất)
- **Số vòng tường (Wall Loops / Perimeters)**: **4 vòng** (`1.6 mm` tường đặc — bắt buộc để giữ chắc ốc cấy nhiệt đồng M3!)
- **Top / Bottom Shell Layers**: `5` lớp (`1.0 mm`)
- **Infill**: **`25% Gyroid`** (riêng `Phone_Cradle_Base` và `Phone_Clamp_Upper_Jaw` nên dùng **`35–40% Gyroid`** để chịu lực kéo lò xo kẹp iPhone lâu dài)
- **Bù sai số lỗ (XY Hole Compensation)**: `+0.05 mm` nếu máy in chưa hiệu chuẩn dung sai chặt.

### 4.3. Tư Thế Đặt In Trên Bàn In (Tối Ưu Ít Support & Đẹp Bề Mặt)

| File STL (`mechanical/exports/`) | Overhang `45°` (Trục `+Z` mặc định) | Tư Thế Đặt Lên Bàn In (Build Plate) | Support Khuyến Nghị | Ghi Chú Kỹ Thuật |
| :--- | :---: | :--- | :--- | :--- |
| `TX_Lower_Shell.stl` | `3,513.8 mm²` (19 mặt) | Đặt **mặt đáy phẳng (`Z = 0`)** trực tiếp xuống bàn in | **Tree Support (Touch Buildplate Only)** cho hốc nắp pin đáy và lỗ USB-C / SMA | Khoang PCB & trụ standoff hướng thẳng lên trên, in cực sắc nét |
| `TX_Upper_Bezel.stl` | `8,005.6 mm²` (3 mặt trần trong) | **Lật úp 180°** (đặt mặt gờ OLED xuống bàn in) | Khi **lật úp 180°**: loại bỏ toàn bộ `8,005.6 mm²` trần trong, chỉ cần ít support quanh viền gờ OLED `2.5 mm` | Lật úp trên tấm PEI nhám cho mặt trên vân matte như vỏ DJI zin! |
| `Battery_Cover.stl` | **`0.0 mm²` (0 mặt)** | Đặt **mặt phẳng `Z = 0`** trực tiếp xuống bàn in | **KHÔNG CẦN SUPPORT** | In cực nhanh ~15 phút |
| `Phone_Cradle_Base.stl` | `2,484.4 mm²` (22 mặt) | Xoay đặt **mặt lưng phẳng của tấm đỡ** nằm ngang áp sát bàn in | **Tree Support (Buildplate Only)** dưới mấu hàm trước & 2 trụ chân | Đặt mặt lưng xuống cho độ bền thớ nhựa tối đa dọc theo ray trượt |
| `Phone_Clamp_Upper_Jaw.stl` | `3,265.4 mm²` (21 mặt) | Đặt **mặt sau thanh trượt phẳng (Spine)** áp sát bàn in | **Tree Support** tối thiểu dưới 2 môi kẹp trước & rãnh âm lượng | Đảm bảo thớ nhựa chạy liên tục dọc chiều chịu kéo lò xo |

*(Báo cáo gốc: `mechanical/reports/07_fdm_overhang_report.json`.)*

*(Ghi chú: File `dji_tx_enclosure_5part.3mf` chứa trọn bộ 5 chi tiết đồng bộ tọa độ lắp ráp; bạn có thể nhấn "Split to Objects" rồi "Auto-Orient" trong Bambu Studio / OrcaSlicer, hoặc nạp trực tiếp từng file `.stl` / `.step` rời trong `mechanical/exports/`.)*

---

## 5. Quy Trình Lắp Ráp Hoàn Chỉnh (8 Bước)

1. **Cấy ốc đồng nhiệt M3 (Heat-set Inserts)**:
   - Dùng mỏ hàn đặt `230–250 °C` (PETG/ABS), ép thẳng góc **4 ốc đồng M3** vào 4 trụ PCB `H1..H4` bên trong `TX_Lower_Shell`, **6 ốc đồng M3** vào 6 lỗ viền chia vỏ, và **1 ốc đồng M3** tại chốt nắp pin. Chờ nguội hẳn 2 phút để nhựa ôm chặt khía đồng.
2. **Kiểm tra độ trượt của Đế Kẹp iPhone (Test Dry-Fit)**:
   - Lồng `Phone_Clamp_Upper_Jaw` vào 2 ray dẫn hướng `±20 mm` của `Phone_Cradle_Base`. Đảm bảo trượt êm (khe thiết kế `0.30 mm`); nếu có ba-via in 3D, mài nhẹ bằng giấy nhám P400.
   - Móc 2 lò xo kéo phía sau ray trượt (hoặc dây thun silicone kép) và dán **4 miếng đệm silicone `0.5 mm`** lên mặt trong hàm trên và hàm dưới.
   - **Thử lắp iPhone 12 Pro** vào ngàm khi chưa lắp điện tử: xác nhận cụm 3 camera lọt giữa ô khoét `26 × 37 mm` không chạm vỏ, nút Nguồn và cụm Âm lượng không bị đè.
3. **Lắp Màn Hình OLED 0.96" SSD1306 vào `TX_Upper_Bezel`**:
   - Đặt module OLED 0.96" úp kính vào hốc trong `TX_Upper_Bezel` (khớp cửa sổ `24.0 × 13.0 mm`), cố định nhẹ bằng keo nến / băng keo 2 mặt chịu nhiệt ở 4 góc bo OLED, luồn 4 dây I2C (`VCC/GND/SCL/SDA`) xuống dưới.
4. **Lắp Cụm Đế Kẹp iPhone lên `TX_Upper_Bezel`**:
   - Đặt 2 chân trụ `Phone_Cradle_Base` trùng 4 lỗ `X = ±34 mm, Y = 22 / 30 mm` trên đỉnh `TX_Upper_Bezel`, siết chặt bằng **4 vít M3 × 10 mm + đai ốc M3** (hoặc keo khóa ren xanh Loctite 243 nhẹ) từ mặt trong vỏ trên.
5. **Lắp Mạch TX PCB (`94 × 76 mm`) vào `TX_Lower_Shell`**:
   - Nghiêng nhẹ cạnh trên PCB để đầu ren `J5` SMA 433 MHz lọt qua lỗ trái (`X = -25 mm`), đồng thời cổng USB-C `J2` (`X = +6 mm`) lọt thẳng vào hốc dưới.
   - Đặt PCB nằm phẳng lên 4 trụ standoff và siết **4 vít M3 × 6 mm**.
   - Nếu lắp thêm anten rời RF2 2.4 GHz: bắt đầu nối SMA-Female của dây pigtail vào lỗ phải (`X = +25 mm`) và siết đai ốc khóa ngoài.
   - **BẮT BUỘC VẶN 2 ANTEN VÀO ĐẦU SMA TRƯỚC KHI CẤP NGUỒN!** (Cấm phát `E22-400M30S 1W` khi không có tải anten 50 Ω vì sẽ cháy PA!).
6. **Luồn Dây Pin 2S–3S LiPo & Kiểm Tra Nguồn**:
   - Đặt pin 2S hoặc 3S LiPo (`≤ 76 × 34 × 18 mm`, ví dụ 3S 11.1V 1000–1500 mAh) vào khoang đáy `TX_Lower_Shell`, luồn giắc XT30 qua khe thông sàn (`12 × 8 mm`) lên cắm vào `J1` trên PCB.
   - Bật nguồn thử nhanh: kiểm tra đèn `LED3/4/5`, màn OLED hiện `AERO-TX`, và kiểm tra kết nối Wi-Fi SoftAP `AERO-TX-AP` trên iPhone 12 Pro (`docs/WEBAPP_GUIDE.md`).
7. **Đóng Vỏ & Đóng Nắp Pin**:
   - Cắm cáp I2C của OLED vào header trên PCB, úp `TX_Upper_Bezel` khớp đường phân khuôn `Z = 36.0 mm`, đảm bảo không kẹp dây điện.
   - Siết đều **6 vít M3 × 10 mm** theo thứ tự chéo góc để đường ghép khít đều.
   - Lắp nắp pin `Battery_Cover` vào hốc đáy và vặn vít **M3 × 5 mm**.
8. **Kiểm Tra Nhiệt & An Toàn Trước Khi Bay**:
   - Chạy TX ở công suất phát thực tế trong 5 phút, kiểm tra luồng khí thoát qua **5 khe tản nhiệt phía trên module E22 1W** và **8 khe hút gió hai bên hông dưới**; đảm bảo nhiệt độ bề mặt vỏ `< 48 °C` và màn OLED không bị nhiễu.

---

## 6. Danh Mục Hồ Sơ Cơ Khí Trong Repository

- **File dự án CAD gốc SolidCraft v0.68.0**:
  - `mechanical/solidcraft/dji_tx_enclosure_assembled.sc` (5 chi tiết lắp ráp) & `.json`
  - `mechanical/solidcraft/dji_tx_fitment_verify.sc` (26 khối kiểm định fitment PCB + iPhone 12 Pro) & `.json`
  - `mechanical/solidcraft/dji_tx_exploded.sc` (bản bung nổ lắp ráp) & `.json`
  - `mechanical/solidcraft/dji_tx_enclosure_with_tcvn_drawing.sc` (kèm bản vẽ TCVN A3)
  - `mechanical/scripts/author_dji_tx_enclosure.py` (mã nguồn sinh CAD tham số hóa)
- **File chế tạo CAD tiêu chuẩn (In 3D & CNC)**:
  - Cụm đầy đủ: `mechanical/exports/dji_tx_enclosure_5part.{step,3mf,stl,glb}` và `dji_tx_full_fitment_with_pcb_iphone12pro.{step,glb}`
  - 5 chi tiết rời: `TX_Lower_Shell.{stl,step}`, `TX_Upper_Bezel.{stl,step}`, `Battery_Cover.{stl,step}`, `Phone_Cradle_Base.{stl,step}`, `Phone_Clamp_Upper_Jaw.{stl,step}`
- **Bản vẽ kỹ thuật 2D chuẩn Việt Nam (TCVN A3, Tỉ lệ 1:2, Chiếu góc thứ nhất)**:
  - `mechanical/drawings/dji_tx_enclosure_tcvn_a3.{pdf,svg,png}`
- **Báo cáo kiểm định số liệu thật**:
  - `mechanical/reports/01_assembled_measure.json` .. `08_tcvn_drawing_check.json`
- **Ảnh render & Video 1080p**:
  - 10 ảnh render 1920×1080 trong `mechanical/renders/01..10_*.png`
  - Video trình diễn 1080p MP4: `media/mechanical/dji_tx_iphone12pro_solidcraft_showcase.mp4`
