import { describe, expect, it } from 'vitest'
import {
  DEFAULT_RC_CONFIG,
  computeSixChannels,
  evaluateArmInterlock,
  evaluateBattery,
  shapeAxis,
} from '../rc/rcEngine'

describe('6-Channel RC Mixing, Arming Safety Interlock & 2S/3S Battery Logic', () => {
  it('shapes stick axes with deadzone and monotonic cubic expo preserving endpoints', () => {
    expect(shapeAxis(0.03, 0.05, 0.3)).toBe(0)
    expect(shapeAxis(-0.04, 0.05, 0.3)).toBe(0)
    expect(shapeAxis(1, 0.05, 0.4)).toBeCloseTo(1, 5)
    expect(shapeAxis(-1, 0.05, 0.4)).toBeCloseTo(-1, 5)

    // Mid-stick response with positive expo should be gentler than linear
    const linearMid = shapeAxis(0.5, 0, 0)
    const expoMid = shapeAxis(0.5, 0, 0.5)
    expect(expoMid).toBeLessThan(linearMid)
    expect(expoMid).toBeGreaterThan(0)
  })

  it('computes Mode 2 and Mode 1 channels accurately and enforces Emergency Kill', () => {
    const mode2 = computeSixChannels(
      { leftX: 0, leftY: 0, rightX: 1, rightY: -1 },
      { ...DEFAULT_RC_CONFIG, stickMode: 'MODE_2', deadzone: 0, expo: 0 },
      true,
      'ALT_HOLD',
      false,
    )
    expect(mode2.channels).toEqual([2000, 1000, 1500, 1500, 2000, 1500])

    // Mode 1 swaps throttle to rightY and pitch to leftY
    const mode1 = computeSixChannels(
      { leftX: 0, leftY: 1, rightX: 0, rightY: -1 },
      { ...DEFAULT_RC_CONFIG, stickMode: 'MODE_1', deadzone: 0, expo: 0 },
      true,
      'RTH',
      false,
    )
    expect(mode1.channels[1]).toBe(2000) // Pitch
    expect(mode1.channels[2]).toBe(1000) // Throttle
    expect(mode1.channels[5]).toBe(2000) // RTH

    // Emergency kill MUST force throttle=1000 and AUX1=1000 even at full stick
    const killed = computeSixChannels(
      { leftX: 0, leftY: 1, rightX: 0, rightY: 0 },
      DEFAULT_RC_CONFIG,
      true,
      'STABILIZE',
      true,
    )
    expect(killed.channels[2]).toBe(1000)
    expect(killed.channels[4]).toBe(1000)
  })

  it('enforces all 5 mandatory Arming Safety Interlock rules', () => {
    expect(
      evaluateArmInterlock({
        throttleUs: 1000,
        emergencyKill: false,
        connected: false,
        linkQualityPct: 100,
        failsafeActive: false,
      }).allowed,
    ).toBe(false)

    expect(
      evaluateArmInterlock({
        throttleUs: 1120,
        emergencyKill: false,
        connected: true,
        linkQualityPct: 100,
        failsafeActive: false,
      }).allowed,
    ).toBe(false)

    expect(
      evaluateArmInterlock({
        throttleUs: 1000,
        emergencyKill: true,
        connected: true,
        linkQualityPct: 100,
        failsafeActive: false,
      }).allowed,
    ).toBe(false)

    expect(
      evaluateArmInterlock({
        throttleUs: 1000,
        emergencyKill: false,
        connected: true,
        linkQualityPct: 12,
        failsafeActive: false,
      }).allowed,
    ).toBe(false)

    expect(
      evaluateArmInterlock({
        throttleUs: 1000,
        emergencyKill: false,
        connected: true,
        linkQualityPct: 95,
        failsafeActive: true,
      }).allowed,
    ).toBe(false)

    expect(
      evaluateArmInterlock({
        throttleUs: 1000,
        emergencyKill: false,
        connected: true,
        linkQualityPct: 95,
        failsafeActive: false,
      }).allowed,
    ).toBe(true)
  })

  it('evaluates 2S and 3S LiPo battery auto-detection and warning/critical thresholds', () => {
    const bat3sOk = evaluateBattery(11800, 'auto')
    expect(bat3sOk.cells).toBe(3)
    expect(bat3sOk.severity).toBe('ok')

    const bat3sWarn = evaluateBattery(10700, 'auto')
    expect(bat3sWarn.cells).toBe(3)
    expect(bat3sWarn.severity).toBe('warn')

    const bat3sCrit = evaluateBattery(10100, 'auto')
    expect(bat3sCrit.cells).toBe(3)
    expect(bat3sCrit.severity).toBe('critical')

    const bat2sOk = evaluateBattery(8100, 'auto')
    expect(bat2sOk.cells).toBe(2)
    expect(bat2sOk.severity).toBe('ok')

    const bat2sWarn = evaluateBattery(7100, 'auto')
    expect(bat2sWarn.cells).toBe(2)
    expect(bat2sWarn.severity).toBe('warn')

    const bat2sCrit = evaluateBattery(6700, 'auto')
    expect(bat2sCrit.cells).toBe(2)
    expect(bat2sCrit.severity).toBe('critical')
  })
})
