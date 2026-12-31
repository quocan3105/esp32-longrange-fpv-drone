#!/usr/bin/env python3
"""
Authentic TabCAD Cloud Server Emulation & Headless WebGL2 Media Capture
Runs the real quocan3105/tabcad web engine (assets/web: WebGL2 + three.js + KiCad 6-10)
through hardware/scripts/tabcad_server_emulator.mjs (scoped strictly to hardware/),
opens BOTH TX (94x76mm 4L) and RX (84x68mm 4L) KiCad projects in headless Google Chrome,
and captures real TabCAD Schematic, 2D PCB, and 3D WebGL views into media/hardware/.
"""
import json
import os
import subprocess
import sys
import time
from urllib.parse import quote
from playwright.sync_api import sync_playwright

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HW_DIR = os.path.join(REPO_ROOT, "hardware")
MEDIA_DIR = os.path.join(REPO_ROOT, "media", "hardware")
EMULATOR = os.path.join(HW_DIR, "scripts", "tabcad_server_emulator.mjs")

os.makedirs(MEDIA_DIR, exist_ok=True)


def start_emulator():
    env = os.environ.copy()
    env["TABCAD_PORT"] = "47321"
    env["TABCAD_TOKEN"] = "aerolink-tabcad-cloud-token"
    env["TABCAD_ROOT"] = HW_DIR
    env["TABCAD_WEB_DIR"] = "/home/antigravity/tabcad/assets/web"
    proc = subprocess.Popen(
        ["node", EMULATOR],
        cwd=REPO_ROOT,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    line = proc.stdout.readline().strip()
    info = json.loads(line)
    assert info["status"] == "TABCAD_EMULATOR_READY", f"Unexpected emulator boot: {line}"
    print(f"[TabCAD Emulator] READY at {info['url']} (webDir={info['webDir']})")
    return proc, info


def capture_project(browser, base_url, token, proj_dir, prefix):
    ctx = browser.new_context(viewport={"width": 1600, "height": 1000}, device_scale_factor=1.5)
    page = ctx.new_page()
    page_errors = []
    console_errs = []
    page.on("pageerror", lambda e: page_errors.append(str(e)))
    page.on("console", lambda m: console_errs.append(m.text) if m.type == "error" else None)

    url = f"{base_url}/?t={quote(token)}&p={quote(proj_dir)}"
    print(f"[TabCAD] Opening {prefix}: {url}")
    page.goto(url, wait_until="domcontentloaded", timeout=30000)

    # Wait until TabCAD has loaded the KiCad project & parsed the .kicad_pcb board
    page.wait_for_function("() => window.__app && window.__app.project && window.__app.project.board", timeout=45000)
    time.sleep(1.5)

    stats = page.evaluate("""() => {
        const app = window.__app;
        const b = app.project.board;
        return {
            projectName: app.project.name,
            hasSch: Boolean(app.project.rootSch),
            hasBoard: Boolean(b),
            footprints: b?.footprints?.length ?? 0,
            tracks: b?.tracks?.length ?? 0,
            vias: b?.vias?.length ?? 0,
            zones: b?.zones?.length ?? 0,
            tabs: app.tabCatalog ? app.tabCatalog().map(t => t.id) : [],
        };
    }""")
    print(f"  [TabCAD Loaded {prefix}] {json.dumps(stats)}")

    # 1. Schematic view in TabCAD
    page.evaluate("() => { window.__app.go('sch'); }")
    time.sleep(1.8)
    page.evaluate("() => { window.__app.sch?.fit?.(); window.__app.sch?.gal?.invalidate?.(); }")
    time.sleep(1.0)
    sch_png = os.path.join(MEDIA_DIR, f"{prefix}_tabcad_schematic.png")
    page.screenshot(path=sch_png)
    print(f"  Saved {os.path.basename(sch_png)} ({os.path.getsize(sch_png)//1024} KB)")

    # 2. 2D PCB Layout view in TabCAD
    page.evaluate("() => { window.__app.go('pcb'); }")
    time.sleep(2.2)
    page.evaluate("() => { window.__app.pcb?.fit?.(); window.__app.pcb?.gal?.invalidate?.(); }")
    time.sleep(1.2)
    pcb_png = os.path.join(MEDIA_DIR, f"{prefix}_tabcad_pcb_2d.png")
    page.screenshot(path=pcb_png)
    print(f"  Saved {os.path.basename(pcb_png)} ({os.path.getsize(pcb_png)//1024} KB)")

    # 3. 3D WebGL View in TabCAD (three.js + real FR4 board + masks + pads + 3D models!)
    page.evaluate("() => { window.__app.go('v3d'); }")
    time.sleep(4.5)
    # Give a nice isometric showcase camera angle if Viewer3D orbit controls exist
    page.evaluate("""() => {
        const v = window.__app.v3d;
        if (v && v.cam && v.ctrl) {
            v.ctrl.update?.();
        }
    }""")
    time.sleep(1.5)
    v3d_png = os.path.join(MEDIA_DIR, f"{prefix}_tabcad_pcb_3d.png")
    page.screenshot(path=v3d_png)
    print(f"  Saved {os.path.basename(v3d_png)} ({os.path.getsize(v3d_png)//1024} KB)")

    ctx.close()
    return {"stats": stats, "page_errors": page_errors, "console_errors": console_errs[:10]}


def main():
    proc, info = start_emulator()
    log = {"emulator": info, "projects": {}}
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(
                executable_path="/usr/bin/google-chrome",
                headless=True,
                args=[
                    "--no-sandbox",
                    "--disable-setuid-sandbox",
                    "--use-gl=angle",
                    "--use-angle=swiftshader",
                    "--enable-unsafe-swiftshader",
                    "--enable-webgl",
                    "--ignore-gpu-blocklist",
                    "--disable-dev-shm-usage",
                ],
            )
            targets = sys.argv[1:] if len(sys.argv) > 1 else ["tx", "rx"]
            if "tx" in targets:
                log["projects"]["tx"] = capture_project(
                    browser, info["url"], info["token"],
                    os.path.join(HW_DIR, "tx_ground_station"), "01_tx"
                )
            if "rx" in targets:
                log["projects"]["rx"] = capture_project(
                    browser, info["url"], info["token"],
                    os.path.join(HW_DIR, "rx_airborne_drone"), "02_rx"
                )
            browser.close()
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()

    log_path = os.path.join(MEDIA_DIR, "tabcad_emulation_log.json")
    with open(log_path, "w", encoding="utf-8") as f:
        json.dump(log, f, indent=2)
    print(f"[TabCAD Capture COMPLETE] Log saved to {log_path}")


if __name__ == "__main__":
    main()
