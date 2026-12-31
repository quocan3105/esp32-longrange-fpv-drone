import { describe, expect, it } from 'vitest'
import {
  AeroLinkParser,
  MSG_TYPE,
  RC_FLAGS,
  TELEM_STATUS,
  decodeJsonPayload,
  decodeTelemetryPayload,
  encodeFrame,
  encodeJsonPayload,
  encodeRcControlPayload,
} from '../protocol/aeroLink'
import { DEFAULT_RF_ENV, computeFsplDb, evaluateRfLinkBudget } from '../simulator/rfLinkBudget'
import { SimulatorTransport } from '../transports/simulatorTransport'

describe('Friis RF Link Budget & Closed-Loop Digital Twin Simulator', () => {
  it('computes analytically accurate Free-Space Path Loss (FSPL) across RF bands', () => {
    // FSPL(dB) = 20*log10(d_km) + 20*log10(f_MHz) + 32.44
    expect(computeFsplDb(1000, 433)).toBeCloseTo(85.17, 1)
    expect(computeFsplDb(1000, 915)).toBeCloseTo(91.67, 1)
    expect(computeFsplDb(1000, 2450)).toBeCloseTo(100.22, 1)
    expect(computeFsplDb(1000, 5800)).toBeCloseTo(107.71, 1)
  })

  it('models locked IF-04 433MHz 1W LoRa (10-15km LoS) while IF-05 2.4GHz RF2 FPV degrades earlier', () => {
    const near = evaluateRfLinkBudget(500, DEFAULT_RF_ENV, false)
    const mid = evaluateRfLinkBudget(2000, DEFAULT_RF_ENV, false)
    const far = evaluateRfLinkBudget(10000, DEFAULT_RF_ENV, false)

    expect(near.linkQualityPct).toBe(100)
    expect(mid.linkMarginDb).toBeGreaterThan(35)
    expect(far.linkMarginDb).toBeGreaterThan(25)
    expect(far.fpvQualityPct).toBeLessThan(near.fpvQualityPct)
  })

  it('runs closed-loop binary AERO-LINK v1 handshake, arm interlock, takeoff, kill, and failsafe', async () => {
    const parser = new AeroLinkParser()
    const receivedFrames: ReturnType<AeroLinkParser['push']> = []

    const sim = new SimulatorTransport({
      onData: (chunk) => {
        receivedFrames.push(...parser.push(chunk))
      },
      onStateChange: () => undefined,
      onLog: () => undefined,
    })

    await sim.connect()

    // 1. Verify PING -> PONG capability handshake
    await sim.send(encodeFrame(MSG_TYPE.HEARTBEAT_PING, 1, new Uint8Array(0)))
    const pongs = receivedFrames.filter((f) => f.msgType === MSG_TYPE.HEARTBEAT_PONG)
    expect(pongs.length).toBeGreaterThanOrEqual(1)
    const cap = decodeJsonPayload<{ mcu: string }>(pongs[pongs.length - 1].payload)
    expect(cap.mcu).toContain('ESP32')

    // 2. Verify CONFIG_SET -> CONFIG_ACK (including IF-05 rfChannel 2.4GHz tuning)
    await sim.send(
      encodeFrame(
        MSG_TYPE.CONFIG_SET,
        2,
        encodeJsonPayload({
          rfChannel: 84,
          vrxBand: 'F',
          vrxChannel: 7,
          videoWidth: 640,
          videoHeight: 480,
        }),
      ),
    )
    const acks = receivedFrames.filter((f) => f.msgType === MSG_TYPE.CONFIG_ACK)
    expect(acks.length).toBe(1)
    const ackJson = decodeJsonPayload<{
      rfChannel: number
      vrxBand: string
      vrxChannel: number
    }>(acks[0].payload)
    expect(ackJson.rfChannel).toBe(84)
    expect(ackJson.vrxBand).toBe('F')
    expect(ackJson.vrxChannel).toBe(7)
    expect(sim.getSnapshot().rfEnv.fpvFreqMhz).toBe(2484)

    // 3. Verify Arming Interlock inside RX firmware refuses high throttle (1600us)
    const sendRc = async (
      channels: [number, number, number, number, number, number],
      flags: number,
      seq: number,
    ) => {
      const payload = encodeRcControlPayload({
        channels,
        flags,
        txPowerLevel: 3,
        timestampMs: 5000 + seq * 20,
      })
      await sim.send(encodeFrame(MSG_TYPE.RC_CONTROL, seq, payload))
    }

    await sendRc([1500, 1500, 1600, 1500, 2000, 1000], RC_FLAGS.ARM_REQ, 3)
    sim.tickPhysics(0.02, Date.now())
    expect(sim.getSnapshot().drone.armed).toBe(false)

    // 4. Lower throttle to 1000us -> ARM succeeds -> climb with 1800us throttle
    await sendRc([1500, 1500, 1000, 1500, 2000, 1000], RC_FLAGS.ARM_REQ, 4)
    sim.tickPhysics(0.02, Date.now())
    expect(sim.getSnapshot().drone.armed).toBe(true)

    const initialRxVbat = sim.getSnapshot().drone.rxVbatMv
    await sendRc([1500, 1650, 1800, 1500, 2000, 1000], RC_FLAGS.ARM_REQ, 5)
    for (let i = 0; i < 60; i++) {
      sim.tickPhysics(0.02, Date.now())
    }
    const climbed = sim.getSnapshot().drone
    expect(climbed.z).toBeGreaterThan(2.5)
    expect(climbed.pitchDeg).toBeGreaterThan(5)
    expect(climbed.rxVbatMv).toBeLessThan(initialRxVbat)

    // 5. Signal loss triggers FAILSAFE in telemetry frame
    sim.setForcedSignalLoss(true)
    sim.tickPhysics(0.02, Date.now())
    sim.emitTelemetry()
    const telems = receivedFrames.filter((f) => f.msgType === MSG_TYPE.TELEMETRY)
    expect(telems.length).toBeGreaterThanOrEqual(1)
    const latestTelem = decodeTelemetryPayload(telems[telems.length - 1].payload)
    expect((latestTelem.statusFlags & TELEM_STATUS.FAILSAFE) !== 0).toBe(true)
    expect(latestTelem.linkQualityPct).toBe(0)

    // 6. Emergency Kill immediately disarms motors
    sim.setForcedSignalLoss(false)
    await sendRc([1500, 1500, 1000, 1500, 1000, 1000], RC_FLAGS.EMERGENCY_KILL, 6)
    sim.tickPhysics(0.02, Date.now())
    expect(sim.getSnapshot().drone.armed).toBe(false)

    await sim.disconnect()
  })
})
