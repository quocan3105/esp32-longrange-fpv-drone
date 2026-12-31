#pragma once
/**
 * AERO-LINK v1 TX Ground Station — Exact KiCad Schematic GPIO Map
 * Source of truth: hardware/tx_ground_station/drone_tx_lr_fpv.kicad_sch (94.0 x 76.0 mm 4L)
 * MCU: ESP32-S3-WROOM-1-N16R8 (16MB QIO Flash, 8MB Octal PSRAM)
 */

#include <cstdint>

namespace tx_pins {

// Native USB-C OTG CDC-ACM (2,000,000 bps) — IO19/IO20 (USBLC6-2SC6 ESD + 22R + 2x 5.1k CC1/CC2)
static constexpr int8_t USB_DN = 19;
static constexpr int8_t USB_DP = 20;

// RF1: EBYTE E22-400M30S (SX1268 433MHz 1W / +30dBm) on SPI2 (FSPI)
static constexpr int8_t LORA_NSS  = 10;
static constexpr int8_t LORA_MOSI = 11;
static constexpr int8_t LORA_SCK  = 12;
static constexpr int8_t LORA_MISO = 13;
static constexpr int8_t LORA_NRST = 14;
static constexpr int8_t LORA_BUSY = 21;
static constexpr int8_t LORA_DIO1 = 47;
static constexpr int8_t LORA_RXEN = 48;
static constexpr int8_t LORA_TXEN = 38;

// RF2: E01-2G4M27D / nRF24L01+ PA+LNA (2.4GHz 2Mbps FPV Digital RX) on SPI3 (HSPI)
static constexpr int8_t NRF_SCK   = 39;
static constexpr int8_t NRF_MOSI  = 40;
static constexpr int8_t NRF_MISO  = 41;
static constexpr int8_t NRF_CSN   = 42;
static constexpr int8_t NRF_CE    = 17;
static constexpr int8_t NRF_IRQ   = 18;

// I2C OLED (SSD1306 128x64, J3)
static constexpr int8_t I2C_SDA   = 8;
static constexpr int8_t I2C_SCL   = 9;

// 2S-3S LiPo Battery ADC (100k / 33k divider -> ratio 4.0303)
static constexpr int8_t VBAT_ADC  = 1;

// User Interface & Status LEDs
static constexpr int8_t LED_LINK_433 = 2;   // Green: 433MHz RC Link Active
static constexpr int8_t LED_FPV_2G4  = 4;   // Cyan/Blue: 2.4GHz FPV Stream Active
static constexpr int8_t LED_USB_BLE  = 5;   // Amber: Phone USB/BLE Connected
static constexpr int8_t BUZZ_CTRL    = 6;   // Active Buzzer (via 2N7002 N-MOSFET)
static constexpr int8_t BTN_BIND     = 7;   // User Bind / Power-Step Tactile Button (active LOW)
static constexpr int8_t BTN_BOOT     = 0;   // Boot Strapping Button

// UART0 Debug Header (J4)
static constexpr int8_t UART0_TX     = 43;
static constexpr int8_t UART0_RX     = 44;

}  // namespace tx_pins
