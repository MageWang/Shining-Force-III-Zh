"""Colour/geometry fixtures and scan false-positive boundaries, without ROMs."""
import struct
import json
import sys
import unittest
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from sf3patch.graphics import png_bytes, region_png, rgb555, validate_profile
from sf3_audit_nonx5 import ascii_candidates


class SpritePreviewTests(unittest.TestCase):
    def test_declared_profiles_cover_every_known_region(self):
        path = Path(__file__).resolve().parents[1] / 'data/scenario1-graphics.json'
        profiles = json.loads(path.read_text(encoding='utf-8'))['resources']
        for profile in profiles:
            validate_profile(profile)

    def test_overlaps_and_unmarked_unknown_bytes_are_rejected(self):
        for offsets in ((0, 0), (0, 4)):
            with self.assertRaises(ValueError):
                validate_profile({'bytes': 4, 'regions': [
                    {'id': str(i), 'offset': offset, 'width': 1, 'height': 1}
                    for i, offset in enumerate(offsets)]})

    def test_primary_colours_and_high_bit(self):
        values = (0x001f, 0x03e0, 0x7c00, 0xffff, 0x8000)
        expected = bytes((255, 0, 0, 0, 255, 0, 0, 0, 255, 255, 255, 255, 0, 0, 0))
        self.assertEqual(rgb555(struct.pack('>5H', *values), 5, 1), expected)

    def test_png_scanlines_crc_and_region_offset(self):
        image = region_png(b'prefix' + struct.pack('>2H', 0x001f, 0x7c00) + b'tail',
                           {'offset': 6, 'width': 2, 'height': 1})
        self.assertEqual(image[:8], b'\x89PNG\r\n\x1a\n')
        pos = 8
        chunks = {}
        while pos < len(image):
            length = struct.unpack_from('>I', image, pos)[0]
            kind = image[pos + 4:pos + 8]
            data = image[pos + 8:pos + 8 + length]
            crc = struct.unpack_from('>I', image, pos + 8 + length)[0]
            self.assertEqual(crc, zlib.crc32(kind + data))
            chunks[kind] = data
            pos += 12 + length
        self.assertEqual(struct.unpack('>II', chunks[b'IHDR'][:8]), (2, 1))
        self.assertEqual(zlib.decompress(chunks[b'IDAT']), b'\0\xff\0\0\0\0\xff')

    def test_invalid_geometry_and_region_bounds(self):
        for region in ({'offset': -1, 'width': 1, 'height': 1},
                       {'offset': 1, 'width': 1, 'height': 1}):
            with self.assertRaises(ValueError):
                region_png(b'\0\0', region)
        with self.assertRaises(ValueError):
            rgb555(b'\0', 1, 1)
        with self.assertRaises(ValueError):
            png_bytes(0, 1, b'')


class AsciiScanTests(unittest.TestCase):
    def test_original_offsets_and_candidate_status(self):
        candidates = ascii_candidates(b'\xff\0MAGIC\0\0ITEM\0\x80')
        self.assertEqual([(r['offset'], r['source_ascii']) for r in candidates], [(2, 'MAGIC'), (9, 'ITEM')])
        self.assertTrue(all(r['nul_terminated'] for r in candidates))
        self.assertTrue(all(r['status'] == 'needs_reference_and_runtime_review' for r in candidates))

    def test_code_like_and_oversized_runs_do_not_become_ui(self):
        self.assertEqual(ascii_candidates(b'!a3q\0' + b'LOAD' * 80 + b'\0'), [])


if __name__ == '__main__':
    unittest.main()
