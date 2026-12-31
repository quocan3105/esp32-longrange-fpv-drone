import { BLE_NUS_UUID } from '../protocol/aeroLink'
import type {
  BluetoothDeviceLike,
  BluetoothRemoteGATTCharacteristicLike,
  ExtendedNavigator,
} from '../types/webHardware'
import type { ConnectionState, DroneTransport, TransportCallbacks } from './types'

/**
 * Web Bluetooth BLE GATT Transport conforming to PROTOCOL_SPEC.md Section 1.2:
 * - Service UUID: 6e400001-b5a3-f393-e0a9-e50e24dcca9e (Nordic UART Service)
 * - RX Char (Write): 6e400002-b5a3-f393-e0a9-e50e24dcca9e
 * - TX Char (Notify): 6e400003-b5a3-f393-e0a9-e50e24dcca9e
 * - Device Name Prefix: AERO-TX-
 */
export class WebBluetoothTransport implements DroneTransport {
  public readonly kind = 'ble' as const
  public readonly label = 'Bluetooth BLE GATT (AERO-TX)'

  private state: ConnectionState = 'disconnected'
  private device: BluetoothDeviceLike | null = null
  private rxChar: BluetoothRemoteGATTCharacteristicLike | null = null
  private txChar: BluetoothRemoteGATTCharacteristicLike | null = null
  private writeQueue: Promise<void> = Promise.resolve()
  private readonly callbacks: TransportCallbacks
  private readonly nav: ExtendedNavigator
  private readonly handleNotificationBound: (ev: Event) => void
  private readonly handleDisconnectedBound: () => void

  constructor(
    callbacks: TransportCallbacks,
    nav: ExtendedNavigator = navigator as ExtendedNavigator,
  ) {
    this.callbacks = callbacks
    this.nav = nav
    this.handleNotificationBound = this.handleNotification.bind(this)
    this.handleDisconnectedBound = this.handleDisconnected.bind(this)
  }

  public static isSupported(nav: ExtendedNavigator = navigator as ExtendedNavigator): boolean {
    return typeof nav.bluetooth !== 'undefined' && typeof nav.bluetooth.requestDevice === 'function'
  }

  public getState(): ConnectionState {
    return this.state
  }

  private updateState(next: ConnectionState, detail?: string): void {
    this.state = next
    this.callbacks.onStateChange(next, detail)
  }

  public async connect(): Promise<void> {
    if (!WebBluetoothTransport.isSupported(this.nav)) {
      const msg = 'Trình duyệt không hỗ trợ Web Bluetooth BLE GATT (dùng Chrome Android/Desktop trên HTTPS hoặc localhost).'
      this.updateState('error', msg)
      throw new Error(msg)
    }

    this.updateState('connecting', 'Đang quét ESP32 BLE (AERO-TX-*)...')
    try {
      const device = await this.nav.bluetooth!.requestDevice({
        filters: [
          { namePrefix: BLE_NUS_UUID.DEVICE_PREFIX },
          { services: [BLE_NUS_UUID.SERVICE] },
        ],
        optionalServices: [BLE_NUS_UUID.SERVICE],
      })

      if (!device.gatt) {
        throw new Error('Thiết bị BLE không hỗ trợ GATT server')
      }

      device.addEventListener('gattserverdisconnected', this.handleDisconnectedBound)
      const server = await device.gatt.connect()
      const service = await server.getPrimaryService(BLE_NUS_UUID.SERVICE)
      const rxChar = await service.getCharacteristic(BLE_NUS_UUID.RX_CHAR)
      const txChar = await service.getCharacteristic(BLE_NUS_UUID.TX_CHAR)

      txChar.addEventListener('characteristicvaluechanged', this.handleNotificationBound)
      await txChar.startNotifications()

      this.device = device
      this.rxChar = rxChar
      this.txChar = txChar

      const devName = device.name || device.id
      this.updateState('connected', `BLE ${devName}`)
      this.callbacks.onLog('info', `Đã kết nối BLE GATT tới ${devName} (NUS MTU<=240B)`)
    } catch (err) {
      const msg = err instanceof Error ? err.message : String(err)
      this.updateState('error', msg)
      this.callbacks.onLog('error', `Lỗi BLE GATT: ${msg}`)
      await this.disconnect()
      throw err
    }
  }

  private handleNotification(ev: Event): void {
    const target = ev.target as BluetoothRemoteGATTCharacteristicLike | null
    const dv = target?.value
    if (!dv || dv.byteLength === 0) return
    const bytes = new Uint8Array(dv.buffer, dv.byteOffset, dv.byteLength).slice()
    this.callbacks.onData(bytes)
  }

  private handleDisconnected(): void {
    this.callbacks.onLog('warn', 'BLE GATT đã ngắt kết nối')
    this.rxChar = null
    this.txChar = null
    this.updateState('disconnected', 'BLE đã ngắt')
  }

  public async send(bytes: Uint8Array): Promise<void> {
    if (this.state !== 'connected' || !this.rxChar) {
      throw new Error('BLE GATT chưa kết nối')
    }
    const char = this.rxChar
    const data = bytes.slice()

    // Serialize BLE GATT writes & chunk to MTU-safe 240-byte slices
    const op = this.writeQueue.then(async () => {
      if (!this.rxChar) return
      for (let offset = 0; offset < data.length; offset += BLE_NUS_UUID.MAX_CHUNK_BYTES) {
        const slice = data.slice(offset, offset + BLE_NUS_UUID.MAX_CHUNK_BYTES)
        if (char.writeValueWithoutResponse && char.properties?.writeWithoutResponse !== false) {
          await char.writeValueWithoutResponse(slice)
        } else if (char.writeValueWithResponse) {
          await char.writeValueWithResponse(slice)
        } else if (char.writeValue) {
          await char.writeValue(slice)
        }
      }
    })
    this.writeQueue = op.catch(() => undefined)
    await op
  }

  public async disconnect(): Promise<void> {
    if (this.txChar) {
      this.txChar.removeEventListener('characteristicvaluechanged', this.handleNotificationBound)
      try {
        await this.txChar.stopNotifications()
      } catch {
        // Ignore stop errors if already disconnected
      }
      this.txChar = null
    }
    this.rxChar = null
    if (this.device) {
      this.device.removeEventListener('gattserverdisconnected', this.handleDisconnectedBound)
      try {
        if (this.device.gatt?.connected) {
          this.device.gatt.disconnect()
        }
      } catch {
        // Ignore disconnect errors
      }
      this.device = null
    }
    if (this.state !== 'error') {
      this.updateState('disconnected')
    }
  }
}
