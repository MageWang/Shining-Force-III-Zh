"""Progress estimates must count each part and exclude preserved source keys."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from sf3_assess_trilogy import build_summary


class TrilogyEstimateTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / 'data').mkdir()
        for part in ('scenario1', 'scenario2', 'scenario3'):
            (self.root / 'translations' / part).mkdir(parents=True)
        for part in ('scenario1', 'scenario3'):
            (self.root / 'data' / (part + '.json')).write_text(
                json.dumps({'source_sha256': part}), encoding='utf-8')
        self.key = '1' * 16
        self.preserved = '2' * 16
        self.write('scenario1', [dict(key=self.key, location='A', zh='文字'),
                                 dict(key=self.preserved, location='B', preserve=True)])
        self.write('scenario2', [dict(key=self.key, location='A', zh='文字')])

    def write(self, part, rows):
        (self.root / 'translations' / part / 'test.json').write_text(
            json.dumps(rows, ensure_ascii=False), encoding='utf-8')

    def summary(self):
        def inventory(*args):
            return {'unique_raw_keys': 2}, {self.key, self.preserved}
        with patch('sf3_assess_trilogy.ROOT', self.root), \
                patch('sf3_assess_trilogy.source_inventory', side_effect=inventory):
            return build_summary(dict.fromkeys(('scenario1', 'scenario2', 'scenario3'), Path('unused')))

    def test_counts_future_second_part_and_does_not_cross_deduplicate(self):
        result = self.summary()
        self.assertEqual(result['trilogy_denominator_unique_raw_keys_sum_no_cross_scenario_dedup'], 6)
        self.assertEqual(result['trilogy_matching_zh_keys_sum'], 2)
        self.assertEqual(result['trilogy_unique_preserve_keys_sum_separate'], 1)
        self.assertEqual(result['trilogy_source_key_data_coverage_ratio'], 2 / 6)

    def test_duplicate_keys_cannot_inflate_estimate(self):
        row = dict(key=self.key, location='A', zh='文字')
        self.write('scenario2', [row, row])
        with self.assertRaisesRegex(ValueError, 'duplicate'):
            self.summary()

    def test_manifest_excludes_archived_drafts_from_active_counts(self):
        (self.root / 'data/scenario2.json').write_text(
            json.dumps({'source_sha256': 'scenario2', 'translation_stems': ['test']}), encoding='utf-8')
        (self.root / 'translations/scenario2/archived-draft.json').write_text(
            json.dumps([dict(key=self.key, location='A', zh='草稿'),
                        dict(key='3' * 16, location='B', zh='未啟用')]), encoding='utf-8')
        result = self.summary()
        self.assertEqual(result['scenarios']['scenario2']['translation_files'], 1)
        self.assertEqual(result['scenarios']['scenario2']['zh_keys_matching_source'], 1)
        self.assertEqual(result['trilogy_matching_zh_keys_sum'], 2)

    def test_unmatched_keys_cannot_inflate_estimate(self):
        self.write('scenario3', [dict(key='3' * 16, location='A', zh='文字')])
        with self.assertRaisesRegex(ValueError, 'unmatched'):
            self.summary()


if __name__ == '__main__':
    unittest.main()
