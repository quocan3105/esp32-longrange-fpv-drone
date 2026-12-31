# AERO-LINK v1 — ESP32-S3 TX & RX Firmware

Pure C++17 firmware for the **ESP32-S3-WROOM-1-N16R8** Ground Station Controller (`tx_esp32s3`) and Airborne Drone Receiver (`rx_esp32s3`), implementing the binary **`AERO-LINK v1`** wire & RF protocol byte-for-byte against [`protocol/PROTOCOL_SPEC.md`](../protocol/PROTOCOL_SPEC.md) and [`protocol/test_vectors.json`](../protocol/test_vectors.json).

## Directory Layout

- [`common/aero_link.h`](./common/aero_link.h) — Header-only C++17 `AERO-LINK v1` framing, `CRC-16/CCITT-FALSE` (`0x29B1`), streaming byte-by-byte `StreamParser`, `SafetyState` (Arming Interlock, Emergency Kill latch, Phone→TX `500 ms` & TX→RX `1000 ms` Failsafe), and `2S/3S` LiPo auto-detection (`8700 mV`) + `100kΩ/33kΩ` ADC converter.
- [`tests/test_aero_link.cpp`](./tests/test_aero_link.cpp) — Automated C++17 host test suite verifying 100% byte-for-byte match against all 6 golden vectors in `protocol/test_vectors.json` + noise/CRC corruption recovery + safety laws (`tests/test_results.txt`: **35/35 PASSED, 0 FAILED**).
- [`tx_esp32s3/`](./tx_esp32s3/) — PlatformIO project for TX (`94.0 × 76.0 mm` 4L): Native USB-C CDC-ACM (`2,000,000 bps`), NimBLE BLE 5.0 GATT NUS (`AERO-TX-01`, `6e400001-...`, `MTU >= 247`), SPI2 `E22-400M30S` 433 MHz 1W LoRa (50 Hz RC + 10 Hz Telem + dynamic TX power), SPI3 `nRF24L01+ PA+LNA` 2 Mbps FPV receiver, I2C `SSD1306` OLED, calibrated `VBAT_ADC`.
- [`rx_esp32s3/`](./rx_esp32s3/) — PlatformIO project for RX (`84.0 × 68.0 mm` 4L): Shared SPI `E22-400M22S` 433 MHz (160 mW) + `E01-ML01SP4` 2.4 GHz (100 mW PA+LNA 2 Mbps FPV TX), `OV2640` JPEG capture into 8 MB Octal PSRAM, 6-channel 50 Hz 16-bit LEDC PWM (`1000–2000 µs`), independent hardware failsafe (`>1000 ms`).

## Running Host Protocol Verification

```bash
g++ -std=c++17 -O2 -Wall -Wextra -Werror firmware/tests/test_aero_link.cpp -o /tmp/test_aero_link
/tmp/test_aero_link protocol/test_vectors.json
```

## Building & Flashing with PlatformIO

```bash
# TX Ground Station (USB-C OTG port J2)
cd firmware/tx_esp32s3 && pio run -t upload

# RX Airborne Drone (USB-C flashing port J2)
cd firmware/rx_esp32s3 && pio run -t upload
```
