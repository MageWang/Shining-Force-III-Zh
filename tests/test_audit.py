"""Synthetic text and policy fixtures; no game dialogue or original credits."""
import sys
import json
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from sf3patch.audit import classify_span, preservation_decision, readable_spans
from sf3patch.project import ROOT, manifest, translation_rows


class AuditTests(unittest.TestCase):
    def test_public_reviews_cover_preserved_keys_and_credit_drafts_without_context(self):
        review = json.loads((ROOT / 'data/scenario1-preserve-review.json').read_text(encoding='utf-8'))
        expected = {r['key']: r['location'] for r in translation_rows(manifest()) if r.get('preserve')}
        self.assertEqual({r['key']: r['location'] for r in review['entries']}, expected)
        report = json.loads((ROOT / 'data/scenario1-non-x5-audit.json').read_text(encoding='utf-8'))
        draft = json.loads((ROOT / 'data/scenario1-credit-headings-draft.json').read_text(encoding='utf-8'))
        credit_keys = {(r['offset'], r['key']) for r in report['retained_credit_headings']}
        self.assertEqual({(r['offset'], r['key']) for r in draft['entries']}, credit_keys)
        self.assertEqual(draft['status'], 'not-required-retained-original')
        self.assertTrue(all(r['decision'] == 'retain_by_user_request' for r in report['retained_credit_headings']))
        self.assertFalse(any(r['category'] == 'ending_credit_heading' for r in report['attention_candidates']))
        self.assertFalse(report['complete_localization_audit'])
        self.assertEqual(sum(report['categories'].values()), report['findings'])

        def reject_context(value):
            if isinstance(value, dict):
                self.assertFalse({'text', 'source'} & value.keys())
                for item in value.values():
                    reject_context(item)
            elif isinstance(value, list):
                for item in value:
                    reject_context(item)
        for value in (review, report, draft):
            reject_context(value)

    def test_readable_encodings_offsets_and_raw_hashes(self):
        data = b'\0Hello World\0\0' + 'Sample One'.encode('utf-16-be') + b'\0\0'
        if len(data) % 2:
            data += b'\0'
        data += 'Sample Two'.encode('utf-16-le') + b'\0\0'
        rows = list(readable_spans(data))
        texts = {(r['encoding'], r['text']) for r in rows}
        self.assertIn(('ascii', 'Hello World'), texts)
        self.assertIn(('utf-16-be', 'Sample One'), texts)
        self.assertIn(('utf-16-le', 'Sample Two'), texts)
        for row in rows:
            self.assertEqual(data[row['offset']:row['offset'] + row['byte_length']].decode(row['encoding']), row['text'])
            self.assertEqual(len(row['key']), 16)

    def test_candidates_are_never_treated_as_safe_translation_targets(self):
        row = dict(offset=10, encoding='ascii', text='A sample label', nul_delimited=True)
        self.assertEqual(classify_span('X008.BIN', row), ('readable_phrase_candidate', 'review_context'))
        self.assertEqual(classify_span('X8TEST.BIN', row), ('asset_byte_pattern_candidate', 'unreviewed'))
        self.assertEqual(classify_span('X1ENDING.BIN', {**row, 'offset': 0xc0}),
                         ('ending_credit_heading', 'retain_by_user_request'))
        self.assertEqual(classify_span('TEST.TXT', row), ('disc_metadata', 'keep_metadata'))

    def test_preserved_storage_controls_and_unknown_rows_require_review(self):
        def decision(location, source):
            return preservation_decision({'location': location}, source)[:2]
        self.assertEqual(decision('X5DREAM.BIN:01:3B', '<00>Sample<00>'), ('editable_name_storage', 'retain'))
        self.assertEqual(decision('X5DREAM.BIN:06:40', '<00>TEST123<00>'), ('scene_debug_code', 'retain'))
        self.assertEqual(decision('X5DREAM.BIN:00:80', '<00>ABC<00>'), ('stat_heading_candidate', 'retain'))
        self.assertEqual(decision('X5SAMPLE.BIN:08:00', '<00>New phrase<00>'), ('unclassified', 'needs_review'))
