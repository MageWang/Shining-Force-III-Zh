"""Independent execution checks for the packed native glyph reader."""
import random
import struct
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from sf3patch.scenario3_font import pack_rows, unpack_rows, unpack_stub, patch_engine


def execute_stub(source):
    code = unpack_stub()
    memory = bytearray(0x3000)
    memory[0x1000:0x1012] = source
    registers = [0x12345678 + i for i in range(16)]
    registers[3], registers[5] = 0x1000, 14
    registers[7] = registers[15] = 0x2000
    before = registers.copy()
    pc, flag = 0, False

    def step(op):
        nonlocal pc, flag
        n, m = (op >> 8) & 15, (op >> 4) & 15
        if op & 0xF000 == 0xE000:
            immediate = op & 255
            registers[n] = immediate if immediate < 128 else immediate - 256
        elif op & 0xF00F == 0x6004:
            value = memory[registers[m]]
            registers[n] = value if value < 128 else value - 256
            registers[m] += 1
        elif op & 0xF00F == 0x600C:
            registers[n] = registers[m] & 255
        elif op & 0xF0FF == 0x4018:
            registers[n] = (registers[n] << 8) & 0xFFFFFFFF
        elif op & 0xF00F == 0x6003:
            registers[n] = registers[m]
        elif op & 0xFF00 == 0xC900:
            registers[0] &= op & 255
        elif op & 0xF00F == 0x200B:
            registers[n] |= registers[m]
        elif op & 0xF00F == 0x2001:
            struct.pack_into('>H', memory, registers[n], registers[m] & 65535)
        elif op & 0xF000 == 0x7000:
            immediate = op & 255
            registers[n] += immediate if immediate < 128 else immediate - 256
        elif op & 0xF0FF == 0x4008:
            registers[n] = (registers[n] << 2) & 0xFFFFFFFF
        elif op & 0xF0FF == 0x4010:
            registers[n] -= 1
            flag = registers[n] == 0
        elif op & 0xFF00 == 0x8B00:
            immediate = op & 255
            if not flag:
                pc += 4 + 2 * (immediate if immediate < 128 else immediate - 256)
                return
        else:
            raise AssertionError(f'Unsupported opcode {op:04X}')
        pc += 2

    for _ in range(1000):
        op = int.from_bytes(code[pc:pc + 2], 'big')
        if op == 0x000B:
            pc += 2
            step(int.from_bytes(code[pc:pc + 2], 'big'))  # RTS delay slot
            break
        step(op)
    else:
        raise AssertionError('Native reader did not return')
    assert registers[3] == 0x1012 and registers[7] == 0x2018
    assert registers[6] == 11 and registers[2] == 12
    assert all(registers[i] == before[i] for i in [4, 5, 8, 9, 10, 11, 12, 13, 14, 15])
    assert memory[0x2018:0x201A] == b'\0\0'
    assert memory[:0x1000] == bytes(0x1000)
    assert memory[0x1012:0x2000] == bytes(0xFEE)
    assert memory[0x201A:] == bytes(0xFE6)
    return list(struct.unpack_from('>12H', memory, 0x2000))


class PackedFontTests(unittest.TestCase):
    def test_native_reader_preserves_every_row_and_caller_state(self):
        rng = random.Random(20261127)
        examples = [[0] * 12, [0xFFF0] * 12, [0x1230, 0xABC0] * 6]
        examples += [[rng.randrange(4096) << 4 for _ in range(12)] for _ in range(1000)]
        for rows in examples:
            packed = pack_rows(rows)
            self.assertEqual(len(packed), 18)
            self.assertEqual(unpack_rows(packed), rows)
            self.assertEqual(execute_stub(packed), rows)

    def test_nonzero_discarded_bits_are_rejected(self):
        for rows in ([0] * 11, [1] * 12, [-16] * 12, [65536] * 12):
            with self.assertRaises(ValueError):
                pack_rows(rows)
        with self.assertRaises(ValueError):
            unpack_rows(bytes(24))

    def test_unknown_engine_cannot_be_patched(self):
        with self.assertRaises(ValueError):
            patch_engine(bytes(20012))


if __name__ == '__main__':
    unittest.main()
