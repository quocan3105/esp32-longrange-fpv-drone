#!/usr/bin/env python3
"""
Build TX Ground Station 4-Layer PCB (94.0 x 76.0 mm, R=5.0 mm rounded corners).
Strict compliance:
  - Size 94.0 x 76.0 mm <= 99.0 x 99.0 mm
  - 4-Layer JLCPCB stackup (F.Cu, In1.Cu solid GND, In2.Cu power/sig, B.Cu sig+GND pour)
  - LM2596S-5.0 D2PAK-5 SMD with thermal via array & tight buck switching loop
  - Dual independent 5.1k CC1/CC2 USB-C OTG + USBLC6-2SC6 ESD + matched D+/D-
  - E22-400M30S 1W 433MHz LoRa -> short 50-ohm microstrip to SMA + dedicated LC Pi-filter
  - nRF24L01+ PA+LNA / E01-2G4M27D RF2 separated >65mm from RF1 SMA
  - ESP32-S3-WROOM-1 PCB antenna flush at top edge with 4-layer copper keepout
  - Zero courtyard overlaps, Native KiCad C++ DRC = 0 errors & 0 unconnected pads!
"""
import os
import sys
import pcbnew

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pcb_engine import PCBEngine, write_kicad_pro

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TX_DIR = os.path.join(BASE_DIR, "tx_ground_station")
PRETTY_DIR = os.path.join(BASE_DIR, "libs", "drone_rf.pretty")


def build_tx_pcb():
    W, H, R = 94.0, 76.0, 5.0
    xml_path = os.path.join(TX_DIR, "reports", "tx_netlist.xml")
    pcb_path = os.path.join(TX_DIR, "drone_tx_lr_fpv.kicad_pcb")
    pro_path = os.path.join(TX_DIR, "drone_tx_lr_fpv.kicad_pro")
    drc_txt = os.path.join(TX_DIR, "reports", "tx_drc_report.txt")
    drc_json = os.path.join(TX_DIR, "reports", "tx_drc_report.json")

    write_kicad_pro(pro_path, "drone_tx_lr_fpv", W, H)
    eng = PCBEngine("drone_tx_lr_fpv", W, H, R, PRETTY_DIR, grid_mm=0.20)

    # All 80 components carefully floorplanned on 94.0 x 76.0 mm (all Top-side F.Cu for clean reflow!)
    # Format: ref -> (x_mm, y_mm, rot_deg, side)
    placements = {
        # 4x M3 Grounded Mounting Holes (84 x 66 mm corner pattern)
        "H1": (5.0, 5.0, 0, "F"),
        "H2": (89.0, 5.0, 0, "F"),
        "H3": (5.0, 71.0, 0, "F"),
        "H4": (89.0, 71.0, 0, "F"),

        # BLOCK 3: ESP32-S3-WROOM-1-N16R8 (Top-center; antenna flush at y=0, keepout y=[0..7.25], x=[31..79])
        "U4": (55.0, 14.0, 0, "F"),
        "C19": (42.5, 11.5, 90, "F"),
        "C20": (42.5, 16.0, 90, "F"),
        "R6":  (42.5, 19.5, 0, "F"),
        "C21": (42.5, 22.5, 0, "F"),
        "R7":  (42.5, 25.5, 0, "F"),
        "R8":  (42.5, 28.5, 0, "F"),
        "C22": (42.5, 31.5, 0, "F"),

        # BLOCK 5: RF1 — E22-400M30S (1W 433MHz LoRa) + SMA Top-Left + LC Pi-Filter
        "U6":  (19.0, 31.5, 0, "F"),
        # J5 SMA edge-mount facing UP (-Y): at y=5.0 pads sit cleanly >0.4mm inside Edge.Cuts while barrel overhangs!
        "J5":  (22.0, 5.0, 270, "F"),
        "R19": (28.0, 9.2, 0, "F"),
        # RF1 LC Pi-Filter (FB1 + C15..C18) tucked right below U6 (clear of J1, C15 & C1!)
        "FB1": (19.0, 54.0, 0, "F"),
        "C15": (25.5, 58.0, 90, "F"),
        "C16": (31.5, 54.0, 90, "F"),
        "C17": (34.2, 54.0, 90, "F"),
        "C18": (36.8, 54.0, 90, "F"),

        # BLOCK 1: 2S-3S Input Protection (Bottom-Left) + LM2596S-5.0 D2PAK-5 Power Stage
        "J1":  (13.5, 56.5, 90, "F"),
        "F1":  (18.0, 65.5, 90, "F"),
        "Q1":  (24.5, 65.5, 0, "F"),
        "R1":  (16.0, 72.0, 0, "F"),
        "DZ1": (23.0, 72.0, 0, "F"),
        "D1":  (34.5, 72.0, 0, "F"),
        "C1":  (41.5, 62.5, 90, "F"),   # 470uF/25V (x=[36.9..46.1], y=[56.3..68.7] -> clear of D1 & C18!)
        "C2":  (31.5, 59.5, 90, "F"),   # 10uF/25V
        "C3":  (31.5, 64.5, 90, "F"),   # 100nF
        # LM2596S-5.0 D2PAK-5 (TO-263-5) at (57.0, 49.5) -> x=[46.8..63.5]
        "U1":  (57.0, 49.5, 0, "F"),
        # Tight high-di/dt Buck Loop: D2 (SS54) + L1 (33uH/5A 12x12mm) + C4 (220uF/16V)
        "D2":  (41.5, 47.0, 90, "F"),   # x=[38.1..44.9], y=[42.0..52.0]
        "L1":  (54.0, 35.5, 0, "F"),
        "C4":  (69.5, 38.0, 0, "F"),    # 220uF/16V output electrolytic
        "C5":  (68.5, 45.0, 0, "F"),
        "C6":  (68.5, 48.0, 0, "F"),
        # VBAT ADC 100k/33k divider + 5V LED (horizontally cleanly below SW3 y=37.8!)
        "R3":  (39.0, 39.8, 0, "F"),
        "R4":  (43.5, 39.8, 0, "F"),
        "C7":  (43.5, 36.8, 0, "F"),
        "R2":  (68.5, 51.0, 0, "F"),
        "LED1": (73.5, 51.0, 0, "F"),

        # BLOCK 4: USB Type-C Phone OTG (Bottom-Center) + Dual 5.1k CC1/CC2 + USBLC6 ESD + OR-ing
        "J2":  (53.0, 71.8, 0, "F"),
        "R15": (47.5, 62.5, 90, "F"),   # 5.1k CC1 (y=[61.0..64.0], clear of J2 y=66.5 & C1 x=46.1!)
        "R16": (60.5, 64.0, 90, "F"),   # 5.1k CC2
        "U5":  (53.0, 62.0, 0, "F"),    # USBLC6-2SC6 (gives 5.7mm clean escape corridor above J2!)
        "R17": (50.5, 58.0, 90, "F"),   # 22R D-
        "R18": (55.5, 58.0, 90, "F"),   # 22R D+
        "D3":  (66.5, 66.5, 0, "F"),    # SS34 5V OR-ing
        "D4":  (66.5, 71.5, 0, "F"),    # SS34 VBUS OR-ing

        # BLOCK 2: Dual Isolated AMS1117-3.3 LDOs (U2=+3V3_MCU, U3=+3V3_RF2)
        "U2":  (70.5, 57.5, 0, "F"),
        "C8":  (63.5, 58.0, 90, "F"),
        "C9":  (77.0, 56.0, 90, "F"),
        "C10": (77.0, 60.5, 90, "F"),
        "R5":  (74.5, 65.5, 0, "F"),
        "LED2": (79.0, 65.5, 0, "F"),

        # BLOCK 6: RF2 (2.4GHz PA+LNA FPV RX) — Top-Right (>65mm from 433MHz SMA!)
        "J6":  (86.5, 12.5, 0, "F"),
        "JP1": (79.5, 13.0, 0, "F"),
        "C24": (79.5, 17.5, 0, "F"),
        "C23": (85.0, 30.5, 0, "F"),    # 100uF/16V RF2 tank
        "U3":  (84.5, 41.0, 0, "F"),    # Dedicated RF2 AMS1117-3.3
        "C11": (77.5, 37.5, 90, "F"),
        "C12": (77.5, 43.0, 90, "F"),
        "C13": (81.0, 47.5, 0, "F"),
        "C14": (86.0, 47.5, 0, "F"),

        # UI: Headers (J3 UART0, J4 OLED I2C — clear 4.5mm highway right of U4 x=63.75!)
        "J3":  (75.0, 20.5, 0, "F"),    # UART0_DBG 1x4
        "J4":  (70.0, 20.5, 0, "F"),    # OLED_I2C 1x4
        "R9":  (64.5, 29.5, 0, "F"),    # 4.7k SDA
        "R10": (64.5, 32.0, 0, "F"),    # 4.7k SCL

        "BZ1": (87.0, 61.5, 90, "F"),   # 5V Buzzer
        "D5":  (74.0, 70.0, 0, "F"),    # Flyback 1N4148W
        "Q2":  (80.0, 71.0, 0, "F"),    # S8050 driver
        "R14": (74.0, 73.5, 0, "F"),    # 1k base

        # 3 Tactile Buttons cleanly below U4 keepout (y=7.25) and spaced 9.5mm vertically!
        "SW1": (36.5, 14.5, 90, "F"),   # RESET
        "SW2": (36.5, 24.0, 90, "F"),   # BOOT
        "SW3": (36.5, 33.5, 90, "F"),   # BIND

        # Telemetry Status LED bar (Right-Center, 4.5mm clear right of U4 pins x=63.75!)
        "R11": (69.5, 10.0, 0, "F"),
        "LED3": (74.0, 10.0, 0, "F"),
        "R12": (69.5, 13.0, 0, "F"),
        "LED4": (74.0, 13.0, 0, "F"),
        "R13": (69.5, 16.0, 0, "F"),
        "LED5": (74.0, 16.0, 0, "F"),
    }

    comps, nets = eng.load_and_place(xml_path, placements)
    overlaps = eng.check_courtyard_overlaps()
    print(f"TX placement loaded: {len(comps)} parts | Courtyard overlaps: {len(overlaps)} {overlaps}")

    # Board silkscreen branding & port labels (placed in clean open areas, height >= 0.9mm)
    eng.add_silk_text("AERO-LINK v1 TX GROUND STATION | 94x76mm 4L REV1.0", 47.0, 36.0, size_mm=1.5, thickness_mm=0.22, layer=pcbnew.B_SilkS)
    eng.add_silk_text("LM2596S-5V D2PAK-5 | E22-400M30S 1W | nRF24 PA+LNA | ESP32-S3", 47.0, 41.0, size_mm=1.2, thickness_mm=0.18, layer=pcbnew.B_SilkS)
    eng.add_silk_text("433M 1W", 12.0, 8.2, size_mm=0.95, thickness_mm=0.15)
    eng.add_silk_text("2.4G FPV", 86.5, 8.8, size_mm=0.95, thickness_mm=0.15)
    eng.add_silk_text("2S-3S IN", 11.0, 52.1, size_mm=0.85, thickness_mm=0.15)

    # Thermal GND via arrays under LM2596S-5.0 D2PAK-5 Tab (Pad 3)
    u1_pos = eng.footprints["U1"].GetPosition()
    u1x, u1y = pcbnew.ToMM(u1_pos.x), pcbnew.ToMM(u1_pos.y)
    eng.add_thermal_vias(u1x, u1y, [
        (0.5, -2.5), (2.2, -2.5), (3.9, -2.5),
        (0.5,  0.0), (2.2,  0.0), (3.9,  0.0),
        (0.5,  2.5), (2.2,  2.5), (3.9,  2.5),
    ], net_name="GND", od_mm=0.60, drill_mm=0.30)

    # Route nets in strict engineering priority order!
    # 1. RF 50-ohm 433MHz microstrip (0.35mm on F.Cu over In1.Cu solid GND, zero vias!)
    rf_nets = [n for n in nets if "RF_ANT" in n or "SMA" in n or "R19" in n]
    for n in rf_nets:
        eng.route_net(n, width_mm=0.35, allow_layers=(0,), prefer_layer=0)

    # 1b. Pre-route tight GND vias (<= 1.4mm right beside SMD GND pads) so U5.2/passives never get boxed in
    eng.fanout_gnd_pads(use_astar_fallback=False, max_dist_mm=1.4)

    # 2. USB-C CC1/CC2 + Differential Pair (outer pins CC1/CC2 first, then DP on F.Cu, then DN via In2.Cu!)
    usb_nets = [
        "Net-(J2-CC1)", "Net-(J2-CC2)",
        "/USB_DP_CONN", "/USB_DN_CONN", "/USB_DP_ESD", "/USB_DN_ESD",
        "ESP_USB_DP", "ESP_USB_DN",
    ]
    for n in usb_nets:
        if n in nets:
            w = 0.16 if "CONN" in n or "CC" in n else 0.25
            pref = 1 if n == "/USB_DN_CONN" else 0
            eng.route_net(n, width_mm=w, allow_layers=(0, 1, 2), prefer_layer=pref)

    # 3. High-Current Power Rails (0.55mm)
    pwr_heavy = [
        "Net-(J1-VBAT+)", "/VBAT_FUSED", "+VBAT", "/BUCK_SW",
        "+5V_MAIN", "+5V_RF1", "+5V_SYS", "VBUS_5V",
    ]
    for n in pwr_heavy:
        if n in nets:
            eng.route_net(n, width_mm=0.55, allow_layers=(0, 1, 2), prefer_layer=1)

    # 4. Regulated 3.3V Rails (0.40mm)
    pwr_3v3 = ["+3V3_MCU", "+3V3_RF2", "/VCC_RF2"]
    for n in pwr_3v3:
        if n in nets:
            eng.route_net(n, width_mm=0.40, allow_layers=(0, 1, 2), prefer_layer=1)

    # 5. Dense U4 signals first (ESP_EN/BOOT, UART0, SPI3 nRF24, SPI2 LoRa, I2C), then remaining signals!
    prio_sigs = [
        "ESP_EN", "ESP_BOOT",
        "UART0_TX", "UART0_RX", "NRF_SCK", "NRF_MOSI", "NRF_MISO", "NRF_CSN", "NRF_CE", "NRF_IRQ",
        "LORA_NSS", "LORA_MOSI", "LORA_SCK", "LORA_MISO", "LORA_NRST", "LORA_BUSY", "LORA_DIO1", "LORA_RXEN", "LORA_TXEN",
        "I2C_SDA", "I2C_SCL",
    ]
    done_nets = set(rf_nets) | set(usb_nets) | set(pwr_heavy) | set(pwr_3v3) | {"GND"}
    failed_nets = []
    for n in prio_sigs:
        if n in nets and n not in done_nets:
            done_nets.add(n)
            if not eng.route_net(n, width_mm=0.20, allow_layers=(0, 1, 2)):
                failed_nets.append(n)
    rem_nets = sorted([n for n in nets if n not in done_nets], key=lambda x: len(nets[x]))
    for n in rem_nets:
        if not eng.route_net(n, width_mm=0.20, allow_layers=(0, 1, 2)):
            failed_nets.append(n)

    print(f"TX routing finished | Failed signal nets: {len(failed_nets)} {failed_nets}")

    # 6. Final pass: connect any remaining SMD GND pads cleanly to solid In1.Cu GND plane
    eng.fanout_gnd_pads(use_astar_fallback=True, max_dist_mm=3.8)

    # 7. Perimeter & RF shield GND stitching vias + full In1.Cu & B.Cu GND copper pours
    stitched = eng.add_gnd_stitching_vias(step_mm=6.0, margin_mm=1.8)
    print(f"TX GND stitching vias added: {stitched}")
    eng.add_gnd_zones(layers=(pcbnew.In1_Cu, pcbnew.B_Cu))

    # 8. Fill copper zones, save .kicad_pcb, and run NATIVE KiCad C++ DRC!
    eng.fill_zones_and_save(pcb_path)
    summary = eng.run_native_drc(pcb_path, drc_txt, drc_json)
    return summary["status"] == "PASS"


if __name__ == "__main__":
    ok = build_tx_pcb()
    sys.exit(0 if ok else 1)
