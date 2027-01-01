import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { Bell, Camera, ShieldAlert, ShieldCheck, ShieldOff } from 'lucide-react'
import { AvionicsOsd } from './components/AvionicsOsd'
import { EngineeringDrawers } from './components/EngineeringDrawers'
import type { LogEntry, TelemetryHistorySample } from './components/EngineeringDrawers'
import { FpvViewport } from './components/FpvViewport'
import type { FpvVideoSource } from './components/FpvViewport'
import { TopTelemetryBar } from './components/TopTelemetryBar'
import type { DrawerTab } from './components/TopTelemetryBar'
import { VirtualJoystick } from './components/VirtualJoystick'
import {
  AeroLinkParser,
  MSG_TYPE,
  RC_FLAGS,
  TELEM_STATUS,
  TX_POWER_LEVELS,
  VIDEO_CODEC,
  VideoFrameReassembler,
  bytesToHex,
  decodeJsonPayload,
  decodeTelemetryPayload,
  decodeTextPayload,
  decodeVideoChunkPayload,
  encodeFrame,
  encodeJsonPayload,
  encodeRcControlPayload,
  encodeVideoChunkPayload,
} from './protocol/aeroLink'
import type {
  AssembledVideoFrame,
  HeartbeatCapabilities,
  ParserStats,
  TelemetryPayload,
} from './protocol/aeroLink'
import {
  DEFAULT_RC_CONFIG,
  computeSixChannels,
  evaluateArmInterlock,
  evaluateBattery,
} from './rc/rcEngine'
import type { BatteryMode, FlightMode, RcChannelConfig, StickAxes } from './rc/rcEngine'
import { computeGroundDistanceM, createInitialDroneState } from './simulator/flightPhysics'
import type { DroneState } from './simulator/flightPhysics'
import { DEFAULT_RF_ENV, evaluateRfLinkBudget } from './simulator/rfLinkBudget'
import type { RfEnvironmentConfig, RfLinkMetrics } from './simulator/rfLinkBudget'
import { SimulatorTransport } from './transports/simulatorTransport'
import type { ConnectionState, DroneTransport, TransportKind } from './transports/types'
import { WebBluetoothTransport } from './transports/webBluetoothTransport'
import { WebSerialTransport } from './transports/webSerialTransport'
import { WebSocketTransport } from './transports/webSocketTransport'
import { WebUsbTransport } from './transports/webUsbTransport'
import { createBlackboxRecord, serializeBlackboxCsv } from './utils/blackbox'
import type { BlackboxRecord } from './utils/blackbox'
import { DEFAULT_TX_WIFI_AP_WS_URL } from './utils/platform'

const INITIAL_TELEMETRY: TelemetryPayload = {
  txVbatMv: 12360,
  rxVbatMv: 12450,
  txRssiDbm: -56,
  rxRssiDbm: -52,
  linkQualityPct: 100,
  snrDbX4: 48,
  rollDegX10: 0,
  pitchDegX10: 0,
  yawDegX10: 0,
  altitudeCm: 0,
  speedCms: 0,
  statusFlags: TELEM_STATUS.RF1_OK | TELEM_STATUS.RF2_OK | TELEM_STATUS.CAM_OK | TELEM_STATUS.GPS_FIX,
  echoTimestampMs: 0,
  txPacketLossPct: 0,
  videoFps: 20,
}

function nowTimeStr(): string {
  const d = new Date()
  return `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}:${String(d.getSeconds()).padStart(2, '0')}`
}

export function App() {
  // Stick & RC State (throttle starts safely at -1 => 1000us idle)
  const [sticks, setSticks] = useState<StickAxes>({
    leftX: 0,
    leftY: -1,
    rightX: 0,
    rightY: 0,
  })
  const [rcConfig, setRcConfig] = useState<RcChannelConfig>(DEFAULT_RC_CONFIG)
  const [armed, setArmed] = useState(false)
  const [emergencyKill, setEmergencyKill] = useState(false)
  const [flightMode, setFlightMode] = useState<FlightMode>('STABILIZE')
  const [txPowerLevel, setTxPowerLevel] = useState<number>(3) // 1W default
  const [buzzerOn, setBuzzerOn] = useState(false)
  const [batteryMode, setBatteryMode] = useState<BatteryMode>('auto')
  const [alertMessage, setAlertMessage] = useState<string | null>(null)
  const [osdVisible, setOsdVisible] = useState(true)
  const [activeDrawer, setActiveDrawer] = useState<DrawerTab>('none')

  // Transport & Telemetry State (Default 2,000,000 bps per locked IF-02 ESP32-S3 Native USB CDC-ACM)
  const [transportKind, setTransportKind] = useState<TransportKind>('simulator')
  const [connectionState, setConnectionState] = useState<ConnectionState>('disconnected')
  const [connectionDetail, setConnectionDetail] = useState('Khởi tạo Simulator...')
  const [baudRate, setBaudRate] = useState(2000000)
  const [wsUrl, setWsUrl] = useState(DEFAULT_TX_WIFI_AP_WS_URL)
  const [telemetry, setTelemetry] = useState<TelemetryPayload>(INITIAL_TELEMETRY)
  const [rttMs, setRttMs] = useState(18)
  const [capabilities, setCapabilities] = useState<HeartbeatCapabilities | null>(null)
  const [history, setHistory] = useState<TelemetryHistorySample[]>([{ lq: 100, rxVbatV: 12.45 }])
  const [gamepadName, setGamepadName] = useState<string | null>(null)

  // Simulator Visual & RF Lab State
  const [simDrone, setSimDrone] = useState<DroneState>(() => createInitialDroneState(3, 3))
  const [rfEnv, setRfEnv] = useState<RfEnvironmentConfig>(DEFAULT_RF_ENV)
  const [rfMetrics, setRfMetrics] = useState<RfLinkMetrics>(() =>
    evaluateRfLinkBudget(15, DEFAULT_RF_ENV, false),
  )
  const [distanceOverrideM, setDistanceOverrideM] = useState<number | null>(null)
  const [forcedSignalLoss, setForcedSignalLoss] = useState(false)

  // FPV Video State (Default Ch 108 = 2508 MHz above Wi-Fi Ch 11, matching TX/RX firmware)
  const [videoSource, setVideoSource] = useState<FpvVideoSource>('simulator')
  const [rf2Channel, setRf2Channel] = useState(108)
  const [vrxBand, setVrxBand] = useState<'A' | 'B' | 'E' | 'F' | 'R'>('R')
  const [vrxChannel, setVrxChannel] = useState(4)
  const [videoResolution, setVideoResolution] = useState('320x240')
  const [latestChunkFrame, setLatestChunkFrame] = useState<AssembledVideoFrame | null>(null)
  const captureSnapshotRef = useRef<(() => string | null) | null>(null)

  // Wire Inspector & Console State
  const [txFramesSent, setTxFramesSent] = useState(0)
  const [parserStats, setParserStats] = useState<ParserStats>({
    framesDecoded: 0,
    crcErrors: 0,
    lengthErrors: 0,
    resyncs: 0,
  })
  const [lastTxHex, setLastTxHex] = useState('')
  const [lastRxHex, setLastRxHex] = useState('')
  const [logs, setLogs] = useState<LogEntry[]>([])
  const [blackboxRecording, setBlackboxRecording] = useState(false)
  const [blackboxCount, setBlackboxCount] = useState(0)

  // Mutable refs for 50Hz real-time transmit loop without React render lag
  const transportRef = useRef<DroneTransport | null>(null)
  const simRef = useRef<SimulatorTransport | null>(null)
  const parserRef = useRef(new AeroLinkParser())
  const videoReassemblerRef = useRef(new VideoFrameReassembler())
  const seqRef = useRef(0)
  const logIdRef = useRef(1)
  const alertTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null)
  const blackboxRecordsRef = useRef<BlackboxRecord[]>([])
  const blackboxRecordingRef = useRef(false)
  const latestRttRef = useRef(18)

  const computedRc = useMemo(
    () => computeSixChannels(sticks, rcConfig, armed, flightMode, emergencyKill),
    [sticks, rcConfig, armed, flightMode, emergencyKill],
  )

  const liveRcStateRef = useRef({
    channels: computedRc.channels,
    armed,
    emergencyKill,
    flightMode,
    txPowerLevel,
    buzzerOn,
    videoEnabled: true,
    connectionState,
  })
  useEffect(() => {
    liveRcStateRef.current = {
      channels: computedRc.channels,
      armed,
      emergencyKill,
      flightMode,
      txPowerLevel,
      buzzerOn,
      videoEnabled: videoSource !== 'uvc',
      connectionState,
    }
  }, [
    computedRc.channels,
    armed,
    emergencyKill,
    flightMode,
    txPowerLevel,
    buzzerOn,
    videoSource,
    connectionState,
  ])

  useEffect(() => {
    blackboxRecordingRef.current = blackboxRecording
    latestRttRef.current = rttMs
  }, [blackboxRecording, rttMs])

  const pushLog = useCallback((level: 'info' | 'warn' | 'error', message: string) => {
    const id = logIdRef.current++
    setLogs((prev) => [{ id, time: nowTimeStr(), level, message }, ...prev].slice(0, 60))
  }, [])

  const showTransientAlert = useCallback((msg: string, durationMs = 3500) => {
    setAlertMessage(msg)
    if (alertTimerRef.current) clearTimeout(alertTimerRef.current)
    alertTimerRef.current = setTimeout(() => setAlertMessage(null), durationMs)
  }, [])

  // Handle incoming binary bytes from ANY transport via single AERO-LINK v1 parser
  const handleIncomingBytes = useCallback(
    (chunk: Uint8Array) => {
      setLastRxHex(bytesToHex(chunk.slice(0, 32)))
      const frames = parserRef.current.push(chunk)
      setParserStats({ ...parserRef.current.stats })

      for (const frame of frames) {
        if (frame.msgType === MSG_TYPE.TELEMETRY) {
          try {
            const telem = decodeTelemetryPayload(frame.payload)
            setTelemetry(telem)
            let measuredRtt = latestRttRef.current
            const nowMs = Date.now() >>> 0
            if (telem.echoTimestampMs > 0) {
              const delta = (nowMs - telem.echoTimestampMs) >>> 0
              if (delta < 2000) {
                measuredRtt = Math.max(4, delta)
                setRttMs(measuredRtt)
              }
            }
            if (blackboxRecordingRef.current) {
              const rec = createBlackboxRecord(
                telem,
                liveRcStateRef.current.channels,
                measuredRtt,
              )
              blackboxRecordsRef.current.push(rec)
              if (blackboxRecordsRef.current.length > 6000) {
                blackboxRecordsRef.current.shift()
              }
              setBlackboxCount(blackboxRecordsRef.current.length)
            }
            setHistory((prev) =>
              [...prev, { lq: telem.linkQualityPct, rxVbatV: telem.rxVbatMv / 1000 }].slice(-40),
            )
            // Keep UI armed state synchronized if firmware disarms due to kill/failsafe
            const fwArmed = (telem.statusFlags & TELEM_STATUS.ARMED) !== 0
            const fwFailsafe = (telem.statusFlags & TELEM_STATUS.FAILSAFE) !== 0
            if (fwFailsafe && !fwArmed) {
              setArmed(false)
            }
          } catch {
            pushLog('warn', 'Gói TELEMETRY sai độ dài')
          }
        } else if (frame.msgType === MSG_TYPE.VIDEO_CHUNK) {
          try {
            const vc = decodeVideoChunkPayload(frame.payload)
            const assembled = videoReassemblerRef.current.pushChunk(vc)
            if (assembled) {
              setLatestChunkFrame(assembled)
            }
          } catch {
            pushLog('warn', 'Gói VIDEO_CHUNK không hợp lệ')
          }
        } else if (frame.msgType === MSG_TYPE.HEARTBEAT_PONG) {
          try {
            const cap = decodeJsonPayload<HeartbeatCapabilities>(frame.payload)
            setCapabilities(cap)
          } catch {
            pushLog('warn', 'HEARTBEAT_PONG JSON không hợp lệ')
          }
        } else if (frame.msgType === MSG_TYPE.CONFIG_ACK) {
          try {
            const ack = decodeJsonPayload<Record<string, unknown>>(frame.payload)
            pushLog('info', `CONFIG_ACK: ${JSON.stringify(ack)}`)
          } catch {
            pushLog('info', 'CONFIG_ACK nhận thành công')
          }
        } else if (frame.msgType === MSG_TYPE.LOG_TEXT) {
          pushLog('info', decodeTextPayload(frame.payload))
        }
      }
    },
    [pushLog],
  )

  const connectTransport = useCallback(
    async (kind: TransportKind, overrideWsUrl?: string) => {
      if (transportRef.current) {
        await transportRef.current.disconnect()
        transportRef.current = null
      }
      simRef.current = null
      parserRef.current.reset()
      videoReassemblerRef.current.clear()
      setTransportKind(kind)

      const callbacks = {
        onData: handleIncomingBytes,
        onStateChange: (state: ConnectionState, detail?: string) => {
          setConnectionState(state)
          if (detail) setConnectionDetail(detail)
        },
        onLog: pushLog,
      }

      let nextTransport: DroneTransport
      if (kind === 'simulator') {
        const sim = new SimulatorTransport(callbacks, (snap) => {
          setSimDrone(snap.drone)
          setRfMetrics(snap.rf)
          setRfEnv(snap.rfEnv)
          setForcedSignalLoss(snap.forcedSignalLoss)
          setDistanceOverrideM(snap.distanceOverrideM)
        })
        simRef.current = sim
        nextTransport = sim
      } else if (kind === 'webusb') {
        nextTransport = new WebUsbTransport(callbacks, baudRate)
      } else if (kind === 'webserial') {
        nextTransport = new WebSerialTransport(callbacks, baudRate)
      } else if (kind === 'ble') {
        nextTransport = new WebBluetoothTransport(callbacks)
      } else {
        nextTransport = new WebSocketTransport(callbacks, overrideWsUrl ?? wsUrl)
      }

      transportRef.current = nextTransport
      try {
        await nextTransport.connect()
        // Send initial HEARTBEAT_PING to discover hardware capabilities
        const ping = encodeFrame(MSG_TYPE.HEARTBEAT_PING, seqRef.current++ & 0xff, new Uint8Array(0))
        await nextTransport.send(ping)
      } catch (err) {
        const msg = err instanceof Error ? err.message : String(err)
        showTransientAlert(msg, 4500)
      }
    },
    [baudRate, wsUrl, handleIncomingBytes, pushLog, showTransientAlert],
  )

  const disconnectTransport = useCallback(async () => {
    setArmed(false)
    if (transportRef.current) {
      await transportRef.current.disconnect()
      transportRef.current = null
      simRef.current = null
    }
  }, [])

  // Auto-boot into closed-loop Digital Twin Simulator on initial load
  useEffect(() => {
    const bootTimer = setTimeout(() => {
      void connectTransport('simulator')
    }, 0)
    return () => {
      clearTimeout(bootTimer)
      void transportRef.current?.disconnect()
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  // 50Hz real binary AERO-LINK v1 RC_CONTROL transmit loop
  useEffect(() => {
    const timer = setInterval(() => {
      const tr = transportRef.current
      const st = liveRcStateRef.current
      if (!tr || st.connectionState !== 'connected') return

      let flags = 0
      if (st.armed) flags |= RC_FLAGS.ARM_REQ
      if (st.emergencyKill) flags |= RC_FLAGS.EMERGENCY_KILL
      if (st.videoEnabled) flags |= RC_FLAGS.VIDEO_EN
      if (st.flightMode === 'RTH') flags |= RC_FLAGS.RTH_REQ
      if (st.buzzerOn) flags |= RC_FLAGS.BUZZER

      const payload = encodeRcControlPayload({
        channels: st.channels,
        flags,
        txPowerLevel: st.txPowerLevel,
        timestampMs: Date.now() >>> 0,
      })
      const seq = seqRef.current++ & 0xff
      const frame = encodeFrame(MSG_TYPE.RC_CONTROL, seq, payload)

      setTxFramesSent((n) => n + 1)
      if ((seq & 0x07) === 0) {
        setLastTxHex(bytesToHex(frame))
      }

      void tr.send(frame).catch(() => undefined)
    }, 20)

    return () => clearInterval(timer)
  }, [])

  // Safe Arm / Disarm Toggle with mandatory safety interlock
  const handleToggleArm = useCallback(() => {
    if (armed) {
      setArmed(false)
      pushLog('info', 'DISARMED bởi người điều khiển')
      return
    }
    const throttleUs = computedRc.channels[2]
    const isFailsafe = (telemetry.statusFlags & TELEM_STATUS.FAILSAFE) !== 0
    const check = evaluateArmInterlock({
      throttleUs,
      emergencyKill,
      connected: connectionState === 'connected',
      linkQualityPct: telemetry.linkQualityPct,
      failsafeActive: isFailsafe,
    })
    if (!check.allowed) {
      showTransientAlert(check.reason ?? 'Không đủ điều kiện an toàn để ARM', 4000)
      pushLog('warn', `ARM INTERLOCK BLOCKED: ${check.reason}`)
      return
    }
    setArmed(true)
    pushLog('info', 'ARMED — 6CH RC Active')
  }, [
    armed,
    computedRc.channels,
    telemetry.statusFlags,
    telemetry.linkQualityPct,
    emergencyKill,
    connectionState,
    pushLog,
    showTransientAlert,
  ])

  const handleEmergencyKill = useCallback(() => {
    if (!emergencyKill) {
      setEmergencyKill(true)
      setArmed(false)
      // Force throttle axis to idle immediately
      setSticks((prev) =>
        rcConfig.stickMode === 'MODE_2'
          ? { ...prev, leftY: -1 }
          : { ...prev, rightY: -1 },
      )
      showTransientAlert('EMERGENCY KILL KÍCH HOẠT — NGẮT ĐỘNG CƠ TỨC THÌ', 5000)
      pushLog('error', 'EMERGENCY KILL ENGAGED — MOTORS CUT TO 1000µs')
    } else {
      const throttleUs = computedRc.channels[2]
      if (throttleUs > 1050) {
        showTransientAlert('Hạ cần ga về 0% trước khi mở khóa EMERGENCY KILL', 3500)
        return
      }
      setEmergencyKill(false)
      pushLog('info', 'EMERGENCY KILL CLEARED — Sẵn sàng ARM lại')
    }
  }, [emergencyKill, rcConfig.stickMode, computedRc.channels, pushLog, showTransientAlert])

  // Keyboard flight & safety shortcuts (Desktop)
  useEffect(() => {
    const pressed = new Set<string>()
    const onKeyDown = (e: KeyboardEvent) => {
      if (
        e.target instanceof HTMLInputElement ||
        e.target instanceof HTMLSelectElement ||
        e.target instanceof HTMLTextAreaElement
      ) {
        return
      }
      if (e.code === 'Escape') {
        e.preventDefault()
        handleEmergencyKill()
        return
      }
      if (e.code === 'Space') {
        e.preventDefault()
        handleToggleArm()
        return
      }
      pressed.add(e.code)
    }
    const onKeyUp = (e: KeyboardEvent) => {
      pressed.delete(e.code)
    }

    const kbLoop = setInterval(() => {
      if (pressed.size === 0) return
      setSticks((prev) => {
        let { leftX, leftY, rightX, rightY } = prev
        if (pressed.has('KeyW')) leftY = Math.min(1, leftY + 0.06)
        if (pressed.has('KeyS')) leftY = Math.max(-1, leftY - 0.06)
        leftX = pressed.has('KeyD') ? 0.65 : pressed.has('KeyA') ? -0.65 : 0
        rightY = pressed.has('ArrowUp') ? 0.65 : pressed.has('ArrowDown') ? -0.65 : 0
        rightX = pressed.has('ArrowRight') ? 0.65 : pressed.has('ArrowLeft') ? -0.65 : 0
        return { leftX, leftY, rightX, rightY }
      })
    }, 35)

    window.addEventListener('keydown', onKeyDown)
    window.addEventListener('keyup', onKeyUp)
    return () => {
      clearInterval(kbLoop)
      window.removeEventListener('keydown', onKeyDown)
      window.removeEventListener('keyup', onKeyUp)
    }
  }, [handleEmergencyKill, handleToggleArm])

  // HTML5 Gamepad API support (USB/BT controllers)
  useEffect(() => {
    const pollGamepad = setInterval(() => {
      if (typeof navigator.getGamepads !== 'function') return
      const pads = navigator.getGamepads()
      const pad = pads.find((p) => p && p.connected)
      if (!pad) {
        setGamepadName(null)
        return
      }
      setGamepadName(pad.id.slice(0, 32))
      if (pad.axes.length >= 4) {
        setSticks({
          leftX: Number(pad.axes[0].toFixed(3)),
          leftY: Number((-pad.axes[1]).toFixed(3)),
          rightX: Number(pad.axes[2].toFixed(3)),
          rightY: Number((-pad.axes[3]).toFixed(3)),
        })
      }
    }, 40)
    return () => clearInterval(pollGamepad)
  }, [])

  // Send 0x06 CONFIG_SET for VRX / Video Resolution / Battery Mode
  const sendConfigCommand = useCallback(
    async (cmd: Record<string, unknown>) => {
      const tr = transportRef.current
      if (!tr || connectionState !== 'connected') return
      const frame = encodeFrame(
        MSG_TYPE.CONFIG_SET,
        seqRef.current++ & 0xff,
        encodeJsonPayload(cmd),
      )
      await tr.send(frame).catch(() => undefined)
    },
    [connectionState],
  )

  const handleApplyVrxConfig = (
    band: 'A' | 'B' | 'E' | 'F' | 'R',
    ch: number,
    res: string,
  ) => {
    setVrxBand(band)
    setVrxChannel(ch)
    setVideoResolution(res)
    const [w, h] = res.split('x').map(Number)
    void sendConfigCommand({
      vrxBand: band,
      vrxChannel: ch,
      videoWidth: w,
      videoHeight: h,
    })
  }

  // Generate a real JPEG image, chunk it into real AERO-LINK 0x03 VIDEO_CHUNK binary frames,
  // and push through the real parser + VideoFrameReassembler to prove end-to-end binary video decoding!
  const handleSendTestVideoChunk = () => {
    const tmp = document.createElement('canvas')
    tmp.width = 320
    tmp.height = 240
    const ctx = tmp.getContext('2d')
    if (!ctx) return
    ctx.fillStyle = '#0f1c24'
    ctx.fillRect(0, 0, 320, 240)
    ctx.strokeStyle = '#38bdf8'
    ctx.lineWidth = 2
    ctx.strokeRect(10, 10, 300, 220)
    ctx.fillStyle = '#22c55e'
    ctx.font = 'bold 16px monospace'
    ctx.fillText('AERO-LINK 0x03 VIDEO_CHUNK', 28, 105)
    ctx.fillStyle = '#e2e8f0'
    ctx.font = '12px monospace'
    ctx.fillText(`320x240 JPEG · CRC-16 VERIFIED`, 42, 132)
    ctx.fillText(`TIME ${nowTimeStr()}`, 104, 156)

    const dataUrl = tmp.toDataURL('image/jpeg', 0.8)
    const b64 = dataUrl.split(',')[1]
    if (!b64) return
    const binStr = atob(b64)
    const jpegBytes = new Uint8Array(binStr.length)
    for (let i = 0; i < binStr.length; i++) {
      jpegBytes[i] = binStr.charCodeAt(i)
    }

    const chunkSize = 1800
    const chunkTotal = Math.max(1, Math.ceil(jpegBytes.length / chunkSize))
    const frameId = (Date.now() & 0xffff) || 1

    setVideoSource('serial_chunk')
    for (let idx = 0; idx < chunkTotal; idx++) {
      const slice = jpegBytes.slice(idx * chunkSize, (idx + 1) * chunkSize)
      const payload = encodeVideoChunkPayload({
        frameId,
        chunkIdx: idx,
        chunkTotal,
        codec: VIDEO_CODEC.JPEG,
        width: 320,
        height: 240,
        data: slice,
      })
      const wireFrame = encodeFrame(MSG_TYPE.VIDEO_CHUNK, seqRef.current++ & 0xff, payload)
      handleIncomingBytes(wireFrame)
    }
    pushLog(
      'info',
      `Đã giải mã thành công khung hình 0x03 VIDEO_CHUNK (${jpegBytes.length}B / ${chunkTotal} gói CRC-16)`,
    )
  }

  const triggerSafeDownload = (blob: Blob, filename: string, fallbackHref?: string) => {
    const a = document.createElement('a')
    const canObjectUrl = typeof URL !== 'undefined' && typeof URL.createObjectURL === 'function'
    if (canObjectUrl) {
      const objUrl = URL.createObjectURL(blob)
      a.href = objUrl
      a.download = filename
      a.rel = 'noopener'
      document.body.appendChild(a)
      a.click()
      document.body.removeChild(a)
      setTimeout(() => URL.revokeObjectURL(objUrl), 2500)
      return
    }
    if (fallbackHref) {
      a.href = fallbackHref
      a.download = filename
      a.click()
    }
  }

  const handleCaptureSnapshot = () => {
    const dataUrl = captureSnapshotRef.current?.()
    if (!dataUrl) {
      showTransientAlert('Chưa có khung hình FPV để chụp ảnh')
      return
    }
    const filename = `aero-link-fpv-${Date.now()}.png`
    const b64 = dataUrl.split(',')[1]
    if (b64) {
      const bin = atob(b64)
      const bytes = new Uint8Array(bin.length)
      for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i)
      triggerSafeDownload(new Blob([bytes], { type: 'image/png' }), filename, dataUrl)
    } else {
      const a = document.createElement('a')
      a.href = dataUrl
      a.download = filename
      a.click()
    }
    pushLog('info', 'Đã lưu ảnh chụp màn hình FPV')
  }

  const txBattery = evaluateBattery(telemetry.txVbatMv, batteryMode)
  const rxBattery = evaluateBattery(telemetry.rxVbatMv, batteryMode)
  const throttlePct = Math.round(((computedRc.channels[2] - 1000) / 1000) * 100)
  const distanceM =
    distanceOverrideM !== null ? distanceOverrideM : computeGroundDistanceM(simDrone)

  const isMode2 = rcConfig.stickMode === 'MODE_2'

  return (
    <div className="cockpit-shell" data-armed={armed} data-kill={emergencyKill}>
      <TopTelemetryBar
        transportKind={transportKind}
        connectionState={connectionState}
        txBattery={txBattery}
        rxBattery={rxBattery}
        rssiDbm={telemetry.rxRssiDbm}
        linkQualityPct={telemetry.linkQualityPct}
        rttMs={rttMs}
        videoFps={telemetry.videoFps}
        vrxLabel={
          videoSource === 'uvc'
            ? `UVC ${vrxBand}${vrxChannel}`
            : videoSource === 'serial_chunk'
              ? `CHUNK ${videoResolution}`
              : `2.4G CH${rf2Channel}`
        }
        flightTimeSec={simDrone.flightTimeSec}
        osdVisible={osdVisible}
        activeDrawer={activeDrawer}
        onToggleOsd={() => setOsdVisible((v) => !v)}
        onSelectDrawer={setActiveDrawer}
        onQuickReconnect={() => setActiveDrawer('hardware')}
      />

      <main className="cockpit-stage">
        <FpvViewport
          source={videoSource}
          drone={simDrone}
          rf={rfMetrics}
          latestChunkFrame={latestChunkFrame}
          uvcDeviceId={null}
          onSnapshotReady={(fn) => {
            captureSnapshotRef.current = fn
          }}
          onUvcError={(msg) => showTransientAlert(msg, 4500)}
        />

        <AvionicsOsd
          telemetry={telemetry}
          flightMode={flightMode}
          throttlePct={throttlePct}
          distanceM={distanceM}
          rttMs={rttMs}
          emergencyKill={emergencyKill}
          alertMessage={alertMessage}
          visible={osdVisible}
        />

        {/* Dual Multi-Touch Virtual Joysticks & Center Flight Controls */}
        <div className="cockpit-controls-deck">
          <VirtualJoystick
            id="joystick-left"
            labelX="YAW"
            labelY={isMode2 ? 'THR' : 'PITCH'}
            valueX={sticks.leftX}
            valueY={sticks.leftY}
            pulseXUs={computedRc.channels[3]}
            pulseYUs={isMode2 ? computedRc.channels[2] : computedRc.channels[1]}
            returnToCenterX={true}
            returnToCenterY={!isMode2}
            showZeroThrottleBtn={isMode2}
            onChange={(x, y) => setSticks((prev) => ({ ...prev, leftX: x, leftY: y }))}
          />

          <div className="center-command-bar" aria-label="Primary Flight & Auxiliary Controls">
            <div className="cmd-row">
              <button
                type="button"
                id="btn-arm-toggle"
                className={`arm-btn ${armed ? 'is-armed' : ''}`}
                onClick={handleToggleArm}
              >
                {armed ? <ShieldCheck size={16} /> : <ShieldOff size={16} />}
                <span>{armed ? 'DISARM' : 'ARM'}</span>
              </button>

              <button
                type="button"
                id="btn-emergency-kill"
                className={`kill-btn ${emergencyKill ? 'is-locked' : ''}`}
                onClick={handleEmergencyKill}
              >
                <ShieldAlert size={16} />
                <span>{emergencyKill ? 'UNLOCK KILL' : 'E-KILL'}</span>
              </button>
            </div>

            <div className="cmd-row">
              {(['STABILIZE', 'ALT_HOLD', 'RTH'] as FlightMode[]).map((mode) => (
                <button
                  key={mode}
                  type="button"
                  id={`btn-mode-${mode.toLowerCase()}`}
                  className={`mode-btn ${flightMode === mode ? 'is-active' : ''}`}
                  onClick={() => setFlightMode(mode)}
                >
                  {mode === 'STABILIZE' ? 'STAB' : mode === 'ALT_HOLD' ? 'ALT' : 'RTH'}
                </button>
              ))}
            </div>

            <div className="cmd-row cmd-row-compact">
              <select
                id="select-tx-power"
                className="power-select"
                aria-label="TX RF Power Level"
                value={txPowerLevel}
                onChange={(e) => setTxPowerLevel(Number(e.target.value))}
              >
                {TX_POWER_LEVELS.map((p) => (
                  <option key={p.id} value={p.id}>
                    RF {p.label}
                  </option>
                ))}
              </select>

              <button
                type="button"
                id="btn-buzzer"
                className={`icon-action-btn ${buzzerOn ? 'is-warn' : ''}`}
                onClick={() => setBuzzerOn((b) => !b)}
                title="Còi tìm Drone (Buzzer)"
                aria-label="Toggle Buzzer"
              >
                <Bell size={14} />
              </button>

              <button
                type="button"
                id="btn-snapshot"
                className="icon-action-btn"
                onClick={handleCaptureSnapshot}
                title="Chụp ảnh FPV"
                aria-label="Capture FPV Snapshot"
              >
                <Camera size={14} />
              </button>
            </div>
          </div>

          <VirtualJoystick
            id="joystick-right"
            labelX="ROLL"
            labelY={isMode2 ? 'PITCH' : 'THR'}
            valueX={sticks.rightX}
            valueY={sticks.rightY}
            pulseXUs={computedRc.channels[0]}
            pulseYUs={isMode2 ? computedRc.channels[1] : computedRc.channels[2]}
            returnToCenterX={true}
            returnToCenterY={isMode2}
            showZeroThrottleBtn={!isMode2}
            onChange={(x, y) => setSticks((prev) => ({ ...prev, rightX: x, rightY: y }))}
          />
        </div>

        <EngineeringDrawers
          activeDrawer={activeDrawer}
          onClose={() => setActiveDrawer('none')}
          channels={computedRc.channels}
          rcConfig={rcConfig}
          onUpdateRcConfig={(patch) => setRcConfig((prev) => ({ ...prev, ...patch }))}
          gamepadName={gamepadName}
          rfEnv={rfEnv}
          rfMetrics={rfMetrics}
          distanceOverrideM={distanceOverrideM}
          forcedSignalLoss={forcedSignalLoss}
          history={history}
          batteryMode={batteryMode}
          onUpdateRfEnv={(patch) => {
            setRfEnv((prev) => ({ ...prev, ...patch }))
            simRef.current?.updateRfEnv(patch)
          }}
          onSetDistanceOverride={(dist) => {
            setDistanceOverrideM(dist)
            simRef.current?.setDistanceOverride(dist)
          }}
          onToggleSignalLoss={() => {
            const next = !forcedSignalLoss
            setForcedSignalLoss(next)
            simRef.current?.setForcedSignalLoss(next)
          }}
          onInjectLowBattery={(target) => simRef.current?.injectLowBattery(target)}
          onChangeBatteryMode={(mode) => {
            setBatteryMode(mode)
            if (mode === '2S') simRef.current?.setBatteryCells(2, 2)
            if (mode === '3S') simRef.current?.setBatteryCells(3, 3)
            void sendConfigCommand({ batteryMode: mode })
          }}
          onResetDrone={() => {
            setArmed(false)
            setEmergencyKill(false)
            setSticks({ leftX: 0, leftY: -1, rightX: 0, rightY: 0 })
            simRef.current?.resetDrone()
          }}
          onSendTestVideoChunk={handleSendTestVideoChunk}
          blackboxRecording={blackboxRecording}
          blackboxCount={blackboxCount}
          onToggleBlackbox={() => {
            setBlackboxRecording((rec) => {
              const next = !rec
              if (next) {
                blackboxRecordsRef.current = []
                setBlackboxCount(0)
                pushLog('info', 'Bắt đầu ghi nhật ký Blackbox Telemetry (10Hz)')
              } else {
                pushLog(
                  'info',
                  `Đã dừng ghi Blackbox (${blackboxRecordsRef.current.length} mẫu sẵn sàng xuất CSV)`,
                )
              }
              return next
            })
          }}
          onExportBlackbox={() => {
            if (blackboxRecordsRef.current.length === 0) {
              showTransientAlert('Chưa có mẫu Blackbox nào — hãy bật Ghi Blackbox trước')
              return
            }
            const csv = serializeBlackboxCsv(blackboxRecordsRef.current)
            const filename = `aero-link-blackbox-${Date.now()}.csv`
            triggerSafeDownload(
              new Blob([csv], { type: 'text/csv;charset=utf-8' }),
              filename,
              `data:text/csv;charset=utf-8,${encodeURIComponent(csv)}`,
            )
            pushLog(
              'info',
              `Đã xuất ${blackboxRecordsRef.current.length} mẫu Telemetry Blackbox (.CSV)`,
            )
          }}
          transportKind={transportKind}
          connectionState={connectionState}
          connectionDetail={connectionDetail}
          baudRate={baudRate}
          wsUrl={wsUrl}
          onChangeBaudRate={setBaudRate}
          onChangeWsUrl={setWsUrl}
          onConnectTransport={(kind) => {
            void connectTransport(kind)
          }}
          onConnectWifiAp={() => {
            setWsUrl(DEFAULT_TX_WIFI_AP_WS_URL)
            void connectTransport('websocket', DEFAULT_TX_WIFI_AP_WS_URL)
          }}
          onDisconnectTransport={() => {
            void disconnectTransport()
          }}
          capabilities={capabilities}
          videoSource={videoSource}
          onChangeVideoSource={setVideoSource}
          rf2Channel={rf2Channel}
          onApplyRf2Channel={(ch) => {
            setRf2Channel(ch)
            setRfEnv((prev) => ({ ...prev, fpvFreqMhz: 2400 + ch }))
            void sendConfigCommand({ rfChannel: ch })
          }}
          vrxBand={vrxBand}
          vrxChannel={vrxChannel}
          videoResolution={videoResolution}
          onApplyVrxConfig={handleApplyVrxConfig}
          parserStats={parserStats}
          txFramesSent={txFramesSent}
          lastTxHex={lastTxHex}
          lastRxHex={lastRxHex}
          logs={logs}
        />
      </main>
    </div>
  )
}

export default App
