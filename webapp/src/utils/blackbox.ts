import { TELEM_STATUS } from '../protocol/aeroLink'
import type { TelemetryPayload } from '../protocol/aeroLink'

export interface BlackboxRecord {
  timestampMs: number
  armed: boolean
  failsafe: boolean
  txVbatV: number
  rxVbatV: number
  txRssiDbm: number
  rxRssiDbm: number
  linkQualityPct: number
  snrDb: number
  rttMs: number
  altitudeM: number
  speedMs: number
  rollDeg: number
  pitchDeg: number
  yawDeg: number
  channels: [number, number, number, number, number, number]
  videoFps: number
}

export const BLACKBOX_CSV_HEADER = [
  'timestamp_ms',
  'armed',
  'failsafe',
  'tx_vbat_v',
  'rx_vbat_v',
  'tx_rssi_dbm',
  'rx_rssi_dbm',
  'lq_pct',
  'snr_db',
  'rtt_ms',
  'altitude_m',
  'speed_ms',
  'roll_deg',
  'pitch_deg',
  'yaw_deg',
  'ch1_roll_us',
  'ch2_pitch_us',
  'ch3_throttle_us',
  'ch4_yaw_us',
  'ch5_aux1_us',
  'ch6_aux2_us',
  'video_fps',
].join(',')

export function createBlackboxRecord(
  telem: TelemetryPayload,
  channels: [number, number, number, number, number, number],
  rttMs: number,
  timestampMs = Date.now(),
): BlackboxRecord {
  return {
    timestampMs,
    armed: (telem.statusFlags & TELEM_STATUS.ARMED) !== 0,
    failsafe: (telem.statusFlags & TELEM_STATUS.FAILSAFE) !== 0,
    txVbatV: Number((telem.txVbatMv / 1000).toFixed(3)),
    rxVbatV: Number((telem.rxVbatMv / 1000).toFixed(3)),
    txRssiDbm: telem.txRssiDbm,
    rxRssiDbm: telem.rxRssiDbm,
    linkQualityPct: telem.linkQualityPct,
    snrDb: Number((telem.snrDbX4 / 4).toFixed(2)),
    rttMs,
    altitudeM: Number((telem.altitudeCm / 100).toFixed(2)),
    speedMs: Number((telem.speedCms / 100).toFixed(2)),
    rollDeg: Number((telem.rollDegX10 / 10).toFixed(1)),
    pitchDeg: Number((telem.pitchDegX10 / 10).toFixed(1)),
    yawDeg: Number((telem.yawDegX10 / 10).toFixed(1)),
    channels: [...channels],
    videoFps: telem.videoFps,
  }
}

export function serializeBlackboxCsv(records: BlackboxRecord[]): string {
  const lines = [BLACKBOX_CSV_HEADER]
  for (const r of records) {
    lines.push(
      [
        r.timestampMs,
        r.armed ? 1 : 0,
        r.failsafe ? 1 : 0,
        r.txVbatV.toFixed(3),
        r.rxVbatV.toFixed(3),
        r.txRssiDbm,
        r.rxRssiDbm,
        r.linkQualityPct,
        r.snrDb.toFixed(2),
        r.rttMs,
        r.altitudeM.toFixed(2),
        r.speedMs.toFixed(2),
        r.rollDeg.toFixed(1),
        r.pitchDeg.toFixed(1),
        r.yawDeg.toFixed(1),
        r.channels[0],
        r.channels[1],
        r.channels[2],
        r.channels[3],
        r.channels[4],
        r.channels[5],
        r.videoFps,
      ].join(','),
    )
  }
  return lines.join('\n')
}
