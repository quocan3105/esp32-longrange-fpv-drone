export type StickMode = 'MODE_2' | 'MODE_1'
export type FlightMode = 'STABILIZE' | 'ALT_HOLD' | 'RTH'
export type BatteryMode = 'auto' | '2S' | '3S'

export interface StickAxes {
  leftX: number // -1 .. +1
  leftY: number // -1 (down) .. +1 (up)
  rightX: number // -1 .. +1
  rightY: number // -1 (down) .. +1 (up)
}

export interface RcChannelConfig {
  stickMode: StickMode
  deadzone: number // 0 .. 0.25
  expo: number // 0 .. 0.8
  trims: [number, number, number, number] // Roll, Pitch, Throttle, Yaw in us (-100..+100)
  reversed: [boolean, boolean, boolean, boolean] // Roll, Pitch, Throttle, Yaw
}

export const DEFAULT_RC_CONFIG: RcChannelConfig = {
  stickMode: 'MODE_2',
  deadzone: 0.04,
  expo: 0.25,
  trims: [0, 0, 0, 0],
  reversed: [false, false, false, false],
}

export function clamp(val: number, min: number, max: number): number {
  return Math.max(min, Math.min(max, val))
}

/**
 * Applies symmetric deadzone and cubic expo curve to a normalized axis (-1..+1).
 */
export function shapeAxis(raw: number, deadzone: number, expo: number): number {
  const x = clamp(raw, -1, 1)
  const dz = clamp(deadzone, 0, 0.3)
  const absX = Math.abs(x)
  if (absX <= dz) return 0
  const scaled = ((absX - dz) / (1 - dz)) * Math.sign(x)
  const e = clamp(expo, 0, 0.9)
  return (1 - e) * scaled + e * scaled * scaled * scaled
}

/**
 * Maps normalized -1..+1 axis to RC pulse width 1000..2000 us with trim & reverse.
 */
export function axisToPulseUs(
  normalized: number,
  trimUs: number,
  reversed: boolean,
  isThrottle = false,
): number {
  const signed = reversed ? -normalized : normalized
  if (isThrottle) {
    // Throttle normalized is -1 (bottom/idle=1000us) .. +1 (top/full=2000us)
    const rawUs = 1000 + ((clamp(signed, -1, 1) + 1) / 2) * 1000 + trimUs
    return Math.round(clamp(rawUs, 1000, 2000))
  }
  const rawUs = 1500 + clamp(signed, -1, 1) * 500 + trimUs
  return Math.round(clamp(rawUs, 1000, 2000))
}

export function flightModeToAux2Us(mode: FlightMode): number {
  switch (mode) {
    case 'STABILIZE':
      return 1000
    case 'ALT_HOLD':
      return 1500
    case 'RTH':
      return 2000
  }
}

export interface ComputedChannelsResult {
  channels: [number, number, number, number, number, number]
}

export function computeSixChannels(
  sticks: StickAxes,
  config: RcChannelConfig,
  armed: boolean,
  flightMode: FlightMode,
  emergencyKill: boolean,
): ComputedChannelsResult {
  // Mode 2: Left = Throttle(Y) + Yaw(X), Right = Pitch(Y) + Roll(X)
  // Mode 1: Left = Pitch(Y) + Yaw(X), Right = Throttle(Y) + Roll(X)
  const rawRoll = sticks.rightX
  const rawYaw = sticks.leftX
  const rawPitch = config.stickMode === 'MODE_2' ? sticks.rightY : sticks.leftY
  const rawThrottle = config.stickMode === 'MODE_2' ? sticks.leftY : sticks.rightY

  const roll = axisToPulseUs(
    shapeAxis(rawRoll, config.deadzone, config.expo),
    config.trims[0],
    config.reversed[0],
  )
  const pitch = axisToPulseUs(
    shapeAxis(rawPitch, config.deadzone, config.expo),
    config.trims[1],
    config.reversed[1],
  )
  const throttle = emergencyKill
    ? 1000
    : axisToPulseUs(rawThrottle, config.trims[2], config.reversed[2], true)
  const yaw = axisToPulseUs(
    shapeAxis(rawYaw, config.deadzone, config.expo),
    config.trims[3],
    config.reversed[3],
  )
  const aux1Arm = armed && !emergencyKill ? 2000 : 1000
  const aux2Mode = flightModeToAux2Us(flightMode)

  return {
    channels: [roll, pitch, throttle, yaw, aux1Arm, aux2Mode],
  }
}

export interface ArmSafetyCheck {
  allowed: boolean
  reason: string | null
}

/**
 * Mandatory Arming Safety Interlock (PROTOCOL_SPEC.md Section 4):
 * - Throttle MUST be <= 1050 us
 * - Emergency Kill MUST NOT be active
 * - Link Quality MUST be >= 20% and connection must be active
 */
export function evaluateArmInterlock(params: {
  throttleUs: number
  emergencyKill: boolean
  connected: boolean
  linkQualityPct: number
  failsafeActive: boolean
}): ArmSafetyCheck {
  if (!params.connected) {
    return { allowed: false, reason: 'Chưa kết nối TX/Simulator — cấm ARM' }
  }
  if (params.emergencyKill) {
    return {
      allowed: false,
      reason: 'EMERGENCY KILL đang khóa — phải nhả khóa ở ga 0% trước khi ARM',
    }
  }
  if (params.failsafeActive) {
    return { allowed: false, reason: 'FAILSAFE đang kích hoạt — tín hiệu RF chưa ổn định' }
  }
  if (params.linkQualityPct < 20) {
    return {
      allowed: false,
      reason: `Link Quality quá thấp (${params.linkQualityPct}% < 20%) — cấm ARM`,
    }
  }
  if (params.throttleUs > 1050) {
    return {
      allowed: false,
      reason: `Hạ cần ga xuống tối thiểu (hiện tại ${params.throttleUs}µs > 1050µs) để ARM`,
    }
  }
  return { allowed: true, reason: null }
}

export interface BatteryEvaluation {
  voltageV: number
  cells: 2 | 3
  perCellV: number
  percent: number
  severity: 'ok' | 'warn' | 'critical'
}

/**
 * Evaluates 2S (6.0V-8.4V) or 3S (9.0V-12.6V) LiPo telemetry per PROTOCOL_SPEC.md.
 */
export function evaluateBattery(vbatMv: number, mode: BatteryMode = 'auto'): BatteryEvaluation {
  const voltageV = Math.max(0, vbatMv / 1000)
  const cells: 2 | 3 =
    mode === '2S' ? 2 : mode === '3S' ? 3 : voltageV < 8.7 ? 2 : 3
  const perCellV = voltageV / cells

  // Realistic LiPo curve approximation: 3.30V = 0%, 4.20V = 100%
  const percent = Math.round(clamp(((perCellV - 3.3) / (4.2 - 3.3)) * 100, 0, 100))

  const warnV = cells === 2 ? 7.2 : 10.8
  const critV = cells === 2 ? 6.8 : 10.2
  const severity: 'ok' | 'warn' | 'critical' =
    voltageV <= critV ? 'critical' : voltageV <= warnV ? 'warn' : 'ok'

  return {
    voltageV,
    cells,
    perCellV,
    percent,
    severity,
  }
}
