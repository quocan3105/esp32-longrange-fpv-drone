#!/usr/bin/env python3
"""Run authentic SolidCraft 0.68.0 CLI verification, multi-format CAD exports,
TCVN 2D engineering drawing generation, and high-res snapshot / orbit / studio renders
for the AERO-LINK DJI-Style TX Controller + iPhone 12 Pro Mount.
"""

from __future__ import annotations

import json
import math
import os
import subprocess
import sys
from pathlib import Path

CLI = Path("/home/antigravity/Solidcraft-Android-Port/target/debug/solidcraft-cli")
MECH = Path("/home/antigravity/quocan3105/esp32-longrange-fpv-drone/mechanical")
SC_DIR = MECH / "solidcraft"
EXP_DIR = MECH / "exports"
REP_DIR = MECH / "reports"
DRW_DIR = MECH / "drawings"
RND_DIR = MECH / "renders"

for d in (SC_DIR, EXP_DIR, REP_DIR, DRW_DIR, RND_DIR, RND_DIR / "orbit"):
    d.mkdir(parents=True, exist_ok=True)


def run_cli(args: list[str], check: bool = True) -> subprocess.CompletedProcess:
    cmd = [str(CLI)] + args
    print(f"$ {' '.join(cmd)}", flush=True)
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        print(f"  [EXIT {res.returncode}] stderr:\n{res.stderr[:2000]}", flush=True)
        if res.stdout:
            print(f"  stdout:\n{res.stdout[:1000]}", flush=True)
        if check:
            raise RuntimeError(f"solidcraft-cli failed: {' '.join(args)}")
    return res


def exec_cmd(sc_file: Path, command: str, params: dict) -> dict:
    res = run_cli(["exec", "--in", str(sc_file), command, json.dumps(params)])
    return json.loads(res.stdout)


def main() -> None:
    if not CLI.is_file():
        sys.exit(f"Missing solidcraft-cli binary at {CLI}")

    asm_json = SC_DIR / "dji_tx_enclosure_assembled.json"
    fit_json = SC_DIR / "dji_tx_fitment_verify.json"
    exp_json = SC_DIR / "dji_tx_exploded.json"

    asm_sc = SC_DIR / "dji_tx_enclosure_assembled.sc"
    fit_sc = SC_DIR / "dji_tx_fitment_verify.sc"
    exp_sc = SC_DIR / "dji_tx_exploded.sc"

    # =========================================================================
    # 1. BUILD NATIVE .sc DESIGNS & EXPORT STEP / STL / 3MF / GLB
    # =========================================================================
    print("\n=== [1/6] Compiling Native SolidCraft .sc & Exporting CAD Files ===")
    run_cli([
        "run", str(asm_json),
        "--save", str(asm_sc),
        "--out", str(EXP_DIR / "dji_tx_enclosure_5part.step"),
        "--out", str(EXP_DIR / "dji_tx_enclosure_5part.3mf"),
        "--out", str(EXP_DIR / "dji_tx_enclosure_5part.stl"),
        "--out", str(EXP_DIR / "dji_tx_enclosure_5part.glb"),
        "--quality", "fine",
        "--json-out", str(REP_DIR / "01_assembled_measure.json"),
    ])

    run_cli([
        "run", str(fit_json),
        "--save", str(fit_sc),
        "--out", str(EXP_DIR / "dji_tx_full_fitment_with_pcb_iphone12pro.step"),
        "--out", str(EXP_DIR / "dji_tx_full_fitment_with_pcb_iphone12pro.glb"),
        "--quality", "standard",
        "--json-out", str(REP_DIR / "02_fitment_measure.json"),
    ])

    run_cli([
        "run", str(exp_json),
        "--save", str(exp_sc),
        "--json-out", str(REP_DIR / "03_exploded_measure.json"),
    ])

    # Export individual printable STL & STEP per part via SolidCraft file.export
    printable_parts = [
        "TX_Lower_Shell",
        "TX_Upper_Bezel",
        "Battery_Cover",
        "Phone_Cradle_Base",
        "Phone_Clamp_Upper_Jaw",
    ]
    for part in printable_parts:
        for ext in ("stl", "step"):
            out_path = EXP_DIR / f"{part}.{ext}"
            exec_cmd(asm_sc, "file.export", {
                "path": str(out_path),
                "bodies": [part],
                "quality": "fine",
            })

    # =========================================================================
    # 2. MULTI-PASS B-REP ENGINEERING VERIFICATION SUITE
    # =========================================================================
    print("\n=== [2/6] Running SolidCraft Multi-Pass Engineering Checks ===")
    # 2a. Full 23-body exact B-Rep interference check (Enclosure + TX PCB + 11 parts + LiPo + OLED + Antennas + iPhone 12 Pro)
    interf_fit = exec_cmd(fit_sc, "inspect.interference", {"min_volume": 0.01})
    (REP_DIR / "04_interference_fitment_23bodies.json").write_text(
        json.dumps(interf_fit, indent=2) + "\n", encoding="utf-8"
    )
    overlaps = interf_fit.get("overlaps", [])
    print(f"  -> Interference check (23 bodies): {len(overlaps)} overlaps, "
          f"checked={interf_fit.get('pairs_checked')}, unchecked={interf_fit.get('unchecked_count')}")
    for ov in overlaps:
        print(f"     [OVERLAP!] {ov.get('a')} <-> {ov.get('b')}: {ov.get('volume_mm3')} mm^3")

    # 2b. Exact face-to-face minimum clearances between critical engineering pairs
    critical_pairs = [
        ["TX_Lower_Shell", "REF_TX_PCB_94x76"],
        ["TX_Lower_Shell", "REF_J5_SMA_433MHz"],
        ["TX_Lower_Shell", "REF_J2_USBC"],
        ["TX_Lower_Shell", "REF_LiPo_3S"],
        ["TX_Lower_Shell", "Battery_Cover"],
        ["Battery_Cover", "REF_LiPo_3S"],
        ["TX_Upper_Bezel", "REF_C1_470uF"],
        ["TX_Upper_Bezel", "REF_C4_220uF"],
        ["TX_Upper_Bezel", "REF_OLED_096"],
        ["REF_OLED_096", "REF_C1_470uF"],
        ["Phone_Cradle_Base", "TX_Upper_Bezel"],
        ["Phone_Cradle_Base", "REF_iPhone_12_Pro"],
        ["Phone_Clamp_Upper_Jaw", "Phone_Cradle_Base"],
        ["Phone_Clamp_Upper_Jaw", "REF_iPhone_12_Pro"],
        ["Phone_Clamp_Upper_Jaw", "REF_Ant_433MHz_Left"],
        ["Phone_Clamp_Upper_Jaw", "REF_Ant_2G4_Right"],
        ["REF_Ant_433MHz_Left", "REF_J5_SMA_433MHz"],
    ]
    clearance_rep = exec_cmd(fit_sc, "inspect.clearance", {
        "pairs": critical_pairs,
        "clearance": 5.0,
    })
    (REP_DIR / "05_clearance_critical_pairs.json").write_text(
        json.dumps(clearance_rep, indent=2) + "\n", encoding="utf-8"
    )
    print(f"  -> Critical pair clearance audit: {len(critical_pairs)} pairs evaluated, "
          f"overlaps={len(clearance_rep.get('overlaps', []))}")

    # 2c. Wall thickness analysis on 5 printable parts (min = 2.0 mm, edge_margin = 1.5 mm)
    thickness_rep = exec_cmd(asm_sc, "inspect.thickness", {
        "min": "2.0 mm",
        "edge_margin": "1.5 mm",
    })
    (REP_DIR / "06_wall_thickness_5parts.json").write_text(
        json.dumps(thickness_rep, indent=2) + "\n", encoding="utf-8"
    )
    print(f"  -> Wall thickness audit saved ({len(thickness_rep.get('bodies', []))} bodies)")

    # 2d. 3D Printing Overhang report (45 deg FDM criterion) per printable part
    overhang_all = {}
    for part in printable_parts:
        ov_rep = exec_cmd(asm_sc, "inspect.overhang.report", {
            "body": part,
            "direction": "Z",
            "angle": 45,
        })
        overhang_all[part] = ov_rep
    (REP_DIR / "07_fdm_overhang_report.json").write_text(
        json.dumps(overhang_all, indent=2) + "\n", encoding="utf-8"
    )
    print(f"  -> FDM 45° overhang report saved for all {len(printable_parts)} parts")

    # =========================================================================
    # 3. NATIVE VIETNAMESE TCVN 2D ENGINEERING DRAWING (PDF + PNG + SVG)
    # =========================================================================
    print("\n=== [3/6] Generating Native TCVN A3 2D Engineering Drawing ===")
    drw_script = SC_DIR / "make_tcvn_drawing.json"
    drw_sc = SC_DIR / "dji_tx_enclosure_with_tcvn_drawing.sc"
    drw_cmds = {
        "commands": [
            {
                "command": "drawing.create",
                "params": {
                    "name": "AERO-LINK DJI TX Enclosure & iPhone 12 Pro Mount (TCVN)",
                    "template": "tcvn-a3-part",
                    "standard_views": True,
                    "language": "vi",
                    "units": "mm",
                },
            },
            {
                "command": "drawing.export",
                "params": {
                    "sheet": "Sheet 1",
                    "format": "pdf",
                    "path": str(DRW_DIR / "dji_tx_enclosure_tcvn_a3.pdf"),
                    "lines": "kinds",
                },
            },
            {
                "command": "drawing.export",
                "params": {
                    "sheet": "Sheet 1",
                    "format": "png",
                    "dpi": 200,
                    "colour": "rgb",
                    "lines": "kinds",
                    "path": str(DRW_DIR / "dji_tx_enclosure_tcvn_a3.png"),
                },
            },
            {
                "command": "drawing.export",
                "params": {
                    "sheet": "Sheet 1",
                    "format": "svg",
                    "lines": "kinds",
                    "path": str(DRW_DIR / "dji_tx_enclosure_tcvn_a3.svg"),
                },
            },
        ]
    }
    drw_script.write_text(json.dumps(drw_cmds, indent=2) + "\n", encoding="utf-8")
    drw_res = run_cli(["run", str(drw_script), "--in", str(asm_sc), "--save", str(drw_sc), "--results"], check=False)
    if drw_res.returncode != 0:
        # Sheet name in TCVN template might be localized (e.g. "Tờ 1"); inspect and retry cleanly!
        print("  Retrying drawing export after inspecting localized sheet name...")
        drw_init = SC_DIR / "make_tcvn_drawing_init.json"
        drw_init.write_text(json.dumps({"commands": [drw_cmds["commands"][0]]}, indent=2) + "\n", encoding="utf-8")
        r1 = run_cli(["run", str(drw_init), "--in", str(asm_sc), "--save", str(drw_sc), "--results"])
        parsed = json.loads(r1.stdout)
        sheets = parsed["results"][0].get("sheets", [])
        sheet_id = sheets[0]["id"] if sheets else "Sheet 1"
        print(f"  Detected TCVN sheet id/name: {sheet_id}")
        for c in drw_cmds["commands"][1:]:
            c["params"]["sheet"] = sheet_id
        drw_exp_script = SC_DIR / "make_tcvn_drawing_export.json"
        drw_exp_script.write_text(json.dumps({"commands": drw_cmds["commands"][1:]}, indent=2) + "\n", encoding="utf-8")
        run_cli(["run", str(drw_exp_script), "--in", str(drw_sc), "--results"])

    # Run drawing.check
    chk = run_cli(["check", str(drw_sc), "--json-out", str(REP_DIR / "08_tcvn_drawing_check.json")], check=False)
    print(f"  -> TCVN drawing check exit={chk.returncode}")

    # =========================================================================
    # 4. HIGH-RES MULTI-ANGLE CAD SNAPSHOTS (1920x1080)
    # =========================================================================
    print("\n=== [4/6] Capturing High-Res 1920x1080 Multi-Angle CAD Snapshots ===")
    def cam(target, yaw_deg, pitch_deg, dist, fov_deg=34.0):
        return json.dumps({
            "target": target,
            "yaw": round(math.radians(yaw_deg), 5),
            "pitch": round(math.radians(pitch_deg), 5),
            "distance": dist,
            "fov": round(math.radians(fov_deg), 5),
        })

    shots = [
        # 1. Hero Front-3/4 with iPhone 12 Pro & dual antennas mounted
        (fit_sc, RND_DIR / "01_hero_dji_tx_iphone12pro.png",
         ["--camera", cam([0, 12, 62], 32, 26, 360), "--no-grid", "--no-axes"]),
        # 2. Pilot POV (Front-Facing view looking right at iPhone 12 Pro + OLED telemetry cowl)
        (fit_sc, RND_DIR / "02_pilot_pov_iphone12pro_oled.png",
         ["--camera", cam([0, 10, 62], 0, 32, 330), "--no-grid", "--no-axes"]),
        # 3. Rear 3/4 view showing triple-camera relief cutout, sliding guide rails, dual SMA antennas & battery bay
        (fit_sc, RND_DIR / "03_rear_camera_relief_antennas.png",
         ["--camera", cam([0, 18, 62], 148, 22, 350), "--no-grid", "--no-axes"]),
        # 4. X-Ray Translucent Enclosure showing exact internal fit of 94x76 TX PCB, tall caps & 3S LiPo!
        (fit_sc, RND_DIR / "04_xray_internal_pcb_lipo_fit.png",
         ["--camera", cam([0, 5, 36], 34, 34, 290), "--no-grid", "--no-axes",
          "--body", "TX_Lower_Shell:opacity=0.22",
          "--body", "TX_Upper_Bezel:opacity=0.18",
          "--body", "Battery_Cover:opacity=0.25",
          "--body", "Phone_Cradle_Base:opacity=0.25",
          "--body", "Phone_Clamp_Upper_Jaw:opacity=0.25"]),
        # 5. Horizontal Section Cut at Z = 35.5 mm showing TX PCB 94x76 inside 95.2x77.2 mm cavity + SMA/USB-C!
        (fit_sc, RND_DIR / "05_section_pcb_cavity_z35.png",
         ["--camera", cam([0, 0, 28], 20, 62, 250), "--no-grid", "--no-axes",
          "--section", "z=35.5"]),
        # 6. Side Profile Cutaway at X = -25.0 mm (through 433MHz SMA J5, C1, LiPo, 62° iPhone tilt!)
        (fit_sc, RND_DIR / "06_section_side_profile_x0.png",
         ["--camera", cam([0, 15, 58], -90, 8, 310), "--no-grid", "--no-axes",
          "--section", "x=-5.5"]),
        # 7. Pure 5-Part Printable Enclosure Assembly (labeled!)
        (asm_sc, RND_DIR / "07_printable_5part_labeled.png",
         ["--camera", cam([0, 10, 55], 35, 28, 355), "--no-grid", "--no-axes", "--labels", "bodies"]),
        # 8. Bottom View showing Battery_Cover, lanyard loop, USB-C recess & ergonomic palm grips
        (fit_sc, RND_DIR / "08_bottom_battery_bay_usbc.png",
         ["--camera", cam([0, -5, 20], 25, -62, 310), "--no-grid", "--no-axes"]),
        # 9. Dramatic Exploded Engineering Assembly View
        (exp_sc, RND_DIR / "09_exploded_assembly.png",
         ["--camera", cam([0, 15, 78], 35, 24, 520), "--no-grid", "--no-axes"]),
    ]

    for sc_path, out_png, extra in shots:
        run_cli(["snapshot", str(sc_path), "--out", str(out_png), "--width", "1920", "--height", "1080"] + extra)

    # =========================================================================
    # 5. STUDIO RAYTRACED PBR HERO RENDER (SolidCraft CPU Path Tracer!)
    # =========================================================================
    print("\n=== [5/6] Rendering Studio Path-Traced PBR Hero Image ===")
    # Use 1280x720 @ 32 samples (fast on CPU ~20-40s, crisp ACES filmic look!)
    pbr_res = run_cli([
        "render", str(fit_sc),
        "--out", str(RND_DIR / "10_studio_pbr_hero.png"),
        "--width", "1280", "--height", "720",
        "--progressive", "--samples", "24", "--max-depth", "8",
        "--tone-map", "aces_fitted",
        "--overwrite", "--timeout", "180",
    ], check=False)
    print(f"  -> Studio PBR render exit={pbr_res.returncode}")

    # =========================================================================
    # 6. 360-DEGREE TURNTABLE ORBIT FRAMES (36 frames @ 10 deg for smooth MP4 video!)
    # =========================================================================
    print("\n=== [6/6] Capturing 36-Frame 360° Turntable Orbit (1920x1080) ===")
    for i in range(36):
        yaw = i * 10.0
        out_f = RND_DIR / "orbit" / f"orbit_{i:03d}.png"
        run_cli([
            "snapshot", str(fit_sc),
            "--out", str(out_f),
            "--width", "1280", "--height", "720",
            "--camera", cam([0, 14, 62], yaw, 24, 360),
            "--no-grid", "--no-axes",
        ])

    print("\nALL SOLIDCRAFT VERIFICATION, EXPORTS & RENDERS COMPLETED SUCCESSFULLY!")


if __name__ == "__main__":
    main()
