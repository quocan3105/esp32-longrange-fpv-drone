export type TransportKind = 'simulator' | 'webusb' | 'webserial' | 'ble' | 'websocket'

export type ConnectionState = 'disconnected' | 'connecting' | 'connected' | 'error'

export interface TransportCallbacks {
  onData: (chunk: Uint8Array) => void
  onStateChange: (state: ConnectionState, detail?: string) => void
  onLog: (level: 'info' | 'warn' | 'error', message: string) => void
}

export interface DroneTransport {
  readonly kind: TransportKind
  readonly label: string
  getState(): ConnectionState
  connect(): Promise<void>
  disconnect(): Promise<void>
  send(bytes: Uint8Array): Promise<void>
}

export const SUPPORTED_USB_VENDORS = {
  ESPRESSIF: 0x303a, // ESP32-S3 / ESP32-C3 Native USB CDC-ACM
  SILABS_CP210X: 0x10c4, // CP2102 / CP2102N
  WCH_CH34X: 0x1a86, // CH340 / CH341
  FTDI: 0x0403, // FT232RL / FT232H
} as const
