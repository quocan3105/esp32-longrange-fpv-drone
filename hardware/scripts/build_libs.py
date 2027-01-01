#!/usr/bin/env python3
"""
Generate datasheet-verified KiCad 7 custom footprints for the Long-Range 6CH FPV Drone TX/RX project:
  1. E22-400M30S (EBYTE SX1268 433MHz 1W/30dBm, 24.0 x 38.5 mm, 22-pin 2.54mm SMD)
  2. E22-400M22S (EBYTE SX1268 433MHz 160mW/22dBm, 14.0 x 20.0 mm, 22-pin 1.27mm SMD)
  3. E01-ML01SP4 (EBYTE nRF24L01+ PA+LNA 2.4GHz 100mW, 14.5 x 18.0 mm, 10-pin 1.27mm SMD)
  4. PinHeader_3x06_P2.54mm_Vertical (Standard 6-channel RC Servo/ESC 3-row header: SIG / 5V / GND)
"""
import os
import uuid
import pcbnew

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PRETTY_DIR = os.path.join(BASE_DIR, "libs", "drone_rf.pretty")
os.makedirs(PRETTY_DIR, exist_ok=True)


def uid():
    return str(uuid.uuid4())


def write_fp(filename, content):
    path = os.path.join(PRETTY_DIR, filename)
    with open(path, "w", encoding="utf-8") as f:
        f.write(content.strip() + "\n")
    print(f"Wrote {path}")


def gen_e22_400m30s():
    """
    EBYTE E22-400M30S (SX1268 433MHz 30dBm / 1W, SPI)
    Body: 24.0 mm (W) x 38.5 mm (H), origin at center.
    Top view with antenna/IPEX toward -Y (top):
      Left edge (x = -12.0):
        Pin 1..3  at y = -15.24, -12.70, -10.16   (GND, GND, GND)
        gap 7.62 mm
        Pin 4..11 at y = -2.54, 0.00, 2.54, 5.08, 7.62, 10.16, 12.70, 15.24
      Right edge (x = +12.0):
        Pin 12..19 at y = 15.24, 12.70, 10.16, 7.62, 5.08, 2.54, 0.00, -2.54
        gap 7.62 mm
        Pin 20..22 at y = -10.16, -12.70, -15.24  (20=GND, 21=ANT 50ohm, 22=GND)
    NOTE: Verified against official EBYTE E22-400M30S / E22-900M30S mechanical drawing (rotated 180 deg = exact match!).
    """
    pads = []
    # Left side pins 1..3 (top) and 4..11 (bottom)
    left_y = [-15.24, -12.70, -10.16, -2.54, 0.00, 2.54, 5.08, 7.62, 10.16, 12.70, 15.24]
    for idx, y in enumerate(left_y, start=1):
        pads.append(
            f'  (pad "{idx}" smd rect (at -12.0 {y:.2f}) (size 2.4 1.5) '
            f'(layers "F.Cu" "F.Paste" "F.Mask") (tstamp {uid()}))'
        )
    # Right side pins 12..19 (bottom to mid) and 20..22 (top)
    right_y = [15.24, 12.70, 10.16, 7.62, 5.08, 2.54, 0.00, -2.54, -10.16, -12.70, -15.24]
    for offset, y in enumerate(right_y):
        pin = 12 + offset
        pads.append(
            f'  (pad "{pin}" smd rect (at 12.0 {y:.2f}) (size 2.4 1.5) '
            f'(layers "F.Cu" "F.Paste" "F.Mask") (tstamp {uid()}))'
        )

    content = f"""
(footprint "E22-400M30S" (version 20221018) (generator pcbnew)
  (layer "F.Cu")
  (descr "EBYTE E22-400M30S SX1268 433MHz 1W 30dBm LoRa SPI SMD Module 24.0x38.5mm")
  (tags "EBYTE E22-400M30S SX1268 LoRa 433MHz 1W RF")
  (attr smd)
  (fp_text reference "REF**" (at 0 -21.0) (layer "F.SilkS")
    (effects (font (size 1.0 1.0) (thickness 0.15)))
    (tstamp {uid()})
  )
  (fp_text value "E22-400M30S" (at 0 21.0) (layer "F.Fab")
    (effects (font (size 1.0 1.0) (thickness 0.15)))
    (tstamp {uid()})
  )
  (fp_text user "E22-400M30S 1W" (at 0 -1.5) (layer "F.SilkS")
    (effects (font (size 1.2 1.2) (thickness 0.18)))
    (tstamp {uid()})
  )
  (fp_text user "433MHz SX1268" (at 0 1.5) (layer "F.SilkS")
    (effects (font (size 1.0 1.0) (thickness 0.15)))
    (tstamp {uid()})
  )
  (fp_text user "ANT" (at 8.5 -12.70) (layer "F.SilkS")
    (effects (font (size 0.8 0.8) (thickness 0.12)))
    (tstamp {uid()})
  )
  (fp_text user "1" (at -9.2 -15.24) (layer "F.SilkS")
    (effects (font (size 0.8 0.8) (thickness 0.12)))
    (tstamp {uid()})
  )
  (fp_circle (center -14.2 -15.24) (end -13.7 -15.24) (stroke (width 0.25) (type solid)) (fill solid) (layer "F.SilkS") (tstamp {uid()}))
  (fp_line (start -12.2 -19.4) (end 12.2 -19.4) (stroke (width 0.15) (type solid)) (layer "F.SilkS") (tstamp {uid()}))
  (fp_line (start -12.2 19.4) (end 12.2 19.4) (stroke (width 0.15) (type solid)) (layer "F.SilkS") (tstamp {uid()}))
  (fp_line (start -12.2 -19.4) (end -12.2 -16.8) (stroke (width 0.15) (type solid)) (layer "F.SilkS") (tstamp {uid()}))
  (fp_line (start 12.2 -19.4) (end 12.2 -16.8) (stroke (width 0.15) (type solid)) (layer "F.SilkS") (tstamp {uid()}))
  (fp_line (start -12.2 16.8) (end -12.2 19.4) (stroke (width 0.15) (type solid)) (layer "F.SilkS") (tstamp {uid()}))
  (fp_line (start 12.2 16.8) (end 12.2 19.4) (stroke (width 0.15) (type solid)) (layer "F.SilkS") (tstamp {uid()}))
  (fp_line (start -12.2 -8.6) (end -12.2 -4.1) (stroke (width 0.15) (type solid)) (layer "F.SilkS") (tstamp {uid()}))
  (fp_line (start 12.2 -8.6) (end 12.2 -4.1) (stroke (width 0.15) (type solid)) (layer "F.SilkS") (tstamp {uid()}))
  (fp_rect (start -12.0 -19.25) (end 12.0 19.25) (stroke (width 0.1) (type solid)) (fill none) (layer "F.Fab") (tstamp {uid()}))
  (fp_rect (start -9.5 -10.5) (end 9.5 16.5) (stroke (width 0.1) (type solid)) (fill none) (layer "F.Fab") (tstamp {uid()}))
  (fp_rect (start -13.7 -19.75) (end 13.7 19.75) (stroke (width 0.05) (type solid)) (fill none) (layer "F.CrtYd") (tstamp {uid()}))
{chr(10).join(pads)}
)
"""
    write_fp("E22-400M30S.kicad_mod", content)


def gen_e22_400m22s():
    """
    EBYTE E22-400M22S (SX1268 433MHz 22dBm / 160mW, SPI, ultra-compact)
    Body: 14.0 mm (W) x 20.0 mm (H), origin at center.
    Pad pitch: 1.27 mm. Exact datasheet geometry:
      Left edge (x = -7.0):
        Pin 1..3  at y = -8.509, -7.239, -5.969  (GND, GND, GND)
        gap 5.588 mm
        Pin 4..11 at y = -0.381, 0.889, 2.159, 3.429, 4.699, 5.969, 7.239, 8.509
      Right edge (x = +7.0):
        Pin 12..19 at y = 8.509, 7.239, 5.969, 4.699, 3.429, 2.159, 0.889, -0.381
        gap 5.588 mm
        Pin 20..22 at y = -5.969, -7.239, -8.509 (20=GND, 21=ANT 50ohm, 22=GND)
    """
    pads = []
    # Match exact offset from datasheet: 0, 1.27, 2.54, then 8.128..17.018 centered around 8.509
    raw_y = [0.0, 1.27, 2.54, 8.128, 9.398, 10.668, 11.938, 13.208, 14.478, 15.748, 17.018]
    mid = 17.018 / 2.0  # 8.509
    left_y = [y - mid for y in raw_y]
    for idx, y in enumerate(left_y, start=1):
        pads.append(
            f'  (pad "{idx}" smd rect (at -7.0 {y:.3f}) (size 1.65 0.80) '
            f'(layers "F.Cu" "F.Paste" "F.Mask") (tstamp {uid()}))'
        )
    right_y = list(reversed(left_y))
    for offset, y in enumerate(right_y):
        pin = 12 + offset
        pads.append(
            f'  (pad "{pin}" smd rect (at 7.0 {y:.3f}) (size 1.65 0.80) '
            f'(layers "F.Cu" "F.Paste" "F.Mask") (tstamp {uid()}))'
        )

    content = f"""
(footprint "E22-400M22S" (version 20221018) (generator pcbnew)
  (layer "F.Cu")
  (descr "EBYTE E22-400M22S SX1268 433MHz 160mW 22dBm LoRa SPI SMD Module 14.0x20.0mm")
  (tags "EBYTE E22-400M22S SX1268 LoRa 433MHz RF")
  (attr smd)
  (fp_text reference "REF**" (at 0 -1.5) (layer "F.SilkS")
    (effects (font (size 0.9 0.9) (thickness 0.15)))
    (tstamp {uid()})
  )
  (fp_text value "E22-400M22S" (at 0 11.4) (layer "F.Fab")
    (effects (font (size 0.9 0.9) (thickness 0.15)))
    (tstamp {uid()})
  )
  (fp_text user "E22-M22S" (at 0 1.5) (layer "F.SilkS")
    (effects (font (size 0.9 0.9) (thickness 0.15)))
    (tstamp {uid()})
  )
  (fp_text user "IPEX" (at 0 -6.5) (layer "F.SilkS")
    (effects (font (size 0.85 0.85) (thickness 0.15)))
    (tstamp {uid()})
  )
  (fp_circle (center -8.6 -8.509) (end -8.2 -8.509) (stroke (width 0.2) (type solid)) (fill solid) (layer "F.SilkS") (tstamp {uid()}))
  (fp_line (start -7.1 -10.15) (end 7.1 -10.15) (stroke (width 0.12) (type solid)) (layer "F.SilkS") (tstamp {uid()}))
  (fp_line (start -7.1 10.15) (end 7.1 10.15) (stroke (width 0.12) (type solid)) (layer "F.SilkS") (tstamp {uid()}))
  (fp_line (start -7.1 -4.9) (end -7.1 -1.5) (stroke (width 0.12) (type solid)) (layer "F.SilkS") (tstamp {uid()}))
  (fp_line (start 7.1 -4.9) (end 7.1 -1.5) (stroke (width 0.12) (type solid)) (layer "F.SilkS") (tstamp {uid()}))
  (fp_rect (start -7.0 -10.0) (end 7.0 10.0) (stroke (width 0.1) (type solid)) (fill none) (layer "F.Fab") (tstamp {uid()}))
  (fp_rect (start -5.2 -4.0) (end 5.2 8.2) (stroke (width 0.1) (type solid)) (fill none) (layer "F.Fab") (tstamp {uid()}))
  (fp_rect (start -8.2 -10.5) (end 8.2 10.5) (stroke (width 0.05) (type solid)) (fill none) (layer "F.CrtYd") (tstamp {uid()}))
{chr(10).join(pads)}
)
"""
    write_fp("E22-400M22S.kicad_mod", content)


def gen_e01_ml01sp4():
    """
    EBYTE E01-ML01SP4 (nRF24L01+ PA+LNA 2.4GHz 20dBm / 100mW, SPI SMD with IPEX)
    Body: 14.5 mm (W) x 18.0 mm (H), origin at center.
    Bottom edge (y = +9.0): 8 pins @ 1.27 mm pitch:
      1=VCC(3.3V), 2=CE, 3=CSN, 4=SCK, 5=MOSI, 6=MISO, 7=IRQ, 8=GND
    Side GND mounting tabs at y = -4.0:
      9=GND (right x=+7.25), 10=GND (left x=-7.25)
    """
    pads = []
    start_x = -4.445  # 7 * 1.27 / 2 = 4.445
    for idx in range(1, 9):
        x = start_x + (idx - 1) * 1.27
        pads.append(
            f'  (pad "{idx}" smd rect (at {x:.3f} 9.00) (size 0.85 2.00) '
            f'(layers "F.Cu" "F.Paste" "F.Mask") (tstamp {uid()}))'
        )
    pads.append(
        f'  (pad "9" smd rect (at 7.25 -4.00) (size 2.00 2.00) '
        f'(layers "F.Cu" "F.Paste" "F.Mask") (tstamp {uid()}))'
    )
    pads.append(
        f'  (pad "10" smd rect (at -7.25 -4.00) (size 2.00 2.00) '
        f'(layers "F.Cu" "F.Paste" "F.Mask") (tstamp {uid()}))'
    )

    content = f"""
(footprint "E01-ML01SP4" (version 20221018) (generator pcbnew)
  (layer "F.Cu")
  (descr "EBYTE E01-ML01SP4 nRF24L01+ PA+LNA 2.4GHz 100mW 2Mbps SPI SMD Module 14.5x18.0mm IPEX")
  (tags "EBYTE E01-ML01SP4 nRF24L01 PA LNA 2.4GHz RF")
  (attr smd)
  (fp_text reference "REF**" (at 0 -10.5) (layer "F.SilkS")
    (effects (font (size 0.9 0.9) (thickness 0.15)))
    (tstamp {uid()})
  )
  (fp_text value "E01-ML01SP4" (at 0 11.4) (layer "F.Fab")
    (effects (font (size 0.9 0.9) (thickness 0.15)))
    (tstamp {uid()})
  )
  (fp_text user "E01-SP4" (at 0 0.5) (layer "F.SilkS")
    (effects (font (size 0.9 0.9) (thickness 0.15)))
    (tstamp {uid()})
  )
  (fp_text user "2.4G PA" (at 0 2.5) (layer "F.SilkS")
    (effects (font (size 0.85 0.85) (thickness 0.15)))
    (tstamp {uid()})
  )
  (fp_text user "IPEX" (at 3.5 -6.8) (layer "F.SilkS")
    (effects (font (size 0.85 0.85) (thickness 0.15)))
    (tstamp {uid()})
  )
  (fp_circle (center -5.8 9.0) (end -5.4 9.0) (stroke (width 0.2) (type solid)) (fill solid) (layer "F.SilkS") (tstamp {uid()}))
  (fp_line (start -7.35 -9.15) (end 7.35 -9.15) (stroke (width 0.12) (type solid)) (layer "F.SilkS") (tstamp {uid()}))
  (fp_line (start -7.35 -9.15) (end -7.35 -5.5) (stroke (width 0.12) (type solid)) (layer "F.SilkS") (tstamp {uid()}))
  (fp_line (start 7.35 -9.15) (end 7.35 -5.5) (stroke (width 0.12) (type solid)) (layer "F.SilkS") (tstamp {uid()}))
  (fp_line (start -7.35 -2.5) (end -7.35 9.15) (stroke (width 0.12) (type solid)) (layer "F.SilkS") (tstamp {uid()}))
  (fp_line (start 7.35 -2.5) (end 7.35 9.15) (stroke (width 0.12) (type solid)) (layer "F.SilkS") (tstamp {uid()}))
  (fp_line (start -7.35 9.15) (end -5.5 9.15) (stroke (width 0.12) (type solid)) (layer "F.SilkS") (tstamp {uid()}))
  (fp_line (start 5.5 9.15) (end 7.35 9.15) (stroke (width 0.12) (type solid)) (layer "F.SilkS") (tstamp {uid()}))
  (fp_rect (start -7.25 -9.0) (end 7.25 9.0) (stroke (width 0.1) (type solid)) (fill none) (layer "F.Fab") (tstamp {uid()}))
  (fp_rect (start -5.8 -7.8) (end 5.8 6.8) (stroke (width 0.1) (type solid)) (fill none) (layer "F.Fab") (tstamp {uid()}))
  (fp_rect (start -8.6 -9.5) (end 8.6 10.5) (stroke (width 0.05) (type solid)) (fill none) (layer "F.CrtYd") (tstamp {uid()}))
{chr(10).join(pads)}
)
"""
    write_fp("E01-ML01SP4.kicad_mod", content)


def gen_servo_3x6_header():
    """
    Standard 3x6 2.54mm RC Drone 6-Channel PWM Servo/ESC Header.
    Columns 0..5 (left to right, 2.54mm pitch): CH1..CH6
    Rows (top to bottom, 2.54mm pitch):
      Row 0 (y = -2.54): Pins 1..6   = SIG (CH1..CH6)
      Row 1 (y =  0.00): Pins 7..12  = +5V_BEC
      Row 2 (y = +2.54): Pins 13..18 = GND
    """
    pads = []
    for ch in range(6):
        x = (ch - 2.5) * 2.54
        # Signal row (pins 1..6)
        shape = "rect" if ch == 0 else "oval"
        pads.append(
            f'  (pad "{ch+1}" thru_hole {shape} (at {x:.3f} -2.54) (size 1.7 1.7) (drill 1.0) '
            f'(layers "*.Cu" "*.Mask") (tstamp {uid()}))'
        )
        # 5V row (pins 7..12)
        pads.append(
            f'  (pad "{ch+7}" thru_hole oval (at {x:.3f} 0.00) (size 1.7 1.7) (drill 1.0) '
            f'(layers "*.Cu" "*.Mask") (tstamp {uid()}))'
        )
        # GND row (pins 13..18)
        pads.append(
            f'  (pad "{ch+13}" thru_hole oval (at {x:.3f} 2.54) (size 1.7 1.7) (drill 1.0) '
            f'(layers "*.Cu" "*.Mask") (tstamp {uid()}))'
        )

    content = f"""
(footprint "PinHeader_3x06_P2.54mm_Vertical" (version 20221018) (generator pcbnew)
  (layer "F.Cu")
  (descr "3x6 2.54mm Vertical RC Drone 6-Channel PWM Servo/ESC Header (Row1=SIG, Row2=5V, Row3=GND)")
  (tags "PinHeader 3x6 2.54mm RC Servo ESC PWM 6CH")
  (attr through_hole)
  (fp_text reference "REF**" (at 0 -5.2) (layer "F.SilkS")
    (effects (font (size 0.9 0.9) (thickness 0.15)))
    (tstamp {uid()})
  )
  (fp_text value "RC_6CH_PWM" (at 0 5.2) (layer "F.Fab")
    (effects (font (size 0.9 0.9) (thickness 0.15)))
    (tstamp {uid()})
  )
  (fp_text user "S" (at -8.8 -2.54) (layer "F.SilkS")
    (effects (font (size 0.85 0.85) (thickness 0.15)))
    (tstamp {uid()})
  )
  (fp_text user "+" (at -8.8 0.00) (layer "F.SilkS")
    (effects (font (size 0.85 0.85) (thickness 0.15)))
    (tstamp {uid()})
  )
  (fp_text user "-" (at -8.8 2.54) (layer "F.SilkS")
    (effects (font (size 0.85 0.85) (thickness 0.15)))
    (tstamp {uid()})
  )
  (fp_rect (start -7.7 -3.9) (end 7.7 3.9) (stroke (width 0.12) (type solid)) (fill none) (layer "F.SilkS") (tstamp {uid()}))
  (fp_rect (start -7.62 -3.81) (end 7.62 3.81) (stroke (width 0.1) (type solid)) (fill none) (layer "F.Fab") (tstamp {uid()}))
  (fp_rect (start -8.1 -4.3) (end 8.1 4.3) (stroke (width 0.05) (type solid)) (fill none) (layer "F.CrtYd") (tstamp {uid()}))
{chr(10).join(pads)}
)
"""
    write_fp("PinHeader_3x06_P2.54mm_Vertical.kicad_mod", content)


if __name__ == "__main__":
    gen_e22_400m30s()
    gen_e22_400m22s()
    gen_e01_ml01sp4()
    gen_servo_3x6_header()

    # Verify all 4 footprints load cleanly in KiCad pcbnew!
    for name in ["E22-400M30S", "E22-400M22S", "E01-ML01SP4", "PinHeader_3x06_P2.54mm_Vertical"]:
        fp = pcbnew.FootprintLoad(PRETTY_DIR, name)
        assert fp is not None, f"Failed to load {name}"
        print(f"VERIFIED pcbnew load: {name} ({len(fp.Pads())} pads)")
