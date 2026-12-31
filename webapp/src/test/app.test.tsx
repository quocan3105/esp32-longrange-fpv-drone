import '@testing-library/jest-dom/vitest'
import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import App from '../App'

describe('AERO-LINK GCS End-to-End UI Integration', () => {
  it('boots into live Simulator, arms safely, enforces Emergency Kill, triggers Failsafe, and decodes 0x03 VIDEO_CHUNK', async () => {
    render(<App />)

    // Verify top header & FPV viewport render
    expect(screen.getByRole('heading', { name: /AERO-LINK GCS/i })).toBeInTheDocument()
    expect(screen.getByTestId('fpv-viewport')).toBeInTheDocument()
    expect(screen.getByTestId('joystick-left')).toBeInTheDocument()
    expect(screen.getByTestId('joystick-right')).toBeInTheDocument()

    // Wait for Simulator connection to become LIVE
    await waitFor(() => {
      expect(screen.getByText('LIVE')).toBeInTheDocument()
    })

    // ARM succeeds because throttle starts safely at 1000us idle
    const armBtn = document.getElementById('btn-arm-toggle')!
    fireEvent.click(armBtn)
    await waitFor(() => {
      expect(armBtn.textContent).toContain('DISARM')
    })

    // Emergency Kill immediately disarms & locks out arming
    const killBtn = document.getElementById('btn-emergency-kill')!
    fireEvent.click(killBtn)
    await waitFor(() => {
      expect(screen.getByTestId('osd-flight-status').textContent).toContain('EMERGENCY KILL LOCKED')
    })

    // Trying to ARM while Kill is locked MUST be blocked by Arming Interlock
    fireEvent.click(armBtn)
    expect(screen.getByTestId('osd-alert-message').textContent).toContain('EMERGENCY KILL')

    // Unlock Kill at 0% throttle
    fireEvent.click(killBtn)
    await waitFor(() => {
      expect(killBtn.textContent).toContain('E-KILL')
    })

    // Open 6CH drawer
    fireEvent.click(document.getElementById('btn-drawer-channels')!)
    expect(screen.getByTestId('drawer-channels')).toBeInTheDocument()

    // Open RF Lab drawer & trigger Failsafe signal loss
    fireEvent.click(document.getElementById('btn-drawer-rflab')!)
    expect(screen.getByTestId('drawer-rflab')).toBeInTheDocument()
    fireEvent.click(document.getElementById('btn-inject-failsafe')!)

    await waitFor(
      () => {
        expect(screen.getByTestId('osd-flight-status').textContent).toContain('FAILSAFE ACTIVE')
      },
      { timeout: 2000 },
    )

    // Restore signal
    fireEvent.click(document.getElementById('btn-inject-failsafe')!)

    // Test 0x03 VIDEO_CHUNK binary JPEG pipeline end-to-end
    fireEvent.click(document.getElementById('btn-test-video-chunk')!)
    await waitFor(() => {
      expect(document.getElementById('fpv-chunk-image')).toBeInTheDocument()
    })

    // Open Hardware & Log drawer and verify protocol frames decoded
    fireEvent.click(document.getElementById('btn-drawer-hardware')!)
    expect(screen.getByTestId('drawer-hardware')).toBeInTheDocument()
    expect(screen.getByText(/AERO-LINK v1 Wire Inspector/i)).toBeInTheDocument()
  })
})
