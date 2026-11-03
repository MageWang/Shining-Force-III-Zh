"""Check user-approved edit boundaries and deterministic native text rendering."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from sf3patch.graphics_build import chapter_banner, text_mask, validate_changes


class GraphicsScopeTests(unittest.TestCase):
    def setUp(self):
        self.originals = {'STTL1.SPR': b'EEccBB', 'ENDLOGO.SPR': b'end', 'X013.BIN': b'code'}
        self.profiles = {'STTL1.SPR': {'regions': [
            {'id': 'chapter-1', 'offset': 2, 'width': 1, 'height': 1}]}}
        self.policy = {'allowed_graphics_files': ['STTL1.SPR', 'LOGO.SPR'],
                       'held_graphics_files': ['ENDLOGO.SPR'],
                       'protected_ranges': {'STTL1.SPR': [[0, 2], [4, 6]]}}

    def test_chapter_edits_leave_end_and_blank_unchanged(self):
        validate_changes(self.originals, {'STTL1.SPR': b'EEzhBB'}, self.profiles, self.policy)

    def test_end_tiles_blank_and_engine_files_are_rejected(self):
        for changes in ({'STTL1.SPR': b'XXccBB'}, {'STTL1.SPR': b'EEccXX'},
                        {'ENDLOGO.SPR': b'new'}, {'X013.BIN': b'code'}):
            with self.assertRaises(ValueError):
                validate_changes(self.originals, changes, self.profiles, self.policy)

    def test_logo_edit_outside_caption_rectangles_is_rejected(self):
        originals = {'LOGO.SPR': b'\0' * 8}
        profiles = {'LOGO.SPR': {'regions': [{'width': 2}]}}
        policy = {**self.policy, 'logo_edit_rectangles': [{'x': 0, 'y': 0, 'width': 1, 'height': 1}]}
        validate_changes(originals, {'LOGO.SPR': b'\x80\0' + b'\0' * 6}, profiles, policy)
        with self.assertRaises(ValueError):
            validate_changes(originals, {'LOGO.SPR': b'\0' * 6 + b'\x80\0'}, profiles, policy)


class NativeFontTests(unittest.TestCase):
    def setUp(self):
        self.glyphs = {'甲': (12, [0x7fe0] * 10 + [0, 0])}

    def test_mask_integer_scaling_and_missing_glyph(self):
        width, points = text_mask('甲', self.glyphs, 2)
        self.assertEqual(width, 24)
        self.assertIn((2, 0), points)
        self.assertIn((3, 1), points)
        with self.assertRaises(ValueError):
            text_mask('乙', self.glyphs, 2)

    def test_render_is_deterministic_and_rejects_changed_title(self):
        blank = b'\x80\0' * (288 * 96)
        region = {'width': 288, 'height': 96, 'heading_zh': '甲', 'title_zh': '甲'}
        first = chapter_banner(blank, region, self.glyphs)
        self.assertEqual(first, chapter_banner(blank, region, self.glyphs))
        self.assertEqual(len(first), len(blank))
        with self.assertRaises(ValueError):
            chapter_banner(blank, {**region, 'render_lines_zh': ['甲甲']}, self.glyphs)


if __name__ == '__main__':
    unittest.main()
