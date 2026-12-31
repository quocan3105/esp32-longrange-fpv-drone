import { useEffect, useMemo, useRef, useState } from 'react'
import type { AssembledVideoFrame } from '../protocol/aeroLink'
import type { DroneState } from '../simulator/flightPhysics'
import { renderFpvScene } from '../simulator/fpvSceneRenderer'
import type { RfLinkMetrics } from '../simulator/rfLinkBudget'

export type FpvVideoSource = 'simulator' | 'serial_chunk' | 'uvc'

interface FpvViewportProps {
  source: FpvVideoSource
  drone: DroneState
  rf: RfLinkMetrics
  latestChunkFrame: AssembledVideoFrame | null
  uvcDeviceId: string | null
  onSnapshotReady?: (captureFn: () => string | null) => void
  onUvcError?: (msg: string) => void
}

function bytesToBase64(bytes: Uint8Array): string {
  let binary = ''
  const chunkSize = 0x8000
  for (let i = 0; i < bytes.length; i += chunkSize) {
    const slice = bytes.subarray(i, Math.min(i + chunkSize, bytes.length))
    for (let j = 0; j < slice.length; j++) {
      binary += String.fromCharCode(slice[j])
    }
  }
  return btoa(binary)
}

export function FpvViewport({
  source,
  drone,
  rf,
  latestChunkFrame,
  uvcDeviceId,
  onSnapshotReady,
  onUvcError,
}: FpvViewportProps) {
  const canvasRef = useRef<HTMLCanvasElement | null>(null)
  const videoRef = useRef<HTMLVideoElement | null>(null)
  const droneRef = useRef(drone)
  const rfRef = useRef(rf)
  const [uvcStreamReady, setUvcStreamReady] = useState(false)

  useEffect(() => {
    droneRef.current = drone
    rfRef.current = rf
  }, [drone, rf])

  // Derive data URL cleanly from decoded 0x03 VIDEO_CHUNK JPEG bytes (zero leaks, works everywhere)
  const chunkUrl = useMemo(() => {
    if (source !== 'serial_chunk' || !latestChunkFrame || latestChunkFrame.bytes.length === 0) {
      return null
    }
    return `data:image/jpeg;base64,${bytesToBase64(latestChunkFrame.bytes)}`
  }, [source, latestChunkFrame])

  const isUvcLive = source === 'uvc' && uvcStreamReady

  // Register snapshot function
  useEffect(() => {
    if (!onSnapshotReady) return
    onSnapshotReady(() => {
      if (source === 'simulator' && canvasRef.current) {
        return canvasRef.current.toDataURL('image/png')
      }
      if (source === 'uvc' && videoRef.current && videoRef.current.videoWidth > 0) {
        const tmp = document.createElement('canvas')
        tmp.width = videoRef.current.videoWidth
        tmp.height = videoRef.current.videoHeight
        const ctx = tmp.getContext('2d')
        if (!ctx) return null
        ctx.drawImage(videoRef.current, 0, 0)
        return tmp.toDataURL('image/png')
      }
      return chunkUrl
    })
  }, [onSnapshotReady, source, chunkUrl])

  // Simulator Canvas 60FPS loop
  useEffect(() => {
    if (source !== 'simulator') return
    const canvas = canvasRef.current
    if (!canvas) return
    const ctx = canvas.getContext('2d')
    if (!ctx) return

    let rafId = 0

    const resize = () => {
      const rect = canvas.getBoundingClientRect()
      const dpr = Math.min(window.devicePixelRatio || 1, 2)
      const nextW = Math.max(320, Math.round(rect.width * dpr))
      const nextH = Math.max(180, Math.round(rect.height * dpr))
      if (canvas.width !== nextW || canvas.height !== nextH) {
        canvas.width = nextW
        canvas.height = nextH
      }
    }

    resize()
    window.addEventListener('resize', resize)

    const loop = (ts: number) => {
      resize()
      renderFpvScene(ctx, canvas.width, canvas.height, droneRef.current, rfRef.current, ts)
      rafId = requestAnimationFrame(loop)
    }

    rafId = requestAnimationFrame(loop)
    return () => {
      cancelAnimationFrame(rafId)
      window.removeEventListener('resize', resize)
    }
  }, [source])

  // USB UVC Video Capture (5.8GHz VRX + UVC Grabber via getUserMedia)
  useEffect(() => {
    if (source !== 'uvc') return
    let cancelled = false
    let stream: MediaStream | null = null

    const startUvc = async () => {
      if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
        onUvcError?.('Trình duyệt không hỗ trợ getUserMedia cho USB UVC capture.')
        return
      }
      try {
        stream = await navigator.mediaDevices.getUserMedia({
          video: uvcDeviceId
            ? { deviceId: { exact: uvcDeviceId }, width: { ideal: 1280 }, height: { ideal: 720 } }
            : { width: { ideal: 1280 }, height: { ideal: 720 } },
          audio: false,
        })
        if (cancelled) {
          stream.getTracks().forEach((t) => t.stop())
          return
        }
        if (videoRef.current) {
          videoRef.current.srcObject = stream
          await videoRef.current.play().catch(() => undefined)
        }
        setUvcStreamReady(true)
      } catch (err) {
        const msg = err instanceof Error ? err.message : String(err)
        onUvcError?.(`Không thể mở USB UVC Camera: ${msg}`)
        setUvcStreamReady(false)
      }
    }

    void startUvc()

    return () => {
      cancelled = true
      if (stream) {
        stream.getTracks().forEach((t) => t.stop())
      }
    }
  }, [source, uvcDeviceId, onUvcError])

  return (
    <div className="fpv-viewport" data-testid="fpv-viewport" data-source={source}>
      {source === 'simulator' && (
        <canvas
          ref={canvasRef}
          className="fpv-canvas"
          id="fpv-simulator-canvas"
          aria-label="FPV Simulated Camera Feed"
        />
      )}

      {source === 'serial_chunk' && (
        <div className="fpv-stream-container">
          {chunkUrl ? (
            <img
              src={chunkUrl}
              alt="ESP32 Binary VIDEO_CHUNK FPV Stream"
              className="fpv-chunk-image"
              id="fpv-chunk-image"
            />
          ) : (
            <div className="fpv-empty-state">
              <div className="fpv-empty-title">AWAITING AERO-LINK 0x03 VIDEO_CHUNK</div>
              <p className="fpv-empty-desc">
                Đang chờ khung hình JPEG/MJPEG phân mảnh từ ESP32 TX qua USB-C / BLE.
                Bạn có thể mở ngăn RF Lab để bơm gói thử nghiệm <code>0x03 VIDEO_CHUNK</code>.
              </p>
            </div>
          )}
        </div>
      )}

      {source === 'uvc' && (
        <div className="fpv-stream-container">
          <video
            ref={videoRef}
            className="fpv-uvc-video"
            id="fpv-uvc-video"
            autoPlay
            playsInline
            muted
          />
          {!isUvcLive && (
            <div className="fpv-empty-state">
              <div className="fpv-empty-title">USB UVC 5.8GHz VRX CAPTURE</div>
              <p className="fpv-empty-desc">
                Cắm bộ thu USB UVC (MS2109 / RX5808 OTG) vào điện thoại và cấp quyền Camera.
              </p>
            </div>
          )}
        </div>
      )}
    </div>
  )
}
