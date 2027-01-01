#!/usr/bin/env python3
"""
Clean, deterministic KiCad 7 (.kicad_sch + .kicad_pro + sym-lib-table + fp-lib-table)
schematic builder with exact 2.54mm grid pin coordinates, textbook IC/passive symbols,
bus-grouped power rails, automatic segment splitting at junctions, and zero-overlap layout.
"""
import json
import os
import uuid


def uid():
    return str(uuid.uuid4())


def snap(v):
    return round(v, 4)


class SymbolDef:
    def __init__(self, name, ref_prefix="U", pins=None, width=15.24, height=None,
                 kind="ic", pin_len=2.54, value_default=None, in_bom=True, on_board=True,
                 is_power=False):
        self.name = name
        self.ref_prefix = ref_prefix
        self.pins = pins or []
        self.width = width
        self.pin_len = pin_len
        self.kind = kind
        self.value_default = value_default or name
        self.in_bom = in_bom
        self.on_board = on_board
        self.is_power = is_power

        if height is not None:
            self.height = height
        else:
            max_l = sum(1 for p in self.pins if p["side"] == "L")
            max_r = sum(1 for p in self.pins if p["side"] == "R")
            rows = max(max_l, max_r, 2)
            self.height = max(5.08, (rows + 1) * 2.54)

        self.pin_coords = {}  # num -> (px, py) in symbol coords (+Y UP)
        self._compute_pin_coords()

    def _compute_pin_coords(self):
        hw = self.width / 2.0
        hh = self.height / 2.0
        L = self.pin_len
        if self.kind in ("power_vcc", "power_gnd", "pwr_flag"):
            self.pin_coords["1"] = (0.0, 0.0)
            return
        if self.kind in ("res_h", "cap_h", "cpol_h", "ind_h", "diode_h", "fuse_h", "fb_h"):
            self.pin_coords["1"] = (-5.08, 0.0)
            self.pin_coords["2"] = (5.08, 0.0)
            return
        if self.kind == "led_v":
            # Top pin = Pin 2 (Anode A), Bottom pin = Pin 1 (Cathode K) -> matches KiCad LED_0805!
            self.pin_coords["2"] = (0.0, 5.08)
            self.pin_coords["1"] = (0.0, -5.08)
            return
        if self.kind in ("res_v", "cap_v", "cpol_v", "diode_v", "zener_v", "sw_v"):
            # Top pin = Pin 1 (+ / K), Bottom pin = Pin 2 (- / A)
            self.pin_coords["1"] = (0.0, 5.08)
            self.pin_coords["2"] = (0.0, -5.08)
            return

        left_pins = [p for p in self.pins if p["side"] == "L"]
        right_pins = [p for p in self.pins if p["side"] == "R"]
        top_pins = [p for p in self.pins if p["side"] == "T"]
        bot_pins = [p for p in self.pins if p["side"] == "B"]

        def spread(count):
            if count == 0:
                return []
            top = ((count - 1) / 2.0) * 2.54
            return [snap(top - i * 2.54) for i in range(count)]

        for p, py in zip(left_pins, spread(len(left_pins))):
            self.pin_coords[str(p["num"])] = (snap(-hw - L), py)
        for p, py in zip(right_pins, spread(len(right_pins))):
            self.pin_coords[str(p["num"])] = (snap(hw + L), py)
        for p, px in zip(top_pins, spread(len(top_pins))):
            self.pin_coords[str(p["num"])] = (snap(-px), snap(hh + L))
        for p, px in zip(bot_pins, spread(len(bot_pins))):
            self.pin_coords[str(p["num"])] = (snap(-px), snap(-hh - L))

    def to_sexpr(self, lib_prefix="drone_rf"):
        full_id = f"{lib_prefix}:{self.name}"
        in_bom = "yes" if self.in_bom else "no"
        on_board = "yes" if self.on_board else "no"
        power_tag = "(power) " if self.is_power else ""
        hide_nums = " (pin_numbers hide)" if self.kind != "ic" else ""
        hide_names = " (pin_names (offset 0.8) hide)" if self.kind != "ic" else " (pin_names (offset 0.8))"

        lines = [
            f'    (symbol "{full_id}" {power_tag}{hide_nums}{hide_names} (in_bom {in_bom}) (on_board {on_board})'
        ]
        ref_hide = " hide" if self.is_power else ""
        if self.kind == "ic":
            ry = snap(self.height / 2.0 + 1.5)
            vy = snap(-self.height / 2.0 - 1.5)
            rx, vx = 0, 0
        elif self.kind.endswith("_h"):
            rx, ry, vx, vy = 0, 2.2, 0, -2.2
        elif self.kind.endswith("_v"):
            rx, ry, vx, vy = 2.4, 1.0, 2.4, -1.0
        elif self.kind == "power_vcc":
            rx, ry, vx, vy = 0, 4.5, 0, 3.2
        elif self.kind == "power_gnd":
            rx, ry, vx, vy = 0, -4.5, 0, -3.5
        else:
            rx, ry, vx, vy = 0, 3.5, 0, 2.4

        lines.append(f'      (property "Reference" "{self.ref_prefix}" (at {rx} {ry} 0) (effects (font (size 1.15 1.15)){ref_hide}))')
        lines.append(f'      (property "Value" "{self.value_default}" (at {vx} {vy} 0) (effects (font (size 1.1 1.1))))')
        lines.append(f'      (property "Footprint" "" (at 0 0 0) (effects (font (size 1.1 1.1)) hide))')
        lines.append(f'      (property "Datasheet" "~" (at 0 0 0) (effects (font (size 1.1 1.1)) hide))')

        lines.append(f'      (symbol "{self.name}_0_1"')
        lines.extend(self._graphics_lines())
        lines.append('      )')
        lines.append(f'      (symbol "{self.name}_1_1"')
        lines.extend(self._pin_lines())
        lines.append('      )')
        lines.append('    )')
        return "\n".join(lines)

    def _graphics_lines(self):
        k = self.kind
        g = []
        if k == "ic":
            hw, hh = snap(self.width / 2.0), snap(self.height / 2.0)
            g.append(f'        (rectangle (start {-hw} {hh}) (end {hw} {-hh}) (stroke (width 0.254) (type default)) (fill (type background)))')
        elif k == "power_vcc":
            g.append('        (polyline (pts (xy 0 0) (xy 0 2.0)) (stroke (width 0.254) (type default)) (fill (type none)))')
            g.append('        (polyline (pts (xy -1.0 1.0) (xy 0 2.0) (xy 1.0 1.0)) (stroke (width 0.254) (type default)) (fill (type none)))')
        elif k == "power_gnd":
            g.append('        (polyline (pts (xy 0 0) (xy 0 -1.27)) (stroke (width 0.254) (type default)) (fill (type none)))')
            g.append('        (polyline (pts (xy -1.5 -1.27) (xy 1.5 -1.27)) (stroke (width 0.254) (type default)) (fill (type none)))')
            g.append('        (polyline (pts (xy -0.95 -1.9) (xy 0.95 -1.9)) (stroke (width 0.254) (type default)) (fill (type none)))')
            g.append('        (polyline (pts (xy -0.4 -2.54) (xy 0.4 -2.54)) (stroke (width 0.254) (type default)) (fill (type none)))')
        elif k == "pwr_flag":
            g.append('        (polyline (pts (xy 0 0) (xy 0 1.0) (xy -0.7 1.7) (xy 0 2.4) (xy 0.7 1.7) (xy 0 1.0)) (stroke (width 0.2) (type default)) (fill (type none)))')
        elif k == "res_h":
            g.append('        (rectangle (start -2.54 0.85) (end 2.54 -0.85) (stroke (width 0.254) (type default)) (fill (type none)))')
        elif k == "res_v":
            g.append('        (rectangle (start -0.85 2.54) (end 0.85 -2.54) (stroke (width 0.254) (type default)) (fill (type none)))')
        elif k == "cap_h":
            g.append('        (polyline (pts (xy -0.6 1.6) (xy -0.6 -1.6)) (stroke (width 0.35) (type default)) (fill (type none)))')
            g.append('        (polyline (pts (xy 0.6 1.6) (xy 0.6 -1.6)) (stroke (width 0.35) (type default)) (fill (type none)))')
            g.append('        (polyline (pts (xy -2.54 0) (xy -0.6 0)) (stroke (width 0.2) (type default)) (fill (type none)))')
            g.append('        (polyline (pts (xy 0.6 0) (xy 2.54 0)) (stroke (width 0.2) (type default)) (fill (type none)))')
        elif k == "cap_v":
            g.append('        (polyline (pts (xy -1.6 0.6) (xy 1.6 0.6)) (stroke (width 0.35) (type default)) (fill (type none)))')
            g.append('        (polyline (pts (xy -1.6 -0.6) (xy 1.6 -0.6)) (stroke (width 0.35) (type default)) (fill (type none)))')
            g.append('        (polyline (pts (xy 0 2.54) (xy 0 0.6)) (stroke (width 0.2) (type default)) (fill (type none)))')
            g.append('        (polyline (pts (xy 0 -0.6) (xy 0 -2.54)) (stroke (width 0.2) (type default)) (fill (type none)))')
        elif k == "cpol_v":
            g.append('        (polyline (pts (xy -1.6 0.6) (xy 1.6 0.6)) (stroke (width 0.35) (type default)) (fill (type none)))')
            g.append('        (rectangle (start -1.6 -0.35) (end 1.6 -0.95) (stroke (width 0.2) (type default)) (fill (type outline)))')
            g.append('        (polyline (pts (xy 0 2.54) (xy 0 0.6)) (stroke (width 0.2) (type default)) (fill (type none)))')
            g.append('        (polyline (pts (xy 0 -0.95) (xy 0 -2.54)) (stroke (width 0.2) (type default)) (fill (type none)))')
            g.append('        (polyline (pts (xy -1.4 1.6) (xy -0.7 1.6)) (stroke (width 0.2) (type default)) (fill (type none)))')
            g.append('        (polyline (pts (xy -1.05 1.95) (xy -1.05 1.25)) (stroke (width 0.2) (type default)) (fill (type none)))')
        elif k in ("ind_h", "fb_h"):
            g.append('        (arc (start -2.54 0) (mid -1.905 0.635) (end -1.27 0) (stroke (width 0.254) (type default)) (fill (type none)))')
            g.append('        (arc (start -1.27 0) (mid -0.635 0.635) (end 0 0) (stroke (width 0.254) (type default)) (fill (type none)))')
            g.append('        (arc (start 0 0) (mid 0.635 0.635) (end 1.27 0) (stroke (width 0.254) (type default)) (fill (type none)))')
            g.append('        (arc (start 1.27 0) (mid 1.905 0.635) (end 2.54 0) (stroke (width 0.254) (type default)) (fill (type none)))')
            if k == "fb_h":
                g.append('        (polyline (pts (xy -2.54 1.1) (xy 2.54 1.1)) (stroke (width 0.254) (type default)) (fill (type none)))')
        elif k == "fuse_h":
            g.append('        (rectangle (start -2.54 0.95) (end 2.54 -0.95) (stroke (width 0.254) (type default)) (fill (type none)))')
            g.append('        (polyline (pts (xy -2.54 0) (xy 2.54 0)) (stroke (width 0.2) (type default)) (fill (type none)))')
        elif k == "diode_h":
            # Pin 1 = K (left), Pin 2 = A (right)
            g.append('        (polyline (pts (xy -1.15 1.15) (xy -1.15 -1.15)) (stroke (width 0.3) (type default)) (fill (type none)))')
            g.append('        (polyline (pts (xy 1.15 1.15) (xy -1.15 0) (xy 1.15 -1.15) (xy 1.15 1.15)) (stroke (width 0.254) (type default)) (fill (type none)))')
            g.append('        (polyline (pts (xy -2.54 0) (xy 2.54 0)) (stroke (width 0.2) (type default)) (fill (type none)))')
        elif k in ("diode_v", "zener_v"):
            # Pin 1 = K (top), Pin 2 = A (bottom)
            g.append('        (polyline (pts (xy -1.15 1.15) (xy 1.15 1.15)) (stroke (width 0.3) (type default)) (fill (type none)))')
            if k == "zener_v":
                g.append('        (polyline (pts (xy -1.15 1.15) (xy -1.65 0.65)) (stroke (width 0.25) (type default)) (fill (type none)))')
                g.append('        (polyline (pts (xy 1.15 1.15) (xy 1.65 1.65)) (stroke (width 0.25) (type default)) (fill (type none)))')
            g.append('        (polyline (pts (xy -1.15 -1.15) (xy 0 1.15) (xy 1.15 -1.15) (xy -1.15 -1.15)) (stroke (width 0.254) (type default)) (fill (type none)))')
            g.append('        (polyline (pts (xy 0 -2.54) (xy 0 2.54)) (stroke (width 0.2) (type default)) (fill (type none)))')
        elif k == "led_v":
            # Pin 2 = A (top), Pin 1 = K (bottom)
            g.append('        (polyline (pts (xy -1.15 -1.15) (xy 1.15 -1.15)) (stroke (width 0.3) (type default)) (fill (type none)))')
            g.append('        (polyline (pts (xy -1.15 1.15) (xy 0 -1.15) (xy 1.15 1.15) (xy -1.15 1.15)) (stroke (width 0.254) (type default)) (fill (type none)))')
            g.append('        (polyline (pts (xy 0 -2.54) (xy 0 2.54)) (stroke (width 0.2) (type default)) (fill (type none)))')
            g.append('        (polyline (pts (xy 1.35 0.45) (xy 2.2 -0.4)) (stroke (width 0.2) (type default)) (fill (type none)))')
            g.append('        (polyline (pts (xy 1.35 -0.25) (xy 2.2 -1.1)) (stroke (width 0.2) (type default)) (fill (type none)))')
        elif k == "sw_v":
            g.append('        (circle (center 0 1.8) (radius 0.45) (stroke (width 0.254) (type default)) (fill (type none)))')
            g.append('        (circle (center 0 -1.8) (radius 0.45) (stroke (width 0.254) (type default)) (fill (type none)))')
            g.append('        (polyline (pts (xy 0 1.3) (xy 1.4 -1.3)) (stroke (width 0.254) (type default)) (fill (type none)))')
        return g

    def _pin_lines(self):
        k = self.kind
        out = []
        if k in ("power_vcc", "power_gnd"):
            ang = 90 if k == "power_vcc" else 270
            out.append(
                f'        (pin power_in line (at 0 0 {ang}) (length 0) hide '
                f'(name "{self.value_default}" (effects (font (size 1.0 1.0)))) '
                f'(number "1" (effects (font (size 1.0 1.0)))))'
            )
            return out
        if k == "pwr_flag":
            out.append(
                '        (pin power_out line (at 0 0 90) (length 0) hide '
                '(name "pwr" (effects (font (size 1.0 1.0)))) '
                '(number "1" (effects (font (size 1.0 1.0)))))'
            )
            return out
        if k in ("res_h", "cap_h", "cpol_h", "ind_h", "diode_h", "fuse_h", "fb_h"):
            n1, n2 = ("K", "A") if k == "diode_h" else ("1", "2")
            out.append(f'        (pin passive line (at -5.08 0 0) (length 2.54) (name "{n1}" (effects (font (size 0.9 0.9)))) (number "1" (effects (font (size 0.9 0.9)))))')
            out.append(f'        (pin passive line (at 5.08 0 180) (length 2.54) (name "{n2}" (effects (font (size 0.9 0.9)))) (number "2" (effects (font (size 0.9 0.9)))))')
            return out
        if k == "led_v":
            out.append('        (pin passive line (at 0 5.08 270) (length 2.54) (name "A" (effects (font (size 0.9 0.9)))) (number "2" (effects (font (size 0.9 0.9)))))')
            out.append('        (pin passive line (at 0 -5.08 90) (length 2.54) (name "K" (effects (font (size 0.9 0.9)))) (number "1" (effects (font (size 0.9 0.9)))))')
            return out
        if k in ("res_v", "cap_v", "cpol_v", "diode_v", "zener_v", "sw_v"):
            n1, n2 = ("K", "A") if k in ("diode_v", "zener_v") else (("+", "-") if k == "cpol_v" else ("1", "2"))
            out.append(f'        (pin passive line (at 0 5.08 270) (length 2.54) (name "{n1}" (effects (font (size 0.9 0.9)))) (number "1" (effects (font (size 0.9 0.9)))))')
            out.append(f'        (pin passive line (at 0 -5.08 90) (length 2.54) (name "{n2}" (effects (font (size 0.9 0.9)))) (number "2" (effects (font (size 0.9 0.9)))))')
            return out

        angle_map = {"L": 0, "R": 180, "T": 270, "B": 90}
        for p in self.pins:
            num = str(p["num"])
            px, py = self.pin_coords[num]
            ang = angle_map[p["side"]]
            etype = p.get("etype", "bidirectional")
            pname = p["name"]
            out.append(
                f'        (pin {etype} line (at {px} {py} {ang}) (length {self.pin_len}) '
                f'(name "{pname}" (effects (font (size 0.95 0.95)))) '
                f'(number "{num}" (effects (font (size 0.95 0.95)))))'
            )
        return out


class SchematicBuilder:
    def __init__(self, project_name, title, rev="1.0", date="2026-12-31",
                 company="Drone LR-FPV Hardware Engineering", comment1="", comment2="",
                 paper="A3"):
        self.project_name = project_name
        self.root_uuid = uid()
        self.title = title
        self.rev = rev
        self.date = date
        self.company = company
        self.comment1 = comment1
        self.comment2 = comment2
        self.paper = paper

        self.symbols = {}
        self.placements = []
        self.wires = []
        self.junctions = []
        self.labels = []
        self.no_connects = []
        self.rects = []
        self.texts = []
        self.pwr_counter = 1
        self._register_standard_symbols()

    def _register_standard_symbols(self):
        self.add_sym(SymbolDef("R_H", "R", kind="res_h", value_default="10k"))
        self.add_sym(SymbolDef("R_V", "R", kind="res_v", value_default="10k"))
        self.add_sym(SymbolDef("C_H", "C", kind="cap_h", value_default="100nF"))
        self.add_sym(SymbolDef("C_V", "C", kind="cap_v", value_default="100nF"))
        self.add_sym(SymbolDef("CP_V", "C", kind="cpol_v", value_default="220uF"))
        self.add_sym(SymbolDef("L_H", "L", kind="ind_h", value_default="33uH"))
        self.add_sym(SymbolDef("FB_H", "FB", kind="fb_h", value_default="120R"))
        self.add_sym(SymbolDef("FUSE_H", "F", kind="fuse_h", value_default="3A"))
        self.add_sym(SymbolDef("D_H", "D", kind="diode_h", value_default="SS34"))
        self.add_sym(SymbolDef("D_V", "D", kind="diode_v", value_default="SS54"))
        self.add_sym(SymbolDef("DZ_V", "D", kind="zener_v", value_default="BZT52C12"))
        self.add_sym(SymbolDef("LED_V", "D", kind="led_v", value_default="LED"))
        self.add_sym(SymbolDef("SW_V", "SW", kind="sw_v", value_default="SW"))
        self.add_sym(SymbolDef("PWR_FLAG", "#FLG", kind="pwr_flag", value_default="PWR_FLAG",
                               in_bom=False, on_board=False, is_power=True))

    def add_sym(self, symdef):
        self.symbols[symdef.name] = symdef

    def ensure_power_sym(self, rail_name, is_gnd=False):
        sym_name = f"PWR_{rail_name.replace('+', 'P_').replace('-', 'N_')}"
        if sym_name not in self.symbols:
            self.add_sym(SymbolDef(
                sym_name, "#PWR",
                kind="power_gnd" if is_gnd else "power_vcc",
                value_default=rail_name,
                in_bom=False, on_board=False, is_power=True
            ))
        return sym_name

    def place(self, ref, sym_name, value, x, y, footprint="", mpn="", lcsc="", desc=""):
        assert sym_name in self.symbols, f"Unknown symbol {sym_name}"
        sym = self.symbols[sym_name]
        inst = {
            "ref": ref,
            "sym_name": sym_name,
            "value": value,
            "x": snap(x),
            "y": snap(y),
            "footprint": footprint,
            "mpn": mpn,
            "lcsc": lcsc,
            "desc": desc,
            "uuid": uid(),
            "pin_uuids": {str(k): uid() for k in sym.pin_coords.keys()},
            "in_bom": sym.in_bom,
            "on_board": sym.on_board,
        }
        self.placements.append(inst)
        return inst

    def pin_pos(self, inst, pin_num):
        sym = self.symbols[inst["sym_name"]]
        px, py = sym.pin_coords[str(pin_num)]
        return (snap(inst["x"] + px), snap(inst["y"] - py))

    def wire(self, p1, p2):
        p1 = (snap(p1[0]), snap(p1[1]))
        p2 = (snap(p2[0]), snap(p2[1]))
        if p1 != p2:
            self.wires.append((p1, p2))

    def wire_ortho(self, p1, p2, horiz_first=True):
        x1, y1 = snap(p1[0]), snap(p1[1])
        x2, y2 = snap(p2[0]), snap(p2[1])
        if x1 == x2 or y1 == y2:
            self.wire((x1, y1), (x2, y2))
        elif horiz_first:
            self.wire((x1, y1), (x2, y1))
            self.wire((x2, y1), (x2, y2))
        else:
            self.wire((x1, y1), (x1, y2))
            self.wire((x1, y2), (x2, y2))

    def junction(self, pt):
        pt = (snap(pt[0]), snap(pt[1]))
        if pt not in self.junctions:
            self.junctions.append(pt)

    def label(self, text, pt, angle=0, global_label=False):
        self.labels.append((text, snap(pt[0]), snap(pt[1]), angle, global_label))

    def net_stub(self, inst, pin_num, net_name, dx=5.08, dy=0.0, global_label=False):
        p = self.pin_pos(inst, pin_num)
        p2 = (snap(p[0] + dx), snap(p[1] + dy))
        self.wire(p, p2)
        ang = 180 if dx < 0 else 0
        self.label(net_name, p2, angle=ang, global_label=global_label)
        return p2

    def power(self, rail_name, pt, is_gnd=False):
        sym_name = self.ensure_power_sym(rail_name, is_gnd=is_gnd)
        ref = f"#PWR{self.pwr_counter:03d}"
        self.pwr_counter += 1
        return self.place(ref, sym_name, rail_name, pt[0], pt[1])

    def power_stub(self, inst, pin_num, rail_name, dx=0.0, dy=0.0, is_gnd=False):
        p = self.pin_pos(inst, pin_num)
        p2 = (snap(p[0] + dx), snap(p[1] + dy))
        if p != p2:
            self.wire_ortho(p, p2)
        self.power(rail_name, p2, is_gnd=is_gnd)
        return p2

    def bus_pins_to_rail(self, inst, pin_nums, bus_x, rail_name=None, is_gnd=False, tail_dy=2.54, global_label=False):
        """Cleanly connect multiple pins on one side of an IC to a vertical bus wire (segment-by-segment + junctions)
        and terminate with ONE single clean power symbol or label!"""
        pts = sorted([self.pin_pos(inst, p) for p in pin_nums], key=lambda t: t[1])
        bx = snap(bus_x)
        bus_pts = [(bx, py) for _, py in pts]
        for (px, py), bp in zip(pts, bus_pts):
            self.wire((px, py), bp)
        for i in range(len(bus_pts) - 1):
            self.wire(bus_pts[i], bus_pts[i + 1])
        for i in range(1, len(bus_pts) - 1):
            self.junction(bus_pts[i])
        if rail_name:
            if is_gnd:
                end_pt = (bx, snap(bus_pts[-1][1] + abs(tail_dy)))
                self.wire(bus_pts[-1], end_pt)
                if len(bus_pts) > 1:
                    self.junction(bus_pts[-1])
                self.power(rail_name, end_pt, is_gnd=True)
                return end_pt
            else:
                end_pt = (bx, snap(bus_pts[0][1] - abs(tail_dy)))
                self.wire(bus_pts[0], end_pt)
                if len(bus_pts) > 1:
                    self.junction(bus_pts[0])
                if rail_name.startswith("+") or rail_name == "VBUS_5V":
                    self.power(rail_name, end_pt, is_gnd=False)
                else:
                    self.label(rail_name, end_pt, angle=0, global_label=global_label)
                return end_pt
        return bus_pts

    def pwr_flag(self, pt, dx=10.16, dy=0.0):
        p0 = (snap(pt[0]), snap(pt[1]))
        p2 = (snap(pt[0] + dx), snap(pt[1] + dy))
        if p2 != p0:
            self.wire_ortho(p0, p2)
            self.junction(p0)
        ref = f"#FLG{self.pwr_counter:03d}"
        self.pwr_counter += 1
        return self.place(ref, "PWR_FLAG", "PWR_FLAG", p2[0], p2[1])

    def no_connect(self, inst, pin_num):
        self.no_connects.append(self.pin_pos(inst, pin_num))

    def box(self, x1, y1, x2, y2, title_text):
        self.rects.append((snap(x1), snap(y1), snap(x2), snap(y2)))
        self.texts.append((title_text, snap(x1 + 2.0), snap(y1 + 2.5), 1.65, True))

    def note(self, text, x, y, size=1.15, bold=False):
        self.texts.append((text, snap(x), snap(y), size, bold))

    def _split_wires_at_junctions(self):
        """Guarantee KiCad connectivity at every T-junction by splitting any wire passing through a junction point."""
        pts = set(self.junctions)
        for p1, p2 in self.wires:
            pts.add(p1)
            pts.add(p2)
        new_wires = []
        for (x1, y1), (x2, y2) in self.wires:
            if x1 == x2:
                lo, hi = min(y1, y2), max(y1, y2)
                mids = sorted(set(y for x, y in pts if x == x1 and lo < y < hi))
                ys = [lo] + mids + [hi]
                for i in range(len(ys) - 1):
                    new_wires.append(((x1, ys[i]), (x1, ys[i + 1])))
            elif y1 == y2:
                lo, hi = min(x1, x2), max(x1, x2)
                mids = sorted(set(x for x, y in pts if y == y1 and lo < x < hi))
                xs = [lo] + mids + [hi]
                for i in range(len(xs) - 1):
                    new_wires.append(((xs[i], y1), (xs[i + 1], y1)))
            else:
                new_wires.append(((x1, y1), (x2, y2)))
        # Deduplicate
        seen = set()
        dedup = []
        for a, b in new_wires:
            key = (min(a, b), max(a, b))
            if key not in seen and a != b:
                seen.add(key)
                dedup.append((a, b))
        self.wires = dedup

    def write(self, out_dir):
        os.makedirs(out_dir, exist_ok=True)
        self._split_wires_at_junctions()
        sch_path = os.path.join(out_dir, f"{self.project_name}.kicad_sch")
        pro_path = os.path.join(out_dir, f"{self.project_name}.kicad_pro")

        lines = [
            '(kicad_sch (version 20230121) (generator eeschema)',
            f'  (uuid {self.root_uuid})',
            f'  (paper "{self.paper}")',
            '  (title_block',
            f'    (title "{self.title}")',
            f'    (date "{self.date}")',
            f'    (rev "{self.rev}")',
            f'    (company "{self.company}")',
            f'    (comment 1 "{self.comment1}")',
            f'    (comment 2 "{self.comment2}")',
            '  )',
            '  (lib_symbols',
        ]
        for sym in self.symbols.values():
            lines.append(sym.to_sexpr("drone_rf"))
        lines.append('  )')

        for x1, y1, x2, y2 in self.rects:
            lines.append(
                f'  (rectangle (start {x1} {y1}) (end {x2} {y2}) '
                f'(stroke (width 0.3) (type dash) (color 35 85 155 1)) '
                f'(fill (type color) (color 246 250 255 0.6)) (uuid {uid()}))'
            )

        for txt, x, y, sz, bold in self.texts:
            safe = txt.replace('"', "'")
            bstr = " bold" if bold else ""
            lines.append(
                f'  (text "{safe}" (at {x} {y} 0) '
                f'(effects (font (size {sz} {sz}){bstr}) (justify left top)) (uuid {uid()}))'
            )

        for x, y in self.junctions:
            lines.append(f'  (junction (at {x} {y}) (diameter 0) (color 0 0 0 0) (uuid {uid()}))')

        for x, y in self.no_connects:
            lines.append(f'  (no_connect (at {x} {y}) (uuid {uid()}))')

        for (x1, y1), (x2, y2) in self.wires:
            lines.append(
                f'  (wire (pts (xy {x1} {y1}) (xy {x2} {y2})) '
                f'(stroke (width 0) (type default)) (uuid {uid()}))'
            )

        for text, x, y, ang, is_glob in self.labels:
            just = "right" if ang == 180 else "left"
            if is_glob:
                lines.append(
                    f'  (global_label "{text}" (shape bidirectional) (at {x} {y} {ang}) (fields_autoplaced) '
                    f'(effects (font (size 1.1 1.1)) (justify {just})) (uuid {uid()}) '
                    f'(property "Intersheetrefs" "${{INTERSHEET_REFS}}" (at 0 0 0) (effects (font (size 1.1 1.1)) hide)))'
                )
            else:
                lines.append(
                    f'  (label "{text}" (at {x} {y} {ang}) (fields_autoplaced) '
                    f'(effects (font (size 1.05 1.05)) (justify {just} bottom)) (uuid {uid()}))'
                )

        for inst in self.placements:
            sym = self.symbols[inst["sym_name"]]
            x, y = inst["x"], inst["y"]
            in_bom = "yes" if inst["in_bom"] else "no"
            on_board = "yes" if inst["on_board"] else "no"
            ref_hide = " hide" if sym.is_power else ""
            if sym.kind == "ic":
                ry = snap(y - sym.height / 2.0 - 1.5)
                vy = snap(y + sym.height / 2.0 + 1.5)
                rx, vx = x, x
                just_r = just_v = ""
            elif sym.kind.endswith("_h"):
                rx, ry, vx, vy = x, snap(y - 2.1), x, snap(y + 2.1)
                just_r = just_v = ""
            elif sym.kind.endswith("_v"):
                rx, ry, vx, vy = snap(x + 2.4), snap(y - 0.9), snap(x + 2.4), snap(y + 1.1)
                just_r = just_v = " (justify left)"
            elif sym.kind == "power_vcc":
                rx, ry, vx, vy = x, snap(y - 4.5), x, snap(y - 3.0)
                just_r = just_v = ""
            elif sym.kind == "power_gnd":
                rx, ry, vx, vy = x, snap(y + 4.5), x, snap(y + 3.4)
                just_r = just_v = ""
            else:
                rx, ry, vx, vy = x, snap(y - 3.5), x, snap(y - 2.4)
                just_r = just_v = ""

            lines.append(f'  (symbol (lib_id "drone_rf:{inst["sym_name"]}") (at {x} {y} 0) (unit 1)')
            lines.append(f'    (in_bom {in_bom}) (on_board {on_board}) (dnp no)')
            lines.append(f'    (uuid {inst["uuid"]})')
            lines.append(f'    (property "Reference" "{inst["ref"]}" (at {rx} {ry} 0) (effects (font (size 1.1 1.1)){just_r}{ref_hide}))')
            lines.append(f'    (property "Value" "{inst["value"]}" (at {vx} {vy} 0) (effects (font (size 1.0 1.0)){just_v}))')
            lines.append(f'    (property "Footprint" "{inst["footprint"]}" (at {x} {y} 0) (effects (font (size 1.0 1.0)) hide))')
            lines.append(f'    (property "Datasheet" "~" (at {x} {y} 0) (effects (font (size 1.0 1.0)) hide))')
            if inst["mpn"]:
                lines.append(f'    (property "MPN" "{inst["mpn"]}" (at {x} {y} 0) (effects (font (size 1.0 1.0)) hide))')
            if inst["lcsc"]:
                lines.append(f'    (property "LCSC" "{inst["lcsc"]}" (at {x} {y} 0) (effects (font (size 1.0 1.0)) hide))')
            if inst["desc"]:
                lines.append(f'    (property "Description" "{inst["desc"]}" (at {x} {y} 0) (effects (font (size 1.0 1.0)) hide))')
            for pnum, puuid in inst["pin_uuids"].items():
                lines.append(f'    (pin "{pnum}" (uuid {puuid}))')
            lines.append('    (instances')
            lines.append(f'      (project "{self.project_name}"')
            lines.append(f'        (path "/{self.root_uuid}" (reference "{inst["ref"]}") (unit 1))')
            lines.append('      )')
            lines.append('    )')
            lines.append('  )')

        lines.append('  (sheet_instances')
        lines.append('    (path "/" (page "1"))')
        lines.append('  )')
        lines.append(')')

        with open(sch_path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")

        pro_data = {
            "board": {
                "design_settings": {
                    "defaults": {
                        "board_outline_line_width": 0.15,
                        "copper_line_width": 0.25,
                        "silk_line_width": 0.12,
                    },
                    "rules": {
                        "min_clearance": 0.15,
                        "min_copper_edge_clearance": 0.30,
                        "min_hole_clearance": 0.25,
                        "min_hole_to_hole": 0.25,
                        "min_microvia_diameter": 0.2,
                        "min_microvia_drill": 0.1,
                        "min_silk_clearance": 0.0,
                        "min_through_hole_diameter": 0.3,
                        "min_track_width": 0.15,
                        "min_via_annular_width": 0.13,
                        "min_via_diameter": 0.50,
                    },
                }
            },
            "meta": {"filename": f"{self.project_name}.kicad_pro", "version": 1},
            "net_settings": {
                "classes": [
                    {
                        "bus_width": 12, "clearance": 0.18, "diff_pair_gap": 0.20,
                        "diff_pair_via_gap": 0.25, "diff_pair_width": 0.25, "name": "Default",
                        "pcb_color": "rgba(0, 0, 0, 0.000)", "schematic_color": "rgba(0, 0, 0, 0.000)",
                        "track_width": 0.25, "via_diameter": 0.60, "via_drill": 0.30,
                    },
                    {
                        "bus_width": 12, "clearance": 0.25, "diff_pair_gap": 0.25,
                        "diff_pair_via_gap": 0.25, "diff_pair_width": 0.25, "name": "Power",
                        "pcb_color": "rgba(0, 0, 0, 0.000)", "schematic_color": "rgba(0, 0, 0, 0.000)",
                        "track_width": 0.80, "via_diameter": 0.80, "via_drill": 0.40,
                    },
                    {
                        "bus_width": 12, "clearance": 0.25, "diff_pair_gap": 0.25,
                        "diff_pair_via_gap": 0.25, "diff_pair_width": 0.25, "name": "RF_50OHM",
                        "pcb_color": "rgba(0, 0, 0, 0.000)", "schematic_color": "rgba(0, 0, 0, 0.000)",
                        "track_width": 0.35, "via_diameter": 0.60, "via_drill": 0.30,
                    },
                ]
            },
            "schematic": {"legacy_lib_dir": "", "legacy_lib_list": []},
        }
        with open(pro_path, "w", encoding="utf-8") as f:
            json.dump(pro_data, f, indent=2)

        with open(os.path.join(out_dir, "fp-lib-table"), "w", encoding="utf-8") as f:
            f.write('(fp_lib_table\n  (version 7)\n  (lib (name "drone_rf")(type "KiCad")(uri "${KIPRJMOD}/../libs/drone_rf.pretty")(options "")(descr "Custom Drone RF Modules"))\n)\n')
        with open(os.path.join(out_dir, "sym-lib-table"), "w", encoding="utf-8") as f:
            f.write('(sym_lib_table\n  (version 7)\n)\n')

        print(f"Wrote schematic {sch_path} ({len([p for p in self.placements if p['on_board']])} board components)")
        return sch_path
