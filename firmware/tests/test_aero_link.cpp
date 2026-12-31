/**
 * AERO-LINK v1 — Automated C++17 Firmware Protocol & Safety Test Suite
 *
 * Verifies:
 *   1. CRC-16/CCITT-FALSE canonical check ("123456789" == 0x29B1)
 *   2. 100% byte-for-byte encoding & streaming 1-byte decoding against ALL 6 golden
 *      vectors in protocol/test_vectors.json
 *   3. Noise / garbage / flipped-bit CRC rejection & clean stream re-sync
 *   4. Arming Interlock (rejects ARM when ch3 > 1050us, LQ < 20%, or Emergency Kill latched)
 *   5. Emergency Kill immediate disarm + throttle 1000us latch & safe recovery
 *   6. Phone->TX (500ms) & TX->RX (1000ms) Failsafe timeouts + RTH mode
 *   7. 2S/3S LiPo Auto-Detection (8700mV) & 100k/33k VBAT ADC scaling
 */

#include "../common/aero_link.h"

#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <iostream>
#include <sstream>
#include <string>
#include <vector>

using namespace aerolink;

static int g_pass = 0;
static int g_fail = 0;

#define CHECK(cond, msg)                                                           \
    do {                                                                           \
        if (cond) {                                                                \
            ++g_pass;                                                              \
        } else {                                                                   \
            ++g_fail;                                                              \
            std::fprintf(stderr, "  [FAIL] %s (line %d)\n", (msg), __LINE__);      \
        }                                                                          \
    } while (0)

static std::string to_hex(const uint8_t* buf, size_t len) {
    static const char* kHex = "0123456789ABCDEF";
    std::string s;
    s.reserve(len * 2);
    for (size_t i = 0; i < len; ++i) {
        s.push_back(kHex[(buf[i] >> 4) & 0x0F]);
        s.push_back(kHex[buf[i] & 0x0F]);
    }
    return s;
}

static std::vector<uint8_t> from_hex(const std::string& hex) {
    std::vector<uint8_t> out;
    out.reserve(hex.size() / 2);
    for (size_t i = 0; i + 1 < hex.size(); i += 2) {
        auto val = [](char c) -> uint8_t {
            if (c >= '0' && c <= '9') return static_cast<uint8_t>(c - '0');
            if (c >= 'A' && c <= 'F') return static_cast<uint8_t>(c - 'A' + 10);
            if (c >= 'a' && c <= 'f') return static_cast<uint8_t>(c - 'a' + 10);
            return 0;
        };
        out.push_back(static_cast<uint8_t>((val(hex[i]) << 4) | val(hex[i + 1])));
    }
    return out;
}

static std::string extract_json_hex_after(const std::string& json, const std::string& vec_name) {
    const size_t pos = json.find("\"" + vec_name + "\"");
    if (pos == std::string::npos) return "";
    const size_t fh = json.find("\"frame_hex\"", pos);
    if (fh == std::string::npos) return "";
    const size_t q1 = json.find('"', fh + 11);
    const size_t q2 = json.find('"', q1 + 1);
    return json.substr(q1 + 1, q2 - q1 - 1);
}

static void test_crc16_canonical() {
    std::printf("[TEST 1] CRC-16/CCITT-FALSE canonical check...\n");
    const uint8_t probe[] = {'1', '2', '3', '4', '5', '6', '7', '8', '9'};
    const uint16_t crc = crc16_ccitt_false(probe, sizeof(probe));
    CHECK(crc == 0x29B1u, "CRC16('123456789') == 0x29B1");
    std::printf("  CRC16('123456789') = 0x%04X (expected 0x29B1)\n", crc);
}

static void test_golden_vectors(const std::string& json_path) {
    std::printf("[TEST 2] Golden Vectors from %s (encode + 1-byte streaming decode)...\n", json_path.c_str());
    std::ifstream ifs(json_path);
    CHECK(ifs.good(), "Opened protocol/test_vectors.json");
    std::ostringstream ss;
    ss << ifs.rdbuf();
    const std::string j = ss.str();

    uint8_t payload[64];
    uint8_t frame[128];

    // Vector 1: rc_control_disarmed_idle
    {
        const std::string exp = extract_json_hex_after(j, "rc_control_disarmed_idle");
        RcControlPayload rc{{1500, 1500, 1000, 1500, 1000, 1500}, 8, 2, 123456};
        size_t plen = encode_rc_payload(rc, payload);
        size_t flen = encode_frame(MSG_RC_CONTROL, 1, payload, static_cast<uint16_t>(plen), frame, sizeof(frame));
        std::string got = to_hex(frame, flen);
        CHECK(got == exp, "Vector 1 rc_control_disarmed_idle exact hex match");
        StreamParser p;
        DecodedFrame df{};
        bool ok = false;
        for (size_t i = 0; i < flen; ++i) ok = p.feed(frame[i], df);
        RcControlPayload dec{};
        CHECK(ok && df.msg_type == MSG_RC_CONTROL && df.seq == 1 && decode_rc_payload(df.payload, df.payload_len, dec),
              "Vector 1 1-byte stream decode");
        CHECK(dec.channels[2] == 1000 && dec.flags == 8 && dec.tx_power_level == 2 && dec.timestamp_ms == 123456,
              "Vector 1 field roundtrip");
        std::printf("  [OK] rc_control_disarmed_idle -> %s\n", got.c_str());
    }

    // Vector 2: rc_control_armed_flight
    {
        const std::string exp = extract_json_hex_after(j, "rc_control_armed_flight");
        RcControlPayload rc{{1720, 1420, 1650, 1510, 2000, 1500}, 9, 3, 987654};
        size_t plen = encode_rc_payload(rc, payload);
        size_t flen = encode_frame(MSG_RC_CONTROL, 42, payload, static_cast<uint16_t>(plen), frame, sizeof(frame));
        std::string got = to_hex(frame, flen);
        CHECK(got == exp, "Vector 2 rc_control_armed_flight exact hex match");
        StreamParser p;
        DecodedFrame df{};
        bool ok = false;
        for (size_t i = 0; i < flen; ++i) ok = p.feed(frame[i], df);
        RcControlPayload dec{};
        CHECK(ok && decode_rc_payload(df.payload, df.payload_len, dec) && dec.channels[0] == 1720 && dec.channels[4] == 2000,
              "Vector 2 field roundtrip");
        std::printf("  [OK] rc_control_armed_flight  -> %s\n", got.c_str());
    }

    // Vector 3: telemetry_nominal
    {
        const std::string exp = extract_json_hex_after(j, "telemetry_nominal");
        TelemetryPayload t{};
        t.tx_vbat_mv = 11400;
        t.rx_vbat_mv = 11100;
        t.tx_rssi_dbm = -62;
        t.rx_rssi_dbm = -71;
        t.link_quality_pct = 96;
        t.snr_db_x4 = 34;
        t.roll_deg_x10 = 125;
        t.pitch_deg_x10 = -42;
        t.yaw_deg_x10 = 1805;
        t.altitude_cm = 4520;
        t.speed_cms = 620;
        t.status_flags = 113;
        t.echo_timestamp_ms = 123456;
        t.tx_packet_loss_pct = 1;
        t.video_fps = 20;
        size_t plen = encode_telemetry_payload(t, payload);
        size_t flen = encode_frame(MSG_TELEMETRY, 7, payload, static_cast<uint16_t>(plen), frame, sizeof(frame));
        std::string got = to_hex(frame, flen);
        CHECK(got == exp, "Vector 3 telemetry_nominal exact hex match");
        StreamParser p;
        DecodedFrame df{};
        bool ok = false;
        for (size_t i = 0; i < flen; ++i) ok = p.feed(frame[i], df);
        TelemetryPayload dec{};
        CHECK(ok && decode_telemetry_payload(df.payload, df.payload_len, dec) &&
                  dec.tx_vbat_mv == 11400 && dec.tx_rssi_dbm == -62 && dec.pitch_deg_x10 == -42 &&
                  dec.altitude_cm == 4520 && dec.video_fps == 20,
              "Vector 3 field roundtrip");
        std::printf("  [OK] telemetry_nominal        -> %s\n", got.c_str());
    }

    // Vector 4: video_chunk_jpeg_start
    {
        const std::string exp = extract_json_hex_after(j, "video_chunk_jpeg_start");
        VideoChunkHeader hdr{10, 0, 3, CODEC_JPEG, 320, 240};
        const std::vector<uint8_t> jpeg = from_hex("FFD8FFE00010");
        size_t plen = encode_video_chunk_payload(hdr, jpeg.data(), static_cast<uint16_t>(jpeg.size()), payload, sizeof(payload));
        size_t flen = encode_frame(MSG_VIDEO_CHUNK, 99, payload, static_cast<uint16_t>(plen), frame, sizeof(frame));
        std::string got = to_hex(frame, flen);
        CHECK(got == exp, "Vector 4 video_chunk_jpeg_start exact hex match");
        StreamParser p;
        DecodedFrame df{};
        bool ok = false;
        for (size_t i = 0; i < flen; ++i) ok = p.feed(frame[i], df);
        VideoChunkHeader dhdr{};
        const uint8_t* ptr = nullptr;
        uint16_t dlen = 0;
        CHECK(ok && decode_video_chunk_payload(df.payload, df.payload_len, dhdr, ptr, dlen) &&
                  dhdr.frame_id == 10 && dhdr.width == 320 && dhdr.height == 240 && dlen == 6 && ptr[0] == 0xFF,
              "Vector 4 field roundtrip");
        std::printf("  [OK] video_chunk_jpeg_start   -> %s\n", got.c_str());
    }

    // Vector 5: heartbeat_ping
    {
        const std::string exp = extract_json_hex_after(j, "heartbeat_ping");
        size_t flen = encode_frame(MSG_HEARTBEAT_PING, 0, nullptr, 0, frame, sizeof(frame));
        std::string got = to_hex(frame, flen);
        CHECK(got == exp, "Vector 5 heartbeat_ping exact hex match");
        StreamParser p;
        DecodedFrame df{};
        bool ok = false;
        for (size_t i = 0; i < flen; ++i) ok = p.feed(frame[i], df);
        CHECK(ok && df.msg_type == MSG_HEARTBEAT_PING && df.payload_len == 0, "Vector 5 roundtrip");
        std::printf("  [OK] heartbeat_ping           -> %s\n", got.c_str());
    }

    // Vector 6: log_text_ready
    {
        const std::string exp = extract_json_hex_after(j, "log_text_ready");
        const char* txt = "TX_READY";
        size_t flen = encode_frame(MSG_LOG_TEXT, 3, reinterpret_cast<const uint8_t*>(txt), 8, frame, sizeof(frame));
        std::string got = to_hex(frame, flen);
        CHECK(got == exp, "Vector 6 log_text_ready exact hex match");
        StreamParser p;
        DecodedFrame df{};
        bool ok = false;
        for (size_t i = 0; i < flen; ++i) ok = p.feed(frame[i], df);
        CHECK(ok && df.msg_type == MSG_LOG_TEXT && df.payload_len == 8 && std::memcmp(df.payload, "TX_READY", 8) == 0,
              "Vector 6 roundtrip");
        std::printf("  [OK] log_text_ready           -> %s\n", got.c_str());
    }
}

static void test_noise_and_crc_resync() {
    std::printf("[TEST 3] Stream parser noise immunity & CRC rejection...\n");
    uint8_t good_frame[32];
    const size_t glen = encode_frame(MSG_HEARTBEAT_PING, 77, nullptr, 0, good_frame, sizeof(good_frame));

    std::vector<uint8_t> stream = {0x00, 0xAA, 0xAA, 0x12, 0xFF, 0xAA, 0x55, 0xFF}; // garbage + false SOF + bad ver
    // Append corrupted copy of good_frame (flip 1 bit)
    std::vector<uint8_t> bad(good_frame, good_frame + glen);
    bad[glen - 1] ^= 0x01u;
    stream.insert(stream.end(), bad.begin(), bad.end());
    // Append valid good_frame immediately after
    stream.insert(stream.end(), good_frame, good_frame + glen);

    StreamParser p;
    DecodedFrame df{};
    int valid_count = 0;
    for (uint8_t b : stream) {
        if (p.feed(b, df)) {
            valid_count++;
        }
    }
    CHECK(valid_count == 1 && df.seq == 77, "Recovered valid frame after noise & corrupted frame");
    CHECK(p.crc_errors == 1, "Counted exactly 1 CRC error");
    CHECK(p.frames_ok == 1, "Counted exactly 1 valid frame");
}

static void test_safety_and_battery() {
    std::printf("[TEST 4] Arming Interlock, Emergency Kill, Failsafe & 2S/3S Battery...\n");
    SafetyState st;
    RcControlPayload out{};

    // 1. Reject ARM if throttle > 1050us
    RcControlPayload high_thr{{1500, 1500, 1120, 1500, 2000, 1500}, RC_FLAG_ARM_REQ, 2, 100};
    st.apply_rc(high_thr, 95, 100, out);
    CHECK(!st.armed && out.channels[2] == 1000 && out.channels[4] == 1000,
          "Interlock rejected ARM when throttle 1120us > 1050us");

    // 2. Reject ARM if Link Quality < 20%
    RcControlPayload low_lq{{1500, 1500, 1000, 1500, 2000, 1500}, RC_FLAG_ARM_REQ, 2, 120};
    st.apply_rc(low_lq, 15, 120, out);
    CHECK(!st.armed && out.channels[4] == 1000, "Interlock rejected ARM when LQ 15% < 20%");

    // 3. Allow ARM when throttle <= 1050us & LQ >= 20%
    st.apply_rc(low_lq, 90, 140, out);
    CHECK(st.armed && out.channels[4] == 2000 && (out.flags & RC_FLAG_ARM_REQ),
          "Allowed ARM when throttle 1000us & LQ 90%");

    // 4. Emergency Kill immediately disarms & latches
    RcControlPayload kill{{1500, 1500, 1600, 1500, 2000, 1500}, RC_FLAG_ARM_REQ | RC_FLAG_EMERGENCY_KILL, 2, 160};
    st.apply_rc(kill, 95, 160, out);
    CHECK(!st.armed && st.kill_latched && out.channels[2] == 1000 && out.channels[4] == 1000,
          "Emergency Kill disarmed & latched");

    // 5. Cannot re-arm while kill latched without disarming at idle first
    st.apply_rc(low_lq, 95, 180, out);
    CHECK(!st.armed && st.kill_latched, "Blocked re-arm while kill latched");

    // 6. Clear kill latch by sending DISARM + idle throttle, then re-arm cleanly
    RcControlPayload disarm_idle{{1500, 1500, 1000, 1500, 1000, 1500}, 0, 2, 200};
    st.apply_rc(disarm_idle, 95, 200, out);
    CHECK(!st.kill_latched && !st.armed, "Cleared kill latch on idle disarm");
    st.apply_rc(low_lq, 95, 220, out);
    CHECK(st.armed, "Re-armed cleanly after kill clear");

    // 7. Failsafe timeouts (500ms Phone->TX, 1000ms TX->RX)
    CHECK(!st.update_failsafe(700, PHONE_TX_FAILSAFE_MS, out), "No failsafe at 480ms (<500ms)");
    CHECK(st.update_failsafe(721, PHONE_TX_FAILSAFE_MS, out) && !st.armed && out.channels[2] == 1000,
          "Triggered Phone->TX failsafe at 501ms (>500ms)");

    st.rth_on_failsafe = true;
    st.apply_rc(low_lq, 95, 1000, out);
    CHECK(!st.update_failsafe(1999, TX_RX_FAILSAFE_MS, out), "No RX failsafe at 999ms");
    CHECK(st.update_failsafe(2001, TX_RX_FAILSAFE_MS, out) && out.channels[5] == 2000 && out.channels[2] == 1000,
          "Triggered TX->RX failsafe + RTH (CH6=2000us) at 1001ms");

    // 8. 2S / 3S LiPo battery auto-detect & 100k/33k ADC conversion
    CHECK(detect_battery_cells(7400) == 2 && detect_battery_cells(11100) == 3, "2S/3S auto-detect @ 8700mV");
    CHECK(is_battery_low(7200) && !is_battery_low(7600), "2S warn @ 7200mV");
    CHECK(is_battery_critical(6800) && !is_battery_critical(7000), "2S crit @ 6800mV");
    CHECK(is_battery_low(10800) && !is_battery_low(11400), "3S warn @ 10800mV");
    CHECK(is_battery_critical(10200) && !is_battery_critical(10500), "3S crit @ 10200mV");
    const uint16_t v_3s_full = adc_mv_to_vbat_mv(3126); // 12.6V * 33/133 = 3126.3mV
    CHECK(v_3s_full >= 12590 && v_3s_full <= 12610, "100k/33k ADC divider scaling accurate for 3S 12.6V");
}

int main(int argc, char** argv) {
    const std::string vec_path = (argc > 1) ? argv[1] : "protocol/test_vectors.json";
    test_crc16_canonical();
    test_golden_vectors(vec_path);
    test_noise_and_crc_resync();
    test_safety_and_battery();

    std::printf("\n=== AERO-LINK v1 C++17 FIRMWARE PROTOCOL TEST SUMMARY ===\n");
    std::printf("  PASSED: %d | FAILED: %d | STATUS: %s\n", g_pass, g_fail, (g_fail == 0 ? "PASS" : "FAIL"));
    return (g_fail == 0) ? 0 : 1;
}
