import type { ConnectionState, DroneTransport, TransportCallbacks } from './types'

export class WebSocketTransport implements DroneTransport {
  public readonly kind = 'websocket' as const
  public readonly label = 'WebSocket HIL Bridge'

  private state: ConnectionState = 'disconnected'
  private ws: WebSocket | null = null
  private url: string
  private readonly callbacks: TransportCallbacks

  constructor(callbacks: TransportCallbacks, url = 'ws://localhost:8765') {
    this.callbacks = callbacks
    this.url = url
  }

  public setUrl(url: string): void {
    this.url = url
  }

  public getUrl(): string {
    return this.url
  }

  public getState(): ConnectionState {
    return this.state
  }

  private updateState(next: ConnectionState, detail?: string): void {
    this.state = next
    this.callbacks.onStateChange(next, detail)
  }

  public async connect(): Promise<void> {
    this.updateState('connecting', `Đang nối ${this.url}...`)
    await new Promise<void>((resolve, reject) => {
      try {
        const ws = new WebSocket(this.url)
        ws.binaryType = 'arraybuffer'
        this.ws = ws

        ws.onopen = () => {
          this.updateState('connected', `WS ${this.url}`)
          this.callbacks.onLog('info', `Đã nối WebSocket HIL Bridge: ${this.url}`)
          resolve()
        }

        ws.onmessage = (ev: MessageEvent) => {
          if (ev.data instanceof ArrayBuffer) {
            this.callbacks.onData(new Uint8Array(ev.data))
          }
        }

        ws.onerror = () => {
          const msg = `Không thể kết nối WebSocket tới ${this.url}`
          this.updateState('error', msg)
          this.callbacks.onLog('error', msg)
          reject(new Error(msg))
        }

        ws.onclose = () => {
          if (this.state === 'connected') {
            this.updateState('disconnected', 'WebSocket đã đóng')
            this.callbacks.onLog('warn', 'WebSocket HIL Bridge đã đóng kết nối')
          }
        }
      } catch (err) {
        const msg = err instanceof Error ? err.message : String(err)
        this.updateState('error', msg)
        reject(err)
      }
    })
  }

  public async send(bytes: Uint8Array): Promise<void> {
    if (this.state !== 'connected' || !this.ws || this.ws.readyState !== WebSocket.OPEN) {
      throw new Error('WebSocket HIL chưa kết nối')
    }
    const copy = new Uint8Array(bytes.byteLength)
    copy.set(bytes)
    this.ws.send(copy)
  }

  public async disconnect(): Promise<void> {
    if (this.ws) {
      try {
        this.ws.close()
      } catch {
        // Ignore close error
      }
      this.ws = null
    }
    if (this.state !== 'error') {
      this.updateState('disconnected')
    }
  }
}
