#!/usr/bin/env python3
"""
Production Manufacturing Package Exporter & Independent Gerber Verifier
for AERO-LINK v1 TX (94x76mm 4L) and RX (76x58mm 4L) PCBs.

Exports per board:
  1. JLCPCB / PCBWay 4-Layer Gerber set (F.Cu, In1.Cu, In2.Cu, B.Cu, F/B.Mask, F/B.SilkS, F/B.Paste, Edge.Cuts)
  2. Excellon Drill files (.drl + map) -> packaged into gerbers/<name>_gerbers_jlcpcb.zip
  3. Standard KiCad POS CSV + JLCPCB-ready Pick & Place CPL CSV (Designator,Mid X,Mid Y,Layer,Rotation)
  4. Grouped Production BOM CSV (Comment,Designator,Footprint,Quantity,MPN,LCSC Part #,Description)
  5. 3D STEP model (.step) via kicad-cli
  6. Independent gerbv high-DPI PNG verification renders (Top Composite, Bottom Composite, In1.Cu GND, In2.Cu Power/Sig)
"""
import csv
import json
import os
import shutil
import subprocess
import sys
import zipfile
from collections import defaultdict

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

BOARDS = {
    "tx": {
        "dir": os.path.join(BASE_DIR, "tx_ground_station"),
        "name": "drone_tx_lr_fpv",
        "bom_meta": "reports/tx_bom_meta.json",
        "drc_json": "reports/tx_drc_report.json",
        "erc_json": "reports/tx_erc_report.json",
    },
    "rx": {
        "dir": os.path.join(BASE_DIR, "rx_airborne_drone"),
        "name": "drone_rx_lr_fpv",
        "bom_meta": "reports/rx_bom_meta.json",
        "drc_json": "reports/rx_drc_report.json",
        "erc_json": "reports/rx_erc_report.json",
    },
}


def run(cmd, cwd=None):
    res = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"Command failed ({res.returncode}): {' '.join(cmd)}\nSTDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}")
    return res.stdout


def generate_bom_csv(bom_meta_path, out_csv_path, out_flat_path):
    with open(bom_meta_path, "r", encoding="utf-8") as f:
        parts = json.load(f)

    # Grouped JLCPCB BOM
    groups = defaultdict(list)
    for p in parts:
        key = (p["value"], p["footprint"], p.get("mpn", ""), p.get("lcsc", ""), p.get("desc", ""))
        groups[key].append(p["ref"])

    with open(out_csv_path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["Item", "Comment", "Designator", "Footprint", "Quantity", "MPN", "LCSC Part #", "Description"])
        for idx, ((val, fp, mpn, lcsc, desc), refs) in enumerate(sorted(groups.items(), key=lambda x: x[1][0]), start=1):
            refs_sorted = sorted(refs, key=lambda r: ("".join(c for c in r if c.isalpha()), int("".join(c for c in r if c.isdigit()) or "0")))
            w.writerow([idx, val, ",".join(refs_sorted), fp, len(refs_sorted), mpn, lcsc, desc])

    # Flat per-ref BOM
    with open(out_flat_path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["Designator", "Value", "Footprint", "MPN", "LCSC", "Description"])
        for p in sorted(parts, key=lambda x: ("".join(c for c in x["ref"] if c.isalpha()), int("".join(c for c in x["ref"] if c.isdigit()) or "0"))):
            w.writerow([p["ref"], p["value"], p["footprint"], p.get("mpn", ""), p.get("lcsc", ""), p.get("desc", "")])

    return len(parts), len(groups)


def convert_pos_to_jlcpcb_cpl(raw_pos_csv, out_cpl_csv):
    rows = []
    with open(raw_pos_csv, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for r in reader:
            ref = r.get("Ref", "").strip()
            if not ref:
                continue
            side_raw = r.get("Side", "top").strip().lower()
            layer = "Bottom" if side_raw == "bottom" else "Top"
            x = float(r.get("PosX", 0.0))
            y = float(r.get("PosY", 0.0))
            rot = float(r.get("Rot", 0.0)) % 360.0
            rows.append((ref, f"{x:.4f}mm", f"{y:.4f}mm", layer, f"{rot:.2f}"))

    with open(out_cpl_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
        for row in rows:
            w.writerow(row)
    return len(rows)


def render_gerbv_composites(gerber_dir, name, renders_dir):
    def g(candidates):
        for fn in candidates:
            p = os.path.join(gerber_dir, fn)
            if os.path.isfile(p):
                return p
        return None

    drl_main = g([f"{name}.drl", f"{name}-PTH.drl"])
    drl_npth = g([f"{name}-NPTH.drl"])
    edge = g([f"{name}-Edge_Cuts.gm1", f"{name}-Edge_Cuts.gbr"])
    f_cu = g([f"{name}-F_Cu.gtl", f"{name}-F_Cu.gbr"])
    in1_cu = g([f"{name}-In1_Cu.g2", f"{name}-In1_Cu.gbr"])
    in2_cu = g([f"{name}-In2_Cu.g3", f"{name}-In2_Cu.gbr"])
    b_cu = g([f"{name}-B_Cu.gbl", f"{name}-B_Cu.gbr"])
    f_mask = g([f"{name}-F_Mask.gts", f"{name}-F_Mask.gbr"])
    b_mask = g([f"{name}-B_Mask.gbs", f"{name}-B_Mask.gbr"])
    f_silk = g([f"{name}-F_Silkscreen.gto", f"{name}-F_Silkscreen.gbr"])
    b_silk = g([f"{name}-B_Silkscreen.gbo", f"{name}-B_Silkscreen.gbr"])
    f_paste = g([f"{name}-F_Paste.gtp", f"{name}-F_Paste.gbr"])

    def call_gerbv(out_png, layer_specs, bg="#0f172a", dpi=400):
        cmd = ["gerbv", "--export=png", f"--dpi={dpi}", f"--background={bg}", "-a", f"--output={out_png}"]
        files = []
        for fpath, color in layer_specs:
            if fpath and os.path.isfile(fpath):
                cmd.append(f"--foreground={color}")
                files.append(fpath)
        assert files, f"No valid Gerber files found for {out_png} in {gerber_dir}"
        cmd.extend(files)
        run(cmd)
        assert os.path.getsize(out_png) > 5000, f"gerbv output too small ({os.path.getsize(out_png)}B): {out_png}"

    # 1. Top Composite (Aerospace Matte Green Soldermask + Gold ENIG + Crisp White Silkscreen)
    call_gerbv(
        os.path.join(renders_dir, f"{name}_gerber_top.png"),
        [
            (drl_npth, "#0f172aff"),
            (drl_main, "#1e293bff"),
            (edge, "#facc15ff"),
            (f_silk, "#f8fafcff"),
            (f_paste, "#fbbf24dd"),
            (f_mask, "#064e3b88"),
            (f_cu, "#22c55eff"),
        ],
    )

    # 2. Bottom Composite (B.Cu + B.Silkscreen + B.Mask + Edge.Cuts)
    call_gerbv(
        os.path.join(renders_dir, f"{name}_gerber_bottom.png"),
        [
            (drl_npth, "#0f172aff"),
            (drl_main, "#1e293bff"),
            (edge, "#facc15ff"),
            (b_silk, "#f1f5f9ff"),
            (b_mask, "#1e3a8a77"),
            (b_cu, "#38bdf8ff"),
        ],
    )

    # 3. Inner Layer 1: Unbroken Solid GND Plane (In1.Cu) + Antenna Keepout & NPTH Clearances
    call_gerbv(
        os.path.join(renders_dir, f"{name}_gerber_in1_gnd.png"),
        [
            (drl_npth, "#ef4444ff"),
            (drl_main, "#f8fafcff"),
            (edge, "#facc15ff"),
            (in1_cu, "#10b981dd"),
        ],
    )

    # 4. Inner Layer 2: Power & High-Speed Signal Plane (In2.Cu)
    call_gerbv(
        os.path.join(renders_dir, f"{name}_gerber_in2_pwr.png"),
        [
            (drl_npth, "#ef4444ff"),
            (drl_main, "#94a3b8ff"),
            (edge, "#facc15ff"),
            (in2_cu, "#f97316ff"),
        ],
    )


def export_board(key):
    cfg = BOARDS[key]
    bdir = cfg["dir"]
    name = cfg["name"]
    pcb_path = os.path.join(bdir, f"{name}.kicad_pcb")
    gerber_dir = os.path.join(bdir, "gerbers")
    mfg_dir = os.path.join(bdir, "mfg")
    renders_dir = os.path.join(bdir, "renders")

    # Enforce ERC=0 & DRC=0 gate before manufacturing export!
    with open(os.path.join(bdir, cfg["erc_json"]), "r", encoding="utf-8") as f:
        erc = json.load(f)
    with open(os.path.join(bdir, cfg["drc_json"]), "r", encoding="utf-8") as f:
        drc = json.load(f)
    assert erc["status"] == "PASS" and erc["error_count"] == 0, f"{key.upper()} ERC NOT PASS: {erc}"
    assert drc["status"] == "PASS" and drc["drc_errors"] == 0 and drc["unconnected_pads"] == 0, f"{key.upper()} DRC NOT PASS: {drc}"

    if os.path.isdir(gerber_dir):
        shutil.rmtree(gerber_dir)
    os.makedirs(gerber_dir, exist_ok=True)
    os.makedirs(mfg_dir, exist_ok=True)
    os.makedirs(renders_dir, exist_ok=True)

    # 1. Export Gerbers (4L JLCPCB Protel standard)
    layers = "F.Cu,In1.Cu,In2.Cu,B.Cu,F.Paste,B.Paste,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts"
    run([
        "kicad-cli", "pcb", "export", "gerbers",
        "--layers", layers,
        "--subtract-soldermask",
        "--no-x2",
        "-o", gerber_dir + "/",
        pcb_path,
    ])

    # 2. Export Excellon Drill files + map
    run([
        "kicad-cli", "pcb", "export", "drill",
        "--format", "excellon",
        "--excellon-units", "mm",
        "--excellon-oval-format", "alternate",
        "--generate-map",
        "--map-format", "gerberx2",
        "-o", gerber_dir + "/",
        pcb_path,
    ])

    # 3. Package JLCPCB / PCBWay ZIP (all 11 Gerber layers + drill + map + gbrjob!)
    zip_path = os.path.join(gerber_dir, f"{name}_gerbers_jlcpcb.zip")
    valid_exts = (".gtl", ".gbl", ".g2", ".g3", ".gts", ".gbs", ".gtp", ".gbp", ".gto", ".gbo", ".gm1", ".gbr", ".drl", ".gbrjob")
    gbr_files = sorted(f for f in os.listdir(gerber_dir) if f.lower().endswith(valid_exts))
    assert len(gbr_files) >= 12, f"Expected >= 12 Gerber/Drill files, got {len(gbr_files)}: {gbr_files}"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for fn in gbr_files:
            zf.write(os.path.join(gerber_dir, fn), arcname=fn)

    # 4. Pick & Place CPL CSV (KiCad raw + JLCPCB formatted)
    raw_pos = os.path.join(mfg_dir, f"{name}_pos_kicad.csv")
    jlc_cpl = os.path.join(mfg_dir, f"{name}_cpl_jlcpcb.csv")
    run([
        "kicad-cli", "pcb", "export", "pos",
        "--format", "csv",
        "--units", "mm",
        "--side", "both",
        "-o", raw_pos,
        pcb_path,
    ])
    cpl_count = convert_pos_to_jlcpcb_cpl(raw_pos, jlc_cpl)

    # 5. Production BOM CSV (JLCPCB grouped + flat)
    bom_csv = os.path.join(mfg_dir, f"{name}_bom_jlcpcb.csv")
    bom_flat = os.path.join(mfg_dir, f"{name}_bom_detailed.csv")
    bom_total, bom_unique = generate_bom_csv(os.path.join(bdir, cfg["bom_meta"]), bom_csv, bom_flat)

    # 6. 3D STEP model
    step_path = os.path.join(mfg_dir, f"{name}.step")
    run([
        "kicad-cli", "pcb", "export", "step",
        "--subst-models",
        "--force",
        "-o", step_path,
        pcb_path,
    ])
    step_kb = os.path.getsize(step_path) / 1024.0

    # 7. Independent gerbv verification renders + SVG PCB layout
    render_gerbv_composites(gerber_dir, name, renders_dir)
    svg_top = os.path.join(renders_dir, f"{name}_pcb_top.svg")
    run([
        "kicad-cli", "pcb", "export", "svg",
        "--layers", "F.Cu,F.SilkS,F.Mask,Edge.Cuts",
        "--page-size-mode", "2",
        "--exclude-drawing-sheet",
        "-o", svg_top,
        pcb_path,
    ])

    print(
        f"[{key.upper()} MFG OK] {name} | Gerbers={len(gbr_files)} files -> {os.path.basename(zip_path)} ({os.path.getsize(zip_path)/1024:.1f} KB) | "
        f"BOM={bom_total} parts ({bom_unique} unique) | CPL={cpl_count} rows | STEP={step_kb:.1f} KB | gerbv renders=4 PNGs"
    )


if __name__ == "__main__":
    targets = sys.argv[1:] if len(sys.argv) > 1 else ["tx", "rx"]
    for t in targets:
        export_board(t)
