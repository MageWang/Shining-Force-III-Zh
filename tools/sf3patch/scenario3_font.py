"""Lossless 12-bit-row S3 font storage and a bounded native SH-2 reader patch."""
import hashlib
import struct

STUB_BYTES = 96
SOURCE_ENGINE_SHA256 = '55e55217e64e2bef9369c60c9d8758acc41c104d7bdbd2cce1dd85ac54407aba'


def unpack_stub():
    # r3: packed source; r7: the caller's existing stack bitmap. Preserve
    # r4/r5/r8..r15; restore the original copy loop's r2=12 and r6=11.
    code = [0xE606]
    loop = len(code) * 2
    code += [0x6134, 0x611C, 0x4118, 0x6034, 0x600C, 0x6203,
             0xC9F0, 0x210B, 0x2711, 0x7702, 0x6023, 0xC90F,
             0x4018, 0x4008, 0x4008, 0x6103, 0x6034, 0x600C,
             0x4008, 0x4008, 0x210B, 0x2711, 0x7702, 0x4610]
    displacement = (loop - (len(code) * 2 + 4)) // 2
    code += [0x8B00 | (displacement & 255), 0xE100, 0x2711, 0xE20C, 0x000B, 0xE60B]
    raw = struct.pack('>' + str(len(code)) + 'H', *code)
    return raw + b'\x00\x09' * ((STUB_BYTES - len(raw)) // 2)


def pack_rows(rows):
    if len(rows) != 12 or any(not 0 <= row <= 65535 or row & 15 for row in rows):
        raise ValueError('Packed font requires twelve rows with zero low four bits')
    packed = bytearray()
    for a, b in zip(rows[0::2], rows[1::2]):
        packed.extend((a >> 8, (a & 240) | (b >> 12), (b >> 4) & 255))
    return bytes(packed)


def unpack_rows(raw):
    if len(raw) != 18:
        raise ValueError('Packed glyph must contain eighteen bytes')
    rows = []
    for x, y, z in zip(raw[0::3], raw[1::3], raw[2::3]):
        rows.extend(((x << 8) | (y & 240), ((y & 15) << 12) | (z << 4)))
    return rows


def patch_engine(original):
    if hashlib.sha256(original).hexdigest() != SOURCE_ENGINE_SHA256:
        raise ValueError('Unsupported Scenario 3 font reader SHA-256')
    patches = [(0x21E0, 'e118', 'e112'),
               (0x21F0, '62f37218e100a00e2211', '71a0410b0009a0160009')]
    result = bytearray(original)
    for offset, before, after in patches:
        if original[offset:offset + len(bytes.fromhex(before))] != bytes.fromhex(before):
            raise ValueError('Unexpected native font reader instructions')
        result[offset:offset + len(bytes.fromhex(after))] = bytes.fromhex(after)
    return bytes(result)
