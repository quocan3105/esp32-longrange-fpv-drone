import { useCallback, useRef } from 'react'
import type { PointerEvent as ReactPointerEvent } from 'react'
import { clamp } from '../rc/rcEngine'

interface VirtualJoystickProps {
  id: string
  labelX: string
  labelY: string
  valueX: number // -1 .. +1
  valueY: number // -1 .. +1
  pulseXUs: number
  pulseYUs: number
  returnToCenterX?: boolean
  returnToCenterY?: boolean
  showZeroThrottleBtn?: boolean
  onChange: (x: number, y: number) => void
}

/**
 * Multi-touch PointerEvents dual-axis avionics gimbal joystick.
 * Tracks individual pointerId so left & right thumbs move simultaneously on phones.
 */
export function VirtualJoystick({
  id,
  labelX,
  labelY,
  valueX,
  valueY,
  pulseXUs,
  pulseYUs,
  returnToCenterX = true,
  returnToCenterY = true,
  showZeroThrottleBtn = false,
  onChange,
}: VirtualJoystickProps) {
  const padRef = useRef<HTMLDivElement | null>(null)
  const activePointerRef = useRef<number | null>(null)

  const updateFromClientCoords = useCallback(
    (clientX: number, clientY: number) => {
      const el = padRef.current
      if (!el) return
      const rect = el.getBoundingClientRect()
      const cx = rect.left + rect.width / 2
      const cy = rect.top + rect.height / 2
      const maxRadius = Math.max(24, rect.width / 2 - 22)

      let dx = (clientX - cx) / maxRadius
      let dy = (cy - clientY) / maxRadius // Up is +1, Down is -1

      // Circular gimbal travel limit for spring axes; square-clamped for throttle axis
      if (returnToCenterY) {
        const mag = Math.hypot(dx, dy)
        if (mag > 1) {
          dx /= mag
          dy /= mag
        }
      } else {
        dx = clamp(dx, -1, 1)
        dy = clamp(dy, -1, 1)
      }

      onChange(Number(dx.toFixed(3)), Number(dy.toFixed(3)))
    },
    [onChange, returnToCenterY],
  )

  const handlePointerDown = (e: ReactPointerEvent<HTMLDivElement>) => {
    if (activePointerRef.current !== null) return
    e.preventDefault()
    activePointerRef.current = e.pointerId
    e.currentTarget.setPointerCapture(e.pointerId)
    updateFromClientCoords(e.clientX, e.clientY)
  }

  const handlePointerMove = (e: ReactPointerEvent<HTMLDivElement>) => {
    if (activePointerRef.current !== e.pointerId) return
    e.preventDefault()
    updateFromClientCoords(e.clientX, e.clientY)
  }

  const handlePointerEnd = (e: ReactPointerEvent<HTMLDivElement>) => {
    if (activePointerRef.current !== e.pointerId) return
    e.preventDefault()
    activePointerRef.current = null
    if (e.currentTarget.hasPointerCapture(e.pointerId)) {
      e.currentTarget.releasePointerCapture(e.pointerId)
    }
    const nextX = returnToCenterX ? 0 : valueX
    const nextY = returnToCenterY ? 0 : valueY
    onChange(nextX, nextY)
  }

  // Convert -1..+1 to visual percentage travel inside gimbal ring
  const puckLeftPct = 50 + clamp(valueX, -1, 1) * 38
  const puckTopPct = 50 - clamp(valueY, -1, 1) * 38

  return (
    <div className="joystick-cluster" id={id} data-testid={id}>
      <div className="joystick-header">
        <span className="joystick-axis-tag">
          {labelY} <strong>{pulseYUs}µs</strong>
        </span>
        <span className="joystick-axis-tag">
          {labelX} <strong>{pulseXUs}µs</strong>
        </span>
      </div>

      <div
        ref={padRef}
        className="joystick-gimbal"
        role="application"
        aria-label={`${labelY} / ${labelX} Virtual Joystick`}
        onPointerDown={handlePointerDown}
        onPointerMove={handlePointerMove}
        onPointerUp={handlePointerEnd}
        onPointerCancel={handlePointerEnd}
      >
        <div className="joystick-ring-outer" />
        <div className="joystick-ring-inner" />
        <div className="joystick-crosshair-h" />
        <div className="joystick-crosshair-v" />

        {!returnToCenterY && (
          <div className="joystick-throttle-scale" aria-hidden="true">
            <span>100</span>
            <span>50</span>
            <span>0</span>
          </div>
        )}

        <div
          className="joystick-puck"
          style={{ left: `${puckLeftPct}%`, top: `${puckTopPct}%` }}
        >
          <div className="joystick-puck-core" />
        </div>
      </div>

      {showZeroThrottleBtn && (
        <button
          type="button"
          id={`${id}-idle-btn`}
          className="joystick-idle-btn"
          onClick={() => onChange(0, -1)}
        >
          THROTTLE 0% (IDLE)
        </button>
      )}
    </div>
  )
}
