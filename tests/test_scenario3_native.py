"""Synthetic S3 font-table, glyph-stride and record-preservation regressions."""
import hashlib
import struct
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from sf3patch.codec import BASE, build_bank, read_words, u32
from sf3patch.scenario3 import compile_bank, validate_text
from sf3_assess_scenario3 import canonical_text


class Scenario3NativeTests(unittest.TestCase):
    def setUp(self):
        self.font = struct.pack('>13H', 6, *([0x4000] * 12)) * 224
        records = [{'page': 0, 'line': 0, 'id': '00:00', 'words': list(b'Start\0')},
                   {'page': 0, 'line': 1, 'id': '00:01', 'words': list(b'Cancel\0')},
                   {'page': 1, 'line': 0, 'id': '01:00', 'words': list(b'Hero\0')}]
        self.original = build_bank(b'', records, self.font)[0]
        self.key = hashlib.sha256(b'\0Start\0').hexdigest()[:16]
        self.glyphs = {'甲': (12, [0x7fe0] * 12), '乙': (12, [0x4000] * 12)}

    def test_high_glyph_pointer_and_24_byte_stride(self):
        compiled, mapping, report = compile_bank('X5DREAM.BIN', self.original,
            {self.key: '<00>甲乙<00>'}, {}, self.glyphs)
        high = u32(compiled, 12) - BASE
        self.assertEqual(high, 48 + len(self.font))
        self.assertEqual(compiled[48:high], self.font)
        for char, slot in mapping.items():
            at = high + (slot - 256) * 24
            self.assertEqual(compiled[at:at + 24], struct.pack('>12H', *self.glyphs[char][1]))
        self.assertGreater(u32(compiled, 24) - BASE, high + len(mapping) * 24)
        before, after = read_words(self.original), read_words(compiled)
        self.assertEqual(after[0]['words'], [mapping['甲'], mapping['乙'], 0])
        self.assertEqual([r['words'] for r in after[1:]], [r['words'] for r in before[1:]])
        self.assertEqual(report['high_glyph_width'], 14)

    def test_local_dialogue_does_not_reassign_shared_ui_glyphs(self):
        page0 = {self.key: '<00>甲<00>'}
        _, first, _ = compile_bank('X5DREAM.BIN', self.original, page0, {}, self.glyphs)
        _, second, _ = compile_bank('X5DREAM.BIN', self.original, page0,
            {('X5DREAM.BIN', '00:01'): '<00>乙<00>'}, self.glyphs)
        self.assertEqual(first['甲'], second['甲'])

    def test_name_edits_are_rejected_even_when_rules_are_supplied_directly(self):
        with self.assertRaises(ValueError):
            compile_bank('X5DREAM.BIN', self.original, {},
                {('X5DREAM.BIN', '01:00'): '<00>甲<00>'}, self.glyphs)

    def test_assessment_preserves_first_letter_and_removes_control_arguments(self):
        self.assertEqual(canonical_text([65, 66, 0]), 'AB')
        self.assertEqual(canonical_text([17, 65, 0]), '')

    def test_control_argument_that_equals_a_command_is_atomic(self):
        validate_text(bytes((0, 17, 17, 0)), '<00><11><11>甲<00>')
        with self.assertRaises(ValueError):
            validate_text(bytes((0, 17, 17, 0)), '<00><11>字<11>甲<00>')


if __name__ == '__main__':
    unittest.main()
