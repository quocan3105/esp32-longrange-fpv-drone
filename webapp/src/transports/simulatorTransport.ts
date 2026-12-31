import {
  AeroLinkParser,
  MSG_TYPE,
  RC_FLAGS,
  TELEM_STATUS,
  decodeJsonPayload,
  decodeRcControlPayload,
  encodeFrame,
  encodeJsonPayload,
  encodeTelemetryPayload,
  encodeTextPayload,
} from '../protocol/aeroLink'
import type { ConfigCommand, RcControlPayload } from '../protocol/aeroLink'
import { evaluateBattery } from '../rc/rcEngine'
import {
  computeGroundDistanceM,
  computeGroundSpeedMs,
  createInitialDroneState,
  stepDronePhysics,
} from '../simulator/flightPhysics'
import type { DroneState } from '../simulator/flightPhysics'
import {
  DEFAULT_RF_ENV,
  RF_BAND_PRESETS,
  evaluateRfLinkBudget,
} from '../simulator/rfLinkBudget'
import type { RfEnvironmentConfig, RfLinkMetrics } from '../simulator/rfLinkBudget'
import type { ConnectionState, DroneTransport, TransportCallbacks } from './types'

export interface SimulatorSnapshot {
  drone: DroneState
  rf: RfLinkMetrics
  rfEnv: RfEnvironmentConfig
  forcedSignalLoss: boolean
  distanceOverrideM: number | null
  vrxBand: 'A' | 'B' | 'E' | 'F' | 'R'
  vrxChannel: number
  videoResolution: string
}

/**
 * Closed-loop Digital Twin Transport that speaks REAL AERO-LINK v1 binary frames.
 * Every RC_CONTROL packet from the UI is parsed via AeroLinkParser, executed through
 * 6-DOF physics + Friis RF Link Budget + Arming Interlock + Failsafe watchdogs, and
 * emits real binary TELEMETRY / PONG / CONFIG_ACK / LOG_TEXT frames back to the UI.
 */
export class SimulatorTransport implements DroneTransport {
  public readonly kind = 'simulator' as const
  public readonly label = 'Digital Twin Simulator (AERO-LINK v1)'

  private state: ConnectionState = 'disconnected'
  private readonly callbacks: TransportCallbacks
  private readonly rxParser = new AeroLinkParser()
  private drone: DroneState = createInitialDroneState(3, 3)
  private rfEnv: RfEnvironmentConfig = { ...DEFAULT_RF_ENV }
  private forcedSignalLoss = false
  private distanceOverrideM: number | null = null
  private lastRc: RcControlPayload = {
    channels: [1500, 1500, 1000, 1500, 1000, 1000],
    flags: RC_FLAGS.VIDEO_EN,
    txPowerLevel: 3,
    timestampMs: 0,
  }
  private lastRcReceivedAtMs = 0
  private seq = 0
  private physicsTimer: ReturnType<typeof setInterval> | null = null
  private telemTimer: ReturnType<typeof setInterval> | null = null
  private vrxBand: 'A' | 'B' | 'E' | 'F' | 'R' = 'R'
  private vrxChannel = 4
  private videoResolution = '320x240'
  private lastRfMetrics: RfLinkMetrics = evaluateRfLinkBudget(15, DEFAULT_RF_ENV, false)
  private readonly onSnapshot?: (snap: SimulatorSnapshot) => void

  constructor(
    callbacks: TransportCallbacks,
    onSnapshot?: (snap: SimulatorSnapshot) => void,
  ) {
    this.callbacks = callbacks
    this.onSnapshot = onSnapshot
  }

  public getState(): ConnectionState {
    return this.state
  }

  public getSnapshot(): SimulatorSnapshot {
    return {
      drone: { ...this.drone },
      rf: { ...this.lastRfMetrics },
      rfEnv: { ...this.rfEnv },
      forcedSignalLoss: this.forcedSignalLoss,
      distanceOverrideM: this.distanceOverrideM,
      vrxBand: this.vrxBand,
      vrxChannel: this.vrxChannel,
      videoResolution: this.videoResolution,
    }
  }

  public updateRfEnv(patch: Partial<RfEnvironmentConfig>): void {
    this.rfEnv = { ...this.rfEnv, ...patch }
    this.recomputeRfAndNotify()
  }

  public setDistanceOverride(distanceM: number | null): void {
    this.distanceOverrideM = distanceM
    if (distanceM !== null) {
      this.drone = stepDronePhysics(
        this.drone,
        {
          rollUs: this.lastRc.channels[0],
          pitchUs: this.lastRc.channels[1],
          throttleUs: this.lastRc.channels[2],
          yawUs: this.lastRc.channels[3],
          aux1ArmUs: this.lastRc.channels[4],
          aux2ModeUs: this.lastRc.channels[5],
          emergencyKill: (this.lastRc.flags & RC_FLAGS.EMERGENCY_KILL) !== 0,
          failsafeActive: this.drone.failsafe,
        },
        0.001,
        distanceM,
      )
    }
    this.recomputeRfAndNotify()
  }

  public setForcedSignalLoss(lost: boolean): void {
    this.forcedSignalLoss = lost
    this.emitLogText(
      lost
        ? '[SIM-RX] RF SIGNAL LOST — FAILSAFE WATCHDOG ACTIVE'
        : '[SIM-RX] RF SIGNAL RESTORED — LINK NOMINAL',
    )
    this.recomputeRfAndNotify()
  }

  public injectLowBattery(target: 'tx' | 'rx'): void {
    if (target === 'tx') {
      this.drone.txVbatMv = this.drone.txCells === 2 ? 6750 : 10100
      this.emitLogText('[SIM-TX] CRITICAL LOW BATTERY INJECTED')
    } else {
      this.drone.rxVbatMv = this.drone.rxCells === 2 ? 6750 : 10100
      this.emitLogText('[SIM-RX] CRITICAL LOW BATTERY INJECTED')
    }
    this.recomputeRfAndNotify()
  }

  public setBatteryCells(txCells: 2 | 3, rxCells: 2 | 3): void {
    this.drone.txCells = txCells
    this.drone.rxCells = rxCells
    this.drone.txVbatMv = txCells * 4120
    this.drone.rxVbatMv = rxCells * 4150
    this.recomputeRfAndNotify()
  }

  public resetDrone(): void {
    this.drone = createInitialDroneState(this.drone.txCells, this.drone.rxCells)
    this.forcedSignalLoss = false
    this.distanceOverrideM = null
    this.emitLogText('[SIM] Drone reset to Launch Pad (0m, 0m, 0m)')
    this.recomputeRfAndNotify()
  }

  private recomputeRfAndNotify(): void {
    const dist =
      this.distanceOverrideM !== null
        ? this.distanceOverrideM
        : computeGroundDistanceM(this.drone)
    this.lastRfMetrics = evaluateRfLinkBudget(dist, this.rfEnv, this.forcedSignalLoss)
    this.onSnapshot?.(this.getSnapshot())
  }

  public async connect(): Promise<void> {
    this.state = 'connected'
    this.rxParser.reset()
    this.lastRcReceivedAtMs = Date.now()
    this.callbacks.onStateChange('connected', 'Digital Twin Simulator (50Hz Physics + Friis RF)')
    this.callbacks.onLog('info', 'Simulator khởi động — AERO-LINK v1 nhị phân vòng kín đang chạy')

    this.emitLogText(
      '[SIM-TX] ESP32-S3-N16R8 + E22-400M30S 1W + E01-2G4 PA+LNA | TX 94x76mm | LM2596S-5.0 D2PAK-5 OK',
    )
    this.emitPong()

    if (this.physicsTimer) clearInterval(this.physicsTimer)
    if (this.telemTimer) clearInterval(this.telemTimer)

    this.physicsTimer = setInterval(() => this.tickPhysics(0.02, Date.now()), 20)
    this.telemTimer = setInterval(() => this.emitTelemetry(), 100)
  }

  public async disconnect(): Promise<void> {
    if (this.physicsTimer) {
      clearInterval(this.physicsTimer)
      this.physicsTimer = null
    }
    if (this.telemTimer) {
      clearInterval(this.telemTimer)
      this.telemTimer = null
    }
    this.state = 'disconnected'
    this.callbacks.onStateChange('disconnected')
  }

  /**
   * Advances simulation deterministically (also exposed for unit/integration testing).
   */
  public tickPhysics(dtSec: number, nowMs = Date.now()): void {
    const rcTimeoutMs = nowMs - this.lastRcReceivedAtMs
    const rcFlagsFailsafe = (this.lastRc.flags & RC_FLAGS.FAILSAFE_TEST) !== 0
    const dist =
      this.distanceOverrideM !== null
        ? this.distanceOverrideM
        : computeGroundDistanceM(this.drone)
    const rf = evaluateRfLinkBudget(dist, this.rfEnv, this.forcedSignalLoss || rcFlagsFailsafe)
    this.lastRfMetrics = rf

    const linkLost =
      this.forcedSignalLoss ||
      rcFlagsFailsafe ||
      rcTimeoutMs > 500 ||
      rf.linkQualityPct < 5

    const killActive = (this.lastRc.flags & RC_FLAGS.EMERGENCY_KILL) !== 0

    this.drone = stepDronePhysics(
      this.drone,
      {
        rollUs: this.lastRc.channels[0],
        pitchUs: this.lastRc.channels[1],
        throttleUs: this.lastRc.channels[2],
        yawUs: this.lastRc.channels[3],
        aux1ArmUs: this.lastRc.channels[4],
        aux2ModeUs: this.lastRc.channels[5],
        emergencyKill: killActive,
        failsafeActive: linkLost,
      },
      dtSec,
      this.distanceOverrideM,
    )

    this.onSnapshot?.(this.getSnapshot())
  }

  public async send(bytes: Uint8Array): Promise<void> {
    if (this.state !== 'connected') {
      throw new Error('Simulator chưa kết nối')
    }

    const frames = this.rxParser.push(bytes)
    for (const frame of frames) {
      if (frame.msgType === MSG_TYPE.RC_CONTROL) {
        const rc = decodeRcControlPayload(frame.payload)
        this.lastRc = rc
        this.lastRcReceivedAtMs = Date.now()
        // Sync TX RF power level from RC packet (0=10dBm, 1=20dBm, 2=27dBm, 3=30dBm, 4=Dynamic)
        const powerMap = [10, 20, 27, 30, 27]
        const targetDbm = powerMap[rc.txPowerLevel] ?? 27
        if (this.rfEnv.txPowerDbm !== targetDbm) {
          this.rfEnv = { ...this.rfEnv, txPowerDbm: targetDbm }
        }
      } else if (frame.msgType === MSG_TYPE.HEARTBEAT_PING) {
        this.emitPong()
      } else if (frame.msgType === MSG_TYPE.CONFIG_SET) {
        try {
          const cfg = decodeJsonPayload<ConfigCommand>(frame.payload)
          if (cfg.vrxBand) this.vrxBand = cfg.vrxBand
          if (typeof cfg.vrxChannel === 'number') this.vrxChannel = cfg.vrxChannel
          if (typeof cfg.rfChannel === 'number' && cfg.rfChannel >= 0 && cfg.rfChannel <= 125) {
            this.rfEnv = { ...this.rfEnv, fpvFreqMhz: 2400 + Math.round(cfg.rfChannel) }
            this.recomputeRfAndNotify()
          }
          if (typeof cfg.videoWidth === 'number' && typeof cfg.videoHeight === 'number') {
            this.videoResolution = `${cfg.videoWidth}x${cfg.videoHeight}`
          }
          if (cfg.batteryMode === '2S') {
            this.setBatteryCells(2, 2)
          } else if (cfg.batteryMode === '3S') {
            this.setBatteryCells(3, 3)
          }
          const ack = encodeFrame(
            MSG_TYPE.CONFIG_ACK,
            this.nextSeq(),
            encodeJsonPayload({
              ok: true,
              rfChannel: Math.max(0, this.rfEnv.fpvFreqMhz - 2400),
              vrxBand: this.vrxBand,
              vrxChannel: this.vrxChannel,
              videoResolution: this.videoResolution,
            }),
          )
          this.callbacks.onData(ack)
          this.emitLogText(
            `[SIM-TX] Config applied: RF2=CH${Math.max(0, this.rfEnv.fpvFreqMhz - 2400)} (${this.rfEnv.fpvFreqMhz}MHz), VID=${this.videoResolution}`,
          )
        } catch {
          this.emitLogText('[SIM-TX] Invalid CONFIG_SET JSON payload')
        }
      }
    }
  }

  public emitTelemetry(): void {
    if (this.state !== 'connected') return
    const rf = this.lastRfMetrics
    const txBat = evaluateBattery(this.drone.txVbatMv, this.drone.txCells === 2 ? '2S' : '3S')
    const rxBat = evaluateBattery(this.drone.rxVbatMv, this.drone.rxCells === 2 ? '2S' : '3S')

    let statusFlags = 0
    if (this.drone.armed) statusFlags |= TELEM_STATUS.ARMED
    if (this.drone.failsafe) statusFlags |= TELEM_STATUS.FAILSAFE
    if (txBat.severity !== 'ok') statusFlags |= TELEM_STATUS.LOW_BAT_TX
    if (rxBat.severity !== 'ok') statusFlags |= TELEM_STATUS.LOW_BAT_RX
    if (!this.forcedSignalLoss) statusFlags |= TELEM_STATUS.RF1_OK
    if (rf.fpvQualityPct > 10) statusFlags |= TELEM_STATUS.RF2_OK | TELEM_STATUS.CAM_OK
    statusFlags |= TELEM_STATUS.GPS_FIX

    const payload = encodeTelemetryPayload({
      txVbatMv: Math.round(this.drone.txVbatMv),
      rxVbatMv: Math.round(this.drone.rxVbatMv),
      txRssiDbm: rf.txRssiDbm,
      rxRssiDbm: rf.rxRssiDbm,
      linkQualityPct: rf.linkQualityPct,
      snrDbX4: Math.round(rf.snrDb * 4),
      rollDegX10: Math.round(this.drone.rollDeg * 10),
      pitchDegX10: Math.round(this.drone.pitchDeg * 10),
      yawDegX10: Math.round(this.drone.yawDeg * 10) % 3600,
      altitudeCm: Math.round(this.drone.z * 100),
      speedCms: Math.round(computeGroundSpeedMs(this.drone) * 100),
      statusFlags,
      echoTimestampMs: this.lastRc.timestampMs,
      txPacketLossPct: rf.packetLossPct,
      videoFps: rf.fpvFps,
    })

    const frame = encodeFrame(MSG_TYPE.TELEMETRY, this.nextSeq(), payload)
    this.callbacks.onData(frame)
  }

  private emitPong(): void {
    const preset = RF_BAND_PRESETS[this.rfEnv.presetId]
    const frame = encodeFrame(
      MSG_TYPE.HEARTBEAT_PONG,
      this.nextSeq(),
      encodeJsonPayload({
        fw: '1.0.0',
        mcu: 'ESP32-S3-N16R8',
        rf1: this.rfEnv.presetId === 'LORA_433_1W' ? 'E22-400M30S-1W' : preset.name,
        rf2: 'E01-2G4-PA-LNA',
        vid: 'chunk',
        pcbTxMm: '94.0x76.0',
        pcbRxMm: '84.0x68.0',
      }),
    )
    this.callbacks.onData(frame)
  }

  private emitLogText(text: string): void {
    const frame = encodeFrame(MSG_TYPE.LOG_TEXT, this.nextSeq(), encodeTextPayload(text))
    this.callbacks.onData(frame)
  }

  private nextSeq(): number {
    const current = this.seq
    this.seq = (this.seq + 1) & 0xff
    return current
  }
}
