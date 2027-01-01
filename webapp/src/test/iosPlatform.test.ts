import { describe, expect, it } from 'vitest'
import type { ExtendedNavigator } from '../types/webHardware'
import { DEFAULT_TX_WIFI_AP_WS_URL, detectClientPlatform } from '../utils/platform'

describe('iPhone 12 Pro & Multi-Platform Compatibility Detection', () => {
  it('identifies iPhone 12 Pro iOS Safari and recommends Wi-Fi SoftAP WebSocket transport', () => {
    const iphoneSafariUa =
      'Mozilla/5.0 (iPhone; CPU iPhone OS 18_2 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.2 Mobile/15E148 Safari/604.1'
    const fakeNav = {} as ExtendedNavigator
    const info = detectClientPlatform(iphoneSafariUa, fakeNav)

    expect(info.isIOS).toBe(true)
    expect(info.kind).toBe('ios_safari')
    expect(info.supportsWebUsb).toBe(false)
    expect(info.supportsWebSerial).toBe(false)
    expect(info.supportsWebBluetooth).toBe(false)
    expect(info.recommendedTransport).toBe('wifi_ap')
    expect(DEFAULT_TX_WIFI_AP_WS_URL).toBe('ws://192.168.4.1:81/ws')
  })

  it('identifies Bluefy Web BLE browser on iPhone and enables BLE GATT recommendation', () => {
    const iphoneUa =
      'Mozilla/5.0 (iPhone; CPU iPhone OS 18_2 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148'
    const fakeNav = {
      bluetooth: { requestDevice: async () => ({}) },
    } as unknown as ExtendedNavigator
    const info = detectClientPlatform(iphoneUa, fakeNav)

    expect(info.isIOS).toBe(true)
    expect(info.kind).toBe('ios_bluefy')
    expect(info.supportsWebBluetooth).toBe(true)
    expect(info.recommendedTransport).toBe('ble')
  })

  it('identifies Android Chrome with WebUSB support', () => {
    const androidUa =
      'Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36'
    const fakeNav = {
      usb: { requestDevice: async () => ({}), getDevices: async () => [] },
      bluetooth: { requestDevice: async () => ({}) },
    } as unknown as ExtendedNavigator
    const info = detectClientPlatform(androidUa, fakeNav)

    expect(info.isAndroid).toBe(true)
    expect(info.kind).toBe('android')
    expect(info.supportsWebUsb).toBe(true)
    expect(info.recommendedTransport).toBe('webusb')
  })
})
