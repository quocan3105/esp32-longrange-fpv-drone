import type { ExtendedNavigator, USBDeviceLike } from '../types/webHardware'
import { SUPPORTED_USB_VENDORS } from './types'
import type { ConnectionState, DroneTransport, TransportCallbacks } from './types'

export type UsbSerialChipset = 'cdc-acm' | 'cp210x' | 'ch34x' | 'ftdi'

export function detectUsbChipset(vendorId: number): UsbSerialChipset {
  switch (vendorId) {
    case SUPPORTED_USB_VENDORS.SILABS_CP210X:
      return 'cp210x'
    case SUPPORTED_USB_VENDORS.WCH_CH34X:
      return 'ch34x'
    case SUPPORTED_USB_VENDORS.FTDI:
      return 'ftdi'
    case SUPPORTED_USB_VENDORS.ESPRESSIF:
    default:
      return 'cdc-acm'
  }
}

/**
 * Computes WCH CH340/CH341 16-bit baudrate divisor register value (prescaler + counter).
 */
export function computeCh34xBaudRegisters(baudRate: number): { factor: number; divisor: number } {
  const baseClk = 48_000_000
  let factor = 3
  let clockDiv = 4
  if (baudRate <= 23500) {
    factor = 1
    clockDiv = 64
  } else if (baudRate <= 187500) {
    factor = 2
    clockDiv = 8
  }
  const count = Math.max(1, Math.min(255, Math.round(baseClk / (clockDiv * baudRate))))
  const regVal = (256 - count) & 0xff
  const value = (regVal << 8) | factor | 0x80
  return { factor: value, divisor: 0x0000 }
}

/**
 * Real Android-compatible WebUSB Serial driver supporting:
 * - ESP32-S3 Native USB-C CDC-ACM (VID 0x303A)
 * - Silicon Labs CP2102 / CP2102N (VID 0x10C4)
 * - WCH CH340 / CH341 (VID 0x1A86)
 * - FTDI FT232 (VID 0x0403)
 */
export class WebUsbTransport implements DroneTransport {
  public readonly kind = 'webusb' as const
  public readonly label = 'USB-C OTG (WebUSB Android)'

  private state: ConnectionState = 'disconnected'
  private device: USBDeviceLike | null = null
  private dataInterfaceNumber = 0
  private controlInterfaceNumber = 0
  private inEndpoint = 1
  private outEndpoint = 1
  private readLoopActive = false
  private writeQueue: Promise<void> = Promise.resolve()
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
    return typeof nav.usb !== 'undefined' && typeof nav.usb.requestDevice === 'function'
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
    if (!WebUsbTransport.isSupported(this.nav)) {
      const msg = 'Trình duyệt không hỗ trợ WebUSB (khuyên dùng Chrome trên Android hoặc Desktop).'
      this.updateState('error', msg)
      throw new Error(msg)
    }

    this.updateState('connecting', `Chọn thiết bị USB-C OTG (${this.baudRate} bps)...`)
    try {
      const device = await this.nav.usb!.requestDevice({
        filters: [
          { vendorId: SUPPORTED_USB_VENDORS.ESPRESSIF },
          { vendorId: SUPPORTED_USB_VENDORS.SILABS_CP210X },
          { vendorId: SUPPORTED_USB_VENDORS.WCH_CH34X },
          { vendorId: SUPPORTED_USB_VENDORS.FTDI },
          { classCode: 0x02 }, // Generic USB CDC-ACM
        ],
      })

      await device.open()
      if (!device.configuration && device.configurations.length > 0) {
        await device.selectConfiguration(device.configurations[0].configurationValue)
      }

      const config = device.configuration ?? device.configurations[0]
      if (!config) {
        throw new Error('Không tìm thấy USB configuration hợp lệ')
      }

      const chipset = detectUsbChipset(device.vendorId)
      this.discoverEndpoints(config.interfaces)

      if (this.controlInterfaceNumber !== this.dataInterfaceNumber) {
        await device.claimInterface(this.controlInterfaceNumber)
      }
      await device.claimInterface(this.dataInterfaceNumber)

      await this.configureSerialChipset(device, chipset, this.baudRate)

      this.device = device
      this.readLoopActive = true
      void this.runReadLoop()

      const name = device.productName || chipset.toUpperCase()
      this.updateState('connected', `WebUSB ${name} @ ${this.baudRate} bps`)
      this.callbacks.onLog(
        'info',
        `Đã kết nối WebUSB (${name}, chipset=${chipset}, IN=EP${this.inEndpoint}, OUT=EP${this.outEndpoint})`,
      )
    } catch (err) {
      const msg = err instanceof Error ? err.message : String(err)
      this.updateState('error', msg)
      this.callbacks.onLog('error', `Lỗi WebUSB: ${msg}`)
      await this.disconnect()
      throw err
    }
  }

  private discoverEndpoints(
    interfaces: NonNullable<USBDeviceLike['configuration']>['interfaces'],
  ): void {
    let foundControl = -1
    let foundData = -1
    let inEp = -1
    let outEp = -1

    for (const iface of interfaces) {
      const alt = iface.alternate
      if (alt.interfaceClass === 0x02) {
        foundControl = iface.interfaceNumber
      }
      const bulkIn = alt.endpoints.find((e) => e.direction === 'in' && e.type === 'bulk')
      const bulkOut = alt.endpoints.find((e) => e.direction === 'out' && e.type === 'bulk')
      if (bulkIn && bulkOut) {
        foundData = iface.interfaceNumber
        inEp = bulkIn.endpointNumber
        outEp = bulkOut.endpointNumber
        break
      }
    }

    if (foundData === -1 || inEp === -1 || outEp === -1) {
      throw new Error('Không tìm thấy Bulk IN/OUT endpoint trên thiết bị USB-C')
    }

    this.dataInterfaceNumber = foundData
    this.controlInterfaceNumber = foundControl !== -1 ? foundControl : foundData
    this.inEndpoint = inEp
    this.outEndpoint = outEp
  }

  private async configureSerialChipset(
    device: USBDeviceLike,
    chipset: UsbSerialChipset,
    baudRate: number,
  ): Promise<void> {
    if (chipset === 'cdc-acm') {
      // USB CDC-ACM SET_LINE_CODING (0x20): dwDTERate(4) + bCharFormat(1=0:1stop) + bParityType(1=0:none) + bDataBits(1=8)
      const lineCoding = new Uint8Array(7)
      new DataView(lineCoding.buffer).setUint32(0, baudRate, true)
      lineCoding[4] = 0
      lineCoding[5] = 0
      lineCoding[6] = 8
      await device.controlTransferOut(
        {
          requestType: 'class',
          recipient: 'interface',
          request: 0x20,
          value: 0,
          index: this.controlInterfaceNumber,
        },
        lineCoding,
      )
      // SET_CONTROL_LINE_STATE (0x22): DTR=1, RTS=1
      await device.controlTransferOut({
        requestType: 'class',
        recipient: 'interface',
        request: 0x22,
        value: 0x0003,
        index: this.controlInterfaceNumber,
      })
      return
    }

    if (chipset === 'cp210x') {
      // Enable UART
      await device.controlTransferOut({
        requestType: 'vendor',
        recipient: 'interface',
        request: 0x00,
        value: 0x0001,
        index: this.dataInterfaceNumber,
      })
      // 8N1 Line Control
      await device.controlTransferOut({
        requestType: 'vendor',
        recipient: 'interface',
        request: 0x03,
        value: 0x0800,
        index: this.dataInterfaceNumber,
      })
      // Set Baudrate (4-byte LE)
      const baudBuf = new Uint8Array(4)
      new DataView(baudBuf.buffer).setUint32(0, baudRate, true)
      await device.controlTransferOut(
        {
          requestType: 'vendor',
          recipient: 'interface',
          request: 0x1e,
          value: 0,
          index: this.dataInterfaceNumber,
        },
        baudBuf,
      )
      // Assert DTR/RTS
      await device.controlTransferOut({
        requestType: 'vendor',
        recipient: 'interface',
        request: 0x07,
        value: 0x0303,
        index: this.dataInterfaceNumber,
      })
      return
    }

    if (chipset === 'ch34x') {
      // CH340/CH341 serial init sequence
      await device.controlTransferOut({
        requestType: 'vendor',
        recipient: 'device',
        request: 0xa1,
        value: 0x0000,
        index: 0x0000,
      })
      const regs = computeCh34xBaudRegisters(baudRate)
      await device.controlTransferOut({
        requestType: 'vendor',
        recipient: 'device',
        request: 0x9a,
        value: 0x1312,
        index: regs.factor,
      })
      await device.controlTransferOut({
        requestType: 'vendor',
        recipient: 'device',
        request: 0x9a,
        value: 0x0f2c,
        index: regs.divisor,
      })
      // 8N1 + RX/TX enable
      await device.controlTransferOut({
        requestType: 'vendor',
        recipient: 'device',
        request: 0x9a,
        value: 0x2518,
        index: 0x00c3,
      })
      return
    }

    // FTDI FT232
    await device.controlTransferOut({
      requestType: 'vendor',
      recipient: 'device',
      request: 0x00,
      value: 0x0000,
      index: 0,
    })
    await device.controlTransferOut({
      requestType: 'vendor',
      recipient: 'device',
      request: 0x04,
      value: 0x0008, // 8N1
      index: 0,
    })
    const ftdiDivisor = Math.max(1, Math.round(3_000_000 / baudRate))
    await device.controlTransferOut({
      requestType: 'vendor',
      recipient: 'device',
      request: 0x03,
      value: ftdiDivisor & 0xffff,
      index: 0,
    })
  }

  private async runReadLoop(): Promise<void> {
    while (this.readLoopActive && this.device) {
      try {
        const res = await this.device.transferIn(this.inEndpoint, 512)
        if (res.status === 'ok' && res.data && res.data.byteLength > 0) {
          const chunk = new Uint8Array(
            res.data.buffer,
            res.data.byteOffset,
            res.data.byteLength,
          )
          this.callbacks.onData(chunk.slice())
        }
      } catch (err) {
        if (this.readLoopActive) {
          const msg = err instanceof Error ? err.message : String(err)
          this.callbacks.onLog('warn', `WebUSB mất kết nối: ${msg}`)
          this.updateState('disconnected', 'USB-C đã ngắt')
        }
        break
      }
    }
  }

  public async send(bytes: Uint8Array): Promise<void> {
    if (this.state !== 'connected' || !this.device) {
      throw new Error('WebUSB chưa kết nối')
    }
    const dev = this.device
    const payload = bytes.slice()
    const op = this.writeQueue.then(async () => {
      if (!this.device) return
      await dev.transferOut(this.outEndpoint, payload)
    })
    this.writeQueue = op.catch(() => undefined)
    await op
  }

  public async disconnect(): Promise<void> {
    this.readLoopActive = false
    if (this.device) {
      try {
        await this.device.releaseInterface(this.dataInterfaceNumber)
      } catch {
        // Ignore release errors
      }
      if (this.controlInterfaceNumber !== this.dataInterfaceNumber) {
        try {
          await this.device.releaseInterface(this.controlInterfaceNumber)
        } catch {
          // Ignore release errors
        }
      }
      try {
        await this.device.close()
      } catch {
        // Ignore close errors
      }
      this.device = null
    }
    if (this.state !== 'error') {
      this.updateState('disconnected')
    }
  }
}
