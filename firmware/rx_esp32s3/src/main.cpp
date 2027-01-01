/**
 * AERO-LINK v1 — RX Airborne Drone Receiver Firmware (ESP32-S3-WROOM-1-N16R8)
 *
 * Dual-RF + OV2640 FPV + 6CH PWM / FC UART Architecture:
 *   - RF1 (SPI)  : EBYTE E22-400M22S (SX1268 433.0MHz, +22dBm/160mW, TCXO 1.8V, DIO2 auto RF-switch + Q2 inverter)
 *                  Receives 50Hz RC_CONTROL (18B) + transmits 10Hz TELEMETRY (28B) downlink
 *   - RF2 (SPI)  : EBYTE E01-ML01SP4 (nRF24L01+ PA+LNA 2.4GHz, +20dBm/100mW, 2Mbps GFSK)
 *                  Streams fragmented OV2640 JPEG frames (QVGA 320x240 / QQVGA 160x120) as 32B bursts
 *   - Camera     : OV2640 2MP DVP (8MB Octal PSRAM frame buffers, HW JPEG compression)
 *   - Outputs    : 6-Channel 50Hz LEDC PWM (1000..2000us, 16-bit resolution) on IO38/39/40/45/43/44
 *   - Safety     : Independent RX-side Arming Interlock + Hardware Failsafe (>1000ms RF1 loss forces
 *                  CH1/2/4=1500us, CH3=1000us throttle cut, CH5=1000us DISARM, optional CH6=2000us RTH)
 */

#include <Arduino.h>
#include <SPI.h>
#include <RadioLib.h>
#include <RF24.h>
#include <esp_camera.h>

#include "aero_link.h"
#include "pin_config.h"

using namespace aerolink;

// ============================================================================
// RF & PWM Constants
// ============================================================================
static constexpr float    LORA_FREQ_MHZ    = 433.0f;
static constexpr float    LORA_BW_KHZ      = 250.0f;
static constexpr uint8_t  LORA_SF          = 7;
static constexpr uint8_t  LORA_CR          = 5;
static constexpr uint8_t  LORA_SYNC_WORD   = 0x34;
static constexpr uint8_t  NRF_PIPE_ADDR[5] = {'A', 'E', 'R', 'O', 'V'};
static constexpr uint8_t  NRF_DEFAULT_CH   = 108;  // 2508 MHz (above Wi-Fi)

// 50Hz Servo/ESC PWM via ESP32-S3 LEDC (16-bit timer @ 50Hz -> 20,000us period -> 65535 counts)
static constexpr uint32_t PWM_FREQ_HZ      = 50u;
static constexpr uint8_t  PWM_RES_BITS     = 16u;
static constexpr int8_t   PWM_PINS[6]      = {
    rx_pins::PWM_CH1_ROLL,
    rx_pins::PWM_CH2_PITCH,
    rx_pins::PWM_CH3_THROTTLE,
    rx_pins::PWM_CH4_YAW,
    rx_pins::PWM_CH5_AUX1,
    rx_pins::PWM_CH6_AUX2,
};

#pragma pack(push, 1)
struct NrfVideoPacket {
    uint16_t frame_id;
    uint8_t  chunk_idx;
    uint8_t  chunk_total;
    uint8_t  flags_res;  // [7:4] 0=160x120, 1=320x240
    uint8_t  data_len;   // 0..26 bytes
    uint8_t  data[26];
};
#pragma pack(pop)
static_assert(sizeof(NrfVideoPacket) == 32, "NrfVideoPacket must be 32 bytes");

// ============================================================================
// Hardware Objects & State
// ============================================================================
SPIClass spiBus(FSPI);
Module   loraMod(rx_pins::LORA_NSS, rx_pins::LORA_DIO1, RADIOLIB_NC, rx_pins::LORA_BUSY, spiBus);
SX1268   lora(&loraMod);
RF24     nrf(rx_pins::NRF_CE, rx_pins::NRF_CSN);

static SafetyState      g_safety;
static RcControlPayload g_rc_out{};
static TelemetryPayload g_telem{};
static uint8_t          g_rx_seq          = 0;
static uint16_t         g_video_frame_id  = 0;
static bool             g_lora_ok         = false;
static bool             g_nrf_ok          = false;
static bool             g_cam_ok          = false;
static uint32_t         g_last_telem_tx   = 0;
static uint32_t         g_last_cam_tx     = 0;
static uint8_t          g_rc_rx_count_win = 0;
static uint32_t         g_lq_window_ms    = 0;

// Non-blocking SX1268 DIO1 receive interrupt flag (keeps 15 FPS OV2640 + failsafe watchdog stall-free)
static volatile bool    g_lora_rx_flag    = false;
static void IRAM_ATTR on_lora_dio1() {
    g_lora_rx_flag = true;
}

// ============================================================================
// 6-Channel Hardware PWM Output (Supports Arduino-ESP32 Core 2.x & 3.x LEDC API)
// ============================================================================
static inline uint32_t us_to_ledc_duty(uint16_t pulse_us) {
    const uint16_t clamped = std::clamp(pulse_us, PWM_MIN_US, PWM_MAX_US);
    return (static_cast<uint32_t>(clamped) * 65535u) / 20000u;
}

static void init_pwm_outputs() {
    for (int ch = 0; ch < 6; ++ch) {
#if defined(ESP_ARDUINO_VERSION_MAJOR) && (ESP_ARDUINO_VERSION_MAJOR >= 3)
        ledcAttach(PWM_PINS[ch], PWM_FREQ_HZ, PWM_RES_BITS);
#else
        ledcSetup(ch, PWM_FREQ_HZ, PWM_RES_BITS);
        ledcAttachPin(PWM_PINS[ch], ch);
#endif
    }
    // Safe disarmed boot state: throttle 1000us, AUX1 1000us, sticks centered 1500us
    g_rc_out.channels[0] = PWM_MID_US;
    g_rc_out.channels[1] = PWM_MID_US;
    g_rc_out.channels[2] = PWM_MIN_US;
    g_rc_out.channels[3] = PWM_MID_US;
    g_rc_out.channels[4] = PWM_MIN_US;
    g_rc_out.channels[5] = PWM_MID_US;
    for (int ch = 0; ch < 6; ++ch) {
#if defined(ESP_ARDUINO_VERSION_MAJOR) && (ESP_ARDUINO_VERSION_MAJOR >= 3)
        ledcWrite(PWM_PINS[ch], us_to_ledc_duty(g_rc_out.channels[ch]));
#else
        ledcWrite(ch, us_to_ledc_duty(g_rc_out.channels[ch]));
#endif
    }
}

static void write_pwm_outputs(const RcControlPayload& rc) {
    for (int ch = 0; ch < 6; ++ch) {
#if defined(ESP_ARDUINO_VERSION_MAJOR) && (ESP_ARDUINO_VERSION_MAJOR >= 3)
        ledcWrite(PWM_PINS[ch], us_to_ledc_duty(rc.channels[ch]));
#else
        ledcWrite(ch, us_to_ledc_duty(rc.channels[ch]));
#endif
    }
}

// ============================================================================
// OV2640 Camera Initialization (DVP + 8MB Octal PSRAM)
// ============================================================================
static void init_ov2640_camera() {
    camera_config_t cfg = {};
    cfg.ledc_channel = LEDC_CHANNEL_7;
    cfg.ledc_timer   = LEDC_TIMER_3;
    cfg.pin_d0       = rx_pins::CAM_D0;
    cfg.pin_d1       = rx_pins::CAM_D1;
    cfg.pin_d2       = rx_pins::CAM_D2;
    cfg.pin_d3       = rx_pins::CAM_D3;
    cfg.pin_d4       = rx_pins::CAM_D4;
    cfg.pin_d5       = rx_pins::CAM_D5;
    cfg.pin_d6       = rx_pins::CAM_D6;
    cfg.pin_d7       = rx_pins::CAM_D7;
    cfg.pin_xclk     = rx_pins::CAM_XCLK;
    cfg.pin_pclk     = rx_pins::CAM_PCLK;
    cfg.pin_vsync    = rx_pins::CAM_VSYNC;
    cfg.pin_href     = rx_pins::CAM_HREF;
    cfg.pin_sccb_sda = rx_pins::CAM_SIOD;
    cfg.pin_sccb_scl = rx_pins::CAM_SIOC;
    cfg.pin_pwdn     = -1;  // Hardware-pulled LOW via R28 10k
    cfg.pin_reset    = -1;  // Hardware RC power-on reset via R29/C28
    cfg.xclk_freq_hz = 20000000;
    cfg.pixel_format = PIXFORMAT_JPEG;
    cfg.frame_size   = FRAMESIZE_QVGA;  // 320x240 JPEG (~4-7KB/frame -> 10-18 FPS @ 2Mbps RF2)
    cfg.jpeg_quality = 18;
    cfg.fb_count     = psramFound() ? 2 : 1;
    cfg.fb_location  = psramFound() ? CAMERA_FB_IN_PSRAM : CAMERA_FB_IN_DRAM;
    cfg.grab_mode    = CAMERA_GRAB_LATEST;

    g_cam_ok = (esp_camera_init(&cfg) == ESP_OK);
}

// ============================================================================
// Dual-RF Initialization on Shared SPI Bus (with clean CSN/NSS arbitration)
// ============================================================================
static void init_radios() {
    pinMode(rx_pins::LORA_NSS, OUTPUT);
    pinMode(rx_pins::NRF_CSN, OUTPUT);
    digitalWrite(rx_pins::LORA_NSS, HIGH);
    digitalWrite(rx_pins::NRF_CSN, HIGH);

    spiBus.begin(rx_pins::SPI_SCK, rx_pins::SPI_MISO, rx_pins::SPI_MOSI);

    // RF1: E22-400M22S (433MHz +22dBm/160mW, DIO2 auto RF-switch + Q2 hardware RXEN inverter)
    const int st = lora.begin(LORA_FREQ_MHZ, LORA_BW_KHZ, LORA_SF, LORA_CR, LORA_SYNC_WORD, 22, 8, 1.8f, false);
    if (st == RADIOLIB_ERR_NONE) {
        lora.setDio2AsRfSwitch(true);
        lora.setCRC(true);
        lora.setPacketReceivedAction(on_lora_dio1);
        g_lora_rx_flag = false;
        lora.startReceive();
        g_lora_ok = true;
    }

    // RF2: E01-ML01SP4 (2.4GHz 100mW PA+LNA, 2Mbps GFSK FPV TX)
    if (nrf.begin(&spiBus)) {
        nrf.setDataRate(RF24_2MBPS);
        nrf.setChannel(NRF_DEFAULT_CH);
        nrf.setPALevel(RF24_PA_HIGH);
        nrf.setAutoAck(false);
        nrf.setPayloadSize(sizeof(NrfVideoPacket));
        nrf.openWritingPipe(NRF_PIPE_ADDR);
        nrf.stopListening();
        g_nrf_ok = true;
    }
}

// ============================================================================
// Stream One OV2640 JPEG Frame Over RF2 (2.4GHz 2Mbps)
// ============================================================================
static void transmit_fpv_frame(uint32_t now_ms) {
    if (!g_cam_ok || !g_nrf_ok) return;
    if (!(g_rc_out.flags & RC_FLAG_VIDEO_EN)) return;
    if (now_ms - g_last_cam_tx < 65u) return; // Target ~15 FPS (leaves ample SPI time for 50Hz LoRa RC!)
    g_last_cam_tx = now_ms;

    camera_fb_t* fb = esp_camera_fb_get();
    if (!fb || fb->len == 0) {
        if (fb) esp_camera_fb_return(fb);
        return;
    }

    static constexpr size_t CHUNK_BYTES = 26u;
    const size_t total_chunks = (fb->len + CHUNK_BYTES - 1u) / CHUNK_BYTES;
    if (total_chunks > 0 && total_chunks <= 255u) {
        const uint16_t fid = g_video_frame_id++;
        for (size_t idx = 0; idx < total_chunks; ++idx) {
            NrfVideoPacket pkt{};
            pkt.frame_id    = fid;
            pkt.chunk_idx   = static_cast<uint8_t>(idx);
            pkt.chunk_total = static_cast<uint8_t>(total_chunks);
            pkt.flags_res   = (1u << 4); // 1 = QVGA 320x240
            const size_t off = idx * CHUNK_BYTES;
            const size_t rem = std::min(CHUNK_BYTES, fb->len - off);
            pkt.data_len    = static_cast<uint8_t>(rem);
            std::memcpy(pkt.data, fb->buf + off, rem);
            nrf.writeFast(&pkt, sizeof(pkt), true);
            if ((idx & 0x07u) == 0x07u) {
                nrf.txStandBy();
            }
        }
        nrf.txStandBy();
    }
    esp_camera_fb_return(fb);
}

// ============================================================================
// Setup & Main Flight Control Loop
// ============================================================================
void setup() {
    init_pwm_outputs();
    analogReadResolution(12);
    analogSetAttenuation(ADC_11db);
    Serial.begin(115200);

    init_radios();
    init_ov2640_camera();
}

void loop() {
    const uint32_t now_ms = millis();

    // 1. Non-blocking RF1 (433MHz SX1268) DIO1 ISR packet handler (zero stall on video or failsafe!)
    if (g_lora_ok && g_lora_rx_flag) {
        g_lora_rx_flag = false;
        uint8_t rx_buf[64];
        const int rstate = lora.readData(rx_buf, sizeof(rx_buf));
        if (rstate == RADIOLIB_ERR_NONE) {
            StreamParser parser;
            DecodedFrame df{};
            const size_t rlen = lora.getPacketLength();
            for (size_t i = 0; i < rlen && i < sizeof(rx_buf); ++i) {
                if (parser.feed(rx_buf[i], df) && df.msg_type == MSG_RC_CONTROL) {
                    RcControlPayload in_rc{};
                    if (decode_rc_payload(df.payload, df.payload_len, in_rc)) {
                        g_rc_rx_count_win++;
                        g_telem.rx_rssi_dbm = static_cast<int8_t>(std::clamp<float>(lora.getRSSI(), -128.0f, 0.0f));
                        g_telem.snr_db_x4   = static_cast<int8_t>(std::clamp<float>(lora.getSNR() * 4.0f, -128.0f, 127.0f));
                        g_safety.apply_rc(in_rc, g_telem.link_quality_pct > 0 ? g_telem.link_quality_pct : 95u, now_ms, g_rc_out);
                        write_pwm_outputs(g_rc_out);

                        // Every 100ms (10Hz), reply immediately inside TX's RX listen slot with TELEMETRY
                        if (now_ms - g_last_telem_tx >= 100u) {
                            g_last_telem_tx = now_ms;
                            g_telem.rx_vbat_mv        = adc_mv_to_vbat_mv(analogReadMilliVolts(rx_pins::VBAT_ADC));
                            g_telem.echo_timestamp_ms = in_rc.timestamp_ms;
                            uint16_t st = 0;
                            if (g_safety.armed)           st |= STATUS_ARMED;
                            if (g_safety.failsafe_active) st |= STATUS_FAILSAFE;
                            if (is_battery_low(g_telem.rx_vbat_mv)) st |= STATUS_LOW_BAT_RX;
                            if (g_lora_ok)                st |= STATUS_RF1_OK;
                            if (g_nrf_ok)                 st |= STATUS_RF2_OK;
                            if (g_cam_ok)                 st |= STATUS_CAM_OK;
                            g_telem.status_flags = st;

                            uint8_t tbuf[TELEM_PAYLOAD_LEN];
                            uint8_t tframe[FRAME_OVERHEAD + TELEM_PAYLOAD_LEN];
                            encode_telemetry_payload(g_telem, tbuf);
                            const size_t flen = encode_frame(MSG_TELEMETRY, g_rx_seq++, tbuf, TELEM_PAYLOAD_LEN, tframe, sizeof(tframe));
                            lora.transmit(tframe, flen);
                            g_lora_rx_flag = false;  // Clear TX_DONE DIO1 edge before re-arming RX
                        }
                    }
                }
            }
        }
        lora.startReceive();
    }

    // 2. Rolling 1-second Link Quality calculation (expected 50 pkts/s)
    if (now_ms - g_lq_window_ms >= 1000u) {
        g_lq_window_ms = now_ms;
        g_telem.link_quality_pct = static_cast<uint8_t>(std::min<uint32_t>(100u, g_rc_rx_count_win * 2u));
        g_rc_rx_count_win = 0;
    }

    // 3. Enforce TX -> RX Hardware Failsafe Law (> 1000ms link loss cuts throttle & disarms!)
    if (g_safety.update_failsafe(now_ms, TX_RX_FAILSAFE_MS, g_rc_out)) {
        write_pwm_outputs(g_rc_out);
    }

    // 4. Stream OV2640 JPEG FPV frame over RF2 (2.4GHz 2Mbps)
    transmit_fpv_frame(now_ms);
}
