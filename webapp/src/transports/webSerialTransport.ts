import type { ExtendedNavigator, SerialPortLike } from '../types/webHardware'
import { SUPPORTED_USB_VENDORS } from './types'
import type { ConnectionState, DroneTransport, TransportCallbacks } from './types'

export class WebSerialTransport implements DroneTransport {
  public readonly kind = 'webserial' as const
  public readonly label = 'USB-C Serial (Desktop)'

  private state: ConnectionState = 'disconnected'
  private port: SerialPortLike | null = null
  private reader: ReadableStreamDefaultReader<Uint8Array> | null = null
  private writer: WritableStreamDefaultWriter<Uint8Array> | null = null
  private readLoopActive = false
  private baudRate: number
  private readonly callbacks: TransportCallbacks
  private readonly nav: ExtendedNavigator

  constructor(
    callbacks: TransportCallbacks,
    baudRate = 921600,
    nav: ExtendedNavigator = navigator as ExtendedNavigator,
  ) {
    this.callbacks = callbacks
    this.baudRate = baudRate
    this.nav = nav
  }

  public static isSupported(nav: ExtendedNavigator = navigator as ExtendedNavigator): boolean {
    return typeof nav.serial !== 'undefined' && typeof nav.serial.requestPort === 'function'
  }

  public setBaudRate(baudRate: number): void {
    this.baudRate = baudRate
  }

  public getState(): ConnectionState {
    return this.state
  }

  private updateState(next: ConnectionState, detail?: string): void {
    this.state = next
    this.callbacks.onStateChange(next, detail)
  }

  public async connect(): Promise<void> {
    if (!WebSerialTransport.isSupported(this.nav)) {
      const msg = 'Trình duyệt không hỗ trợ Web Serial API (dùng Chrome/Edge Desktop hoặc chọn WebUSB trên Android).'
      this.updateState('error', msg)
      throw new Error(msg)
    }

    this.updateState('connecting', `Chọn cổng USB-C (${this.baudRate} bps)...`)
    try {
      const port = await this.nav.serial!.requestPort({
        filters: [
          { usbVendorId: SUPPORTED_USB_VENDORS.ESPRESSIF },
          { usbVendorId: SUPPORTED_USB_VENDORS.SILABS_CP210X },
          { usbVendorId: SUPPORTED_USB_VENDORS.WCH_CH34X },
          { usbVendorId: SUPPORTED_USB_VENDORS.FTDI },
        ],
      })
      await port.open({
        baudRate: this.baudRate,
        dataBits: 8,
        stopBits: 1,
        parity: 'none',
        flowControl: 'none',
        bufferSize: 16384,
      })

      this.port = port
      const info = port.getInfo()
      const vidHex = info.usbVendorId ? `0x${info.usbVendorId.toString(16).toUpperCase()}` : 'USB'
      if (port.writable) {
        this.writer = port.writable.getWriter()
      }
      if (port.readable) {
        this.reader = port.readable.getReader()
        this.readLoopActive = true
        void this.runReadLoop()
      }

      this.updateState('connected', `WebSerial ${vidHex} @ ${this.baudRate} bps`)
      this.callbacks.onLog('info', `Đã kết nối WebSerial (${vidHex}, ${this.baudRate} bps)`)
    } catch (err) {
      const msg = err instanceof Error ? err.message : String(err)
      this.updateState('error', msg)
      this.callbacks.onLog('error', `Lỗi kết nối WebSerial: ${msg}`)
      await this.disconnect()
      throw err
    }
  }

  private async runReadLoop(): Promise<void> {
    while (this.readLoopActive && this.reader) {
      try {
        const { value, done } = await this.reader.read()
        if (done) break
        if (value && value.length > 0) {
          this.callbacks.onData(value)
        }
      } catch (err) {
        if (this.readLoopActive) {
          const msg = err instanceof Error ? err.message : String(err)
          this.callbacks.onLog('warn', `WebSerial đọc lỗi / đã rút cáp: ${msg}`)
          this.updateState('disconnected', 'Mất kết nối USB-C')
        }
        break
      }
    }
  }

  public async send(bytes: Uint8Array): Promise<void> {
    if (this.state !== 'connected' || !this.writer) {
      throw new Error('WebSerial chưa kết nối')
    }
    await this.writer.write(bytes)
  }

  public async disconnect(): Promise<void> {
    this.readLoopActive = false
    if (this.reader) {
      try {
        await this.reader.cancel()
      } catch {
        // Ignore cancel errors during teardown
      }
      try {
        this.reader.releaseLock()
      } catch {
        // Ignore lock release errors
      }
      this.reader = null
    }
    if (this.writer) {
      try {
        this.writer.releaseLock()
      } catch {
        // Ignore lock release errors
      }
      this.writer = null
    }
    if (this.port) {
      try {
        await this.port.close()
      } catch {
        // Ignore close errors
      }
      this.port = null
    }
    if (this.state !== 'error') {
      this.updateState('disconnected')
    }
  }
}
