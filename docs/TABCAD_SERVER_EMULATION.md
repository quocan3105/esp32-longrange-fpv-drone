# Giả Lập Ứng Dụng TabCAD Trên Máy Chủ Đám Mây (`quocan3105/tabcad`)

> **Tuân thủ tuyệt đối**: Toàn bộ quá trình giả lập **TabCAD** chạy 100% trên máy chủ đám mây Linux sandbox (cấm tuyệt đối đụng vào tài nguyên máy local của người dùng).

---

## 1. Kiến trúc giả lập TabCAD nguyên bản

Repo gốc **`quocan3105/tabcad`** là ứng dụng thiết kế mạch KiCad 6–10 chạy trên Flutter + WebView, với toàn bộ lõi đồ họa WebGL2 + three.js + bộ đọc/ghi S-expression KiCad nằm tại `assets/web/` (`app.js`, `pcb-worker.js`, `sim3d.js`, `index.html`, `style.css`, kho thư viện 3D nén `3d/*.wasm`) kết nối với Flutter thông qua HTTP server nội bộ `lib/server.dart` (`LocalServer`) bảo vệ bằng header `x-tabcad-token`.

Trên máy chủ đám mây, `HW-AGENT` tái tạo **nguyên vẹn** kiến trúc đó qua 2 lớp:

1. **TabCAD Cloud Server Emulator** ([`hardware/scripts/tabcad_server_emulator.mjs`](../hardware/scripts/tabcad_server_emulator.mjs)):
   - Phục vụ trực tiếp lõi web nguyên bản từ `quocan3105/tabcad/assets/web` trên `http://127.0.0.1:47321`.
   - Cài đặt đầy đủ toàn bộ REST API của `lib/server.dart`: `/api/list`, `/api/read`, `/api/write`, `/api/mkdir`, `/api/exists`, `/api/device` xác thực bằng `x-tabcad-token`.
   - **Khóa phạm vi an toàn (Sandbox Root)**: Mọi đường dẫn tệp bị khóa cứng trong thư mục `hardware/` của repo này (`safePath()` từ chối mọi truy cập ra ngoài).

2. **Trình điều khiển WebGL2 Headless Chrome** ([`hardware/scripts/capture_tabcad_media.py`](../hardware/scripts/capture_tabcad_media.py)):
   - Khởi chạy Google Chrome headless với SwiftShader WebGL2 (`--use-gl=angle --use-angle=swiftshader --enable-unsafe-swiftshader`).
   - Mở trực tiếp cả 2 dự án KiCad 7 của hệ thống bằng đúng giao thức URL của TabCAD Flutter Host (`/?t=<token>&p=<project_dir>`):
     - **TX Ground Station**: `hardware/tx_ground_station/` (`94.0 × 76.0 mm`, 4 lớp, 80 linh kiện)
     - **RX Airborne Drone**: `hardware/rx_airborne_drone/` (`84.0 × 64.0 mm`, 4 lớp, 86 linh kiện)
   - Chuyển đổi trực tiếp giữa các tab `Sơ đồ (sch)`, `PCB (pcb)`, và `3D WebGL (v3d)` của TabCAD để kiểm chứng hiển thị thực tế và chụp ảnh độ phân giải cao lưu vào `media/hardware/`.

---

## 2. Kết quả kiểm chứng trực tiếp trên TabCAD

- **Giao diện tiếng Việt nguyên bản của TabCAD** (`Dự án`, `Sơ đồ`, `PCB`, `3D`, `Symbol`, `Footprint`, `Gerber`, `Mô phỏng`) mở trơn tru cả hai dự án không phát sinh lỗi tải file.
- **Độ chính xác dựng hình 3D WebGL (`three.js`)**:
  - Dựng đúng biên dạng FR4 bo góc từ lớp `Edge.Cuts` (TX `94.0 × 76.0 mm R=5mm`, RX `84.0 × 64.0 mm R=4mm`), độ dày 1.6 mm, phủ xanh solder mask, mạ vàng ENIG, chữ lụa silkscreen, và mô hình linh kiện 3D (nhìn rõ `LM2596S-5.0` D2PAK-5, nút nhấn tactile, header mạ vàng, cổng USB-C, lỗ bắt vít M3, keepout anten ESP32-S3).
- **Nhật ký kiểm chứng máy chủ**: [`media/hardware/tabcad_emulation_log.json`](../media/hardware/tabcad_emulation_log.json).

## 3. Cách tái chạy giả lập TabCAD trên Linux Server

```bash
# Chạy tự động cả server emulator + Chrome WebGL2 chụp toàn bộ ảnh TX & RX
python3 hardware/scripts/capture_tabcad_media.py tx rx

# Hoặc chỉ khởi chạy server giả lập (cổng 47321)
TABCAD_PORT=47321 TABCAD_TOKEN=devtoken node hardware/scripts/tabcad_server_emulator.mjs
```
