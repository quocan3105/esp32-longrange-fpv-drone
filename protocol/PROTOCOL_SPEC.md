# AERO-LINK v1 — Binary Wire & RF Protocol Specification

> **Version**: `1.0`  
> **Status**: `DRAFT — Awaiting HW-AGENT hardware parameter lock`  
> **Endianness**: Little-Endian (`<`) for all multi-byte integers  
> **Checksum**: `CRC-16/CCITT-FALSE` (`poly = 0x1021`, `init = 0xFFFF`, `xorout = 0x0000`, `CRC("123456789") = 0x29B1`)  
> **Golden Vectors**: [`protocol/test_vectors.json`](./test_vectors.json) — BOTH `firmware/` and `webapp/` MUST assert 100% byte-for-byte compliance.

---

## 1. Transport Layers (Phone ↔ ESP32 TX)

To guarantee compatibility across **Android phones (Chrome)** and **Desktop browsers (Chrome/Edge)** without requiring native app installation:

### 1.1 USB Type-C Wired Transport
- **Hardware Requirement**: USB-C receptacle on TX MUST have two independent `5.1kΩ` (±1% or ±5%) pull-down resistors on `CC1` and `CC2` to GND (UFP device signaling) + ESD diodes on `D+`/`D-`.
- **Supported Bridges**:
  - **Recommended**: ESP32-S3 Native USB-C CDC-ACM (`VID: 0x303A`) — up to `2,000,000 bps` (ideal if streaming digital FPV video over USB-C!).
  - **Alternative**: ESP32 + Silicon Labs `CP2102N` (`VID: 0x10C4`, `PID: 0xEA60`) or WCH `CH340C`/`CH340K` (`VID: 0x1A86`, `PID: 0x7523`) at `921600 bps` (8N1, no flow control).
- **Web App Drivers**:
  - Desktop Chrome/Edge: **Web Serial API** (`navigator.serial`) and **WebUSB** (`navigator.usb`).
  - Android Chrome: **WebUSB API** (`navigator.usb`) with built-in CDC-ACM, CP210x, and CH34x serial framing in TypeScript.

### 1.2 Bluetooth Wireless Transport (BLE GATT)
> **CRITICAL BROWSER CONSTRAINT**: Web Bluetooth API ONLY supports **Bluetooth Low Energy (BLE GATT)** — Classic Bluetooth SPP is NOT accessible from web browsers. Firmware MUST run BLE GATT (NimBLE or Bluedroid).

- **Advertising Name Prefix**: `AERO-TX-` (e.g., `AERO-TX-01`)
- **Service UUID (Nordic UART Service)**: `6e400001-b5a3-f393-e0a9-e50e24dcca9e`
- **RX Characteristic (Phone → ESP32 TX, `WRITE_WITHOUT_RESPONSE | WRITE`)**: `6e400002-b5a3-f393-e0a9-e50e24dcca9e`
- **TX Characteristic (ESP32 TX → Phone, `NOTIFY`)**: `6e400003-b5a3-f393-e0a9-e50e24dcca9e`
- **MTU**: Negotiate `MTU >= 247` bytes (chunk max `240` bytes per BLE packet).
- **Rate**: RC frames at `50 Hz` (`26 bytes` = 1.3 KB/s); Telemetry at `10 Hz` (`36 bytes` = 360 B/s). Optional low-res FPV preview over BLE (`160x120` JPEG, 5–10 FPS); full-rate FPV over USB-C or 5.8GHz UVC capture.

---

## 2. Frame Format

```text
+------+------+----------+-----+-------+-------+--------------+---------+---------+
| SOF0 | SOF1 | VER_TYPE | SEQ | LEN_L | LEN_H | PAYLOAD[LEN] | CRC16_L | CRC16_H |
+------+------+----------+-----+-------+-------+--------------+---------+---------+
  0xAA   0x55    1 byte     1B    2 bytes LE       0..4096 B       2 bytes LE
```

- `SOF0 = 0xAA`, `SOF1 = 0x55`
- `VER_TYPE`:
  - Bits `[7:6]`: Protocol Version (`0b01` = v1 -> `0x40`)
  - Bits `[5:0]`: Message Type (`0x01` .. `0x3F`)
- `SEQ`: Rolling `uint8` (`0..255`), incremented per transmitted frame
- `LEN`: `uint16_le` payload byte length (`0 <= LEN <= 4096`)
- `CRC16`: `CRC-16/CCITT-FALSE` computed over bytes `[VER_TYPE, SEQ, LEN_L, LEN_H, PAYLOAD[0..LEN-1]]`

---

## 3. Message Definitions

### `0x01` — `RC_CONTROL` (Phone → TX → RX, 50–100 Hz, 18-byte payload)

Fits inside a single 26-byte wire frame and single 32-byte RF packet (nRF24L01 / LoRa / SX1280) with zero fragmentation.

| Offset | Size | Type | Field | Range / Meaning |
| :--- | :--- | :--- | :--- | :--- |
| `0` | 2 | `uint16_le` | `ch1_roll` | `1000..2000 µs` (`1500` center) |
| `2` | 2 | `uint16_le` | `ch2_pitch` | `1000..2000 µs` (`1500` center) |
| `4` | 2 | `uint16_le` | `ch3_throttle` | `1000..2000 µs` (`1000` idle/zero) |
| `6` | 2 | `uint16_le` | `ch4_yaw` | `1000..2000 µs` (`1500` center) |
| `8` | 2 | `uint16_le` | `ch5_aux1` | `1000..2000 µs` (`1000` DISARM, `2000` ARM) |
| `10` | 2 | `uint16_le` | `ch6_aux2` | `1000..2000 µs` (`1000` Angle/Stab, `1500` AltHold/Pos, `2000` RTH/Acro) |
| `12` | 1 | `uint8` | `flags` | `b0`: ARM_REQ, `b1`: EMERGENCY_KILL, `b2`: FAILSAFE_TEST, `b3`: VIDEO_EN, `b4`: RTH_REQ, `b5`: BUZZER |
| `13` | 1 | `uint8` | `tx_power_level` | `0`=Low(10mW), `1`=Med(100mW), `2`=High(500mW), `3`=Max(1000mW), `4`=Dynamic |
| `14` | 4 | `uint32_le` | `timestamp_ms` | Sender monotonic ms (echoed in `TELEMETRY` for RTT) |

### `0x02` — `TELEMETRY` (RX → TX → Phone, 10–20 Hz, 28-byte payload)

| Offset | Size | Type | Field | Units / Meaning |
| :--- | :--- | :--- | :--- | :--- |
| `0` | 2 | `uint16_le` | `tx_vbat_mv` | TX 2S–3S battery voltage in mV (e.g., `11400` = 11.40V) |
| `2` | 2 | `uint16_le` | `rx_vbat_mv` | RX/Drone 2S–3S battery voltage in mV |
| `4` | 1 | `int8` | `tx_rssi_dbm` | TX-side RSSI in dBm (`-128..0`) |
| `5` | 1 | `int8` | `rx_rssi_dbm` | RX-side RSSI in dBm (`-128..0`) |
| `6` | 1 | `uint8` | `link_quality_pct` | RF link quality `0..100` (%) |
| `7` | 1 | `int8` | `snr_db_x4` | SNR in quarter-dB (`value / 4.0` dB) |
| `8` | 2 | `int16_le` | `roll_deg_x10` | Roll attitude (`-1800..+1800` = `-180.0..+180.0°`) |
| `10` | 2 | `int16_le` | `pitch_deg_x10` | Pitch attitude (`-900..+900` = `-90.0..+90.0°`) |
| `12` | 2 | `uint16_le` | `yaw_deg_x10` | Heading (`0..3599` = `0.0..359.9°`) |
| `14` | 4 | `int32_le` | `altitude_cm` | Relative altitude in cm |
| `18` | 2 | `uint16_le` | `speed_cms` | Ground speed in cm/s |
| `20` | 2 | `uint16_le` | `status_flags` | `b0`: ARMED, `b1`: FAILSAFE, `b2`: LOW_BAT_TX, `b3`: LOW_BAT_RX, `b4`: RF1_OK, `b5`: RF2_OK, `b6`: CAM_OK, `b7`: GPS_FIX, `b8`: TX_THERMAL_WARN |
| `22` | 4 | `uint32_le` | `echo_timestamp_ms` | Echo of latest `RC_CONTROL.timestamp_ms` |
| `26` | 1 | `uint8` | `tx_packet_loss_pct` | Rolling packet loss `0..100` (%) |
| `27` | 1 | `uint8` | `video_fps` | Measured incoming FPV frame rate |

### `0x03` — `VIDEO_CHUNK` (RX → TX → Phone, variable payload)

| Offset | Size | Type | Field | Meaning |
| :--- | :--- | :--- | :--- | :--- |
| `0` | 2 | `uint16_le` | `frame_id` | Incrementing frame ID |
| `2` | 1 | `uint8` | `chunk_idx` | `0 .. chunk_total - 1` |
| `3` | 1 | `uint8` | `chunk_total` | Total chunks in this video frame (`>= 1`) |
| `4` | 1 | `uint8` | `codec` | `0x01`=JPEG/MJPEG, `0x02`=Grayscale RLE, `0x03`=H.264 NAL |
| `5` | 2 | `uint16_le` | `width` | Frame width in pixels |
| `7` | 2 | `uint16_le` | `height` | Frame height in pixels |
| `9` | `LEN-9` | `uint8[]` | `data` | Encoded image chunk bytes |

### `0x04` `HEARTBEAT_PING` & `0x05` `HEARTBEAT_PONG`
- `PING`: 0-byte payload (or 4-byte `timestamp_ms`).
- `PONG`: UTF-8 JSON capability string (e.g. `{"fw":"1.0.0","mcu":"ESP32-S3","rf1":"SX1262-1W","rf2":"RX5808","vid":"uvc+chunk"}`) so the Web App auto-adapts UI features to exact hardware!

### `0x06` `CONFIG_SET` & `0x07` `CONFIG_ACK`
- UTF-8 compact JSON payload for non-real-time settings: trims, failsafe preset, RF channel, RF power cap, 5.8GHz VRX band/channel (`A/B/E/F/R`, `CH1..8`), video resolution/quality, battery cell count (`auto`/`2S`/`3S`).

### `0x08` `LOG_TEXT` (TX/RX → Phone)
- UTF-8 diagnostic log message printed to Web App Telemetry/Debug Console.

---

## 4. Safety & Failsafe Laws (MANDATORY IN BOTH FIRMWARE & WEB APP)

1. **Arming Interlock**: ARM command MUST be rejected if `ch3_throttle > 1050 µs` OR `EMERGENCY_KILL` is active OR `link_quality_pct < 20%`.
2. **Emergency Kill (`flags bit 1`)**: Immediately forces `ch3_throttle = 1000 µs`, `ch5_aux1 = 1000 µs`, disarms motors, and locks out re-arming until explicitly cleared with throttle at minimum.
3. **Link Loss Failsafe**:
   - Phone → TX timeout `> 500 ms`: TX enters failsafe (`ch1=1500, ch2=1500, ch3=1000, ch4=1500, ch5=1000`).
   - TX → RX RF1 timeout `> 1000 ms`: RX enters hardware failsafe (`ch1=1500, ch2=1500, ch3=1000, ch4=1500, ch5=1000` or configured RTH channel `ch6=2000`).
4. **2S/3S Battery Thresholds**:
   - `2S LiPo` (`6.0V–8.4V`): Warn `<= 7.2V` (3.60V/cell), Critical `<= 6.8V` (3.40V/cell).
   - `3S LiPo` (`9.0V–12.6V`): Warn `<= 10.8V` (3.60V/cell), Critical `<= 10.2V` (3.40V/cell).
   - Auto-detection threshold: `< 8.7V` → `2S`, `>= 8.7V` → `3S` (overridable in settings).
