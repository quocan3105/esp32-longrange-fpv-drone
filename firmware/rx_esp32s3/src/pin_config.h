#pragma once
/**
 * AERO-LINK v1 RX Airborne Drone Receiver — Exact KiCad Schematic GPIO Map
 * Source of truth: hardware/rx_airborne_drone/drone_rx_lr_fpv.kicad_sch (84.0 x 64.0 mm 4L)
 * MCU: ESP32-S3-WROOM-1-N16R8 (16MB QIO Flash, 8MB Octal PSRAM for OV2640 JPEG framebuffers)
 */

#include <cstdint>

namespace rx_pins {

// Native USB-C Programming / Debug Port
static constexpr int8_t USB_DN = 19;
static constexpr int8_t USB_DP = 20;

// Shared High-Speed SPI Bus (RF1 E22-400M22S + RF2 E01-ML01SP4)
static constexpr int8_t SPI_SCK   = 14;
static constexpr int8_t SPI_MOSI  = 21;
static constexpr int8_t SPI_MISO  = 48;

// RF1: EBYTE E22-400M22S (SX1268 433MHz 160mW/+22dBm IPEX, DIO2 auto-drives TXEN & Q2-inverted RXEN!)
static constexpr int8_t LORA_NSS  = 2;
static constexpr int8_t LORA_BUSY = 3;
static constexpr int8_t LORA_DIO1 = 47;

// RF2: EBYTE E01-ML01SP4 (nRF24L01+ PA+LNA 2.4GHz 100mW/+20dBm IPEX, 2Mbps FPV Digital TX)
static constexpr int8_t NRF_CE    = 41;
static constexpr int8_t NRF_CSN   = 42;

// OV2640 2MP DVP Camera (24-pin 0.5mm FPC, dedicated 2.8V AVDD + 1.2V DVDD ME6211 LDOs)
static constexpr int8_t CAM_SIOD  = 4;
static constexpr int8_t CAM_SIOC  = 5;
static constexpr int8_t CAM_VSYNC = 6;
static constexpr int8_t CAM_HREF  = 7;
static constexpr int8_t CAM_XCLK  = 15;
static constexpr int8_t CAM_D7    = 16;
static constexpr int8_t CAM_D6    = 17;
static constexpr int8_t CAM_D5    = 18;
static constexpr int8_t CAM_D4    = 8;
static constexpr int8_t CAM_D3    = 9;
static constexpr int8_t CAM_D2    = 10;
static constexpr int8_t CAM_D1    = 11;
static constexpr int8_t CAM_D0    = 12;
static constexpr int8_t CAM_PCLK  = 13;

// 6-Channel PWM Servo / ESC Outputs (330R series protection -> 3x6 2.54mm header J3)
static constexpr int8_t PWM_CH1_ROLL     = 38;
static constexpr int8_t PWM_CH2_PITCH    = 39;
static constexpr int8_t PWM_CH3_THROTTLE = 40;
static constexpr int8_t PWM_CH4_YAW      = 45;
static constexpr int8_t PWM_CH5_AUX1     = 43;  // Also FC_UART TX0 (J5) when CRSF/SBUS mode enabled
static constexpr int8_t PWM_CH6_AUX2     = 44;  // Also FC_UART RX0 (J5) when CRSF/SBUS mode enabled

// 2S-3S LiPo Battery ADC (100k / 33k divider -> ratio 4.0303)
static constexpr int8_t VBAT_ADC         = 1;

}  // namespace rx_pins
