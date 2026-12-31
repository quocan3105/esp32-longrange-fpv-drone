// Strict TypeScript ambient interfaces for Web Serial, WebUSB, and Web Bluetooth APIs

export interface SerialPortFilter {
  usbVendorId?: number
  usbProductId?: number
}

export interface SerialOptions {
  baudRate: number
  dataBits?: 7 | 8
  stopBits?: 1 | 2
  parity?: 'none' | 'even' | 'odd'
  bufferSize?: number
  flowControl?: 'none' | 'hardware'
}

export interface SerialPortLike {
  readonly readable: ReadableStream<Uint8Array> | null
  readonly writable: WritableStream<Uint8Array> | null
  getInfo(): { usbVendorId?: number; usbProductId?: number }
  open(options: SerialOptions): Promise<void>
  close(): Promise<void>
}

export interface SerialNavigatorLike {
  requestPort(options?: { filters?: SerialPortFilter[] }): Promise<SerialPortLike>
  getPorts(): Promise<SerialPortLike[]>
}

export interface USBEndpointLike {
  endpointNumber: number
  direction: 'in' | 'out'
  type: 'bulk' | 'interrupt' | 'isochronous'
  packetSize: number
}

export interface USBAlternateInterfaceLike {
  alternateSetting: number
  interfaceClass: number
  interfaceSubclass: number
  interfaceProtocol: number
  endpoints: USBEndpointLike[]
}

export interface USBInterfaceLike {
  interfaceNumber: number
  alternate: USBAlternateInterfaceLike
  alternates: USBAlternateInterfaceLike[]
  claimed: boolean
}

export interface USBConfigurationLike {
  configurationValue: number
  interfaces: USBInterfaceLike[]
}

export interface USBControlTransferParametersLike {
  requestType: 'standard' | 'class' | 'vendor'
  recipient: 'device' | 'interface' | 'endpoint' | 'other'
  request: number
  value: number
  index: number
}

export interface USBInTransferResultLike {
  data?: DataView
  status: 'ok' | 'stall' | 'babble'
}

export interface USBOutTransferResultLike {
  bytesWritten: number
  status: 'ok' | 'stall' | 'babble'
}

export interface USBDeviceLike {
  readonly vendorId: number
  readonly productId: number
  readonly productName?: string
  readonly manufacturerName?: string
  readonly opened: boolean
  readonly configuration: USBConfigurationLike | null
  readonly configurations: USBConfigurationLike[]
  open(): Promise<void>
  close(): Promise<void>
  selectConfiguration(configurationValue: number): Promise<void>
  claimInterface(interfaceNumber: number): Promise<void>
  releaseInterface(interfaceNumber: number): Promise<void>
  controlTransferOut(
    setup: USBControlTransferParametersLike,
    data?: BufferSource,
  ): Promise<USBOutTransferResultLike>
  transferIn(endpointNumber: number, length: number): Promise<USBInTransferResultLike>
  transferOut(endpointNumber: number, data: BufferSource): Promise<USBOutTransferResultLike>
}

export interface USBNavigatorLike {
  requestDevice(options: {
    filters: Array<{ vendorId?: number; productId?: number; classCode?: number }>
  }): Promise<USBDeviceLike>
  getDevices(): Promise<USBDeviceLike[]>
}

export interface BluetoothRemoteGATTCharacteristicLike extends EventTarget {
  readonly uuid: string
  readonly value?: DataView
  readonly properties?: {
    writeWithoutResponse?: boolean
    write?: boolean
    notify?: boolean
  }
  startNotifications(): Promise<BluetoothRemoteGATTCharacteristicLike>
  stopNotifications(): Promise<BluetoothRemoteGATTCharacteristicLike>
  writeValueWithoutResponse?(value: BufferSource): Promise<void>
  writeValueWithResponse?(value: BufferSource): Promise<void>
  writeValue?(value: BufferSource): Promise<void>
}

export interface BluetoothRemoteGATTServiceLike {
  readonly uuid: string
  getCharacteristic(uuid: string): Promise<BluetoothRemoteGATTCharacteristicLike>
}

export interface BluetoothRemoteGATTServerLike {
  readonly connected: boolean
  connect(): Promise<BluetoothRemoteGATTServerLike>
  disconnect(): void
  getPrimaryService(uuid: string): Promise<BluetoothRemoteGATTServiceLike>
}

export interface BluetoothDeviceLike extends EventTarget {
  readonly id: string
  readonly name?: string
  readonly gatt?: BluetoothRemoteGATTServerLike
}

export interface BluetoothNavigatorLike {
  requestDevice(options: {
    filters?: Array<{ namePrefix?: string; services?: string[] }>
    optionalServices?: string[]
    acceptAllDevices?: boolean
  }): Promise<BluetoothDeviceLike>
}

export interface ExtendedNavigator extends Navigator {
  serial?: SerialNavigatorLike
  usb?: USBNavigatorLike
  bluetooth?: BluetoothNavigatorLike
}
