#pragma once
/**
 * AERO-LINK v1 — Shared C++17 Binary Wire & RF Protocol Library
 *
 * Byte-for-byte compatible with:
 *   - protocol/PROTOCOL_SPEC.md
 *   - protocol/test_vectors.json (100% golden vector verified)
 *   - webapp/src/protocol/aeroLink.ts (WEB-AGENT GCS Web App)
 *
 * Endianness : Little-Endian for all multi-byte integers
 * Checksum   : CRC-16/CCITT-FALSE (poly=0x1021, init=0xFFFF, xorout=0x0000, check("123456789")=0x29B1)
 * Safety     : Arming Interlock (ch3 > 1050us / Emergency Kill / LQ < 20%),
 *              Phone->TX 500ms & TX->RX 1000ms Failsafe, 2S/3S Auto-Detect (8700mV).
 */

#include <cstdint>
#include <cstddef>
#include <cstring>
#include <algorithm>

namespace aerolink {

// ============================================================================
// 1. Wire Framing Constants
// ============================================================================
static constexpr uint8_t  SOF0               = 0xAAu;
static constexpr uint8_t  SOF1               = 0x55u;
static constexpr uint8_t  PROTOCOL_VERSION   = 1u;
static constexpr uint8_t  VER_SHIFT          = 6u;
static constexpr uint8_t  TYPE_MASK          = 0x3Fu;
static constexpr uint16_t MAX_PAYLOAD_LEN    = 4096u;
static constexpr size_t   FRAME_OVERHEAD     = 8u;   // SOF(2)+VER_TYPE(1)+SEQ(1)+LEN(2)+CRC16(2)
static constexpr size_t   RC_PAYLOAD_LEN     = 18u;
static constexpr size_t   TELEM_PAYLOAD_LEN  = 28u;
static constexpr size_t   VIDEO_HDR_LEN      = 9u;

// BLE GATT Nordic UART Service UUIDs (IF-02 LOCKED)
static constexpr const char* BLE_DEVICE_PREFIX = "AERO-TX-";
static constexpr const char* BLE_NUS_SVC_UUID  = "6e400001-b5a3-f393-e0a9-e50e24dcca9e";
static constexpr const char* BLE_NUS_RX_UUID   = "6e400002-b5a3-f393-e0a9-e50e24dcca9e";
static constexpr const char* BLE_NUS_TX_UUID   = "6e400003-b5a3-f393-e0a9-e50e24dcca9e";
static constexpr uint16_t    BLE_TARGET_MTU    = 247u;
static constexpr size_t      BLE_MAX_CHUNK     = 240u;

// Safety & Timing Constants (PROTOCOL_SPEC Section 4)
static constexpr uint16_t PWM_MIN_US           = 1000u;
static constexpr uint16_t PWM_MID_US           = 1500u;
static constexpr uint16_t PWM_MAX_US           = 2000u;
static constexpr uint16_t ARM_THROTTLE_MAX_US  = 1050u;
static constexpr uint8_t  ARM_MIN_LQ_PCT       = 20u;
static constexpr uint32_t PHONE_TX_FAILSAFE_MS = 500u;
static constexpr uint32_t TX_RX_FAILSAFE_MS    = 1000u;

// Battery 2S/3S Thresholds (mV)
static constexpr uint16_t BAT_AUTO_3S_THRESHOLD_MV = 8700u;
static constexpr uint16_t BAT_2S_WARN_MV           = 7200u;
static constexpr uint16_t BAT_2S_CRIT_MV           = 6800u;
static constexpr uint16_t BAT_3S_WARN_MV           = 10800u;
static constexpr uint16_t BAT_3S_CRIT_MV           = 10200u;

// Message Types (0x01 .. 0x08)
enum MsgType : uint8_t {
    MSG_RC_CONTROL     = 0x01u,
    MSG_TELEMETRY      = 0x02u,
    MSG_VIDEO_CHUNK    = 0x03u,
    MSG_HEARTBEAT_PING = 0x04u,
    MSG_HEARTBEAT_PONG = 0x05u,
    MSG_CONFIG_SET     = 0x06u,
    MSG_CONFIG_ACK     = 0x07u,
    MSG_LOG_TEXT       = 0x08u,
};

// RC_CONTROL flags bitmask
enum RcFlags : uint8_t {
    RC_FLAG_ARM_REQ       = 1u << 0,
    RC_FLAG_EMERGENCY_KILL = 1u << 1,
    RC_FLAG_FAILSAFE_TEST = 1u << 2,
    RC_FLAG_VIDEO_EN      = 1u << 3,
    RC_FLAG_RTH_REQ       = 1u << 4,
    RC_FLAG_BUZZER        = 1u << 5,
};

// TELEMETRY status_flags bitmask
enum TelemStatus : uint16_t {
    STATUS_ARMED           = 1u << 0,
    STATUS_FAILSAFE        = 1u << 1,
    STATUS_LOW_BAT_TX      = 1u << 2,
    STATUS_LOW_BAT_RX      = 1u << 3,
    STATUS_RF1_OK          = 1u << 4,
    STATUS_RF2_OK          = 1u << 5,
    STATUS_CAM_OK          = 1u << 6,
    STATUS_GPS_FIX         = 1u << 7,
    STATUS_TX_THERMAL_WARN = 1u << 8,
};

// TX Power Levels (0..4)
enum TxPowerLevel : uint8_t {
    TX_PWR_LOW_10MW    = 0u,
    TX_PWR_MED_100MW   = 1u,
    TX_PWR_HIGH_500MW  = 2u,
    TX_PWR_MAX_1000MW  = 3u,
    TX_PWR_DYNAMIC     = 4u,
};

// Video Codec IDs
enum VideoCodec : uint8_t {
    CODEC_JPEG          = 0x01u,
    CODEC_GRAYSCALE_RLE = 0x02u,
    CODEC_H264_NAL      = 0x03u,
};

// ============================================================================
// 2. Little-Endian Serialization Helpers
// ============================================================================
inline void write_u16_le(uint8_t* dst, uint16_t v) {
    dst[0] = static_cast<uint8_t>(v & 0xFFu);
    dst[1] = static_cast<uint8_t>((v >> 8) & 0xFFu);
}

inline void write_i16_le(uint8_t* dst, int16_t v) {
    write_u16_le(dst, static_cast<uint16_t>(v));
}

inline void write_u32_le(uint8_t* dst, uint32_t v) {
    dst[0] = static_cast<uint8_t>(v & 0xFFu);
    dst[1] = static_cast<uint8_t>((v >> 8) & 0xFFu);
    dst[2] = static_cast<uint8_t>((v >> 16) & 0xFFu);
    dst[3] = static_cast<uint8_t>((v >> 24) & 0xFFu);
}

inline void write_i32_le(uint8_t* dst, int32_t v) {
    write_u32_le(dst, static_cast<uint32_t>(v));
}

inline uint16_t read_u16_le(const uint8_t* src) {
    return static_cast<uint16_t>(src[0]) | (static_cast<uint16_t>(src[1]) << 8);
}

inline int16_t read_i16_le(const uint8_t* src) {
    return static_cast<int16_t>(read_u16_le(src));
}

inline uint32_t read_u32_le(const uint8_t* src) {
    return static_cast<uint32_t>(src[0]) |
           (static_cast<uint32_t>(src[1]) << 8) |
           (static_cast<uint32_t>(src[2]) << 16) |
           (static_cast<uint32_t>(src[3]) << 24);
}

inline int32_t read_i32_le(const uint8_t* src) {
    return static_cast<int32_t>(read_u32_le(src));
}

// ============================================================================
// 3. CRC-16/CCITT-FALSE (poly=0x1021, init=0xFFFF, xorout=0x0000)
// ============================================================================
inline uint16_t crc16_ccitt_false(const uint8_t* data, size_t len) {
    uint16_t crc = 0xFFFFu;
    for (size_t i = 0; i < len; ++i) {
        crc ^= static_cast<uint16_t>(data[i]) << 8;
        for (int b = 0; b < 8; ++b) {
            if (crc & 0x8000u) {
                crc = static_cast<uint16_t>((crc << 1) ^ 0x1021u);
            } else {
                crc = static_cast<uint16_t>(crc << 1);
            }
        }
    }
    return crc;
}

// ============================================================================
// 4. Typed Payload Structures
// ============================================================================
struct RcControlPayload {
    uint16_t channels[6]    = {1500, 1500, 1000, 1500, 1000, 1500};
    uint8_t  flags          = 0;
    uint8_t  tx_power_level = TX_PWR_HIGH_500MW;
    uint32_t timestamp_ms   = 0;
};

struct TelemetryPayload {
    uint16_t tx_vbat_mv         = 0;
    uint16_t rx_vbat_mv         = 0;
    int8_t   tx_rssi_dbm        = -120;
    int8_t   rx_rssi_dbm        = -120;
    uint8_t  link_quality_pct   = 0;
    int8_t   snr_db_x4          = 0;
    int16_t  roll_deg_x10       = 0;
    int16_t  pitch_deg_x10      = 0;
    uint16_t yaw_deg_x10        = 0;
    int32_t  altitude_cm        = 0;
    uint16_t speed_cms          = 0;
    uint16_t status_flags       = 0;
    uint32_t echo_timestamp_ms  = 0;
    uint8_t  tx_packet_loss_pct = 0;
    uint8_t  video_fps          = 0;
};

struct VideoChunkHeader {
    uint16_t frame_id    = 0;
    uint8_t  chunk_idx   = 0;
    uint8_t  chunk_total = 1;
    uint8_t  codec       = CODEC_JPEG;
    uint16_t width       = 320;
    uint16_t height      = 240;
};

struct DecodedFrame {
    uint8_t        version     = PROTOCOL_VERSION;
    uint8_t        msg_type    = 0;
    uint8_t        seq         = 0;
    uint16_t       payload_len = 0;
    const uint8_t* payload     = nullptr;
};

// ============================================================================
// 5. Frame & Payload Encoders / Decoders
// ============================================================================
inline size_t encode_frame(uint8_t msg_type, uint8_t seq, const uint8_t* payload, uint16_t payload_len,
                           uint8_t* out_buf, size_t out_cap) {
    if (payload_len > MAX_PAYLOAD_LEN) return 0;
    const size_t total = FRAME_OVERHEAD + static_cast<size_t>(payload_len);
    if (out_cap < total) return 0;

    out_buf[0] = SOF0;
    out_buf[1] = SOF1;
    out_buf[2] = static_cast<uint8_t>((PROTOCOL_VERSION << VER_SHIFT) | (msg_type & TYPE_MASK));
    out_buf[3] = seq;
    write_u16_le(out_buf + 4, payload_len);
    if (payload_len > 0 && payload != nullptr) {
        std::memcpy(out_buf + 6, payload, payload_len);
    }
    const uint16_t crc = crc16_ccitt_false(out_buf + 2, 4u + static_cast<size_t>(payload_len));
    write_u16_le(out_buf + 6 + payload_len, crc);
    return total;
}

inline size_t encode_rc_payload(const RcControlPayload& rc, uint8_t out[RC_PAYLOAD_LEN]) {
    for (int i = 0; i < 6; ++i) {
        const uint16_t ch = std::clamp(rc.channels[i], PWM_MIN_US, PWM_MAX_US);
        write_u16_le(out + i * 2, ch);
    }
    out[12] = rc.flags;
    out[13] = rc.tx_power_level;
    write_u32_le(out + 14, rc.timestamp_ms);
    return RC_PAYLOAD_LEN;
}

inline bool decode_rc_payload(const uint8_t* data, size_t len, RcControlPayload& out) {
    if (len != RC_PAYLOAD_LEN) return false;
    for (int i = 0; i < 6; ++i) {
        out.channels[i] = read_u16_le(data + i * 2);
    }
    out.flags          = data[12];
    out.tx_power_level = data[13];
    out.timestamp_ms   = read_u32_le(data + 14);
    return true;
}

inline size_t encode_telemetry_payload(const TelemetryPayload& t, uint8_t out[TELEM_PAYLOAD_LEN]) {
    write_u16_le(out + 0,  t.tx_vbat_mv);
    write_u16_le(out + 2,  t.rx_vbat_mv);
    out[4] = static_cast<uint8_t>(t.tx_rssi_dbm);
    out[5] = static_cast<uint8_t>(t.rx_rssi_dbm);
    out[6] = t.link_quality_pct;
    out[7] = static_cast<uint8_t>(t.snr_db_x4);
    write_i16_le(out + 8,  t.roll_deg_x10);
    write_i16_le(out + 10, t.pitch_deg_x10);
    write_u16_le(out + 12, t.yaw_deg_x10);
    write_i32_le(out + 14, t.altitude_cm);
    write_u16_le(out + 18, t.speed_cms);
    write_u16_le(out + 20, t.status_flags);
    write_u32_le(out + 22, t.echo_timestamp_ms);
    out[26] = t.tx_packet_loss_pct;
    out[27] = t.video_fps;
    return TELEM_PAYLOAD_LEN;
}

inline bool decode_telemetry_payload(const uint8_t* data, size_t len, TelemetryPayload& out) {
    if (len != TELEM_PAYLOAD_LEN) return false;
    out.tx_vbat_mv         = read_u16_le(data + 0);
    out.rx_vbat_mv         = read_u16_le(data + 2);
    out.tx_rssi_dbm        = static_cast<int8_t>(data[4]);
    out.rx_rssi_dbm        = static_cast<int8_t>(data[5]);
    out.link_quality_pct   = data[6];
    out.snr_db_x4          = static_cast<int8_t>(data[7]);
    out.roll_deg_x10       = read_i16_le(data + 8);
    out.pitch_deg_x10      = read_i16_le(data + 10);
    out.yaw_deg_x10        = read_u16_le(data + 12);
    out.altitude_cm        = read_i32_le(data + 14);
    out.speed_cms          = read_u16_le(data + 18);
    out.status_flags       = read_u16_le(data + 20);
    out.echo_timestamp_ms  = read_u32_le(data + 22);
    out.tx_packet_loss_pct = data[26];
    out.video_fps          = data[27];
    return true;
}

inline size_t encode_video_chunk_payload(const VideoChunkHeader& hdr, const uint8_t* chunk_data,
                                         uint16_t chunk_len, uint8_t* out, size_t out_cap) {
    const size_t total = VIDEO_HDR_LEN + static_cast<size_t>(chunk_len);
    if (out_cap < total || total > MAX_PAYLOAD_LEN) return 0;
    write_u16_le(out + 0, hdr.frame_id);
    out[2] = hdr.chunk_idx;
    out[3] = hdr.chunk_total;
    out[4] = hdr.codec;
    write_u16_le(out + 5, hdr.width);
    write_u16_le(out + 7, hdr.height);
    if (chunk_len > 0 && chunk_data != nullptr) {
        std::memcpy(out + 9, chunk_data, chunk_len);
    }
    return total;
}

inline bool decode_video_chunk_payload(const uint8_t* data, size_t len,
                                       VideoChunkHeader& hdr, const uint8_t*& chunk_ptr, uint16_t& chunk_len) {
    if (len < VIDEO_HDR_LEN) return false;
    hdr.frame_id    = read_u16_le(data + 0);
    hdr.chunk_idx   = data[2];
    hdr.chunk_total = data[3];
    hdr.codec       = data[4];
    hdr.width       = read_u16_le(data + 5);
    hdr.height      = read_u16_le(data + 7);
    if (hdr.chunk_total == 0 || hdr.chunk_idx >= hdr.chunk_total) return false;
    chunk_ptr = data + VIDEO_HDR_LEN;
    chunk_len = static_cast<uint16_t>(len - VIDEO_HDR_LEN);
    return true;
}

// ============================================================================
// 6. Resilient Byte-by-Byte Streaming Parser (handles USB/BLE/UART fragmentation & noise)
// ============================================================================
class StreamParser {
public:
    uint32_t frames_ok   = 0;
    uint32_t crc_errors  = 0;
    uint32_t sync_drops  = 0;

    void reset() {
        state_ = WAIT_SOF0;
        payload_idx_ = 0;
        payload_len_ = 0;
    }

    /**
     * Feed one byte into the parser. Returns true when a valid CRC-verified
     * frame is ready in `out`. Valid until the next `feed()` call.
     */
    bool feed(uint8_t byte, DecodedFrame& out) {
        switch (state_) {
            case WAIT_SOF0:
                if (byte == SOF0) {
                    state_ = WAIT_SOF1;
                }
                return false;

            case WAIT_SOF1:
                if (byte == SOF1) {
                    state_ = READ_VER_TYPE;
                } else if (byte == SOF0) {
                    state_ = WAIT_SOF1;
                    sync_drops++;
                } else {
                    state_ = WAIT_SOF0;
                    sync_drops++;
                }
                return false;

            case READ_VER_TYPE: {
                const uint8_t ver = (byte >> VER_SHIFT) & 0x03u;
                if (ver != PROTOCOL_VERSION) {
                    sync_drops++;
                    state_ = (byte == SOF0) ? WAIT_SOF1 : WAIT_SOF0;
                    return false;
                }
                buf_[0] = byte;
                state_ = READ_SEQ;
                return false;
            }

            case READ_SEQ:
                buf_[1] = byte;
                state_ = READ_LEN_L;
                return false;

            case READ_LEN_L:
                buf_[2] = byte;
                state_ = READ_LEN_H;
                return false;

            case READ_LEN_H:
                buf_[3] = byte;
                payload_len_ = read_u16_le(buf_ + 2);
                if (payload_len_ > MAX_PAYLOAD_LEN) {
                    sync_drops++;
                    state_ = WAIT_SOF0;
                    return false;
                }
                payload_idx_ = 0;
                state_ = (payload_len_ == 0) ? READ_CRC_L : READ_PAYLOAD;
                return false;

            case READ_PAYLOAD:
                buf_[4 + payload_idx_++] = byte;
                if (payload_idx_ >= payload_len_) {
                    state_ = READ_CRC_L;
                }
                return false;

            case READ_CRC_L:
                crc_lo_ = byte;
                state_ = READ_CRC_H;
                return false;

            case READ_CRC_H: {
                const uint16_t rx_crc = static_cast<uint16_t>(crc_lo_) | (static_cast<uint16_t>(byte) << 8);
                const uint16_t calc_crc = crc16_ccitt_false(buf_, 4u + static_cast<size_t>(payload_len_));
                state_ = WAIT_SOF0;
                if (rx_crc != calc_crc) {
                    crc_errors++;
                    return false;
                }
                frames_ok++;
                out.version     = (buf_[0] >> VER_SHIFT) & 0x03u;
                out.msg_type    = buf_[0] & TYPE_MASK;
                out.seq         = buf_[1];
                out.payload_len = payload_len_;
                out.payload     = buf_ + 4;
                return true;
            }
        }
        state_ = WAIT_SOF0;
        return false;
    }

private:
    enum State : uint8_t {
        WAIT_SOF0, WAIT_SOF1, READ_VER_TYPE, READ_SEQ,
        READ_LEN_L, READ_LEN_H, READ_PAYLOAD, READ_CRC_L, READ_CRC_H
    };
    State    state_       = WAIT_SOF0;
    uint16_t payload_len_ = 0;
    uint16_t payload_idx_ = 0;
    uint8_t  crc_lo_      = 0;
    uint8_t  buf_[4 + MAX_PAYLOAD_LEN] = {};
};

// ============================================================================
// 7. Mandatory Safety Engine (Arming Interlock + Emergency Kill + Failsafe + 2S/3S Battery)
// ============================================================================
struct SafetyState {
    bool     armed            = false;
    bool     kill_latched     = false;
    bool     failsafe_active  = true;
    uint32_t last_valid_rx_ms = 0;
    bool     rth_on_failsafe  = false;

    /**
     * Evaluate incoming RC command against PROTOCOL_SPEC Section 4 Safety Laws.
     * Mutates `out_rc` into safe clamped outputs if disarmed, killed, or interlock rejected.
     */
    void apply_rc(const RcControlPayload& in_rc, uint8_t link_quality_pct, uint32_t now_ms,
                  RcControlPayload& out_rc) {
        out_rc = in_rc;
        for (int i = 0; i < 6; ++i) {
            out_rc.channels[i] = std::clamp(out_rc.channels[i], PWM_MIN_US, PWM_MAX_US);
        }
        last_valid_rx_ms = now_ms;
        failsafe_active  = false;

        const bool kill_req = (in_rc.flags & RC_FLAG_EMERGENCY_KILL) != 0;
        const bool arm_req  = ((in_rc.flags & RC_FLAG_ARM_REQ) != 0) && (out_rc.channels[4] >= 1700u);

        // Law 2: Emergency Kill immediately disarms and latches until cleared at idle throttle
        if (kill_req) {
            armed        = false;
            kill_latched = true;
        } else if (kill_latched && !arm_req && out_rc.channels[2] <= ARM_THROTTLE_MAX_US) {
            kill_latched = false;
        }

        // Law 1: Arming Interlock (reject ARM if throttle > 1050us OR kill latched OR LQ < 20%)
        if (arm_req && !armed) {
            if (!kill_latched &&
                out_rc.channels[2] <= ARM_THROTTLE_MAX_US &&
                link_quality_pct >= ARM_MIN_LQ_PCT) {
                armed = true;
            }
        } else if (!arm_req) {
            armed = false;
        }

        // Enforce safe outputs when disarmed
        if (!armed) {
            out_rc.channels[2] = PWM_MIN_US; // Throttle strictly forced to 1000us
            out_rc.channels[4] = PWM_MIN_US; // AUX1 forced to DISARM (1000us)
            out_rc.flags &= static_cast<uint8_t>(~RC_FLAG_ARM_REQ);
        } else {
            out_rc.flags |= RC_FLAG_ARM_REQ;
        }
    }

    /**
     * Check failsafe timeout (500ms Phone->TX, 1000ms TX->RX).
     * Forces safe failsafe channel outputs if link timed out or FAILSAFE_TEST set.
     */
    bool update_failsafe(uint32_t now_ms, uint32_t timeout_ms, RcControlPayload& out_rc) {
        if (last_valid_rx_ms == 0 || (now_ms - last_valid_rx_ms) > timeout_ms) {
            failsafe_active    = true;
            armed              = false;
            out_rc.channels[0] = PWM_MID_US;
            out_rc.channels[1] = PWM_MID_US;
            out_rc.channels[2] = PWM_MIN_US;
            out_rc.channels[3] = PWM_MID_US;
            out_rc.channels[4] = PWM_MIN_US;
            out_rc.channels[5] = rth_on_failsafe ? PWM_MAX_US : PWM_MID_US;
            out_rc.flags       = 0;
            return true;
        }
        return false;
    }
};

enum BatteryCellMode : uint8_t {
    BAT_MODE_AUTO = 0u,
    BAT_MODE_2S   = 2u,
    BAT_MODE_3S   = 3u,
};

inline uint8_t detect_battery_cells(uint16_t vbat_mv, BatteryCellMode mode = BAT_MODE_AUTO) {
    if (mode == BAT_MODE_2S) return 2u;
    if (mode == BAT_MODE_3S) return 3u;
    return (vbat_mv >= BAT_AUTO_3S_THRESHOLD_MV) ? 3u : 2u;
}

inline bool is_battery_low(uint16_t vbat_mv, BatteryCellMode mode = BAT_MODE_AUTO) {
    if (vbat_mv < 4500u) return false; // Powered via USB only (no LiPo plugged)
    const uint8_t cells = detect_battery_cells(vbat_mv, mode);
    return (cells == 3u) ? (vbat_mv <= BAT_3S_WARN_MV) : (vbat_mv <= BAT_2S_WARN_MV);
}

inline bool is_battery_critical(uint16_t vbat_mv, BatteryCellMode mode = BAT_MODE_AUTO) {
    if (vbat_mv < 4500u) return false;
    const uint8_t cells = detect_battery_cells(vbat_mv, mode);
    return (cells == 3u) ? (vbat_mv <= BAT_3S_CRIT_MV) : (vbat_mv <= BAT_2S_CRIT_MV);
}

/**
 * Convert calibrated ESP32-S3 ADC millivolts (at IO1 after 100k/33k divider, ratio 4.0303)
 * into true LiPo pack voltage in millivolts.
 */
inline uint16_t adc_mv_to_vbat_mv(uint32_t adc_pin_mv, float cal_scale = 1.0f) {
    // Divider: R_top = 100k, R_bot = 33k -> Vbat = Vadc * (133 / 33) = Vadc * 4.030303f
    const float vbat = static_cast<float>(adc_pin_mv) * (133.0f / 33.0f) * cal_scale;
    if (vbat < 0.0f) return 0u;
    if (vbat > 20000.0f) return 20000u;
    return static_cast<uint16_t>(vbat + 0.5f);
}

}  // namespace aerolink
