import { describe, expect, it } from 'vitest'
import { TELEM_STATUS } from '../protocol/aeroLink'
import {
  BLACKBOX_CSV_HEADER,
  createBlackboxRecord,
  serializeBlackboxCsv,
} from '../utils/blackbox'

describe('Flight Telemetry Blackbox CSV Recorder', () => {
  it('formats telemetry and 6CH RC channels into valid RFC-4180 CSV rows', () => {
    const rec = createBlackboxRecord(
      {
        txVbatMv: 11400,
        rxVbatMv: 11100,
        txRssiDbm: -64,
        rxRssiDbm: -71,
        linkQualityPct: 95,
        snrDbX4: 34,
        rollDegX10: 125,
        pitchDegX10: -45,
        yawDegX10: 1805,
        altitudeCm: 3420,
        speedCms: 540,
        statusFlags: TELEM_STATUS.ARMED | TELEM_STATUS.RF1_OK,
        echoTimestampMs: 1000,
        txPacketLossPct: 2,
        videoFps: 20,
      },
      [1520, 1480, 1650, 1500, 2000, 1500],
      19,
      1767200000000,
    )

    const csv = serializeBlackboxCsv([rec])
    const lines = csv.split('\n')
    expect(lines).toHaveLength(2)
    expect(lines[0]).toBe(BLACKBOX_CSV_HEADER)
    expect(lines[1]).toBe(
      '1767200000000,1,0,11.400,11.100,-64,-71,95,8.50,19,34.20,5.40,12.5,-4.5,180.5,1520,1480,1650,1500,2000,1500,20',
    )
  })
})
