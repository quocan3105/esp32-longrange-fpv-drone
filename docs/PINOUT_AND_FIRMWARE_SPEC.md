# AERO-LINK v1 — Hardware Pinout & Firmware Architecture Reference

> **Single Source of Truth**: Every GPIO assignment below is extracted directly from KiCad 7 netlists [`hardware/tx_ground_station/reports/tx_netlist.xml`](../hardware/tx_ground_station/reports/tx_netlist.xml) and [`hardware/rx_airborne_drone/reports/rx_netlist.xml`](../hardware/rx_airborne_drone/reports/rx_netlist.xml), and mirrored verbatim in [`firmware/tx_esp32s3/src/pin_config.h`](../firmware/tx_esp32s3/src/pin_config.h) and [`firmware/rx_esp32s3/src/pin_config.h`](../firmware/rx_esp32s3/src/pin_config.h).

---

## 1. TX Ground Station Pinout (`ESP32-S3-WROOM-1-N16R8`, `94.0 × 76.0 mm` 4L)

| Subsystem | Signal / Net | ESP32-S3 GPIO | U4 Pin | Notes |
| :--- | :--- | :---: | :---: | :--- |
| **USB-C OTG** | `ESP_USB_DN` / `ESP_USB_DP` | `IO19` / `IO20` | 13 / 14 | Native USB CDC-ACM (`2,000,000 bps`), `USBLC6-2SC6` ESD, `22Ω` `R17/R18`, `2× 5.1kΩ` `CC1/CC2` (`R15/R16`) |
| **RF1 (SPI2 / FSPI)** | `LORA_NSS` / `MOSI` / `SCK` / `MISO` | `IO10` / `IO11` / `IO12` / `IO13` | 18–21 | `E22-400M30S` (SX1268 433 MHz 1W, +30 dBm, TCXO 1.8V) |
| **RF1 Control** | `LORA_NRST` / `BUSY` / `DIO1` / `RXEN` / `TXEN` | `IO14` / `IO21` / `IO47` / `IO48` / `IO38` | 22–25, 31 | Hardware RF switch control (`setDio2AsRfSwitch(false)`) |
| **RF2 (SPI3 / HSPI)** | `NRF_SCK` / `MOSI` / `MISO` / `CSN` | `IO39` / `IO40` / `IO41` / `IO42` | 32–35 | `nRF24L01+ PA+LNA` / `E01-2G4M27D` (2.4 GHz 2 Mbps FPV RX) |
| **RF2 Control** | `NRF_CE` / `NRF_IRQ` | `IO17` / `IO18` | 10 / 11 | Dedicated bus — zero SPI contention with RF1 1W LoRa |
| **OLED I2C** | `I2C_SDA` / `I2C_SCL` | `IO8` / `IO9` | 12 / 17 | `4.7kΩ` pull-ups, `SSD1306` 128×64 @ `0x3C` |
| **Battery ADC** | `VBAT_ADC` | `IO1` (`ADC1_0`) | 39 | `100kΩ / 33kΩ` 1% divider (`ratio = 4.0303`) + `100nF` |
| **UI & Alerts** | `LED_433` / `LED_FPV` / `LED_USB_BLE` / `BUZZ` / `BTN_BIND` | `IO2` / `IO4` / `IO5` / `IO6` / `IO7` | 38, 4–7 | Buzzer via `S8050` NPN transistor (`Q2`) + flyback diode `D5` |
| **Debug UART0** | `UART0_TX` / `UART0_RX` | `IO43` / `IO44` | 37 / 36 | 4-pin header `J3` (`J4` is OLED I2C) |

---

## 2. RX Airborne Drone Pinout (`ESP32-S3-WROOM-1-N16R8`, `84.0 × 68.0 mm` 4L)

| Subsystem | Signal / Net | ESP32-S3 GPIO | U4 Pin | Notes |
| :--- | :--- | :---: | :---: | :--- |
| **USB-C Flash** | `ESP_USB_DN` / `ESP_USB_DP` | `IO19` / `IO20` | 13 / 14 | Native USB-C programming & console (`USBLC6-2SC6` + `2× 5.1kΩ` `R12/R13`) |
| **Shared SPI** | `SPI_SCK` / `SPI_MOSI` / `SPI_MISO` | `IO14` / `IO21` / `IO48` | 22, 23, 25 | Arbitrated cleanly via `LORA_NSS` & `NRF_CSN` pull-ups |
| **RF1 (433MHz)** | `LORA_NSS` / `LORA_BUSY` / `LORA_DIO1` | `IO2` / `IO3` / `IO47` | 38, 15, 24 | `E22-400M22S` (160 mW IPEX, `DIO2` auto-drives TXEN & `Q2`-inverted RXEN) |
| **RF2 (2.4GHz)** | `NRF_CE` / `NRF_CSN` | `IO41` / `IO42` | 34 / 35 | `E01-ML01SP4` (100 mW PA+LNA IPEX, 2 Mbps JPEG FPV TX) |
| **OV2640 Camera** | `SIOD`/`SIOC`/`VSYNC`/`HREF`/`XCLK`/`PCLK` | `IO4`/`IO5`/`IO6`/`IO7`/`IO15`/`IO13` | 4–8, 21 | Dedicated `ME6211` `2.8V` AVDD + `1.2V` DVDD LDOs, 8 MB Octal PSRAM |
| **OV2640 Data** | `CAM_D0..D7` | `IO12,11,10,9,8,18,17,16` | 20–17, 12–9 | 24-pin `0.50 mm` FPC (`FH12-24S-0.5SH`) with 3-row butterfly fanout |
| **6CH PWM / FC** | `CH1..CH4`, `CH5(TX0)`, `CH6(RX0)` | `IO38,39,40,45,43,44` | 31–33, 26, 37, 36 | `330Ω` series resistors → 3×6 servo header `J3` + `FC_UART_CRSF` `J5` |
| **Battery ADC** | `VBAT_ADC` | `IO1` (`ADC1_0`) | 39 | `100kΩ / 33kΩ` 1% divider (`ratio = 4.0303`) + `100nF` |

---

## 3. Shared `AERO-LINK v1` Firmware Protocol Proof

- **Shared Header**: [`firmware/common/aero_link.h`](../firmware/common/aero_link.h) (C++17, zero dynamic allocation in parser/encoder).
- **Automated Verification**: [`firmware/tests/test_aero_link.cpp`](../firmware/tests/test_aero_link.cpp) compiled with `g++ -std=c++17 -O2 -Wall -Wextra -Werror`.
- **Measured Result** ([`firmware/tests/test_results.txt`](../firmware/tests/test_results.txt)):
  - `CRC-16/CCITT-FALSE("123456789") = 0x29B1` — **PASS**
  - **6/6 Golden Vectors** in `protocol/test_vectors.json` — **100% byte-for-byte exact match** on both encode and 1-byte streaming decode
  - **35/35 assertions PASSED, 0 FAILED** (noise/CRC recovery, Arming Interlock `>1050 µs` / `LQ < 20%`, Emergency Kill latch & safe clear, `500 ms` Phone→TX & `1000 ms` TX→RX Failsafe + RTH, 2S/3S auto-detect @ `8700 mV` & `100k/33k` ADC math).
