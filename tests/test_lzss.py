"""Hand-authored vectors, adversarial bounds and synthetic compression data."""
import random
import struct
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from sf3patch.lzss import compress, decompress


class LzssTests(unittest.TestCase):
    def test_hand_authored_overlap_terminator_and_trailing_data(self):
        # Literal AB, copy 5 words from distance 1, then end at the third flag.
        vector = struct.pack('>4H', 0x6000, 0x4142, 0x0023, 0)
        raw, consumed = decompress(vector + b'trailing', max_output=12)
        self.assertEqual(raw, b'AB' * 6)
        self.assertEqual(consumed, 8)
        self.assertEqual(decompress(b'\x80\x00\x00\x00', max_output=0), (b'', 4))

    def test_references_truncation_and_output_bounds_are_rejected(self):
        for vector in (b'', b'\0', b'\0\0', struct.pack('>2H', 0x8000, 0x0021),
                       struct.pack('>3H', 0x4000, 1, 0x0001)):
            with self.assertRaises(ValueError):
                decompress(vector)
        with self.assertRaisesRegex(ValueError, 'bound'):
            decompress(struct.pack('>4H', 0x6000, 0x4142, 0x0023, 0), max_output=10)
        with self.assertRaises(ValueError):
            compress(b'odd')

    def test_random_and_repetitive_streams_roundtrip_deterministically(self):
        generator = random.Random(42)
        for raw in (b'', b'AB' * 6000, bytes(range(256)) * 40,
                    bytes(generator.randrange(256) for _ in range(10000))):
            encoded = compress(raw)
            decoded, consumed = decompress(encoded, max_output=len(raw))
            self.assertEqual(decoded, raw)
            self.assertEqual(consumed, len(encoded))
            self.assertEqual(compress(raw), encoded)


if __name__ == '__main__':
    unittest.main()
