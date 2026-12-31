import { describe, expect, it, vi } from 'vitest'
import { BLE_NUS_UUID } from '../protocol/aeroLink'
import { WebBluetoothTransport } from '../transports/webBluetoothTransport'
import { WebSerialTransport } from '../transports/webSerialTransport'
import { WebUsbTransport, computeCh34xBaudRegisters, detectUsbChipset } from '../transports/webUsbTransport'
import type {
  BluetoothRemoteGATTCharacteristicLike,
  ExtendedNavigator,
  USBControlTransferParametersLike,
  USBDeviceLike,
} from '../types/webHardware'

function makeMockUsbDevice(vendorId: number, productName: string) {
  const controlCalls: Array<{ setup: USBControlTransferParametersLike; data?: Uint8Array }> = []
  const outCalls: Uint8Array[] = []
  let readResolved = false

  const device: USBDeviceLike = {
    vendorId,
    productId: 0x1001,
    productName,
    opened: true,
    configuration: {
      configurationValue: 1,
      interfaces: [
        {
          interfaceNumber: 0,
          claimed: false,
          alternate: {
            alternateSetting: 0,
            interfaceClass: vendorId === 0x303a ? 0x02 : 0xff,
            interfaceSubclass: 0,
            interfaceProtocol: 0,
            endpoints:
              vendorId === 0x303a
                ? []
                : [
                    { endpointNumber: 1, direction: 'in', type: 'bulk', packetSize: 64 },
                    { endpointNumber: 2, direction: 'out', type: 'bulk', packetSize: 64 },
                  ],
          },
          alternates: [],
        },
        ...(vendorId === 0x303a
          ? [
              {
                interfaceNumber: 1,
                claimed: false,
                alternate: {
                  alternateSetting: 0,
                  interfaceClass: 0x0a,
                  interfaceSubclass: 0,
                  interfaceProtocol: 0,
                  endpoints: [
                    { endpointNumber: 2, direction: 'in' as const, type: 'bulk' as const, packetSize: 64 },
                    { endpointNumber: 3, direction: 'out' as const, type: 'bulk' as const, packetSize: 64 },
                  ],
                },
                alternates: [],
              },
            ]
          : []),
      ],
    },
    configurations: [],
    open: vi.fn(async () => undefined),
    close: vi.fn(async () => undefined),
    selectConfiguration: vi.fn(async () => undefined),
    claimInterface: vi.fn(async () => undefined),
    releaseInterface: vi.fn(async () => undefined),
    controlTransferOut: vi.fn(async (setup, data) => {
      controlCalls.push({
        setup,
        data: data instanceof Uint8Array ? data.slice() : undefined,
      })
      return { bytesWritten: data ? (data as ArrayBufferView).byteLength : 0, status: 'ok' as const }
    }),
    transferIn: vi.fn(async () => {
      if (!readResolved) {
        readResolved = true
        const buf = Uint8Array.from([0xaa, 0x55, 0x44, 0x00])
        return { status: 'ok' as const, data: new DataView(buf.buffer) }
      }
      return await new Promise<never>(() => undefined)
    }),
    transferOut: vi.fn(async (_ep, data) => {
      const view = data as Uint8Array
      outCalls.push(view.slice())
      return { bytesWritten: view.byteLength, status: 'ok' as const }
    }),
  }

  return { device, controlCalls, outCalls }
}

describe('Hardware Transport Drivers (WebUSB, BLE GATT, WebSerial)', () => {
  it('identifies ESP32-S3 CDC-ACM, CP2102N, CH340, and FTDI USB chipsets', () => {
    expect(detectUsbChipset(0x303a)).toBe('cdc-acm')
    expect(detectUsbChipset(0x10c4)).toBe('cp210x')
    expect(detectUsbChipset(0x1a86)).toBe('ch34x')
    expect(detectUsbChipset(0x0403)).toBe('ftdi')
    expect(computeCh34xBaudRegisters(921600).factor).toBeGreaterThan(0)
  })

  it('configures ESP32-S3 CDC-ACM and CP2102N via WebUSB control transfers and sends frames', async () => {
    for (const [vid, name, expectedReq] of [
      [0x303a, 'ESP32-S3 CDC', 0x20],
      [0x10c4, 'CP2102N Bridge', 0x1e],
      [0x1a86, 'CH340C Bridge', 0x9a],
    ] as const) {
      const { device, controlCalls, outCalls } = makeMockUsbDevice(vid, name)
      const received: Uint8Array[] = []
      const fakeNav = {
        usb: {
          requestDevice: vi.fn(async () => device),
          getDevices: vi.fn(async () => [device]),
        },
      } as unknown as ExtendedNavigator

      const usb = new WebUsbTransport(
        {
          onData: (chunk) => received.push(chunk),
          onStateChange: () => undefined,
          onLog: () => undefined,
        },
        921600,
        fakeNav,
      )

      await usb.connect()
      expect(usb.getState()).toBe('connected')
      expect(controlCalls.some((c) => c.setup.request === expectedReq)).toBe(true)

      await usb.send(Uint8Array.from([0xaa, 0x55, 0x41]))
      expect(outCalls).toHaveLength(1)
      expect(Array.from(outCalls[0])).toEqual([0xaa, 0x55, 0x41])
      expect(received.length).toBeGreaterThanOrEqual(1)

      await usb.disconnect()
      expect(usb.getState()).toBe('disconnected')
    }
  })

  it('connects BLE GATT Nordic UART Service, chunks writes <= 240B, and receives notifications', async () => {
    const writes: Uint8Array[] = []
    const txTarget = new EventTarget()
    const rxChar = Object.assign(new EventTarget(), {
      uuid: BLE_NUS_UUID.RX_CHAR,
      properties: { writeWithoutResponse: true },
      startNotifications: vi.fn(async () => rxChar),
      stopNotifications: vi.fn(async () => rxChar),
      writeValueWithoutResponse: vi.fn(async (buf: BufferSource) => {
        writes.push(new Uint8Array((buf as Uint8Array).buffer, (buf as Uint8Array).byteOffset, (buf as Uint8Array).byteLength).slice())
      }),
    }) as unknown as BluetoothRemoteGATTCharacteristicLike

    const txChar = Object.assign(txTarget, {
      uuid: BLE_NUS_UUID.TX_CHAR,
      value: new DataView(Uint8Array.from([0xaa, 0x55, 0x48, 0x01]).buffer),
      startNotifications: vi.fn(async () => txChar),
      stopNotifications: vi.fn(async () => txChar),
    }) as unknown as BluetoothRemoteGATTCharacteristicLike

    const mockDevice = Object.assign(new EventTarget(), {
      id: 'esp32-ble-01',
      name: 'AERO-TX-01',
      gatt: {
        connected: true,
        connect: vi.fn(async () => mockDevice.gatt!),
        disconnect: vi.fn(() => undefined),
        getPrimaryService: vi.fn(async (uuid: string) => {
          expect(uuid).toBe(BLE_NUS_UUID.SERVICE)
          return {
            uuid,
            getCharacteristic: vi.fn(async (cuuid: string) =>
              cuuid === BLE_NUS_UUID.RX_CHAR ? rxChar : txChar,
            ),
          }
        }),
      },
    })

    const fakeNav = {
      bluetooth: {
        requestDevice: vi.fn(async () => mockDevice),
      },
    } as unknown as ExtendedNavigator

    const received: Uint8Array[] = []
    const ble = new WebBluetoothTransport(
      {
        onData: (chunk) => received.push(chunk),
        onStateChange: () => undefined,
        onLog: () => undefined,
      },
      fakeNav,
    )

    await ble.connect()
    expect(ble.getState()).toBe('connected')

    // Send 520-byte buffer -> MUST chunk into 240 + 240 + 40 = 3 MTU-safe BLE writes!
    const largeBuf = new Uint8Array(520).fill(0x5a)
    await ble.send(largeBuf)
    expect(writes.map((w) => w.length)).toEqual([240, 240, 40])

    // Simulate incoming BLE notification
    txTarget.dispatchEvent(new Event('characteristicvaluechanged'))
    expect(received).toHaveLength(1)
    expect(Array.from(received[0])).toEqual([0xaa, 0x55, 0x48, 0x01])

    await ble.disconnect()
    expect(ble.getState()).toBe('disconnected')
  })

  it('connects and writes frames via Desktop WebSerialTransport', async () => {
    const written: Uint8Array[] = []
    const writable = new WritableStream<Uint8Array>({
      write(chunk) {
        written.push(chunk.slice())
      },
    })
    const readable = new ReadableStream<Uint8Array>({
      start(controller) {
        controller.enqueue(Uint8Array.from([0xaa, 0x55, 0x44, 0x00]))
      },
    })

    const fakePort = {
      readable,
      writable,
      getInfo: () => ({ usbVendorId: 0x303a, usbProductId: 0x1001 }),
      open: vi.fn(async () => undefined),
      close: vi.fn(async () => undefined),
    }

    const fakeNav = {
      serial: {
        requestPort: vi.fn(async () => fakePort),
        getPorts: vi.fn(async () => [fakePort]),
      },
    } as unknown as ExtendedNavigator

    const received: Uint8Array[] = []
    const serial = new WebSerialTransport(
      {
        onData: (chunk) => received.push(chunk),
        onStateChange: () => undefined,
        onLog: () => undefined,
      },
      2000000,
      fakeNav,
    )

    await serial.connect()
    expect(serial.getState()).toBe('connected')
    expect(fakePort.open).toHaveBeenCalledWith(expect.objectContaining({ baudRate: 2000000 }))

    await serial.send(Uint8Array.from([1, 2, 3]))
    expect(written).toHaveLength(1)
    expect(Array.from(written[0])).toEqual([1, 2, 3])

    await serial.disconnect()
    expect(serial.getState()).toBe('disconnected')
  })
})
