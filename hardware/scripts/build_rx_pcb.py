#!/usr/bin/env python3
"""
Build RX Airborne Drone Compact Single-Sided 4-Layer PCB (84.0 x 68.0 mm, R=4.0 mm rounded corners).
Strict compliance:
  - Size 84.0 x 68.0 mm (8.4 x 6.8 cm — well below 99.0 x 99.0 mm limit!)
  - Single-sided SMD assembly (F.Cu) -> lower PCBA cost, zero RF-under-MCU crosstalk, 100% open In2.Cu & B.Cu routing!
  - 4-Layer JLCPCB stackup (F.Cu, In1.Cu unbroken solid GND plane, In2.Cu power/sig, B.Cu sig + GND pour)
  - Spatial RF isolation (>64mm): E22-400M22S (433MHz IPEX) Top-Left | ESP32-S3 Top-Center | E01-ML01SP4 (2.4GHz IPEX) Top-Right
  - Pro 3-side staggered fanout around ESP32-S3 (2.54mm via pitch per column/row)
  - Pro pad-clear butterfly 2-row fanout for OV2640 24-pin 0.50mm FPC (1.90mm via pitch per row)
  - Pro pad-clear butterfly diff-pair fanout for USB-C (F.Cu DP + In2.Cu DN)
  - Clean local-first routing & SOT-23-5/6 breathing room -> Native KiCad C++ DRC = 0 errors & 0 unconnected pads!
"""
import math
import os
import sys
import pcbnew

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pcb_engine import PCBEngine, load_lib_map, parse_netlist_xml, write_kicad_pro, mm, pt

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RX_DIR = os.path.join(BASE_DIR, "rx_airborne_drone")
PRETTY_DIR = os.path.join(BASE_DIR, "libs", "drone_rf.pretty")


def measure_footprint(libs, fp_full, rot_deg, side="F"):
    lib, mod = fp_full.split(":", 1)
    tmp_b = pcbnew.NewBoard("tmp")
    fp = pcbnew.FootprintLoad(libs[lib], mod)
    tmp_b.Add(fp)
    fp.SetPosition(pt(0, 0))
    if side == "B":
        fp.Flip(pt(0, 0), False)
    fp.SetOrientationDegrees(rot_deg)

    clayer = pcbnew.B_CrtYd if side == "B" else pcbnew.F_CrtYd
    xs, ys = [], []
    for g in fp.GraphicalItems():
        if g.GetLayer() == clayer:
            bb = g.GetBoundingBox()
            xs.extend([pcbnew.ToMM(bb.GetLeft()), pcbnew.ToMM(bb.GetRight())])
            ys.extend([pcbnew.ToMM(bb.GetTop()), pcbnew.ToMM(bb.GetBottom())])
    if not xs:
        bb = fp.GetBoundingBox(False, False)
        xs = [pcbnew.ToMM(bb.GetLeft()), pcbnew.ToMM(bb.GetRight())]
        ys = [pcbnew.ToMM(bb.GetTop()), pcbnew.ToMM(bb.GetBottom())]
    return (min(xs), min(ys), max(xs), max(ys))


def box_overlap(a, b, gap=0.30):
    return (
        a[0] < b[2] + gap and a[2] + gap > b[0]
        and a[1] < b[3] + gap and a[3] + gap > b[1]
    )


def inside_rounded_board(box, w, h, r, margin=0.8):
    x0, y0, x1, y1 = box
    if x0 < margin or x1 > w - margin or y0 < margin or y1 > h - margin:
        return False
    for cx_b, cy_b in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
        for ccx, ccy in ((r, r), (w - r, r), (w - r, h - r), (r, h - r)):
            in_q = (
                (ccx == r and cx_b < r or ccx > r and cx_b > w - r)
                and (ccy == r and cy_b < r or ccy > r and cy_b > h - r)
            )
            if in_q and math.hypot(cx_b - ccx, cy_b - ccy) > max(0.1, r - margin):
                return False
    return True


def build_rx_pcb():
    W, H, R = 84.0, 68.0, 4.0
    xml_path = os.path.join(RX_DIR, "reports", "rx_netlist.xml")
    pcb_path = os.path.join(RX_DIR, "drone_rx_lr_fpv.kicad_pcb")
    pro_path = os.path.join(RX_DIR, "drone_rx_lr_fpv.kicad_pro")
    drc_txt = os.path.join(RX_DIR, "reports", "rx_drc_report.txt")
    drc_json = os.path.join(RX_DIR, "reports", "rx_drc_report.json")

    write_kicad_pro(pro_path, "drone_rx_lr_fpv", W, H)
    libs = load_lib_map(PRETTY_DIR)
    comps, _, _ = parse_netlist_xml(xml_path)

    # 1. Spacious Single-Sided (F.Cu) Architectural Landmarks on 84.0 x 68.0 mm (8.4 x 6.8 cm)
    #    U4 (ESP32-S3) at (42.0, 13.5): body x=[33.0..51.0], y=[0.75..26.25]; keepout x=[18.0..66.0], y=[0..6.75].
    fixed = {
        # 4x M3 Grounded Mounting Holes (75.0 x 59.0 mm corner pattern, outside U4 keepout!)
        "H1": (4.5, 4.5, 0, "F"),
        "H2": (79.5, 4.5, 0, "F"),
        "H3": (4.5, 63.5, 0, "F"),
        "H4": (79.5, 63.5, 0, "F"),

        # TOP-CENTER: ESP32-S3-WROOM-1-N16R8 (PCB antenna flush at top edge!)
        "U4": (42.0, 13.5, 0, "F"),

        # TOP-LEFT: RF1 E22-400M22S (433MHz 160mW IPEX) — x=[1.1..18.4], y=[8.5..29.5]
        "U7": (10.0, 19.0, 0, "F"),

        # TOP-RIGHT: RF2 E01-ML01SP4 (2.4GHz 100mW PA+LNA IPEX) — x=[65.2..82.4], y=[9.5..29.5] (>64mm RF separation!)
        "U8": (74.0, 19.0, 0, "F"),

        # CENTER BELOW U4: OV2640 24-pin 0.50mm FPC (pads at y=44.65 -> wide 18mm dual-fanout + 6mm open routing highway!)
        "J4": (42.0, 46.5, 0, "F"),

        # BOTTOM-CENTER: 3x6 6CH RC Servo/ESC PWM header (x=[33.9..50.1], y=[57.7..66.3])
        "J3": (42.0, 62.0, 0, "F"),

        # BOTTOM-LEFT: 2S-3S XT30 Input + Compact MP1584EN (3A 1MHz) BEC + AO4407A + 10uH Inductor
        "J1": (14.5, 36.5, 90, "F"),      # XT30 flush on LEFT edge
        "Q1": (22.0, 36.0, 0, "F"),       # AO4407A
        "U1": (22.0, 45.0, 0, "F"),       # MP1584EN 3A 1MHz Buck
        "L1": (25.5, 55.0, 0, "F"),       # 10uH/4A shielded inductor

        # BOTTOM-RIGHT: USB-C Programming Port + USBLC6 ESD + Dual AMS1117-3.3 + Camera LDOs + FC UART
        "J2": (79.8, 42.0, 90, "F"),      # USB-C flush on RIGHT edge (pads x=75.755, y=38.8..45.2)
        "U9": (66.5, 42.0, 90, "F"),      # USBLC6-2SC6 (wide open corridor to J2!)
        "J5": (56.5, 53.0, 0, "F"),       # FC_UART_CRSF 1x4
        "U2": (68.0, 61.5, 0, "F"),       # AMS1117-3.3 MCU LDO
        "U3": (61.5, 34.0, 90, "F"),      # AMS1117-3.3 RF LDO
        "U5": (59.5, 13.5, 0, "F"),       # ME6211 2.8V Cam AVDD
        "U6": (59.5, 22.0, 0, "F"),       # ME6211 1.2V Cam DVDD
    }

    occ_boxes = []
    # Reserve ESP32-S3 antenna keepout zone (x=[17.5..66.5], y=[0..6.9])!
    occ_boxes.append((17.5, 0.0, 66.5, 6.9))
    # Reserve clean open escape corridors for U4 3-side fanout, J4 butterfly fanout, and J2 USB-C butterfly fanout!
    occ_boxes.append((29.2, 7.8, 54.8, 31.8))   # U4 3-side staggered fanout collar (3-row bottom stagger)!
    occ_boxes.append((32.2, 34.2, 52.3, 44.3))  # OV2640 butterfly fanout highway between U4 & J4!
    occ_boxes.append((69.2, 37.3, 75.5, 46.7))  # USB-C butterfly diff-pair highway left of J2!
    # Reserve clean breathing collar around SOT-23-5/6 parts (U5, U6, U9)!
    occ_boxes.append((57.0, 11.2, 62.0, 15.8))  # U5 breathing zone
    occ_boxes.append((57.0, 19.7, 62.0, 24.3))  # U6 breathing zone
    occ_boxes.append((64.0, 39.2, 69.0, 44.8))  # U9 breathing zone
    occ_boxes.append((28.0, 30.8, 30.0, 34.2))  # Keep narrow left-of-camera vertical routing channel clear!
    occ_boxes.append((31.5, 32.2, 34.5, 33.8))  # Keep U4-to-J4 central channel clear (R20 relocated beside Q2/C24)!

    placements = {}
    for ref, (x, y, rot, side) in fixed.items():
        fp_full = comps[ref]["footprint"]
        crtyd = measure_footprint(libs, fp_full, rot, side)
        if ref == "U4":
            wbox = (x - 9.3, y - 12.8, x + 9.3, y + 12.8)
        else:
            wbox = (x + crtyd[0], y + crtyd[1], x + crtyd[2], y + crtyd[3])
        for prev_ref, pb in list(zip(placements.keys(), occ_boxes[7:])):
            if box_overlap(wbox, pb, gap=0.05):
                print(f"  [FIXED OVERLAP WARN] {ref} {wbox} overlaps {prev_ref} {pb}")
        occ_boxes.append(wbox)
        placements[ref] = (x, y, rot, side)

    # 2. Auto-snap all remaining 69 components onto Front (F.Cu) with generous 0.45mm courtyard spacing!
    auto_specs = [
        # Larger power & UI parts first
        ("C1",  12.0, 52.0, (0, 90)),
        ("D1",  14.0, 62.0, (0, 90)),
        ("D2",  29.0, 45.5, (90, 0)),
        ("SW1", 23.5, 11.5, (90, 0)),
        ("SW2", 76.0, 53.5, (0, 90)),
        ("D3",  54.5, 47.0, (90, 0)),
        ("D4",  62.0, 48.0, (0, 90)),
        ("F1",  18.0, 31.0, (0, 90)),
        ("Q2",  23.5, 18.5, (0, 90)),
        ("FB1", 62.5, 28.5, (0, 90)),
        ("C2",  16.5, 49.0, (90, 0)),
        ("C6",  26.5, 62.5, (0, 90)),
        ("C7",  29.0, 50.5, (90, 0)),
        ("C11", 68.0, 52.0, (90, 0)),
        ("C14", 56.5, 32.5, (0, 90)),
        ("DZ1", 17.5, 40.5, (0, 90)),
        ("LED1", 55.5, 44.5, (0, 90)),
        ("C10", 57.5, 60.0, (90, 0)),
        ("C13", 61.5, 41.5, (90, 0)),
        ("C21", 24.0,  9.5, (90, 0)),
        ("C26", 63.0, 31.0, (0, 90)),
        # 6CH PWM series resistors neatly centered between J4 (y=51.4) and J3 (y=57.7)!
        ("R22", 34.2, 54.6, (90, 0)),
        ("R23", 36.9, 54.6, (90, 0)),
        ("R24", 39.6, 54.6, (90, 0)),
        ("R25", 42.3, 54.6, (90, 0)),
        ("R26", 45.0, 54.6, (90, 0)),
        ("R27", 47.7, 54.6, (90, 0)),
        ("R21", 50.4, 54.6, (90, 0)),
        # USB-C 5.1k CC1/CC2 + 22R damping right beside U9/J2
        ("R12", 67.5, 35.5, (0, 90)),
        ("R13", 67.5, 48.0, (0, 90)),
        ("R14", 62.5, 40.0, (90, 0)),
        ("R15", 62.5, 44.5, (90, 0)),
        # MCU & Camera & RF passives
        ("R10", 25.0,  8.5, (0, 90)),
        ("C23", 25.0, 14.5, (0, 90)),
        ("C22", 25.0, 27.5, (0, 90)),
        ("R11", 59.5,  9.5, (0, 90)),
        ("R9",  59.5, 49.0, (0, 90)),
        ("R30", 59.5, 26.5, (0, 90)),
        ("R31", 59.5, 29.0, (0, 90)),
        ("R28", 55.5, 36.5, (0, 90)),
        ("C28", 55.5, 39.0, (0, 90)),
        ("R29", 55.5, 41.5, (0, 90)),
        ("C17", 59.5, 17.8, (0, 90)),
        ("C18", 63.2, 13.5, (0, 90)),
        ("C19", 63.2, 22.0, (0, 90)),
        ("C20", 63.2, 25.0, (0, 90)),
        ("C15", 62.0, 31.5, (0, 90)),
        ("C16", 63.0, 50.0, (0, 90)),
        ("R7",  18.0, 33.5, (0, 90)),
        ("R8",  18.0, 36.0, (0, 90)),
        ("C9",  18.0, 38.5, (0, 90)),
        ("R1",  18.0, 41.5, (0, 90)),
        ("C3",  18.0, 44.0, (0, 90)),
        ("C4",  28.0, 42.5, (0, 90)),
        ("R4",  28.0, 45.0, (0, 90)),
        ("R3",  28.0, 47.5, (0, 90)),
        ("R2",  28.0, 50.0, (0, 90)),
        ("C5",  18.0, 47.0, (0, 90)),
        ("R5",  28.0, 53.5, (0, 90)),
        ("R6",  28.0, 56.5, (0, 90)),
        ("C8",  31.0, 49.0, (0, 90)),
        ("C12", 62.0, 56.5, (0, 90)),
        ("C25", 24.5, 30.0, (0, 90)),
        ("C27", 69.5, 32.0, (0, 90)),
        ("C24", 10.5,  4.0, (0, 90)),
        ("R20", 10.5,  1.7, (0, 90)),
    ]

    assert set(fixed.keys()) | {s[0] for s in auto_specs} == set(comps.keys()), (
        f"Component mismatch! Missing={set(comps.keys()) - (set(fixed.keys()) | {s[0] for s in auto_specs})}"
    )

    for ref, tx, ty, pref_rots in auto_specs:
        fp_full = comps[ref]["footprint"]
        placed = False
        for rot in pref_rots:
            crtyd = measure_footprint(libs, fp_full, rot, "F")
            for rad_i in range(0, 180):
                rad = rad_i * 0.5
                if rad == 0:
                    cands = [(tx, ty)]
                else:
                    n_pts = max(8, int(2 * math.pi * rad / 0.9))
                    cands = [
                        (round((tx + rad * math.cos(2 * math.pi * k / n_pts)) * 2) / 2,
                         round((ty + rad * math.sin(2 * math.pi * k / n_pts)) * 2) / 2)
                        for k in range(n_pts)
                    ]
                for cx, cy in cands:
                    wbox = (cx + crtyd[0], cy + crtyd[1], cx + crtyd[2], cy + crtyd[3])
                    if not inside_rounded_board(wbox, W, H, R, margin=0.8):
                        continue
                    if any(box_overlap(wbox, ob, gap=0.42) for ob in occ_boxes):
                        continue
                    occ_boxes.append(wbox)
                    placements[ref] = (cx, cy, rot, "F")
                    placed = True
                    break
                if placed:
                    break
            if placed:
                break
        if not placed:
            raise RuntimeError(f"Could not place RX component {ref} on {W}x{H}mm board!")

    eng = PCBEngine("drone_rx_lr_fpv", W, H, R, PRETTY_DIR, grid_mm=0.20)
    comps, nets = eng.load_and_place(xml_path, placements)
    print(f"RX single-sided placement loaded: {len(comps)} parts on {W}x{H}mm")

    # Clean silkscreen branding on Back side (completely unobstructed!)
    eng.add_silk_text("AERO-LINK v1 RX DRONE RECEIVER | 84x68mm 4L REV1.0", 42.0, 29.0, size_mm=1.35, thickness_mm=0.20, layer=pcbnew.B_SilkS)
    eng.add_silk_text("ESP32-S3 | E22-400M22S | E01-ML01SP4 | OV2640 | 6CH PWM", 42.0, 34.0, size_mm=1.1, thickness_mm=0.16, layer=pcbnew.B_SilkS)

    eng._gnd_done = set()
    pre_anchors = {}  # net_name -> (skip_refs_set, list of (li, ix, iy))

    def reg_anchor(net_name, skip_ref, li, x_mm, y_mm):
        skips, ancs = pre_anchors.setdefault(net_name, (set(), []))
        skips.add(skip_ref)
        ancs.append((li, int(round(x_mm / eng.grid_mm)), int(round(y_mm / eng.grid_mm))))

    # 0. Pre-fanout ALL 3 fine-pitch SOT-23-5 / SOT-23-6 ICs (U5, U6, U9) cleanly onto via-backed or outward anchors!
    for ref_sot in ("U5", "U6", "U9"):
        fp_s = eng.footprints[ref_sot]
        fx, fy = pcbnew.ToMM(fp_s.GetPosition().x), pcbnew.ToMM(fp_s.GetPosition().y)
        for p in fp_s.Pads():
            nname = p.GetNetname()
            if not nname:
                continue
            px, py = pcbnew.ToMM(p.GetPosition().x), pcbnew.ToMM(p.GetPosition().y)
            if ref_sot == "U9":  # rot 90: pins at x=fx+/-0.95 & fx, y=fy+/-1.14
                dy_out = -0.85 if py < fy else 0.85
                is_mid = abs(px - fx) < 0.25
                if is_mid:
                    tx, ty = px, py + (dy_out * 1.9)
                    eng.add_track(px, py, tx, ty, pcbnew.F_Cu, nname, 0.16)
                    eng.add_via(tx, ty, nname, od_mm=0.45, drill_mm=0.25)
                    if nname == "GND":
                        eng._gnd_done.add((ref_sot, p.GetNumber(), round(px, 2), round(py, 2)))
                    else:
                        reg_anchor(nname, ref_sot, 1, tx, ty)
                else:
                    # Corner pins fan diagonally OUTWARD away from middle pin via -> zero crowding!
                    dx_lat = -1.10 if px < fx else 1.10
                    mx, my = px, py + dy_out
                    tx, ty = round(px + dx_lat, 2), round(my + (dy_out * 0.4), 2)
                    eng.add_track(px, py, mx, my, pcbnew.F_Cu, nname, 0.16)
                    eng.add_track(mx, my, tx, ty, pcbnew.F_Cu, nname, 0.16)
                    eng.add_via(tx, ty, nname, od_mm=0.45, drill_mm=0.25)
                    reg_anchor(nname, ref_sot, 1 if py > fy else 2, tx, ty)
            else:  # U5, U6 rot 0 -> pins along left/right
                dx_out = -1.60 if px < fx else 1.60
                tx, ty = px + dx_out, py
                eng.add_track(px, py, tx, ty, pcbnew.F_Cu, nname, 0.16)
                if nname == "GND":
                    eng.add_via(tx, ty, "GND", od_mm=0.45, drill_mm=0.25)
                    eng._gnd_done.add((ref_sot, p.GetNumber(), round(px, 2), round(py, 2)))
                else:
                    is_mid = abs(py - fy) < 0.25
                    if is_mid:
                        eng.add_via(tx, ty, nname, od_mm=0.45, drill_mm=0.25)
                        reg_anchor(nname, ref_sot, 1, tx, ty)
                    else:
                        reg_anchor(nname, ref_sot, 0, tx, ty)

    # 0b. PRO PAD-CLEAR USB-C BUTTERFLY DIFF-PAIR FANOUT FOR J2 (pad center j2x=75.755, left edge=75.03 -> bend at x<=74.65!)
    j2_fp = eng.footprints["J2"]
    j2_by_num = {}
    for p in j2_fp.Pads():
        j2_by_num.setdefault(p.GetNumber(), []).append(p)
    j2x = pcbnew.ToMM(j2_by_num["A7"][0].GetPosition().x)  # 75.755 mm
    cy0 = 42.00
    for p_gnd in j2_by_num.get("A1", []) + j2_by_num.get("B1", []) + j2_by_num.get("A12", []) + j2_by_num.get("B12", []):
        gx, gy = pcbnew.ToMM(p_gnd.GetPosition().x), pcbnew.ToMM(p_gnd.GetPosition().y)
        ty_s1 = (cy0 + 4.32) if gy > cy0 else (cy0 - 4.32)
        eng.add_track(gx, gy, j2x + 0.915, ty_s1, pcbnew.F_Cu, "GND", 0.25)
        eng._gnd_done.add(("J2", p_gnd.GetNumber(), round(gx, 2), round(gy, 2)))

    x_b = j2x - 1.105  # 74.65 mm (0.38mm clear of pad end!)
    x_v = j2x - 2.755  # 73.00 mm (DN vias)
    x_e = j2x - 4.555  # 71.20 mm (clean exit anchors)
    y_b5, y_b6, y_a7, y_a6, y_b7, y_a5 = cy0 - 1.75, cy0 - 0.75, cy0 - 0.25, cy0 + 0.25, cy0 + 0.75, cy0 + 1.25
    eng.add_track(j2x, y_b6, x_b, y_b6, pcbnew.F_Cu, "/USB_DP_CONN", 0.15)
    eng.add_track(x_b, y_b6, x_b - 0.65, y_b6 - 0.65, pcbnew.F_Cu, "/USB_DP_CONN", 0.15)
    eng.add_track(x_b - 0.65, y_b6 - 0.65, x_e, y_b6 - 0.65, pcbnew.F_Cu, "/USB_DP_CONN", 0.15)
    eng.add_track(j2x, y_a6, x_e, y_a6, pcbnew.F_Cu, "/USB_DP_CONN", 0.15)
    eng.add_track(x_e, y_a6, x_e, y_b6 - 0.65, pcbnew.F_Cu, "/USB_DP_CONN", 0.15)
    eng.add_track(x_e, 41.20, x_e - 1.20, 41.20, pcbnew.F_Cu, "/USB_DP_CONN", 0.16)
    eng.add_via(x_e - 1.20, 41.20, "/USB_DP_CONN", od_mm=0.45, drill_mm=0.25)
    reg_anchor("/USB_DP_CONN", "J2", 1, x_e - 1.20, 41.20)

    eng.add_track(j2x, y_a7, x_b - 0.40, y_a7, pcbnew.F_Cu, "/USB_DN_CONN", 0.15)
    eng.add_track(x_b - 0.40, y_a7, x_b - 0.70, y_a7 - 0.30, pcbnew.F_Cu, "/USB_DN_CONN", 0.15)
    eng.add_track(x_b - 0.70, y_a7 - 0.30, x_v, y_a7 - 0.30, pcbnew.F_Cu, "/USB_DN_CONN", 0.15)
    eng.add_via(x_v, y_a7 - 0.30, "/USB_DN_CONN", od_mm=0.45, drill_mm=0.25)
    eng.add_track(j2x, y_b7, x_b - 0.40, y_b7, pcbnew.F_Cu, "/USB_DN_CONN", 0.15)
    eng.add_track(x_b - 0.40, y_b7, x_b - 0.70, y_b7 + 0.30, pcbnew.F_Cu, "/USB_DN_CONN", 0.15)
    eng.add_track(x_b - 0.70, y_b7 + 0.30, x_v, y_b7 + 0.30, pcbnew.F_Cu, "/USB_DN_CONN", 0.15)
    eng.add_via(x_v, y_b7 + 0.30, "/USB_DN_CONN", od_mm=0.45, drill_mm=0.25)
    eng.add_track(x_v, y_a7 - 0.30, x_v, y_b7 + 0.30, pcbnew.In2_Cu, "/USB_DN_CONN", 0.18)
    eng.add_track(x_v, cy0 + 0.30, x_e, cy0 + 0.30, pcbnew.In2_Cu, "/USB_DN_CONN", 0.18)
    reg_anchor("/USB_DN_CONN", "J2", 1, x_e, cy0 + 0.30)

    eng.add_track(j2x, y_a5, x_b, y_a5, pcbnew.F_Cu, "Net-(J2-CC1)", 0.15)
    eng.add_track(x_b, y_a5, x_b - 0.65, y_a5 + 0.65, pcbnew.F_Cu, "Net-(J2-CC1)", 0.15)
    eng.add_track(x_b - 0.65, y_a5 + 0.65, x_e, y_a5 + 0.65, pcbnew.F_Cu, "Net-(J2-CC1)", 0.15)
    reg_anchor("Net-(J2-CC1)", "J2", 0, x_e, round((y_a5 + 0.65) * 5) / 5)

    eng.add_track(j2x, y_b5, x_b, y_b5, pcbnew.F_Cu, "Net-(J2-CC2)", 0.15)
    eng.add_track(x_b, y_b5, x_b - 0.45, y_b5 - 0.45, pcbnew.F_Cu, "Net-(J2-CC2)", 0.15)
    eng.add_track(x_b - 0.45, y_b5 - 0.45, x_e, y_b5 - 0.45, pcbnew.F_Cu, "Net-(J2-CC2)", 0.15)
    reg_anchor("Net-(J2-CC2)", "J2", 0, x_e, round((y_b5 - 0.45) * 5) / 5)

    y_vb_top = cy0 - 2.45
    y_vb_bot = cy0 + 2.45
    y_vb_t2 = y_vb_top - 0.85
    y_vb_b2 = y_vb_bot + 0.85
    eng.add_track(j2x, y_vb_top, x_b, y_vb_top, pcbnew.F_Cu, "VBUS_5V", 0.22)
    eng.add_track(x_b, y_vb_top, x_b - 0.85, y_vb_t2, pcbnew.F_Cu, "VBUS_5V", 0.22)
    eng.add_track(x_b - 0.85, y_vb_t2, x_e, y_vb_t2, pcbnew.F_Cu, "VBUS_5V", 0.22)
    eng.add_via(x_e, y_vb_t2, "VBUS_5V", od_mm=0.50, drill_mm=0.28)
    eng.add_track(j2x, y_vb_bot, x_b, y_vb_bot, pcbnew.F_Cu, "VBUS_5V", 0.22)
    eng.add_track(x_b, y_vb_bot, x_b - 0.85, y_vb_b2, pcbnew.F_Cu, "VBUS_5V", 0.22)
    eng.add_track(x_b - 0.85, y_vb_b2, x_e, y_vb_b2, pcbnew.F_Cu, "VBUS_5V", 0.22)
    eng.add_via(x_e, y_vb_b2, "VBUS_5V", od_mm=0.50, drill_mm=0.28)
    eng.add_track(x_e, y_vb_t2, x_e, y_vb_b2, pcbnew.B_Cu, "VBUS_5V", 0.30)
    reg_anchor("VBUS_5V", "J2", 2, x_e, round(y_vb_t2 * 5) / 5)

    # 1. PRO 3-SIDE STAGGERED FANOUT FOR ESP32-S3 (U4 @ x=42.0, 1.27mm pitch -> 2.54mm same-row/col via pitch!)
    u4_fp = eng.footprints["U4"]
    for p in u4_fp.Pads():
        pnum = p.GetNumber()
        if not pnum.isdigit():
            continue
        pi = int(pnum)
        if pi >= 41:
            continue
        nname = p.GetNetname()
        if not nname:
            continue
        px, py = pcbnew.ToMM(p.GetPosition().x), pcbnew.ToMM(p.GetPosition().y)
        if 1 <= pi <= 14:  # Left side (x=33.25, pad left edge=32.50)
            vx = 31.40 if (pi % 2 == 0) else 29.80
            vy = py
            li = 1 if (pi % 2 == 0) else 2
        elif 15 <= pi <= 26:  # Bottom side (y=26.00, pad bottom edge=26.75 -> 3 rows, 3.81mm H pitch!)
            vx = px
            r3 = (pi - 15) % 3
            vy = (27.60, 29.20, 30.80)[r3]
            li = 1 if r3 != 1 else 2
        else:  # Right side 27..40 (x=50.75, pad right edge=51.50)
            vx = 52.60 if (pi % 2 == 1) else 54.20
            vy = py
            li = 1 if (pi % 2 == 1) else 2
        eng.add_track(px, py, vx, vy, pcbnew.F_Cu, nname, 0.18)
        eng.add_via(vx, vy, nname, od_mm=0.45, drill_mm=0.25)
        if nname == "GND":
            eng._gnd_done.add(("U4", pnum, round(px, 2), round(py, 2)))
        else:
            reg_anchor(nname, "U4", li, vx, vy)

    # 2. PRO PAD-CLEAR BUTTERFLY + WIDE 3-ROW STAGGERED FANOUT FOR OV2640 FPC (J4 @ x=42.0, y=46.5, pads y=44.65!)
    #    3 staggered rows spaced 2.00mm vertically (38.8, 36.8, 34.8) & 2.85mm horizontally -> 5.8mm open highway below U4!
    j4_fp = eng.footprints["J4"]
    j4_pads = {p.GetNumber(): p for p in j4_fp.Pads() if p.GetNumber().isdigit()}
    for pin_i in range(3, 24):
        p = j4_pads.get(str(pin_i))
        if not p:
            continue
        nname = p.GetNetname()
        if not nname:
            continue
        px = pcbnew.ToMM(p.GetPosition().x)
        py = pcbnew.ToMM(p.GetPosition().y)  # 44.65 mm
        k = pin_i - 13  # -10 .. +10 centered on Pin 13 (x=42.25)
        x_fan = round(42.25 + k * 0.95, 2)
        dx = x_fan - px  # +/- 0.45 * |k|
        y_turn = round(py - 1.00 - (10 - abs(k)) * 0.46, 2)
        y_diag_end = round(y_turn - abs(dx), 2)  # ~39.15 mm
        row = pin_i % 3  # 0 -> 38.60 (In2.Cu), 1 -> 36.60 (B.Cu), 2 -> 34.60 (In2.Cu), 2.85mm H x 2.00mm V!
        vy = (38.60, 36.60, 34.60)[row]
        eng.add_track(px, py, px, y_turn, pcbnew.F_Cu, nname, 0.15)
        if abs(dx) > 1e-3:
            eng.add_track(px, y_turn, x_fan, y_diag_end, pcbnew.F_Cu, nname, 0.15)
        eng.add_track(x_fan, y_diag_end, x_fan, vy, pcbnew.F_Cu, nname, 0.15)
        eng.add_via(x_fan, vy, nname, od_mm=0.45, drill_mm=0.25)
        if nname == "GND":
            eng._gnd_done.add(("J4", str(pin_i), round(px, 2), round(py, 2)))
        else:
            reg_anchor(nname, "J4", 1 if row != 1 else 2, x_fan, vy)

    # 2b. Tie Q1 (AO4407A SOIC-8) Drain pins (5,6,7,8) & Source pins (1,2,3) directly on F.Cu with heavy 0.55mm bars!
    q1_pads = {p.GetNumber(): p for p in eng.footprints["Q1"].Pads()}
    for grp_nums in (("5", "6", "7", "8"), ("1", "2", "3")):
        pts_q = [(pcbnew.ToMM(q1_pads[n].GetPosition().x), pcbnew.ToMM(q1_pads[n].GetPosition().y), q1_pads[n].GetNetname())
                 for n in grp_nums if n in q1_pads]
        if len(pts_q) >= 2 and pts_q[0][2]:
            for (x1, y1, nn), (x2, y2, _) in zip(pts_q[:-1], pts_q[1:]):
                eng.add_track(x1, y1, x2, y2, pcbnew.F_Cu, nn, 0.55)

    # 2b2. Tie J3 (3x6 6CH Servo Header) middle-row +5V_MAIN pins directly with ONE heavy 0.55mm servo power bus bar on In2.Cu!
    j3_5v = sorted(
        [(pcbnew.ToMM(p.GetPosition().x), pcbnew.ToMM(p.GetPosition().y))
         for p in eng.footprints["J3"].Pads() if p.GetNetname() == "+5V_MAIN"],
        key=lambda xy: xy[0]
    )
    if len(j3_5v) >= 2:
        eng.add_track(j3_5v[0][0], j3_5v[0][1], j3_5v[-1][0], j3_5v[-1][1], pcbnew.In2_Cu, "+5V_MAIN", 0.55)
        reg_anchor("+5V_MAIN", "J3", 1, j3_5v[0][0], j3_5v[0][1])
        reg_anchor("+5V_MAIN", "J3", 1, j3_5v[-1][0], j3_5v[-1][1])

    # 2c. Pre-tie U3 (AMS1117-3.3 SOT-223-3_TabPin2) VOUT pin 2 <-> Tab pin 2 and drop clean In2.Cu power anchor at midpoint!
    u3_p2s = [p for p in eng.footprints["U3"].Pads() if p.GetNumber() == "2"]
    u3p2x, u3p2y = pcbnew.ToMM(u3_p2s[0].GetPosition().x), pcbnew.ToMM(u3_p2s[0].GetPosition().y)
    u3p4x, u3p4y = pcbnew.ToMM(u3_p2s[-1].GetPosition().x), pcbnew.ToMM(u3_p2s[-1].GetPosition().y)
    eng.add_track(u3p2x, u3p2y, u3p4x, u3p4y, pcbnew.F_Cu, "+3V3_RF", 0.35)
    vx_rf, vy_rf = round((u3p2x + u3p4x) * 0.5, 2), round((u3p2y + u3p4y) * 0.5, 2)
    eng.add_via(vx_rf, vy_rf, "+3V3_RF", od_mm=0.50, drill_mm=0.28)
    reg_anchor("+3V3_RF", "U3", 1, vx_rf, vy_rf)

    # 2d. Targeted early GND fanout ONLY on tight RF/LDO/Buck pins (U7, U3, C13, C14, C22, C9, LED1, R1, R6)
    for ref_g in ("U7", "U3", "C13", "C14", "C22", "C9", "LED1", "R1", "R6"):
        for pad in eng.footprints[ref_g].Pads():
            if pad.GetNetname() == "GND" and pad.GetAttribute() == pcbnew.PAD_ATTRIB_SMD:
                gx, gy = pcbnew.ToMM(pad.GetPosition().x), pcbnew.ToMM(pad.GetPosition().y)
                key = (ref_g, pad.GetNumber(), round(gx, 2), round(gy, 2))
                if key in eng._gnd_done:
                    continue
                for dx_g, dy_g in ((1.35, 0), (-1.35, 0), (0, 1.35), (0, -1.35), (1.1, 1.1), (-1.1, -1.1)):
                    vx_g, vy_g = round(gx + dx_g, 2), round(gy + dy_g, 2)
                    if eng._via_clear(vx_g, vy_g, eng.net_id_map["GND"], od_mm=0.45, clearance=0.22) and eng._seg_clear(gx, gy, vx_g, vy_g, 0, eng.net_id_map["GND"], 0.18, clearance=0.21):
                        eng.add_track(gx, gy, vx_g, vy_g, pcbnew.F_Cu, "GND", 0.18)
                        eng.add_via(vx_g, vy_g, "GND", od_mm=0.45, drill_mm=0.25)
                        eng._gnd_done.add(key)
                        break

    # Helper: route a net connecting all pre-fanned anchors AND remaining pads in greedy nearest-first MST order!
    def route_rx_net(net_name, width_mm=0.18, allow_layers=(0, 1, 2), prefer_layer=None):
        if net_name not in nets:
            return True
        if net_name not in pre_anchors:
            ok = eng.route_net(net_name, width_mm=width_mm, allow_layers=allow_layers, prefer_layer=prefer_layer)
            if not ok and width_mm > 0.18:
                ok = eng.route_net(net_name, width_mm=0.18, allow_layers=(0, 1, 2), prefer_layer=None)
            return ok
        skip_refs, init_ancs = pre_anchors[net_name]
        nid = eng.net_id_map[net_name]
        routed_tree = {init_ancs[0]}
        all_ok = True
        rem_ancs = list(init_ancs[1:])
        while rem_ancs:
            rem_ancs.sort(key=lambda a: min(abs(a[1] - t[1]) + abs(a[2] - t[2]) for t in routed_tree))
            extra_anc = rem_ancs.pop(0)
            alt_goals = list(routed_tree)
            for gn in list(routed_tree):
                if gn in init_ancs and gn[0] != 0:
                    for alt_l in (1, 2):
                        alt_goals.append((alt_l, gn[1], gn[2]))
            path = eng._route_astar([extra_anc], alt_goals, nid, min(width_mm, 0.20), allow_layers=(0, 1, 2), prefer_layer=prefer_layer)
            if path is None:
                alt_starts = [(alt_l, extra_anc[1], extra_anc[2]) for alt_l in (1, 2, 0)] if extra_anc[0] != 0 else [extra_anc]
                for try_aw in (0.18, 0.15):
                    path = eng._route_astar(alt_starts, alt_goals, nid, try_aw, allow_layers=(0, 1, 2))
                    if path is not None:
                        width_mm = try_aw
                        break
            if path is None:
                print(f"  [ROUTE FAIL] Pre-fanned anchor-to-anchor failed on '{net_name}' {extra_anc}")
                all_ok = False
                continue
            eng._commit_path(path, net_name, min(width_mm, 0.20))
            for node in path:
                routed_tree.add(node)
            for na, nb in zip(path[:-1], path[1:]):
                if na[0] != nb[0]:
                    for al in (0, 1, 2):
                        routed_tree.add((al, na[1], na[2]))

        other_pads = []
        for ref, fp in eng.footprints.items():
            if ref in skip_refs:
                continue
            for pad in fp.Pads():
                if pad.GetNetname() == net_name:
                    other_pads.append((ref, pad))
        while other_pads:
            def pad_dist(rp):
                ppos = rp[1].GetPosition()
                ixp, iyp = pcbnew.ToMM(ppos.x) / eng.grid_mm, pcbnew.ToMM(ppos.y) / eng.grid_mm
                return min(abs(ixp - t[1]) + abs(iyp - t[2]) for t in routed_tree)
            other_pads.sort(key=pad_dist)
            ref, pad = other_pads.pop(0)
            esc = eng._find_escape(pad, nid, min(width_mm, 0.20))
            if esc is None:
                esc = eng._find_escape(pad, nid, 0.16, force_via=True)
            if esc is None:
                print(f"  [ROUTE FAIL] No escape for '{net_name}' pad {ref}.{pad.GetNumber()}")
                all_ok = False
                continue
            li, ix, iy, pts, w_info = esc
            used_w = min(width_mm, 0.20)
            goals_now = list(routed_tree)
            for ia in init_ancs:
                if ia[0] != 0:
                    for alt_l in (1, 2):
                        goals_now.append((alt_l, ia[1], ia[2]))
            path = eng._route_astar([(li, ix, iy)], goals_now, nid, used_w, allow_layers=allow_layers, prefer_layer=prefer_layer)
            if path is not None:
                if isinstance(w_info, tuple):
                    w_esc, stub_li, vx, vy = w_info
                    for (x1, y1), (x2, y2) in zip(pts[:-1], pts[1:]):
                        eng.add_track(x1, y1, x2, y2, eng.route_layers[stub_li], net_name, w_esc)
                    eng.add_via(vx, vy, net_name, od_mm=0.45, drill_mm=0.25)
                else:
                    for (x1, y1), (x2, y2) in zip(pts[:-1], pts[1:]):
                        eng.add_track(x1, y1, x2, y2, eng.route_layers[li], net_name, w_info)
            else:
                esc2 = eng._find_escape(pad, nid, 0.16, force_via=True)
                if esc2 is not None:
                    li2, ix2, iy2, pts2, w_info2 = esc2
                    used_w = 0.18
                    path = eng._route_astar([(li2, ix2, iy2)], goals_now, nid, used_w, allow_layers=(0, 1, 2))
                    if path is not None:
                        if isinstance(w_info2, tuple):
                            w_esc2, stub_li2, vx2, vy2 = w_info2
                            for (x1, y1), (x2, y2) in zip(pts2[:-1], pts2[1:]):
                                eng.add_track(x1, y1, x2, y2, eng.route_layers[stub_li2], net_name, w_esc2)
                            eng.add_via(vx2, vy2, net_name, od_mm=0.45, drill_mm=0.25)
                        else:
                            for (x1, y1), (x2, y2) in zip(pts2[:-1], pts2[1:]):
                                eng.add_track(x1, y1, x2, y2, eng.route_layers[li2], net_name, w_info2)
            if path is None:
                # Distance-sorted 2D grid escape-via search (straight or L-stub on F.Cu, zero perturbation to passing nets)
                ppos_f = pad.GetPosition()
                fpx, fpy = pcbnew.ToMM(ppos_f.x), pcbnew.ToMM(ppos_f.y)
                ix0, iy0 = int(round(fpx / eng.grid_mm)), int(round(fpy / eng.grid_mm))
                grid_cands = []
                for dix in range(-14, 15):
                    for diy in range(-14, 15):
                        ix_f, iy_f = ix0 + dix, iy0 + diy
                        if not (1 <= ix_f < eng.nx - 1 and 1 <= iy_f < eng.ny - 1):
                            continue
                        gx_f, gy_f = round(ix_f * eng.grid_mm, 2), round(iy_f * eng.grid_mm, 2)
                        dist_f = math.hypot(gx_f - fpx, gy_f - fpy)
                        if 0.65 <= dist_f <= 2.80:
                            grid_cands.append((dist_f, ix_f, iy_f, gx_f, gy_f))
                grid_cands.sort(key=lambda t: t[0])
                tried_fb = 0
                for clr_try in (0.20, 0.18):
                    for _, ix_f, iy_f, gx_f, gy_f in grid_cands:
                        if tried_fb >= 10:
                            break
                        if not eng._via_clear(gx_f, gy_f, nid, od_mm=0.45, clearance=clr_try):
                            continue
                        stub_segs = None
                        if eng._seg_clear(fpx, fpy, gx_f, gy_f, 0, nid, 0.16, clearance=clr_try):
                            stub_segs = [(fpx, fpy, gx_f, gy_f)]
                        elif (eng._seg_clear(fpx, fpy, gx_f, fpy, 0, nid, 0.16, clearance=clr_try)
                              and eng._seg_clear(gx_f, fpy, gx_f, gy_f, 0, nid, 0.16, clearance=clr_try)):
                            stub_segs = [(fpx, fpy, gx_f, fpy), (gx_f, fpy, gx_f, gy_f)]
                        elif (eng._seg_clear(fpx, fpy, fpx, gy_f, 0, nid, 0.16, clearance=clr_try)
                              and eng._seg_clear(fpx, gy_f, gx_f, gy_f, 0, nid, 0.16, clearance=clr_try)):
                            stub_segs = [(fpx, fpy, fpx, gy_f), (fpx, gy_f, gx_f, gy_f)]
                        if stub_segs is None:
                            continue
                        cand_starts = [(tli, ix_f, iy_f) for tli in (1, 2) if eng.occ[tli, ix_f, iy_f] in (0, nid)]
                        if not cand_starts:
                            continue
                        tried_fb += 1
                        path = eng._route_astar(cand_starts, goals_now, nid, 0.18, allow_layers=(0, 1, 2))
                        if path is not None:
                            used_w = 0.18
                            for x1s, y1s, x2s, y2s in stub_segs:
                                eng.add_track(x1s, y1s, x2s, y2s, pcbnew.F_Cu, net_name, 0.16)
                            eng.add_via(gx_f, gy_f, net_name, od_mm=0.45, drill_mm=0.25)
                            break
                    if path is not None or tried_fb >= 10:
                        break
            if path is None:
                print(f"  [ROUTE FAIL] Pre-fanned net '{net_name}' failed to connect {ref}.{pad.GetNumber()}")
                all_ok = False
                continue
            eng._commit_path(path, net_name, used_w)
            for node in path:
                routed_tree.add(node)
            for na, nb in zip(path[:-1], path[1:]):
                if na[0] != nb[0]:
                    for al in (0, 1, 2):
                        routed_tree.add((al, na[1], na[2]))
        return all_ok

    # 3. Textbook 4-Layer Routing Order:
    #    1) Local tight loops (incl. /VCC_NRF & +5V_SYS) -> 2) USB -> 3) Central OV2640 Camera Bus
    #    -> 4) +3V3_RF -> 5) RF & 6CH PWM -> 6) Remaining LDO & Power Trunks!
    local_tight = [
        "Net-(J3-CH1_ROLL)", "Net-(J3-CH2_PITCH)", "Net-(J3-CH3_THR)",
        "Net-(J3-CH4_YAW)", "Net-(J3-CH5_AUX1)", "Net-(J3-CH6_AUX2)",
        "Net-(U1-COMP)", "Net-(U1-FREQ)", "Net-(U1-BST)", "Net-(U1-EN)",
        "Net-(C4-Pad1)", "/MP_FB", "Net-(DZ1-A)", "Net-(LED1-A)", "VBAT_ADC",
        "/LORA_RX_SW", "/LORA_TX_SW", "/VCC_NRF", "+5V_SYS",
    ]
    usb_nets = [
        "Net-(J2-CC1)", "Net-(J2-CC2)",
        "/USB_DP_CONN", "/USB_DN_CONN",
        "Net-(U9-IO1_B)", "Net-(U9-IO2_B)",
        "/USB_DP_ESD", "/USB_DN_ESD",
        "ESP_USB_DP", "ESP_USB_DN", "VBUS_5V",
    ]
    cam_head = ["CAM_D6", "CAM_D7", "CAM_SIOD", "CAM_XCLK", "CAM_SIOC", "CAM_PCLK", "CAM_D5"]
    cam_nets = cam_head + sorted([n for n in nets if "CAM_" in n and n not in cam_head])
    rf_pwm_nets = [
        "+3V3_MCU", "+3V3_RF",
        "LORA_DIO1", "LORA_BUSY",
        "CH4_RAW",
        "SPI_MISO", "SPI_MOSI", "SPI_SCK", "LORA_NSS",
        "CH6_RX0", "CH5_TX0", "CH3_RAW", "CH2_RAW", "CH1_RAW",
        "ESP_EN", "ESP_BOOT",
        "NRF_CE", "NRF_CSN",
    ]
    cam_ldo_nets = ["+2V8_CAM", "+1V2_CAM"]
    pwr_heavy = ["Net-(J1-VBAT+)", "/VBAT_FUSED", "Net-(Q1-D1)", "+VBAT", "/BUCK_SW", "+5V_MAIN"]

    done_nets = {"GND"}
    failed_nets = []
    for group, w_def, pref_l in [
        (local_tight, 0.18, 0),
        (usb_nets, 0.18, 0),
        (cam_nets, 0.18, None),
        (rf_pwm_nets, 0.18, None),
        (cam_ldo_nets, 0.20, None),
        (pwr_heavy, 0.26, 1),
    ]:
        for n in group:
            if n in nets and n not in done_nets:
                done_nets.add(n)
                pl = 1 if n == "/USB_DN_CONN" else (2 if n == "VBUS_5V" else pref_l)
                w_use = 0.20 if n in ("+5V_MAIN", "+5V_SYS", "/VCC_NRF", "+3V3_RF", "+3V3_MCU") else w_def
                if not route_rx_net(n, width_mm=w_use, allow_layers=(0, 1, 2), prefer_layer=pl):
                    failed_nets.append(n)

    rem_nets = sorted([n for n in nets if n not in done_nets], key=lambda x: len(nets[x]))
    for n in rem_nets:
        if not route_rx_net(n, width_mm=0.18, allow_layers=(0, 1, 2)):
            failed_nets.append(n)

    print(f"RX routing finished | Failed signal nets: {len(failed_nets)} {failed_nets}")

    # 4. Pass-2 Full SMD GND fanout + stitching + solid In1.Cu GND & B.Cu GND pour!
    eng.fanout_gnd_pads(use_astar_fallback=True, max_dist_mm=6.0)
    stitched = eng.add_gnd_stitching_vias(step_mm=5.5, margin_mm=1.6)
    print(f"RX GND stitching vias added: {stitched}")
    eng.add_gnd_zones(layers=(pcbnew.In1_Cu, pcbnew.B_Cu))

    eng.fill_zones_and_save(pcb_path)
    summary = eng.run_native_drc(pcb_path, drc_txt, drc_json)
    return summary["status"] == "PASS"


if __name__ == "__main__":
    ok = build_rx_pcb()
    sys.exit(0 if ok else 1)
