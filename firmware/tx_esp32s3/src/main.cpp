/**
 * AERO-LINK v1 — TX Ground Station Firmware (ESP32-S3-WROOM-1-N16R8)
 *
 * Dual-RF Long-Range Architecture (IF-01 .. IF-10 LOCKED):
 *   - Phone <-> TX : Native USB-C CDC-ACM (2,000,000 bps) + NimBLE BLE 5.0 GATT NUS
 *                    ("AERO-TX-01", Service 6e400001-..., RX 6e400002-..., TX 6e400003-..., MTU >= 247)
 *                    + Wi-Fi SoftAP ("AERO-TX-AP", Ch 1 = 2412 MHz, IP 192.168.4.1) Binary WebSocket
 *                    (ws://192.168.4.1:81/ws) for native iPhone / iOS Safari support (0 extra apps!)
 *   - RF1 (SPI2)   : EBYTE E22-400M30S (SX1268 433.0MHz LoRa, +30dBm/1W max, TCXO 1.8V, DIO2/TXEN/RXEN)
 *                    Carries 50Hz RC_CONTROL (18B) uplink + 10Hz TELEMETRY (28B) downlink
 *   - RF2 (SPI3)   : nRF24L01+ PA+LNA / E01-2G4M27D (2.4GHz 2Mbps GFSK, 32-byte burst packets, Ch 108 = 2508MHz)
 *                    Receives fragmented OV2640 JPEG frames and forwards AERO-LINK 0x03 VIDEO_CHUNK to Phone
 *   - Power        : 2S-3S LiPo via LM2596S-5.0 D2PAK-5 -> calibrated VBAT_ADC (IO1, 100k/33k)
 *   - Safety       : Mandatory Arming Interlock (ch3 <= 1050us, LQ >= 20%), Emergency Kill,
 *                    Phone->TX 500ms Failsafe, Antenna Safety boot power cap (starts at 10mW until armed/configured)
 */

#include <Arduino.h>
#include <SPI.h>
#include <Wire.h>
#include <WiFi.h>
#include <WebSocketsServer.h>
#include <RadioLib.h>
#include <RF24.h>
#include <NimBLEDevice.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>
#include <ArduinoJson.h>

#include "aero_link.h"
#include "pin_config.h"

using namespace aerolink;

// ============================================================================
// RF & Protocol Constants
// ============================================================================
static constexpr const char* FW_VERSION       = "1.1.0";
static constexpr const char* BLE_DEVICE_NAME  = "AERO-TX-01";
static constexpr const char* WIFI_AP_SSID     = "AERO-TX-AP";
static constexpr const char* WIFI_AP_PASS     = "aerolink2027";
static constexpr uint8_t     WIFI_AP_CHANNEL  = 1;      // 2412 MHz -> 96 MHz separation from RF2 Ch 108 (2508 MHz)
static constexpr uint16_t    WIFI_WS_PORT     = 81;     // ws://192.168.4.1:81/ws (iPhone iOS Safari native)
static constexpr float       LORA_FREQ_MHZ    = 433.0f;
static constexpr float       LORA_BW_KHZ      = 250.0f;
static constexpr uint8_t     LORA_SF          = 7;      // ~10.9 kbps -> 50Hz RC + 10Hz Telem with ~158dB budget
static constexpr uint8_t     LORA_CR          = 5;      // 4/5
static constexpr uint8_t     LORA_SYNC_WORD   = 0x34;
static constexpr uint8_t     NRF_PIPE_ADDR[5] = {'A', 'E', 'R', 'O', 'V'};

// RF2 2.4GHz Video Fragment Packet (32 bytes exact nRF24L01+ payload)
#pragma pack(push, 1)
struct NrfVideoPacket {
    uint16_t frame_id;
    uint8_t  chunk_idx;
    uint8_t  chunk_total;
    uint8_t  flags_res;    // [7:4] res code (0=160x120, 1=320x240), [3:0] payload_len_hi
    uint8_t  data_len;     // 0..26 bytes
    uint8_t  data[26];
};
#pragma pack(pop)
static_assert(sizeof(NrfVideoPacket) == 32, "NrfVideoPacket must fit single 32B nRF24 packet");

// ============================================================================
// Hardware Drivers
// ============================================================================
SPIClass spiLora(FSPI);
SPIClass spiNrf(HSPI);

Module   loraMod(tx_pins::LORA_NSS, tx_pins::LORA_DIO1, tx_pins::LORA_NRST, tx_pins::LORA_BUSY, spiLora);
SX1268   lora(&loraMod);
RF24     nrf(tx_pins::NRF_CE, tx_pins::NRF_CSN);

Adafruit_SSD1306 oled(128, 64, &Wire, -1);

// BLE GATT NUS state
static NimBLEServer*         g_ble_server  = nullptr;
static NimBLECharacteristic* g_ble_tx_char = nullptr;
static volatile bool         g_ble_connected = false;
static uint8_t               g_ble_rx_ring[2048];
static volatile size_t       g_ble_rx_head = 0;
static volatile size_t       g_ble_rx_tail = 0;

// Wi-Fi SoftAP Binary WebSocket state (native iPhone 12 Pro / iOS Safari link)
static WebSocketsServer      g_ws_server(WIFI_WS_PORT);
static volatile uint8_t      g_ws_clients  = 0;
static uint8_t               g_ws_rx_ring[4096];
static volatile size_t       g_ws_rx_head  = 0;
static volatile size_t       g_ws_rx_tail  = 0;

// Runtime State
static StreamParser      g_phone_parser;
static SafetyState       g_safety;
static RcControlPayload  g_rc_latest{};
static TelemetryPayload  g_telem{};
static BatteryCellMode   g_bat_mode        = BAT_MODE_AUTO;
static uint8_t           g_rf2_channel     = 108;  // 2508 MHz (above Wi-Fi Ch 11)
static uint16_t          g_video_w         = 320;
static uint16_t          g_video_h         = 240;
static uint8_t           g_video_quality   = 18;
static int16_t           g_trims[4]        = {0, 0, 0, 0};
static uint8_t           g_tx_seq          = 0;
static uint8_t           g_applied_pwr_lvl = 255;
static bool              g_lora_ok         = false;
static bool              g_nrf_ok          = false;
static bool              g_oled_ok         = false;

static uint32_t          g_last_rc_tx_ms   = 0;
static uint32_t          g_last_telem_ms   = 0;
static uint32_t          g_last_oled_ms    = 0;
static uint32_t          g_last_rx_rf1_ms  = 0;
static uint32_t          g_tx_pkts_sent    = 0;
static uint32_t          g_rx_telem_ok     = 0;
static uint32_t          g_vid_frames_cnt  = 0;
static uint32_t          g_vid_fps_mark_ms = 0;

// Non-blocking SX1268 DIO1 receive interrupt flag (eliminates blocking receive() stalls)
static volatile bool     g_lora_rx_flag    = false;
static void IRAM_ATTR on_lora_dio1() {
    g_lora_rx_flag = true;
}

// Physical BTN_BIND (IO7) debounced power-level override & non-blocking buzzer chirp
static uint8_t           g_btn_pwr_override = 0xFFu;  // 0xFF = follow Phone tx_power_level
static uint8_t           g_last_phone_pwr   = 0xFFu;
static bool              g_btn_prev_low     = false;
static uint32_t          g_btn_debounce_ms  = 0;
static uint32_t          g_buzz_chirp_until = 0;

// ============================================================================
// Transport Output (Triple: USB-C CDC-ACM + BLE GATT NUS + Wi-Fi SoftAP WS)
// ============================================================================
static void send_to_phone(const uint8_t* data, size_t len) {
    // 1. Native USB-C CDC-ACM (2 Mbps)
    if (Serial && Serial.availableForWrite() >= static_cast<int>(len)) {
        Serial.write(data, len);
    }
    // 2. BLE GATT NUS Notify (chunked to <= 240B for MTU >= 247)
    if (g_ble_connected && g_ble_tx_char != nullptr) {
        size_t off = 0;
        while (off < len) {
            const size_t chunk = std::min(BLE_MAX_CHUNK, len - off);
            g_ble_tx_char->setValue(data + off, chunk);
            g_ble_tx_char->notify();
            off += chunk;
        }
    }
    // 3. Wi-Fi SoftAP Binary WebSocket (iPhone / iOS Safari zero-app high-speed link)
    if (g_ws_clients > 0) {
        g_ws_server.broadcastBIN(data, len);
    }
}

static void send_log_text(const char* text) {
    uint8_t frame[160];
    const size_t n = std::min<size_t>(std::strlen(text), 140u);
    const size_t flen = encode_frame(MSG_LOG_TEXT, g_tx_seq++,
                                     reinterpret_cast<const uint8_t*>(text),
                                     static_cast<uint16_t>(n), frame, sizeof(frame));
    if (flen > 0) send_to_phone(frame, flen);
}

static void send_heartbeat_pong(uint8_t req_seq) {
    // JSON keys strictly aligned with webapp/src/protocol/aeroLink.ts + IF-01..IF-10!
    char json_buf[320];
    const int n = std::snprintf(
        json_buf, sizeof(json_buf),
        "{\"fw\":\"%s\",\"mcu\":\"ESP32-S3-N16R8\",\"rf1\":\"E22-400M30S-1W\","
        "\"rf2\":\"E01-2G4-PA-LNA\",\"vid\":\"chunk\",\"pcbTxMm\":\"94.0x76.0\","
        "\"pcbRxMm\":\"84.0x68.0\",\"wifiSsid\":\"%s\",\"wifiAp\":\"192.168.4.1:%u\"}",
        FW_VERSION, WIFI_AP_SSID, WIFI_WS_PORT
    );
    uint8_t frame[352];
    const size_t flen = encode_frame(MSG_HEARTBEAT_PONG, req_seq,
                                     reinterpret_cast<const uint8_t*>(json_buf),
                                     static_cast<uint16_t>(n), frame, sizeof(frame));
    if (flen > 0) send_to_phone(frame, flen);
}

// ============================================================================
// BLE GATT NUS Callbacks
// ============================================================================
class TxBleServerCallbacks : public NimBLEServerCallbacks {
    void onConnect(NimBLEServer* /*srv*/) override { g_ble_connected = true; }
    void onDisconnect(NimBLEServer* /*srv*/) override {
        g_ble_connected = false;
        NimBLEDevice::startAdvertising();
    }
};

class TxBleRxCallbacks : public NimBLECharacteristicCallbacks {
    void onWrite(NimBLECharacteristic* ch) override {
        const std::string val = ch->getValue();
        for (char c : val) {
            const size_t next = (g_ble_rx_head + 1u) % sizeof(g_ble_rx_ring);
            if (next != g_ble_rx_tail) {
                g_ble_rx_ring[g_ble_rx_head] = static_cast<uint8_t>(c);
                g_ble_rx_head = next;
            }
        }
    }
};

static void init_ble_nus() {
    NimBLEDevice::init(BLE_DEVICE_NAME);
    NimBLEDevice::setMTU(BLE_TARGET_MTU);
    NimBLEDevice::setPower(ESP_PWR_LVL_P9);

    g_ble_server = NimBLEDevice::createServer();
    g_ble_server->setCallbacks(new TxBleServerCallbacks());

    NimBLEService* svc = g_ble_server->createService(BLE_NUS_SVC_UUID);
    NimBLECharacteristic* rx_char = svc->createCharacteristic(
        BLE_NUS_RX_UUID, NIMBLE_PROPERTY::WRITE | NIMBLE_PROPERTY::WRITE_NR
    );
    rx_char->setCallbacks(new TxBleRxCallbacks());

    g_ble_tx_char = svc->createCharacteristic(BLE_NUS_TX_UUID, NIMBLE_PROPERTY::NOTIFY);
    svc->start();

    NimBLEAdvertising* adv = NimBLEDevice::getAdvertising();
    adv->addServiceUUID(BLE_NUS_SVC_UUID);
    adv->setScanResponse(true);
    adv->start();
}

// ============================================================================
// Wi-Fi SoftAP + Binary WebSocket Server (Native iPhone / iOS Safari Bridge)
// ============================================================================
static void on_ws_event(uint8_t /*num*/, WStype_t type, uint8_t* payload, size_t length) {
    switch (type) {
        case WStype_CONNECTED:
            g_ws_clients = g_ws_server.connectedClients(false);
            break;
        case WStype_DISCONNECTED:
            g_ws_clients = g_ws_server.connectedClients(false);
            break;
        case WStype_BIN:
            for (size_t i = 0; i < length; ++i) {
                const size_t next = (g_ws_rx_head + 1u) % sizeof(g_ws_rx_ring);
                if (next != g_ws_rx_tail) {
                    g_ws_rx_ring[g_ws_rx_head] = payload[i];
                    g_ws_rx_head = next;
                }
            }
            break;
        default:
            break;
    }
}

static void init_wifi_softap_ws() {
    WiFi.mode(WIFI_AP);
    // Low TX power (+11 dBm) suffices for the phone clipped 5cm above the TX and avoids front-end
    // desensitization of the nearby RF2 2.4GHz nRF24L01+ PA+LNA receiver on Ch 108 (2508 MHz).
    WiFi.setTxPower(WIFI_POWER_11dBm);
    WiFi.softAP(WIFI_AP_SSID, WIFI_AP_PASS, WIFI_AP_CHANNEL, 0, 2);
    g_ws_server.begin();
    g_ws_server.onEvent(on_ws_event);
}

// ============================================================================
// RF1 (E22-400M30S 1W) Power Mapping & Dynamic Control
// ============================================================================
static void apply_lora_power(uint8_t level, int8_t rx_rssi_dbm) {
    // E22-400M30S has internal +8dB PA after SX1268 (+22dBm SX1268 -> +30dBm/1W antenna!)
    int8_t sx_dbm = 2; // 0 = Low (~10mW safe default)
    uint8_t eff_lvl = level;
    if (level == TX_PWR_DYNAMIC) {
        if (rx_rssi_dbm > -65) eff_lvl = TX_PWR_LOW_10MW;
        else if (rx_rssi_dbm > -82) eff_lvl = TX_PWR_MED_100MW;
        else if (rx_rssi_dbm > -95) eff_lvl = TX_PWR_HIGH_500MW;
        else eff_lvl = TX_PWR_MAX_1000MW;
    }
    if (eff_lvl == g_applied_pwr_lvl) return;
    switch (eff_lvl) {
        case TX_PWR_LOW_10MW:   sx_dbm = 2;  break;  // ~+10 dBm (10mW)
        case TX_PWR_MED_100MW:  sx_dbm = 12; break;  // ~+20 dBm (100mW)
        case TX_PWR_HIGH_500MW: sx_dbm = 19; break;  // ~+27 dBm (500mW)
        case TX_PWR_MAX_1000MW: sx_dbm = 22; break;  // +30 dBm (1000mW / 1W)
        default:                sx_dbm = 12; break;
    }
    if (g_lora_ok) {
        lora.setOutputPower(sx_dbm);
    }
    g_applied_pwr_lvl = eff_lvl;
}

static void init_rf1_lora() {
    spiLora.begin(tx_pins::LORA_SCK, tx_pins::LORA_MISO, tx_pins::LORA_MOSI, tx_pins::LORA_NSS);
    // E22-400M30S: 1.8V TCXO powered via DIO3, RF switch controlled by TXEN/RXEN!
    int st = lora.begin(LORA_FREQ_MHZ, LORA_BW_KHZ, LORA_SF, LORA_CR, LORA_SYNC_WORD, 2, 8, 1.8f, false);
    if (st == RADIOLIB_ERR_NONE) {
        lora.setRfSwitchPins(tx_pins::LORA_RXEN, tx_pins::LORA_TXEN);
        lora.setDio2AsRfSwitch(false);
        lora.setCRC(true);
        lora.setPacketReceivedAction(on_lora_dio1);
        g_lora_ok = true;
        apply_lora_power(TX_PWR_LOW_10MW, -60);
        g_lora_rx_flag = false;
        lora.startReceive();
    } else {
        g_lora_ok = false;
    }
}

static void init_rf2_nrf24() {
    spiNrf.begin(tx_pins::NRF_SCK, tx_pins::NRF_MISO, tx_pins::NRF_MOSI, tx_pins::NRF_CSN);
    if (nrf.begin(&spiNrf)) {
        nrf.setDataRate(RF24_2MBPS);
        nrf.setChannel(g_rf2_channel);
        nrf.setPALevel(RF24_PA_LOW);  // TX acts primarily as 2.4GHz FPV receiver
        nrf.setAutoAck(false);        // Low-latency broadcast video stream (no stall on dropped packet)
        nrf.setPayloadSize(sizeof(NrfVideoPacket));
        nrf.openReadingPipe(1, NRF_PIPE_ADDR);
        nrf.startListening();
        g_nrf_ok = true;
    } else {
        g_nrf_ok = false;
    }
}

// ============================================================================
// CONFIG_SET Handler (mirrors webapp/src/protocol/aeroLink.ts ConfigSetPayload)
// ============================================================================
static void handle_config_set(uint8_t seq, const uint8_t* payload, uint16_t len) {
    JsonDocument doc;
    if (deserializeJson(doc, payload, len) != DeserializationError::Ok) {
        return;
    }
    if (!doc["rfChannel"].isNull()) {
        const uint8_t ch = static_cast<uint8_t>(std::clamp<int>(doc["rfChannel"].as<int>(), 0, 125));
        g_rf2_channel = ch;
        if (g_nrf_ok) {
            nrf.stopListening();
            nrf.setChannel(g_rf2_channel);
            nrf.startListening();
        }
    }
    if (!doc["videoWidth"].isNull())   g_video_w       = doc["videoWidth"].as<uint16_t>();
    if (!doc["videoHeight"].isNull())  g_video_h       = doc["videoHeight"].as<uint16_t>();
    if (!doc["videoQuality"].isNull()) g_video_quality = doc["videoQuality"].as<uint8_t>();
    if (!doc["batteryMode"].isNull()) {
        const char* bm = doc["batteryMode"].as<const char*>();
        if (bm && std::strcmp(bm, "2S") == 0) g_bat_mode = BAT_MODE_2S;
        else if (bm && std::strcmp(bm, "3S") == 0) g_bat_mode = BAT_MODE_3S;
        else g_bat_mode = BAT_MODE_AUTO;
    }
    if (!doc["failsafeMode"].isNull()) {
        const char* fm = doc["failsafeMode"].as<const char*>();
        g_safety.rth_on_failsafe = (fm && std::strcmp(fm, "rth") == 0);
    }
    if (doc["trims"].is<JsonArray>()) {
        JsonArray arr = doc["trims"].as<JsonArray>();
        for (size_t i = 0; i < 4 && i < arr.size(); ++i) {
            g_trims[i] = static_cast<int16_t>(std::clamp<int>(arr[i].as<int>(), -100, 100));
        }
    }

    char ack_json[192];
    const int n = std::snprintf(
        ack_json, sizeof(ack_json),
        "{\"ok\":true,\"rfChannel\":%u,\"videoWidth\":%u,\"videoHeight\":%u,\"videoQuality\":%u}",
        g_rf2_channel, g_video_w, g_video_h, g_video_quality
    );
    uint8_t frame[224];
    const size_t flen = encode_frame(MSG_CONFIG_ACK, seq,
                                     reinterpret_cast<const uint8_t*>(ack_json),
                                     static_cast<uint16_t>(n), frame, sizeof(frame));
    if (flen > 0) send_to_phone(frame, flen);
}

// ============================================================================
// Incoming Phone Byte Processing
// ============================================================================
static void process_phone_byte(uint8_t b, uint32_t now_ms) {
    DecodedFrame df{};
    if (!g_phone_parser.feed(b, df)) return;

    switch (df.msg_type) {
        case MSG_RC_CONTROL: {
            RcControlPayload raw_rc{};
            if (decode_rc_payload(df.payload, df.payload_len, raw_rc)) {
                // Apply user stick trims (CH1..CH4)
                for (int i = 0; i < 4; ++i) {
                    const int v = static_cast<int>(raw_rc.channels[i]) + g_trims[i];
                    raw_rc.channels[i] = static_cast<uint16_t>(std::clamp<int>(v, PWM_MIN_US, PWM_MAX_US));
                }
                g_safety.apply_rc(raw_rc, g_telem.link_quality_pct, now_ms, g_rc_latest);
                g_telem.echo_timestamp_ms = raw_rc.timestamp_ms;
                if (raw_rc.tx_power_level != g_last_phone_pwr) {
                    g_last_phone_pwr = raw_rc.tx_power_level;
                    g_btn_pwr_override = 0xFFu;  // Phone explicitly changed power level -> follow Phone
                }
                const uint8_t eff_pwr = (g_btn_pwr_override <= TX_PWR_DYNAMIC)
                                            ? g_btn_pwr_override
                                            : g_rc_latest.tx_power_level;
                apply_lora_power(eff_pwr, g_telem.rx_rssi_dbm);
            }
            break;
        }
        case MSG_HEARTBEAT_PING:
            send_heartbeat_pong(df.seq);
            break;
        case MSG_CONFIG_SET:
            handle_config_set(df.seq, df.payload, df.payload_len);
            break;
        default:
            break;
    }
}

// ============================================================================
// Physical BTN_BIND (IO7) — Debounced TX Power Level Step (L0..L4) + Chirp
// ============================================================================
static void poll_bind_button(uint32_t now_ms) {
    const bool low = (digitalRead(tx_pins::BTN_BIND) == LOW);
    if (low && !g_btn_prev_low && (now_ms - g_btn_debounce_ms >= 50u)) {
        g_btn_debounce_ms = now_ms;
        const uint8_t cur = (g_btn_pwr_override <= TX_PWR_DYNAMIC)
                                ? g_btn_pwr_override
                                : g_applied_pwr_lvl;
        g_btn_pwr_override = static_cast<uint8_t>((cur + 1u) % 5u);
        apply_lora_power(g_btn_pwr_override, g_telem.rx_rssi_dbm);
        g_buzz_chirp_until = now_ms + 35u;
        char msg[24];
        std::snprintf(msg, sizeof(msg), "PWR_BTN:L%u", g_btn_pwr_override);
        send_log_text(msg);
    }
    g_btn_prev_low = low;
}

// ============================================================================
// RF2 2.4GHz Video Packet Reception -> AERO-LINK 0x03 VIDEO_CHUNK Forwarder
// ============================================================================
static void poll_rf2_video(uint32_t now_ms) {
    if (!g_nrf_ok || !(g_rc_latest.flags & RC_FLAG_VIDEO_EN)) return;

    while (nrf.available()) {
        NrfVideoPacket pkt{};
        nrf.read(&pkt, sizeof(pkt));
        if (pkt.data_len == 0 || pkt.data_len > sizeof(pkt.data) || pkt.chunk_total == 0) continue;

        digitalWrite(tx_pins::LED_FPV_2G4, HIGH);
        const uint16_t w = ((pkt.flags_res >> 4) == 0) ? 160u : 320u;
        const uint16_t h = ((pkt.flags_res >> 4) == 0) ? 120u : 240u;

        // Forward chunk directly as AERO-LINK 0x03 VIDEO_CHUNK
        VideoChunkHeader hdr{pkt.frame_id, pkt.chunk_idx, pkt.chunk_total, CODEC_JPEG, w, h};
        uint8_t vpayload[VIDEO_HDR_LEN + 26];
        uint8_t vframe[FRAME_OVERHEAD + VIDEO_HDR_LEN + 26];
        const size_t plen = encode_video_chunk_payload(hdr, pkt.data, pkt.data_len, vpayload, sizeof(vpayload));
        const size_t flen = encode_frame(MSG_VIDEO_CHUNK, g_tx_seq++, vpayload,
                                         static_cast<uint16_t>(plen), vframe, sizeof(vframe));
        if (flen > 0) send_to_phone(vframe, flen);

        if (pkt.chunk_idx + 1u == pkt.chunk_total) {
            g_vid_frames_cnt++;
        }
    }

    if (now_ms - g_vid_fps_mark_ms >= 1000u) {
        g_telem.video_fps = static_cast<uint8_t>(std::min<uint32_t>(60u, g_vid_frames_cnt));
        g_vid_frames_cnt  = 0;
        g_vid_fps_mark_ms = now_ms;
        if (g_telem.video_fps == 0) digitalWrite(tx_pins::LED_FPV_2G4, LOW);
    }
}

// ============================================================================
// OLED Local Status Display (128x64 I2C)
// ============================================================================
static void update_oled(uint32_t now_ms) {
    if (!g_oled_ok || now_ms - g_last_oled_ms < 250u) return;
    g_last_oled_ms = now_ms;

    oled.clearDisplay();
    oled.setTextSize(1);
    oled.setTextColor(SSD1306_WHITE);
    oled.setCursor(0, 0);
    oled.printf("AERO-LINK TX %s", g_safety.armed ? "[ARM]" : (g_safety.failsafe_active ? "[FS!]" : "[SAFE]"));
    oled.setCursor(0, 12);
    oled.printf("TX:%.2fV  RX:%.2fV", g_telem.tx_vbat_mv / 1000.0f, g_telem.rx_vbat_mv / 1000.0f);
    oled.setCursor(0, 24);
    oled.printf("433M LQ:%3u%% %ddBm", g_telem.link_quality_pct, g_telem.tx_rssi_dbm);
    oled.setCursor(0, 36);
    oled.printf("FPV 2.4G Ch%3u %2uFPS", g_rf2_channel, g_telem.video_fps);
    oled.setCursor(0, 48);
    const char* link_lbl = (g_ws_clients > 0) ? "WIFI" : (g_ble_connected ? "BLE" : "USB");
    oled.printf("LINK:%s PWR:L%u", link_lbl, g_applied_pwr_lvl);
    oled.display();
}

// ============================================================================
// Arduino Setup & Real-Time Loop
// ============================================================================
void setup() {
    pinMode(tx_pins::LED_LINK_433, OUTPUT);
    pinMode(tx_pins::LED_FPV_2G4, OUTPUT);
    pinMode(tx_pins::LED_USB_BLE, OUTPUT);
    pinMode(tx_pins::BUZZ_CTRL, OUTPUT);
    pinMode(tx_pins::BTN_BIND, INPUT_PULLUP);
    digitalWrite(tx_pins::BUZZ_CTRL, LOW);

    analogReadResolution(12);
    analogSetAttenuation(ADC_11db);

    Serial.begin(2000000);
    Wire.begin(tx_pins::I2C_SDA, tx_pins::I2C_SCL, 400000);
    g_oled_ok = oled.begin(SSD1306_SWITCHCAPVCC, 0x3C);

    init_ble_nus();
    init_wifi_softap_ws();
    init_rf1_lora();
    init_rf2_nrf24();

    // Short startup chirp
    digitalWrite(tx_pins::BUZZ_CTRL, HIGH);
    delay(40);
    digitalWrite(tx_pins::BUZZ_CTRL, LOW);
    send_log_text("TX_READY_USB_BLE_WIFI_AP");
}

void loop() {
    const uint32_t now_ms = millis();

    // 1. Poll Wi-Fi SoftAP WebSocket server & drain USB-C, BLE GATT, and Wi-Fi WS incoming bytes
    g_ws_server.loop();
    while (Serial.available() > 0) {
        process_phone_byte(static_cast<uint8_t>(Serial.read()), now_ms);
    }
    while (g_ble_rx_tail != g_ble_rx_head) {
        const uint8_t b = g_ble_rx_ring[g_ble_rx_tail];
        g_ble_rx_tail = (g_ble_rx_tail + 1u) % sizeof(g_ble_rx_ring);
        process_phone_byte(b, now_ms);
    }
    while (g_ws_rx_tail != g_ws_rx_head) {
        const uint8_t b = g_ws_rx_ring[g_ws_rx_tail];
        g_ws_rx_tail = (g_ws_rx_tail + 1u) % sizeof(g_ws_rx_ring);
        process_phone_byte(b, now_ms);
    }

    // 1b. Poll physical BTN_BIND (IO7) and drive non-blocking buzzer output
    poll_bind_button(now_ms);
    const bool buzz_on = ((g_rc_latest.flags & RC_FLAG_BUZZER) != 0u) || (now_ms < g_buzz_chirp_until);
    digitalWrite(tx_pins::BUZZ_CTRL, buzz_on ? HIGH : LOW);

    // 2. Enforce Phone -> TX 500ms Failsafe Law
    g_safety.update_failsafe(now_ms, PHONE_TX_FAILSAFE_MS, g_rc_latest);
    digitalWrite(tx_pins::LED_USB_BLE, (!g_safety.failsafe_active || g_ble_connected || g_ws_clients > 0) ? HIGH : LOW);

    // 3a. Non-blocking RF1 DIO1 ISR Telemetry Downlink Handler (zero stall!)
    if (g_lora_ok && g_lora_rx_flag) {
        g_lora_rx_flag = false;
        uint8_t rx_buf[64];
        const int rstate = lora.readData(rx_buf, sizeof(rx_buf));
        if (rstate == RADIOLIB_ERR_NONE) {
            StreamParser rf_parser;
            DecodedFrame rf_df{};
            const size_t rlen = lora.getPacketLength();
            for (size_t i = 0; i < rlen && i < sizeof(rx_buf); ++i) {
                if (rf_parser.feed(rx_buf[i], rf_df) && rf_df.msg_type == MSG_TELEMETRY) {
                    TelemetryPayload rx_t{};
                    if (decode_telemetry_payload(rf_df.payload, rf_df.payload_len, rx_t)) {
                        g_telem.rx_vbat_mv     = rx_t.rx_vbat_mv;
                        g_telem.rx_rssi_dbm    = rx_t.rx_rssi_dbm;
                        g_telem.roll_deg_x10   = rx_t.roll_deg_x10;
                        g_telem.pitch_deg_x10  = rx_t.pitch_deg_x10;
                        g_telem.yaw_deg_x10    = rx_t.yaw_deg_x10;
                        g_telem.altitude_cm    = rx_t.altitude_cm;
                        g_telem.speed_cms      = rx_t.speed_cms;
                        g_telem.status_flags   = rx_t.status_flags;
                        g_telem.tx_rssi_dbm    = static_cast<int8_t>(std::clamp<float>(lora.getRSSI(), -128.0f, 0.0f));
                        g_telem.snr_db_x4      = static_cast<int8_t>(std::clamp<float>(lora.getSNR() * 4.0f, -128.0f, 127.0f));
                        g_last_rx_rf1_ms       = now_ms;
                        g_rx_telem_ok++;
                    }
                }
            }
        }
        lora.startReceive();
    }

    // 3b. 50 Hz RF1 (433MHz 1W) Uplink RC Frame -> immediate non-blocking RX listen window
    if (g_lora_ok && (now_ms - g_last_rc_tx_ms >= 20u)) {
        g_last_rc_tx_ms = now_ms;
        uint8_t rc_buf[RC_PAYLOAD_LEN];
        uint8_t rf_frame[FRAME_OVERHEAD + RC_PAYLOAD_LEN];
        encode_rc_payload(g_rc_latest, rc_buf);
        const size_t flen = encode_frame(MSG_RC_CONTROL, g_tx_seq++, rc_buf, RC_PAYLOAD_LEN, rf_frame, sizeof(rf_frame));
        lora.transmit(rf_frame, flen);
        g_tx_pkts_sent++;
        // Clear TX_DONE DIO1 edge and switch immediately to non-blocking RX listen window
        g_lora_rx_flag = false;
        lora.startReceive();
    }

    // 4. Poll RF2 2.4GHz 2Mbps Digital FPV Video Packets
    poll_rf2_video(now_ms);

    // 5. 10 Hz TELEMETRY Frame to Phone (USB-C + BLE GATT NUS)
    if (now_ms - g_last_telem_ms >= 100u) {
        g_last_telem_ms = now_ms;
        const uint32_t adc_mv = analogReadMilliVolts(tx_pins::VBAT_ADC);
        g_telem.tx_vbat_mv = adc_mv_to_vbat_mv(adc_mv);

        const bool rf_alive = (g_last_rx_rf1_ms > 0) && ((now_ms - g_last_rx_rf1_ms) <= TX_RX_FAILSAFE_MS);
        g_telem.link_quality_pct = rf_alive ? 98u : 0u;
        digitalWrite(tx_pins::LED_LINK_433, rf_alive ? HIGH : LOW);

        uint16_t st = g_telem.status_flags;
        st = g_safety.armed ? (st | STATUS_ARMED) : (st & ~STATUS_ARMED);
        st = g_safety.failsafe_active ? (st | STATUS_FAILSAFE) : (st & ~STATUS_FAILSAFE);
        st = is_battery_low(g_telem.tx_vbat_mv, g_bat_mode) ? (st | STATUS_LOW_BAT_TX) : (st & ~STATUS_LOW_BAT_TX);
        st = is_battery_low(g_telem.rx_vbat_mv, g_bat_mode) ? (st | STATUS_LOW_BAT_RX) : (st & ~STATUS_LOW_BAT_RX);
        st = g_lora_ok ? (st | STATUS_RF1_OK) : (st & ~STATUS_RF1_OK);
        st = g_nrf_ok ? (st | STATUS_RF2_OK) : (st & ~STATUS_RF2_OK);
        g_telem.status_flags = st;

        uint8_t tbuf[TELEM_PAYLOAD_LEN];
        uint8_t tframe[FRAME_OVERHEAD + TELEM_PAYLOAD_LEN];
        encode_telemetry_payload(g_telem, tbuf);
        const size_t flen = encode_frame(MSG_TELEMETRY, g_tx_seq++, tbuf, TELEM_PAYLOAD_LEN, tframe, sizeof(tframe));
        if (flen > 0) send_to_phone(tframe, flen);
    }

    // 6. Local SSD1306 OLED Status Refresh
    update_oled(now_ms);
}
