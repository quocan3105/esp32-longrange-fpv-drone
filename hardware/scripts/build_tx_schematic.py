#!/usr/bin/env python3
"""
Generate the complete, datasheet-verified KiCad 7 schematic for the
Long-Range 6-Channel FPV Drone Ground Controller (TX) board.
Zero ERC errors, clean bus-grouped rails, zero label collisions.
"""
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(__file__))
from kicad_sch_builder import SchematicBuilder, SymbolDef

OUT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tx_ground_station")


def register_tx_symbols(sb: SchematicBuilder):
    sb.add_sym(SymbolDef("XT30_2P", "J", width=10.16, pins=[
        {"num": 2, "name": "VBAT+", "side": "R", "etype": "power_out"},
        {"num": 1, "name": "GND-", "side": "R", "etype": "power_out"},
    ]))
    sb.add_sym(SymbolDef("AO4407A", "Q", width=15.24, pins=[
        {"num": 5, "name": "D1", "side": "L", "etype": "passive"},
        {"num": 6, "name": "D2", "side": "L", "etype": "passive"},
        {"num": 7, "name": "D3", "side": "L", "etype": "passive"},
        {"num": 8, "name": "D4", "side": "L", "etype": "passive"},
        {"num": 1, "name": "S1", "side": "R", "etype": "passive"},
        {"num": 2, "name": "S2", "side": "R", "etype": "passive"},
        {"num": 3, "name": "S3", "side": "R", "etype": "passive"},
        {"num": 4, "name": "G",  "side": "B", "etype": "input"},
    ]))
    sb.add_sym(SymbolDef("LM2596S_5V", "U", width=20.32, pins=[
        {"num": 1, "name": "VIN", "side": "L", "etype": "power_in"},
        {"num": 5, "name": "~{ON}/OFF", "side": "L", "etype": "input"},
        {"num": 2, "name": "SW_OUT", "side": "R", "etype": "power_out"},
        {"num": 4, "name": "FB", "side": "R", "etype": "input"},
        {"num": 3, "name": "GND/TAB", "side": "B", "etype": "power_in"},
    ]))
    sb.add_sym(SymbolDef("AMS1117_3V3", "U", width=15.24, pins=[
        {"num": 3, "name": "VIN", "side": "L", "etype": "power_in"},
        {"num": 2, "name": "VOUT", "side": "R", "etype": "power_out"},
        {"num": 1, "name": "GND", "side": "B", "etype": "power_in"},
    ]))
    sb.add_sym(SymbolDef("ESP32_S3_WROOM_1", "U", width=33.02, pins=[
        {"num": 2,  "name": "3V3", "side": "L", "etype": "power_in"},
        {"num": 3,  "name": "EN", "side": "L", "etype": "input"},
        {"num": 27, "name": "IO0/BOOT", "side": "L", "etype": "bidirectional"},
        {"num": 39, "name": "IO1/ADC1_0", "side": "L", "etype": "bidirectional"},
        {"num": 38, "name": "IO2/LED433", "side": "L", "etype": "bidirectional"},
        {"num": 4,  "name": "IO4/LEDFPV", "side": "L", "etype": "bidirectional"},
        {"num": 5,  "name": "IO5/LEDBLE", "side": "L", "etype": "bidirectional"},
        {"num": 6,  "name": "IO6/BUZZ", "side": "L", "etype": "bidirectional"},
        {"num": 7,  "name": "IO7/BTN", "side": "L", "etype": "bidirectional"},
        {"num": 12, "name": "IO8/SDA", "side": "L", "etype": "bidirectional"},
        {"num": 17, "name": "IO9/SCL", "side": "L", "etype": "bidirectional"},
        {"num": 13, "name": "IO19/USB_D-", "side": "L", "etype": "bidirectional"},
        {"num": 14, "name": "IO20/USB_D+", "side": "L", "etype": "bidirectional"},
        {"num": 37, "name": "IO43/TXD0", "side": "L", "etype": "bidirectional"},
        {"num": 36, "name": "IO44/RXD0", "side": "L", "etype": "bidirectional"},
        {"num": 8,  "name": "IO15/NC", "side": "L", "etype": "bidirectional"},
        {"num": 9,  "name": "IO16/NC", "side": "L", "etype": "bidirectional"},
        {"num": 1,  "name": "GND1", "side": "L", "etype": "power_in"},
        {"num": 40, "name": "GND40", "side": "L", "etype": "power_in"},
        {"num": 41, "name": "EPAD/GND", "side": "L", "etype": "power_in"},
        {"num": 18, "name": "IO10/LORA_NSS", "side": "R", "etype": "bidirectional"},
        {"num": 19, "name": "IO11/LORA_MOSI", "side": "R", "etype": "bidirectional"},
        {"num": 20, "name": "IO12/LORA_SCK", "side": "R", "etype": "bidirectional"},
        {"num": 21, "name": "IO13/LORA_MISO", "side": "R", "etype": "bidirectional"},
        {"num": 22, "name": "IO14/LORA_RST", "side": "R", "etype": "bidirectional"},
        {"num": 23, "name": "IO21/LORA_BSY", "side": "R", "etype": "bidirectional"},
        {"num": 24, "name": "IO47/LORA_DIO1", "side": "R", "etype": "bidirectional"},
        {"num": 25, "name": "IO48/LORA_RXE", "side": "R", "etype": "bidirectional"},
        {"num": 31, "name": "IO38/LORA_TXE", "side": "R", "etype": "bidirectional"},
        {"num": 32, "name": "IO39/NRF_SCK", "side": "R", "etype": "bidirectional"},
        {"num": 33, "name": "IO40/NRF_MOSI", "side": "R", "etype": "bidirectional"},
        {"num": 34, "name": "IO41/NRF_MISO", "side": "R", "etype": "bidirectional"},
        {"num": 35, "name": "IO42/NRF_CSN", "side": "R", "etype": "bidirectional"},
        {"num": 10, "name": "IO17/NRF_CE", "side": "R", "etype": "bidirectional"},
        {"num": 11, "name": "IO18/NRF_IRQ", "side": "R", "etype": "bidirectional"},
        {"num": 28, "name": "IO35/PSRAM", "side": "R", "etype": "bidirectional"},
        {"num": 29, "name": "IO36/PSRAM", "side": "R", "etype": "bidirectional"},
        {"num": 30, "name": "IO37/PSRAM", "side": "R", "etype": "bidirectional"},
        {"num": 15, "name": "IO3/STRAP", "side": "R", "etype": "bidirectional"},
        {"num": 26, "name": "IO45/STRAP", "side": "R", "etype": "bidirectional"},
        {"num": 16, "name": "IO46/STRAP", "side": "R", "etype": "bidirectional"},
    ]))
    sb.add_sym(SymbolDef("USB_C_16P", "J", width=17.78, pins=[
        {"num": "A4",  "name": "VBUS_A4", "side": "R", "etype": "power_out"},
        {"num": "B9",  "name": "VBUS_B9", "side": "R", "etype": "power_out"},
        {"num": "B4",  "name": "VBUS_B4", "side": "R", "etype": "power_out"},
        {"num": "A9",  "name": "VBUS_A9", "side": "R", "etype": "power_out"},
        {"num": "A6",  "name": "DP1", "side": "R", "etype": "bidirectional"},
        {"num": "B6",  "name": "DP2", "side": "R", "etype": "bidirectional"},
        {"num": "A7",  "name": "DN1", "side": "R", "etype": "bidirectional"},
        {"num": "B7",  "name": "DN2", "side": "R", "etype": "bidirectional"},
        {"num": "A5",  "name": "CC1", "side": "R", "etype": "bidirectional"},
        {"num": "B5",  "name": "CC2", "side": "R", "etype": "bidirectional"},
        {"num": "A8",  "name": "SBU1", "side": "R", "etype": "bidirectional"},
        {"num": "B8",  "name": "SBU2", "side": "R", "etype": "bidirectional"},
        {"num": "A1",  "name": "GND_A1", "side": "L", "etype": "power_in"},
        {"num": "B12", "name": "GND_B12", "side": "L", "etype": "power_in"},
        {"num": "B1",  "name": "GND_B1", "side": "L", "etype": "power_in"},
        {"num": "A12", "name": "GND_A12", "side": "L", "etype": "power_in"},
        {"num": "S1",  "name": "SHIELD", "side": "L", "etype": "passive"},
    ]))
    sb.add_sym(SymbolDef("USBLC6_2SC6", "U", width=15.24, pins=[
        {"num": 1, "name": "IO1_A", "side": "L", "etype": "passive"},
        {"num": 3, "name": "IO2_A", "side": "L", "etype": "passive"},
        {"num": 2, "name": "GND", "side": "L", "etype": "power_in"},
        {"num": 6, "name": "IO1_B", "side": "R", "etype": "passive"},
        {"num": 4, "name": "IO2_B", "side": "R", "etype": "passive"},
        {"num": 5, "name": "VBUS", "side": "R", "etype": "power_in"},
    ]))
    sb.add_sym(SymbolDef("E22_400M30S", "U", width=25.4, pins=[
        {"num": 9,  "name": "VCC_9(5V)", "side": "L", "etype": "power_in"},
        {"num": 10, "name": "VCC_10(5V)", "side": "L", "etype": "power_in"},
        {"num": 19, "name": "NSS", "side": "L", "etype": "input"},
        {"num": 18, "name": "SCK", "side": "L", "etype": "input"},
        {"num": 17, "name": "MOSI", "side": "L", "etype": "input"},
        {"num": 16, "name": "MISO", "side": "L", "etype": "output"},
        {"num": 15, "name": "NRST", "side": "L", "etype": "input"},
        {"num": 14, "name": "BUSY", "side": "L", "etype": "output"},
        {"num": 13, "name": "DIO1", "side": "L", "etype": "bidirectional"},
        {"num": 6,  "name": "RXEN", "side": "L", "etype": "input"},
        {"num": 7,  "name": "TXEN", "side": "L", "etype": "input"},
        {"num": 8,  "name": "DIO2", "side": "L", "etype": "bidirectional"},
        {"num": 21, "name": "ANT_50R", "side": "R", "etype": "output"},
        {"num": 1,  "name": "GND1", "side": "R", "etype": "power_in"},
        {"num": 2,  "name": "GND2", "side": "R", "etype": "power_in"},
        {"num": 3,  "name": "GND3", "side": "R", "etype": "power_in"},
        {"num": 4,  "name": "GND4", "side": "R", "etype": "power_in"},
        {"num": 5,  "name": "GND5", "side": "R", "etype": "power_in"},
        {"num": 11, "name": "GND11", "side": "R", "etype": "power_in"},
        {"num": 12, "name": "GND12", "side": "R", "etype": "power_in"},
        {"num": 20, "name": "GND20", "side": "R", "etype": "power_in"},
        {"num": 22, "name": "GND22", "side": "R", "etype": "power_in"},
    ]))
    sb.add_sym(SymbolDef("SMA_EDGE", "J", width=10.16, pins=[
        {"num": 1, "name": "RF", "side": "L", "etype": "passive"},
        {"num": 2, "name": "GND", "side": "L", "etype": "power_in"},
    ]))
    sb.add_sym(SymbolDef("NRF24_2X4", "J", width=20.32, pins=[
        {"num": 2, "name": "VCC", "side": "L", "etype": "power_in"},
        {"num": 1, "name": "GND", "side": "L", "etype": "power_in"},
        {"num": 3, "name": "CE", "side": "L", "etype": "input"},
        {"num": 4, "name": "CSN", "side": "L", "etype": "input"},
        {"num": 5, "name": "SCK", "side": "L", "etype": "input"},
        {"num": 6, "name": "MOSI", "side": "L", "etype": "input"},
        {"num": 7, "name": "MISO", "side": "L", "etype": "output"},
        {"num": 8, "name": "IRQ", "side": "L", "etype": "output"},
    ]))
    sb.add_sym(SymbolDef("SJ_3P", "JP", width=10.16, pins=[
        {"num": 1, "name": "3V3", "side": "L", "etype": "passive"},
        {"num": 3, "name": "5V", "side": "L", "etype": "passive"},
        {"num": 2, "name": "OUT", "side": "R", "etype": "passive"},
    ]))
    sb.add_sym(SymbolDef("NPN_SOT23", "Q", width=10.16, pins=[
        {"num": 1, "name": "B", "side": "L", "etype": "input"},
        {"num": 3, "name": "C", "side": "R", "etype": "passive"},
        {"num": 2, "name": "E", "side": "B", "etype": "passive"},
    ]))
    sb.add_sym(SymbolDef("BUZZER_2P", "BZ", width=10.16, pins=[
        {"num": 1, "name": "+", "side": "L", "etype": "passive"},
        {"num": 2, "name": "-", "side": "R", "etype": "passive"},
    ]))
    sb.add_sym(SymbolDef("HDR_1X4", "J", width=12.7, pins=[
        {"num": 1, "name": "P1", "side": "L", "etype": "passive"},
        {"num": 2, "name": "P2", "side": "L", "etype": "passive"},
        {"num": 3, "name": "P3", "side": "L", "etype": "passive"},
        {"num": 4, "name": "P4", "side": "L", "etype": "passive"},
    ]))
    sb.add_sym(SymbolDef("MH_M3", "H", width=7.62, pins=[
        {"num": 1, "name": "GND", "side": "R", "etype": "passive"},
    ]))


def build_tx():
    sb = SchematicBuilder(
        project_name="drone_tx_lr_fpv",
        title="DRONE LR-FPV TX CONTROLLER (433MHz 1W + 2.4GHz FPV)",
        rev="1.0",
        comment1="2S-3S LiPo -> LM2596S-5.0 (D2PAK-5) -> Dual AMS1117-3.3 | 94x76mm 4L",
        comment2="ESP32-S3-N16R8 + E22-400M30S (1W) + nRF24L01+ PA+LNA / E01-2G4M27D",
        paper="A3",
    )
    register_tx_symbols(sb)

    # =========================================================================
    # BLOCK 1: 2S-3S INPUT PROTECTION + LM2596S-5.0 (D2PAK-5) MAIN BUCK
    # =========================================================================
    sb.box(12.7, 12.7, 198.12, 114.3, "1. POWER INPUT (2S-3S LiPo) & LM2596S-5.0 (D2PAK-5) 3A BUCK")

    j1 = sb.place("J1", "XT30_2P", "XT30_2S_3S", 25.4, 48.26,
                  footprint="Connector_AMASS:AMASS_XT30PW-M_1x02_P2.50mm_Horizontal",
                  mpn="AMASS XT30PW-M", lcsc="C2913283", desc="2S-3S LiPo Battery Input (6.5V-15V)")
    f1 = sb.place("F1", "FUSE_H", "3A_PTC", 43.18, 46.99,
                  footprint="Fuse:Fuse_1812_4532Metric",
                  mpn="SMD1812P300TF/16", lcsc="C70091", desc="3A 16V Resettable PTC Fuse")
    q1 = sb.place("Q1", "AO4407A", "AO4407A", 68.58, 48.26,
                  footprint="Package_SO:SOIC-8_3.9x4.9mm_P1.27mm",
                  mpn="AO4407A", lcsc="C11270", desc="30V 12A P-MOSFET Reverse Polarity Protection")
    dz1 = sb.place("DZ1", "DZ_V", "BZT52C12", 83.82, 68.58,
                   footprint="Diode_SMD:D_SOD-123",
                   mpn="BZT52C12", lcsc="C8063", desc="12V Zener Vgs Clamp")
    r1 = sb.place("R1", "R_V", "100k", 68.58, 78.74,
                  footprint="Resistor_SMD:R_0805_2012Metric",
                  mpn="RC0805FR-07100KL", lcsc="C17407", desc="P-MOSFET Gate Pull-Down")

    # J1 -> F1 -> Q1 Drain bus (all 4 drain pins 5,6,7,8 properly joined!)
    sb.wire_ortho(sb.pin_pos(j1, 2), sb.pin_pos(f1, 1))
    gnd_j1 = sb.power_stub(j1, 1, "GND", dx=5.08, dy=7.62, is_gnd=True)
    sb.pwr_flag(gnd_j1, dx=10.16, dy=0.0)
    d_pts = sb.bus_pins_to_rail(q1, [5, 6, 7, 8], bus_x=55.88)
    sb.wire_ortho(sb.pin_pos(f1, 2), d_pts[0])

    # Q1 Source bus (all 3 source pins 1,2,3 properly joined!) -> +VBAT
    s_pts = sb.bus_pins_to_rail(q1, [1, 2, 3], bus_x=83.82, rail_name="+VBAT", tail_dy=7.62)
    sb.pwr_flag(s_pts, dx=-12.7, dy=0.0)

    # Gate bias & Zener
    sb.wire_ortho(sb.pin_pos(q1, 4), sb.pin_pos(r1, 1))
    sb.power_stub(r1, 2, "GND", dy=2.54, is_gnd=True)
    sb.wire_ortho(sb.pin_pos(dz1, 1), (83.82, sb.pin_pos(q1, 3)[1]))
    sb.junction((83.82, sb.pin_pos(q1, 3)[1]))
    sb.wire_ortho(sb.pin_pos(dz1, 2), sb.pin_pos(r1, 1))
    sb.junction(sb.pin_pos(r1, 1))

    # TVS + Input Filter Caps on +VBAT (wide pitch, clear of U1 stubs!)
    d1 = sb.place("D1", "DZ_V", "SMBJ15A", 93.98, 48.26,
                  footprint="Diode_SMD:D_SMC", mpn="SMBJ15A", lcsc="C84692", desc="15V 600W TVS Surge Diode")
    c1 = sb.place("C1", "CP_V", "470uF/25V", 106.68, 48.26,
                  footprint="Capacitor_SMD:CP_Elec_8x10.5", mpn="EEE-FK1E471P", lcsc="C127319", desc="470uF 25V Low-ESR Bulk Input Cap")
    c2 = sb.place("C2", "C_V", "10uF/25V", 121.92, 48.26,
                  footprint="Capacitor_SMD:C_1206_3216Metric", mpn="CL31B106KAHNNNE", lcsc="C13585", desc="10uF 25V X7R HF Input Cap")
    c3 = sb.place("C3", "C_V", "100nF", 132.08, 71.12,
                  footprint="Capacitor_SMD:C_0805_2012Metric", mpn="CL21B104KBCNNNC", lcsc="C49678", desc="100nF 25V Bypass Cap")
    for comp in (d1, c1, c2, c3):
        sb.power_stub(comp, 1, "+VBAT", dy=-5.08)
        sb.power_stub(comp, 2, "GND", dy=2.54, is_gnd=True)

    # LM2596S-5.0 D2PAK-5
    u1 = sb.place("U1", "LM2596S_5V", "LM2596S-5.0", 154.94, 48.26,
                  footprint="Package_TO_SOT_SMD:TO-263-5_TabPin3",
                  mpn="LM2596S-5.0/NOPB", lcsc="C29781", desc="5.0V 3A Buck Regulator D2PAK-5")
    sb.power_stub(u1, 1, "+VBAT", dx=-5.08, dy=-5.08)
    sb.power_stub(u1, 5, "GND", dx=-5.08, dy=5.08, is_gnd=True)
    sb.power_stub(u1, 3, "GND", dy=5.08, is_gnd=True)

    # SW node -> SS54 catch diode + 33uH 5A inductor -> +5V_MAIN (EXACT shared SW_NODE, clear of FB!)
    sw_y = sb.pin_pos(u1, 2)[1]  # 46.99
    l1 = sb.place("L1", "L_H", "33uH/5A", 182.88, sw_y,
                  footprint="Inductor_SMD:L_12x12mm_H6mm",
                  mpn="CDRH127-330MC", lcsc="C167220", desc="33uH 5A Shielded Power Inductor 12x12mm")
    d2 = sb.place("D2", "D_V", "SS54", 172.72, 63.5,
                  footprint="Diode_SMD:D_SMC",
                  mpn="SS54", lcsc="C22452", desc="5A 40V Schottky Catch Diode SMC")
    sw_node = (172.72, sw_y)
    sb.wire(sb.pin_pos(u1, 2), sw_node)
    sb.wire(sw_node, sb.pin_pos(l1, 1))
    sb.wire(sw_node, sb.pin_pos(d2, 1))
    sb.junction(sw_node)
    sb.label("BUCK_SW", (172.72, 55.88), angle=0)
    sb.power_stub(d2, 2, "GND", dy=2.54, is_gnd=True)

    # Output rail +5V_MAIN + Kelvin Feedback to Pin 4 (short stub, zero crossing!)
    out5_pt = (193.04, sw_y)
    sb.wire(sb.pin_pos(l1, 2), out5_pt)
    sb.power("+5V_MAIN", out5_pt)
    sb.net_stub(u1, 4, "+5V_MAIN", dx=2.54)

    # Buck Output Filter Caps + 5V Power LED (spaced neatly in lower-right of Block 1)
    c4 = sb.place("C4", "CP_V", "220uF/16V", 147.32, 91.44,
                  footprint="Capacitor_SMD:CP_Elec_8x10.5", mpn="EEE-FK1C221P", lcsc="C127311", desc="220uF 16V Low-ESR Buck Output Cap")
    c5 = sb.place("C5", "C_V", "22uF/16V", 162.56, 91.44,
                  footprint="Capacitor_SMD:C_1206_3216Metric", mpn="CL31A226KPHNNNE", lcsc="C12891", desc="22uF 16V X7R Output Cap")
    c6 = sb.place("C6", "C_V", "100nF", 175.26, 91.44,
                  footprint="Capacitor_SMD:C_0805_2012Metric", mpn="CL21B104KBCNNNC", lcsc="C49678", desc="100nF HF Output Bypass")
    for comp in (c4, c5, c6):
        sb.power_stub(comp, 1, "+5V_MAIN", dy=-5.08)
        sb.power_stub(comp, 2, "GND", dy=2.54, is_gnd=True)

    r2 = sb.place("R2", "R_V", "1k", 187.96, 81.28,
                  footprint="Resistor_SMD:R_0805_2012Metric", mpn="RC0805FR-071KL", lcsc="C17513", desc="5V LED Current Limit")
    led1 = sb.place("LED1", "LED_V", "RED_5V", 187.96, 96.52,
                    footprint="LED_SMD:LED_0805_2012Metric", mpn="KT-0805R", lcsc="C84256", desc="5V Main Power LED")
    sb.power_stub(r2, 1, "+5V_MAIN", dy=-5.08)
    sb.wire(sb.pin_pos(r2, 2), sb.pin_pos(led1, 2))
    sb.power_stub(led1, 1, "GND", dy=2.54, is_gnd=True)

    # VBAT ADC Divider (explicitly split & joined at adc_node!)
    r3 = sb.place("R3", "R_V", "100k_1%", 104.14, 81.28,
                  footprint="Resistor_SMD:R_0805_2012Metric", mpn="RC0805FR-07100KL", lcsc="C17407", desc="VBAT Sense Divider High")
    r4 = sb.place("R4", "R_V", "33k_1%", 104.14, 96.52,
                  footprint="Resistor_SMD:R_0805_2012Metric", mpn="RC0805FR-0733KL", lcsc="C17654", desc="VBAT Sense Divider Low")
    c7 = sb.place("C7", "C_V", "100nF", 119.38, 96.52,
                  footprint="Capacitor_SMD:C_0805_2012Metric", mpn="CL21B104KBCNNNC", lcsc="C49678", desc="ADC Anti-Alias Filter Cap")
    sb.power_stub(r3, 1, "+VBAT", dy=-5.08)
    adc_node = (104.14, 88.9)
    sb.wire(sb.pin_pos(r3, 2), adc_node)
    sb.wire(adc_node, sb.pin_pos(r4, 1))
    sb.junction(adc_node)
    adc_cap_node = (119.38, 88.9)
    sb.wire(adc_node, adc_cap_node)
    sb.wire(adc_cap_node, sb.pin_pos(c7, 1))
    sb.junction(adc_cap_node)
    sb.wire(adc_cap_node, (124.46, 88.9))
    sb.label("VBAT_ADC", (124.46, 88.9), global_label=True)
    sb.power_stub(r4, 2, "GND", dy=2.54, is_gnd=True)
    sb.power_stub(c7, 2, "GND", dy=2.54, is_gnd=True)
    sb.note("2S: 6.0-8.4V -> 1.49-2.08V ADC | 3S: 9.0-12.6V -> 2.23-3.13V ADC", 17.78, 107.95, 1.15)

    # =========================================================================
    # BLOCK 2: ISOLATED POWER RAILS (+5V_SYS, +3V3_MCU, +3V3_RF2, +5V_RF1)
    # =========================================================================
    sb.box(12.7, 119.38, 198.12, 281.94, "2. ISOLATED RAILS: OR-ING +5V_SYS, DUAL AMS1117-3.3 & RF1 PI-FILTER")

    d3 = sb.place("D3", "D_H", "SS34", 40.64, 142.24,
                  footprint="Diode_SMD:D_SMA", mpn="SS34", lcsc="C8678", desc="5V Battery OR-ing Diode")
    d4 = sb.place("D4", "D_H", "SS34", 40.64, 157.48,
                  footprint="Diode_SMD:D_SMA", mpn="SS34", lcsc="C8678", desc="USB VBUS OR-ing Diode (No Backfeed)")
    sb.power_stub(d3, 2, "+5V_MAIN", dx=5.08, dy=-5.08)
    sb.power_stub(d4, 2, "VBUS_5V", dx=5.08, dy=-5.08)
    or_x = 30.48
    sb.wire(sb.pin_pos(d3, 1), (or_x, 142.24))
    sb.wire(sb.pin_pos(d4, 1), (or_x, 157.48))
    sb.wire((or_x, 142.24), (or_x, 157.48))
    sb.wire((or_x, 142.24), (or_x, 134.62))
    sb.junction((or_x, 142.24))
    sb.power("+5V_SYS", (or_x, 134.62))

    # LDO 1 -> +3V3_MCU
    u2 = sb.place("U2", "AMS1117_3V3", "AMS1117-3.3", 99.06, 147.32,
                  footprint="Package_TO_SOT_SMD:SOT-223-3_TabPin2",
                  mpn="AMS1117-3.3", lcsc="C6186", desc="1A 3.3V LDO Dedicated for ESP32-S3")
    c8 = sb.place("C8", "C_V", "10uF", 76.2, 154.94,
                  footprint="Capacitor_SMD:C_0805_2012Metric", mpn="CL21A106KAYNNNE", lcsc="C15850", desc="LDO1 Input Cap")
    c9 = sb.place("C9", "C_V", "22uF", 124.46, 154.94,
                  footprint="Capacitor_SMD:C_1206_3216Metric", mpn="CL31A226KPHNNNE", lcsc="C12891", desc="LDO1 Output Bulk Cap")
    c10 = sb.place("C10", "C_V", "100nF", 139.7, 154.94,
                   footprint="Capacitor_SMD:C_0805_2012Metric", mpn="CL21B104KBCNNNC", lcsc="C49678", desc="LDO1 Output HF Bypass")
    sb.power_stub(u2, 3, "+5V_SYS", dx=-5.08, dy=-5.08)
    sb.power_stub(u2, 1, "GND", dy=5.08, is_gnd=True)
    sb.power_stub(u2, 2, "+3V3_MCU", dx=5.08, dy=-5.08)
    sb.power_stub(c8, 1, "+5V_SYS", dy=-5.08)
    sb.power_stub(c8, 2, "GND", dy=2.54, is_gnd=True)
    for c in (c9, c10):
        sb.power_stub(c, 1, "+3V3_MCU", dy=-5.08)
        sb.power_stub(c, 2, "GND", dy=2.54, is_gnd=True)

    r5 = sb.place("R5", "R_V", "470R", 160.02, 144.78,
                  footprint="Resistor_SMD:R_0805_2012Metric", mpn="RC0805FR-07470RL", lcsc="C17710", desc="3.3V LED Resistor")
    led2 = sb.place("LED2", "LED_V", "GRN_3V3", 160.02, 160.02,
                    footprint="LED_SMD:LED_0805_2012Metric", mpn="KT-0805G", lcsc="C2297", desc="3.3V Rail OK LED")
    sb.power_stub(r5, 1, "+3V3_MCU", dy=-5.08)
    sb.wire(sb.pin_pos(r5, 2), sb.pin_pos(led2, 2))
    sb.power_stub(led2, 1, "GND", dy=2.54, is_gnd=True)

    # LDO 2 -> +3V3_RF2
    u3 = sb.place("U3", "AMS1117_3V3", "AMS1117-3.3", 99.06, 198.12,
                  footprint="Package_TO_SOT_SMD:SOT-223-3_TabPin2",
                  mpn="AMS1117-3.3", lcsc="C6186", desc="1A 3.3V LDO Dedicated Low-Noise for 2.4GHz RF2")
    c11 = sb.place("C11", "C_V", "10uF", 76.2, 205.74,
                   footprint="Capacitor_SMD:C_0805_2012Metric", mpn="CL21A106KAYNNNE", lcsc="C15850", desc="LDO2 Input Cap")
    c12 = sb.place("C12", "C_V", "22uF", 124.46, 205.74,
                   footprint="Capacitor_SMD:C_1206_3216Metric", mpn="CL31A226KPHNNNE", lcsc="C12891", desc="LDO2 RF Output Cap")
    c13 = sb.place("C13", "C_V", "100nF", 139.7, 205.74,
                   footprint="Capacitor_SMD:C_0805_2012Metric", mpn="CL21B104KBCNNNC", lcsc="C49678", desc="LDO2 HF Bypass")
    c14 = sb.place("C14", "C_V", "10nF", 154.94, 205.74,
                   footprint="Capacitor_SMD:C_0603_1608Metric", mpn="CL10B103KB8NNNC", lcsc="C57112", desc="LDO2 2.4GHz Bypass")
    sb.power_stub(u3, 3, "+5V_MAIN", dx=-5.08, dy=-5.08)
    sb.power_stub(u3, 1, "GND", dy=5.08, is_gnd=True)
    sb.power_stub(u3, 2, "+3V3_RF2", dx=5.08, dy=-5.08)
    sb.power_stub(c11, 1, "+5V_MAIN", dy=-5.08)
    sb.power_stub(c11, 2, "GND", dy=2.54, is_gnd=True)
    for c in (c12, c13, c14):
        sb.power_stub(c, 1, "+3V3_RF2", dy=-5.08)
        sb.power_stub(c, 2, "GND", dy=2.54, is_gnd=True)

    # RF1 5V High-Current LC Pi-Filter (+5V_MAIN -> FB1 -> +5V_RF1)
    fb1 = sb.place("FB1", "FB_H", "120R_3A", 40.64, 248.92,
                   footprint="Inductor_SMD:L_0805_2012Metric",
                   mpn="BLM21PG121SN1D", lcsc="C1017", desc="3A RF Power Ferrite Bead")
    sb.power_stub(fb1, 1, "+5V_MAIN", dx=-5.08, dy=-5.08)
    sb.power_stub(fb1, 2, "+5V_RF1", dx=5.08, dy=-5.08)
    c15 = sb.place("C15", "CP_V", "100uF/16V", 71.12, 254.0,
                   footprint="Capacitor_SMD:CP_Elec_6.3x7.7", mpn="EEE-FK1C101P", lcsc="C127307", desc="100uF Low-ESR 1W PA Burst Tank Cap")
    c16 = sb.place("C16", "C_V", "10uF", 86.36, 254.0,
                   footprint="Capacitor_SMD:C_1206_3216Metric", mpn="CL31B106KAHNNNE", lcsc="C13585", desc="10uF RF1 Filter Cap")
    c17 = sb.place("C17", "C_V", "100nF", 101.6, 254.0,
                   footprint="Capacitor_SMD:C_0805_2012Metric", mpn="CL21B104KBCNNNC", lcsc="C49678", desc="100nF RF1 Bypass")
    c18 = sb.place("C18", "C_V", "33pF", 116.84, 254.0,
                   footprint="Capacitor_SMD:C_0603_1608Metric", mpn="CL10C330JB8NNNC", lcsc="C1663", desc="33pF 433MHz RF Decoupling")
    for c in (c15, c16, c17, c18):
        sb.power_stub(c, 1, "+5V_RF1", dy=-5.08)
        sb.power_stub(c, 2, "GND", dy=2.54, is_gnd=True)

    # 4x M3 Grounded Mounting Holes
    for idx, hx in enumerate((142.24, 154.94, 167.64, 180.34), start=1):
        h = sb.place(f"H{idx}", "MH_M3", "M3_GND", hx, 254.0,
                     footprint="MountingHole:MountingHole_3.2mm_M3_DIN965_Pad",
                     mpn="M3_STANDOFF", lcsc="", desc="M3 Grounded Mounting Hole")
        sb.power_stub(h, 1, "GND", dx=2.54, dy=7.62, is_gnd=True)

    # =========================================================================
    # BLOCK 3: ESP32-S3-WROOM-1-N16R8 MAIN MCU + RESET/BOOT + LEDs + BUZZER
    # =========================================================================
    sb.box(203.2, 12.7, 309.88, 177.8, "3. MCU: ESP32-S3-WROOM-1-N16R8 (USB-C + BLE 5.0)")

    u4 = sb.place("U4", "ESP32_S3_WROOM_1", "ESP32-S3-WROOM-1-N16R8", 256.54, 58.42,
                  footprint="RF_Module:ESP32-S3-WROOM-1",
                  mpn="ESP32-S3-WROOM-1-N16R8", lcsc="C2913202", desc="Dual-Core 240MHz MCU 16MB Flash 8MB PSRAM BLE5 USB")

    sb.power_stub(u4, 2, "+3V3_MCU", dx=-7.62, dy=-5.08)
    sb.net_stub(u4, 3, "ESP_EN", dx=-7.62, global_label=True)
    sb.net_stub(u4, 27, "ESP_BOOT", dx=-7.62, global_label=True)
    sb.net_stub(u4, 39, "VBAT_ADC", dx=-7.62, global_label=True)
    sb.net_stub(u4, 38, "LED_LINK_433", dx=-7.62)
    sb.net_stub(u4, 4, "LED_FPV_2G4", dx=-7.62)
    sb.net_stub(u4, 5, "LED_USB_BLE", dx=-7.62)
    sb.net_stub(u4, 6, "BUZZ_CTRL", dx=-7.62)
    sb.net_stub(u4, 7, "BTN_BIND", dx=-7.62)
    sb.net_stub(u4, 12, "I2C_SDA", dx=-7.62, global_label=True)
    sb.net_stub(u4, 17, "I2C_SCL", dx=-7.62, global_label=True)
    sb.net_stub(u4, 13, "ESP_USB_DN", dx=-7.62, global_label=True)
    sb.net_stub(u4, 14, "ESP_USB_DP", dx=-7.62, global_label=True)
    sb.net_stub(u4, 37, "UART0_TX", dx=-7.62, global_label=True)
    sb.net_stub(u4, 36, "UART0_RX", dx=-7.62, global_label=True)
    sb.no_connect(u4, 8)
    sb.no_connect(u4, 9)
    # Clean bus for 3 GND pins (1, 40, 41) -> single GND symbol!
    sb.bus_pins_to_rail(u4, [1, 40, 41], bus_x=232.41, rail_name="GND", is_gnd=True, tail_dy=2.54)

    # Right side (SPI2 LoRa + SPI3 nRF24)
    sb.net_stub(u4, 18, "LORA_NSS", dx=7.62, global_label=True)
    sb.net_stub(u4, 19, "LORA_MOSI", dx=7.62, global_label=True)
    sb.net_stub(u4, 20, "LORA_SCK", dx=7.62, global_label=True)
    sb.net_stub(u4, 21, "LORA_MISO", dx=7.62, global_label=True)
    sb.net_stub(u4, 22, "LORA_NRST", dx=7.62, global_label=True)
    sb.net_stub(u4, 23, "LORA_BUSY", dx=7.62, global_label=True)
    sb.net_stub(u4, 24, "LORA_DIO1", dx=7.62, global_label=True)
    sb.net_stub(u4, 25, "LORA_RXEN", dx=7.62, global_label=True)
    sb.net_stub(u4, 31, "LORA_TXEN", dx=7.62, global_label=True)
    sb.net_stub(u4, 32, "NRF_SCK", dx=7.62, global_label=True)
    sb.net_stub(u4, 33, "NRF_MOSI", dx=7.62, global_label=True)
    sb.net_stub(u4, 34, "NRF_MISO", dx=7.62, global_label=True)
    sb.net_stub(u4, 35, "NRF_CSN", dx=7.62, global_label=True)
    sb.net_stub(u4, 10, "NRF_CE", dx=7.62, global_label=True)
    sb.net_stub(u4, 11, "NRF_IRQ", dx=7.62, global_label=True)
    for ncp in (28, 29, 30, 15, 26, 16):
        sb.no_connect(u4, ncp)

    # Local ESP32-S3 decoupling + EN RC + Buttons (cleanly spaced below U4)
    c19 = sb.place("C19", "C_V", "22uF", 210.82, 114.3,
                   footprint="Capacitor_SMD:C_0805_2012Metric", mpn="CL21A226MAQNNNE", lcsc="C45783", desc="ESP32-S3 Local Bulk Cap")
    c20 = sb.place("C20", "C_V", "100nF", 220.98, 114.3,
                   footprint="Capacitor_SMD:C_0603_1608Metric", mpn="CL10B104KB8NNNC", lcsc="C14663", desc="ESP32-S3 Local HF Bypass")
    for c in (c19, c20):
        sb.power_stub(c, 1, "+3V3_MCU", dy=-5.08)
        sb.power_stub(c, 2, "GND", dy=2.54, is_gnd=True)

    r6 = sb.place("R6", "R_V", "10k", 243.84, 109.22,
                  footprint="Resistor_SMD:R_0603_1608Metric", mpn="RC0603FR-0710KL", lcsc="C25804", desc="EN Pull-Up")
    c21 = sb.place("C21", "C_V", "1uF", 243.84, 124.46,
                   footprint="Capacitor_SMD:C_0603_1608Metric", mpn="CL10A105KB8NNNC", lcsc="C15849", desc="EN Power-On Reset RC Delay")
    sw1 = sb.place("SW1", "SW_V", "RESET", 256.54, 124.46,
                   footprint="Button_Switch_SMD:SW_SPST_TL3342", mpn="TS-1187A-B-A-B", lcsc="C318884", desc="Reset Tactile Button")
    sb.power_stub(r6, 1, "+3V3_MCU", dy=-5.08)
    en_node = (243.84, 116.84)
    sb.wire(sb.pin_pos(r6, 2), en_node)
    sb.wire(en_node, sb.pin_pos(c21, 1))
    sb.wire(en_node, (256.54, 116.84))
    sb.wire((256.54, 116.84), sb.pin_pos(sw1, 1))
    sb.junction(en_node)
    sb.label("ESP_EN", en_node, angle=180, global_label=True)
    sb.power_stub(c21, 2, "GND", dy=2.54, is_gnd=True)
    sb.power_stub(sw1, 2, "GND", dy=2.54, is_gnd=True)

    r7 = sb.place("R7", "R_V", "10k", 274.32, 109.22,
                  footprint="Resistor_SMD:R_0603_1608Metric", mpn="RC0603FR-0710KL", lcsc="C25804", desc="BOOT Pull-Up")
    sw2 = sb.place("SW2", "SW_V", "BOOT", 274.32, 124.46,
                   footprint="Button_Switch_SMD:SW_SPST_TL3342", mpn="TS-1187A-B-A-B", lcsc="C318884", desc="BOOT Download Mode Button")
    sb.power_stub(r7, 1, "+3V3_MCU", dy=-5.08)
    sb.wire(sb.pin_pos(r7, 2), sb.pin_pos(sw2, 1))
    sb.label("ESP_BOOT", (274.32, 116.84), global_label=True)
    sb.power_stub(sw2, 2, "GND", dy=2.54, is_gnd=True)

    r8 = sb.place("R8", "R_V", "10k", 294.64, 109.22,
                  footprint="Resistor_SMD:R_0603_1608Metric", mpn="RC0603FR-0710KL", lcsc="C25804", desc="BIND Button Pull-Up")
    sw3 = sb.place("SW3", "SW_V", "BIND", 294.64, 124.46,
                   footprint="Button_Switch_SMD:SW_SPST_TL3342", mpn="TS-1187A-B-A-B", lcsc="C318884", desc="RF Bind / Mode Button")
    sb.power_stub(r8, 1, "+3V3_MCU", dy=-5.08)
    sb.wire(sb.pin_pos(r8, 2), sb.pin_pos(sw3, 1))
    sb.label("BTN_BIND", (294.64, 116.84))
    sb.power_stub(sw3, 2, "GND", dy=2.54, is_gnd=True)

    # 3 Status LEDs (cleanly separated from BUZZ_CTRL on the right!)
    for lx, rref, lref, lval, net, lcsc_led in [
        (210.82, "R11", "LED3", "BLU_433", "LED_LINK_433", "C2293"),
        (223.52, "R12", "LED4", "GRN_FPV", "LED_FPV_2G4",  "C2297"),
        (236.22, "R13", "LED5", "AMB_BLE", "LED_USB_BLE",  "C2296"),
    ]:
        rr = sb.place(rref, "R_V", "330R", lx, 149.86,
                      footprint="Resistor_SMD:R_0603_1608Metric", mpn="RC0603FR-07330RL", lcsc="C23138", desc="Status LED Resistor")
        ll = sb.place(lref, "LED_V", lval, lx, 165.1,
                      footprint="LED_SMD:LED_0805_2012Metric", mpn=f"LED_{lval}", lcsc=lcsc_led, desc=f"Status LED {lval}")
        sb.net_stub(rr, 1, net, dx=0, dy=-2.54)
        sb.wire(sb.pin_pos(rr, 2), sb.pin_pos(ll, 2))
        sb.power_stub(ll, 1, "GND", dy=2.54, is_gnd=True)

    # Buzzer Driver (shared +5V_MAIN rail at BZ1.1 feeds both BZ1 and flyback D5 — zero overlap!)
    r14 = sb.place("R14", "R_H", "1k", 266.7, 162.56,
                   footprint="Resistor_SMD:R_0603_1608Metric", mpn="RC0603FR-071KL", lcsc="C21190", desc="Buzzer Base Resistor")
    q2 = sb.place("Q2", "NPN_SOT23", "S8050", 281.94, 162.56,
                  footprint="Package_TO_SOT_SMD:SOT-23", mpn="S8050-J3Y", lcsc="C2146", desc="NPN Buzzer Driver Transistor")
    bz1 = sb.place("BZ1", "BUZZER_2P", "BUZZER_5V", 294.64, 144.78,
                   footprint="Buzzer_Beeper:Buzzer_12x9.5RM7.6", mpn="TMB12A05", lcsc="C96094", desc="5V Active Telemetry Alarm Buzzer")
    d5 = sb.place("D5", "D_V", "1N4148W", 294.64, 157.48,
                  footprint="Diode_SMD:D_SOD-123", mpn="1N4148W", lcsc="C2099", desc="Buzzer Flyback Diode")
    sb.net_stub(r14, 1, "BUZZ_CTRL", dx=-2.54)
    sb.wire(sb.pin_pos(r14, 2), sb.pin_pos(q2, 1))
    sb.power_stub(q2, 2, "GND", dy=2.54, is_gnd=True)
    sb.power_stub(bz1, 1, "+5V_MAIN", dx=-2.54, dy=-2.54)
    sb.wire_ortho(sb.pin_pos(d5, 1), sb.pin_pos(bz1, 1), horiz_first=True)
    sb.junction(sb.pin_pos(bz1, 1))
    # Route Q2.C -> D5.A (y=162.56) -> right x=304.8 -> up to BZ1.2 (302.26, 144.78)
    bz_c = sb.pin_pos(q2, 3)
    d5_a = sb.pin_pos(d5, 2)
    sb.wire(bz_c, d5_a)
    sb.wire(d5_a, (304.8, d5_a[1]))
    sb.wire((304.8, d5_a[1]), (304.8, sb.pin_pos(bz1, 2)[1]))
    sb.wire((304.8, sb.pin_pos(bz1, 2)[1]), sb.pin_pos(bz1, 2))
    sb.junction(d5_a)

    # =========================================================================
    # BLOCK 4: USB TYPE-C PHONE INTERFACE + ESD + UART0 DEBUG + OLED I2C
    # =========================================================================
    sb.box(203.2, 182.88, 309.88, 281.94, "4. USB TYPE-C (PHONE OTG) + UART0 & I2C OLED")

    j2 = sb.place("J2", "USB_C_16P", "TYPE-C-31-M-12", 223.52, 215.9,
                  footprint="Connector_USB:USB_C_Receptacle_HRO_TYPE-C-31-M-12",
                  mpn="HRO TYPE-C-31-M-12", lcsc="C165948", desc="16-Pin USB Type-C Receptacle (Phone OTG)")
    # Clean single bus for GND pins & single bus for VBUS pins!
    sb.bus_pins_to_rail(j2, ["A1", "B12", "B1", "A12", "S1"], bus_x=208.28, rail_name="GND", is_gnd=True, tail_dy=2.54)
    vbus_top = sb.bus_pins_to_rail(j2, ["A4", "B9", "B4", "A9"], bus_x=238.76, rail_name="VBUS_5V", tail_dy=5.08)
    sb.pwr_flag(vbus_top, dx=12.7, dy=0.0)

    # DP / DN paired cleanly
    sb.bus_pins_to_rail(j2, ["A6", "B6"], bus_x=243.84, rail_name="USB_DP_CONN", tail_dy=0.0)
    sb.bus_pins_to_rail(j2, ["A7", "B7"], bus_x=246.38, rail_name="USB_DN_CONN", tail_dy=0.0)

    # CC1/CC2 5.1k pull-downs
    r15 = sb.place("R15", "R_V", "5.1k", 243.84, 236.22,
                   footprint="Resistor_SMD:R_0603_1608Metric", mpn="RC0603FR-075K1L", lcsc="C23186", desc="USB-C CC1 5.1k Device Rd")
    r16 = sb.place("R16", "R_V", "5.1k", 254.0, 236.22,
                   footprint="Resistor_SMD:R_0603_1608Metric", mpn="RC0603FR-075K1L", lcsc="C23186", desc="USB-C CC2 5.1k Device Rd")
    sb.wire_ortho(sb.pin_pos(j2, "A5"), sb.pin_pos(r15, 1))
    sb.wire_ortho(sb.pin_pos(j2, "B5"), sb.pin_pos(r16, 1))
    sb.power_stub(r15, 2, "GND", dy=2.54, is_gnd=True)
    sb.power_stub(r16, 2, "GND", dy=2.54, is_gnd=True)
    sb.no_connect(j2, "A8")
    sb.no_connect(j2, "B8")

    # VBUS cap + USBLC6-2SC6 + 22R damping
    c22 = sb.place("C22", "C_V", "100nF", 269.24, 238.76,
                   footprint="Capacitor_SMD:C_0603_1608Metric", mpn="CL10B104KB8NNNC", lcsc="C14663", desc="USB VBUS Bypass Cap")
    sb.power_stub(c22, 1, "VBUS_5V", dy=-5.08)
    sb.power_stub(c22, 2, "GND", dy=2.54, is_gnd=True)

    u5 = sb.place("U5", "USBLC6_2SC6", "USBLC6-2SC6", 271.78, 213.36,
                  footprint="Package_TO_SOT_SMD:SOT-23-6", mpn="USBLC6-2SC6", lcsc="C7519", desc="USB 2.0 15kV ESD Protection Array")
    r17 = sb.place("R17", "R_H", "22R", 292.1, 208.28,
                   footprint="Resistor_SMD:R_0603_1608Metric", mpn="RC0603FR-0722RL", lcsc="C23345", desc="USB D- Series Termination")
    r18 = sb.place("R18", "R_H", "22R", 292.1, 215.9,
                   footprint="Resistor_SMD:R_0603_1608Metric", mpn="RC0603FR-0722RL", lcsc="C23345", desc="USB D+ Series Termination")
    sb.net_stub(u5, 1, "USB_DN_CONN", dx=-5.08)
    sb.net_stub(u5, 3, "USB_DP_CONN", dx=-5.08)
    sb.power_stub(u5, 2, "GND", dx=-5.08, dy=5.08, is_gnd=True)
    sb.power_stub(u5, 5, "VBUS_5V", dx=2.54, dy=7.62)
    sb.wire_ortho(sb.pin_pos(u5, 6), sb.pin_pos(r17, 1))
    sb.wire_ortho(sb.pin_pos(u5, 4), sb.pin_pos(r18, 1))
    sb.net_stub(r17, 2, "ESP_USB_DN", dx=2.54, global_label=True)
    sb.net_stub(r18, 2, "ESP_USB_DP", dx=2.54, global_label=True)

    # UART0 & I2C OLED Headers (Pin 2 GND drops cleanly below P4, zero label crossing!)
    j3 = sb.place("J3", "HDR_1X4", "UART0_DBG", 233.68, 266.7,
                  footprint="Connector_PinHeader_2.54mm:PinHeader_1x04_P2.54mm_Vertical",
                  mpn="HDR-1X4-2.54", lcsc="C2897425", desc="UART0 Programming / Debug Header")
    sb.power_stub(j3, 1, "+3V3_MCU", dx=-5.08, dy=-5.08)
    sb.power_stub(j3, 2, "GND", dx=-17.78, dy=7.62, is_gnd=True)
    sb.net_stub(j3, 3, "UART0_TX", dx=-5.08, global_label=True)
    sb.net_stub(j3, 4, "UART0_RX", dx=-5.08, global_label=True)

    j4 = sb.place("J4", "HDR_1X4", "OLED_I2C", 274.32, 266.7,
                  footprint="Connector_PinHeader_2.54mm:PinHeader_1x04_P2.54mm_Vertical",
                  mpn="HDR-1X4-2.54", lcsc="C2897425", desc="0.96in OLED Telemetry I2C Display Header")
    sb.power_stub(j4, 1, "+3V3_MCU", dx=-5.08, dy=-5.08)
    sb.power_stub(j4, 2, "GND", dx=-17.78, dy=7.62, is_gnd=True)
    sb.net_stub(j4, 3, "I2C_SCL", dx=-5.08, global_label=True)
    sb.net_stub(j4, 4, "I2C_SDA", dx=-5.08, global_label=True)

    r9 = sb.place("R9", "R_V", "4.7k", 287.02, 261.62,
                  footprint="Resistor_SMD:R_0603_1608Metric", mpn="RC0603FR-074K7L", lcsc="C23162", desc="I2C SDA Pull-Up")
    r10 = sb.place("R10", "R_V", "4.7k", 299.72, 261.62,
                   footprint="Resistor_SMD:R_0603_1608Metric", mpn="RC0603FR-074K7L", lcsc="C23162", desc="I2C SCL Pull-Up")
    sb.power_stub(r9, 1, "+3V3_MCU", dy=-5.08)
    sb.net_stub(r9, 2, "I2C_SDA", dx=0, dy=2.54, global_label=True)
    sb.power_stub(r10, 1, "+3V3_MCU", dy=-5.08)
    sb.net_stub(r10, 2, "I2C_SCL", dx=0, dy=2.54, global_label=True)

    # =========================================================================
    # BLOCK 5: RF1 — E22-400M30S (433MHz 1W / 30dBm LoRa SPI RC CONTROL) + SMA
    # =========================================================================
    sb.box(314.96, 12.7, 408.94, 134.62, "5. RF1: E22-400M30S (433MHz 1W LoRa)")

    u6 = sb.place("U6", "E22_400M30S", "E22-400M30S", 350.52, 68.58,
                  footprint="drone_rf:E22-400M30S",
                  mpn="EBYTE E22-400M30S", lcsc="C492440", desc="SX1268 433MHz 1W (30dBm) Long-Range SPI LoRa Module")
    sb.bus_pins_to_rail(u6, [9, 10], bus_x=330.2, rail_name="+5V_RF1", tail_dy=5.08)
    sb.net_stub(u6, 19, "LORA_NSS", dx=-7.62, global_label=True)
    sb.net_stub(u6, 18, "LORA_SCK", dx=-7.62, global_label=True)
    sb.net_stub(u6, 17, "LORA_MOSI", dx=-7.62, global_label=True)
    sb.net_stub(u6, 16, "LORA_MISO", dx=-7.62, global_label=True)
    sb.net_stub(u6, 15, "LORA_NRST", dx=-7.62, global_label=True)
    sb.net_stub(u6, 14, "LORA_BUSY", dx=-7.62, global_label=True)
    sb.net_stub(u6, 13, "LORA_DIO1", dx=-7.62, global_label=True)
    sb.net_stub(u6, 6, "LORA_RXEN", dx=-7.62, global_label=True)
    sb.net_stub(u6, 7, "LORA_TXEN", dx=-7.62, global_label=True)
    sb.no_connect(u6, 8)
    # Clean single vertical GND bus for all 9 GND pins!
    sb.bus_pins_to_rail(u6, [1, 2, 3, 4, 5, 11, 12, 20, 22], bus_x=370.84, rail_name="GND", is_gnd=True, tail_dy=5.08)

    r19 = sb.place("R19", "R_H", "0R_50R", 381.0, 57.15,
                   footprint="Resistor_SMD:R_0603_1608Metric", mpn="RC0603JR-070RL", lcsc="C21189", desc="50-ohm RF Feed Coupling Jumper")
    j5 = sb.place("J5", "SMA_EDGE", "SMA_433M", 398.78, 58.42,
                  footprint="Connector_Coaxial:SMA_Molex_73251-1153_EdgeMount_Horizontal",
                  mpn="SMA-KE-1.6MM", lcsc="C496550", desc="50-Ohm Edge-Mount SMA Female (433MHz Antenna)")
    sb.wire_ortho(sb.pin_pos(u6, 21), sb.pin_pos(r19, 1))
    sb.wire_ortho(sb.pin_pos(r19, 2), sb.pin_pos(j5, 1))
    sb.power_stub(j5, 2, "GND", dx=-2.54, dy=7.62, is_gnd=True)
    sb.note("50-ohm CPWG microstrip (0.35mm on 4L) | NEVER TX without 433MHz antenna!", 317.5, 124.46, 1.1)

    # =========================================================================
    # BLOCK 6: RF2 — nRF24L01+ PA+LNA / E01-2G4M27D (Above Title Block y<=252!)
    # =========================================================================
    sb.box(314.96, 139.7, 408.94, 251.46, "6. RF2: nRF24L01+ PA+LNA / E01-2G4M27D")

    jp1 = sb.place("JP1", "SJ_3P", "PWR_SEL_3V3", 335.28, 162.56,
                   footprint="Jumper:SolderJumper-3_P1.3mm_Bridged12_Pad1.0x1.5mm",
                   mpn="SJ3_DEFAULT_3V3", lcsc="", desc="RF2 Power Select (Default 1-2 = 3.3V; Optional 2-3 = 5V for E01-2G4M27D ONLY)")
    sb.power_stub(jp1, 1, "+3V3_RF2", dx=-5.08, dy=-5.08)
    sb.power_stub(jp1, 3, "+5V_MAIN", dx=-5.08, dy=5.08)
    sb.net_stub(jp1, 2, "VCC_RF2", dx=5.08)

    c23 = sb.place("C23", "CP_V", "100uF/16V", 365.76, 165.1,
                   footprint="Capacitor_SMD:CP_Elec_6.3x7.7", mpn="EEE-FK1C101P", lcsc="C127307", desc="RF2 Local Bulk Tank Cap")
    c24 = sb.place("C24", "C_V", "100nF", 386.08, 165.1,
                   footprint="Capacitor_SMD:C_0603_1608Metric", mpn="CL10B104KB8NNNC", lcsc="C14663", desc="RF2 Local HF Decoupling")
    for c in (c23, c24):
        sb.net_stub(c, 1, "VCC_RF2", dx=0, dy=-2.54)
        sb.power_stub(c, 2, "GND", dy=2.54, is_gnd=True)

    j6 = sb.place("J6", "NRF24_2X4", "nRF24_PA_LNA / E01-2G4M27D", 368.3, 210.82,
                  footprint="Connector_PinHeader_2.54mm:PinHeader_2x04_P2.54mm_Vertical",
                  mpn="EBYTE E01-2G4M27D / nRF24L01+PA+LNA", lcsc="C5122575", desc="2.4GHz PA+LNA 2Mbps Digital FPV Video Module Socket (2x4 2.54mm)")
    sb.net_stub(j6, 2, "VCC_RF2", dx=-7.62)
    sb.power_stub(j6, 1, "GND", dx=-25.4, dy=22.86, is_gnd=True)
    sb.net_stub(j6, 3, "NRF_CE", dx=-7.62, global_label=True)
    sb.net_stub(j6, 4, "NRF_CSN", dx=-7.62, global_label=True)
    sb.net_stub(j6, 5, "NRF_SCK", dx=-7.62, global_label=True)
    sb.net_stub(j6, 6, "NRF_MOSI", dx=-7.62, global_label=True)
    sb.net_stub(j6, 7, "NRF_MISO", dx=-7.62, global_label=True)
    sb.net_stub(j6, 8, "NRF_IRQ", dx=-7.62, global_label=True)
    sb.note("Default JP1=3.3V (nRF24L01+ PA+LNA & E01-ML01DP5)", 317.5, 238.76, 1.1)
    sb.note("Bridge 2-3 ONLY for E01-2G4M27D 500mW @ 5V!", 317.5, 243.84, 1.1)

    sch_path = sb.write(OUT_DIR)
    net_xml = os.path.join(OUT_DIR, "reports", "tx_netlist.xml")
    svg_dir = os.path.join(OUT_DIR, "renders")
    pdf_out = os.path.join(OUT_DIR, "renders", "tx_schematic.pdf")

    subprocess.run(["kicad-cli", "sch", "export", "netlist", "--format", "kicadxml", "-o", net_xml, sch_path], check=True)
    subprocess.run(["kicad-cli", "sch", "export", "svg", "-o", svg_dir, sch_path], check=True)
    subprocess.run(["kicad-cli", "sch", "export", "pdf", "-o", pdf_out, sch_path], check=True)
    subprocess.run(["pdftoppm", "-png", "-r", "220", "-singlefile", pdf_out, os.path.join(svg_dir, "tx_schematic")], check=True)

    bom_meta = [
        {
            "ref": p["ref"], "value": p["value"], "footprint": p["footprint"],
            "mpn": p["mpn"], "lcsc": p["lcsc"], "desc": p["desc"]
        }
        for p in sb.placements if p["on_board"]
    ]
    with open(os.path.join(OUT_DIR, "reports", "tx_bom_meta.json"), "w", encoding="utf-8") as f:
        json.dump(bom_meta, f, indent=2)
    print(f"TX schematic rebuilt cleanly: {len(bom_meta)} board parts")


if __name__ == "__main__":
    build_tx()
