import type { DroneState } from './flightPhysics'
import type { RfLinkMetrics } from './rfLinkBudget'

/**
 * Renders a realistic perspective 3D synthetic FPV camera feed driven by real-time
 * 6-DOF drone pose (x, y, z, roll, pitch, yaw) and RF2 FPV link quality.
 */
export function renderFpvScene(
  ctx: CanvasRenderingContext2D,
  width: number,
  height: number,
  drone: DroneState,
  rf: RfLinkMetrics,
  timeMs: number,
): void {
  if (width <= 0 || height <= 0) return

  const cx = width / 2
  const cy = height / 2

  // Complete signal loss static snow
  if (rf.fpvQualityPct <= 0) {
    renderStaticSnow(ctx, width, height, 1.0, timeMs)
    const bannerY = Math.min(height - 155, cy + 72)
    ctx.fillStyle = 'rgba(11, 14, 17, 0.86)'
    ctx.fillRect(cx - 185, bannerY - 26, 370, 52)
    ctx.strokeStyle = 'rgba(239, 68, 68, 0.7)'
    ctx.lineWidth = 1.5
    ctx.strokeRect(cx - 185, bannerY - 26, 370, 52)
    ctx.fillStyle = '#f87171'
    ctx.font = '600 13px "JetBrains Mono", monospace'
    ctx.textAlign = 'center'
    ctx.fillText('NO FPV CARRIER — RF2 SIGNAL LOST', cx, bannerY - 4)
    ctx.fillStyle = '#94a3b8'
    ctx.font = '400 11px "JetBrains Mono", monospace'
    ctx.fillText(`RSSI ${rf.fpvRssiDbm} dBm · DIST ${Math.round(rf.distanceM)}m`, cx, bannerY + 14)
    return
  }

  const rollRad = (-drone.rollDeg * Math.PI) / 180
  const pitchOffset = (drone.pitchDeg / 45) * (height * 0.42)
  const yawShift = ((drone.yawDeg % 360) / 360) * width * 2

  ctx.save()
  ctx.translate(cx, cy)
  ctx.rotate(rollRad)
  ctx.translate(0, pitchOffset)

  const diag = Math.hypot(width, height) * 1.4

  // Sky gradient (crisp high-altitude twilight-daylight aviation palette)
  const skyGrad = ctx.createLinearGradient(0, -diag / 2, 0, 0)
  skyGrad.addColorStop(0, '#0a1929')
  skyGrad.addColorStop(0.55, '#173652')
  skyGrad.addColorStop(0.88, '#2f5e7d')
  skyGrad.addColorStop(1, '#688ea3')
  ctx.fillStyle = skyGrad
  ctx.fillRect(-diag, -diag, diag * 2, diag)

  // Distant mountain ridge silhouette panning with heading
  ctx.fillStyle = '#1b2b38'
  ctx.beginPath()
  ctx.moveTo(-diag, 0)
  const ridgeStep = 48
  for (let x = -diag; x <= diag; x += ridgeStep) {
    const worldAngle = (x + yawShift) * 0.008
    const peak =
      Math.sin(worldAngle) * 26 +
      Math.sin(worldAngle * 2.3 + 1.2) * 14 +
      Math.cos(worldAngle * 4.7) * 6 +
      36
    ctx.lineTo(x, -Math.max(4, peak))
  }
  ctx.lineTo(diag, 0)
  ctx.closePath()
  ctx.fill()

  // Ground terrain gradient
  const groundGrad = ctx.createLinearGradient(0, 0, 0, diag / 2)
  groundGrad.addColorStop(0, '#27382e')
  groundGrad.addColorStop(0.18, '#1d2b24')
  groundGrad.addColorStop(0.6, '#141e19')
  groundGrad.addColorStop(1, '#0d1411')
  ctx.fillStyle = groundGrad
  ctx.fillRect(-diag, 0, diag * 2, diag)

  // Subtle horizon atmospheric haze line
  ctx.strokeStyle = 'rgba(186, 224, 240, 0.45)'
  ctx.lineWidth = 1.5
  ctx.beginPath()
  ctx.moveTo(-diag, 0)
  ctx.lineTo(diag, 0)
  ctx.stroke()

  // Perspective terrain longitudinal & latitude range lines driven by altitude & position
  const altScale = Math.max(4, drone.z + 3)
  const forwardPhase = ((drone.y * 0.12) % 1 + 1) % 1
  const lateralOffset = ((drone.x * 0.12) % 1 + 1) % 1

  ctx.strokeStyle = 'rgba(148, 196, 172, 0.16)'
  ctx.lineWidth = 1

  // Depth lines (perspective foreshortening)
  for (let i = 1; i <= 14; i++) {
    const depth = (i - forwardPhase) / 14
    if (depth <= 0.02) continue
    const yProj = Math.pow(depth, 2.2) * (height * 0.95) * Math.min(1.4, 20 / altScale + 0.55)
    ctx.beginPath()
    ctx.moveTo(-diag, yProj)
    ctx.lineTo(diag, yProj)
    ctx.stroke()
  }

  // Perspective radial runway/terrain meridian lines
  const vanishX = -((drone.yawDeg % 90) - 45) * 2.5
  for (let k = -8; k <= 8; k++) {
    const laneOffset = (k - lateralOffset) * (width * 0.14)
    ctx.beginPath()
    ctx.moveTo(vanishX, 2)
    ctx.lineTo(vanishX + laneOffset * 3.8, diag * 0.75)
    ctx.stroke()
  }

  // Launch runway strip & H-pad marker when reasonably close to origin
  const distToHome = Math.hypot(drone.x, drone.y)
  if (distToHome < 300) {
    const padVisibility = Math.max(0.15, 1 - distToHome / 300)
    const padY = Math.min(height * 0.42, 40 + (altScale * 4.5))
    const padSize = Math.max(12, Math.min(64, 340 / (distToHome + altScale + 6)))

    ctx.save()
    ctx.translate(vanishX * 0.35, padY)
    ctx.scale(1, 0.42)
    ctx.fillStyle = `rgba(38, 49, 58, ${0.75 * padVisibility})`
    ctx.beginPath()
    ctx.arc(0, 0, padSize, 0, Math.PI * 2)
    ctx.fill()
    ctx.strokeStyle = `rgba(245, 158, 11, ${0.85 * padVisibility})`
    ctx.lineWidth = 2.5
    ctx.stroke()

    ctx.fillStyle = `rgba(245, 158, 11, ${0.9 * padVisibility})`
    ctx.font = `700 ${Math.round(padSize * 0.9)}px "IBM Plex Sans", sans-serif`
    ctx.textAlign = 'center'
    ctx.textBaseline = 'middle'
    ctx.fillText('H', 0, 2)
    ctx.restore()
  }

  ctx.restore()

  // Subtle camera lens vignette
  const vig = ctx.createRadialGradient(cx, cy, Math.min(width, height) * 0.35, cx, cy, Math.max(width, height) * 0.72)
  vig.addColorStop(0, 'rgba(0,0,0,0)')
  vig.addColorStop(1, 'rgba(4,7,10,0.48)')
  ctx.fillStyle = vig
  ctx.fillRect(0, 0, width, height)

  // Realistic RF interference noise when FPV link quality degrades below 65%
  if (rf.fpvQualityPct < 65) {
    const severity = (65 - rf.fpvQualityPct) / 65
    renderStaticSnow(ctx, width, height, severity * 0.55, timeMs)
  }
}

function renderStaticSnow(
  ctx: CanvasRenderingContext2D,
  width: number,
  height: number,
  alpha: number,
  timeMs: number,
): void {
  if (alpha >= 0.95) {
    ctx.fillStyle = '#0e1318'
    ctx.fillRect(0, 0, width, height)
  }

  // Deterministic pseudo-random horizontal RF interference bands & grain
  let seed = Math.floor(timeMs * 0.06) ^ 0x5f3759df
  const nextRand = () => {
    seed = (seed * 1664525 + 1013904223) >>> 0
    return seed / 0xffffffff
  }

  const bandCount = Math.floor(14 + alpha * 42)
  for (let i = 0; i < bandCount; i++) {
    const y = nextRand() * height
    const h = 1 + nextRand() * (2 + alpha * 5)
    const lum = Math.floor(120 + nextRand() * 120)
    ctx.fillStyle = `rgba(${lum}, ${lum}, ${lum}, ${(0.08 + nextRand() * 0.32) * alpha})`
    ctx.fillRect(0, y, width, h)
  }

  const speckCount = Math.floor(80 + alpha * 280)
  for (let i = 0; i < speckCount; i++) {
    const x = nextRand() * width
    const y = nextRand() * height
    const w = 2 + nextRand() * 10
    ctx.fillStyle =
      nextRand() > 0.5
        ? `rgba(220, 232, 240, ${0.35 * alpha})`
        : `rgba(12, 16, 20, ${0.45 * alpha})`
    ctx.fillRect(x, y, w, 2)
  }
}
