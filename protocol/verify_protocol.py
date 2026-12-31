#!/usr/bin/env python3
"""
Cross-language AERO-LINK v1 Protocol Verifier.
Independently recomputes CRC-16/CCITT-FALSE and binary frame encodings for every
golden vector in protocol/test_vectors.json so both firmware (C++17) and webapp (TS)
can be audited against one ground-truth validator.
"""
import json
import os
import struct
import sys


def crc16_ccitt_false(data: bytes) -> int:
    crc = 0xFFFF
    for b in data:
        crc ^= b << 8
        for _ in range(8):
            if crc & 0x8000:
                crc = ((crc << 1) ^ 0x1021) & 0xFFFF
            else:
                crc = (crc << 1) & 0xFFFF
    return crc


def build_frame(msg_type: int, seq: int, payload: bytes, version: int = 1) -> bytes:
    ver_type = ((version & 0x03) << 6) | (msg_type & 0x3F)
    body = struct.pack("<BBH", ver_type, seq & 0xFF, len(payload)) + payload
    crc = crc16_ccitt_false(body)
    return bytes([0xAA, 0x55]) + body + struct.pack("<H", crc)


def main() -> int:
    vec_path = os.path.join(os.path.dirname(__file__), "test_vectors.json")
    with open(vec_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    check = f"0x{crc16_ccitt_false(b'123456789'):04X}"
    assert check == data["crc"]["check_123456789"] == "0x29B1", f"CRC mismatch: {check}"

    for vec in data["vectors"]:
        mt = vec["msg_type"]
        seq = vec["seq"]
        fields = vec["fields"]
        if mt == 1:
            ch = fields["channels"]
            payload = struct.pack(
                "<6HBBI",
                ch[0], ch[1], ch[2], ch[3], ch[4], ch[5],
                fields["flags"], fields["tx_power_level"], fields["timestamp_ms"],
            )
        elif mt == 2:
            payload = struct.pack(
                "<HHbbBbhhHiHHIBB",
                fields["tx_vbat_mv"], fields["rx_vbat_mv"],
                fields["tx_rssi_dbm"], fields["rx_rssi_dbm"],
                fields["link_quality_pct"], fields["snr_db_x4"],
                fields["roll_deg_x10"], fields["pitch_deg_x10"], fields["yaw_deg_x10"],
                fields["altitude_cm"], fields["speed_cms"], fields["status_flags"],
                fields["echo_timestamp_ms"], fields["tx_packet_loss_pct"], fields["video_fps"],
            )
        elif mt == 3:
            payload = struct.pack(
                "<HBBBHH",
                fields["frame_id"], fields["chunk_idx"], fields["chunk_total"],
                fields["codec"], fields["width"], fields["height"],
            ) + bytes.fromhex(fields["data_hex"])
        elif mt == 4:
            payload = b""
        elif mt == 8:
            payload = fields["text"].encode("utf-8")
        else:
            raise ValueError(f"Unsupported msg_type: {mt}")

        assert len(payload) == vec["payload_len"], f"{vec['name']} payload len mismatch"
        wire_hex = build_frame(mt, seq, payload).hex().upper()
        assert wire_hex == vec["frame_hex"], f"{vec['name']} wire hex mismatch:\n  got: {wire_hex}\n  exp: {vec['frame_hex']}"
        print(f"  [PASS] {vec['name']} ({len(wire_hex)//2} bytes)")

    print(f"ALL {len(data['vectors'])} AERO-LINK v1 GOLDEN VECTORS VERIFIED (CRC-16={check})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
