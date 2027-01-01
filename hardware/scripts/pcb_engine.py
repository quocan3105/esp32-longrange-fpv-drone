#!/usr/bin/env python3
"""
Production 4-Layer PCB Engine for KiCad 7 (pcbnew Python API).
Features:
  - Exact schematic-to-PCB netlist loading from KiCad XML netlist
  - Closed rounded-corner Edge.Cuts outline (strict <= 99.0 x 99.0 mm check)
  - 4-layer JLCPCB JLC04161H-7628 stackup:
      F.Cu   : Primary signal & top SMD/RF microstrip
      In1.Cu : Unbroken solid GND plane (with antenna keepout)
      In2.Cu : Secondary signal & power distribution
      B.Cu   : Bottom signal + GND pour (with antenna keepout)
  - Exact pad-geometry obstacle grid + fine-pitch staggered escape fanout
  - Multi-layer collision-free A* router with net-class widths & rip-up retry
  - Automated GND via fanout + perimeter/RF shielding via stitching
  - Native KiCad C++ DRC execution (pcbnew.WriteDRCReport) & structured audit
"""
import heapq
import json
import math
import os
import re
import xml.etree.ElementTree as ET
import numpy as np

os.environ.setdefault("KICAD7_FOOTPRINT_DIR", "/usr/share/kicad/footprints")
os.environ.setdefault("KICAD7_SYMBOL_DIR", "/usr/share/kicad/symbols")
import pcbnew

SYS_FP_DIR = "/usr/share/kicad/footprints"
MM = 1_000_000  # 1 mm in KiCad internal nm


def mm(val):
    return int(round(val * MM))


def pt(x_mm, y_mm):
    return pcbnew.VECTOR2I(mm(x_mm), mm(y_mm))


def load_lib_map(custom_pretty_dir):
    libs = {}
    if os.path.isdir(custom_pretty_dir):
        libs["drone_rf"] = custom_pretty_dir
    if os.path.isdir(SYS_FP_DIR):
        for d in os.listdir(SYS_FP_DIR):
            if d.endswith(".pretty"):
                libs[d[:-7]] = os.path.join(SYS_FP_DIR, d)
    return libs


def parse_netlist_xml(xml_path):
    tree = ET.parse(xml_path)
    root = tree.getroot()
    comps = {}
    for c in root.findall("./components/comp"):
        ref = c.attrib["ref"]
        val = c.findtext("value") or ""
        fp = c.findtext("footprint") or ""
        comps[ref] = {"ref": ref, "value": val, "footprint": fp}

    nets = {}  # net_name -> list of (ref, pin)
    pin_to_net = {}
    for n in root.findall("./nets/net"):
        name = n.attrib["name"]
        if name.startswith("unconnected-"):
            continue
        nodes = []
        for nd in n.findall("node"):
            r, p = nd.attrib["ref"], nd.attrib["pin"]
            nodes.append((r, p))
            pin_to_net[(r, p)] = name
        if nodes:
            nets[name] = nodes
    return comps, nets, pin_to_net


def write_kicad_pro(pro_path, board_name, w_mm, h_mm):
    pro = {
        "board": {
            "3dviewports": [],
            "design_settings": {
                "defaults": {
                    "board_outline_line_width": 0.1,
                    "copper_line_width": 0.2,
                    "copper_text_italic": False,
                    "copper_text_size_h": 1.5,
                    "copper_text_size_v": 1.5,
                    "copper_text_thickness": 0.3,
                    "silk_line_width": 0.12,
                    "silk_text_size_h": 1.0,
                    "silk_text_size_v": 1.0,
                    "silk_text_thickness": 0.15,
                },
                "rules": {
                    "min_clearance": 0.15,
                    "min_copper_edge_clearance": 0.3,
                    "min_hole_clearance": 0.25,
                    "min_hole_to_hole": 0.25,
                    "min_silk_clearance": 0.1,
                    "min_through_hole_diameter": 0.3,
                    "min_track_width": 0.15,
                    "min_via_annular_width": 0.125,
                    "min_via_diameter": 0.45,
                    "solder_mask_clearance": 0.05,
                    "solder_mask_min_width": 0.0,
                },
            },
            "layer_presets": [],
        },
        "boards": [],
        "cvpcb": {"equivalence_files": []},
        "libraries": {"pinned_footprint_libs": ["drone_rf"], "pinned_symbol_libs": []},
        "meta": {"filename": os.path.basename(pro_path), "version": 1},
        "net_settings": {
            "classes": [
                {
                    "bus_width": 12,
                    "clearance": 0.15,
                    "diff_pair_gap": 0.2,
                    "diff_pair_via_gap": 0.25,
                    "diff_pair_width": 0.25,
                    "name": "Default",
                    "pcb_color": "rgba(0, 0, 0, 0.000)",
                    "schematic_color": "rgba(0, 0, 0, 0.000)",
                    "track_width": 0.2,
                    "via_diameter": 0.55,
                    "via_drill": 0.3,
                }
            ],
            "meta": {"version": 3},
        },
        "pcbnew": {"last_paths": {"gencad": "", "idf": "", "netlist": "", "specctra_dsn": "", "step": "", "vrml": ""}},
        "schematic": {"drawing": {"default_line_thickness": 6.0}, "meta": {"version": 1}},
        "sheets": [],
        "text_variables": {"BOARD_SIZE": f"{w_mm:.1f}x{h_mm:.1f}mm", "PROJECT": board_name},
    }
    with open(pro_path, "w", encoding="utf-8") as f:
        json.dump(pro, f, indent=2)


class PCBEngine:
    def __init__(self, board_name, width_mm, height_mm, corner_r_mm, custom_pretty_dir, grid_mm=0.25):
        assert width_mm <= 99.0 and height_mm <= 99.0, (
            f"BOARD OUTLINE VIOLATION: {width_mm}x{height_mm}mm exceeds 99.0x99.0mm limit!"
        )
        self.board_name = board_name
        self.w = float(width_mm)
        self.h = float(height_mm)
        self.r = float(corner_r_mm)
        self.grid_mm = float(grid_mm)
        self.nx = int(round(self.w / self.grid_mm)) + 1
        self.ny = int(round(self.h / self.grid_mm)) + 1
        self.libs = load_lib_map(custom_pretty_dir)

        self.board = pcbnew.NewBoard(board_name + ".kicad_pcb")
        self.board.SetCopperLayerCount(4)
        self._configure_design_rules()
        self._draw_rounded_outline()

        self.footprints = {}  # ref -> pcbnew.FOOTPRINT
        self.nets = {}        # net_name -> pcbnew.NETINFO_ITEM
        self.net_id_map = {}  # net_name -> int (1-based)
        self.keepout_rects = []  # list of (x0, y0, x1, y1) on ALL copper layers

        # Routing layers: 0=F.Cu, 1=In2.Cu, 2=B.Cu (In1.Cu reserved as solid GND plane!)
        self.route_layers = [pcbnew.F_Cu, pcbnew.In2_Cu, pcbnew.B_Cu]
        self.layer_to_idx = {l: i for i, l in enumerate(self.route_layers)}

        # Grid maps: 0 = free, >0 = net_id owning this cell, -1 = hard obstacle (keepout/edge/NPTH)
        self.occ = np.zeros((3, self.nx, self.ny), dtype=np.int16)
        self.via_occ = np.zeros((self.nx, self.ny), dtype=np.int16)
        # Exact pad registry for conflict-free routing
        self.pad_boxes = []  # (x0, y0, x1, y1, net_id, layer_indices_tuple, is_tht)
        self.placed_vias = []  # (x, y, net_id, od_mm)
        self.placed_segs = []  # (x1, y1, x2, y2, layer_idx, net_id, w_mm)

        # Initialize board edge keepout on routing grid (stay 0.45mm inside Edge.Cuts + rounded corners)
        self._init_board_edge_mask()

    def _configure_design_rules(self):
        ds = self.board.GetDesignSettings()
        ds.SetCopperLayerCount(4)
        ds.m_TrackMinWidth = mm(0.15)
        ds.m_MinClearance = mm(0.15)
        ds.m_ViasMinSize = mm(0.45)
        ds.m_MinThroughDrill = mm(0.18)  # JLCPCB 4L supports 0.15/0.20mm (matches ESP32-S3-WROOM-1 EPAD 0.20mm vias)
        ds.m_ViasMinAnnularWidth = mm(0.10)
        ds.m_HoleClearance = mm(0.25)
        ds.m_HoleToHoleMin = mm(0.25)
        ds.m_CopperEdgeClearance = mm(0.30)
        ds.m_SolderMaskMinWidth = mm(0.0)
        ds.m_SilkClearance = mm(0.0)
        # Set title block
        tb = self.board.GetTitleBlock()
        tb.SetTitle(self.board_name)
        tb.SetRevision("1.0")
        tb.SetDate("2026-12-31")
        tb.SetCompany("AERO-LINK v1 Hardware Engineering")

    def _draw_rounded_outline(self):
        w, h, r = self.w, self.h, self.r
        # 4 straight sides
        segs = [
            ((r, 0), (w - r, 0)),
            ((w, r), (w, h - r)),
            ((w - r, h), (r, h)),
            ((0, h - r), (0, r)),
        ]
        for (x1, y1), (x2, y2) in segs:
            s = pcbnew.PCB_SHAPE(self.board)
            s.SetShape(pcbnew.SHAPE_T_SEGMENT)
            s.SetLayer(pcbnew.Edge_Cuts)
            s.SetWidth(mm(0.15))
            s.SetStart(pt(x1, y1))
            s.SetEnd(pt(x2, y2))
            self.board.Add(s)

        # 4 corner arcs (start, mid, end)
        d = r * (1.0 - math.sqrt(0.5))
        arcs = [
            ((0, r), (d, d), (r, 0)),                   # Top-left
            ((w - r, 0), (w - d, d), (w, r)),           # Top-right
            ((w, h - r), (w - d, h - d), (w - r, h)),   # Bottom-right
            ((r, h), (d, h - d), (0, h - r)),           # Bottom-left
        ]
        for (sx, sy), (mx, my), (ex, ey) in arcs:
            a = pcbnew.PCB_SHAPE(self.board)
            a.SetShape(pcbnew.SHAPE_T_ARC)
            a.SetLayer(pcbnew.Edge_Cuts)
            a.SetWidth(mm(0.15))
            a.SetArcGeometry(pt(sx, sy), pt(mx, my), pt(ex, ey))
            self.board.Add(a)

    def _inside_board(self, x, y, margin=0.55):
        if x < margin or x > self.w - margin or y < margin or y > self.h - margin:
            return False
        r = self.r
        corners = [(r, r), (self.w - r, r), (self.w - r, self.h - r), (r, self.h - r)]
        for cx, cy in corners:
            dx = abs(x - cx)
            dy = abs(y - cy)
            in_quad = (
                (cx == r and x < r or cx > r and x > self.w - r)
                and (cy == r and y < r or cy > r and y > self.h - r)
            )
            if in_quad and math.hypot(dx, dy) > max(0.1, r - margin):
                return False
        return True

    def _init_board_edge_mask(self):
        for ix in range(self.nx):
            x = ix * self.grid_mm
            for iy in range(self.ny):
                y = iy * self.grid_mm
                if not self._inside_board(x, y, margin=0.55):
                    self.occ[:, ix, iy] = -1
                    self.via_occ[ix, iy] = -1

    def add_keepout_rect(self, x0, y0, x1, y1, add_kicad_zone=True, pour_only=False):
        if not pour_only:
            self.keepout_rects.append((x0, y0, x1, y1))
            ix0 = max(0, int(math.floor((x0 - 0.35) / self.grid_mm)))
            ix1 = min(self.nx - 1, int(math.ceil((x1 + 0.35) / self.grid_mm)))
            iy0 = max(0, int(math.floor((y0 - 0.35) / self.grid_mm)))
            iy1 = min(self.ny - 1, int(math.ceil((y1 + 0.35) / self.grid_mm)))
            self.occ[:, ix0:ix1 + 1, iy0:iy1 + 1] = -1
            self.via_occ[ix0:ix1 + 1, iy0:iy1 + 1] = -1

        if add_kicad_zone:
            z = pcbnew.ZONE(self.board)
            z.SetIsRuleArea(True)
            z.SetDoNotAllowCopperPour(True)
            z.SetDoNotAllowTracks(not pour_only)
            z.SetDoNotAllowVias(not pour_only)
            z.SetDoNotAllowPads(False)
            lset = pcbnew.LSET()
            for lyr in (pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu):
                lset.AddLayer(lyr)
            z.SetLayerSet(lset)
            ol = z.Outline()
            ol.NewOutline()
            for px, py in [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]:
                ol.Append(mm(px), mm(py))
            self.board.Add(z)

    def add_keepout_circle(self, cx, cy, rad_mm, pour_only=True):
        z = pcbnew.ZONE(self.board)
        z.SetIsRuleArea(True)
        z.SetDoNotAllowCopperPour(True)
        z.SetDoNotAllowTracks(not pour_only)
        z.SetDoNotAllowVias(not pour_only)
        z.SetDoNotAllowPads(False)
        lset = pcbnew.LSET()
        for lyr in (pcbnew.In1_Cu, pcbnew.B_Cu):
            lset.AddLayer(lyr)
        z.SetLayerSet(lset)
        ol = z.Outline()
        ol.NewOutline()
        for k in range(16):
            a = 2.0 * math.pi * k / 16.0
            ol.Append(mm(cx + rad_mm * math.cos(a)), mm(cy + rad_mm * math.sin(a)))
        self.board.Add(z)

    def add_silk_text(self, text, x_mm, y_mm, size_mm=1.1, thickness_mm=0.16, layer=pcbnew.F_SilkS, angle_deg=0.0):
        t = pcbnew.PCB_TEXT(self.board)
        t.SetText(text)
        t.SetPosition(pt(x_mm, y_mm))
        t.SetTextSize(pcbnew.VECTOR2I(mm(size_mm), mm(size_mm)))
        t.SetTextThickness(mm(thickness_mm))
        t.SetLayer(layer)
        t.SetTextAngleDegrees(angle_deg)
        self.board.Add(t)

    def ensure_net(self, net_name):
        if net_name not in self.nets:
            ni = pcbnew.NETINFO_ITEM(self.board, net_name)
            self.board.Add(ni)
            self.nets[net_name] = ni
            self.net_id_map[net_name] = len(self.net_id_map) + 1
        return self.nets[net_name]

    def load_and_place(self, xml_path, placements):
        comps, nets, pin_to_net = parse_netlist_xml(xml_path)
        self.xml_comps = comps
        self.xml_nets = nets
        self.pin_to_net = pin_to_net

        missing_pl = sorted(set(comps.keys()) - set(placements.keys()))
        if missing_pl:
            raise ValueError(f"Missing placements for components: {missing_pl}")

        self.ensure_net("GND")
        for net_name in sorted(nets.keys()):
            self.ensure_net(net_name)

        for ref, info in sorted(comps.items()):
            fp_full = info["footprint"]
            lib, mod = fp_full.split(":", 1)
            fp = pcbnew.FootprintLoad(self.libs[lib], mod)
            if fp is None:
                raise RuntimeError(f"Failed to load footprint {fp_full} for {ref}")
            fp.SetFPID(pcbnew.LIB_ID(lib, mod))
            fp.SetReference(ref)
            fp.SetValue(info["value"])
            self.board.Add(fp)

            x_mm, y_mm, rot_deg, side = placements[ref]
            fp.SetPosition(pt(x_mm, y_mm))
            if side == "B":
                fp.Flip(pt(x_mm, y_mm), False)
            fp.SetOrientationDegrees(rot_deg)

            # Tidy reference/value text (>= 0.85mm height avoids text_height warnings; small/dense parts on Fab layer)
            ref_txt = fp.Reference()
            ref_txt.SetTextSize(pcbnew.VECTOR2I(mm(0.85), mm(0.85)))
            ref_txt.SetTextThickness(mm(0.15))
            val_txt = fp.Value()
            val_txt.SetVisible(False)
            if (ref[0] in ("R", "C", "D", "F", "L", "Q", "U", "J", "H") and len(fp.Pads()) <= 6) or ref in ("Q1", "U1"):
                ref_txt.SetLayer(pcbnew.F_Fab if side == "F" else pcbnew.B_Fab)

            numbered_pads = {}
            unnamed_pads = []
            for pad in fp.Pads():
                pnum = pad.GetNumber()
                if pnum == "":
                    unnamed_pads.append(pad)
                    continue
                numbered_pads.setdefault(pnum, []).append(pad)
                net_name = pin_to_net.get((ref, pnum))
                if net_name:
                    pad.SetNet(self.ensure_net(net_name))

            for upad in unnamed_pads:
                if upad.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH:
                    continue
                # Never assign electrical nets to non-copper stencil-only F.Paste / B.Paste apertures!
                ulset = upad.GetLayerSet()
                if not (ulset.Contains(pcbnew.F_Cu) or ulset.Contains(pcbnew.B_Cu)
                        or ulset.Contains(pcbnew.In1_Cu) or ulset.Contains(pcbnew.In2_Cu)):
                    continue
                upos = upad.GetPosition()
                assigned = False
                for pnum, plist in numbered_pads.items():
                    net_name = pin_to_net.get((ref, pnum))
                    if not net_name:
                        continue
                    for npad in plist:
                        if npad.GetBoundingBox().Contains(upos):
                            upad.SetNet(self.ensure_net(net_name))
                            assigned = True
                            break
                    if assigned:
                        break
                if not assigned:
                    if "ESP32" in fp_full or "SOIC-8-1EP" in fp_full:
                        upad.SetNet(self.ensure_net("GND"))

            for z in fp.Zones():
                if z.GetIsRuleArea():
                    bb = z.GetBoundingBox()
                    self.add_keepout_rect(
                        pcbnew.ToMM(bb.GetLeft()),
                        pcbnew.ToMM(bb.GetTop()),
                        pcbnew.ToMM(bb.GetRight()),
                        pcbnew.ToMM(bb.GetBottom()),
                        add_kicad_zone=False,
                    )

            self.footprints[ref] = fp

        self._stamp_all_pads()
        return comps, nets

    def _stamp_all_pads(self):
        self.pad_boxes.clear()
        for ref, fp in self.footprints.items():
            for pad in fp.Pads():
                bb = pad.GetBoundingBox()
                x0 = pcbnew.ToMM(bb.GetLeft())
                y0 = pcbnew.ToMM(bb.GetTop())
                x1 = pcbnew.ToMM(bb.GetRight())
                y1 = pcbnew.ToMM(bb.GetBottom())
                net_name = pad.GetNetname()
                nid = self.net_id_map.get(net_name, -1) if net_name else -1
                attr = pad.GetAttribute()
                is_npth = attr == pcbnew.PAD_ATTRIB_NPTH
                is_tht = attr in (pcbnew.PAD_ATTRIB_PTH, pcbnew.PAD_ATTRIB_NPTH)
                if is_npth:
                    nid = -1
                    lidxs = (0, 1, 2)
                    # Add explicit copper-pour keepout ring around every NPTH peg (>0.25mm hole clearance!)
                    ppos = pad.GetPosition()
                    dr = max(pcbnew.ToMM(pad.GetDrillSize().x), pcbnew.ToMM(pad.GetDrillSize().y))
                    self.add_keepout_circle(pcbnew.ToMM(ppos.x), pcbnew.ToMM(ppos.y), dr / 2.0 + 0.36, pour_only=True)
                elif is_tht:
                    lidxs = (0, 1, 2)
                else:
                    lset = pad.GetLayerSet()
                    li = []
                    if lset.Contains(pcbnew.F_Cu):
                        li.append(0)
                    if lset.Contains(pcbnew.B_Cu):
                        li.append(2)
                    if not li:
                        continue
                    lidxs = tuple(li)
                self.pad_boxes.append((x0, y0, x1, y1, nid, lidxs, is_tht, ref, pad.GetNumber()))

                # Mark via_occ: HARD-BLOCK (-1) around ALL drilled PTH/NPTH holes (even same net!) so zero hole_near_hole!
                vm = 0.72 if is_tht else 0.52
                ix0 = max(0, int(math.floor((x0 - vm) / self.grid_mm)))
                ix1 = min(self.nx - 1, int(math.ceil((x1 + vm) / self.grid_mm)))
                iy0 = max(0, int(math.floor((y0 - vm) / self.grid_mm)))
                iy1 = min(self.ny - 1, int(math.ceil((y1 + vm) / self.grid_mm)))
                if is_tht:
                    self.via_occ[ix0:ix1 + 1, iy0:iy1 + 1] = -1
                else:
                    region = self.via_occ[ix0:ix1 + 1, iy0:iy1 + 1]
                    conflict = (region != 0) & (region != nid)
                    region[region == 0] = nid
                    region[conflict] = -1

                # Mark occ on pad's layers with 0.28mm pad-to-track margin (>0.20mm netclass clearance & keeps 1.27mm pins open!)
                tm = 0.28
                tx0 = max(0, int(math.floor((x0 - tm) / self.grid_mm)))
                tx1 = min(self.nx - 1, int(math.ceil((x1 + tm) / self.grid_mm)))
                ty0 = max(0, int(math.floor((y0 - tm) / self.grid_mm)))
                ty1 = min(self.ny - 1, int(math.ceil((y1 + tm) / self.grid_mm)))
                for li in lidxs:
                    reg = self.occ[li, tx0:tx1 + 1, ty0:ty1 + 1]
                    cfl = (reg != 0) & (reg != nid)
                    reg[reg == 0] = nid
                    reg[cfl] = -1

    def check_courtyard_overlaps(self):
        boxes = []
        for ref, fp in sorted(self.footprints.items()):
            side = "B" if fp.IsFlipped() else "F"
            clayer = pcbnew.B_CrtYd if side == "B" else pcbnew.F_CrtYd
            xs, ys = [], []
            for g in fp.GraphicalItems():
                if g.GetLayer() == clayer:
                    bb = g.GetBoundingBox()
                    xs.extend([pcbnew.ToMM(bb.GetLeft()), pcbnew.ToMM(bb.GetRight())])
                    ys.extend([pcbnew.ToMM(bb.GetTop()), pcbnew.ToMM(bb.GetBottom())])
            if xs:
                boxes.append((ref, side, min(xs), min(ys), max(xs), max(ys)))
        overlaps = []
        for i in range(len(boxes)):
            r1, s1, x1a, y1a, x1b, y1b = boxes[i]
            for j in range(i + 1, len(boxes)):
                r2, s2, x2a, y2a, x2b, y2b = boxes[j]
                if s1 != s2:
                    continue
                if x1a < x2b - 0.05 and x1b > x2a + 0.05 and y1a < y2b - 0.05 and y1b > y2a + 0.05:
                    overlaps.append((r1, r2, s1))
        return overlaps

    def add_track(self, x1, y1, x2, y2, layer, net_name, width_mm=0.20, stamp=True):
        if math.hypot(x2 - x1, y2 - y1) < 1e-4:
            return None
        tr = pcbnew.PCB_TRACK(self.board)
        tr.SetStart(pt(x1, y1))
        tr.SetEnd(pt(x2, y2))
        tr.SetWidth(mm(width_mm))
        tr.SetLayer(layer)
        tr.SetNet(self.ensure_net(net_name))
        self.board.Add(tr)

        if stamp and layer in self.layer_to_idx:
            li = self.layer_to_idx[layer]
            nid = self.net_id_map[net_name]
            self.placed_segs.append((x1, y1, x2, y2, li, nid, width_mm))
            self._stamp_segment(x1, y1, x2, y2, li, nid, width_mm)
        return tr

    def add_via(self, x, y, net_name, od_mm=0.55, drill_mm=0.30, stamp=True):
        net_item = self.ensure_net(net_name)
        nid = self.net_id_map[net_name]
        for ovx, ovy, ovnid, _ in self.placed_vias:
            if ovnid == nid and math.hypot(x - ovx, y - ovy) < 0.08:
                return None
        v = pcbnew.PCB_VIA(self.board)
        v.SetPosition(pt(x, y))
        v.SetWidth(mm(od_mm))
        v.SetDrill(mm(drill_mm))
        v.SetViaType(pcbnew.VIATYPE_THROUGH)
        v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
        v.SetNet(net_item)
        self.board.Add(v)

        if stamp:
            self.placed_vias.append((x, y, nid, od_mm))
            r_track = od_mm / 2.0 + 0.28
            # Hard-block (-1) via_occ within 0.85mm of ANY via (even same net!) -> zero hole_near_hole!
            r_via_hard = od_mm + 0.35
            ix0 = max(0, int(math.floor((x - r_track) / self.grid_mm)))
            ix1 = min(self.nx - 1, int(math.ceil((x + r_track) / self.grid_mm)))
            iy0 = max(0, int(math.floor((y - r_track) / self.grid_mm)))
            iy1 = min(self.ny - 1, int(math.ceil((y + r_track) / self.grid_mm)))
            for li in (0, 1, 2):
                reg = self.occ[li, ix0:ix1 + 1, iy0:iy1 + 1]
                cfl = (reg != 0) & (reg != nid)
                reg[reg == 0] = nid
                reg[cfl] = -1
            vx0 = max(0, int(math.floor((x - r_via_hard) / self.grid_mm)))
            vx1 = min(self.nx - 1, int(math.ceil((x + r_via_hard) / self.grid_mm)))
            vy0 = max(0, int(math.floor((y - r_via_hard) / self.grid_mm)))
            vy1 = min(self.ny - 1, int(math.ceil((y + r_via_hard) / self.grid_mm)))
            self.via_occ[vx0:vx1 + 1, vy0:vy1 + 1] = -1
        return v

    def _stamp_segment(self, x1, y1, x2, y2, li, nid, width_mm):
        dist = math.hypot(x2 - x1, y2 - y1)
        steps = max(1, int(math.ceil(dist / (self.grid_mm * 0.5))))
        rad = width_mm / 2.0 + 0.26
        vrad = width_mm / 2.0 + 0.52
        for k in range(steps + 1):
            t = k / steps
            px = x1 + (x2 - x1) * t
            py = y1 + (y2 - y1) * t
            ix0 = max(0, int(math.floor((px - rad) / self.grid_mm)))
            ix1 = min(self.nx - 1, int(math.ceil((px + rad) / self.grid_mm)))
            iy0 = max(0, int(math.floor((py - rad) / self.grid_mm)))
            iy1 = min(self.ny - 1, int(math.ceil((py + rad) / self.grid_mm)))
            reg = self.occ[li, ix0:ix1 + 1, iy0:iy1 + 1]
            cfl = (reg != 0) & (reg != nid)
            reg[reg == 0] = nid
            reg[cfl] = -1

            vx0 = max(0, int(math.floor((px - vrad) / self.grid_mm)))
            vx1 = min(self.nx - 1, int(math.ceil((px + vrad) / self.grid_mm)))
            vy0 = max(0, int(math.floor((py - vrad) / self.grid_mm)))
            vy1 = min(self.ny - 1, int(math.ceil((py + vrad) / self.grid_mm)))
            vreg = self.via_occ[vx0:vx1 + 1, vy0:vy1 + 1]
            vcfl = (vreg != 0) & (vreg != nid)
            vreg[vreg == 0] = nid
            vreg[vcfl] = -1

    def _pt_to_rect_dist(self, px, py, x0, y0, x1, y1):
        dx = max(x0 - px, 0.0, px - x1)
        dy = max(y0 - py, 0.0, py - y1)
        return math.hypot(dx, dy)

    def _seg_clear(self, x1, y1, x2, y2, li, nid, width_mm, clearance=0.22):
        half_w = width_mm / 2.0
        req = half_w + clearance
        dist = math.hypot(x2 - x1, y2 - y1)
        steps = max(2, int(math.ceil(dist / 0.10)))
        pts = [(x1 + (x2 - x1) * (k / steps), y1 + (y2 - y1) * (k / steps)) for k in range(steps + 1)]
        for px, py in pts:
            if not self._inside_board(px, py, margin=0.35):
                return False
            for kx0, ky0, kx1, ky1 in self.keepout_rects:
                if kx0 - req <= px <= kx1 + req and ky0 - req <= py <= ky1 + req:
                    return False
        for bx0, by0, bx1, by1, pnid, lidxs, is_tht, _, _ in self.pad_boxes:
            if pnid == nid or li not in lidxs:
                continue
            for px, py in pts:
                if self._pt_to_rect_dist(px, py, bx0, by0, bx1, by1) < req:
                    return False
        for vx, vy, vnid, vod in self.placed_vias:
            if vnid == nid:
                continue
            vreq = vod / 2.0 + req
            for px, py in pts:
                if math.hypot(px - vx, py - vy) < vreq:
                    return False
        for sx1, sy1, sx2, sy2, sli, snid, sw in self.placed_segs:
            if snid == nid or sli != li:
                continue
            sreq = sw / 2.0 + req
            if (
                max(x1, x2) + sreq < min(sx1, sx2)
                or min(x1, x2) - sreq > max(sx1, sx2)
                or max(y1, y2) + sreq < min(sy1, sy2)
                or min(y1, y2) - sreq > max(sy1, sy2)
            ):
                continue
            for px, py in pts:
                dx, dy = sx2 - sx1, sy2 - sy1
                l2 = dx * dx + dy * dy
                t = 0.0 if l2 < 1e-9 else max(0.0, min(1.0, ((px - sx1) * dx + (py - sy1) * dy) / l2))
                if math.hypot(px - (sx1 + t * dx), py - (sy1 + t * dy)) < sreq:
                    return False
        return True

    def _via_clear(self, vx, vy, nid, od_mm=0.55, clearance=0.22, allow_own_pad=False):
        r = od_mm / 2.0 + clearance
        if not self._inside_board(vx, vy, margin=0.48):
            return False
        for kx0, ky0, kx1, ky1 in self.keepout_rects:
            if kx0 - r <= vx <= kx1 + r and ky0 - r <= vy <= ky1 + r:
                return False
        for bx0, by0, bx1, by1, pnid, lidxs, is_tht, _, _ in self.pad_boxes:
            if is_tht:
                # Never violate hole-to-hole clearance with ANY PTH/NPTH pad (even same net!)
                if self._pt_to_rect_dist(vx, vy, bx0, by0, bx1, by1) < max(r, 0.50):
                    return False
                continue
            if pnid == nid and allow_own_pad:
                continue
            if pnid == nid:
                if self._pt_to_rect_dist(vx, vy, bx0, by0, bx1, by1) < 0.05:
                    return False
                continue
            if self._pt_to_rect_dist(vx, vy, bx0, by0, bx1, by1) < r:
                return False
        for ovx, ovy, ovnid, ood in self.placed_vias:
            min_d = (od_mm + ood) / 2.0 + (0.35 if ovnid == nid else clearance + 0.06)
            if math.hypot(vx - ovx, vy - ovy) < min_d:
                return False
        for sx1, sy1, sx2, sy2, sli, snid, sw in self.placed_segs:
            if snid == nid:
                continue
            sreq = sw / 2.0 + r
            dx, dy = sx2 - sx1, sy2 - sy1
            l2 = dx * dx + dy * dy
            t = 0.0 if l2 < 1e-9 else max(0.0, min(1.0, ((vx - sx1) * dx + (vy - sy1) * dy) / l2))
            if math.hypot(vx - (sx1 + t * dx), vy - (sy1 + t * dy)) < sreq:
                return False
        return True

    def _find_escape(self, pad, nid, width_mm, force_via=False):
        ppos = pad.GetPosition()
        px, py = pcbnew.ToMM(ppos.x), pcbnew.ToMM(ppos.y)
        attr = pad.GetAttribute()
        is_tht = attr == pcbnew.PAD_ATTRIB_PTH
        lset = pad.GetLayerSet()
        if is_tht:
            cand_layers = [0, 1, 2]
        else:
            cand_layers = []
            if lset.Contains(pcbnew.F_Cu):
                cand_layers.append(0)
            if lset.Contains(pcbnew.B_Cu):
                cand_layers.append(2)
            if not cand_layers:
                cand_layers = [0]

        g = self.grid_mm
        ix_c = int(round(px / g))
        iy_c = int(round(py / g))
        bb = pad.GetBoundingBox()
        min_dim = min(pcbnew.ToMM(bb.GetWidth()), pcbnew.ToMM(bb.GetHeight()))
        w_esc = 0.15 if min_dim < 0.45 else min(width_mm, 0.20)
        clr = 0.21

        def _is_open(li_, ix_, iy_):
            # Must have at least 3 free/own neighbors AND not be trapped in a tiny 2-cell pocket!
            open_n = 0
            for dx_, dy_ in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx_, ny_ = ix_ + dx_, iy_ + dy_
                if 1 <= nx_ < self.nx - 1 and 1 <= ny_ < self.ny - 1 and self.occ[li_, nx_, ny_] == 0:
                    open_n += 1
            return open_n >= 2

        if not force_via:
            # 1. Nearby genuinely FREE (occ==0) cell if pad is large/open
            if min_dim >= 0.45:
                for li in cand_layers:
                    if 1 <= ix_c < self.nx - 1 and 1 <= iy_c < self.ny - 1:
                        gx, gy = ix_c * g, iy_c * g
                        if self.occ[li, ix_c, iy_c] == 0 and _is_open(li, ix_c, iy_c) and self._seg_clear(px, py, gx, gy, li, nid, w_esc, clearance=clr):
                            return (li, ix_c, iy_c, [(px, py), (gx, gy)], w_esc)

            # 2. Pure perpendicular straight escape into genuinely FREE (occ==0) routing space!
            for step_mm in (1.0, 1.5, 2.0, 2.6, 3.2, 4.0, 4.8, 5.8, 6.8):
                for ux, uy in ((0, -1), (0, 1), (1, 0), (-1, 0)):
                    mx, my = px + ux * step_mm, py + uy * step_mm
                    ix_m, iy_m = int(round(mx / g)), int(round(my / g))
                    gx, gy = ix_m * g, iy_m * g
                    if not (1 <= ix_m < self.nx - 1 and 1 <= iy_m < self.ny - 1):
                        continue
                    for li in cand_layers:
                        if self.occ[li, ix_m, iy_m] != 0 or not _is_open(li, ix_m, iy_m):
                            continue
                        if (
                            self._seg_clear(px, py, mx, my, li, nid, w_esc, clearance=clr)
                            and self._seg_clear(mx, my, gx, gy, li, nid, w_esc, clearance=clr)
                        ):
                            return (li, ix_m, iy_m, [(px, py), (mx, my), (gx, gy)], w_esc)

        # 2b. Perpendicular (then 45-deg diagonal) escape + immediate fanout via to In2.Cu (layer 1) or B.Cu (layer 2)!
        for target_li in (1, 2):
            for step_mm in (0.95, 1.3, 1.8, 2.4, 3.0, 3.8, 4.6, 5.6, 6.6, 7.6):
                for ux, uy in ((0, -1), (0, 1), (1, 0), (-1, 0), (-0.707, -0.707), (0.707, -0.707), (-0.707, 0.707), (0.707, 0.707)):
                    mx, my = px + ux * step_mm, py + uy * step_mm
                    ix_m, iy_m = int(round(mx / g)), int(round(my / g))
                    gx, gy = ix_m * g, iy_m * g
                    if not (1 <= ix_m < self.nx - 1 and 1 <= iy_m < self.ny - 1):
                        continue
                    if self.occ[target_li, ix_m, iy_m] not in (0, nid) or not _is_open(target_li, ix_m, iy_m):
                        continue
                    if not self._via_clear(gx, gy, nid, od_mm=0.45, clearance=clr):
                        continue
                    for li in cand_layers:
                        if (
                            self._seg_clear(px, py, mx, my, li, nid, w_esc, clearance=clr)
                            and self._seg_clear(mx, my, gx, gy, li, nid, w_esc, clearance=clr)
                        ):
                            return (target_li, ix_m, iy_m, [(px, py), (mx, my), (gx, gy)], (w_esc, li, gx, gy))

        # 3. Expanding search ring fallback
        for rad in range(1, 26):
            ring = [(ix_c + dx, iy_c + dy) for dx, dy in ((0, -rad), (0, rad), (-rad, 0), (rad, 0))]
            if rad <= 12:
                for dx in range(-rad, rad + 1):
                    ring.append((ix_c + dx, iy_c - rad))
                    ring.append((ix_c + dx, iy_c + rad))
                for dy in range(-rad + 1, rad):
                    ring.append((ix_c - rad, iy_c + dy))
                    ring.append((ix_c + rad, iy_c + dy))
            for ix, iy in ring:
                if not (1 <= ix < self.nx - 1 and 1 <= iy < self.ny - 1):
                    continue
                gx, gy = ix * g, iy * g
                for li in cand_layers:
                    cell = self.occ[li, ix, iy]
                    if cell != 0 and cell != nid:
                        continue
                    if self._seg_clear(px, py, gx, gy, li, nid, w_esc, clearance=clr):
                        return (li, ix, iy, [(px, py), (gx, gy)], w_esc)
        return None

    def _route_astar(self, start_nodes, goal_nodes, nid, width_mm, allow_layers=(0, 1, 2), prefer_layer=None):
        extra_cells = max(0, int(math.ceil((width_mm / 2.0 - 0.10) / self.grid_mm)))
        free = np.zeros((3, self.nx, self.ny), dtype=bool)
        for li in allow_layers:
            base_ok = (self.occ[li] == 0) | (self.occ[li] == nid)
            if extra_cells == 0:
                free[li] = base_ok
            else:
                ok = base_ok.copy()
                for dx in range(-extra_cells, extra_cells + 1):
                    for dy in range(-extra_cells, extra_cells + 1):
                        if dx == 0 and dy == 0:
                            continue
                        shifted = np.zeros_like(base_ok)
                        xs0 = max(0, dx); xs1 = self.nx + min(0, dx)
                        ys0 = max(0, dy); ys1 = self.ny + min(0, dy)
                        xd0 = max(0, -dx); xd1 = self.nx + min(0, -dx)
                        yd0 = max(0, -dy); yd1 = self.ny + min(0, -dy)
                        shifted[xd0:xd1, yd0:yd1] = base_ok[xs0:xs1, ys0:ys1]
                        ok &= shifted
                free[li] = ok

        for li, ix, iy in start_nodes:
            free[li, ix, iy] = True
        for li, ix, iy in goal_nodes:
            free[li, ix, iy] = True

        # Only allow via transitions where via_occ == 0 (never overlapping foreign pads OR ANY existing hole/via!)
        via_ok = (self.via_occ == 0) | (self.via_occ == nid)
        goal_set = set(goal_nodes)
        goal_coords = [(ix, iy) for _, ix, iy in goal_nodes]

        def h_fn(ix, iy):
            return min(abs(ix - gx) + abs(iy - gy) for gx, gy in goal_coords)

        pq = []
        g_cost = {}
        parent = {}
        for s in start_nodes:
            g_cost[s] = 0.0
            heapq.heappush(pq, (h_fn(s[1], s[2]), 0.0, s))

        dirs = ((1, 0), (-1, 0), (0, 1), (0, -1))
        expanded = 0
        max_exp = 280000

        while pq and expanded < max_exp:
            _, cg, cur = heapq.heappop(pq)
            if cg > g_cost.get(cur, 1e18) + 1e-6:
                continue
            if cur in goal_set:
                path = [cur]
                while cur in parent:
                    cur = parent[cur]
                    path.append(cur)
                path.reverse()
                return path
            expanded += 1
            li, ix, iy = cur
            prev = parent.get(cur)
            p_dx = (ix - prev[1]) if prev and prev[0] == li else 0
            p_dy = (iy - prev[2]) if prev and prev[0] == li else 0

            for dx, dy in dirs:
                nx_, ny_ = ix + dx, iy + dy
                if 1 <= nx_ < self.nx - 1 and 1 <= ny_ < self.ny - 1 and free[li, nx_, ny_]:
                    step = 1.0
                    if prefer_layer is not None and li != prefer_layer:
                        step += 0.35
                    if li == 1 and dx != 0:
                        step += 0.12
                    if li in (0, 2) and dy != 0:
                        step += 0.12
                    if (p_dx or p_dy) and (dx != p_dx or dy != p_dy):
                        step += 0.25
                    ng = cg + step
                    nxt = (li, nx_, ny_)
                    if ng < g_cost.get(nxt, 1e18):
                        g_cost[nxt] = ng
                        parent[nxt] = cur
                        heapq.heappush(pq, (ng + h_fn(nx_, ny_), ng, nxt))

            if len(allow_layers) > 1 and via_ok[ix, iy]:
                for nli in allow_layers:
                    if nli == li or not free[nli, ix, iy]:
                        continue
                    ng = cg + 6.5
                    nxt = (nli, ix, iy)
                    if ng < g_cost.get(nxt, 1e18):
                        g_cost[nxt] = ng
                        parent[nxt] = cur
                        heapq.heappush(pq, (ng + h_fn(ix, iy), ng, nxt))

        return None

    def _commit_path(self, path, net_name, width_mm):
        if not path or len(path) < 2:
            return
        g = self.grid_mm
        seg_start = path[0]
        prev = path[0]
        for cur in path[1:]:
            if cur[0] != prev[0]:
                if seg_start != prev:
                    self.add_track(
                        seg_start[1] * g, seg_start[2] * g,
                        prev[1] * g, prev[2] * g,
                        self.route_layers[seg_start[0]], net_name, width_mm,
                    )
                self.add_via(prev[1] * g, prev[2] * g, net_name,
                             od_mm=max(0.55, min(0.70, width_mm + 0.15)), drill_mm=0.30)
                seg_start = cur
            else:
                dx1 = prev[1] - seg_start[1]
                dy1 = prev[2] - seg_start[2]
                dx2 = cur[1] - prev[1]
                dy2 = cur[2] - prev[2]
                if (dx1 != 0 or dy1 != 0) and (dx1 * dy2 != dy1 * dx2):
                    self.add_track(
                        seg_start[1] * g, seg_start[2] * g,
                        prev[1] * g, prev[2] * g,
                        self.route_layers[seg_start[0]], net_name, width_mm,
                    )
                    seg_start = prev
            prev = cur
        if seg_start != prev:
            self.add_track(
                seg_start[1] * g, seg_start[2] * g,
                prev[1] * g, prev[2] * g,
                self.route_layers[seg_start[0]], net_name, width_mm,
            )

    def route_net(self, net_name, width_mm=0.20, allow_layers=(0, 1, 2), prefer_layer=None):
        if net_name not in self.nets:
            return True
        nid = self.net_id_map[net_name]
        pads = []
        for ref, fp in self.footprints.items():
            for pad in fp.Pads():
                if pad.GetNetname() == net_name:
                    pads.append((ref, pad))
        if len(pads) < 2:
            return True

        escapes = []
        for ref, pad in pads:
            esc = self._find_escape(pad, nid, width_mm)
            if esc is None:
                ppos = pad.GetPosition()
                print(f"  [WARN] No escape for {net_name} pad {ref}.{pad.GetNumber()} @ ({pcbnew.ToMM(ppos.x):.2f},{pcbnew.ToMM(ppos.y):.2f})")
                return False
            escapes.append((ref, pad, esc))

        anchors = []
        anchor_to_pad = {}
        anchor_objs = {}
        for ref, pad, (li, ix, iy, pts, w_info) in escapes:
            objs = []
            if isinstance(w_info, tuple):
                w_esc, stub_li, vx, vy = w_info
                for (x1, y1), (x2, y2) in zip(pts[:-1], pts[1:]):
                    if math.hypot(x2 - x1, y2 - y1) > 1e-3:
                        t = self.add_track(x1, y1, x2, y2, self.route_layers[stub_li], net_name, w_esc)
                        if t is not None:
                            objs.append(t)
                v = self.add_via(vx, vy, net_name, od_mm=0.50, drill_mm=0.28)
                if v is not None:
                    objs.append(v)
            else:
                w_esc = w_info
                for (x1, y1), (x2, y2) in zip(pts[:-1], pts[1:]):
                    if math.hypot(x2 - x1, y2 - y1) > 1e-3:
                        t = self.add_track(x1, y1, x2, y2, self.route_layers[li], net_name, w_esc)
                        if t is not None:
                            objs.append(t)
            a = (li, ix, iy)
            anchors.append(a)
            anchor_to_pad[a] = pad
            anchor_objs[a] = objs

        uniq_anchors = []
        seen = set()
        for a in anchors:
            if a not in seen:
                seen.add(a)
                uniq_anchors.append(a)
        if len(uniq_anchors) < 2:
            return True

        routed_tree = {uniq_anchors[0]}
        used_anchors = set()
        remaining = list(uniq_anchors[1:])
        all_ok = True
        while remaining:
            best_i = min(
                range(len(remaining)),
                key=lambda i: min(abs(remaining[i][1] - rx) + abs(remaining[i][2] - ry) for _, rx, ry in routed_tree),
            )
            target = remaining.pop(best_i)
            used_w = width_mm
            path = self._route_astar(
                [target], list(routed_tree), nid, width_mm,
                allow_layers=allow_layers, prefer_layer=prefer_layer,
            )
            if path is None and width_mm > 0.20:
                used_w = 0.20
                path = self._route_astar(
                    [target], list(routed_tree), nid, 0.20,
                    allow_layers=(0, 1, 2), prefer_layer=None,
                )
            if path is None and target in anchor_to_pad:
                # Retry escaping target pad directly onto In2.Cu / B.Cu via fanout via!
                esc2 = self._find_escape(anchor_to_pad[target], nid, 0.18, force_via=True)
                if esc2 is not None:
                    li2, ix2, iy2, pts2, w_info2 = esc2
                    used_w = min(width_mm, 0.20)
                    path = self._route_astar(
                        [(li2, ix2, iy2)], list(routed_tree), nid, used_w,
                        allow_layers=(0, 1, 2), prefer_layer=None,
                    )
                    if path is not None:
                        # Remove unused initial escape stub/via on target before committing fallback!
                        if target not in used_anchors:
                            for obj in anchor_objs.get(target, []):
                                self.board.Remove(obj)
                            anchor_objs[target] = []
                        if isinstance(w_info2, tuple):
                            w_esc2, stub_li2, vx2, vy2 = w_info2
                            for (x1, y1), (x2, y2) in zip(pts2[:-1], pts2[1:]):
                                if math.hypot(x2 - x1, y2 - y1) > 1e-3:
                                    self.add_track(x1, y1, x2, y2, self.route_layers[stub_li2], net_name, w_esc2)
                            self.add_via(vx2, vy2, net_name, od_mm=0.45, drill_mm=0.25)
            if path is None and len(routed_tree) == 1:
                # Maybe the SINGLE seed node in routed_tree was trapped on F.Cu — escape it to In2.Cu/B.Cu too!
                seed = next(iter(routed_tree))
                if seed in anchor_to_pad:
                    esc_s = self._find_escape(anchor_to_pad[seed], nid, 0.18, force_via=True)
                    if esc_s is not None:
                        lis, ixs, iys, ptss, w_infos = esc_s
                        used_w = min(width_mm, 0.20)
                        path = self._route_astar(
                            [target], [(lis, ixs, iys)], nid, used_w,
                            allow_layers=(0, 1, 2), prefer_layer=None,
                        )
                        if path is not None:
                            if seed not in used_anchors:
                                for obj in anchor_objs.get(seed, []):
                                    self.board.Remove(obj)
                                anchor_objs[seed] = []
                            routed_tree.discard(seed)
                            routed_tree.add((lis, ixs, iys))
                            if isinstance(w_infos, tuple):
                                w_escs, stub_lis, vxs, vys = w_infos
                                for (x1, y1), (x2, y2) in zip(ptss[:-1], ptss[1:]):
                                    if math.hypot(x2 - x1, y2 - y1) > 1e-3:
                                        self.add_track(x1, y1, x2, y2, self.route_layers[stub_lis], net_name, w_escs)
                                self.add_via(vxs, vys, net_name, od_mm=0.45, drill_mm=0.25)
            if path is None:
                print(f"  [ROUTE FAIL] Net '{net_name}' failed to connect anchor {target} (len tree={len(routed_tree)})")
                all_ok = False
                continue
            self._commit_path(path, net_name, used_w)
            used_anchors.add(path[0])
            used_anchors.add(path[-1])
            for node in path:
                routed_tree.add(node)
        return all_ok

    def fanout_gnd_pads(self, use_astar_fallback=True, max_dist_mm=3.8):
        """Connect EVERY SMD GND pad cleanly to solid In1.Cu GND plane via dedicated nearby via or A*."""
        if not hasattr(self, "_gnd_done"):
            self._gnd_done = set()
        nid = self.net_id_map["GND"]
        gnd_pads = []
        for ref, fp in sorted(self.footprints.items()):
            for pad in fp.Pads():
                if pad.GetNetname() == "GND":
                    if pad.GetAttribute() == pcbnew.PAD_ATTRIB_PTH:
                        continue
                    gnd_pads.append((ref, pad))

        connected = 0
        failed = []
        for ref, pad in gnd_pads:
            key = (ref, pad.GetNumber(), round(pcbnew.ToMM(pad.GetPosition().x), 2), round(pcbnew.ToMM(pad.GetPosition().y), 2))
            if key in self._gnd_done:
                connected += 1
                continue
            ppos = pad.GetPosition()
            px, py = pcbnew.ToMM(ppos.x), pcbnew.ToMM(ppos.y)
            lset = pad.GetLayerSet()
            lyr = pcbnew.F_Cu if lset.Contains(pcbnew.F_Cu) else pcbnew.B_Cu
            li = self.layer_to_idx[lyr]
            bb = pad.GetBoundingBox()
            pw = pcbnew.ToMM(bb.GetWidth())
            ph = pcbnew.ToMM(bb.GetHeight())

            placed = False
            if min(pw, ph) >= 1.6 and self._via_clear(px, py, nid, od_mm=0.55, clearance=0.22, allow_own_pad=True):
                self.add_via(px, py, "GND", od_mm=0.55, drill_mm=0.30)
                placed = True
            if not placed:
                dists = [d for d in (0.95, 1.2, 1.5, 1.8, 2.2, 2.6, 3.1, 3.8) if d <= max_dist_mm]
                for dist_mm in dists:
                    for ang in (0, 90, 180, 270, 45, 135, 225, 315, 22, 67, 112, 157, 202, 247, 292, 337):
                        rad = math.radians(ang)
                        vx = round(px + dist_mm * math.cos(rad), 2)
                        vy = round(py + dist_mm * math.sin(rad), 2)
                        if not self._via_clear(vx, vy, nid, od_mm=0.55, clearance=0.22, allow_own_pad=False):
                            continue
                        if not self._seg_clear(px, py, vx, vy, li, nid, 0.20, clearance=0.21):
                            continue
                        self.add_track(px, py, vx, vy, lyr, "GND", 0.20)
                        self.add_via(vx, vy, "GND", od_mm=0.55, drill_mm=0.30)
                        placed = True
                        break
                    if placed:
                        break

            if not placed:
                for ovx, ovy, ovnid, _ in self.placed_vias:
                    if ovnid != nid:
                        continue
                    if math.hypot(ovx - px, ovy - py) <= 4.0 and self._seg_clear(px, py, ovx, ovy, li, nid, 0.18, clearance=0.21):
                        self.add_track(px, py, ovx, ovy, lyr, "GND", 0.18)
                        placed = True
                        break

            if not placed and use_astar_fallback:
                esc = self._find_escape(pad, nid, 0.18)
                if esc is not None:
                    eli, eix, eiy, epts, w_info = esc
                    if isinstance(w_info, tuple):
                        ew, stub_li, vx, vy = w_info
                        for (x1, y1), (x2, y2) in zip(epts[:-1], epts[1:]):
                            self.add_track(x1, y1, x2, y2, self.route_layers[stub_li], "GND", ew)
                        self.add_via(vx, vy, "GND", od_mm=0.50, drill_mm=0.28)
                        placed = True
                    else:
                        ew = w_info
                        g = self.grid_mm
                        goals = []
                        for ovx, ovy, ovnid, _ in self.placed_vias:
                            if ovnid == nid:
                                gix, giy = int(round(ovx / g)), int(round(ovy / g))
                                if 1 <= gix < self.nx - 1 and 1 <= giy < self.ny - 1:
                                    goals.append((eli, gix, giy, ovx, ovy))
                        if goals:
                            goals.sort(key=lambda t: abs(t[1] - eix) + abs(t[2] - eiy))
                            top_goals = [(t[0], t[1], t[2]) for t in goals[:12]]
                            path = self._route_astar([(eli, eix, eiy)], top_goals, nid, 0.18, allow_layers=(eli,))
                            if path:
                                for (x1, y1), (x2, y2) in zip(epts[:-1], epts[1:]):
                                    self.add_track(x1, y1, x2, y2, self.route_layers[eli], "GND", ew)
                                self._commit_path(path, "GND", 0.18)
                                end_n = path[-1]
                                for t in goals[:12]:
                                    if (t[0], t[1], t[2]) == end_n:
                                        self.add_track(end_n[1] * g, end_n[2] * g, t[3], t[4], self.route_layers[eli], "GND", 0.18)
                                        break
                                placed = True
            if placed:
                self._gnd_done.add(key)
                connected += 1
            else:
                failed.append(f"{ref}.{pad.GetNumber()}@({px:.1f},{py:.1f})")
        print(f"  GND SMD fanout: {connected}/{len(gnd_pads)} connected; failed={len(failed)} {failed[:6]}")
        return failed

    def add_thermal_vias(self, cx, cy, offsets, net_name="GND", od_mm=0.60, drill_mm=0.30):
        nid = self.net_id_map[net_name]
        added = 0
        for dx, dy in offsets:
            vx, vy = cx + dx, cy + dy
            if self._via_clear(vx, vy, nid, od_mm=od_mm, clearance=0.22, allow_own_pad=True):
                self.add_via(vx, vy, net_name, od_mm=od_mm, drill_mm=drill_mm)
                added += 1
        return added

    def add_gnd_stitching_vias(self, step_mm=5.5, margin_mm=1.6):
        nid = self.net_id_map["GND"]
        pts = []
        x = margin_mm + self.r * 0.6
        while x <= self.w - margin_mm - self.r * 0.6:
            pts.append((x, margin_mm))
            pts.append((x, self.h - margin_mm))
            x += step_mm
        y = margin_mm + self.r * 0.6
        while y <= self.h - margin_mm - self.r * 0.6:
            pts.append((margin_mm, y))
            pts.append((self.w - margin_mm, y))
            y += step_mm
        added = 0
        for vx, vy in pts:
            if self._via_clear(vx, vy, nid, od_mm=0.60, clearance=0.28, allow_own_pad=False):
                self.add_via(vx, vy, "GND", od_mm=0.60, drill_mm=0.30)
                added += 1
        return added

    def add_gnd_zones(self, layers=(pcbnew.In1_Cu, pcbnew.B_Cu)):
        m = 0.42
        w, h, r = self.w, self.h, max(0.5, self.r - m)
        poly = []
        corner_defs = [
            (m + r, m + r, math.pi, 1.5 * math.pi),
            (w - m - r, m + r, 1.5 * math.pi, 2.0 * math.pi),
            (w - m - r, h - m - r, 0.0, 0.5 * math.pi),
            (m + r, h - m - r, 0.5 * math.pi, math.pi),
        ]
        for cx, cy, a0, a1 in corner_defs:
            for k in range(5):
                a = a0 + (a1 - a0) * (k / 4.0)
                poly.append((cx + r * math.cos(a), cy + r * math.sin(a)))

        for lyr in layers:
            z = pcbnew.ZONE(self.board)
            z.SetNet(self.ensure_net("GND"))
            z.SetLayer(lyr)
            z.SetLocalClearance(mm(0.28))
            z.SetMinThickness(mm(0.20))
            if lyr in (pcbnew.In1_Cu, pcbnew.In2_Cu):
                z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
            else:
                z.SetThermalReliefGap(mm(0.20))
                z.SetThermalReliefSpokeWidth(mm(0.22))
                z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
            z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
            ol = z.Outline()
            ol.NewOutline()
            for px, py in poly:
                ol.Append(mm(px), mm(py))
            self.board.Add(z)

    def fill_zones_and_save(self, pcb_path):
        filler = pcbnew.ZONE_FILLER(self.board)
        filler.Fill(self.board.Zones())
        pcbnew.SaveBoard(pcb_path, self.board)

    def run_native_drc(self, pcb_path, drc_txt_path, drc_json_path):
        """Reload saved board cleanly and run KiCad 7 native C++ DRC engine."""
        b = pcbnew.LoadBoard(pcb_path)
        pcbnew.WriteDRCReport(b, drc_txt_path, pcbnew.EDA_UNITS_MILLIMETRES, True)
        txt = open(drc_txt_path, "r", encoding="utf-8", errors="replace").read()

        drc_cnt = 0
        unconn_cnt = 0
        fp_cnt = 0
        m1 = re.search(r"Found (\d+) DRC violations", txt)
        if m1:
            drc_cnt = int(m1.group(1))
        m2 = re.search(r"Found (\d+) unconnected pads", txt)
        if m2:
            unconn_cnt = int(m2.group(1))
        m3 = re.search(r"Found (\d+) Footprint errors", txt)
        if m3:
            fp_cnt = int(m3.group(1))

        # Separate real errors vs warnings
        errors = []
        warnings = []
        cur_block = []
        for line in txt.splitlines():
            if line.startswith("["):
                if cur_block:
                    blk = "\n".join(cur_block)
                    if "Severity: error" in blk:
                        errors.append(blk)
                    elif "Severity: warning" in blk:
                        warnings.append(blk)
                cur_block = [line]
            elif cur_block:
                if line.startswith("** ") or line.strip() == "":
                    blk = "\n".join(cur_block)
                    if "Severity: error" in blk:
                        errors.append(blk)
                    elif "Severity: warning" in blk:
                        warnings.append(blk)
                    cur_block = []
                else:
                    cur_block.append(line)

        summary = {
            "board": pcb_path,
            "dimensions_mm": [self.w, self.h],
            "corner_radius_mm": self.r,
            "layers": 4,
            "drc_violations_total": drc_cnt,
            "drc_errors": len(errors),
            "drc_warnings": len(warnings),
            "unconnected_pads": unconn_cnt,
            "footprint_errors": fp_cnt,
            "status": "PASS" if (len(errors) == 0 and unconn_cnt == 0) else "FAIL",
            "error_samples": errors[:25],
            "warning_samples": warnings[:15],
        }
        with open(drc_json_path, "w", encoding="utf-8") as f:
            json.dump(summary, f, indent=2)
        print(
            f"=== NATIVE KICAD DRC ({os.path.basename(pcb_path)}) ===\n"
            f"  Board: {self.w}x{self.h}mm (R={self.r}mm, 4-Layer)\n"
            f"  DRC Errors: {len(errors)} | Warnings: {len(warnings)} | Unconnected: {unconn_cnt} | Footprint Errors: {fp_cnt} -> {summary['status']}"
        )
        for e in errors[:10]:
            print("  [ERR]", e.splitlines()[0], "|", e.splitlines()[2].strip() if len(e.splitlines()) > 2 else "")
        return summary
