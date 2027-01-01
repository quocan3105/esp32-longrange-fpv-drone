import { X } from 'lucide-react'
import { BLE_NUS_UUID } from '../protocol/aeroLink'
import type { HeartbeatCapabilities, ParserStats } from '../protocol/aeroLink'
import { shapeAxis } from '../rc/rcEngine'
import type { BatteryMode, RcChannelConfig, StickMode } from '../rc/rcEngine'
import { RF_BAND_PRESETS } from '../simulator/rfLinkBudget'
import type { RfBandPresetId, RfEnvironmentConfig, RfLinkMetrics } from '../simulator/rfLinkBudget'
import type { ConnectionState, TransportKind } from '../transports/types'
import { WebBluetoothTransport } from '../transports/webBluetoothTransport'
import { WebSerialTransport } from '../transports/webSerialTransport'
import { WebUsbTransport } from '../transports/webUsbTransport'
import { DEFAULT_TX_WIFI_AP_SSID, DEFAULT_TX_WIFI_AP_WS_URL, detectClientPlatform } from '../utils/platform'
import type { FpvVideoSource } from './FpvViewport'
import type { DrawerTab } from './TopTelemetryBar'

export interface TelemetryHistorySample {
  lq: number
  rxVbatV: number
}

export interface LogEntry {
  id: number
  time: string
  level: 'info' | 'warn' | 'error'
  message: string
}

const VRX_FREQS_MHZ: Record<'A' | 'B' | 'E' | 'F' | 'R', number[]> = {
  A: [5865, 5845, 5825, 5805, 5785, 5765, 5745, 5725],
  B: [5733, 5752, 5771, 5790, 5809, 5828, 5847, 5866],
  E: [5705, 5685, 5665, 5645, 5885, 5905, 5925, 5945],
  F: [5740, 5760, 5780, 5800, 5820, 5840, 5860, 5880],
  R: [5658, 5695, 5732, 5769, 5806, 5843, 5880, 5917],
}

const CHANNEL_NAMES = [
  'CH1 Roll',
  'CH2 Pitch',
  'CH3 Throttle',
  'CH4 Yaw',
  'CH5 AUX1 (ARM)',
  'CH6 AUX2 (MODE)',
]

interface EngineeringDrawersProps {
  activeDrawer: DrawerTab
  onClose: () => void
  // Channels & Stick
  channels: [number, number, number, number, number, number]
  rcConfig: RcChannelConfig
  onUpdateRcConfig: (patch: Partial<RcChannelConfig>) => void
  gamepadName: string | null
  // RF Lab & Simulator
  rfEnv: RfEnvironmentConfig
  rfMetrics: RfLinkMetrics
  distanceOverrideM: number | null
  forcedSignalLoss: boolean
  history: TelemetryHistorySample[]
  batteryMode: BatteryMode
  onUpdateRfEnv: (patch: Partial<RfEnvironmentConfig>) => void
  onSetDistanceOverride: (dist: number | null) => void
  onToggleSignalLoss: () => void
  onInjectLowBattery: (target: 'tx' | 'rx') => void
  onChangeBatteryMode: (mode: BatteryMode) => void
  onResetDrone: () => void
  onSendTestVideoChunk: () => void
  blackboxRecording: boolean
  blackboxCount: number
  onToggleBlackbox: () => void
  onExportBlackbox: () => void
  // Hardware & Console
  transportKind: TransportKind
  connectionState: ConnectionState
  connectionDetail: string
  baudRate: number
  wsUrl: string
  onChangeBaudRate: (baud: number) => void
  onChangeWsUrl: (url: string) => void
  onConnectTransport: (kind: TransportKind) => void
  onConnectWifiAp: () => void
  onDisconnectTransport: () => void
  capabilities: HeartbeatCapabilities | null
  videoSource: FpvVideoSource
  onChangeVideoSource: (src: FpvVideoSource) => void
  rf2Channel: number
  onApplyRf2Channel: (ch: number) => void
  vrxBand: 'A' | 'B' | 'E' | 'F' | 'R'
  vrxChannel: number
  videoResolution: string
  onApplyVrxConfig: (band: 'A' | 'B' | 'E' | 'F' | 'R', ch: number, res: string) => void
  parserStats: ParserStats
  txFramesSent: number
  lastTxHex: string
  lastRxHex: string
  logs: LogEntry[]
}

export function EngineeringDrawers(props: EngineeringDrawersProps) {
  const { activeDrawer, onClose } = props
  if (activeDrawer === 'none') return null

  return (
    <aside className="eng-drawer" id={`drawer-${activeDrawer}`} data-testid={`drawer-${activeDrawer}`}>
      <div className="drawer-header">
        <h2>
          {activeDrawer === 'channels' && '6-Channel RC Monitor & Calibration'}
          {activeDrawer === 'rflab' && 'RF Link Budget & Flight Simulator Lab'}
          {activeDrawer === 'hardware' && 'Hardware Transports & AERO-LINK Console'}
        </h2>
        <button
          type="button"
          id="btn-close-drawer"
          className="drawer-close-btn"
          onClick={onClose}
          aria-label="Đóng bảng điều khiển"
        >
          <X size={16} />
        </button>
      </div>

      <div className="drawer-body">
        {activeDrawer === 'channels' && <ChannelsPanel {...props} />}
        {activeDrawer === 'rflab' && <RfLabPanel {...props} />}
        {activeDrawer === 'hardware' && <HardwarePanel {...props} />}
      </div>
    </aside>
  )
}

function ChannelsPanel({
  channels,
  rcConfig,
  onUpdateRcConfig,
  gamepadName,
}: EngineeringDrawersProps) {
  // Build SVG path for expo curve preview
  const expoPoints: string[] = []
  for (let i = -20; i <= 20; i++) {
    const raw = i / 20
    const shaped = shapeAxis(raw, rcConfig.deadzone, rcConfig.expo)
    const sx = 60 + raw * 52
    const sy = 50 - shaped * 42
    expoPoints.push(`${sx.toFixed(1)},${sy.toFixed(1)}`)
  }

  const setTrim = (idx: number, delta: number) => {
    const next: [number, number, number, number] = [...rcConfig.trims]
    next[idx] = Math.max(-100, Math.min(100, next[idx] + delta))
    onUpdateRcConfig({ trims: next })
  }

  const toggleReverse = (idx: number) => {
    const next: [boolean, boolean, boolean, boolean] = [...rcConfig.reversed]
    next[idx] = !next[idx]
    onUpdateRcConfig({ reversed: next })
  }

  return (
    <div className="drawer-sections">
      <section className="drawer-section">
        <h3>Live 6CH Pulse Width (1000–2000 µs)</h3>
        <div className="ch-list">
          {channels.map((val, idx) => {
            const pct = Math.max(0, Math.min(100, ((val - 1000) / 1000) * 100))
            return (
              <div key={CHANNEL_NAMES[idx]} className="ch-row">
                <div className="ch-row-top">
                  <span>{CHANNEL_NAMES[idx]}</span>
                  <span className="mono">{val} µs</span>
                </div>
                <div className="ch-bar-track">
                  <div className="ch-bar-center" />
                  <div className="ch-bar-fill" style={{ width: `${pct}%` }} />
                </div>
              </div>
            )
          })}
        </div>
      </section>

      <section className="drawer-section">
        <h3>Stick Mode & Response Curve</h3>
        <div className="seg-group">
          {(['MODE_2', 'MODE_1'] as StickMode[]).map((mode) => (
            <button
              key={mode}
              type="button"
              className={`seg-btn ${rcConfig.stickMode === mode ? 'is-active' : ''}`}
              onClick={() => onUpdateRcConfig({ stickMode: mode })}
            >
              {mode === 'MODE_2' ? 'Mode 2 (L: Thr/Yaw)' : 'Mode 1 (R: Thr/Roll)'}
            </button>
          ))}
        </div>

        <div className="expo-grid">
          <div className="slider-col">
            <label className="field-label">
              Deadzone <span className="mono">{Math.round(rcConfig.deadzone * 100)}%</span>
              <input
                type="range"
                min={0}
                max={20}
                step={1}
                value={Math.round(rcConfig.deadzone * 100)}
                onChange={(e) => onUpdateRcConfig({ deadzone: Number(e.target.value) / 100 })}
              />
            </label>
            <label className="field-label">
              Cubic Expo <span className="mono">{Math.round(rcConfig.expo * 100)}%</span>
              <input
                type="range"
                min={0}
                max={80}
                step={5}
                value={Math.round(rcConfig.expo * 100)}
                onChange={(e) => onUpdateRcConfig({ expo: Number(e.target.value) / 100 })}
              />
            </label>
          </div>

          <svg className="expo-svg" viewBox="0 0 120 100" aria-label="Expo Response Curve">
            <line x1="8" y1="50" x2="112" y2="50" stroke="rgba(255,255,255,0.14)" />
            <line x1="60" y1="8" x2="60" y2="92" stroke="rgba(255,255,255,0.14)" />
            <line
              x1="8"
              y1="92"
              x2="112"
              y2="8"
              stroke="rgba(255,255,255,0.12)"
              strokeDasharray="3 3"
            />
            <polyline
              points={expoPoints.join(' ')}
              fill="none"
              stroke="#38bdf8"
              strokeWidth="2"
            />
          </svg>
        </div>
      </section>

      <section className="drawer-section">
        <div className="section-head-row">
          <h3>Channel Trims & Reverse</h3>
          <button
            type="button"
            className="mini-btn"
            onClick={() => onUpdateRcConfig({ trims: [0, 0, 0, 0] })}
          >
            Reset Trims
          </button>
        </div>
        <div className="trim-grid">
          {['Roll', 'Pitch', 'Throttle', 'Yaw'].map((axisName, idx) => (
            <div key={axisName} className="trim-row">
              <span>{axisName}</span>
              <div className="trim-controls">
                <button type="button" className="mini-btn" onClick={() => setTrim(idx, -5)}>
                  -5
                </button>
                <span className="mono trim-val">
                  {rcConfig.trims[idx] >= 0 ? `+${rcConfig.trims[idx]}` : rcConfig.trims[idx]}
                </span>
                <button type="button" className="mini-btn" onClick={() => setTrim(idx, 5)}>
                  +5
                </button>
                <button
                  type="button"
                  className={`mini-btn ${rcConfig.reversed[idx] ? 'is-warn' : ''}`}
                  onClick={() => toggleReverse(idx)}
                >
                  {rcConfig.reversed[idx] ? 'REV' : 'NORM'}
                </button>
              </div>
            </div>
          ))}
        </div>
      </section>

      <section className="drawer-section">
        <h3>External Input (Gamepad & Keyboard)</h3>
        <div className="kv-line">
          <span>USB/BT Gamepad</span>
          <span className="mono">{gamepadName ?? 'Chưa cắm tay cầm'}</span>
        </div>
        <p className="hint-text">
          Phím tắt Desktop: <code>W/S</code> Ga · <code>A/D</code> Yaw · <code>↑/↓</code> Pitch ·{' '}
          <code>←/→</code> Roll · <code>Space</code> ARM · <code>Esc</code> EMERGENCY KILL
        </p>
      </section>
    </div>
  )
}

function RfLabPanel({
  rfEnv,
  rfMetrics,
  distanceOverrideM,
  forcedSignalLoss,
  history,
  batteryMode,
  onUpdateRfEnv,
  onSetDistanceOverride,
  onToggleSignalLoss,
  onInjectLowBattery,
  onChangeBatteryMode,
  onResetDrone,
  onSendTestVideoChunk,
  blackboxRecording,
  blackboxCount,
  onToggleBlackbox,
  onExportBlackbox,
}: EngineeringDrawersProps) {
  const preset = RF_BAND_PRESETS[rfEnv.presetId]

  const lqPoints = history
    .map((s, i) => {
      const x = history.length > 1 ? (i / (history.length - 1)) * 240 : 0
      const y = 56 - (s.lq / 100) * 48
      return `${x.toFixed(1)},${y.toFixed(1)}`
    })
    .join(' ')

  return (
    <div className="drawer-sections">
      <section className="drawer-section">
        <h3>RF1 Control Module Preset (Friis Physics)</h3>
        <select
          id="select-rf-preset"
          className="field-select"
          value={rfEnv.presetId}
          onChange={(e) => {
            const nextId = e.target.value as RfBandPresetId
            onUpdateRfEnv({
              presetId: nextId,
              txPowerDbm: RF_BAND_PRESETS[nextId].maxTxPowerDbm,
            })
          }}
        >
          {Object.values(RF_BAND_PRESETS).map((p) => (
            <option key={p.id} value={p.id}>
              {p.name}
            </option>
          ))}
        </select>
        <p className="hint-text">{preset.notes}</p>

        <label className="field-label">
          <span>
            Khoảng cách thử nghiệm{' '}
            <strong className="mono">
              {distanceOverrideM === null
                ? `Live (${Math.round(rfMetrics.distanceM)}m)`
                : `${distanceOverrideM}m`}
            </strong>
          </span>
          <input
            id="slider-sim-distance"
            type="range"
            min={0}
            max={15000}
            step={50}
            value={distanceOverrideM ?? Math.round(rfMetrics.distanceM)}
            onChange={(e) => {
              const v = Number(e.target.value)
              onSetDistanceOverride(v === 0 ? null : v)
            }}
          />
        </label>

        <div className="two-col-sliders">
          <label className="field-label">
            TX Ant Gain <span className="mono">{rfEnv.txAntennaGainDbi.toFixed(1)} dBi</span>
            <input
              type="range"
              min={2}
              max={14}
              step={0.5}
              value={rfEnv.txAntennaGainDbi}
              onChange={(e) => onUpdateRfEnv({ txAntennaGainDbi: Number(e.target.value) })}
            />
          </label>
          <label className="field-label">
            Obstacle Loss <span className="mono">{rfEnv.obstacleLossDb} dB</span>
            <input
              type="range"
              min={0}
              max={30}
              step={1}
              value={rfEnv.obstacleLossDb}
              onChange={(e) => onUpdateRfEnv({ obstacleLossDb: Number(e.target.value) })}
            />
          </label>
        </div>

        <div className="rf-metrics-grid">
          <div className="rf-stat">
            <span>FSPL ({preset.freqMhz}MHz)</span>
            <strong className="mono">{rfMetrics.fsplDb.toFixed(1)} dB</strong>
          </div>
          <div className="rf-stat">
            <span>Link Margin</span>
            <strong className="mono">{rfMetrics.linkMarginDb.toFixed(1)} dB</strong>
          </div>
          <div className="rf-stat">
            <span>RX RSSI / SNR</span>
            <strong className="mono">
              {rfMetrics.rxRssiDbm} dBm / {rfMetrics.snrDb} dB
            </strong>
          </div>
          <div className="rf-stat">
            <span>RF2 FPV ({(rfEnv.fpvFreqMhz / 1000).toFixed(1)}G)</span>
            <strong className="mono">
              {rfMetrics.fpvRssiDbm} dBm · {rfMetrics.fpvFps} FPS
            </strong>
          </div>
        </div>
      </section>

      <section className="drawer-section">
        <h3>Live Link Quality Trend (%)</h3>
        <svg className="spark-svg" viewBox="0 0 240 60" aria-label="Link Quality Chart">
          <line x1="0" y1="32" x2="240" y2="32" stroke="rgba(255,255,255,0.08)" />
          {lqPoints && (
            <polyline points={lqPoints} fill="none" stroke="#22c55e" strokeWidth="1.8" />
          )}
        </svg>
      </section>

      <section className="drawer-section">
        <h3>Safety & Fault Injection (QA Verification)</h3>
        <div className="seg-group">
          {(['auto', '2S', '3S'] as BatteryMode[]).map((m) => (
            <button
              key={m}
              type="button"
              className={`seg-btn ${batteryMode === m ? 'is-active' : ''}`}
              onClick={() => onChangeBatteryMode(m)}
            >
              Pin {m.toUpperCase()}
            </button>
          ))}
        </div>

        <div className="action-btn-grid">
          <button
            type="button"
            id="btn-inject-failsafe"
            className={`panel-btn ${forcedSignalLoss ? 'btn-danger' : ''}`}
            onClick={onToggleSignalLoss}
          >
            {forcedSignalLoss ? 'Khôi phục sóng RF' : 'Giả lập mất sóng (Failsafe)'}
          </button>
          <button
            type="button"
            id="btn-inject-rx-lowbat"
            className="panel-btn"
            onClick={() => onInjectLowBattery('rx')}
          >
            Bơm pin yếu RX
          </button>
          <button
            type="button"
            id="btn-inject-tx-lowbat"
            className="panel-btn"
            onClick={() => onInjectLowBattery('tx')}
          >
            Bơm pin yếu TX
          </button>
          <button
            type="button"
            id="btn-reset-sim"
            className="panel-btn"
            onClick={onResetDrone}
          >
            Reset Drone về Pad
          </button>
          <button
            type="button"
            id="btn-test-video-chunk"
            className="panel-btn"
            onClick={onSendTestVideoChunk}
          >
            Test gói 0x03 VIDEO_CHUNK
          </button>
          <button
            type="button"
            id="btn-toggle-blackbox"
            className={`panel-btn ${blackboxRecording ? 'btn-danger' : ''}`}
            onClick={onToggleBlackbox}
          >
            {blackboxRecording
              ? `Dừng ghi Blackbox (${blackboxCount} mẫu)`
              : `Ghi Blackbox Telemetry (${blackboxCount} mẫu)`}
          </button>
          <button
            type="button"
            id="btn-export-blackbox"
            className="panel-btn"
            onClick={onExportBlackbox}
          >
            Xuất file Blackbox (.CSV)
          </button>
        </div>
      </section>
    </div>
  )
}

function HardwarePanel({
  transportKind,
  connectionState,
  connectionDetail,
  baudRate,
  wsUrl,
  onChangeBaudRate,
  onChangeWsUrl,
  onConnectTransport,
  onConnectWifiAp,
  onDisconnectTransport,
  capabilities,
  videoSource,
  onChangeVideoSource,
  rf2Channel,
  onApplyRf2Channel,
  vrxBand,
  vrxChannel,
  videoResolution,
  onApplyVrxConfig,
  parserStats,
  txFramesSent,
  lastTxHex,
  lastRxHex,
  logs,
}: EngineeringDrawersProps) {
  const usbSupported = WebUsbTransport.isSupported()
  const serialSupported = WebSerialTransport.isSupported()
  const bleSupported = WebBluetoothTransport.isSupported()
  const platform = detectClientPlatform()

  const activeFreqMhz = VRX_FREQS_MHZ[vrxBand][vrxChannel - 1] ?? 5806

  return (
    <div className="drawer-sections">
      <section className="drawer-section">
        <h3>Transport Connection (ESP32-S3 TX ↔ Phone)</h3>
        <div className="conn-summary">
          <span className={`dot dot-${connectionState}`} />
          <span className="mono">{connectionDetail || connectionState}</span>
          {connectionState === 'connected' && (
            <button type="button" className="mini-btn is-warn" onClick={onDisconnectTransport}>
              Ngắt
            </button>
          )}
        </div>

        <div className="ios-compat-box" data-testid="platform-compat-box">
          <div className="ios-compat-title">
            {platform.isIOS
              ? 'iPhone / iOS Safari Mode'
              : platform.isAndroid
                ? 'Android Chrome Mode'
                : 'Desktop Browser Mode'}
          </div>
          <p className="hint-text" style={{ marginTop: 4 }}>
            {platform.summaryVi}
          </p>
          <p className="hint-text" style={{ marginTop: 4 }}>
            <strong>iPhone 12 Pro:</strong> Kết nối Wi-Fi <code>{DEFAULT_TX_WIFI_AP_SSID}</code> (Ch 1, 2412 MHz — cách RF2 Ch 108 tới 96 MHz) rồi bấm nút Wi-Fi SoftAP bên dưới (hoặc dùng app <code>Bluefy</code> cho BLE GATT).
          </p>
        </div>

        <div className="two-col-sliders">
          <label className="field-label">
            USB-C Baudrate
            <select
              className="field-select"
              value={baudRate}
              onChange={(e) => onChangeBaudRate(Number(e.target.value))}
            >
              <option value={115200}>115200 bps</option>
              <option value={460800}>460800 bps</option>
              <option value={921600}>921600 bps (CP2102N/CH340)</option>
              <option value={2000000}>2000000 bps (ESP32-S3 CDC)</option>
            </select>
          </label>
          <label className="field-label">
            Wi-Fi SoftAP / WS HIL URL
            <input
              type="text"
              className="field-input mono"
              value={wsUrl}
              onChange={(e) => onChangeWsUrl(e.target.value)}
            />
          </label>
        </div>

        <div className="transport-btn-list">
          <button
            type="button"
            id="btn-connect-sim"
            className={`panel-btn ${transportKind === 'simulator' && connectionState === 'connected' ? 'is-selected' : ''}`}
            onClick={() => onConnectTransport('simulator')}
          >
            Digital Twin Simulator (50Hz)
          </button>
          <button
            type="button"
            id="btn-connect-iphone-wifi"
            className={`panel-btn ${transportKind === 'websocket' && wsUrl === DEFAULT_TX_WIFI_AP_WS_URL && connectionState === 'connected' ? 'is-selected' : ''}`}
            onClick={onConnectWifiAp}
          >
            iPhone / Safari Wi-Fi SoftAP ({DEFAULT_TX_WIFI_AP_SSID} · 192.168.4.1:81)
          </button>
          <button
            type="button"
            id="btn-connect-webusb"
            className={`panel-btn ${transportKind === 'webusb' && connectionState === 'connected' ? 'is-selected' : ''}`}
            onClick={() => onConnectTransport('webusb')}
          >
            USB-C OTG WebUSB {usbSupported ? '(Sẵn sàng)' : '(Android Chrome only)'}
          </button>
          <button
            type="button"
            id="btn-connect-webserial"
            className={`panel-btn ${transportKind === 'webserial' && connectionState === 'connected' ? 'is-selected' : ''}`}
            onClick={() => onConnectTransport('webserial')}
          >
            USB-C WebSerial {serialSupported ? '(Sẵn sàng)' : '(Desktop Only)'}
          </button>
          <button
            type="button"
            id="btn-connect-ble"
            className={`panel-btn ${transportKind === 'ble' && connectionState === 'connected' ? 'is-selected' : ''}`}
            onClick={() => onConnectTransport('ble')}
          >
            Bluetooth BLE GATT {bleSupported ? '(NUS Sẵn sàng)' : '(iPhone dùng app Bluefy)'}
          </button>
          <button
            type="button"
            id="btn-connect-ws"
            className={`panel-btn ${transportKind === 'websocket' && wsUrl !== DEFAULT_TX_WIFI_AP_WS_URL && connectionState === 'connected' ? 'is-selected' : ''}`}
            onClick={() => onConnectTransport('websocket')}
          >
            Custom WebSocket HIL Bridge
          </button>
        </div>

        <p className="hint-text">
          BLE GATT Service: <code>{BLE_NUS_UUID.SERVICE}</code> · Prefix:{' '}
          <code>{BLE_NUS_UUID.DEVICE_PREFIX}*</code>
        </p>
      </section>

      <section className="drawer-section">
        <h3>FPV Video Pipeline & RF2 / VRX Config (0x06)</h3>
        <div className="seg-group">
          {(
            [
              ['simulator', 'Sim Cam'],
              ['serial_chunk', '0x03 Chunk'],
              ['uvc', 'USB UVC'],
            ] as Array<[FpvVideoSource, string]>
          ).map(([src, title]) => (
            <button
              key={src}
              type="button"
              className={`seg-btn ${videoSource === src ? 'is-active' : ''}`}
              onClick={() => onChangeVideoSource(src)}
            >
              {title}
            </button>
          ))}
        </div>

        <label className="field-label">
          <span>
            RF2 2.4GHz (E01-ML01SP4) Channel{' '}
            <strong className="mono">
              CH {rf2Channel} ({2400 + rf2Channel} MHz)
            </strong>
          </span>
          <input
            id="slider-rf2-channel"
            type="range"
            min={0}
            max={125}
            step={1}
            value={rf2Channel}
            onChange={(e) => onApplyRf2Channel(Number(e.target.value))}
          />
        </label>

        <div className="vrx-row">
          <select
            className="field-select"
            aria-label="VRX Band"
            value={vrxBand}
            onChange={(e) =>
              onApplyVrxConfig(
                e.target.value as 'A' | 'B' | 'E' | 'F' | 'R',
                vrxChannel,
                videoResolution,
              )
            }
          >
            {(['R', 'F', 'A', 'B', 'E'] as const).map((b) => (
              <option key={b} value={b}>
                Band {b}
              </option>
            ))}
          </select>
          <select
            className="field-select"
            aria-label="VRX Channel"
            value={vrxChannel}
            onChange={(e) => onApplyVrxConfig(vrxBand, Number(e.target.value), videoResolution)}
          >
            {[1, 2, 3, 4, 5, 6, 7, 8].map((ch) => (
              <option key={ch} value={ch}>
                CH{ch} ({VRX_FREQS_MHZ[vrxBand][ch - 1]} MHz)
              </option>
            ))}
          </select>
          <select
            className="field-select"
            aria-label="Digital Video Resolution"
            value={videoResolution}
            onChange={(e) => onApplyVrxConfig(vrxBand, vrxChannel, e.target.value)}
          >
            <option value="160x120">160x120</option>
            <option value="320x240">320x240</option>
            <option value="640x480">640x480</option>
          </select>
        </div>
        <div className="kv-line">
          <span>Active Secondary 5.8G UVC VRX</span>
          <span className="mono">
            {vrxBand}
            {vrxChannel} · {activeFreqMhz} MHz
          </span>
        </div>
      </section>

      {capabilities && (
        <section className="drawer-section">
          <h3>Hardware Handshake (0x05 PONG)</h3>
          <div className="kv-line">
            <span>MCU / FW</span>
            <span className="mono">
              {String(capabilities.mcu ?? '—')} · v{String(capabilities.fw ?? '—')}
            </span>
          </div>
          <div className="kv-line">
            <span>RF1 / RF2</span>
            <span className="mono">
              {String(capabilities.rf1 ?? '—')} / {String(capabilities.rf2 ?? '—')}
            </span>
          </div>
          <div className="kv-line">
            <span>PCB TX / RX</span>
            <span className="mono">
              {String(capabilities.pcbTxMm ?? '—')}mm · {String(capabilities.pcbRxMm ?? '—')}mm
            </span>
          </div>
        </section>
      )}

      <section className="drawer-section">
        <h3>AERO-LINK v1 Wire Inspector</h3>
        <div className="rf-metrics-grid">
          <div className="rf-stat">
            <span>TX Frames</span>
            <strong className="mono">{txFramesSent}</strong>
          </div>
          <div className="rf-stat">
            <span>RX Decoded</span>
            <strong className="mono">{parserStats.framesDecoded}</strong>
          </div>
          <div className="rf-stat">
            <span>CRC Errors</span>
            <strong className="mono">{parserStats.crcErrors}</strong>
          </div>
          <div className="rf-stat">
            <span>Resyncs</span>
            <strong className="mono">{parserStats.resyncs}</strong>
          </div>
        </div>
        <div className="hex-dump">
          <div>
            <span>TX:</span> <code>{lastTxHex || '—'}</code>
          </div>
          <div>
            <span>RX:</span> <code>{lastRxHex || '—'}</code>
          </div>
        </div>
        <div className="console-log" role="log" aria-label="Diagnostic Console">
          {logs.map((entry) => (
            <div key={entry.id} className={`log-line log-${entry.level}`}>
              <span className="log-ts">{entry.time}</span>
              <span>{entry.message}</span>
            </div>
          ))}
        </div>
      </section>
    </div>
  )
}
