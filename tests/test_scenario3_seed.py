"""ROM-free checks for Scenario 3 UI data and leading control characters."""
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from sf3_prepare_scenario3_ui import atomic_controls, validate_controls, review_hash


class Scenario3SeedTests(unittest.TestCase):
    def test_review_hash_survives_git_newline_conversion(self):
        text = '[\n  {"key": "test", "zh": "測試"}\n]\n'
        self.assertEqual(review_hash(json.loads(text)), review_hash(json.loads(text.replace('\n', '\r\n'))))

    def test_leading_dynamic_name_control_is_preserved(self):
        raw = bytes((0, 0x12, 32, 65, 0))
        self.assertTrue(validate_controls(raw, '<00><12>測試<00>'))
        self.assertFalse(validate_controls(raw, '<00>測試<00>'))

    def test_control_arguments_cannot_be_split_or_replaced(self):
        raw = bytes((0, 0x11, 0x41, 32, 65, 0))
        self.assertTrue(validate_controls(raw, '<00><11><41>測試<00>'))
        self.assertFalse(validate_controls(raw, '<00><11>字<41>測試<00>'))
        self.assertFalse(validate_controls(raw, '<00><11><42>測試<00>'))

    def test_curated_seed_has_unique_keys_and_only_page_zero(self):
        rows = json.loads((ROOT / 'translations/scenario3/ui.json').read_text(encoding='utf-8'))
        metadata = json.loads((ROOT / 'data/scenario3-ui-seed.json').read_text(encoding='utf-8'))
        self.assertEqual(len(rows), metadata['counts']['matched_unique_keys'])
        self.assertEqual(len(rows), len({r['key'] for r in rows}))
        for row in rows:
            self.assertEqual(set(row), {'key', 'location', 'zh'})
            self.assertRegex(row['location'], r'^X5DREAM\.BIN:00:[0-9A-F]{2}$')
            self.assertRegex(row['key'], r'^[0-9a-f]{16}$')
            self.assertTrue(row['zh'].startswith('<00>') and row['zh'].endswith('<00>'))
            self.assertTrue(atomic_controls(row['zh']))

    def test_inventory_does_not_label_page_eight_as_all_story(self):
        metadata = json.loads((ROOT / 'data/scenario3.json').read_text(encoding='utf-8'))
        self.assertNotIn('story_records_8_plus', metadata)
        self.assertEqual(metadata['record_count'], metadata['page_0_7_records'] + metadata['page_8_plus_records'])
        for check in metadata['roundtrip_build_checks'].values():
            self.assertTrue(check['read_words_matches_source'])


if __name__ == '__main__':
    unittest.main()
