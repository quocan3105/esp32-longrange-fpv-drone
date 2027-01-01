import type { ExtendedNavigator } from '../types/webHardware'
import { WebBluetoothTransport } from '../transports/webBluetoothTransport'
import { WebSerialTransport } from '../transports/webSerialTransport'
import { WebUsbTransport } from '../transports/webUsbTransport'

export const DEFAULT_TX_WIFI_AP_WS_URL = 'ws://192.168.4.1:81/ws'
export const DEFAULT_TX_WIFI_AP_SSID = 'AERO-TX-AP'

export type PlatformKind = 'ios_safari' | 'ios_bluefy' | 'android' | 'desktop'

export interface ClientPlatformInfo {
  kind: PlatformKind
  isIOS: boolean
  isAndroid: boolean
  supportsWebUsb: boolean
  supportsWebSerial: boolean
  supportsWebBluetooth: boolean
  supportsWifiWebSocket: boolean
  recommendedTransport: 'wifi_ap' | 'ble' | 'webusb' | 'webserial'
  summaryVi: string
}

export function detectClientPlatform(
  userAgent: string = typeof navigator !== 'undefined' ? navigator.userAgent : '',
  nav: ExtendedNavigator = (typeof navigator !== 'undefined' ? navigator : {}) as ExtendedNavigator,
): ClientPlatformInfo {
  const ua = userAgent || ''
  const isIPhoneOrIPad =
    /iPhone|iPad|iPod/i.test(ua) ||
    (/Macintosh/i.test(ua) && typeof nav.maxTouchPoints === 'number' && nav.maxTouchPoints > 1)
  const isAndroid = /Android/i.test(ua)

  const supportsWebUsb = WebUsbTransport.isSupported(nav)
  const supportsWebSerial = WebSerialTransport.isSupported(nav)
  const supportsWebBluetooth = WebBluetoothTransport.isSupported(nav)
  const supportsWifiWebSocket = typeof WebSocket !== 'undefined'

  if (isIPhoneOrIPad) {
    if (supportsWebBluetooth) {
      return {
        kind: 'ios_bluefy',
        isIOS: true,
        isAndroid: false,
        supportsWebUsb,
        supportsWebSerial,
        supportsWebBluetooth: true,
        supportsWifiWebSocket,
        recommendedTransport: 'ble',
        summaryVi:
          'Phát hiện iOS (Bluefy BLE): hỗ trợ không dây BLE GATT (AERO-TX-01) và Wi-Fi SoftAP (ws://192.168.4.1:81/ws).',
      }
    }
    return {
      kind: 'ios_safari',
      isIOS: true,
      isAndroid: false,
      supportsWebUsb: false,
      supportsWebSerial: false,
      supportsWebBluetooth: false,
      supportsWifiWebSocket,
      recommendedTransport: 'wifi_ap',
      summaryVi:
        'iPhone / iOS Safari chặn WebUSB, WebSerial & WebBluetooth. Dùng kết nối Wi-Fi SoftAP AERO-TX-AP (ws://192.168.4.1:81/ws) chạy trực tiếp trên Safari, hoặc mở bằng app Bluefy để dùng BLE GATT.',
    }
  }

  if (isAndroid) {
    return {
      kind: 'android',
      isIOS: false,
      isAndroid: true,
      supportsWebUsb,
      supportsWebSerial,
      supportsWebBluetooth,
      supportsWifiWebSocket,
      recommendedTransport: supportsWebUsb ? 'webusb' : 'ble',
      summaryVi: 'Android Chrome: hỗ trợ đầy đủ USB-C OTG (WebUSB), BLE GATT, và Wi-Fi SoftAP.',
    }
  }

  return {
    kind: 'desktop',
    isIOS: false,
    isAndroid: false,
    supportsWebUsb,
    supportsWebSerial,
    supportsWebBluetooth,
    supportsWifiWebSocket,
    recommendedTransport: supportsWebSerial ? 'webserial' : 'webusb',
    summaryVi: 'Desktop: hỗ trợ USB-C WebSerial, WebUSB, BLE GATT, và Wi-Fi/WebSocket HIL.',
  }
}
