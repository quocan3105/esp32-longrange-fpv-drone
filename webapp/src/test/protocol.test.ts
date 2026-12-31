import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { describe, expect, it } from 'vitest'
import {
  AeroLinkParser,
  MSG_TYPE,
  VideoFrameReassembler,
  bytesToHex,
  decodeRcControlPayload,
  decodeTelemetryPayload,
  decodeTextPayload,
  decodeVideoChunkPayload,
  encodeFrame,
  encodeRcControlPayload,
  encodeTelemetryPayload,
  encodeTextPayload,
  encodeVideoChunkPayload,
  hexToBytes,
} from '../protocol/aeroLink'
import { crc16CcittFalse } from '../protocol/crc16'

interface GoldenVector {
  name: string
  msg_type: number
  seq: number
  fields: Record<string, unknown>
  payload_len: number
  frame_hex: string
}

interface GoldenVectorFile {
  protocol: string
  version: number
  crc: { check_123456789: string }
  vectors: GoldenVector[]
}

const goldenPath = resolve(process.cwd(), '../protocol/test_vectors.json')
const golden = JSON.parse(readFileSync(goldenPath, 'utf-8')) as GoldenVectorFile

describe('AERO-LINK v1 Protocol & CRC-16 Compliance', () => {
  it('matches standard CRC-16/CCITT-FALSE check value 0x29B1', () => {
    const input = new TextEncoder().encode('123456789')
    const crc = crc16CcittFalse(input)
    expect(`0x${crc.toString(16).toUpperCase().padStart(4, '0')}`).toBe(golden.crc.check_123456789)
    expect(crc).toBe(0x29b1)
  })

  it('encodes and decodes EVERY golden test vector in protocol/test_vectors.json byte-for-byte', () => {
    expect(golden.vectors.length).toBeGreaterThanOrEqual(6)

    for (const vec of golden.vectors) {
      let encodedPayload: Uint8Array
      if (vec.msg_type === MSG_TYPE.RC_CONTROL) {
        const f = vec.fields as {
          channels: [number, number, number, number, number, number]
          flags: number
          tx_power_level: number
          timestamp_ms: number
        }
        encodedPayload = encodeRcControlPayload({
          channels: f.channels,
          flags: f.flags,
          txPowerLevel: f.tx_power_level,
          timestampMs: f.timestamp_ms,
        })
      } else if (vec.msg_type === MSG_TYPE.TELEMETRY) {
        const f = vec.fields as Record<string, number>
        encodedPayload = encodeTelemetryPayload({
          txVbatMv: f.tx_vbat_mv,
          rxVbatMv: f.rx_vbat_mv,
          txRssiDbm: f.tx_rssi_dbm,
          rxRssiDbm: f.rx_rssi_dbm,
          linkQualityPct: f.link_quality_pct,
          snrDbX4: f.snr_db_x4,
          rollDegX10: f.roll_deg_x10,
          pitchDegX10: f.pitch_deg_x10,
          yawDegX10: f.yaw_deg_x10,
          altitudeCm: f.altitude_cm,
          speedCms: f.speed_cms,
          statusFlags: f.status_flags,
          echoTimestampMs: f.echo_timestamp_ms,
          txPacketLossPct: f.tx_packet_loss_pct,
          videoFps: f.video_fps,
        })
      } else if (vec.msg_type === MSG_TYPE.VIDEO_CHUNK) {
        const f = vec.fields as {
          frame_id: number
          chunk_idx: number
          chunk_total: number
          codec: number
          width: number
          height: number
          data_hex: string
        }
        encodedPayload = encodeVideoChunkPayload({
          frameId: f.frame_id,
          chunkIdx: f.chunk_idx,
          chunkTotal: f.chunk_total,
          codec: f.codec,
          width: f.width,
          height: f.height,
          data: hexToBytes(f.data_hex),
        })
      } else if (vec.msg_type === MSG_TYPE.HEARTBEAT_PING) {
        encodedPayload = new Uint8Array(0)
      } else if (vec.msg_type === MSG_TYPE.LOG_TEXT) {
        encodedPayload = encodeTextPayload(String(vec.fields.text))
      } else {
        throw new Error(`Unhandled golden vector type: ${vec.msg_type}`)
      }

      expect(encodedPayload.length, `${vec.name} payload len`).toBe(vec.payload_len)

      const encodedFrame = encodeFrame(vec.msg_type, vec.seq, encodedPayload)
      expect(bytesToHex(encodedFrame), `${vec.name} wire hex`).toBe(vec.frame_hex)

      // Decode wire frame through streaming parser
      const parser = new AeroLinkParser()
      const decoded = parser.push(hexToBytes(vec.frame_hex))
      expect(decoded).toHaveLength(1)
      expect(decoded[0].version).toBe(1)
      expect(decoded[0].msgType).toBe(vec.msg_type)
      expect(decoded[0].seq).toBe(vec.seq)

      if (vec.msg_type === MSG_TYPE.RC_CONTROL) {
        const rc = decodeRcControlPayload(decoded[0].payload)
        expect(rc.channels).toEqual(vec.fields.channels)
        expect(rc.flags).toBe(vec.fields.flags)
        expect(rc.txPowerLevel).toBe(vec.fields.tx_power_level)
        expect(rc.timestampMs).toBe(vec.fields.timestamp_ms)
      } else if (vec.msg_type === MSG_TYPE.TELEMETRY) {
        const t = decodeTelemetryPayload(decoded[0].payload)
        expect(t.txVbatMv).toBe(vec.fields.tx_vbat_mv)
        expect(t.rxVbatMv).toBe(vec.fields.rx_vbat_mv)
        expect(t.txRssiDbm).toBe(vec.fields.tx_rssi_dbm)
        expect(t.rxRssiDbm).toBe(vec.fields.rx_rssi_dbm)
        expect(t.rollDegX10).toBe(vec.fields.roll_deg_x10)
        expect(t.pitchDegX10).toBe(vec.fields.pitch_deg_x10)
        expect(t.altitudeCm).toBe(vec.fields.altitude_cm)
        expect(t.videoFps).toBe(vec.fields.video_fps)
      } else if (vec.msg_type === MSG_TYPE.VIDEO_CHUNK) {
        const vc = decodeVideoChunkPayload(decoded[0].payload)
        expect(vc.frameId).toBe(vec.fields.frame_id)
        expect(vc.width).toBe(vec.fields.width)
        expect(vc.height).toBe(vec.fields.height)
        expect(bytesToHex(vc.data)).toBe(vec.fields.data_hex)
      } else if (vec.msg_type === MSG_TYPE.LOG_TEXT) {
        expect(decodeTextPayload(decoded[0].payload)).toBe(vec.fields.text)
      }
    }
  })

  it('recovers from 1-byte fragmentation, leading noise, embedded false SOF, and corrupted CRC', () => {
    const parser = new AeroLinkParser()
    const valid1 = hexToBytes(golden.vectors[0].frame_hex)
    const valid2 = hexToBytes(golden.vectors[2].frame_hex)

    // Corrupted frame (bit flip in payload)
    const corrupted = valid1.slice()
    corrupted[8] ^= 0xff

    // Build noisy byte stream: random garbage + false SOF + corrupted frame + trailing noise + valid1 + valid2
    const garbage = Uint8Array.from([0x00, 0x13, 0xaa, 0x00, 0xaa, 0x55, 0xff, 0xff, 0xff, 0xff])
    const combined = new Uint8Array(garbage.length + corrupted.length + valid1.length + valid2.length)
    let off = 0
    combined.set(garbage, off)
    off += garbage.length
    combined.set(corrupted, off)
    off += corrupted.length
    combined.set(valid1, off)
    off += valid1.length
    combined.set(valid2, off)

    // Feed 1 byte at a time (worst-case USB/BLE fragmentation)
    const out = []
    for (let i = 0; i < combined.length; i++) {
      out.push(...parser.push(combined.subarray(i, i + 1)))
    }

    expect(out).toHaveLength(2)
    expect(out[0].msgType).toBe(MSG_TYPE.RC_CONTROL)
    expect(out[1].msgType).toBe(MSG_TYPE.TELEMETRY)
    expect(parser.stats.crcErrors).toBeGreaterThanOrEqual(1)
    expect(parser.stats.framesDecoded).toBe(2)
  })

  it('reassembles out-of-order VIDEO_CHUNK frames and evicts stale incomplete frames', () => {
    const reassembler = new VideoFrameReassembler(200)

    // Stale frame #1 (never completes)
    expect(
      reassembler.pushChunk(
        { frameId: 1, chunkIdx: 0, chunkTotal: 2, codec: 1, width: 320, height: 240, data: Uint8Array.from([1, 2]) },
        1000,
      ),
    ).toBeNull()

    // Frame #2 arrives out-of-order (chunk 2 -> chunk 0 -> duplicate chunk 0 -> chunk 1)
    expect(
      reassembler.pushChunk(
        { frameId: 2, chunkIdx: 2, chunkTotal: 3, codec: 1, width: 320, height: 240, data: Uint8Array.from([5, 6]) },
        1300,
      ),
    ).toBeNull()
    expect(
      reassembler.pushChunk(
        { frameId: 2, chunkIdx: 0, chunkTotal: 3, codec: 1, width: 320, height: 240, data: Uint8Array.from([1, 2]) },
        1310,
      ),
    ).toBeNull()
    expect(
      reassembler.pushChunk(
        { frameId: 2, chunkIdx: 0, chunkTotal: 3, codec: 1, width: 320, height: 240, data: Uint8Array.from([1, 2]) },
        1315,
      ),
    ).toBeNull()

    const assembled = reassembler.pushChunk(
      { frameId: 2, chunkIdx: 1, chunkTotal: 3, codec: 1, width: 320, height: 240, data: Uint8Array.from([3, 4]) },
      1320,
    )
    expect(assembled).not.toBeNull()
    expect(assembled!.frameId).toBe(2)
    expect(Array.from(assembled!.bytes)).toEqual([1, 2, 3, 4, 5, 6])
  })
})
