/**
 * CRC-16/CCITT-FALSE
 * Polynomial: 0x1021 | Init: 0xFFFF | RefIn: false | RefOut: false | XorOut: 0x0000
 * Check value: crc16CcittFalse(utf8("123456789")) === 0x29B1
 */
export function crc16CcittFalse(data: Uint8Array, offset = 0, length = data.length - offset): number {
  let crc = 0xffff
  const end = offset + length
  for (let i = offset; i < end; i++) {
    crc ^= data[i] << 8
    for (let bit = 0; bit < 8; bit++) {
      if ((crc & 0x8000) !== 0) {
        crc = ((crc << 1) ^ 0x1021) & 0xffff
      } else {
        crc = (crc << 1) & 0xffff
      }
    }
  }
  return crc
}
