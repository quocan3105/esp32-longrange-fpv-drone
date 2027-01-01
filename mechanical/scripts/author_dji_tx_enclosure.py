#!/usr/bin/env python3
"""Parametric SolidCraft 0.68.0 B-Rep CAD Authoring Script:
AERO-LINK DJI-Style TX Controller Enclosure + iPhone 12 Pro Mount.

Generates authentic, editable SolidCraft command recipes (.json) consumed directly
by `solidcraft-cli`:
  1. dji_tx_enclosure_assembled.json  — 5-part printable/manufacturable mechanical assembly
  2. dji_tx_fitment_verify.json       — 5-part enclosure + exact B-Rep TX PCB (94x76 mm),
                                        tall component keepouts, 3S LiPo, OLED, dual SMA
                                        antennas & Apple-spec iPhone 12 Pro (146.7x71.5x7.4 mm)
                                        for zero-interference verification & cutaway showcase
  3. dji_tx_exploded.json             — Exploded engineering & studio showcase assembly

All dimensions are in millimetres (mm), Z-up, aligned 100% to:
  - TX PCB: hardware/scripts/build_tx_pcb.py (94.0 x 76.0 x 1.6 mm, R5.0 corners,
            4x M3 holes at 84.0 x 66.0 mm pitch, J5 433MHz SMA, J2 USB-C, J1 XT30,
            U4 ESP32-S3, U6 E22-400M30S 1W, U1 LM2596S-5.0, C1/C4/C15, L1, SW1-3, LED3-5, BZ1)
  - Phone:  iPhone 12 Pro official dimensions (146.7 x 71.5 x 7.4 mm, triple-camera bump
            31 x 31 x 1.7 mm, case support up to 154 x 80 x 12.0 mm, button reliefs).
"""

from __future__ import annotations

import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SC_DIR = ROOT / "solidcraft"
SC_DIR.mkdir(parents=True, exist_ok=True)

# =============================================================================
# MASTER ENGINEERING CONSTANTS (mm, deg)
# =============================================================================
PCB_W = 94.0
PCB_D = 76.0
PCB_T = 1.6
PCB_R = 5.0
PCB_CLEAR = 0.6  # per-side FDM fit clearance -> 95.2 x 77.2 mm cavity

# KiCad (X_pcb in [0,94], Y_pcb in [0,76] top-down) -> SolidCraft World (X, Y) centered
# X = X_pcb - 47.0, Y = 38.0 - Y_pcb (+Y = top antenna edge, -Y = bottom USB-C edge)
def pcb_xy(x_pcb: float, y_pcb: float) -> tuple[float, float]:
    return (round(x_pcb - 47.0, 3), round(38.0 - y_pcb, 3))

MOUNT_HOLES = [pcb_xy(5, 5), pcb_xy(89, 5), pcb_xy(5, 71), pcb_xy(89, 71)]  # (+/-42, +/-33)
SMA_433_XY = pcb_xy(22.0, 0.0)        # (-25.0, +38.0) edge launch
SMA_2G4_X = +25.0                     # symmetric right-side RF2 2.4GHz SMA bulkhead
USBC_XY = pcb_xy(53.0, 76.0)          # (+6.0, -38.0) bottom edge
XT30_XY = pcb_xy(13.0, 56.5)          # (-34.0, -18.5)
SW1_XY = pcb_xy(36.5, 14.5)           # (-10.5, +23.5) RESET
SW2_XY = pcb_xy(36.5, 24.0)           # (-10.5, +14.0) BOOT
SW3_XY = pcb_xy(36.5, 33.5)           # (-10.5, +4.5)  BIND
LED_XYS = [pcb_xy(74.0, 10.0), pcb_xy(74.0, 13.0), pcb_xy(74.0, 16.0)]
BZ1_XY = pcb_xy(87.0, 61.5)           # (+40.0, -23.5)
U1_LM2596_XY = pcb_xy(57.0, 49.5)     # (+10.0, -11.5)
U6_LORA_XY = pcb_xy(19.0, 31.5)       # (-28.0, +6.5)
U4_ESP32_XY = pcb_xy(55.0, 14.0)      # (+8.0, +24.0)
L1_IND_XY = pcb_xy(54.0, 35.5)        # (+7.0, +2.5)
C1_CAP_XY = pcb_xy(41.5, 62.5)        # (-5.5, -24.5) tallest: H=12.5 mm
C4_CAP_XY = pcb_xy(69.5, 38.0)        # (+22.5, 0.0)  H=10.5 mm
C15_CAP_XY = pcb_xy(25.5, 58.0)       # (-21.5, -20.0) H=10.5 mm

# Vertical Z-Stack (mm, desk/print-bed = 0.0)
Z_COVER_H = 2.4           # Battery_Cover rebate (2.2 mm cover + 0.2 mm slip clearance)
Z_BAT_TOP = 21.9          # 19.5 mm tall battery cavity (fits 2S/3S LiPo or 2x18650)
Z_PCB_FLOOR = 24.2        # 2.3 mm solid dielectric divider between LiPo and PCB
Z_STANDOFF_TOP = 27.5     # 3.3 mm tall M3 standoffs under PCB
Z_PCB_BOT = 27.55         # 0.05 mm assembly clearance for exact B-Rep interference check
Z_PCB_TOP = Z_PCB_BOT + PCB_T  # 29.15 mm
Z_SPLIT = 36.0            # Shell split seam (above USB-C 33.2 mm & SMA 31.7 mm!)
Z_UPPER_BOT = 36.05       # 0.05 mm seam clearance
Z_UPPER_CEIL = 44.0       # Interior ceiling (+2.40 mm clear above tallest C1=41.60 mm!)
Z_UPPER_TOP = 46.5        # 2.5 mm top deck wall thickness
Z_COWL_TOP = 49.0         # Raised DJI central OLED telemetry cowl (+2.5 mm)

# Enclosure Outer Dimensions
CENTER_W = 102.0          # X in [-51, +51] -> 3.4 mm walls outside 95.2 mm PCB cavity
CENTER_D = 83.2           # Y in [-41.6, +41.6] -> 3.0 mm walls outside 77.2 mm PCB cavity
GRIP_OUTER_X = 86.0       # Overall DJI controller width = 172.0 mm
GRIP_Y_MIN = -62.0        # Contoured palm sweep toward pilot
GRIP_Y_MAX = +36.0        # Smooth upper shoulder sweep

# iPhone 12 Pro Official Spec (mm)
IPHONE_L = 146.7          # Landscape width (X)
IPHONE_W = 71.5           # Landscape height (along tilted cradle U-axis)
IPHONE_T = 7.4            # Body thickness (without 1.7 mm camera bump)
IPHONE_CAM_BUMP = 1.7     # Triple-camera island protrusion
IPHONE_TILT_DEG = 62.0    # Ergonomic DJI RC-N1 viewing angle above deck

# Tilted Cradle Local Frame:
# Origin = center of phone lower edge sitting on lower cradle lip
TILT_RAD = math.radians(IPHONE_TILT_DEG)
COS_T = math.cos(TILT_RAD)   # ~0.46947156 (along +Y)
SIN_T = math.sin(TILT_RAD)   # ~0.88294759 (along +Z)

CX = (1.0, 0.0, 0.0)
CY = (0.0, COS_T, SIN_T)
CZ = (0.0, -SIN_T, COS_T)

# Anchor point of phone bottom-center (back face of bare phone + 0.5 mm silicone pad clearance)
# Placed cleanly above Z_UPPER_TOP = 46.5 mm (lowest jaw rear point Z = 49.68 mm) and forward of OLED cowl
PHONE_ORIGIN = (0.0, 14.0, 56.0)

# DJI RC-N1 / RC Pro Inspired Two-Tone Industrial PBR Materials
MATERIALS = {
    "dji_slate":     ("#AEB5BE", 0.06, 0.42),  # Iconic DJI RC-N1 warm titanium matte grey
    "dji_charcoal":  ("#2C323D", 0.08, 0.36),  # Matte graphite bezel, cradle & antennas
    "dji_tpu":       ("#1E222A", 0.00, 0.78),  # Soft-touch elastomeric grip accents
    "dji_orange":    ("#F05A28", 0.05, 0.30),  # DJI accent orange highlight
    "brushed_steel": ("#D2D8DF", 0.92, 0.20),  # Stainless USB-C shroud & camera rings
    "brass_gold":    ("#DCAD42", 0.95, 0.22),  # Brass SMA jack & XT30 contacts
    "pcb_green":     ("#187846", 0.06, 0.34),  # 4-Layer FR-4 TX PCB solder mask
    "ic_black":      ("#1D2128", 0.08, 0.42),  # ICs / capacitors / buzzer
    "rf_shield":     ("#C4CCD4", 0.88, 0.24),  # ESP32-S3 & E22-400M30S RF metal shields
    "lipo_blue":     ("#2268C4", 0.12, 0.34),  # 3S LiPo battery wrap
    "oled_glass":    ("#0E2942", 0.18, 0.08),  # SSD1306 OLED glass display
    "iphone_frame":  ("#3B6E8C", 0.85, 0.18),  # iPhone 12 Pro Pacific Blue stainless steel
    "iphone_glass":  ("#101720", 0.12, 0.06),  # Super Retina XDR front display glass
    "studio_floor":  ("#EAEDF2", 0.00, 0.72),  # Neutral studio cyclorama floor
}

PHYSICAL_MATERIALS = {
    "TX_Lower_Shell":        "ABS Plastic",
    "TX_Upper_Bezel":        "ABS Plastic",
    "Battery_Cover":         "ABS Plastic",
    "Phone_Cradle_Base":     "ABS Plastic",
    "Phone_Clamp_Upper_Jaw": "ABS Plastic",
}


def pt_local(origin: tuple[float, float, float], u: float, v: float, w: float) -> list[float]:
    """Convert cradle-local (u along X, v along phone height CY, w along screen normal CZ) to world XYZ."""
    return [
        round(origin[0] + u * CX[0] + v * CY[0] + w * CZ[0], 4),
        round(origin[1] + u * CX[1] + v * CY[1] + w * CZ[1], 4),
        round(origin[2] + u * CX[2] + v * CY[2] + w * CZ[2], 4),
    ]


class CadBuilder:
    """Thin, transparent authoring helper emitting pure SolidCraft JSON command arrays."""

    def __init__(self, name: str):
        self.commands: list[dict] = []
        self.body_materials: dict[str, str] = {}
        self.cmd("file.new", name=name)
        self._sketch_seq = 0

    def cmd(self, command: str, **params) -> None:
        self.commands.append({"command": command, "params": params})

    def param(self, name: str, expression: str, comment: str = "") -> None:
        p = {"name": name, "expression": expression}
        if comment:
            p["comment"] = comment
        self.cmd("parameters.change", **p)

    def _sname(self, base: str) -> str:
        self._sketch_seq += 1
        return f"SK_{self._sketch_seq:03d}_{base}"

    def sketch_plane(
        self,
        base: str,
        origin: tuple[float, float, float] | list[float],
        x_dir: tuple[float, float, float] = (1.0, 0.0, 0.0),
        y_dir: tuple[float, float, float] = (0.0, 1.0, 0.0),
    ) -> str:
        sname = self._sname(base)
        self.cmd(
            "sketch.create",
            name=sname,
            plane={
                "origin": [round(v, 4) for v in origin],
                "x_dir": [round(v, 6) for v in x_dir],
                "y_dir": [round(v, 6) for v in y_dir],
            },
        )
        return sname

    def rect_rounded(self, cx: float, cy: float, w: float, h: float, r: float) -> None:
        self.cmd(
            "sketch.rectangle.rounded",
            p0=[round(cx - w / 2.0, 4), round(cy - h / 2.0, 4)],
            p1=[round(cx + w / 2.0, 4), round(cy + h / 2.0, 4)],
            radius=round(r, 4),
        )

    def rect_center(self, cx: float, cy: float, w: float, h: float) -> None:
        self.cmd(
            "sketch.rectangle.two_point",
            p0=[round(cx - w / 2.0, 4), round(cy - h / 2.0, 4)],
            p1=[round(cx + w / 2.0, 4), round(cy + h / 2.0, 4)],
        )

    def circle(self, cx: float, cy: float, r: float) -> None:
        self.cmd("sketch.circle.center", center=[round(cx, 4), round(cy, 4)], radius=round(r, 4))

    def extrude_new(self, body_name: str, dist: float, mat: str, point: list[float] | None = None) -> None:
        self.cmd("sketch.finish")
        kw: dict = {"distance": round(dist, 4), "operation": "new", "body_name": body_name}
        if point is not None:
            kw["profiles"] = [{"point": [round(v, 4) for v in point]}]
        self.cmd("solid.extrude", **kw)
        self.body_materials[body_name] = mat

    def extrude_join(self, target: str, dist: float, name: str = "", point: list[float] | None = None) -> None:
        self.cmd("sketch.finish")
        kw: dict = {"distance": round(dist, 4), "operation": "join", "targets": [target]}
        if name:
            kw["name"] = name
        if point is not None:
            kw["profiles"] = [{"point": [round(v, 4) for v in point]}]
        self.cmd("solid.extrude", **kw)

    def extrude_cut(self, target: str, dist: float, name: str = "", point: list[float] | None = None) -> None:
        self.cmd("sketch.finish")
        kw: dict = {"distance": round(dist, 4), "operation": "cut", "targets": [target]}
        if name:
            kw["name"] = name
        if point is not None:
            kw["profiles"] = [{"point": [round(v, 4) for v in point]}]
        self.cmd("solid.extrude", **kw)

    def box_new(self, body_name: str, corner: list[float], size: list[float], mat: str) -> None:
        self.cmd(
            "solid.box",
            body_name=body_name,
            corner=[round(v, 4) for v in corner],
            length=round(size[0], 4),
            width=round(size[1], 4),
            height=round(size[2], 4),
            operation="new",
        )
        self.body_materials[body_name] = mat

    def box_cut(self, target: str, corner: list[float], size: list[float], name: str = "") -> None:
        kw: dict = {
            "corner": [round(v, 4) for v in corner],
            "length": round(size[0], 4),
            "width": round(size[1], 4),
            "height": round(size[2], 4),
            "operation": "cut",
            "targets": [target],
        }
        if name:
            kw["name"] = name
        self.cmd("solid.box", **kw)

    def box_join(self, target: str, corner: list[float], size: list[float], name: str = "") -> None:
        kw: dict = {
            "corner": [round(v, 4) for v in corner],
            "length": round(size[0], 4),
            "width": round(size[1], 4),
            "height": round(size[2], 4),
            "operation": "join",
            "targets": [target],
        }
        if name:
            kw["name"] = name
        self.cmd("solid.box", **kw)

    def cyl_new(self, body_name: str, base: list[float], r: float, h: float, mat: str, axis: str = "Z") -> None:
        self.cmd(
            "solid.cylinder",
            body_name=body_name,
            base=[round(v, 4) for v in base],
            radius=round(r, 4),
            height=round(h, 4),
            axis=axis,
            operation="new",
        )
        self.body_materials[body_name] = mat

    def cyl_join(self, target: str, base: list[float], r: float, h: float, axis: str = "Z", name: str = "") -> None:
        kw: dict = {
            "base": [round(v, 4) for v in base],
            "radius": round(r, 4),
            "height": round(h, 4),
            "axis": axis,
            "operation": "join",
            "targets": [target],
        }
        if name:
            kw["name"] = name
        self.cmd("solid.cylinder", **kw)

    def cyl_cut(self, target: str, base: list[float], r: float, h: float, axis: str = "Z", name: str = "") -> None:
        kw: dict = {
            "base": [round(v, 4) for v in base],
            "radius": round(r, 4),
            "height": round(h, 4),
            "axis": axis,
            "operation": "cut",
            "targets": [target],
        }
        if name:
            kw["name"] = name
        self.cmd("solid.cylinder", **kw)

    def assign_materials_and_appearances(self) -> None:
        # Physical engineering materials (enables real mass/CG calculation in SolidCraft!)
        for body, phys_mat in PHYSICAL_MATERIALS.items():
            if body in self.body_materials:
                self.cmd("material.assign", bodies=[body], material=phys_mat)
        # Visual PBR appearances
        for mat_key, (color, metallic, roughness) in MATERIALS.items():
            bodies = [b for b, m in self.body_materials.items() if m == mat_key]
            if bodies:
                self.cmd(
                    "appearance.assign",
                    bodies=bodies,
                    color=color,
                    pbr={"metallic": metallic, "roughness": roughness, "dielectric_ior": 1.5},
                )


def draw_dji_controller_silhouette(b: CadBuilder, prefix: str = "dji") -> None:
    """Draw a 100% G1-continuous, zero-facet analytic DJI RC-N1 palm-grip contour using
    exact lines and tangent circular arcs (12 smooth curves instead of 60 polygon chords!).
    Overall span: X in [-86.0, +86.0] (172.0 mm), Y in [-62.0, +41.6] (103.6 mm).
    """
    s2 = math.sqrt(0.5)
    # 1. Top flat antenna/RF bridge: (-46, 41.6) -> (+46, 41.6)
    b.cmd("sketch.line", points=[[-46.0, 41.6], [46.0, 41.6]], ids=[f"{prefix}_top"], infer=False)
    # 2. Top-right shoulder quarter-circle: center (+46.0, +1.6), R = 40.0 mm
    b.cmd(
        "sketch.arc.three_point",
        start=[46.0, 41.6],
        through=[round(46.0 + 40.0 * s2, 4), round(1.6 + 40.0 * s2, 4)],
        end=[86.0, 1.6],
        id=f"{prefix}_sh_r",
    )
    # 3. Right outer palm flank: (+86, +1.6) -> (+86, -44.0)
    b.cmd("sketch.line", points=[[86.0, 1.6], [86.0, -44.0]], ids=[f"{prefix}_flank_r"], infer=False)
    # 4. Bottom-right ergonomic palm semicircle: center (+68.0, -44.0), R = 18.0 mm
    b.cmd(
        "sketch.arc.three_point",
        start=[86.0, -44.0],
        through=[68.0, -62.0],
        end=[50.0, -44.0],
        id=f"{prefix}_palm_r",
    )
    # 5. Inner-right tangent fillet curving cleanly into bottom bridge: center (+47.6, -44.0), R = 2.4 mm
    b.cmd(
        "sketch.arc.three_point",
        start=[50.0, -44.0],
        through=[round(47.6 + 2.4 * s2, 4), round(-44.0 + 2.4 * s2, 4)],
        end=[47.6, -41.6],
        id=f"{prefix}_inner_r",
    )
    # 6. Bottom flat USB-C / lanyard bridge: (+47.6, -41.6) -> (-47.6, -41.6)
    b.cmd("sketch.line", points=[[47.6, -41.6], [-47.6, -41.6]], ids=[f"{prefix}_bot"], infer=False)
    # 7. Inner-left tangent fillet: center (-47.6, -44.0), R = 2.4 mm
    b.cmd(
        "sketch.arc.three_point",
        start=[-47.6, -41.6],
        through=[round(-47.6 - 2.4 * s2, 4), round(-44.0 + 2.4 * s2, 4)],
        end=[-50.0, -44.0],
        id=f"{prefix}_inner_l",
    )
    # 8. Bottom-left ergonomic palm semicircle: center (-68.0, -44.0), R = 18.0 mm
    b.cmd(
        "sketch.arc.three_point",
        start=[-50.0, -44.0],
        through=[-68.0, -62.0],
        end=[-86.0, -44.0],
        id=f"{prefix}_palm_l",
    )
    # 9. Left outer palm flank: (-86, -44.0) -> (-86, +1.6)
    b.cmd("sketch.line", points=[[-86.0, -44.0], [-86.0, 1.6]], ids=[f"{prefix}_flank_l"], infer=False)
    # 10. Top-left shoulder quarter-circle: center (-46.0, +1.6), R = 40.0 mm
    b.cmd(
        "sketch.arc.three_point",
        start=[-86.0, 1.6],
        through=[round(-46.0 - 40.0 * s2, 4), round(1.6 + 40.0 * s2, 4)],
        end=[-46.0, 41.6],
        id=f"{prefix}_sh_l",
    )


def build_enclosure_parts(
    b: CadBuilder,
    z_offsets: dict[str, float] | None = None,
    y_offsets: dict[str, float] | None = None,
) -> None:
    """Author all 5 printable mechanical enclosure parts in authentic SolidCraft B-Rep (Rev B)."""
    zo = z_offsets or {}
    yo = y_offsets or {}

    # Parametric design variables (editable in SolidCraft timeline!)
    b.param("pcb_w", f"{PCB_W} mm", "TX PCB width (X)")
    b.param("pcb_d", f"{PCB_D} mm", "TX PCB depth (Y)")
    b.param("wall_t", "3.0 mm", "Minimum enclosure wall thickness")
    b.param("iphone_w", f"{IPHONE_W} mm", "iPhone 12 Pro landscape height")
    b.param("iphone_l", f"{IPHONE_L} mm", "iPhone 12 Pro landscape width")
    b.param("iphone_t", f"{IPHONE_T} mm", "iPhone 12 Pro body thickness")
    b.param("clamp_jaw_open", "0 mm", "Extra telescoping jaw opening for thick phone case (0..10 mm)")

    # =========================================================================
    # PART 1: TX_Lower_Shell (Z = 0.0 .. 36.0 mm)
    # =========================================================================
    z1 = zo.get("TX_Lower_Shell", 0.0)
    b.sketch_plane("Lower_Outline", (0.0, 0.0, z1))
    draw_dji_controller_silhouette(b, "lo")
    b.extrude_new("TX_Lower_Shell", Z_SPLIT, "dji_slate")

    # 1a. Recessed PCB Cavity (95.2 x 77.2 mm, R5.2 corners, Z = 24.2 .. 36.5 mm)
    b.sketch_plane("PCB_Cavity", (0.0, 0.0, z1 + Z_PCB_FLOOR))
    b.rect_rounded(0.0, 0.0, PCB_W + 2 * PCB_CLEAR, PCB_D + 2 * PCB_CLEAR, PCB_R + 0.2)
    b.extrude_cut("TX_Lower_Shell", Z_SPLIT - Z_PCB_FLOOR + 1.0, "PCB cavity 95.2x77.2")

    # 1b. Weight-saving ergonomic pockets inside Left & Right palm grips (Z = 4.0 .. 36.5 mm)
    for side, sx in [("L", -1.0), ("R", 1.0)]:
        b.sketch_plane(f"Grip_Hollow_{side}", (0.0, 0.0, z1 + 4.0))
        b.rect_rounded(sx * 68.5, -18.0, 17.0, 40.0, 6.5)
        b.extrude_cut("TX_Lower_Shell", Z_SPLIT - 3.0, f"Grip hollow {side}")

    # 1c. 2S-3S LiPo / 2x18650 Battery Bay (Z = 2.4 .. 21.9 mm, 78.0 x 36.0 mm)
    #     + Flush Battery_Cover rebate (Z = -0.5 .. 2.4 mm, 84.0 x 40.0 mm)
    b.sketch_plane("Bat_Cover_Rebate", (0.0, 0.0, z1 - 0.5))
    b.rect_rounded(0.0, 0.0, 84.0, 40.0, 4.0)
    b.extrude_cut("TX_Lower_Shell", Z_COVER_H + 0.5, "Battery cover rebate")

    b.sketch_plane("Bat_Bay_Chamber", (0.0, 0.0, z1 + Z_COVER_H - 0.2))
    b.rect_rounded(0.0, 0.0, 78.0, 36.0, 3.0)
    b.extrude_cut("TX_Lower_Shell", Z_BAT_TOP - Z_COVER_H + 0.2, "2S-3S LiPo battery chamber")

    # 1d. XT30 Battery Cable Pass-Through Slot through 2.3 mm divider (aligned near J1 (-34, -18.5))
    b.sketch_plane("XT30_PassThrough", (0.0, 0.0, z1 + Z_BAT_TOP - 0.5))
    b.rect_rounded(-31.0, -12.0, 12.0, 8.0, 3.0)
    b.extrude_cut("TX_Lower_Shell", Z_PCB_FLOOR - Z_BAT_TOP + 1.0, "XT30 wire pass-through")

    # 1e. 4x M3 PCB Standoff Bosses at EXACT H1..H4 = (+/-42.0, +/-33.0)
    for idx, (hx, hy) in enumerate(MOUNT_HOLES, start=1):
        b.cyl_join("TX_Lower_Shell", [hx, hy, z1 + Z_PCB_FLOOR - 0.5], 4.2, (Z_STANDOFF_TOP - Z_PCB_FLOOR) + 0.5, "Z", f"PCB standoff H{idx}")
        b.cyl_cut("TX_Lower_Shell", [hx, hy, z1 + Z_PCB_FLOOR + 0.2], 2.0, (Z_STANDOFF_TOP - Z_PCB_FLOOR) + 0.5, "Z", f"PCB M3 insert bore H{idx}")

    # 1f. 6x M3 Enclosure Fastener Bosses (3 left, 3 right) matching TX_Upper_Bezel screws
    ENCLOSURE_SCREWS = [
        (-56.0, +24.0), (+56.0, +24.0),
        (-56.0, -34.0), (+56.0, -34.0),
        (-68.0, -50.0), (+68.0, -50.0),
    ]
    for idx, (sx, sy) in enumerate(ENCLOSURE_SCREWS, start=1):
        b.cyl_cut("TX_Lower_Shell", [sx, sy, z1 + Z_SPLIT - 10.0], 2.0, 11.0, "Z", f"Shell M3 insert {idx}")

    # 1g. Top-Wall Dual SMA Ports (Z = 28.35 mm, 100% inside lower shell below Z = 36.0 mm!)
    for label, sx in [("SMA_433MHz_J5", SMA_433_XY[0]), ("SMA_2G4_RF2", SMA_2G4_X)]:
        b.cyl_cut("TX_Lower_Shell", [sx, 37.5, z1 + 28.35], 3.4, 5.5, "Y", label)

    # 1h. Bottom-Wall USB Type-C Port Cutout + Outer Plug Chamfer Recess (J2 at X=+6.0, Y=-38.0)
    b.sketch_plane("USBC_Slot", (0.0, -37.0, z1), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0))
    b.rect_rounded(USBC_XY[0], 30.8, 10.8, 4.8, 2.1)
    b.extrude_cut("TX_Lower_Shell", 6.0, "USB-C port slot J2")

    b.sketch_plane("USBC_PlugRecess", (0.0, -40.4, z1), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0))
    b.rect_rounded(USBC_XY[0], 30.8, 14.4, 8.0, 3.0)
    b.extrude_cut("TX_Lower_Shell", 2.0, "USB-C plug recess")

    # 1i. Bottom-Center Reinforced Neck Lanyard Loop (X = 0, Y = -41.6..-49.0, Z = 14..24)
    b.sketch_plane("Lanyard_Tab", (0.0, 0.0, z1 + 14.0))
    b.rect_rounded(0.0, -44.0, 20.0, 11.0, 4.5)
    b.extrude_join("TX_Lower_Shell", 10.0, "Lanyard loop body")
    b.sketch_plane("Lanyard_Eye", (0.0, 0.0, z1 + 13.0))
    b.rect_rounded(0.0, -45.5, 11.0, 4.2, 1.8)
    b.extrude_cut("TX_Lower_Shell", 12.0, "Lanyard strap slot")

    # 1j. Side Thermal Intake Vents (left & right lower walls under LM2596 & E22-400M30S)
    for row in range(4):
        vy = -12.0 + row * 7.5
        b.box_cut("TX_Lower_Shell", [-52.0, vy - 1.2, z1 + 25.5], [6.0, 2.4, 5.5], f"Thermal intake L{row+1}")
        b.box_cut("TX_Lower_Shell", [46.0, vy - 1.2, z1 + 25.5], [6.0, 2.4, 5.5], f"Thermal intake R{row+1}")

    # =========================================================================
    # PART 2: Battery_Cover (Flush Removable 2S-3S LiPo Hatch, Z = 0.0 .. 2.2 mm)
    # =========================================================================
    z_bat = zo.get("Battery_Cover", 0.0)
    b.sketch_plane("Bat_Cover_Main", (0.0, 0.0, z_bat))
    b.rect_rounded(0.0, 0.0, 83.2, 39.2, 3.6)
    b.extrude_new("Battery_Cover", 2.2, "dji_charcoal")
    for i in range(4):
        vx = -22.0 + i * 14.5
        b.sketch_plane(f"Bat_Vent_{i}", (0.0, 0.0, z_bat - 0.5))
        b.rect_rounded(vx, 0.0, 8.0, 2.4, 1.0)
        b.extrude_cut("Battery_Cover", 3.2, f"Battery cover vent {i+1}")
    b.cyl_cut("Battery_Cover", [36.0, 0.0, z_bat - 0.5], 1.7, 3.2, "Z", "Battery cover M3 screw hole")

    # =========================================================================
    # PART 3: TX_Upper_Bezel (Z = 36.05 .. 46.5 mm + Raised DJI OLED Cowl 49.0 mm)
    # =========================================================================
    z2 = zo.get("TX_Upper_Bezel", 0.0)
    b.sketch_plane("Upper_Outline", (0.0, 0.0, z2 + Z_UPPER_BOT))
    draw_dji_controller_silhouette(b, "up")
    b.extrude_new("TX_Upper_Bezel", Z_UPPER_TOP - Z_UPPER_BOT, "dji_charcoal")

    # 3a. Hollow underside over PCB components (Z = 35.5 .. 44.0 mm -> 2.5 mm solid roof!)
    b.sketch_plane("Upper_Cavity", (0.0, 0.0, z2 + Z_UPPER_BOT - 0.5))
    b.rect_rounded(0.0, 0.0, PCB_W + 2 * PCB_CLEAR, PCB_D + 2 * PCB_CLEAR, PCB_R + 0.2)
    b.extrude_cut("TX_Upper_Bezel", (Z_UPPER_CEIL - Z_UPPER_BOT) + 0.5, "Upper component clearance cavity")

    # 3b. Weight-saving underside pockets over Left & Right palm grips
    for side, sx in [("L", -1.0), ("R", 1.0)]:
        b.sketch_plane(f"Upper_Grip_Hollow_{side}", (0.0, 0.0, z2 + Z_UPPER_BOT - 0.5))
        b.rect_rounded(sx * 68.5, -18.0, 17.0, 40.0, 6.5)
        b.extrude_cut("TX_Upper_Bezel", (Z_UPPER_CEIL - Z_UPPER_BOT) + 0.5, f"Upper grip hollow {side}")

    # 3c. Sculpted Raised Central DJI Telemetry Cowl (X in [-18, +18], Y in [-33, -1], Z = 46.5 .. 49.0)
    b.sketch_plane("OLED_Cowl_Outer", (0.0, 0.0, z2 + Z_UPPER_TOP - 0.5))
    b.rect_rounded(0.0, -17.0, 36.0, 32.0, 5.5)
    b.extrude_join("TX_Upper_Bezel", (Z_COWL_TOP - Z_UPPER_TOP) + 0.5, "DJI central OLED cowl")

    # Recessed 0.96" SSD1306 OLED Viewing Window (24.0 x 13.0 mm centered at X=0, Y=-17.0)
    b.sketch_plane("OLED_Window", (0.0, 0.0, z2 + Z_UPPER_CEIL - 1.0))
    b.rect_rounded(0.0, -17.0, 24.0, 13.0, 1.5)
    b.extrude_cut("TX_Upper_Bezel", (Z_COWL_TOP - Z_UPPER_CEIL) + 2.0, "OLED 0.96in viewing window")

    # 3d. Tactile Switch Access Apertures for SW1 RESET, SW2 BOOT, SW3 BIND (X = -10.5)
    for sw_name, (sx, sy) in [("SW1_RESET", SW1_XY), ("SW2_BOOT", SW2_XY), ("SW3_BIND", SW3_XY)]:
        b.cyl_cut("TX_Upper_Bezel", [sx, sy, z2 + Z_UPPER_CEIL - 1.0], 2.2, 4.5, "Z", f"Button port {sw_name}")

    # 3e. LED3/LED4/LED5 Status Light-Pipe Ports (REV B FIX: R = 1.05 mm -> 0.90 mm solid web, 0 non-manifold edges!)
    for idx, (lx, ly) in enumerate(LED_XYS, start=3):
        b.cyl_cut("TX_Upper_Bezel", [lx, ly, z2 + Z_UPPER_CEIL - 1.0], 1.05, 4.5, "Z", f"LED{idx} light pipe")

    # 3f. Acoustic Speaker Grille directly over BZ1 5V Buzzer (+40.0, -23.5)
    for row in range(4):
        gy = BZ1_XY[1] - 4.5 + row * 3.0
        b.sketch_plane(f"Buzzer_Slot_{row}", (0.0, 0.0, z2 + Z_UPPER_CEIL - 1.0))
        b.rect_rounded(BZ1_XY[0], gy, 9.0, 1.4, 0.6)
        b.extrude_cut("TX_Upper_Bezel", 4.5, f"BZ1 acoustic slot {row+1}")

    # 3g. Top Thermal Convection Louvers directly over U6 E22-400M30S 1W PA (-28, +6.5)
    for row in range(5):
        vy = U6_LORA_XY[1] - 10.0 + row * 5.0
        b.sketch_plane(f"PA_Vent_{row}", (0.0, 0.0, z2 + Z_UPPER_CEIL - 1.0))
        b.rect_rounded(U6_LORA_XY[0], vy, 16.0, 2.0, 0.9)
        b.extrude_cut("TX_Upper_Bezel", 4.5, f"E22 1W PA cooling louver {row+1}")

    # 3h. Ergonomic DJI Thumb-Rest Contours + Grip Texture Ribs on Left & Right Wings
    for side, sx in [("L", -1.0), ("R", 1.0)]:
        b.sketch_plane(f"Thumb_Rest_{side}", (0.0, 0.0, z2 + Z_UPPER_TOP - 0.8))
        b.circle(sx * 67.0, -8.0, 12.0)
        b.extrude_cut("TX_Upper_Bezel", 1.4, f"Ergonomic thumb rest {side}")
        for rib in range(4):
            ry = -28.0 - rib * 4.5
            b.sketch_plane(f"Grip_Rib_{side}_{rib}", (0.0, 0.0, z2 + Z_UPPER_TOP - 0.6))
            b.rect_rounded(sx * 67.5, ry, 14.0, 1.6, 0.7)
            b.extrude_cut("TX_Upper_Bezel", 1.2, f"Grip texture rib {side}{rib+1}")

    # 3i. 6x M3 Fastener Clearance + Counterbore Holes matching TX_Lower_Shell bosses
    for idx, (sx, sy) in enumerate(ENCLOSURE_SCREWS, start=1):
        b.cyl_cut("TX_Upper_Bezel", [sx, sy, z2 + Z_UPPER_BOT - 1.0], 1.7, 13.0, "Z", f"Upper M3 thru {idx}")
        b.cyl_cut("TX_Upper_Bezel", [sx, sy, z2 + Z_UPPER_TOP - 3.0], 3.2, 4.0, "Z", f"Upper M3 cbore {idx}")

    # 3j. 4x M3 Mounting Insert Holes on Upper Deck for Phone_Cradle_Base Pylons (X = +/-34, Y = +22 / +30)
    CRADLE_SCREWS = [(-34.0, 22.0), (+34.0, 22.0), (-34.0, 30.0), (+34.0, 30.0)]
    for idx, (cx, cy) in enumerate(CRADLE_SCREWS, start=1):
        b.cyl_cut("TX_Upper_Bezel", [cx, cy, z2 + Z_UPPER_CEIL - 0.5], 1.7, 4.0, "Z", f"Cradle mount hole {idx}")

    # =========================================================================
    # PART 4: Phone_Cradle_Base (62° Tilted DJI RC-N1 Top Cradle for iPhone 12 Pro)
    # =========================================================================
    z3 = zo.get("Phone_Cradle_Base", 0.0)
    y3 = yo.get("Phone_Cradle_Base", 0.0)
    cradle_origin = (PHONE_ORIGIN[0], PHONE_ORIGIN[1] + y3, PHONE_ORIGIN[2] + z3)

    # 4a. Start with Tilted Main Backplate FIRST so every subsequent pylon/jaw/rail join is 100% connected!
    back_plane_origin = pt_local(cradle_origin, 0.0, 0.0, -5.0)
    b.sketch_plane("Cradle_Backplate", back_plane_origin, CX, CY)
    b.rect_rounded(0.0, 31.75, 116.0, 72.5, 5.5)
    b.extrude_new("Phone_Cradle_Base", 4.5, "dji_charcoal")

    # 4b. Twin Vertical Structural Neck Pylons anchored cleanly at Z_UPPER_TOP + 0.05 mm
    b.sketch_plane("Cradle_Pylon_L", (0.0, y3, Z_UPPER_TOP + 0.05 + z3))
    b.rect_rounded(-34.0, 26.0, 14.0, 14.0, 3.0)
    b.extrude_join("Phone_Cradle_Base", 14.95, "Left cradle pylon")

    b.sketch_plane("Cradle_Pylon_R", (0.0, y3, Z_UPPER_TOP + 0.05 + z3))
    b.rect_rounded(+34.0, 26.0, 14.0, 14.0, 3.0)
    b.extrude_join("Phone_Cradle_Base", 14.95, "Right cradle pylon")

    b.sketch_plane("Cradle_Bridge", (0.0, y3, 54.0 + z3))
    b.rect_rounded(0.0, 26.0, 82.0, 10.0, 3.0)
    b.extrude_join("Phone_Cradle_Base", 6.5, "Pylon cross-brace")

    # 4c. Rear Triple-Camera Island Clearance Relief Cutout (iPhone 12 Pro camera bump at top-left rear!)
    cam_cut_origin = pt_local(cradle_origin, 0.0, 0.0, -6.5)
    b.sketch_plane("Camera_Island_Relief", cam_cut_origin, CX, CY)
    b.rect_rounded(-49.0, 53.5, 26.0, 37.0, 5.0)
    b.extrude_cut("Phone_Cradle_Base", 8.0, "iPhone 12 Pro triple-camera relief")

    # 4d. Lower Split Dual-Zone Support Jaws (leaves 26 mm Power Button relief channel u in [-40, -14]!)
    for jname, u0, u1 in [("Lower_Jaw_Left", -58.0, -40.0), ("Lower_Jaw_Right", -14.0, 58.0)]:
        uw = u1 - u0
        uc = 0.5 * (u0 + u1)
        b.sketch_plane(f"{jname}_Shelf", back_plane_origin, CX, CY)
        b.rect_rounded(uc, -2.5, uw, 4.0, 1.5)
        b.extrude_join("Phone_Cradle_Base", 17.5, f"{jname} shelf")
        lip_origin = pt_local(cradle_origin, 0.0, 0.0, 12.0)
        b.sketch_plane(f"{jname}_Lip", lip_origin, CX, CY)
        b.rect_rounded(uc, -0.65, uw, 7.7, 1.5)
        b.extrude_join("Phone_Cradle_Base", 3.3, f"{jname} front retention lip")

    # 4e. Twin Telescoping Guide Rails (at u = +/-20.0 mm, v in [5.0, 68.0], w in [-9.0, -4.5])
    rail_plane_origin = pt_local(cradle_origin, 0.0, 0.0, -9.0)
    for rside, ru in [("L", -20.0), ("R", +20.0)]:
        b.sketch_plane(f"Guide_Rail_{rside}", rail_plane_origin, CX, CY)
        b.rect_rounded(ru, 36.5, 7.0, 63.0, 2.0)
        b.extrude_join("Phone_Cradle_Base", 5.0, f"Telescoping guide rail {rside}")

    # 4f. Pylon Mounting Screw Bores (aligned with TX_Upper_Bezel CRADLE_SCREWS)
    for idx, (cx, cy) in enumerate(CRADLE_SCREWS, start=1):
        b.cyl_cut("Phone_Cradle_Base", [cx, cy + y3, Z_UPPER_TOP - 1.0 + z3], 1.7, 12.0, "Z", f"Pylon M3 hole {idx}")

    # =========================================================================
    # PART 5: Phone_Clamp_Upper_Jaw (Sliding DJI RC-N1 Spring Clamp for iPhone 12 Pro)
    # =========================================================================
    z4 = zo.get("Phone_Clamp_Upper_Jaw", 0.0)
    y4 = yo.get("Phone_Clamp_Upper_Jaw", 0.0)
    jaw_origin = (PHONE_ORIGIN[0], PHONE_ORIGIN[1] + y4, PHONE_ORIGIN[2] + z4)
    V_TOP_INNER = IPHONE_W + 0.6  # 72.1 mm -> exact 0.6 mm silicone-pad clearance above iPhone 12 Pro top edge!

    # 5a. REV B FIX: Upper Bridge Cap thickened to 6.0 mm (v in [72.1, 78.1]) -> >= 2.7 mm solid wall
    #     everywhere above Volume/Mute button relief (eliminating the Pass-1 1.30 mm thin spot!)
    cap_origin = pt_local(jaw_origin, 0.0, 0.0, -13.5)
    b.sketch_plane("Upper_Jaw_Cap", cap_origin, CX, CY)
    b.rect_rounded(0.0, V_TOP_INNER + 3.0, 116.0, 6.0, 2.0)
    b.extrude_new("Phone_Clamp_Upper_Jaw", 28.8, "dji_slate")

    # 5b. Upper Sliding Spine riding behind the guide rails (v in [40.0, 75.5], w in [-13.5, -9.3], 0.3 mm clearance!)
    spine_origin = pt_local(jaw_origin, 0.0, 0.0, -13.5)
    b.sketch_plane("Upper_Jaw_Spine", spine_origin, CX, CY)
    b.rect_rounded(0.0, 57.75, 56.0, 35.5, 4.0)
    b.extrude_join("Phone_Clamp_Upper_Jaw", 4.2, "Upper jaw sliding spine")

    # Side wrap guides hugging outer faces of twin +/-20 mm guide rails (0.3 mm slide clearance!)
    for side, uc in [("L", -26.0), ("R", +26.0)]:
        wrap_origin = pt_local(jaw_origin, 0.0, 0.0, -13.5)
        b.sketch_plane(f"Jaw_Guide_Wrap_{side}", wrap_origin, CX, CY)
        b.rect_rounded(uc, 58.75, 4.4, 33.5, 1.5)
        b.extrude_join("Phone_Clamp_Upper_Jaw", 8.2, f"Slide guide wrap {side}")

    # Cut 2.6 mm Volume/Mute button relief channel on underside of Upper Jaw Bridge (u in [-53, -15])
    # Leaves 6.0 - 2.6 = 3.4 mm structural top roof (zero points < 2.0 mm!)
    vol_cut_origin = pt_local(jaw_origin, 0.0, 0.0, -1.0)
    b.sketch_plane("Upper_Vol_Relief", vol_cut_origin, CX, CY)
    b.rect_rounded(-34.0, V_TOP_INNER + 0.6, 38.0, 2.8, 1.0)
    b.extrude_cut("Phone_Clamp_Upper_Jaw", 15.0, "iPhone 12 Pro Volume/Mute button relief")

    # 5c. Upper Front Retention Catch Lips overlapping Upper Bridge Cap cleanly (w in [12.0, 15.3], v in [68.8, 78.1])
    ulip_origin = pt_local(jaw_origin, 0.0, 0.0, 12.0)
    for jname, u0, u1 in [("Upper_Lip_Left", -58.0, -40.0), ("Upper_Lip_Right", -12.0, 58.0)]:
        uw = u1 - u0
        uc = 0.5 * (u0 + u1)
        b.sketch_plane(jname, ulip_origin, CX, CY)
        b.rect_rounded(uc, V_TOP_INNER + 1.35, uw, 9.3, 1.5)
        b.extrude_join("Phone_Clamp_Upper_Jaw", 3.3, f"{jname} catch")

    # 5d. Ergonomic DJI RC-N1 Center Finger-Pull Tab overlapping Upper Bridge Cap (v in [76.5, 84.5])
    tab_origin = pt_local(jaw_origin, 0.0, 0.0, -5.0)
    b.sketch_plane("Upper_Pull_Tab", tab_origin, CX, CY)
    b.rect_rounded(0.0, V_TOP_INNER + 8.4, 36.0, 8.0, 3.0)
    b.extrude_join("Phone_Clamp_Upper_Jaw", 11.0, "DJI finger pull tab")


def build_reference_electronics_and_phone(
    b: CadBuilder,
    z_offsets: dict[str, float] | None = None,
    y_offsets: dict[str, float] | None = None,
) -> None:
    """Build exact B-Rep reference hardware bodies (TX PCB 94x76, individual color-coded tall
    components, 3S LiPo, 0.96" OLED, dual SMA antennas, and Apple-spec iPhone 12 Pro) for 100%
    real B-Rep interference checks and photorealistic studio renders!"""
    zo = z_offsets or {}
    yo = y_offsets or {}

    # 1. Exact TX PCB (94.0 x 76.0 x 1.6 mm, R5.0 corners, 4x M3 holes at +/-42, +/-33)
    zp = zo.get("REF_TX_PCB_94x76", 0.0)
    b.sketch_plane("REF_PCB_Outline", (0.0, 0.0, Z_PCB_BOT + zp))
    b.rect_rounded(0.0, 0.0, PCB_W, PCB_D, PCB_R)
    for hx, hy in MOUNT_HOLES:
        b.circle(hx, hy, 1.6)
    b.extrude_new("REF_TX_PCB_94x76", PCB_T, "pcb_green", point=[0.0, 0.0])

    # Individual color-coded B-Rep component bodies sitting 0.05 mm above PCB top for exact per-part checks!
    ztop = Z_PCB_TOP + 0.05 + zp
    b.box_new("REF_U4_ESP32S3", [U4_ESP32_XY[0] - 9.0, U4_ESP32_XY[1] - 12.75, ztop], [18.0, 25.5, 3.2], "rf_shield")
    b.box_new("REF_U6_E22_1W", [U6_LORA_XY[0] - 12.0, U6_LORA_XY[1] - 18.0, ztop], [24.0, 36.0, 4.2], "rf_shield")
    b.box_new("REF_U1_LM2596", [U1_LM2596_XY[0] - 5.0, U1_LM2596_XY[1] - 7.5, ztop], [10.0, 15.0, 4.5], "ic_black")
    b.box_new("REF_L1_33uH", [L1_IND_XY[0] - 6.0, L1_IND_XY[1] - 6.0, ztop], [12.0, 12.0, 6.5], "ic_black")
    b.cyl_new("REF_C1_470uF", [C1_CAP_XY[0], C1_CAP_XY[1], ztop], 5.0, 12.4, "ic_black", "Z")
    b.cyl_new("REF_C4_220uF", [C4_CAP_XY[0], C4_CAP_XY[1], ztop], 4.0, 10.4, "ic_black", "Z")
    b.cyl_new("REF_C15_470uF", [C15_CAP_XY[0], C15_CAP_XY[1], ztop], 4.0, 10.4, "ic_black", "Z")
    b.box_new("REF_J1_XT30", [XT30_XY[0] - 5.0, XT30_XY[1] - 2.6, ztop], [10.0, 5.2, 11.0], "brass_gold")
    b.cyl_new("REF_BZ1_Buzzer", [BZ1_XY[0], BZ1_XY[1], ztop], 6.0, 9.4, "ic_black", "Z")
    b.box_new("REF_J2_USBC", [USBC_XY[0] - 4.5, -38.0, ztop], [9.0, 7.5, 3.2], "brushed_steel")
    b.cyl_new("REF_J5_SMA_433MHz", [SMA_433_XY[0], 38.05, 28.35 + zp], 3.1, 9.4, "brass_gold", "Y")

    # 2. 3S 1500mAh LiPo Battery Pack (72 x 33 x 17 mm seated cleanly inside battery bay Z=2.9..19.9)
    zl = zo.get("REF_LiPo_3S", 0.0)
    b.box_new("REF_LiPo_3S", [-36.0, -16.5, 2.9 + zl], [72.0, 33.0, 17.0], "lipo_blue")

    # 3. 0.96" SSD1306 OLED Module (27.0 x 27.0 x 1.8 mm seated cleanly below Upper Bezel ceiling Z=44.0)
    zoled = zo.get("REF_OLED_096", 0.0)
    b.box_new("REF_OLED_096", [-13.5, -30.5, 42.1 + zoled], [27.0, 27.0, 1.8], "oled_glass")

    # 4. Dual Hinged External Antennas (433 MHz LoRa high-gain Left + 2.4 GHz FPV Right)
    ya = yo.get("REF_Antennas", 0.0)
    za = zo.get("REF_Antennas", 0.0)
    for aname, ax, h_ant, cut_j5 in [
        ("REF_Ant_433MHz_Left", SMA_433_XY[0], 98.0, True),
        ("REF_Ant_2G4_Right", SMA_2G4_X, 78.0, False),
    ]:
        b.cyl_new(aname, [ax, 42.0 + ya, 28.35 + za], 4.2, 27.0, "dji_charcoal", "Y")
        b.cyl_join(aname, [ax, 69.0 + ya, 25.0 + za], 4.6, h_ant, "Z", f"{aname} mast")
        if cut_j5:
            b.cyl_cut(aname, [ax, 41.5 + ya, 28.35 + za], 3.25, 6.5, "Y", "Female SMA thread socket")

    # 5. Exact Apple-Spec iPhone 12 Pro (146.7 x 71.5 x 7.4 mm + 31x31x1.7 mm triple-camera bump + 3 Pro lenses!)
    ziph = zo.get("REF_iPhone_12_Pro", 0.0)
    yiph = yo.get("REF_iPhone_12_Pro", 0.0)
    iph_origin = (PHONE_ORIGIN[0], PHONE_ORIGIN[1] + yiph, PHONE_ORIGIN[2] + ziph)
    b.sketch_plane("REF_iPhone_Body", iph_origin, CX, CY)
    b.rect_rounded(0.0, IPHONE_W / 2.0, IPHONE_L, IPHONE_W, 10.0)
    b.extrude_new("REF_iPhone_12_Pro", IPHONE_T, "iphone_frame")

    # Rear Triple-Camera Island (31 x 31 x 1.7 mm protruding along -CZ at top-left rear corner)
    cam_origin = pt_local(iph_origin, 0.0, 0.0, -IPHONE_CAM_BUMP)
    b.sketch_plane("REF_iPhone_CamIsland", cam_origin, CX, CY)
    b.rect_rounded(-IPHONE_L / 2.0 + 18.5, IPHONE_W - 18.5, 31.0, 31.0, 6.5)
    b.extrude_join("REF_iPhone_12_Pro", IPHONE_CAM_BUMP + 0.4, "iPhone 12 Pro triple-camera island")

    # Iconic iPhone 12 Pro 3x Metallic Camera Lens Bezels (protruding 0.6 mm behind camera plateau, inside cutout!)
    lens_origin = pt_local(iph_origin, 0.0, 0.0, -IPHONE_CAM_BUMP - 0.65)
    cam_cx = -IPHONE_L / 2.0 + 18.5
    cam_cy = IPHONE_W - 18.5
    for lidx, (du, dv) in enumerate([(-6.8, 6.8), (-6.8, -6.8), (6.5, 0.0)], start=1):
        b.sketch_plane(f"REF_iPhone_Lens_{lidx}", lens_origin, CX, CY)
        b.circle(cam_cx + du, cam_cy + dv, 5.4)
        b.extrude_new(f"REF_iPhone_Lens_{lidx}", 0.6, "brushed_steel")

    # Super Retina XDR Glass Screen bezel inlay
    scr_origin = pt_local(iph_origin, 0.0, 0.0, IPHONE_T + 0.05)
    b.sketch_plane("REF_iPhone_Screen", scr_origin, CX, CY)
    b.rect_rounded(0.0, IPHONE_W / 2.0, IPHONE_L - 7.0, IPHONE_W - 7.0, 7.5)
    b.extrude_new("REF_iPhone_Screen", 0.18, "iphone_glass")


def write_recipe(path: Path, builder: CadBuilder) -> None:
    builder.assign_materials_and_appearances()
    payload = {"commands": builder.commands}
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {path.name}: {len(builder.commands)} commands, {len(builder.body_materials)} bodies")


def main() -> None:
    # 1. Pure Printable 5-Part Mechanical Assembly (for STEP/STL/3MF export, DFM checks & TCVN drawing)
    b_asm = CadBuilder("AERO-LINK DJI-Style TX Enclosure + iPhone 12 Pro Mount (5-Part Assembly)")
    build_enclosure_parts(b_asm)
    write_recipe(SC_DIR / "dji_tx_enclosure_assembled.json", b_asm)

    # 2. Full Fitment & Interference Verification Assembly (Enclosure + TX PCB + LiPo + OLED + Antennas + iPhone 12 Pro)
    b_fit = CadBuilder("AERO-LINK DJI TX + TX PCB 94x76 + iPhone 12 Pro Fitment Assembly")
    build_enclosure_parts(b_fit)
    build_reference_electronics_and_phone(b_fit)
    write_recipe(SC_DIR / "dji_tx_fitment_verify.json", b_fit)

    # 3. Exploded Studio Showcase Assembly (with seamless studio floor)
    b_exp = CadBuilder("AERO-LINK DJI TX + iPhone 12 Pro Exploded Assembly")
    b_exp.box_new("Studio_Floor", [-1200.0, -1200.0, -45.0], [2400.0, 2400.0, 4.0], "studio_floor")
    exp_z = {
        "Battery_Cover":         -38.0,
        "REF_LiPo_3S":           -20.0,
        "TX_Lower_Shell":          0.0,
        "REF_TX_PCB_94x76":       28.0,
        "REF_OLED_096":           46.0,
        "TX_Upper_Bezel":         62.0,
        "Phone_Cradle_Base":      92.0,
        "REF_iPhone_12_Pro":     114.0,
        "Phone_Clamp_Upper_Jaw": 140.0,
        "REF_Antennas":            8.0,
    }
    exp_y = {
        "REF_Antennas":           26.0,
        "REF_iPhone_12_Pro":     -14.0,
        "Phone_Clamp_Upper_Jaw":  10.0,
    }
    build_enclosure_parts(b_exp, z_offsets=exp_z, y_offsets=exp_y)
    build_reference_electronics_and_phone(b_exp, z_offsets=exp_z, y_offsets=exp_y)
    write_recipe(SC_DIR / "dji_tx_exploded.json", b_exp)


if __name__ == "__main__":
    main()
