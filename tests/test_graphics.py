"""Synthetic graphics/disc fixtures only; no extracted game artwork."""
import struct
import hashlib
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from sf3patch.disc import Disc
from sf3patch.graphics import (chapter_parts, lettering, pack, patch_resources,
                              prompt_data, render_chapters, render_ending, render_loading, render_prompt, tile_sheet, unpack)
from sf3patch.graphics import render_title
from sf3patch.lzss import compress
from sf3patch.sectors import rebuild_sector


def directory_record(name, lba, size, flags=0):
    length = 33 + len(name) + (not len(name) % 2)
    record = bytearray(length)
    record[0] = length
    record[2:10] = struct.pack('<I', lba) + struct.pack('>I', lba)
    record[10:18] = struct.pack('<I', size) + struct.pack('>I', size)
    record[25], record[32] = flags, len(name)
    record[28:32] = b'\x01\x00\x00\x01'
    record[33:33 + len(name)] = name
    return record


def synthetic_disc():
    sectors = []
    for lba in range(23):
        sector = bytearray(2352)
        sector[:12] = b'\0' + b'\xff' * 10 + b'\0'
        sector[15] = 1
        sector[16:2064] = bytes([lba]) * 2048
        sectors.append(sector)
    sectors[16][16:23] = b'\x01CD001\x01'
    sectors[16][56:88] = b'SYNTHETIC'.ljust(32)
    root = directory_record(b'\0', 20, 2048, 2)
    sectors[16][172:172 + len(root)] = root
    sectors[20][16:2064] = b'\0' * 2048
    entry = directory_record(b'TEST.SPR;1', 21, 2050)
    sectors[20][16:16 + len(entry)] = entry
    return b''.join(rebuild_sector(s) for s in sectors)


class GraphicsTests(unittest.TestCase):
    def test_title_edits_stay_inside_configured_panels(self):
        original = pack([0x9ce7] * (320 * 224), 320, 224)
        config = {'title_heading': 'A', 'title_subtitle': 'A',
                  'title_panels': [[90, 111, 88, 232], [112, 159, 72, 248]]}
        actual = render_title(original, config, {'A': (12, [0x8000] * 12)})
        for y in range(224):
            for x in range(320):
                if not any(t <= y < b and l <= x < r for t, b, l, r in config['title_panels']):
                    at = (y * 320 + x) * 2
                    self.assertEqual(actual[at:at + 2], original[at:at + 2])
        with self.assertRaisesRegex(ValueError, 'escapes'):
            render_title(original, dict(config, title_heading_y=10), {'A': (12, [0x8000] * 12)})

    def test_scenario2_ending_uses_240_rows_and_bounded_extra_panel(self):
        original = pack([0x9ce7] * (320 * 240), 320, 240)
        panels = [{'left': 96, 'top': 115, 'width': 128, 'height': 30,
                   'radius': 8, 'text_y': 8, 'scale': 1, 'text': 'A'},
                  {'left': 108, 'top': 170, 'width': 104, 'height': 62,
                   'radius': 16, 'text_y': 18}]
        config = {'resources': {'ENDLOGO.SPR': {'width': 320, 'height': 240}},
                  'ending_label': 'A', 'ending_label_panel': panels[1], 'ending_extra_panels': panels[:1]}
        actual = render_ending(original, config, {'A': (12, [0x8000] * 12)})
        self.assertEqual(len(actual), 320 * 240 * 2)
        self.assertNotEqual(actual[224 * 320 * 2:232 * 320 * 2], original[224 * 320 * 2:232 * 320 * 2])
        for y in range(240):
            for x in range(320):
                if not any(p['left'] <= x < p['left'] + p['width'] and
                           p['top'] <= y < p['top'] + p['height'] for p in panels):
                    at = (y * 320 + x) * 2
                    self.assertEqual(actual[at:at + 2], original[at:at + 2])

    def test_scenario2_title_slot_preview_preserves_native_tile_and_declares_crop(self):
        from unittest.mock import patch
        from sf3patch.scenario2_graphics import prepare
        raw = {'STTL1.SPR': pack([0x8003] * (12 * 48 * 48 + 7 * 288 * 96), 1, 221184),
               'LOGO.SPR': pack([0x9ce7] * (320 * 224), 320, 224),
               'ENDLOGO.SPR': pack([0x9ce7] * (320 * 240), 320, 240),
               'NOWLOAD.SPR': pack([0x8001] * (192 * 32), 192, 32)}
        config = {'resources': {'ENDLOGO.SPR': {'width': 320, 'height': 240}},
                  'chapter_layout': {'end_count': 12, 'end_width': 48, 'end_height': 48,
                                     'cards_offset': 55296, 'card_width': 288, 'card_height': 96,
                                     'chapter_count': 6, 'blank_card_index': 6},
                  'chapters': [{'number': i, 'heading': 'A', 'lines': ['A']} for i in range(1, 7)],
                  'end_label': 'A', 'loading_label': 'A', 'title_heading': 'A', 'title_subtitle': 'A',
                  'ending_label': 'A', 'ending_label_panel': {'left': 108, 'top': 148, 'width': 104,
                         'height': 62, 'radius': 16, 'text_y': 18}, 'compressed_prompts': {}}
        with patch('sf3patch.scenario2_graphics.read_resources', return_value=raw), \
             patch('sf3patch.scenario2_graphics.load_glyphs', return_value={'A': (12, [0x8000] * 12)}):
            changed, info = prepare(None, config, {}, None, 'chapter6')
            _, cards = chapter_parts(changed['STTL1.SPR'], config)
            pixels = unpack(changed['LOGO.SPR'], 320, 224)
            tile = [pixels[y * 320 + x] for y in range(64, 160) for x in range(16, 304)]
            self.assertEqual(pack(tile, 288, 96), cards[5])
            self.assertTrue(info['preview_in_title_slot'])
            self.assertIsNone(info['ending_preview_crop'])
            changed, info = prepare(None, config, {}, None, 'ending')
            self.assertEqual(changed['LOGO.SPR'], changed['ENDLOGO.SPR'][:320 * 224 * 2])
            self.assertEqual(info['ending_preview_crop']['original_height'], 240)
            self.assertFalse(info['normal_ending_verified'])
    def test_ending_label_keeps_every_pixel_outside_approved_panel(self):
        original = pack([0x9ce7] * (320 * 224), 320, 224)
        config = {'ending_label': 'A', 'ending_label_panel': {'left': 228, 'top': 154,
                  'width': 88, 'height': 66, 'radius': 18, 'text_y': 20}}
        actual = render_ending(original, config, {'A': (12, [0x8000] * 12)})
        self.assertNotEqual(actual, original)
        self.assertEqual(len(actual), len(original))
        for y in range(224):
            for x in range(320):
                if not (228 <= x < 316 and 154 <= y < 220):
                    offset = (y * 320 + x) * 2
                    self.assertEqual(actual[offset:offset + 2], original[offset:offset + 2])
    def test_prompt_replacement_preserves_code_extent_and_unselected_rows(self):
        width, height = 192, 32
        raw = pack([0x8001] * (width * height), width, height)
        encoded = compress(raw)
        capacity = 2048
        data = b'CODE' + encoded.ljust(capacity, b'\0') + b'POINTERS'
        spec = {'offset': 4, 'compressed_bytes': capacity}
        layout = {'width': width, 'height': height, 'decoded_bytes': len(raw),
                  'decoded_sha256': hashlib.sha256(raw).hexdigest(),
                  'editable_top': 8, 'editable_bottom': 24}
        glyphs = {'A': (12, [0x8000] * 12)}
        config = {'prompt_layout': layout, 'start_label': 'A'}
        updated = render_prompt(data, spec, config, glyphs)
        self.assertEqual(updated[:4], b'CODE')
        self.assertEqual(updated[-8:], b'POINTERS')
        self.assertEqual(len(updated), len(data))
        actual = prompt_data(updated, spec, layout)
        self.assertEqual(actual[:192 * 8 * 2], raw[:192 * 8 * 2])
        self.assertEqual(actual[192 * 24 * 2:], raw[192 * 24 * 2:])
        self.assertNotEqual(actual, raw)
        with self.assertRaisesRegex(ValueError, 'reserved space'):
            render_prompt(data, {**spec, 'compressed_bytes': len(encoded)}, config, glyphs)

    def test_tile_sheet_keeps_native_pixels_flags_and_row_order(self):
        tiles = [pack([i, 0x8000 + i, i + 1, 0xffff - i], 2, 2) for i in range(4)]
        result = unpack(tile_sheet(tiles, 2, 2, 2, 2), 4, 4)
        self.assertEqual(result, [0, 0x8000, 1, 0x8001, 1, 0xffff, 2, 0xfffe,
                                  2, 0x8002, 3, 0x8003, 3, 0xfffd, 4, 0xfffc])
        with self.assertRaises(ValueError):
            tile_sheet(tiles[:3], 2, 2, 2, 2)
        with self.assertRaises(ValueError):
            tile_sheet([tiles[0][:-2]], 2, 2, 1, 1)

    def test_every_16_bit_value_roundtrips_including_color_flag(self):
        raw = struct.pack('>65536H', *range(65536))
        self.assertEqual(pack(unpack(raw, 256, 256), 256, 256), raw)
        with self.assertRaises(ValueError):
            unpack(raw[:-1], 256, 256)
        with self.assertRaises(ValueError):
            pack([-1], 1, 1)

    def test_selected_card_preserves_other_cards_prefix_and_blank(self):
        config = {'chapter_layout': {'end_count': 2, 'end_width': 48, 'end_height': 48,
                  'cards_offset': 9216, 'card_width': 288, 'card_height': 96,
                  'chapter_count': 2, 'blank_card_index': 2},
                  'chapters': [{'number': 1, 'heading': 'A', 'lines': ['A']},
                               {'number': 2, 'heading': 'A', 'lines': ['A']}], 'end_label': 'A'}
        prefix = b'\x80\0' * 4608
        cards = [pack([v] * (288 * 96), 288, 96) for v in (0x8001, 0x8002, 0x8003)]
        raw = prefix + b''.join(cards)
        glyphs = {'A': (12, [0x8000] * 12)}
        updated = render_chapters(raw, config, glyphs, [1])
        ends, actual = chapter_parts(updated, config)
        self.assertEqual(len(updated), len(raw))
        self.assertEqual(b''.join(ends), prefix)
        self.assertEqual(actual[1:], cards[1:])
        self.assertNotEqual(actual[0], cards[0])
        # New lettering uses the blank background, not painted-over English.
        self.assertEqual(actual[0][:2], b'\x80\x03')

    def test_loading_keeps_credit_line_and_rejects_unrenderable_text(self):
        original = pack([0x8001] * (192 * 32), 192, 32)
        glyphs = {'A': (12, [0x8000] * 12)}
        actual = render_loading(original, {'loading_label': 'A'}, glyphs)
        self.assertEqual(actual[192 * 16 * 2:], original[192 * 16 * 2:])
        with self.assertRaisesRegex(ValueError, 'Missing glyphs'):
            lettering([0x8000] * 64, 8, 8, 'B', glyphs, 2)
        with self.assertRaisesRegex(ValueError, 'does not fit'):
            lettering([0x8000] * 64, 8, 8, 'A', glyphs, 2)

    def test_same_size_disc_edit_preserves_extents_padding_and_other_sectors(self):
        original = synthetic_disc()
        replacement = b'R' * 2050
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / 'synthetic.bin'
            path.write_bytes(original)
            changed = patch_resources(path, {'TEST.SPR': replacement})
            actual = path.read_bytes()
            self.assertEqual(changed, [21, 22])
            self.assertEqual(len(actual), len(original))
            self.assertEqual(actual[:21 * 2352], original[:21 * 2352])
            # Only two bytes used in the last sector; the 2,046 padding bytes survive.
            self.assertEqual(actual[22 * 2352 + 18:22 * 2352 + 2064],
                             original[22 * 2352 + 18:22 * 2352 + 2064])
            for lba in changed:
                sector = actual[lba * 2352:(lba + 1) * 2352]
                self.assertEqual(sector, rebuild_sector(bytearray(sector)))
            disc = Disc(path)
            try:
                record = disc.files[0]
                self.assertEqual(record['lba'], 21)
                self.assertEqual(record['size'], 2050)
                self.assertEqual(disc.read(21, 2050), replacement)
            finally:
                disc.fp.close()
            before = path.read_bytes()
            with self.assertRaisesRegex(ValueError, 'original length'):
                patch_resources(path, {'TEST.SPR': b'wrong size'})
            self.assertEqual(path.read_bytes(), before)


if __name__ == '__main__':
    unittest.main()
