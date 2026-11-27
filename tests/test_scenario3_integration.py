"""Regression checks for opt-in shared text, editable names and chapter panels."""
import hashlib
import struct
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from sf3patch.codec import build_bank, read_words
from sf3patch.scenario3 import compile_bank
from sf3patch.scenario3_codec import build_shared_bank
from sf3patch.graphics_build import chapter_panels, validate_changes
from sf3patch.scenario3_font import unpack_rows, unpack_stub


class IntegrationTests(unittest.TestCase):
    def setUp(self):
        self.font = struct.pack('>13H', 6, *([0x4000] * 12)) * 224
        self.rows = [dict(page=0, line=0, id='00:00', words=list(b'Start\0'))]
        for line in range(0x76):
            text = b'Class\0' if line == 0 else b'ALEX\0' if line == 0x3a else b'.\0'
            self.rows.append(dict(page=1, line=line, id=f'01:{line:02X}', words=list(text)))
        self.original = build_bank(b'', self.rows, self.font)[0]
        self.glyphs = {'甲': (12, [0x7fe0] * 12), '乙': (12, [0x4000] * 12)}

    def test_nonname_opt_in_preserves_editable_name_records(self):
        data, _, report = compile_bank('X5DREAM.BIN', self.original, {},
            {('X5DREAM.BIN', '01:00'): '<00>甲<00>'}, self.glyphs, page1_non_names=True, optimize=True)
        revised = read_words(data)
        self.assertEqual([r for r in revised if r['page'] == 1 and r['line'] >= 0x39],
                         [r for r in self.rows if r['page'] == 1 and r['line'] >= 0x39])
        self.assertTrue(report['editable_names_preserved'])
        self.assertFalse(report['name_page_preserved'])

    def test_editable_name_rejected_even_with_nonname_opt_in(self):
        for identity in ('01:39', '01:3A', '01:75'):
            with self.assertRaises(ValueError):
                compile_bank('X5DREAM.BIN', self.original, {},
                    {('X5DREAM.BIN', identity): '<00>甲<00>'}, self.glyphs, page1_non_names=True)

    def test_page_one_common_codes_survive_local_dialogue_changes(self):
        sites = {('X5DREAM.BIN', '01:00'): '<00>甲<00>'}
        _, first, _ = compile_bank('X5DREAM.BIN', self.original, {}, sites, self.glyphs, True, True)
        sites[('X5DREAM.BIN', '00:00')] = '<00>乙<00>'
        _, second, _ = compile_bank('X5DREAM.BIN', self.original, {}, sites, self.glyphs, True, True)
        self.assertEqual(first['甲'], second['甲'])

    def test_shared_native_trees_roundtrip_with_immutable_font_sequences(self):
        data, _ = build_shared_bank(self.original, self.rows, self.font)
        self.assertEqual(read_words(data), self.rows)
        self.assertEqual(data[48:48 + len(self.font)], self.font)
        self.assertEqual(build_shared_bank(self.original, self.rows, self.font)[0], data)

    def test_packed_font_keeps_word_codes_pixels_and_original_names(self):
        sites = {('X5DREAM.BIN', '01:00'): '<00>甲乙<00>'}
        old, old_map, _ = compile_bank('X5DREAM.BIN', self.original, {}, sites, self.glyphs, True, True)
        packed, new_map, report = compile_bank('X5DREAM.BIN', self.original, {}, sites, self.glyphs,
                                               True, True, packed_font=True)
        self.assertEqual(old_map, new_map)
        self.assertEqual(read_words(old), read_words(packed))
        self.assertEqual(packed[48:48 + len(self.font)], self.font)
        offset = report['high_glyph_base'] - 0x200000
        self.assertEqual(packed[offset - 96:offset], unpack_stub())
        for char, word in new_map.items():
            start = offset + (word - 256) * 18
            self.assertEqual(unpack_rows(packed[start:start + 18]), self.glyphs[char][1])
        self.assertEqual(report['high_glyph_stride'], 18)
        self.assertTrue(report['editable_names_preserved'])

    def test_chapter_caption_rectangles_keep_other_art_pixels(self):
        width, height = 288, 96
        original = b'\x81\x23' * (width * height)
        panels = {'heading_zh': dict(x=8, y=12, width=272, height=38, scale=2),
                  'title_zh': dict(x=8, y=50, width=272, height=38, scale=2)}
        region = dict(id='chapter-final', offset=4, width=width, height=height, heading_zh='甲', title_zh='乙')
        result = chapter_panels(original, region, self.glyphs, panels)
        profile = {'STTL1.SPR': {'regions': [region], 'chapter_caption_panels': panels}}
        policy = {'allowed_graphics_files': ['STTL1.SPR'], 'held_graphics_files': [],
                  'protected_ranges': {'STTL1.SPR': [[0, 4]]}}
        validate_changes({'STTL1.SPR': b'END!'+original}, {'STTL1.SPR': b'END!'+result}, profile, policy)
        bad = bytearray(b'END!'+result)
        bad[4] ^= 1
        with self.assertRaises(ValueError):
            validate_changes({'STTL1.SPR': b'END!'+original}, {'STTL1.SPR': bytes(bad)}, profile, policy)


if __name__ == '__main__':
    unittest.main()
