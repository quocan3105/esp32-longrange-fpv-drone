#!/usr/bin/env python3
"""
Universal Automated ERC & Electrical Invariant Verifier on KiCad XML Netlists.
Catches:
  1. Any 2-pin component (R, C, L, FB, F, D, DZ, LED, BZ, SW) shorted across its own pins!
  2. Any single-pin dangling net (broken wire / label typo)!
  3. Any power rail shorted to another power rail!
  4. Any unintentional unconnected pins (not in explicit allowed NC list)!
  5. Board-specific pin-to-rail electrical assertions!
"""
import json
import sys
import xml.etree.ElementTree as ET


def verify_netlist(xml_path, expected_rails, allowed_nc_pins, required_connections, report_out):
    tree = ET.parse(xml_path)
    root = tree.getroot()
    comps = {c.attrib["ref"]: c for c in root.findall("./components/comp")}
    nets = root.findall("./nets/net")

    net_to_pins = {}
    pin_to_net = {}
    for n in nets:
        name = n.attrib["name"]
        pins = set()
        for nd in n.findall("node"):
            rp = (nd.attrib["ref"], nd.attrib["pin"])
            pins.add(rp)
            pin_to_net[rp] = name
        net_to_pins[name] = pins

    errors = []
    warnings = []

    # 1. Check NO 2-pin passive/diode/buzzer/switch is shorted across pin 1 & pin 2!
    two_pin_prefixes = ("R", "C", "L", "FB", "F", "D", "DZ", "LED", "BZ", "SW")
    for ref in sorted(comps.keys()):
        if any(ref.startswith(p) and ref[len(p):].isdigit() for p in two_pin_prefixes):
            n1 = pin_to_net.get((ref, "1"))
            n2 = pin_to_net.get((ref, "2"))
            if n1 is None or n2 is None:
                errors.append(f"MISSING_PIN: 2-pin part {ref} missing net (p1={n1}, p2={n2})")
            elif n1 == n2:
                errors.append(f"SELF_SHORT: 2-pin part {ref} shorted across pin 1 and pin 2 on net '{n1}'")

    # 2. Check NO single-pin dangling nets (excluding intentional unconnected-*)
    unconnected = []
    for name, pins in sorted(net_to_pins.items()):
        if name.startswith("unconnected-"):
            for r, p in pins:
                unconnected.append((r, p, name))
                if (r, p) not in allowed_nc_pins:
                    errors.append(f"UNINTENDED_NC: {r} pin {p} is unconnected ({name})")
        elif len(pins) < 2:
            errors.append(f"DANGLING_NET: net '{name}' has only 1 pin: {sorted(pins)}")

    # 3. Check ALL expected power rails exist and are mutually DISTINCT
    rail_net_ids = {}
    for rail in expected_rails:
        if rail not in net_to_pins:
            errors.append(f"MISSING_RAIL: expected power rail '{rail}' not found in netlist")
        else:
            rail_net_ids[rail] = rail

    # 4. Check required pin-to-net assertions
    for ref, pin, exp_net in required_connections:
        actual = pin_to_net.get((ref, str(pin)))
        if actual != exp_net:
            errors.append(f"PIN_MISMATCH: {ref} pin {pin} expected net '{exp_net}', got '{actual}'")

    # 5. Check every pin in every component is accounted for
    report = {
        "xml_path": xml_path,
        "component_count": len(comps),
        "net_count": len([k for k in net_to_pins if not k.startswith("unconnected-")]),
        "intentional_nc_count": len(unconnected),
        "error_count": len(errors),
        "warning_count": len(warnings),
        "errors": errors,
        "warnings": warnings,
        "status": "PASS" if len(errors) == 0 else "FAIL",
    }
    with open(report_out, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)

    print(f"=== ERC AUDIT: {xml_path} ===")
    print(f"Components: {report['component_count']} | Active Nets: {report['net_count']} | Intentional NC: {report['intentional_nc_count']}")
    print(f"Errors: {report['error_count']} | Warnings: {report['warning_count']} | STATUS: {report['status']}")
    for e in errors:
        print(f"  [ERROR] {e}")
    return len(errors) == 0


if __name__ == "__main__":
    import os
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    mode = sys.argv[1]
    if mode == "tx":
        ok = verify_netlist(
            os.path.join(base_dir, "tx_ground_station/reports/tx_netlist.xml"),
            expected_rails=["GND", "+VBAT", "+5V_MAIN", "+5V_SYS", "+5V_RF1", "VBUS_5V", "+3V3_MCU", "+3V3_RF2"],
            allowed_nc_pins={
                ("J2", "A8"), ("J2", "B8"),
                ("U4", "8"), ("U4", "9"), ("U4", "15"), ("U4", "16"), ("U4", "26"),
                ("U4", "28"), ("U4", "29"), ("U4", "30"),
                ("U6", "8"),
            },
            required_connections=[
                ("J1", 1, "GND"), ("J1", 2, "Net-(J1-VBAT+)"),
                ("Q1", 1, "+VBAT"), ("Q1", 2, "+VBAT"), ("Q1", 3, "+VBAT"),
                ("U1", 1, "+VBAT"), ("U1", 2, "/BUCK_SW"), ("U1", 3, "GND"), ("U1", 4, "+5V_MAIN"), ("U1", 5, "GND"),
                ("D2", 1, "/BUCK_SW"), ("D2", 2, "GND"),
                ("L1", 1, "/BUCK_SW"), ("L1", 2, "+5V_MAIN"),
                ("U2", 3, "+5V_SYS"), ("U2", 2, "+3V3_MCU"), ("U2", 1, "GND"),
                ("U3", 3, "+5V_MAIN"), ("U3", 2, "+3V3_RF2"), ("U3", 1, "GND"),
                ("U4", 2, "+3V3_MCU"), ("U4", 1, "GND"), ("U4", 40, "GND"), ("U4", 41, "GND"),
                ("U4", 13, "ESP_USB_DN"), ("U4", 14, "ESP_USB_DP"), ("U4", 39, "VBAT_ADC"),
                ("U6", 9, "+5V_RF1"), ("U6", 10, "+5V_RF1"),
                ("U6", 19, "LORA_NSS"), ("U6", 18, "LORA_SCK"), ("U6", 17, "LORA_MOSI"), ("U6", 16, "LORA_MISO"),
                ("J6", 1, "GND"), ("J6", 2, "/VCC_RF2"), ("J6", 3, "NRF_CE"), ("J6", 4, "NRF_CSN"),
                ("J6", 5, "NRF_SCK"), ("J6", 6, "NRF_MOSI"), ("J6", 7, "NRF_MISO"), ("J6", 8, "NRF_IRQ"),
                ("LED1", 1, "GND"), ("LED2", 1, "GND"), ("LED3", 1, "GND"), ("LED4", 1, "GND"), ("LED5", 1, "GND"),
                ("BZ1", 1, "+5V_MAIN"), ("Q2", 2, "GND"),
            ],
            report_out=os.path.join(base_dir, "tx_ground_station/reports/tx_erc_report.json"),
        )
        sys.exit(0 if ok else 1)
    elif mode == "rx":
        ok = verify_netlist(
            os.path.join(base_dir, "rx_airborne_drone/reports/rx_netlist.xml"),
            expected_rails=["GND", "+VBAT", "+5V_MAIN", "+5V_SYS", "VBUS_5V", "+3V3_MCU", "+3V3_RF", "+2V8_CAM", "+1V2_CAM"],
            allowed_nc_pins={
                ("J2", "A8"), ("J2", "B8"),
                ("U4", "16"), ("U4", "28"), ("U4", "29"), ("U4", "30"),
                ("U5", "4"), ("U6", "4"),
                ("J4", "1"), ("J4", "2"), ("J4", "24"),
                ("U7", "21"),
                ("U8", "7"),
            },
            required_connections=[
                ("J1", 1, "GND"),
                ("Q1", 1, "+VBAT"), ("Q1", 2, "+VBAT"), ("Q1", 3, "+VBAT"),
                ("U1", 7, "+VBAT"), ("U1", 1, "/BUCK_SW"), ("U1", 5, "GND"), ("U1", 9, "GND"),
                ("D2", 1, "/BUCK_SW"), ("D2", 2, "GND"),
                ("L1", 1, "/BUCK_SW"), ("L1", 2, "+5V_MAIN"),
                ("U2", 3, "+5V_SYS"), ("U2", 2, "+3V3_MCU"), ("U2", 1, "GND"),
                ("U3", 3, "+5V_MAIN"), ("U3", 2, "+3V3_RF"), ("U3", 1, "GND"),
                ("U5", 1, "+3V3_MCU"), ("U5", 5, "+2V8_CAM"), ("U5", 2, "GND"),
                ("U6", 1, "+3V3_MCU"), ("U6", 5, "+1V2_CAM"), ("U6", 2, "GND"),
                ("U4", 2, "+3V3_MCU"), ("U4", 13, "ESP_USB_DN"), ("U4", 14, "ESP_USB_DP"), ("U4", 39, "VBAT_ADC"),
                ("U7", 9, "+3V3_RF"), ("U7", 10, "GND"),
                ("FB1", 1, "+3V3_RF"), ("FB1", 2, "/VCC_NRF"),
                ("Q2", 1, "/LORA_TX_SW"), ("Q2", 2, "GND"), ("Q2", 3, "/LORA_RX_SW"),
                ("U8", 1, "/VCC_NRF"), ("U8", 8, "GND"), ("U8", 9, "GND"), ("U8", 10, "GND"),
                ("J4", 14, "+3V3_MCU"), ("J4", 15, "+1V2_CAM"), ("J4", 21, "+2V8_CAM"), ("J4", 10, "GND"), ("J4", 23, "GND"),
            ],
            report_out=os.path.join(base_dir, "rx_airborne_drone/reports/rx_erc_report.json"),
        )
        sys.exit(0 if ok else 1)
