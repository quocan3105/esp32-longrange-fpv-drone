import { clamp } from '../rc/rcEngine'

export type RfBandPresetId = 'LORA_433_1W' | 'LORA_915_1W' | 'SX1280_2G4_500MW' | 'NRF24_2G4_PALNA'

export interface RfBandPreset {
  id: RfBandPresetId
  name: string
  freqMhz: number
  maxTxPowerDbm: number
  rxSensitivityDbm: number
  noiseFloorDbm: number
  maxDataRateKbps: number
  rcRateHz: number
  notes: string
}

export const RF_BAND_PRESETS: Record<RfBandPresetId, RfBandPreset> = {
  LORA_433_1W: {
    id: 'LORA_433_1W',
    name: 'E22-400M30S ↔ E22-400M22S (SX1268 433MHz 1W)',
    freqMhz: 433,
    maxTxPowerDbm: 30,
    rxSensitivityDbm: -118, // SF7 BW250kHz CR4/5 (HW-AGENT locked IF-04)
    noiseFloorDbm: -115,
    maxDataRateKbps: 62.5,
    rcRateHz: 50,
    notes: 'LOCKED IF-04: TX 1W (+30dBm) ↔ RX 160mW (+22dBm), 10–15 km LoS cho 6CH RC + Telemetry',
  },
  LORA_915_1W: {
    id: 'LORA_915_1W',
    name: 'E22-900M30S (SX1262 915MHz 1W)',
    freqMhz: 915,
    maxTxPowerDbm: 30,
    rxSensitivityDbm: -121,
    noiseFloorDbm: -114,
    maxDataRateKbps: 62.5,
    rcRateHz: 50,
    notes: 'Anten gọn hơn 433MHz, tầm xa 8–12 km LoS; cần RF2 riêng cho FPV video',
  },
  SX1280_2G4_500MW: {
    id: 'SX1280_2G4_500MW',
    name: 'E28-2G4M27S (SX1280 2.4GHz 500mW)',
    freqMhz: 2450,
    maxTxPowerDbm: 27,
    rxSensitivityDbm: -108,
    noiseFloorDbm: -102,
    maxDataRateKbps: 1300,
    rcRateHz: 100,
    notes: 'Độ trễ siêu thấp (ELRS-class), chế độ FLRC 1.3Mbps hỗ trợ luồng ảnh JPEG nhẹ',
  },
  NRF24_2G4_PALNA: {
    id: 'NRF24_2G4_PALNA',
    name: 'nRF24L01+ PA+LNA (2.4GHz 100mW)',
    freqMhz: 2450,
    maxTxPowerDbm: 20,
    rxSensitivityDbm: -94,
    noiseFloorDbm: -96,
    maxDataRateKbps: 250,
    rcRateHz: 50,
    notes: 'Thông dụng giá rẻ, tầm 1–2 km LoS ở 250kbps; cần lọc nguồn 3.3V kỹ',
  },
}

export interface RfEnvironmentConfig {
  presetId: RfBandPresetId
  txPowerDbm: number
  txAntennaGainDbi: number
  rxAntennaGainDbi: number
  obstacleLossDb: number
  fadeMarginDb: number
  fpvFreqMhz: number // Locked IF-05: 2508 MHz (nRF24 Ch 108 above Wi-Fi) or 5800 MHz (optional 5.8GHz UVC)
  fpvTxPowerDbm: number // Locked IF-05: +20 dBm (100mW E01-ML01SP4)
}

export const DEFAULT_RF_ENV: RfEnvironmentConfig = {
  presetId: 'LORA_433_1W',
  txPowerDbm: 30,
  txAntennaGainDbi: 2.0,
  rxAntennaGainDbi: 2.0,
  obstacleLossDb: 3,
  fadeMarginDb: 3,
  fpvFreqMhz: 2508,
  fpvTxPowerDbm: 20,
}

export interface RfLinkMetrics {
  distanceM: number
  fsplDb: number
  rxRssiDbm: number
  txRssiDbm: number
  linkMarginDb: number
  snrDb: number
  linkQualityPct: number
  packetLossPct: number
  estimatedRttMs: number
  fpvFsplDb: number
  fpvRssiDbm: number
  fpvQualityPct: number
  fpvFps: number
}

/**
 * Computes exact Free-Space Path Loss (Friis transmission equation):
 * FSPL(dB) = 20*log10(d_km) + 20*log10(f_MHz) + 32.44
 */
export function computeFsplDb(distanceMeters: number, freqMhz: number): number {
  const safeDistKm = Math.max(0.001, distanceMeters / 1000)
  const safeFreq = Math.max(1, freqMhz)
  return 20 * Math.log10(safeDistKm) + 20 * Math.log10(safeFreq) + 32.44
}

export function evaluateRfLinkBudget(
  distanceMeters: number,
  env: RfEnvironmentConfig,
  forcedSignalLoss = false,
): RfLinkMetrics {
  const preset = RF_BAND_PRESETS[env.presetId]
  const effectiveTxDbm = Math.min(env.txPowerDbm, preset.maxTxPowerDbm)

  const fsplDb = computeFsplDb(distanceMeters, preset.freqMhz)
  const totalLoss = fsplDb + env.obstacleLossDb + env.fadeMarginDb

  if (forcedSignalLoss) {
    return {
      distanceM: distanceMeters,
      fsplDb,
      rxRssiDbm: -127,
      txRssiDbm: -127,
      linkMarginDb: -30,
      snrDb: -18,
      linkQualityPct: 0,
      packetLossPct: 100,
      estimatedRttMs: 999,
      fpvFsplDb: computeFsplDb(distanceMeters, env.fpvFreqMhz),
      fpvRssiDbm: -110,
      fpvQualityPct: 0,
      fpvFps: 0,
    }
  }

  // Forward link (TX E22-400M30S 1W -> RX E22-400M22S)
  const rxRssiDbm = clamp(
    effectiveTxDbm + env.txAntennaGainDbi + env.rxAntennaGainDbi - totalLoss,
    -127,
    -20,
  )
  // Return telemetry link (E22-400M22S +22 dBm / 160 mW for 433MHz preset)
  const rxReturnPowerDbm =
    env.presetId === 'LORA_433_1W' ? 22 : Math.max(14, effectiveTxDbm - 6)
  const txRssiDbm = clamp(
    rxReturnPowerDbm + env.rxAntennaGainDbi + env.txAntennaGainDbi - totalLoss,
    -127,
    -20,
  )

  const linkMarginDb = rxRssiDbm - preset.rxSensitivityDbm
  const snrDb = clamp(rxRssiDbm - preset.noiseFloorDbm, -20, 25)

  // Smooth mapping from link margin (0..28 dB) to Link Quality (0..100%)
  const linkQualityPct =
    linkMarginDb <= 0
      ? 0
      : Math.round(clamp((linkMarginDb / 28) * 100, 0, 100))

  const packetLossPct = Math.round(clamp(100 - linkQualityPct, 0, 100))

  // Base latency depends on RF baudrate + retries
  const baseRtt = preset.freqMhz >= 2400 ? 14 : 26
  const retryPenalty = packetLossPct > 5 ? packetLossPct * 1.4 : 0
  const estimatedRttMs = Math.round(baseRtt + retryPenalty)

  // Secondary FPV link: Locked IF-05 2.4GHz E01-ML01SP4 (+20dBm, -85dBm sens @ 2Mbps, 5dBi ground ant)
  // or optional 5.8GHz analog UVC (-90dBm sens, 8dBi patch)
  const fpvFsplDb = computeFsplDb(distanceMeters, env.fpvFreqMhz)
  const is5g8 = env.fpvFreqMhz >= 5000
  const fpvRxSensitivity = is5g8 ? -90 : -85
  const fpvRxAntGain = is5g8 ? 8.0 : 5.0
  const fpvRssiDbm = clamp(
    env.fpvTxPowerDbm + 2.0 + fpvRxAntGain - (fpvFsplDb + env.obstacleLossDb + env.fadeMarginDb),
    -110,
    -20,
  )
  const fpvMargin = fpvRssiDbm - fpvRxSensitivity
  const fpvQualityPct = fpvMargin <= 0 ? 0 : Math.round(clamp((fpvMargin / 22) * 100, 0, 100))
  const fpvFps =
    fpvQualityPct === 0
      ? 0
      : is5g8
        ? fpvQualityPct >= 50
          ? 30
          : 15
        : fpvQualityPct >= 75
          ? 20
          : fpvQualityPct >= 45
            ? 15
            : fpvQualityPct >= 20
              ? 10
              : 5

  return {
    distanceM: distanceMeters,
    fsplDb,
    rxRssiDbm: Math.round(rxRssiDbm),
    txRssiDbm: Math.round(txRssiDbm),
    linkMarginDb: Number(linkMarginDb.toFixed(1)),
    snrDb: Number(snrDb.toFixed(1)),
    linkQualityPct,
    packetLossPct,
    estimatedRttMs,
    fpvFsplDb,
    fpvRssiDbm: Math.round(fpvRssiDbm),
    fpvQualityPct,
    fpvFps,
  }
}
