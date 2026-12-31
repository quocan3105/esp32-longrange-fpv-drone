import { execFileSync } from 'node:child_process'
import { existsSync, unlinkSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join, resolve } from 'node:path'
import { describe, expect, it } from 'vitest'
import {
  AeroLinkParser,
  MSG_TYPE,
  RC_FLAGS,
  TELEM_STATUS,
  VIDEO_CODEC,
  VideoFrameReassembler,
  bytesToHex,
  decodeRcControlPayload,
  decodeTelemetryPayload,
  decodeVideoChunkPayload,
  encodeFrame,
  encodeRcControlPayload,
  hexToBytes,
} from '../protocol/aeroLink'

const fwCommonDir = resolve(process.cwd(), '../firmware/common')
const aeroLinkHeader = join(fwCommonDir, 'aero_link.h')

describe('Cross-Language Binary Interop: TypeScript WebApp <-> C++17 ESP32-S3 Firmware', () => {
  it('exchanges live binary RC_CONTROL, TELEMETRY, and multi-chunk 26B RF2 VIDEO_CHUNK frames byte-for-byte with firmware/common/aero_link.h', () => {
    expect(existsSync(aeroLinkHeader)).toBe(true)

    // 1. Encode a live RC_CONTROL frame in TypeScript Web App
    const tsRcPayload = encodeRcControlPayload({
      channels: [1612, 1388, 1745, 1490, 2000, 1500],
      flags: RC_FLAGS.ARM_REQ | RC_FLAGS.VIDEO_EN | RC_FLAGS.BUZZER,
      txPowerLevel: 3,
      timestampMs: 424242,
    })
    const tsRcWireHex = bytesToHex(encodeFrame(MSG_TYPE.RC_CONTROL, 77, tsRcPayload))

    // 2. Compile a real C++17 interop harness directly including HW-AGENT's firmware/common/aero_link.h
    const srcPath = join(tmpdir(), `aerolink_interop_${process.pid}.cpp`)
    const binPath = join(tmpdir(), `aerolink_interop_${process.pid}`)

    const cppSource = `
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>
#include "aero_link.h"

using namespace aerolink;

static std::vector<uint8_t> from_hex(const char* s) {
    std::vector<uint8_t> out;
    const size_t n = std::strlen(s);
    for (size_t i = 0; i + 1 < n; i += 2) {
        char buf[3] = {s[i], s[i + 1], 0};
        out.push_back(static_cast<uint8_t>(std::strtoul(buf, nullptr, 16)));
    }
    return out;
}

static void print_hex(const uint8_t* data, size_t len) {
    for (size_t i = 0; i < len; ++i) std::printf("%02X", data[i]);
    std::printf("\\n");
}

int main(int argc, char** argv) {
    if (argc < 2) return 2;
    auto bytes = from_hex(argv[1]);

    // Decode TS-encoded RC_CONTROL via firmware StreamParser (1 byte at a time)
    StreamParser parser;
    DecodedFrame df{};
    bool got_rc = false;
    RcControlPayload rc{};
    for (uint8_t b : bytes) {
        if (parser.feed(b, df) && df.msg_type == MSG_RC_CONTROL) {
            if (!decode_rc_payload(df.payload, df.payload_len, rc)) return 3;
            got_rc = true;
        }
    }
    if (!got_rc) return 4;
    if (df.seq != 77) return 5;
    if (rc.channels[0] != 1612 || rc.channels[1] != 1388 || rc.channels[2] != 1745 ||
        rc.channels[3] != 1490 || rc.channels[4] != 2000 || rc.channels[5] != 1500) return 6;
    if (rc.flags != (RC_FLAG_ARM_REQ | RC_FLAG_VIDEO_EN | RC_FLAG_BUZZER)) return 7;
    if (rc.tx_power_level != 3 || rc.timestamp_ms != 424242u) return 8;

    // Emit C++-encoded RC_CONTROL echo, TELEMETRY, and 3x 26-byte VIDEO_CHUNK frames back to TS
    uint8_t rc_buf[RC_PAYLOAD_LEN];
    uint8_t frame[256];
    encode_rc_payload(rc, rc_buf);
    size_t flen = encode_frame(MSG_RC_CONTROL, 77, rc_buf, RC_PAYLOAD_LEN, frame, sizeof(frame));
    print_hex(frame, flen);

    TelemetryPayload t{};
    t.tx_vbat_mv = 11850;
    t.rx_vbat_mv = 11420;
    t.tx_rssi_dbm = -58;
    t.rx_rssi_dbm = -67;
    t.link_quality_pct = 98;
    t.snr_db_x4 = 38;
    t.roll_deg_x10 = -145;
    t.pitch_deg_x10 = 82;
    t.yaw_deg_x10 = 2745;
    t.altitude_cm = 12345;
    t.speed_cms = 890;
    t.status_flags = STATUS_ARMED | STATUS_RF1_OK | STATUS_RF2_OK | STATUS_CAM_OK;
    t.echo_timestamp_ms = rc.timestamp_ms;
    t.tx_packet_loss_pct = 2;
    t.video_fps = 18;

    uint8_t tbuf[TELEM_PAYLOAD_LEN];
    encode_telemetry_payload(t, tbuf);
    flen = encode_frame(MSG_TELEMETRY, 91, tbuf, TELEM_PAYLOAD_LEN, frame, sizeof(frame));
    print_hex(frame, flen);

    // Emit 3 chunks of a 60-byte simulated JPEG payload (26 + 26 + 8 bytes, matching TX poll_rf2_video)
    uint8_t jpeg[60];
    jpeg[0] = 0xFF; jpeg[1] = 0xD8;
    for (int i = 2; i < 58; ++i) jpeg[i] = static_cast<uint8_t>(i);
    jpeg[58] = 0xFF; jpeg[59] = 0xD9;

    const size_t sizes[3] = {26, 26, 8};
    const size_t offs[3]  = {0, 26, 52};
    for (uint8_t idx = 0; idx < 3; ++idx) {
        VideoChunkHeader hdr{512, idx, 3, CODEC_JPEG, 320, 240};
        uint8_t vpayload[VIDEO_HDR_LEN + 26];
        size_t plen = encode_video_chunk_payload(hdr, jpeg + offs[idx], sizes[idx], vpayload, sizeof(vpayload));
        flen = encode_frame(MSG_VIDEO_CHUNK, static_cast<uint8_t>(100 + idx), vpayload, static_cast<uint16_t>(plen), frame, sizeof(frame));
        print_hex(frame, flen);
    }
    return 0;
}
`
    writeFileSync(srcPath, cppSource, 'utf-8')
    try {
      execFileSync('g++', [
        '-std=c++17',
        '-O2',
        '-Wall',
        '-Wextra',
        '-Werror',
        '-I',
        fwCommonDir,
        srcPath,
        '-o',
        binPath,
      ])

      const stdout = execFileSync(binPath, [tsRcWireHex], { encoding: 'utf-8' }).trim()
      const lines = stdout.split('\n').map((l) => l.trim())
      expect(lines).toHaveLength(5)

      // 3. C++-re-encoded RC_CONTROL must match TS wire hex byte-for-byte!
      expect(lines[0]).toBe(tsRcWireHex)

      // 4. Decode C++-encoded frames inside TypeScript AeroLinkParser & VideoFrameReassembler
      const tsParser = new AeroLinkParser()
      const reassembler = new VideoFrameReassembler(1200)

      const decodedRcFrames = tsParser.push(hexToBytes(lines[0]))
      expect(decodedRcFrames).toHaveLength(1)
      expect(decodeRcControlPayload(decodedRcFrames[0].payload).channels).toEqual([
        1612, 1388, 1745, 1490, 2000, 1500,
      ])

      const decodedTelemFrames = tsParser.push(hexToBytes(lines[1]))
      expect(decodedTelemFrames).toHaveLength(1)
      const telem = decodeTelemetryPayload(decodedTelemFrames[0].payload)
      expect(telem.txVbatMv).toBe(11850)
      expect(telem.rxVbatMv).toBe(11420)
      expect(telem.rollDegX10).toBe(-145)
      expect(telem.pitchDegX10).toBe(82)
      expect(telem.altitudeCm).toBe(12345)
      expect(telem.echoTimestampMs).toBe(424242)
      expect(telem.statusFlags).toBe(
        TELEM_STATUS.ARMED | TELEM_STATUS.RF1_OK | TELEM_STATUS.RF2_OK | TELEM_STATUS.CAM_OK,
      )

      // Reassemble 3x 26B RF2 chunks emitted by C++ firmware
      let assembled = null
      for (let i = 2; i < 5; i++) {
        const vframes = tsParser.push(hexToBytes(lines[i]))
        expect(vframes).toHaveLength(1)
        const vc = decodeVideoChunkPayload(vframes[0].payload)
        expect(vc.codec).toBe(VIDEO_CODEC.JPEG)
        expect(vc.width).toBe(320)
        expect(vc.height).toBe(240)
        assembled = reassembler.pushChunk(vc)
      }
      expect(assembled).not.toBeNull()
      expect(assembled!.frameId).toBe(512)
      expect(assembled!.bytes.length).toBe(60)
      expect(assembled!.bytes[0]).toBe(0xff)
      expect(assembled!.bytes[1]).toBe(0xd8)
      expect(assembled!.bytes[58]).toBe(0xff)
      expect(assembled!.bytes[59]).toBe(0xd9)
      expect(tsParser.stats.crcErrors).toBe(0)
    } finally {
      if (existsSync(srcPath)) unlinkSync(srcPath)
      if (existsSync(binPath)) unlinkSync(binPath)
    }
  })
})
