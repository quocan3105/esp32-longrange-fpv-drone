import type { TelemetryPayload } from '../protocol/aeroLink'
import { TELEM_STATUS } from '../protocol/aeroLink'
import type { FlightMode } from '../rc/rcEngine'

interface AvionicsOsdProps {
  telemetry: TelemetryPayload
  flightMode: FlightMode
  throttlePct: number
  distanceM: number
  rttMs: number
  emergencyKill: boolean
  alertMessage: string | null
  visible: boolean
}

const COMPASS_LABELS: Record<number, string> = {
  0: 'N',
  45: 'NE',
  90: 'E',
  135: 'SE',
  180: 'S',
  225: 'SW',
  270: 'W',
  315: 'NW',
}

export function AvionicsOsd({
  telemetry,
  flightMode,
  throttlePct,
  distanceM,
  rttMs,
  emergencyKill,
  alertMessage,
  visible,
}: AvionicsOsdProps) {
  if (!visible) return null

  const rollDeg = telemetry.rollDegX10 / 10
  const pitchDeg = telemetry.pitchDegX10 / 10
  const yawDeg = Math.round(telemetry.yawDegX10 / 10) % 360
  const altM = telemetry.altitudeCm / 100
  const speedMs = telemetry.speedCms / 100
  const snrDb = telemetry.snrDbX4 / 4

  const isArmed = (telemetry.statusFlags & TELEM_STATUS.ARMED) !== 0
  const isFailsafe = (telemetry.statusFlags & TELEM_STATUS.FAILSAFE) !== 0
  const isLowTx = (telemetry.statusFlags & TELEM_STATUS.LOW_BAT_TX) !== 0
  const isLowRx = (telemetry.statusFlags & TELEM_STATUS.LOW_BAT_RX) !== 0

  // Pitch ladder ticks every 10 degrees (-30..+30)
  const pitchMarks = [-30, -20, -10, 0, 10, 20, 30]
  // Compass ticks around current heading (-45..+45 in 15 deg steps)
  const compassTicks: Array<{ deg: number; offsetPx: number; label: string }> = []
  const baseDeg = Math.floor(yawDeg / 15) * 15
  for (let delta = -60; delta <= 60; delta += 15) {
    const raw = (baseDeg + delta + 360) % 360
    let diff = raw - yawDeg
    if (diff > 180) diff -= 360
    if (diff < -180) diff += 360
    if (Math.abs(diff) <= 55) {
      compassTicks.push({
        deg: raw,
        offsetPx: diff * 2.2,
        label: COMPASS_LABELS[raw] ?? String(raw).padStart(3, '0'),
      })
    }
  }

  let statusLabel = 'DISARMED'
  let statusClass = 'osd-badge-idle'
  if (emergencyKill) {
    statusLabel = 'EMERGENCY KILL LOCKED'
    statusClass = 'osd-badge-critical'
  } else if (isFailsafe) {
    statusLabel = 'FAILSAFE ACTIVE'
    statusClass = 'osd-badge-critical'
  } else if (isArmed) {
    statusLabel = `ARMED · ${flightMode.replace('_', '-')}`
    statusClass = 'osd-badge-armed'
  }

  return (
    <div className="osd-layer" aria-hidden="true">
      {/* Top Compass Tape */}
      <div className="osd-compass">
        <div className="osd-compass-ticks">
          {compassTicks.map((t) => (
            <div
              key={t.deg}
              className="osd-compass-tick"
              style={{ transform: `translateX(${t.offsetPx}px)` }}
            >
              <span>{t.label}</span>
              <i />
            </div>
          ))}
        </div>
        <div className="osd-compass-box">{String(yawDeg).padStart(3, '0')}°</div>
      </div>

      {/* Central SVG Artificial Horizon & Pitch Ladder */}
      <svg className="osd-horizon-svg" viewBox="-160 -110 320 220">
        <defs>
          <clipPath id="osd-horizon-clip">
            <rect x="-120" y="-85" width="240" height="170" />
          </clipPath>
        </defs>

        <g clipPath="url(#osd-horizon-clip)">
          <g transform={`rotate(${-rollDeg}) translate(0, ${pitchDeg * 2.4})`}>
            {pitchMarks.map((deg) => {
              const y = -deg * 2.4
              const isZero = deg === 0
              const halfW = isZero ? 72 : 34
              const gap = 16
              return (
                <g key={deg} transform={`translate(0, ${y})`}>
                  <line
                    x1={-halfW}
                    y1={0}
                    x2={-gap}
                    y2={0}
                    stroke={isZero ? '#38bdf8' : 'rgba(226, 238, 248, 0.72)'}
                    strokeWidth={isZero ? 1.8 : 1.2}
                    strokeDasharray={deg < 0 ? '4 3' : undefined}
                  />
                  <line
                    x1={gap}
                    y1={0}
                    x2={halfW}
                    y2={0}
                    stroke={isZero ? '#38bdf8' : 'rgba(226, 238, 248, 0.72)'}
                    strokeWidth={isZero ? 1.8 : 1.2}
                    strokeDasharray={deg < 0 ? '4 3' : undefined}
                  />
                  {!isZero && (
                    <>
                      <text
                        x={-halfW - 14}
                        y={3}
                        fill="rgba(226, 238, 248, 0.8)"
                        fontSize="8.5"
                        fontFamily="JetBrains Mono, monospace"
                        textAnchor="middle"
                      >
                        {deg > 0 ? `+${deg}` : deg}
                      </text>
                      <text
                        x={halfW + 14}
                        y={3}
                        fill="rgba(226, 238, 248, 0.8)"
                        fontSize="8.5"
                        fontFamily="JetBrains Mono, monospace"
                        textAnchor="middle"
                      >
                        {deg > 0 ? `+${deg}` : deg}
                      </text>
                    </>
                  )}
                </g>
              )
            })}
          </g>
        </g>

        {/* Fixed Center Aircraft Bore-Sight Reticle */}
        <path
          d="M -22 0 L -8 0 L -4 5 M 4 5 L 8 0 L 22 0"
          fill="none"
          stroke="#f59e0b"
          strokeWidth="2"
          strokeLinecap="round"
        />
        <circle cx="0" cy="0" r="2" fill="#f59e0b" />
      </svg>

      {/* Left Tape: Speed & Throttle */}
      <div className="osd-tape osd-tape-left">
        <div className="osd-tape-label">SPD m/s</div>
        <div className="osd-tape-value">{speedMs.toFixed(1)}</div>
        <div className="osd-tape-sub">THR {throttlePct}%</div>
      </div>

      {/* Right Tape: Altitude & Distance */}
      <div className="osd-tape osd-tape-right">
        <div className="osd-tape-label">ALT m</div>
        <div className="osd-tape-value">{altM.toFixed(1)}</div>
        <div className="osd-tape-sub">
          DIST {distanceM >= 1000 ? `${(distanceM / 1000).toFixed(2)}km` : `${Math.round(distanceM)}m`}
        </div>
      </div>

      {/* Status & Alert Annunciators */}
      <div className="osd-status-stack">
        <div className={`osd-status-badge ${statusClass}`} data-testid="osd-flight-status">
          {statusLabel}
        </div>
        {(isLowTx || isLowRx) && (
          <div className="osd-alert-banner osd-alert-warn">
            {isLowTx && isLowRx
              ? 'LOW BATTERY: TX & DRONE RX'
              : isLowTx
                ? 'LOW BATTERY: TX CONTROLLER'
                : 'LOW BATTERY: DRONE RX — RETURN HOME'}
          </div>
        )}
        {alertMessage && (
          <div className="osd-alert-banner osd-alert-critical" data-testid="osd-alert-message">
            {alertMessage}
          </div>
        )}
      </div>

      {/* Subtle Bottom-Corner RF Telemetry Strip */}
      <div className="osd-corner-info osd-corner-left">
        <span>RF1 {telemetry.rxRssiDbm} dBm</span>
        <span>SNR {snrDb >= 0 ? `+${snrDb.toFixed(1)}` : snrDb.toFixed(1)} dB</span>
        <span>LQ {telemetry.linkQualityPct}%</span>
      </div>
      <div className="osd-corner-info osd-corner-right">
        <span>RTT {rttMs} ms</span>
        <span>LOSS {telemetry.txPacketLossPct}%</span>
        <span>FPV {telemetry.videoFps} FPS</span>
      </div>
    </div>
  )
}
