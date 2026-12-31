import {
  Activity,
  Battery,
  Camera,
  Eye,
  EyeOff,
  Radio,
  Sliders,
  Terminal,
  Usb,
} from 'lucide-react'
import type { BatteryEvaluation } from '../rc/rcEngine'
import type { ConnectionState, TransportKind } from '../transports/types'

export type DrawerTab = 'none' | 'channels' | 'rflab' | 'hardware'

interface TopTelemetryBarProps {
  transportKind: TransportKind
  connectionState: ConnectionState
  txBattery: BatteryEvaluation
  rxBattery: BatteryEvaluation
  rssiDbm: number
  linkQualityPct: number
  rttMs: number
  videoFps: number
  vrxLabel: string
  flightTimeSec: number
  osdVisible: boolean
  activeDrawer: DrawerTab
  onToggleOsd: () => void
  onSelectDrawer: (tab: DrawerTab) => void
  onQuickReconnect: () => void
}

function formatFlightTime(sec: number): string {
  const total = Math.max(0, Math.floor(sec))
  const m = Math.floor(total / 60)
  const s = total % 60
  return `${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`
}

const TRANSPORT_SHORT: Record<TransportKind, string> = {
  simulator: 'SIM TWIN',
  webusb: 'USB-C OTG',
  webserial: 'USB SERIAL',
  ble: 'BLE GATT',
  websocket: 'WS HIL',
}

export function TopTelemetryBar({
  transportKind,
  connectionState,
  txBattery,
  rxBattery,
  rssiDbm,
  linkQualityPct,
  rttMs,
  videoFps,
  vrxLabel,
  flightTimeSec,
  osdVisible,
  activeDrawer,
  onToggleOsd,
  onSelectDrawer,
  onQuickReconnect,
}: TopTelemetryBarProps) {
  const rfSeverity =
    linkQualityPct >= 70 ? 'ok' : linkQualityPct >= 30 ? 'warn' : 'critical'

  return (
    <header className="top-bar" id="top-telemetry-bar">
      <div className="top-bar-brand">
        <h1 className="brand-title">AERO-LINK GCS</h1>
        <button
          type="button"
          id="btn-connection-pill"
          className={`conn-pill conn-${connectionState}`}
          onClick={onQuickReconnect}
          title="Nhấn để mở cài đặt kết nối hoặc kết nối lại"
        >
          <Usb size={13} />
          <span>{TRANSPORT_SHORT[transportKind]}</span>
          <span className="conn-state-text">
            {connectionState === 'connected'
              ? 'LIVE'
              : connectionState === 'connecting'
                ? 'SYNC'
                : 'OFF'}
          </span>
        </button>
      </div>

      <div className="top-bar-metrics" aria-label="Telemetry Summary">
        <div
          className={`metric-cell sev-${txBattery.severity}`}
          title={`TX LiPo ${txBattery.cells}S (${txBattery.perCellV.toFixed(2)}V/cell)`}
          data-testid="metric-tx-bat"
        >
          <Battery size={14} />
          <span className="metric-key">TX</span>
          <span className="metric-val">
            {txBattery.voltageV.toFixed(2)}V
          </span>
          <span className="metric-meta">{txBattery.cells}S</span>
        </div>

        <div
          className={`metric-cell sev-${rxBattery.severity}`}
          title={`Drone RX LiPo ${rxBattery.cells}S (${rxBattery.perCellV.toFixed(2)}V/cell)`}
          data-testid="metric-rx-bat"
        >
          <Battery size={14} />
          <span className="metric-key">RX</span>
          <span className="metric-val">
            {rxBattery.voltageV.toFixed(2)}V
          </span>
          <span className="metric-meta">{rxBattery.cells}S</span>
        </div>

        <div className={`metric-cell sev-${rfSeverity}`} data-testid="metric-rf-link">
          <Radio size={14} />
          <span className="metric-val">{rssiDbm}dBm</span>
          <span className="metric-meta">LQ {linkQualityPct}%</span>
          <span className="metric-meta hide-md">{rttMs}ms</span>
        </div>

        <div className="metric-cell hide-md" data-testid="metric-fpv">
          <Camera size={14} />
          <span className="metric-val">{videoFps} FPS</span>
          <span className="metric-meta">{vrxLabel}</span>
        </div>

        <div className="metric-cell hide-md" data-testid="metric-timer">
          <span className="metric-key">FLT</span>
          <span className="metric-val">{formatFlightTime(flightTimeSec)}</span>
        </div>
      </div>

      <nav className="top-bar-actions" aria-label="Cockpit Tools">
        <button
          type="button"
          id="btn-toggle-osd"
          className={`tool-btn ${osdVisible ? 'is-active' : ''}`}
          onClick={onToggleOsd}
          title="Bật / Tắt OSD Avionics"
        >
          {osdVisible ? <Eye size={15} /> : <EyeOff size={15} />}
          <span className="tool-label">OSD</span>
        </button>

        <button
          type="button"
          id="btn-drawer-channels"
          className={`tool-btn ${activeDrawer === 'channels' ? 'is-active' : ''}`}
          onClick={() => onSelectDrawer(activeDrawer === 'channels' ? 'none' : 'channels')}
        >
          <Sliders size={15} />
          <span className="tool-label">6CH</span>
        </button>

        <button
          type="button"
          id="btn-drawer-rflab"
          className={`tool-btn ${activeDrawer === 'rflab' ? 'is-active' : ''}`}
          onClick={() => onSelectDrawer(activeDrawer === 'rflab' ? 'none' : 'rflab')}
        >
          <Activity size={15} />
          <span className="tool-label">RF Lab</span>
        </button>

        <button
          type="button"
          id="btn-drawer-hardware"
          className={`tool-btn ${activeDrawer === 'hardware' ? 'is-active' : ''}`}
          onClick={() => onSelectDrawer(activeDrawer === 'hardware' ? 'none' : 'hardware')}
        >
          <Terminal size={15} />
          <span className="tool-label">HW & Log</span>
        </button>
      </nav>
    </header>
  )
}
