#!/usr/bin/env python3
"""
Generate the complete, datasheet-verified KiCad 7 schematic for the
Ultra-Compact Airborne 6-Channel FPV Drone Receiver (RX) board:
  - MCU: ESP32-S3-WROOM-1-N16R8 (8MB Octal PSRAM for OV2640 JPEG capture + Native USB-C)
  - RF1: EBYTE E22-400M22S (SX1268 433MHz 160mW/22dBm, 14x20mm SMD, IPEX, 6.5-12km w/ 1W TX)
  - RF2: EBYTE E01-ML01SP4 (nRF24L01+ PA+LNA 2.4GHz 100mW/20dBm, 14.5x18mm SMD, IPEX, 2Mbps FPV)
  - Camera: OV2640 2MP DVP 24-pin 0.5mm FPC (Hirose FH12-24S-0.5SH) + dedicated 2.8V & 1.2V LDOs
  - Outputs: 6-Channel PWM Servo/ESC Header (3x6 2.54mm w/ 330R protection) + FC UART (CRSF/SBUS)
  - Power: 2S-3S LiPo (XT30) -> 2A PTC -> AO4407A Zero-Drop Reverse Polarity -> SMBJ15A
           -> MP1584EN (3A 1MHz compact buck -> 5.0V) -> Dual AMS1117-3.3 + Dual ME6211 (2.8V/1.2V)
"""
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(__file__))
from kicad_sch_builder import SchematicBuilder, SymbolDef

OUT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "rx_airborne_drone")


def register_rx_symbols(sb: SchematicBuilder):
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
    # MP1584EN SOIC-8-EP (1=SW, 2=EN, 3=COMP, 4=FB, 5=GND, 6=FREQ, 7=VIN, 8=BST, 9=EPAD)
    sb.add_sym(SymbolDef("MP1584EN", "U", width=20.32, pins=[
        {"num": 7, "name": "VIN", "side": "L", "etype": "power_in"},
        {"num": 2, "name": "EN", "side": "L", "etype": "input"},
        {"num": 6, "name": "FREQ", "side": "L", "etype": "passive"},
        {"num": 3, "name": "COMP", "side": "L", "etype": "passive"},
        {"num": 8, "name": "BST", "side": "R", "etype": "passive"},
        {"num": 1, "name": "SW", "side": "R", "etype": "power_out"},
        {"num": 4, "name": "FB", "side": "R", "etype": "input"},
        {"num": 5, "name": "GND", "side": "B", "etype": "power_in"},
        {"num": 9, "name": "EPAD", "side": "B", "etype": "power_in"},
    ]))
    sb.add_sym(SymbolDef("AMS1117_3V3", "U", width=15.24, pins=[
        {"num": 3, "name": "VIN", "side": "L", "etype": "power_in"},
        {"num": 2, "name": "VOUT", "side": "R", "etype": "power_out"},
        {"num": 1, "name": "GND", "side": "B", "etype": "power_in"},
    ]))
    # ME6211 SOT-23-5 (1=VIN, 2=VSS, 3=CE, 4=NC, 5=VOUT)
    sb.add_sym(SymbolDef("ME6211_SOT23_5", "U", width=15.24, pins=[
        {"num": 1, "name": "VIN", "side": "L", "etype": "power_in"},
        {"num": 3, "name": "CE", "side": "L", "etype": "input"},
        {"num": 5, "name": "VOUT", "side": "R", "etype": "power_out"},
        {"num": 4, "name": "NC", "side": "R", "etype": "passive"},
        {"num": 2, "name": "GND", "side": "B", "etype": "power_in"},
    ]))
    # ESP32-S3-WROOM-1-N16R8 RX Pinout (41 pins exact datasheet!)
    sb.add_sym(SymbolDef("ESP32_S3_RX", "U", width=33.02, pins=[
        # Left side (20 pins): Power, Boot, USB, ADC, SPI, RF, GND
        {"num": 2,  "name": "3V3", "side": "L", "etype": "power_in"},
        {"num": 3,  "name": "EN", "side": "L", "etype": "input"},
        {"num": 27, "name": "IO0/BOOT", "side": "L", "etype": "bidirectional"},
        {"num": 39, "name": "IO1/VBAT_ADC", "side": "L", "etype": "bidirectional"},
        {"num": 13, "name": "IO19/USB_D-", "side": "L", "etype": "bidirectional"},
        {"num": 14, "name": "IO20/USB_D+", "side": "L", "etype": "bidirectional"},
        {"num": 22, "name": "IO14/SPI_SCK", "side": "L", "etype": "bidirectional"},
        {"num": 23, "name": "IO21/SPI_MOSI", "side": "L", "etype": "bidirectional"},
        {"num": 25, "name": "IO48/SPI_MISO", "side": "L", "etype": "bidirectional"},
        {"num": 38, "name": "IO2/LORA_NSS", "side": "L", "etype": "bidirectional"},
        {"num": 15, "name": "IO3/LORA_BSY", "side": "L", "etype": "bidirectional"},
        {"num": 24, "name": "IO47/LORA_DIO1", "side": "L", "etype": "bidirectional"},
        {"num": 35, "name": "IO42/NRF_CSN", "side": "L", "etype": "bidirectional"},
        {"num": 34, "name": "IO41/NRF_CE", "side": "L", "etype": "bidirectional"},
        {"num": 31, "name": "IO38/CH1_PWM", "side": "L", "etype": "bidirectional"},
        {"num": 32, "name": "IO39/CH2_PWM", "side": "L", "etype": "bidirectional"},
        {"num": 33, "name": "IO40/CH3_PWM", "side": "L", "etype": "bidirectional"},
        {"num": 1,  "name": "GND1", "side": "L", "etype": "power_in"},
        {"num": 40, "name": "GND40", "side": "L", "etype": "power_in"},
        {"num": 41, "name": "EPAD/GND", "side": "L", "etype": "power_in"},
        # Right side (21 pins): CH4-6, OV2640 14-pin DVP + SCCB, PSRAM/Strap NC
        {"num": 26, "name": "IO45/CH4_PWM", "side": "R", "etype": "bidirectional"},
        {"num": 37, "name": "IO43/CH5_TX0", "side": "R", "etype": "bidirectional"},
        {"num": 36, "name": "IO44/CH6_RX0", "side": "R", "etype": "bidirectional"},
        {"num": 4,  "name": "IO4/CAM_SIOD", "side": "R", "etype": "bidirectional"},
        {"num": 5,  "name": "IO5/CAM_SIOC", "side": "R", "etype": "bidirectional"},
        {"num": 6,  "name": "IO6/CAM_VSYNC", "side": "R", "etype": "bidirectional"},
        {"num": 7,  "name": "IO7/CAM_HREF", "side": "R", "etype": "bidirectional"},
        {"num": 8,  "name": "IO15/CAM_XCLK", "side": "R", "etype": "bidirectional"},
        {"num": 21, "name": "IO13/CAM_PCLK", "side": "R", "etype": "bidirectional"},
        {"num": 9,  "name": "IO16/CAM_D7", "side": "R", "etype": "bidirectional"},
        {"num": 10, "name": "IO17/CAM_D6", "side": "R", "etype": "bidirectional"},
        {"num": 11, "name": "IO18/CAM_D5", "side": "R", "etype": "bidirectional"},
        {"num": 12, "name": "IO8/CAM_D4", "side": "R", "etype": "bidirectional"},
        {"num": 17, "name": "IO9/CAM_D3", "side": "R", "etype": "bidirectional"},
        {"num": 18, "name": "IO10/CAM_D2", "side": "R", "etype": "bidirectional"},
        {"num": 19, "name": "IO11/CAM_D1", "side": "R", "etype": "bidirectional"},
        {"num": 20, "name": "IO12/CAM_D0", "side": "R", "etype": "bidirectional"},
        {"num": 28, "name": "IO35/PSRAM", "side": "R", "etype": "bidirectional"},
        {"num": 29, "name": "IO36/PSRAM", "side": "R", "etype": "bidirectional"},
        {"num": 30, "name": "IO37/PSRAM", "side": "R", "etype": "bidirectional"},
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
    # EBYTE E22-400M22S (22 pins: Pin 9=VCC 3.3V, Pin 10=GND!! Verified official datasheet!)
    sb.add_sym(SymbolDef("E22_400M22S", "U", width=25.4, pins=[
        {"num": 9,  "name": "VCC(3V3)", "side": "L", "etype": "power_in"},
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
        {"num": 21, "name": "ANT(IPEX)", "side": "R", "etype": "passive"},
        {"num": 1,  "name": "GND1", "side": "R", "etype": "power_in"},
        {"num": 2,  "name": "GND2", "side": "R", "etype": "power_in"},
        {"num": 3,  "name": "GND3", "side": "R", "etype": "power_in"},
        {"num": 4,  "name": "GND4", "side": "R", "etype": "power_in"},
        {"num": 5,  "name": "GND5", "side": "R", "etype": "power_in"},
        {"num": 10, "name": "GND10", "side": "R", "etype": "power_in"},
        {"num": 11, "name": "GND11", "side": "R", "etype": "power_in"},
        {"num": 12, "name": "GND12", "side": "R", "etype": "power_in"},
        {"num": 20, "name": "GND20", "side": "R", "etype": "power_in"},
        {"num": 22, "name": "GND22", "side": "R", "etype": "power_in"},
    ]))
    # EBYTE E01-ML01SP4 (10-pin compact 2.4GHz 100mW nRF24L01+ PA+LNA SMD IPEX)
    sb.add_sym(SymbolDef("E01_ML01SP4", "U", width=22.86, pins=[
        {"num": 1,  "name": "VCC(3V3)", "side": "L", "etype": "power_in"},
        {"num": 2,  "name": "CE", "side": "L", "etype": "input"},
        {"num": 3,  "name": "CSN", "side": "L", "etype": "input"},
        {"num": 4,  "name": "SCK", "side": "L", "etype": "input"},
        {"num": 5,  "name": "MOSI", "side": "L", "etype": "input"},
        {"num": 6,  "name": "MISO", "side": "L", "etype": "output"},
        {"num": 7,  "name": "IRQ", "side": "L", "etype": "output"},
        {"num": 8,  "name": "GND8", "side": "R", "etype": "power_in"},
        {"num": 9,  "name": "GND9", "side": "R", "etype": "power_in"},
        {"num": 10, "name": "GND10", "side": "R", "etype": "power_in"},
    ]))
    # 2N7002 N-MOSFET SOT-23 (1=G, 2=S, 3=D) for automatic TXEN->!RXEN inversion!
    sb.add_sym(SymbolDef("NMOS_SOT23", "Q", width=10.16, pins=[
        {"num": 1, "name": "G", "side": "L", "etype": "input"},
        {"num": 3, "name": "D", "side": "R", "etype": "passive"},
        {"num": 2, "name": "S", "side": "B", "etype": "passive"},
    ]))
    # OV2640 24-pin 0.5mm FPC (Hirose FH12-24S-0.5SH, pads 1..24 + MP)
    sb.add_sym(SymbolDef("OV2640_FPC24", "J", width=22.86, pins=[
        {"num": 22, "name": "SIOD", "side": "L", "etype": "bidirectional"},
        {"num": 20, "name": "SIOC", "side": "L", "etype": "input"},
        {"num": 18, "name": "VSYNC", "side": "L", "etype": "output"},
        {"num": 16, "name": "HREF", "side": "L", "etype": "output"},
        {"num": 12, "name": "XCLK", "side": "L", "etype": "input"},
        {"num": 8,  "name": "PCLK", "side": "L", "etype": "output"},
        {"num": 13, "name": "Y9(D7)", "side": "L", "etype": "output"},
        {"num": 11, "name": "Y8(D6)", "side": "L", "etype": "output"},
        {"num": 9,  "name": "Y7(D5)", "side": "L", "etype": "output"},
        {"num": 7,  "name": "Y6(D4)", "side": "L", "etype": "output"},
        {"num": 5,  "name": "Y5(D3)", "side": "L", "etype": "output"},
        {"num": 3,  "name": "Y4(D2)", "side": "L", "etype": "output"},
        {"num": 4,  "name": "Y3(D1)", "side": "L", "etype": "output"},
        {"num": 6,  "name": "Y2(D0)", "side": "L", "etype": "output"},
        {"num": 14, "name": "DOVDD(3V3)", "side": "R", "etype": "power_in"},
        {"num": 21, "name": "AVDD(2V8)", "side": "R", "etype": "power_in"},
        {"num": 15, "name": "DVDD(1V2)", "side": "R", "etype": "power_in"},
        {"num": 19, "name": "RESET", "side": "R", "etype": "input"},
        {"num": 17, "name": "PWDN", "side": "R", "etype": "input"},
        {"num": 10, "name": "DGND", "side": "R", "etype": "power_in"},
        {"num": 23, "name": "AGND", "side": "R", "etype": "power_in"},
        {"num": "MP", "name": "SHIELD", "side": "R", "etype": "passive"},
        {"num": 1,  "name": "Y0/NC", "side": "R", "etype": "passive"},
        {"num": 2,  "name": "Y1/NC", "side": "R", "etype": "passive"},
        {"num": 24, "name": "STRB/NC", "side": "R", "etype": "passive"},
    ]))
    # 3x6 6-Channel RC Drone Servo/ESC Header (1-6=SIG, 7-12=5V, 13-18=GND)
    sb.add_sym(SymbolDef("RC_6CH_3X6", "J", width=20.32, pins=[
        {"num": 1,  "name": "CH1_ROLL", "side": "L", "etype": "passive"},
        {"num": 2,  "name": "CH2_PITCH", "side": "L", "etype": "passive"},
        {"num": 3,  "name": "CH3_THR", "side": "L", "etype": "passive"},
        {"num": 4,  "name": "CH4_YAW", "side": "L", "etype": "passive"},
        {"num": 5,  "name": "CH5_AUX1", "side": "L", "etype": "passive"},
        {"num": 6,  "name": "CH6_AUX2", "side": "L", "etype": "passive"},
        {"num": 7,  "name": "5V_1", "side": "R", "etype": "power_in"},
        {"num": 8,  "name": "5V_2", "side": "R", "etype": "power_in"},
        {"num": 9,  "name": "5V_3", "side": "R", "etype": "power_in"},
        {"num": 10, "name": "5V_4", "side": "R", "etype": "power_in"},
        {"num": 11, "name": "5V_5", "side": "R", "etype": "power_in"},
        {"num": 12, "name": "5V_6", "side": "R", "etype": "power_in"},
        {"num": 13, "name": "GND_1", "side": "R", "etype": "power_in"},
        {"num": 14, "name": "GND_2", "side": "R", "etype": "power_in"},
        {"num": 15, "name": "GND_3", "side": "R", "etype": "power_in"},
        {"num": 16, "name": "GND_4", "side": "R", "etype": "power_in"},
        {"num": 17, "name": "GND_5", "side": "R", "etype": "power_in"},
        {"num": 18, "name": "GND_6", "side": "R", "etype": "power_in"},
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


def build_rx():
    sb = SchematicBuilder(
        project_name="drone_rx_lr_fpv",
        title="DRONE LR-FPV RX + OV2640 (84x68mm 4L)",
        rev="1.0",
        comment1="2S-3S -> MP1584EN (3A) -> Quad LDOs | 84x68mm 4L",
        comment2="ESP32-S3 + E22-400M22S + E01-ML01SP4 + OV2640 + 6CH",
        paper="A3",
    )
    register_rx_symbols(sb)

    # =========================================================================
    # BLOCK 1: 2S-3S INPUT PROTECTION & COMPACT MP1584EN 3A 1MHz BUCK (5.0V)
    # =========================================================================
    sb.box(12.7, 12.7, 198.12, 114.3, "1. 2S-3S LiPo PROTECTION & COMPACT MP1584EN (3A 1MHz) 5.0V BEC")

    j1 = sb.place("J1", "XT30_2P", "XT30_2S_3S", 25.4, 48.26,
                  footprint="Connector_AMASS:AMASS_XT30PW-M_1x02_P2.50mm_Horizontal",
                  mpn="AMASS XT30PW-M", lcsc="C2913283", desc="2S-3S LiPo Drone Battery Input (6.5V-15V)")
    f1 = sb.place("F1", "FUSE_H", "2A_PTC", 43.18, 46.99,
                  footprint="Fuse:Fuse_1812_4532Metric", mpn="SMD1812P200TF/16", lcsc="C70089", desc="2A 16V Resettable PTC Fuse")
    q1 = sb.place("Q1", "AO4407A", "AO4407A", 68.58, 48.26,
                  footprint="Package_SO:SOIC-8_3.9x4.9mm_P1.27mm", mpn="AO4407A", lcsc="C11270", desc="P-MOSFET Zero-Drop Reverse Polarity Protection")
    dz1 = sb.place("DZ1", "DZ_V", "BZT52C12", 83.82, 68.58,
                   footprint="Diode_SMD:D_SOD-123", mpn="BZT52C12", lcsc="C8063", desc="12V Zener Vgs Clamp")
    r1 = sb.place("R1", "R_V", "100k", 68.58, 78.74,
                  footprint="Resistor_SMD:R_0603_1608Metric", mpn="RC0603FR-07100KL", lcsc="C25803", desc="Gate Pull-Down")

    sb.wire_ortho(sb.pin_pos(j1, 2), sb.pin_pos(f1, 1))
    gnd_j1 = sb.power_stub(j1, 1, "GND", dx=5.08, dy=7.62, is_gnd=True)
    sb.pwr_flag(gnd_j1, dx=10.16, dy=0.0)
    d_pts = sb.bus_pins_to_rail(q1, [5, 6, 7, 8], bus_x=55.88)
    sb.wire_ortho(sb.pin_pos(f1, 2), d_pts[0])
    s_top = sb.bus_pins_to_rail(q1, [1, 2, 3], bus_x=83.82, rail_name="+VBAT", tail_dy=7.62)
    sb.pwr_flag(s_top, dx=-12.7, dy=0.0)
    sb.wire_ortho(sb.pin_pos(q1, 4), sb.pin_pos(r1, 1))
    sb.power_stub(r1, 2, "GND", dy=2.54, is_gnd=True)
    sb.wire_ortho(sb.pin_pos(dz1, 1), (83.82, sb.pin_pos(q1, 3)[1]))
    sb.junction((83.82, sb.pin_pos(q1, 3)[1]))
    sb.wire_ortho(sb.pin_pos(dz1, 2), sb.pin_pos(r1, 1))
    sb.junction(sb.pin_pos(r1, 1))

    # TVS + Input Filter on +VBAT (wide pitch, clear of R2 & U1!)
    d1 = sb.place("D1", "DZ_V", "SMBJ15A", 91.44, 33.02,
                  footprint="Diode_SMD:D_SMC", mpn="SMBJ15A", lcsc="C84692", desc="15V TVS Diode")
    c1 = sb.place("C1", "CP_V", "100uF/25V", 104.14, 33.02,
                  footprint="Capacitor_SMD:CP_Elec_6.3x7.7", mpn="EEE-FK1E101P", lcsc="C127316", desc="100uF 25V Bulk Input Cap")
    c2 = sb.place("C2", "C_V", "10uF/25V", 119.38, 33.02,
                  footprint="Capacitor_SMD:C_1206_3216Metric", mpn="CL31B106KAHNNNE", lcsc="C13585", desc="10uF 25V X7R Input Cap")
    c3 = sb.place("C3", "C_V", "100nF", 116.84, 63.5,
                  footprint="Capacitor_SMD:C_0603_1608Metric", mpn="CL10B104KB8NNNC", lcsc="C14663", desc="100nF HF Input Bypass")
    for comp in (d1, c1, c2, c3):
        sb.power_stub(comp, 1, "+VBAT", dy=-5.08)
        sb.power_stub(comp, 2, "GND", dy=2.54, is_gnd=True)

    # MP1584EN Compact 3A Buck (5.0V = 0.8 * (1 + 43k/8.2k) = 4.995V)
    u1 = sb.place("U1", "MP1584EN", "MP1584EN", 152.4, 48.26,
                  footprint="Package_SO:SOIC-8-1EP_3.9x4.9mm_P1.27mm_EP2.29x3mm",
                  mpn="MP1584EN-LF-Z", lcsc="C14259", desc="3A 1.5MHz Compact 2S-3S Buck Converter SOIC-8EP")
    sb.power_stub(u1, 7, "+VBAT", dx=-5.08, dy=-5.08)
    # EN via 100k pull-up to +VBAT (protects 6V internal EN clamp!)
    r2 = sb.place("R2", "R_H", "100k", 132.08, sb.pin_pos(u1, 2)[1],
                  footprint="Resistor_SMD:R_0603_1608Metric", mpn="RC0603FR-07100KL", lcsc="C25803", desc="MP1584 EN Pull-Up")
    sb.wire(sb.pin_pos(r2, 2), sb.pin_pos(u1, 2))
    sb.power_stub(r2, 1, "+VBAT", dx=-2.54, dy=-2.54)
    # FREQ = 100k to GND (~1.0 MHz)
    r3 = sb.place("R3", "R_V", "100k", 132.08, 68.58,
                  footprint="Resistor_SMD:R_0603_1608Metric", mpn="RC0603FR-07100KL", lcsc="C25803", desc="MP1584 1MHz Freq Set")
    sb.wire_ortho(sb.pin_pos(u1, 6), sb.pin_pos(r3, 1))
    sb.power_stub(r3, 2, "GND", dy=2.54, is_gnd=True)
    # COMP = 15k + 1.5nF to GND
    r4 = sb.place("R4", "R_V", "15k", 142.24, 68.58,
                  footprint="Resistor_SMD:R_0603_1608Metric", mpn="RC0603FR-0715KL", lcsc="C22809", desc="MP1584 Comp Resistor")
    c4 = sb.place("C4", "C_V", "1.5nF", 142.24, 83.82,
                  footprint="Capacitor_SMD:C_0603_1608Metric", mpn="CL10B152KB8NNNC", lcsc="C1588", desc="MP1584 Comp Cap")
    sb.wire_ortho(sb.pin_pos(u1, 3), sb.pin_pos(r4, 1))
    sb.wire(sb.pin_pos(r4, 2), sb.pin_pos(c4, 1))
    sb.power_stub(c4, 2, "GND", dy=2.54, is_gnd=True)
    # GND + EPAD
    sb.power_stub(u1, 5, "GND", dx=-2.54, dy=5.08, is_gnd=True)
    sb.power_stub(u1, 9, "GND", dx=2.54, dy=5.08, is_gnd=True)

    # SW node -> BST cap (C5) + SS54 catch diode (D2) + 10uH/4A shielded inductor (L1) -> +5V_MAIN
    sw_y = sb.pin_pos(u1, 1)[1]
    c5 = sb.place("C5", "C_H", "100nF", 170.18, sb.pin_pos(u1, 8)[1],
                  footprint="Capacitor_SMD:C_0603_1608Metric", mpn="CL10B104KB8NNNC", lcsc="C14663", desc="MP1584 Bootstrap Cap")
    l1 = sb.place("L1", "L_H", "10uH/4A", 185.42, sw_y,
                  footprint="Inductor_SMD:L_6.3x6.3_H3", mpn="CDRH6D28-100NC", lcsc="C167213", desc="10uH 4A Compact Shielded Inductor 6.3x6.3mm")
    d2 = sb.place("D2", "D_V", "SS54", 175.26, 63.5,
                  footprint="Diode_SMD:D_SMC", mpn="SS54", lcsc="C22452", desc="5A 40V Schottky Catch Diode")
    sw_node = (175.26, sw_y)
    sb.wire(sb.pin_pos(u1, 8), sb.pin_pos(c5, 1))
    sb.wire_ortho(sb.pin_pos(c5, 2), sw_node, horiz_first=False)
    sb.wire(sb.pin_pos(u1, 1), sw_node)
    sb.wire(sw_node, sb.pin_pos(l1, 1))
    sb.wire(sw_node, sb.pin_pos(d2, 1))
    sb.junction(sw_node)
    sb.label("BUCK_SW", (175.26, 55.88), angle=180)
    sb.power_stub(d2, 2, "GND", dy=2.54, is_gnd=True)

    out5_pt = (195.58, sw_y)
    sb.wire(sb.pin_pos(l1, 2), out5_pt)
    sb.power("+5V_MAIN", out5_pt)

    # FB divider (43k / 8.2k -> 4.995V) cleanly below U1 right
    r5 = sb.place("R5", "R_V", "43k_1%", 154.94, 81.28,
                  footprint="Resistor_SMD:R_0603_1608Metric", mpn="RC0603FR-0743KL", lcsc="C23167", desc="MP1584 FB Top Resistor (5.00V)")
    r6 = sb.place("R6", "R_V", "8.2k_1%", 154.94, 96.52,
                  footprint="Resistor_SMD:R_0603_1608Metric", mpn="RC0603FR-078K2L", lcsc="C23254", desc="MP1584 FB Bottom Resistor")
    sb.power_stub(r5, 1, "+5V_MAIN", dy=-5.08)
    fb_node = (154.94, 88.9)
    sb.wire(sb.pin_pos(r5, 2), fb_node)
    sb.wire(fb_node, sb.pin_pos(r6, 1))
    sb.junction(fb_node)
    sb.label("MP_FB", fb_node)
    sb.net_stub(u1, 4, "MP_FB", dx=2.54)
    sb.power_stub(r6, 2, "GND", dy=2.54, is_gnd=True)

    # Buck Output Filter Caps (12.7mm pitch for crisp text!)
    c6 = sb.place("C6", "C_V", "22uF/16V", 167.64, 91.44,
                  footprint="Capacitor_SMD:C_1206_3216Metric", mpn="CL31A226KPHNNNE", lcsc="C12891", desc="Buck Output Cap 1")
    c7 = sb.place("C7", "C_V", "22uF/16V", 180.34, 91.44,
                  footprint="Capacitor_SMD:C_1206_3216Metric", mpn="CL31A226KPHNNNE", lcsc="C12891", desc="Buck Output Cap 2")
    c8 = sb.place("C8", "C_V", "100nF", 193.04, 91.44,
                  footprint="Capacitor_SMD:C_0603_1608Metric", mpn="CL10B104KB8NNNC", lcsc="C14663", desc="Buck Output HF Bypass")
    for c in (c6, c7, c8):
        sb.power_stub(c, 1, "+5V_MAIN", dy=-5.08)
        sb.power_stub(c, 2, "GND", dy=2.54, is_gnd=True)

    # VBAT Telemetry ADC Divider
    r7 = sb.place("R7", "R_V", "100k_1%", 99.06, 81.28,
                  footprint="Resistor_SMD:R_0603_1608Metric", mpn="RC0603FR-07100KL", lcsc="C25803", desc="Drone VBAT Sense High")
    r8 = sb.place("R8", "R_V", "33k_1%", 99.06, 96.52,
                  footprint="Resistor_SMD:R_0603_1608Metric", mpn="RC0603FR-0733KL", lcsc="C23140", desc="Drone VBAT Sense Low")
    c9 = sb.place("C9", "C_V", "100nF", 111.76, 96.52,
                  footprint="Capacitor_SMD:C_0603_1608Metric", mpn="CL10B104KB8NNNC", lcsc="C14663", desc="ADC Filter Cap")
    sb.power_stub(r7, 1, "+VBAT", dy=-5.08)
    adc_n = (99.06, 88.9)
    sb.wire(sb.pin_pos(r7, 2), adc_n)
    sb.wire(adc_n, sb.pin_pos(r8, 1))
    sb.junction(adc_n)
    adc_c = (111.76, 88.9)
    sb.wire(adc_n, adc_c)
    sb.wire(adc_c, sb.pin_pos(c9, 1))
    sb.junction(adc_c)
    sb.wire(adc_c, (116.84, 88.9))
    sb.label("VBAT_ADC", (116.84, 88.9), global_label=True)
    sb.power_stub(r8, 2, "GND", dy=2.54, is_gnd=True)
    sb.power_stub(c9, 2, "GND", dy=2.54, is_gnd=True)
    sb.note("MP1584EN: Vout = 0.8*(1+43k/8.2k) = 4.995V @ 1MHz | 2S-3S Drone Battery Telemetry", 17.78, 107.95, 1.1)

    # =========================================================================
    # BLOCK 2: QUAD ISOLATED LDOs (+3V3_MCU, +3V3_RF, +2V8_CAM, +1V2_CAM)
    # =========================================================================
    sb.box(12.7, 119.38, 198.12, 281.94, "2. QUAD ISOLATED LDOs (+3V3_MCU, +3V3_RF, +2V8_CAM, +1V2_CAM)")

    # OR-ing (+5V_MAIN / VBUS_5V -> +5V_SYS)
    d3 = sb.place("D3", "D_H", "SS34", 40.64, 142.24,
                  footprint="Diode_SMD:D_SMA", mpn="SS34", lcsc="C8678", desc="5V BEC OR-ing Diode")
    d4 = sb.place("D4", "D_H", "SS34", 40.64, 154.94,
                  footprint="Diode_SMD:D_SMA", mpn="SS34", lcsc="C8678", desc="USB-C VBUS OR-ing Diode")
    sb.power_stub(d3, 2, "+5V_MAIN", dx=5.08, dy=-5.08)
    sb.power_stub(d4, 2, "VBUS_5V", dx=5.08, dy=-5.08)
    or_x = 30.48
    sb.wire(sb.pin_pos(d3, 1), (or_x, 142.24))
    sb.wire(sb.pin_pos(d4, 1), (or_x, 154.94))
    sb.wire((or_x, 142.24), (or_x, 154.94))
    sb.wire((or_x, 142.24), (or_x, 134.62))
    sb.junction((or_x, 142.24))
    sb.power("+5V_SYS", (or_x, 134.62))

    # LDO1: +3V3_MCU
    u2 = sb.place("U2", "AMS1117_3V3", "AMS1117-3.3", 96.52, 147.32,
                  footprint="Package_TO_SOT_SMD:SOT-223-3_TabPin2", mpn="AMS1117-3.3", lcsc="C6186", desc="1A 3.3V LDO for ESP32-S3 + Cam I/O")
    c10 = sb.place("C10", "C_V", "10uF", 73.66, 154.94,
                   footprint="Capacitor_SMD:C_0805_2012Metric", mpn="CL21A106KAYNNNE", lcsc="C15850", desc="LDO1 In")
    c11 = sb.place("C11", "C_V", "22uF", 121.92, 154.94,
                   footprint="Capacitor_SMD:C_1206_3216Metric", mpn="CL31A226KPHNNNE", lcsc="C12891", desc="LDO1 Out")
    c12 = sb.place("C12", "C_V", "100nF", 134.62, 154.94,
                   footprint="Capacitor_SMD:C_0603_1608Metric", mpn="CL10B104KB8NNNC", lcsc="C14663", desc="LDO1 HF")
    sb.power_stub(u2, 3, "+5V_SYS", dx=-5.08, dy=-5.08)
    sb.power_stub(u2, 1, "GND", dy=5.08, is_gnd=True)
    sb.power_stub(u2, 2, "+3V3_MCU", dx=5.08, dy=-5.08)
    sb.power_stub(c10, 1, "+5V_SYS", dy=-5.08)
    sb.power_stub(c10, 2, "GND", dy=2.54, is_gnd=True)
    for c in (c11, c12):
        sb.power_stub(c, 1, "+3V3_MCU", dy=-5.08)
        sb.power_stub(c, 2, "GND", dy=2.54, is_gnd=True)

    r9 = sb.place("R9", "R_V", "470R", 154.94, 144.78,
                  footprint="Resistor_SMD:R_0603_1608Metric", mpn="RC0603FR-07470RL", lcsc="C23179", desc="PWR LED Res")
    led1 = sb.place("LED1", "LED_V", "GRN_PWR", 154.94, 160.02,
                    footprint="LED_SMD:LED_0805_2012Metric", mpn="KT-0805G", lcsc="C2297", desc="RX Power OK LED")
    sb.power_stub(r9, 1, "+3V3_MCU", dy=-5.08)
    sb.wire(sb.pin_pos(r9, 2), sb.pin_pos(led1, 2))
    sb.power_stub(led1, 1, "GND", dy=2.54, is_gnd=True)

    # LDO2: +3V3_RF (Dedicated Ultra-Clean RF Rail for E22-400M22S + E01-ML01SP4)
    u3 = sb.place("U3", "AMS1117_3V3", "AMS1117-3.3", 96.52, 193.04,
                  footprint="Package_TO_SOT_SMD:SOT-223-3_TabPin2", mpn="AMS1117-3.3", lcsc="C6186", desc="1A 3.3V Low-Noise RF LDO")
    c13 = sb.place("C13", "C_V", "10uF", 73.66, 200.66,
                   footprint="Capacitor_SMD:C_0805_2012Metric", mpn="CL21A106KAYNNNE", lcsc="C15850", desc="RF LDO In")
    c14 = sb.place("C14", "C_V", "22uF", 121.92, 200.66,
                   footprint="Capacitor_SMD:C_1206_3216Metric", mpn="CL31A226KPHNNNE", lcsc="C12891", desc="RF LDO Out")
    c15 = sb.place("C15", "C_V", "100nF", 134.62, 200.66,
                   footprint="Capacitor_SMD:C_0603_1608Metric", mpn="CL10B104KB8NNNC", lcsc="C14663", desc="RF LDO HF")
    c16 = sb.place("C16", "C_V", "33pF", 147.32, 200.66,
                   footprint="Capacitor_SMD:C_0603_1608Metric", mpn="CL10C330JB8NNNC", lcsc="C1663", desc="RF LDO 433MHz/2.4G Bypass")
    sb.power_stub(u3, 3, "+5V_MAIN", dx=-5.08, dy=-5.08)
    sb.power_stub(u3, 1, "GND", dy=5.08, is_gnd=True)
    sb.power_stub(u3, 2, "+3V3_RF", dx=5.08, dy=-5.08)
    sb.power_stub(c13, 1, "+5V_MAIN", dy=-5.08)
    sb.power_stub(c13, 2, "GND", dy=2.54, is_gnd=True)
    for c in (c14, c15, c16):
        sb.power_stub(c, 1, "+3V3_RF", dy=-5.08)
        sb.power_stub(c, 2, "GND", dy=2.54, is_gnd=True)

    # LDO3 (+2V8_CAM AVDD) & LDO4 (+1V2_CAM DVDD) for OV2640
    u5 = sb.place("U5", "ME6211_SOT23_5", "ME6211C28M5G", 40.64, 243.84,
                  footprint="Package_TO_SOT_SMD:SOT-23-5", mpn="ME6211C28M5G-N", lcsc="C82941", desc="2.8V Low-Noise Camera AVDD LDO")
    sb.bus_pins_to_rail(u5, [1, 3], bus_x=25.4, rail_name="+3V3_MCU", tail_dy=5.08)
    sb.power_stub(u5, 2, "GND", dy=5.08, is_gnd=True)
    sb.power_stub(u5, 5, "+2V8_CAM", dx=5.08, dy=-5.08)
    sb.no_connect(u5, 4)
    c17 = sb.place("C17", "C_V", "1uF", 66.04, 251.46,
                   footprint="Capacitor_SMD:C_0603_1608Metric", mpn="CL10A105KB8NNNC", lcsc="C15849", desc="2.8V Out Cap")
    c18 = sb.place("C18", "C_V", "100nF", 76.2, 251.46,
                   footprint="Capacitor_SMD:C_0603_1608Metric", mpn="CL10B104KB8NNNC", lcsc="C14663", desc="2.8V HF Bypass")
    for c in (c17, c18):
        sb.power_stub(c, 1, "+2V8_CAM", dy=-5.08)
        sb.power_stub(c, 2, "GND", dy=2.54, is_gnd=True)

    u6 = sb.place("U6", "ME6211_SOT23_5", "ME6211C12M5G", 109.22, 243.84,
                  footprint="Package_TO_SOT_SMD:SOT-23-5", mpn="ME6211C12M5G-N", lcsc="C82936", desc="1.2V Camera Core DVDD LDO")
    sb.bus_pins_to_rail(u6, [1, 3], bus_x=93.98, rail_name="+3V3_MCU", tail_dy=5.08)
    sb.power_stub(u6, 2, "GND", dy=5.08, is_gnd=True)
    sb.power_stub(u6, 5, "+1V2_CAM", dx=5.08, dy=-5.08)
    sb.no_connect(u6, 4)
    c19 = sb.place("C19", "C_V", "1uF", 134.62, 251.46,
                   footprint="Capacitor_SMD:C_0603_1608Metric", mpn="CL10A105KB8NNNC", lcsc="C15849", desc="1.2V Out Cap")
    c20 = sb.place("C20", "C_V", "100nF", 144.78, 251.46,
                   footprint="Capacitor_SMD:C_0603_1608Metric", mpn="CL10B104KB8NNNC", lcsc="C14663", desc="1.2V HF Bypass")
    for c in (c19, c20):
        sb.power_stub(c, 1, "+1V2_CAM", dy=-5.08)
        sb.power_stub(c, 2, "GND", dy=2.54, is_gnd=True)

    # 4x M3 Drone Frame Mounting Holes
    for idx, hx in enumerate((162.56, 172.72, 182.88, 193.04), start=1):
        h = sb.place(f"H{idx}", "MH_M3", "M3_GND", hx, 251.46,
                     footprint="MountingHole:MountingHole_3.2mm_M3_DIN965_Pad", mpn="M3_STANDOFF", lcsc="", desc="M3 Drone Frame Mounting Hole")
        sb.power_stub(h, 1, "GND", dx=2.54, dy=7.62, is_gnd=True)

    # =========================================================================
    # BLOCK 3: ESP32-S3-WROOM-1-N16R8 + RESET/BOOT + USB-C PROGRAMMING PORT
    # =========================================================================
    sb.box(203.2, 12.7, 309.88, 281.94, "3. MCU: ESP32-S3-N16R8 + USB-C PROGRAMMING PORT")

    u4 = sb.place("U4", "ESP32_S3_RX", "ESP32-S3-WROOM-1-N16R8", 256.54, 58.42,
                  footprint="RF_Module:ESP32-S3-WROOM-1",
                  mpn="ESP32-S3-WROOM-1-N16R8", lcsc="C2913202", desc="Dual-Core 240MHz MCU 16MB Flash 8MB PSRAM")
    sb.power_stub(u4, 2, "+3V3_MCU", dx=-7.62, dy=-5.08)
    sb.net_stub(u4, 3, "ESP_EN", dx=-7.62, global_label=True)
    sb.net_stub(u4, 27, "ESP_BOOT", dx=-7.62, global_label=True)
    sb.net_stub(u4, 39, "VBAT_ADC", dx=-7.62, global_label=True)
    sb.net_stub(u4, 13, "ESP_USB_DN", dx=-7.62, global_label=True)
    sb.net_stub(u4, 14, "ESP_USB_DP", dx=-7.62, global_label=True)
    sb.net_stub(u4, 22, "SPI_SCK", dx=-7.62, global_label=True)
    sb.net_stub(u4, 23, "SPI_MOSI", dx=-7.62, global_label=True)
    sb.net_stub(u4, 25, "SPI_MISO", dx=-7.62, global_label=True)
    sb.net_stub(u4, 38, "LORA_NSS", dx=-7.62, global_label=True)
    sb.net_stub(u4, 15, "LORA_BUSY", dx=-7.62, global_label=True)
    sb.net_stub(u4, 24, "LORA_DIO1", dx=-7.62, global_label=True)
    sb.net_stub(u4, 35, "NRF_CSN", dx=-7.62, global_label=True)
    sb.net_stub(u4, 34, "NRF_CE", dx=-7.62, global_label=True)
    sb.net_stub(u4, 31, "CH1_RAW", dx=-7.62, global_label=True)
    sb.net_stub(u4, 32, "CH2_RAW", dx=-7.62, global_label=True)
    sb.net_stub(u4, 33, "CH3_RAW", dx=-7.62, global_label=True)
    sb.bus_pins_to_rail(u4, [1, 40, 41], bus_x=232.41, rail_name="GND", is_gnd=True, tail_dy=2.54)

    # Right side: CH4-6 + OV2640 Camera 14-pin bus
    sb.net_stub(u4, 26, "CH4_RAW", dx=7.62, global_label=True)
    sb.net_stub(u4, 37, "CH5_TX0", dx=7.62, global_label=True)
    sb.net_stub(u4, 36, "CH6_RX0", dx=7.62, global_label=True)
    sb.net_stub(u4, 4, "CAM_SIOD", dx=7.62, global_label=True)
    sb.net_stub(u4, 5, "CAM_SIOC", dx=7.62, global_label=True)
    sb.net_stub(u4, 6, "CAM_VSYNC", dx=7.62, global_label=True)
    sb.net_stub(u4, 7, "CAM_HREF", dx=7.62, global_label=True)
    sb.net_stub(u4, 8, "CAM_XCLK", dx=7.62, global_label=True)
    sb.net_stub(u4, 21, "CAM_PCLK", dx=7.62, global_label=True)
    sb.net_stub(u4, 9, "CAM_D7", dx=7.62, global_label=True)
    sb.net_stub(u4, 10, "CAM_D6", dx=7.62, global_label=True)
    sb.net_stub(u4, 11, "CAM_D5", dx=7.62, global_label=True)
    sb.net_stub(u4, 12, "CAM_D4", dx=7.62, global_label=True)
    sb.net_stub(u4, 17, "CAM_D3", dx=7.62, global_label=True)
    sb.net_stub(u4, 18, "CAM_D2", dx=7.62, global_label=True)
    sb.net_stub(u4, 19, "CAM_D1", dx=7.62, global_label=True)
    sb.net_stub(u4, 20, "CAM_D0", dx=7.62, global_label=True)
    for ncp in (28, 29, 30, 16):
        sb.no_connect(u4, ncp)

    # Local caps + EN RC + RESET/BOOT buttons
    c21 = sb.place("C21", "C_V", "22uF", 213.36, 121.92,
                   footprint="Capacitor_SMD:C_0805_2012Metric", mpn="CL21A226MAQNNNE", lcsc="C45783", desc="ESP32 Local Bulk")
    c22 = sb.place("C22", "C_V", "100nF", 226.06, 121.92,
                   footprint="Capacitor_SMD:C_0603_1608Metric", mpn="CL10B104KB8NNNC", lcsc="C14663", desc="ESP32 Local HF")
    for c in (c21, c22):
        sb.power_stub(c, 1, "+3V3_MCU", dy=-5.08)
        sb.power_stub(c, 2, "GND", dy=2.54, is_gnd=True)

    r10 = sb.place("R10", "R_V", "10k", 243.84, 114.3,
                   footprint="Resistor_SMD:R_0603_1608Metric", mpn="RC0603FR-0710KL", lcsc="C25804", desc="EN Pull-Up")
    c23 = sb.place("C23", "C_V", "1uF", 243.84, 129.54,
                   footprint="Capacitor_SMD:C_0603_1608Metric", mpn="CL10A105KB8NNNC", lcsc="C15849", desc="EN Reset RC Delay")
    sw1 = sb.place("SW1", "SW_V", "RESET", 256.54, 129.54,
                   footprint="Button_Switch_SMD:SW_SPST_TL3342", mpn="TS-1187A-B-A-B", lcsc="C318884", desc="Reset Tactile Switch")
    sb.power_stub(r10, 1, "+3V3_MCU", dy=-5.08)
    en_n = (243.84, 121.92)
    sb.wire(sb.pin_pos(r10, 2), en_n)
    sb.wire(en_n, sb.pin_pos(c23, 1))
    sb.wire(en_n, (256.54, 121.92))
    sb.wire((256.54, 121.92), sb.pin_pos(sw1, 1))
    sb.junction(en_n)
    sb.label("ESP_EN", en_n, angle=180, global_label=True)
    sb.power_stub(c23, 2, "GND", dy=2.54, is_gnd=True)
    sb.power_stub(sw1, 2, "GND", dy=2.54, is_gnd=True)

    r11 = sb.place("R11", "R_V", "10k", 276.86, 114.3,
                   footprint="Resistor_SMD:R_0603_1608Metric", mpn="RC0603FR-0710KL", lcsc="C25804", desc="BOOT Pull-Up")
    sw2 = sb.place("SW2", "SW_V", "BOOT", 276.86, 129.54,
                   footprint="Button_Switch_SMD:SW_SPST_TL3342", mpn="TS-1187A-B-A-B", lcsc="C318884", desc="BOOT Switch")
    sb.power_stub(r11, 1, "+3V3_MCU", dy=-5.08)
    sb.wire(sb.pin_pos(r11, 2), sb.pin_pos(sw2, 1))
    sb.label("ESP_BOOT", (276.86, 121.92), global_label=True)
    sb.power_stub(sw2, 2, "GND", dy=2.54, is_gnd=True)

    # USB-C Programming Port inside Block 3 middle (leaves generous 68mm room for 6-CH PWM below!)
    j2 = sb.place("J2", "USB_C_16P", "TYPE-C-31-M-12", 223.52, 175.26,
                  footprint="Connector_USB:USB_C_Receptacle_HRO_TYPE-C-31-M-12",
                  mpn="HRO TYPE-C-31-M-12", lcsc="C165948", desc="USB-C Firmware Flash/Debug Port")
    sb.bus_pins_to_rail(j2, ["A1", "B12", "B1", "A12", "S1"], bus_x=208.28, rail_name="GND", is_gnd=True, tail_dy=2.54)
    vbus_t = sb.bus_pins_to_rail(j2, ["A4", "B9", "B4", "A9"], bus_x=238.76, rail_name="VBUS_5V", tail_dy=5.08)
    sb.pwr_flag(vbus_t, dx=12.7, dy=0.0)
    sb.bus_pins_to_rail(j2, ["A6", "B6"], bus_x=243.84, rail_name="USB_DP_CONN", tail_dy=0.0)
    sb.bus_pins_to_rail(j2, ["A7", "B7"], bus_x=246.38, rail_name="USB_DN_CONN", tail_dy=0.0)
    r12 = sb.place("R12", "R_V", "5.1k", 243.84, 195.58,
                   footprint="Resistor_SMD:R_0603_1608Metric", mpn="RC0603FR-075K1L", lcsc="C23186", desc="CC1 5.1k")
    r13 = sb.place("R13", "R_V", "5.1k", 254.0, 195.58,
                   footprint="Resistor_SMD:R_0603_1608Metric", mpn="RC0603FR-075K1L", lcsc="C23186", desc="CC2 5.1k")
    sb.wire_ortho(sb.pin_pos(j2, "A5"), sb.pin_pos(r12, 1))
    sb.wire_ortho(sb.pin_pos(j2, "B5"), sb.pin_pos(r13, 1))
    sb.power_stub(r12, 2, "GND", dy=2.54, is_gnd=True)
    sb.power_stub(r13, 2, "GND", dy=2.54, is_gnd=True)
    sb.no_connect(j2, "A8")
    sb.no_connect(j2, "B8")

    u9 = sb.place("U9", "USBLC6_2SC6", "USBLC6-2SC6", 271.78, 172.72,
                  footprint="Package_TO_SOT_SMD:SOT-23-6", mpn="USBLC6-2SC6", lcsc="C7519", desc="USB ESD Protection")
    r14 = sb.place("R14", "R_H", "22R", 292.1, 167.64,
                   footprint="Resistor_SMD:R_0603_1608Metric", mpn="RC0603FR-0722RL", lcsc="C23345", desc="USB D-")
    r15 = sb.place("R15", "R_H", "22R", 292.1, 175.26,
                   footprint="Resistor_SMD:R_0603_1608Metric", mpn="RC0603FR-0722RL", lcsc="C23345", desc="USB D+")
    sb.net_stub(u9, 1, "USB_DN_CONN", dx=-5.08)
    sb.net_stub(u9, 3, "USB_DP_CONN", dx=-5.08)
    sb.power_stub(u9, 2, "GND", dx=-5.08, dy=5.08, is_gnd=True)
    sb.power_stub(u9, 5, "VBUS_5V", dx=2.54, dy=7.62)
    sb.wire_ortho(sb.pin_pos(u9, 6), sb.pin_pos(r14, 1))
    sb.wire_ortho(sb.pin_pos(u9, 4), sb.pin_pos(r15, 1))
    sb.net_stub(r14, 2, "ESP_USB_DN", dx=2.54, global_label=True)
    sb.net_stub(r15, 2, "ESP_USB_DP", dx=2.54, global_label=True)

    # 6-CH RC PWM Servo/ESC Header (J3) + Protection Resistors (R21..R27) + FC UART (J5)
    sb.note("6-CH PWM OUTPUTS (330R SERIES ESD) & FC UART", 205.74, 213.36, 1.35, True)
    j3 = sb.place("J3", "RC_6CH_3X6", "RC_6CH_PWM", 284.48, 246.38,
                  footprint="drone_rf:PinHeader_3x06_P2.54mm_Vertical",
                  mpn="HDR-3X6-2.54", lcsc="C2897430", desc="6-Channel Drone PWM Servo/ESC Header (SIG/5V/GND)")
    sb.bus_pins_to_rail(j3, [7, 8, 9, 10, 11, 12], bus_x=299.72, rail_name="+5V_MAIN", tail_dy=2.54)
    sb.bus_pins_to_rail(j3, [13, 14, 15, 16, 17, 18], bus_x=304.8, rail_name="GND", is_gnd=True, tail_dy=2.54)
    pwm_rows = [
        (1, "CH1_RAW", "R22", 228.60, 269.24),
        (2, "CH2_RAW", "R23", 236.22, 266.70),
        (3, "CH3_RAW", "R24", 243.84, 264.16),
        (4, "CH4_RAW", "R25", 251.46, 264.16),
        (5, "CH5_TX0", "R26", 259.08, 266.70),
        (6, "CH6_RX0", "R27", 266.70, 269.24),
    ]
    for idx, raw_net, rref, ry, jog_x in pwm_rows:
        p_j3 = sb.pin_pos(j3, idx)
        rr = sb.place(rref, "R_H", "330R", 256.54, ry,
                      footprint="Resistor_SMD:R_0603_1608Metric", mpn="RC0603FR-07330RL", lcsc="C23138", desc=f"CH{idx} PWM Protection Resistor")
        p_r2 = sb.pin_pos(rr, 2)
        sb.wire(p_r2, (jog_x, p_r2[1]))
        sb.wire((jog_x, p_r2[1]), (jog_x, p_j3[1]))
        sb.wire((jog_x, p_j3[1]), p_j3)
        sb.net_stub(rr, 1, raw_net, dx=-2.54, global_label=True)
    # R21 10k pull-down on IO45 (CH4_RAW) -> guarantees 3.3V flash strap + motors OFF at reset!
    r21 = sb.place("R21", "R_V", "10k", 226.06, 269.24,
                   footprint="Resistor_SMD:R_0603_1608Metric", mpn="RC0603FR-0710KL", lcsc="C25804", desc="CH4/IO45 Strap & ESC Safe Pull-Down")
    sb.net_stub(r21, 1, "CH4_RAW", dx=0, dy=-2.54, global_label=True)
    sb.power_stub(r21, 2, "GND", dy=2.54, is_gnd=True)

    # FC UART (CRSF/SBUS/Debug) 4-pin header (Pin 2 GND drops cleanly below P4!)
    j5 = sb.place("J5", "HDR_1X4", "FC_UART_CRSF", 231.14, 238.76,
                  footprint="Connector_PinHeader_2.54mm:PinHeader_1x04_P2.54mm_Vertical",
                  mpn="HDR-1X4-2.54", lcsc="C2897425", desc="Flight Controller CRSF/SBUS/UART0 Header")
    sb.power_stub(j5, 1, "+5V_MAIN", dx=-5.08, dy=-5.08)
    sb.power_stub(j5, 2, "GND", dx=-15.24, dy=7.62, is_gnd=True)
    sb.net_stub(j5, 3, "CH5_TX0", dx=-5.08, global_label=True)
    sb.net_stub(j5, 4, "CH6_RX0", dx=-5.08, global_label=True)

    # =========================================================================
    # BLOCK 4: DUAL COMPACT RF (E22-400M22S 433MHz + E01-ML01SP4 2.4GHz PA+LNA)
    # =========================================================================
    sb.box(314.96, 12.7, 408.94, 154.94, "4. COMPACT DUAL RF: E22-400M22S (433M) + E01-ML01SP4 (2.4G)")

    # E22-400M22S (433MHz 160mW, 3.3V!)
    u7 = sb.place("U7", "E22_400M22S", "E22-400M22S", 353.06, 48.26,
                  footprint="drone_rf:E22-400M22S",
                  mpn="EBYTE E22-400M22S", lcsc="C492438", desc="Compact SX1268 433MHz 22dBm (160mW) SPI SMD IPEX")
    sb.power_stub(u7, 9, "+3V3_RF", dx=-5.08, dy=-5.08)
    sb.net_stub(u7, 19, "LORA_NSS", dx=-7.62, global_label=True)
    sb.net_stub(u7, 18, "SPI_SCK", dx=-7.62, global_label=True)
    sb.net_stub(u7, 17, "SPI_MOSI", dx=-7.62, global_label=True)
    sb.net_stub(u7, 16, "SPI_MISO", dx=-7.62, global_label=True)
    sb.net_stub(u7, 15, "ESP_EN", dx=-7.62, global_label=True)
    sb.net_stub(u7, 14, "LORA_BUSY", dx=-7.62, global_label=True)
    sb.net_stub(u7, 13, "LORA_DIO1", dx=-7.62, global_label=True)
    # Fail-safe hardware RF switch: DIO2 -> TXEN; Q2 (2N7002) inverts TXEN -> RXEN!
    p7 = sb.pin_pos(u7, 7)
    p8 = sb.pin_pos(u7, 8)
    txsw_x = round(p7[0] - 5.08, 2)
    sb.wire(p7, (txsw_x, p7[1]))
    sb.wire(p8, (txsw_x, p8[1]))
    sb.wire((txsw_x, p7[1]), (txsw_x, p8[1]))
    sb.wire((txsw_x, p7[1]), (round(txsw_x - 2.54, 2), p7[1]))
    sb.junction((txsw_x, p7[1]))
    sb.label("LORA_TX_SW", (round(txsw_x - 2.54, 2), p7[1]), angle=180)
    sb.net_stub(u7, 6, "LORA_RX_SW", dx=-7.62)
    sb.no_connect(u7, 21)  # Using factory-fitted onboard IPEX connector for drone dipole!
    sb.bus_pins_to_rail(u7, [1, 2, 3, 4, 5, 10, 11, 12, 20, 22], bus_x=373.38, rail_name="GND", is_gnd=True, tail_dy=5.08)

    # Hardware inverter Q2 (2N7002) + R20 (10k) for RXEN = !TXEN
    q2 = sb.place("Q2", "NMOS_SOT23", "2N7002", 391.16, 53.34,
                  footprint="Package_TO_SOT_SMD:SOT-23", mpn="2N7002", lcsc="C8545", desc="Fail-safe TXEN->!RXEN Inverter")
    r20 = sb.place("R20", "R_V", "10k", 398.78, 35.56,
                   footprint="Resistor_SMD:R_0603_1608Metric", mpn="RC0603FR-0710KL", lcsc="C25804", desc="RXEN Pull-Up")
    sb.net_stub(q2, 1, "LORA_TX_SW", dx=-2.54)
    sb.power_stub(q2, 2, "GND", dy=5.08, is_gnd=True)
    sb.power_stub(r20, 1, "+3V3_RF", dy=-2.54)
    sb.wire_ortho(sb.pin_pos(q2, 3), sb.pin_pos(r20, 2))
    sb.label("LORA_RX_SW", (398.78, 45.72), angle=0)

    # Local decoupling for E22-400M22S
    c24 = sb.place("C24", "C_V", "10uF", 386.08, 86.36,
                   footprint="Capacitor_SMD:C_0805_2012Metric", mpn="CL21A106KAYNNNE", lcsc="C15850", desc="E22 Local Tank Cap")
    c25 = sb.place("C25", "C_V", "100nF", 398.78, 86.36,
                   footprint="Capacitor_SMD:C_0603_1608Metric", mpn="CL10B104KB8NNNC", lcsc="C14663", desc="E22 HF Bypass")
    for c in (c24, c25):
        sb.power_stub(c, 1, "+3V3_RF", dy=-5.08)
        sb.power_stub(c, 2, "GND", dy=2.54, is_gnd=True)

    # E01-ML01SP4 (2.4GHz 100mW PA+LNA SMD IPEX, 2Mbps FPV Video TX)
    fb1 = sb.place("FB1", "FB_H", "120R_2A", 332.74, 99.06,
                   footprint="Inductor_SMD:L_0805_2012Metric", mpn="BLM21PG121SN1D", lcsc="C1017", desc="RF2 Ferrite Isolation Bead")
    sb.power_stub(fb1, 1, "+3V3_RF", dx=-5.08, dy=-2.54)
    sb.net_stub(fb1, 2, "VCC_NRF", dx=5.08)

    u8 = sb.place("U8", "E01_ML01SP4", "E01-ML01SP4", 355.6, 127.0,
                  footprint="drone_rf:E01-ML01SP4",
                  mpn="EBYTE E01-ML01SP4", lcsc="C97340", desc="Compact 2.4GHz 100mW nRF24L01+ PA+LNA SMD IPEX (FPV TX)")
    sb.net_stub(u8, 1, "VCC_NRF", dx=-7.62)
    sb.net_stub(u8, 2, "NRF_CE", dx=-7.62, global_label=True)
    sb.net_stub(u8, 3, "NRF_CSN", dx=-7.62, global_label=True)
    sb.net_stub(u8, 4, "SPI_SCK", dx=-7.62, global_label=True)
    sb.net_stub(u8, 5, "SPI_MOSI", dx=-7.62, global_label=True)
    sb.net_stub(u8, 6, "SPI_MISO", dx=-7.62, global_label=True)
    sb.no_connect(u8, 7)
    sb.bus_pins_to_rail(u8, [8, 9, 10], bus_x=375.92, rail_name="GND", is_gnd=True, tail_dy=5.08)

    c26 = sb.place("C26", "C_V", "10uF", 386.08, 124.46,
                   footprint="Capacitor_SMD:C_0805_2012Metric", mpn="CL21A106KAYNNNE", lcsc="C15850", desc="nRF24 PA Tank Cap")
    c27 = sb.place("C27", "C_V", "100nF", 398.78, 124.46,
                   footprint="Capacitor_SMD:C_0603_1608Metric", mpn="CL10B104KB8NNNC", lcsc="C14663", desc="nRF24 HF Bypass")
    for c in (c26, c27):
        sb.net_stub(c, 1, "VCC_NRF", dx=0, dy=-2.54)
        sb.power_stub(c, 2, "GND", dy=2.54, is_gnd=True)

    # =========================================================================
    # BLOCK 5: OV2640 2MP FPV CAMERA (24-PIN 0.5mm FPC, Above Title Block!)
    # =========================================================================
    sb.box(314.96, 160.02, 408.94, 251.46, "5. OV2640 2MP FPV CAMERA (24-PIN 0.5mm FPC)")

    j4 = sb.place("J4", "OV2640_FPC24", "FH12-24S-0.5SH", 355.6, 200.66,
                  footprint="Connector_FFC-FPC:Hirose_FH12-24S-0.5SH_1x24-1MP_P0.50mm_Horizontal",
                  mpn="Hirose FH12-24S-0.5SH", lcsc="C2856812", desc="OV2640 24-pin 0.5mm Bottom-Contact FPC Socket")
    # Left DVP + SCCB signals
    for pnum, net in [
        (22, "CAM_SIOD"), (20, "CAM_SIOC"), (18, "CAM_VSYNC"), (16, "CAM_HREF"),
        (12, "CAM_XCLK"), (8, "CAM_PCLK"), (13, "CAM_D7"), (11, "CAM_D6"),
        (9, "CAM_D5"), (7, "CAM_D4"), (5, "CAM_D3"), (3, "CAM_D2"),
        (4, "CAM_D1"), (6, "CAM_D0")
    ]:
        sb.net_stub(j4, pnum, net, dx=-7.62, global_label=True)

    # Right power, reset, pwdn, gnd, nc
    sb.power_stub(j4, 14, "+3V3_MCU", dx=7.62, dy=-5.08)
    sb.power_stub(j4, 21, "+2V8_CAM", dx=12.7, dy=-2.54)
    sb.power_stub(j4, 15, "+1V2_CAM", dx=17.78, dy=0)
    sb.net_stub(j4, 19, "CAM_RST", dx=5.08)
    sb.net_stub(j4, 17, "CAM_PWDN", dx=5.08)
    sb.bus_pins_to_rail(j4, [10, 23, "MP"], bus_x=378.46, rail_name="GND", is_gnd=True, tail_dy=5.08)
    for ncp in (1, 2, 24):
        sb.no_connect(j4, ncp)

    # Camera support passives (PWDN pull-down, RESET RC, SIOD/SIOC 4.7k pull-ups)
    r28 = sb.place("R28", "R_V", "10k", 386.08, 236.22,
                   footprint="Resistor_SMD:R_0603_1608Metric", mpn="RC0603FR-0710KL", lcsc="C25804", desc="CAM PWDN Pull-Down (Active)")
    sb.net_stub(r28, 1, "CAM_PWDN", dx=0, dy=-2.54)
    sb.power_stub(r28, 2, "GND", dy=2.54, is_gnd=True)

    r29 = sb.place("R29", "R_V", "10k", 396.24, 226.06,
                   footprint="Resistor_SMD:R_0603_1608Metric", mpn="RC0603FR-0710KL", lcsc="C25804", desc="CAM RESET Pull-Up")
    c28 = sb.place("C28", "C_V", "100nF", 396.24, 241.3,
                   footprint="Capacitor_SMD:C_0603_1608Metric", mpn="CL10B104KB8NNNC", lcsc="C14663", desc="CAM RESET RC Cap")
    sb.power_stub(r29, 1, "+3V3_MCU", dy=-2.54)
    sb.wire(sb.pin_pos(r29, 2), sb.pin_pos(c28, 1))
    sb.label("CAM_RST", sb.pin_pos(c28, 1))
    sb.power_stub(c28, 2, "GND", dy=2.54, is_gnd=True)

    r30 = sb.place("R30", "R_V", "4.7k", 322.58, 236.22,
                   footprint="Resistor_SMD:R_0603_1608Metric", mpn="RC0603FR-074K7L", lcsc="C23162", desc="CAM SIOC Pull-Up")
    r31 = sb.place("R31", "R_V", "4.7k", 335.28, 236.22,
                   footprint="Resistor_SMD:R_0603_1608Metric", mpn="RC0603FR-074K7L", lcsc="C23162", desc="CAM SIOD Pull-Up")
    sb.power_stub(r30, 1, "+3V3_MCU", dy=-2.54)
    sb.net_stub(r30, 2, "CAM_SIOC", dx=0, dy=2.54, global_label=True)
    sb.power_stub(r31, 1, "+3V3_MCU", dy=-2.54)
    sb.net_stub(r31, 2, "CAM_SIOD", dx=0, dy=2.54, global_label=True)

    sch_path = sb.write(OUT_DIR)
    net_xml = os.path.join(OUT_DIR, "reports", "rx_netlist.xml")
    svg_dir = os.path.join(OUT_DIR, "renders")
    pdf_out = os.path.join(OUT_DIR, "renders", "rx_schematic.pdf")

    subprocess.run(["kicad-cli", "sch", "export", "netlist", "--format", "kicadxml", "-o", net_xml, sch_path], check=True)
    subprocess.run(["kicad-cli", "sch", "export", "svg", "-o", svg_dir, sch_path], check=True)
    subprocess.run(["kicad-cli", "sch", "export", "pdf", "-o", pdf_out, sch_path], check=True)
    subprocess.run(["pdftoppm", "-png", "-r", "220", "-singlefile", pdf_out, os.path.join(svg_dir, "rx_schematic")], check=True)

    bom_meta = [
        {
            "ref": p["ref"], "value": p["value"], "footprint": p["footprint"],
            "mpn": p["mpn"], "lcsc": p["lcsc"], "desc": p["desc"]
        }
        for p in sb.placements if p["on_board"]
    ]
    with open(os.path.join(OUT_DIR, "reports", "rx_bom_meta.json"), "w", encoding="utf-8") as f:
        json.dump(bom_meta, f, indent=2)
    print(f"RX schematic complete: {len(bom_meta)} board parts")


if __name__ == "__main__":
    build_rx()
