"""Explicit S3 reuse must stay within reviewed locations and selected sets."""
import hashlib
import json
import struct
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from sf3patch.codec import build_bank
from sf3patch.scenario3 import load_rules


def key(text):
    return hashlib.sha256(b'\0' + text + b'\0').hexdigest()[:16]


class BindingTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / 'translations/scenario3').mkdir(parents=True)
        (self.root / 'data').mkdir()
        font = struct.pack('>13H', 6, *([0x4000] * 12)) * 224

        def bank(rows):
            present = {p for p, _, _ in rows}
            rows = sorted(rows + [(p, 0, b'.') for p in range(max(present)) if p not in present])
            return build_bank(b'', [dict(page=p, line=n, id=f'{p:02X}:{n:02X}',
                                         words=list(t + b'\0')) for p, n, t in rows], font)[0]

        data = {0: bank([(0, 0, b'Start'), (1, 0, b'Hero')]),
                1: bank([(9, 0, b'Start'), (9, 1, b'Cancel'), (9, 2, b'Cancel')]),
                2: bank([(9, 0, b'Start')])}

        class Disc:
            files = [dict(name=n, lba=i, size=len(data[i])) for i, n in enumerate(
                ('X5DREAM.BIN', 'X5BTL399.BIN', 'X5SAMPLE.BIN'))]

            def read(self, lba, size):
                return data[lba]

        self.disc = Disc()
        self.write('translations/scenario3/ui.json',
                   [dict(key=key(b'Start'), location='X5DREAM.BIN:00:00', zh='<00>開始<00>')])
        self.write('translations/scenario3/battle_common.json',
                   [dict(key=key(b'Cancel'), location='X5BTL399.BIN:09:01', zh='<00>取消<00>')])
        self.bindings = [dict(set='battle_common', key=key(b'Start'), locations=['X5BTL399.BIN:09:00']),
                         dict(set='battle_common', key=key(b'Cancel'), locations=['X5BTL399.BIN:09:02'])]

    def write(self, path, value):
        (self.root / path).write_text(json.dumps(value, ensure_ascii=False), encoding='utf-8')

    def load(self, stems=('ui', 'battle_common')):
        self.write('data/scenario3-bindings.json', self.bindings)
        with patch('sf3patch.scenario3.ROOT', self.root):
            return load_rules(self.disc, list(stems))

    def test_reuses_existing_key_only_at_reviewed_locations(self):
        _, sites = self.load()
        self.assertEqual(set(sites), {('X5BTL399.BIN', '09:00'), ('X5BTL399.BIN', '09:01'),
                                      ('X5BTL399.BIN', '09:02')})
        self.assertEqual(sites[('X5BTL399.BIN', '09:00')], '<00>開始<00>')

    def test_unselected_set_does_not_change_ui_only_build(self):
        self.bindings[0]['locations'] = ['X5SAMPLE.BIN:09:FF']
        self.assertEqual(self.load(('ui',))[1], {})

    def test_wrong_source_key_is_rejected(self):
        self.bindings[0]['locations'] = ['X5BTL399.BIN:09:01']
        with self.assertRaisesRegex(ValueError, 'location/key mismatch'):
            self.load()

    def test_name_page_is_protected(self):
        self.bindings[0]['locations'] = ['X5DREAM.BIN:01:00']
        with self.assertRaisesRegex(ValueError, 'Name-page binding'):
            self.load()

    def test_missing_selected_dependency_is_rejected(self):
        with self.assertRaisesRegex(ValueError, 'selected translation key'):
            self.load(('battle_common',))

    def test_duplicate_locations_are_rejected(self):
        self.bindings[0]['locations'] *= 2
        with self.assertRaisesRegex(ValueError, 'nonempty and unique'):
            self.load()


if __name__ == '__main__':
    unittest.main()
