import { clamp } from '../rc/rcEngine'

export interface DroneState {
  // Position in meters (East=x, North=y, Altitude Up=z)
  x: number
  y: number
  z: number
  // Velocity in m/s
  vx: number
  vy: number
  vz: number
  // Attitude in degrees
  rollDeg: number
  pitchDeg: number
  yawDeg: number // 0..359.9
  // Electrical & status
  armed: boolean
  failsafe: boolean
  emergencyKill: boolean
  txVbatMv: number
  rxVbatMv: number
  txCells: 2 | 3
  rxCells: 2 | 3
  flightTimeSec: number
}

export function createInitialDroneState(txCells: 2 | 3 = 3, rxCells: 2 | 3 = 3): DroneState {
  return {
    x: 0,
    y: 0,
    z: 0,
    vx: 0,
    vy: 0,
    vz: 0,
    rollDeg: 0,
    pitchDeg: 0,
    yawDeg: 0,
    armed: false,
    failsafe: false,
    emergencyKill: false,
    txVbatMv: txCells * 4120,
    rxVbatMv: rxCells * 4150,
    txCells,
    rxCells,
    flightTimeSec: 0,
  }
}

export interface PhysicsControlInput {
  rollUs: number // 1000..2000
  pitchUs: number // 1000..2000
  throttleUs: number // 1000..2000
  yawUs: number // 1000..2000
  aux1ArmUs: number // >=1750 => ARM req
  aux2ModeUs: number // <1300 Stab, 1300..1700 AltHold, >1700 RTH
  emergencyKill: boolean
  failsafeActive: boolean
}

/**
 * Advances 6-DOF simplified quadcopter dynamics by dtSec (typically 0.02s = 50Hz).
 */
export function stepDronePhysics(
  state: DroneState,
  input: PhysicsControlInput,
  dtSec: number,
  overrideDistanceM: number | null = null,
): DroneState {
  const dt = clamp(dtSec, 0.001, 0.1)
  const next: DroneState = { ...state }

  next.emergencyKill = input.emergencyKill
  next.failsafe = input.failsafeActive

  // Arming interlock inside simulated RX firmware
  const armReq = input.aux1ArmUs >= 1750
  if (next.emergencyKill) {
    next.armed = false
  } else if (next.failsafe) {
    // Hardware failsafe: if RTH mode is selected and airborne, fly home; otherwise disarm/descend safely
    if (next.z <= 0.2) {
      next.armed = false
    }
  } else if (!next.armed && armReq) {
    // Refuse arm if throttle > 1050 us
    if (input.throttleUs <= 1050) {
      next.armed = true
    }
  } else if (next.armed && !armReq) {
    next.armed = false
  }

  const mode =
    input.aux2ModeUs > 1700
      ? 'RTH'
      : input.aux2ModeUs >= 1300
        ? 'ALT_HOLD'
        : 'STABILIZE'

  // Normalized controls -1..+1 and throttle 0..1
  let rollCmd = clamp((input.rollUs - 1500) / 500, -1, 1)
  let pitchCmd = clamp((input.pitchUs - 1500) / 500, -1, 1)
  let yawCmd = clamp((input.yawUs - 1500) / 500, -1, 1)
  let thrCmd = clamp((input.throttleUs - 1000) / 1000, 0, 1)

  if (!next.armed || next.emergencyKill) {
    rollCmd = 0
    pitchCmd = 0
    yawCmd = 0
    thrCmd = 0
  } else if (next.failsafe || mode === 'RTH') {
    // Autonomous Return-To-Home navigation back to (0,0) and controlled descent
    const distHome = Math.hypot(next.x, next.y)
    if (distHome > 2.0) {
      const targetYawRad = Math.atan2(-next.x, -next.y)
      const headingRad = (next.yawDeg * Math.PI) / 180
      let yawErr = targetYawRad - headingRad
      while (yawErr > Math.PI) yawErr -= 2 * Math.PI
      while (yawErr < -Math.PI) yawErr += 2 * Math.PI
      yawCmd = clamp(yawErr * 1.5, -0.6, 0.6)
      pitchCmd = Math.abs(yawErr) < 0.5 ? 0.45 : 0.1
      rollCmd = 0
      // Hold safe cruise altitude >= 25m
      const targetAlt = Math.max(25, next.z)
      thrCmd = clamp(0.5 + (targetAlt - next.z) * 0.05 - next.vz * 0.08, 0.35, 0.78)
    } else {
      // Directly over home pad -> gentle descent
      rollCmd = 0
      pitchCmd = 0
      yawCmd = 0
      thrCmd = next.z > 0.2 ? clamp(0.46 - next.vz * 0.12, 0.25, 0.55) : 0
      if (next.z <= 0.15) {
        next.armed = false
      }
    }
  } else if (mode === 'ALT_HOLD') {
    // Center throttle band holds altitude smoothly
    const deadbandOffset = thrCmd - 0.5
    const desiredVz = Math.abs(deadbandOffset) < 0.08 ? 0 : deadbandOffset * 8
    thrCmd = clamp(0.5 + (desiredVz - next.vz) * 0.12, 0.15, 0.9)
  }

  // Attitude response (max tilt 35 deg, yaw rate 140 deg/s)
  const targetRoll = next.armed ? rollCmd * 35 : 0
  const targetPitch = next.armed ? pitchCmd * 35 : 0
  const attAlpha = clamp(dt * 8, 0, 1)
  next.rollDeg += (targetRoll - next.rollDeg) * attAlpha
  next.pitchDeg += (targetPitch - next.pitchDeg) * attAlpha
  next.yawDeg = (next.yawDeg + yawCmd * 140 * dt + 360) % 360

  // Vertical thrust vs gravity (hover at ~0.50 throttle, max ~2.0G thrust)
  const gravity = 9.81
  const tiltCos = Math.max(
    0.5,
    Math.cos((next.rollDeg * Math.PI) / 180) * Math.cos((next.pitchDeg * Math.PI) / 180),
  )
  const thrustAccel = next.armed ? thrCmd * 19.62 : 0
  const az = thrustAccel * tiltCos - gravity - next.vz * 0.45

  // Horizontal acceleration in world frame (North=+y, East=+x)
  const yawRad = (next.yawDeg * Math.PI) / 180
  const forwardAccel = Math.sin((next.pitchDeg * Math.PI) / 180) * thrustAccel * 0.85
  const rightAccel = Math.sin((next.rollDeg * Math.PI) / 180) * thrustAccel * 0.85

  const ax = forwardAccel * Math.sin(yawRad) + rightAccel * Math.cos(yawRad) - next.vx * 0.35
  const ay = forwardAccel * Math.cos(yawRad) - rightAccel * Math.sin(yawRad) - next.vy * 0.35

  next.vx += ax * dt
  next.vy += ay * dt
  next.vz += az * dt

  next.x += next.vx * dt
  next.y += next.vy * dt
  next.z += next.vz * dt

  // Ground collision constraint
  if (next.z <= 0) {
    next.z = 0
    next.vz = Math.max(0, next.vz)
    next.vx *= 0.75
    next.vy *= 0.75
    if (!next.armed) {
      next.rollDeg *= 0.7
      next.pitchDeg *= 0.7
      next.vx = 0
      next.vy = 0
    }
  }

  // Optional synthetic distance slider override for RF link-budget lab testing
  if (overrideDistanceM !== null && overrideDistanceM >= 0) {
    const curHoriz = Math.hypot(next.x, next.y)
    if (curHoriz < 0.01) {
      next.y = overrideDistanceM
      next.x = 0
    } else {
      const scale = overrideDistanceM / curHoriz
      next.x *= scale
      next.y *= scale
    }
  }

  // Battery discharge model (realistic 2S/3S voltage sag & consumption)
  // TX draws steady ~0.45A (ESP32 + 1W RF PA), RX drone draws 0.6A idle / up to 22A hover+climb
  const txDrainMvPerSec = 0.25
  const rxDrainMvPerSec = next.armed ? 1.8 + thrCmd * 4.5 : 0.15
  const txFloorMv = next.txCells * 3150
  const rxFloorMv = next.rxCells * 3150
  next.txVbatMv = Math.max(txFloorMv, next.txVbatMv - txDrainMvPerSec * dt)
  next.rxVbatMv = Math.max(rxFloorMv, next.rxVbatMv - rxDrainMvPerSec * dt)

  if (next.armed) {
    next.flightTimeSec += dt
  }

  return next
}

export function computeGroundDistanceM(state: DroneState): number {
  return Math.hypot(state.x, state.y, state.z)
}

export function computeGroundSpeedMs(state: DroneState): number {
  return Math.hypot(state.vx, state.vy)
}
