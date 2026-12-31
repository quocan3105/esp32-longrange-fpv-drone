import { crc16CcittFalse } from './crc16'

export const AERO_SOF0 = 0xaa
export const AERO_SOF1 = 0x55
export const AERO_PROTOCOL_VERSION = 1
export const AERO_MAX_PAYLOAD_LEN = 4096
export const AERO_FRAME_OVERHEAD = 8 // SOF(2) + VER_TYPE(1) + SEQ(1) + LEN(2) + CRC16(2)

export const MSG_TYPE = {
  RC_CONTROL: 0x01,
  TELEMETRY: 0x02,
  VIDEO_CHUNK: 0x03,
  HEARTBEAT_PING: 0x04,
  HEARTBEAT_PONG: 0x05,
  CONFIG_SET: 0x06,
  CONFIG_ACK: 0x07,
  LOG_TEXT: 0x08,
} as const

export type MsgTypeValue = (typeof MSG_TYPE)[keyof typeof MSG_TYPE]

export const RC_FLAGS = {
  ARM_REQ: 1 << 0,
  EMERGENCY_KILL: 1 << 1,
  FAILSAFE_TEST: 1 << 2,
  VIDEO_EN: 1 << 3,
  RTH_REQ: 1 << 4,
  BUZZER: 1 << 5,
} as const

export const TELEM_STATUS = {
  ARMED: 1 << 0,
  FAILSAFE: 1 << 1,
  LOW_BAT_TX: 1 << 2,
  LOW_BAT_RX: 1 << 3,
  RF1_OK: 1 << 4,
  RF2_OK: 1 << 5,
  CAM_OK: 1 << 6,
  GPS_FIX: 1 << 7,
  TX_THERMAL_WARN: 1 << 8,
} as const

export const VIDEO_CODEC = {
  JPEG: 0x01,
  GRAYSCALE_RLE: 0x02,
  H264_NAL: 0x03,
} as const

export const TX_POWER_LEVELS = [
  { id: 0, label: '10 mW', dbm: 10 },
  { id: 1, label: '100 mW', dbm: 20 },
  { id: 2, label: '500 mW', dbm: 27 },
  { id: 3, label: '1000 mW (1W)', dbm: 30 },
  { id: 4, label: 'AUTO DYN', dbm: 27 },
] as const

export const BLE_NUS_UUID = {
  SERVICE: '6e400001-b5a3-f393-e0a9-e50e24dcca9e',
  RX_CHAR: '6e400002-b5a3-f393-e0a9-e50e24dcca9e',
  TX_CHAR: '6e400003-b5a3-f393-e0a9-e50e24dcca9e',
  DEVICE_PREFIX: 'AERO-TX-',
  MAX_CHUNK_BYTES: 240,
} as const

export interface AeroFrame {
  version: number
  msgType: number
  seq: number
  payload: Uint8Array
}

export interface RcControlPayload {
  channels: [number, number, number, number, number, number]
  flags: number
  txPowerLevel: number
  timestampMs: number
}

export interface TelemetryPayload {
  txVbatMv: number
  rxVbatMv: number
  txRssiDbm: number
  rxRssiDbm: number
  linkQualityPct: number
  snrDbX4: number
  rollDegX10: number
  pitchDegX10: number
  yawDegX10: number
  altitudeCm: number
  speedCms: number
  statusFlags: number
  echoTimestampMs: number
  txPacketLossPct: number
  videoFps: number
}

export interface VideoChunkPayload {
  frameId: number
  chunkIdx: number
  chunkTotal: number
  codec: number
  width: number
  height: number
  data: Uint8Array
}

export interface HeartbeatCapabilities {
  fw?: string
  mcu?: string
  rf1?: string
  rf2?: string
  vid?: string
  pcbTxMm?: string
  pcbRxMm?: string
  [key: string]: unknown
}

export interface ConfigCommand {
  vrxBand?: 'A' | 'B' | 'E' | 'F' | 'R'
  vrxChannel?: number
  videoWidth?: number
  videoHeight?: number
  videoQuality?: number
  batteryMode?: 'auto' | '2S' | '3S'
  failsafeMode?: 'cut' | 'rth'
  rfChannel?: number
  trims?: [number, number, number, number]
  [key: string]: unknown
}

const textEncoder = new TextEncoder()
const textDecoder = new TextDecoder()

export function clampUint16(value: number, min = 0, max = 65535): number {
  const rounded = Math.round(value)
  if (rounded < min) return min
  if (rounded > max) return max
  return rounded
}

export function encodeFrame(
  msgType: number,
  seq: number,
  payload: Uint8Array,
  version = AERO_PROTOCOL_VERSION,
): Uint8Array {
  if (payload.length > AERO_MAX_PAYLOAD_LEN) {
    throw new Error(`Payload length ${payload.length} exceeds max ${AERO_MAX_PAYLOAD_LEN}`)
  }
  const frame = new Uint8Array(AERO_FRAME_OVERHEAD + payload.length)
  const view = new DataView(frame.buffer, frame.byteOffset, frame.byteLength)
  frame[0] = AERO_SOF0
  frame[1] = AERO_SOF1
  frame[2] = ((version & 0x03) << 6) | (msgType & 0x3f)
  frame[3] = seq & 0xff
  view.setUint16(4, payload.length, true)
  frame.set(payload, 6)
  const crc = crc16CcittFalse(frame, 2, 4 + payload.length)
  view.setUint16(6 + payload.length, crc, true)
  return frame
}

export function encodeRcControlPayload(rc: RcControlPayload): Uint8Array {
  const buf = new Uint8Array(18)
  const view = new DataView(buf.buffer)
  for (let i = 0; i < 6; i++) {
    view.setUint16(i * 2, clampUint16(rc.channels[i], 1000, 2000), true)
  }
  view.setUint8(12, rc.flags & 0xff)
  view.setUint8(13, rc.txPowerLevel & 0xff)
  view.setUint32(14, rc.timestampMs >>> 0, true)
  return buf
}

export function decodeRcControlPayload(payload: Uint8Array): RcControlPayload {
  if (payload.length !== 18) {
    throw new Error(`Invalid RC_CONTROL payload length: expected 18, got ${payload.length}`)
  }
  const view = new DataView(payload.buffer, payload.byteOffset, payload.byteLength)
  const channels: [number, number, number, number, number, number] = [
    view.getUint16(0, true),
    view.getUint16(2, true),
    view.getUint16(4, true),
    view.getUint16(6, true),
    view.getUint16(8, true),
    view.getUint16(10, true),
  ]
  return {
    channels,
    flags: view.getUint8(12),
    txPowerLevel: view.getUint8(13),
    timestampMs: view.getUint32(14, true),
  }
}

export function encodeTelemetryPayload(t: TelemetryPayload): Uint8Array {
  const buf = new Uint8Array(28)
  const view = new DataView(buf.buffer)
  view.setUint16(0, clampUint16(t.txVbatMv), true)
  view.setUint16(2, clampUint16(t.rxVbatMv), true)
  view.setInt8(4, Math.max(-128, Math.min(127, Math.round(t.txRssiDbm))))
  view.setInt8(5, Math.max(-128, Math.min(127, Math.round(t.rxRssiDbm))))
  view.setUint8(6, Math.max(0, Math.min(100, Math.round(t.linkQualityPct))))
  view.setInt8(7, Math.max(-128, Math.min(127, Math.round(t.snrDbX4))))
  view.setInt16(8, Math.max(-32768, Math.min(32767, Math.round(t.rollDegX10))), true)
  view.setInt16(10, Math.max(-32768, Math.min(32767, Math.round(t.pitchDegX10))), true)
  view.setUint16(12, clampUint16(t.yawDegX10, 0, 3599), true)
  view.setInt32(14, Math.round(t.altitudeCm), true)
  view.setUint16(18, clampUint16(t.speedCms), true)
  view.setUint16(20, t.statusFlags & 0xffff, true)
  view.setUint32(22, t.echoTimestampMs >>> 0, true)
  view.setUint8(26, Math.max(0, Math.min(100, Math.round(t.txPacketLossPct))))
  view.setUint8(27, Math.max(0, Math.min(255, Math.round(t.videoFps))))
  return buf
}

export function decodeTelemetryPayload(payload: Uint8Array): TelemetryPayload {
  if (payload.length !== 28) {
    throw new Error(`Invalid TELEMETRY payload length: expected 28, got ${payload.length}`)
  }
  const view = new DataView(payload.buffer, payload.byteOffset, payload.byteLength)
  return {
    txVbatMv: view.getUint16(0, true),
    rxVbatMv: view.getUint16(2, true),
    txRssiDbm: view.getInt8(4),
    rxRssiDbm: view.getInt8(5),
    linkQualityPct: view.getUint8(6),
    snrDbX4: view.getInt8(7),
    rollDegX10: view.getInt16(8, true),
    pitchDegX10: view.getInt16(10, true),
    yawDegX10: view.getUint16(12, true),
    altitudeCm: view.getInt32(14, true),
    speedCms: view.getUint16(18, true),
    statusFlags: view.getUint16(20, true),
    echoTimestampMs: view.getUint32(22, true),
    txPacketLossPct: view.getUint8(26),
    videoFps: view.getUint8(27),
  }
}

export function encodeVideoChunkPayload(chunk: VideoChunkPayload): Uint8Array {
  const buf = new Uint8Array(9 + chunk.data.length)
  const view = new DataView(buf.buffer)
  view.setUint16(0, chunk.frameId & 0xffff, true)
  view.setUint8(2, chunk.chunkIdx & 0xff)
  view.setUint8(3, chunk.chunkTotal & 0xff)
  view.setUint8(4, chunk.codec & 0xff)
  view.setUint16(5, chunk.width & 0xffff, true)
  view.setUint16(7, chunk.height & 0xffff, true)
  buf.set(chunk.data, 9)
  return buf
}

export function decodeVideoChunkPayload(payload: Uint8Array): VideoChunkPayload {
  if (payload.length < 9) {
    throw new Error(`Invalid VIDEO_CHUNK payload length: expected >= 9, got ${payload.length}`)
  }
  const view = new DataView(payload.buffer, payload.byteOffset, payload.byteLength)
  return {
    frameId: view.getUint16(0, true),
    chunkIdx: view.getUint8(2),
    chunkTotal: view.getUint8(3),
    codec: view.getUint8(4),
    width: view.getUint16(5, true),
    height: view.getUint16(7, true),
    data: payload.slice(9),
  }
}

export function encodeJsonPayload(obj: Record<string, unknown>): Uint8Array {
  return textEncoder.encode(JSON.stringify(obj))
}

export function decodeJsonPayload<T = Record<string, unknown>>(payload: Uint8Array): T {
  const str = textDecoder.decode(payload)
  return JSON.parse(str) as T
}

export function encodeTextPayload(text: string): Uint8Array {
  return textEncoder.encode(text)
}

export function decodeTextPayload(payload: Uint8Array): string {
  return textDecoder.decode(payload)
}

export function bytesToHex(bytes: Uint8Array): string {
  let out = ''
  for (let i = 0; i < bytes.length; i++) {
    out += bytes[i].toString(16).padStart(2, '0').toUpperCase()
  }
  return out
}

export function hexToBytes(hex: string): Uint8Array {
  const clean = hex.replace(/\s+/g, '')
  if (clean.length % 2 !== 0) {
    throw new Error('Hex string must have even length')
  }
  const out = new Uint8Array(clean.length / 2)
  for (let i = 0; i < out.length; i++) {
    out[i] = parseInt(clean.slice(i * 2, i * 2 + 2), 16)
  }
  return out
}

export interface ParserStats {
  framesDecoded: number
  crcErrors: number
  lengthErrors: number
  resyncs: number
}

/**
 * Stateful streaming AERO-LINK v1 frame parser.
 * Recovers cleanly from leading noise, arbitrary USB/BLE chunk splits,
 * corrupted CRC bytes, and embedded false SOF sequences (0xAA 0x55).
 */
export class AeroLinkParser {
  private buffer: number[] = []
  public readonly stats: ParserStats = {
    framesDecoded: 0,
    crcErrors: 0,
    lengthErrors: 0,
    resyncs: 0,
  }

  public reset(): void {
    this.buffer = []
  }

  public push(chunk: Uint8Array): AeroFrame[] {
    for (let i = 0; i < chunk.length; i++) {
      this.buffer.push(chunk[i])
    }

    const frames: AeroFrame[] = []

    while (this.buffer.length >= 2) {
      // Find SOF 0xAA 0x55
      if (this.buffer[0] !== AERO_SOF0 || this.buffer[1] !== AERO_SOF1) {
        let sofIdx = -1
        for (let i = 1; i < this.buffer.length - 1; i++) {
          if (this.buffer[i] === AERO_SOF0 && this.buffer[i + 1] === AERO_SOF1) {
            sofIdx = i
            break
          }
        }
        if (sofIdx === -1) {
          // Keep trailing 0xAA if it might be start of SOF on next chunk
          if (this.buffer[this.buffer.length - 1] === AERO_SOF0) {
            this.buffer = [AERO_SOF0]
          } else {
            this.buffer = []
          }
          this.stats.resyncs++
          break
        }
        this.buffer.splice(0, sofIdx)
        this.stats.resyncs++
      }

      if (this.buffer.length < AERO_FRAME_OVERHEAD) {
        break
      }

      const verType = this.buffer[2]
      const version = (verType >> 6) & 0x03
      const msgType = verType & 0x3f
      const seq = this.buffer[3]
      const payloadLen = this.buffer[4] | (this.buffer[5] << 8)

      if (version !== AERO_PROTOCOL_VERSION || payloadLen > AERO_MAX_PAYLOAD_LEN) {
        this.stats.lengthErrors++
        // Advance past first SOF byte so overlapping SOF at index 1 or 2 can be found
        this.buffer.splice(0, 1)
        continue
      }

      const totalLen = AERO_FRAME_OVERHEAD + payloadLen
      if (this.buffer.length < totalLen) {
        break
      }

      const candidate = Uint8Array.from(this.buffer.slice(0, totalLen))
      const expectedCrc = candidate[6 + payloadLen] | (candidate[7 + payloadLen] << 8)
      const actualCrc = crc16CcittFalse(candidate, 2, 4 + payloadLen)

      if (actualCrc !== expectedCrc) {
        this.stats.crcErrors++
        // Skip only first byte so an embedded true SOF inside corrupted frame is never missed
        this.buffer.splice(0, 1)
        continue
      }

      frames.push({
        version,
        msgType,
        seq,
        payload: candidate.slice(6, 6 + payloadLen),
      })
      this.stats.framesDecoded++
      this.buffer.splice(0, totalLen)
    }

    return frames
  }
}

export interface AssembledVideoFrame {
  frameId: number
  codec: number
  width: number
  height: number
  bytes: Uint8Array
}

interface PendingVideoFrame {
  frameId: number
  codec: number
  width: number
  height: number
  chunkTotal: number
  chunks: Map<number, Uint8Array>
  updatedAt: number
}

/**
 * Reassembles multi-chunk VIDEO_CHUNK (0x03) packets into complete encoded frames.
 * Handles out-of-order chunks, duplicates, and drops stale incomplete frames.
 */
export class VideoFrameReassembler {
  private pending = new Map<number, PendingVideoFrame>()
  private readonly maxAgeMs: number

  constructor(maxAgeMs = 1200) {
    this.maxAgeMs = maxAgeMs
  }

  public clear(): void {
    this.pending.clear()
  }

  public pushChunk(chunk: VideoChunkPayload, nowMs = Date.now()): AssembledVideoFrame | null {
    if (chunk.chunkTotal === 0 || chunk.chunkIdx >= chunk.chunkTotal) {
      return null
    }

    // Evict stale incomplete frames
    for (const [id, entry] of this.pending.entries()) {
      if (nowMs - entry.updatedAt > this.maxAgeMs) {
        this.pending.delete(id)
      }
    }

    let entry = this.pending.get(chunk.frameId)
    if (!entry || entry.chunkTotal !== chunk.chunkTotal) {
      entry = {
        frameId: chunk.frameId,
        codec: chunk.codec,
        width: chunk.width,
        height: chunk.height,
        chunkTotal: chunk.chunkTotal,
        chunks: new Map(),
        updatedAt: nowMs,
      }
      this.pending.set(chunk.frameId, entry)
    }

    entry.chunks.set(chunk.chunkIdx, chunk.data)
    entry.updatedAt = nowMs

    if (entry.chunks.size === entry.chunkTotal) {
      let totalBytes = 0
      for (let i = 0; i < entry.chunkTotal; i++) {
        const part = entry.chunks.get(i)
        if (!part) return null
        totalBytes += part.length
      }
      const bytes = new Uint8Array(totalBytes)
      let offset = 0
      for (let i = 0; i < entry.chunkTotal; i++) {
        const part = entry.chunks.get(i)!
        bytes.set(part, offset)
        offset += part.length
      }
      this.pending.delete(chunk.frameId)
      return {
        frameId: entry.frameId,
        codec: entry.codec,
        width: entry.width,
        height: entry.height,
        bytes,
      }
    }

    return null
  }
}
