"""Synthetic SF2 split-font fixtures; no original scripts or game assets."""
import struct
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from sf3patch.codec import BASE, build_bank, pack_tree_components, read_words, u32
from sf3patch.scenario2 import dialogue_name_widths, dialogue_preview, manifest, rebuild_bank, verify, static_ui_preview
from sf3patch.project import ROOT, CONTROL, translation_rows
from sf3patch.rendering import layout


class Scenario2Tests(unittest.TestCase):
    def test_ui_preview_keeps_translation_inputs_and_other_entries(self):
        locations = {'SOURCE:00:00': b'source', 'X5BTL202.BIN:03:C6': b'weapon',
                     'X5BTL202.BIN:04:12': b'item'}
        translations = {b'source': '<00>中文<00>', b'weapon': '<00>劍<00>', b'item': '<00>藥草<00>'}
        before = dict(translations)
        selected, details = static_ui_preview(translations, locations,
            ['equipment-description=SOURCE:00:00', 'item-description=SOURCE:00:00'])
        self.assertEqual(translations, before)
        self.assertEqual(selected[b'source'], before[b'source'])
        self.assertEqual(selected[b'weapon'], selected[b'item'])
        self.assertEqual([d['destination'] for d in details],
                         ['X5BTL202.BIN:03:C6', 'X5BTL202.BIN:04:12'])

    def test_ui_preview_rejects_caller_dependent_controls(self):
        locations = {'SOURCE:00:00': b'source', 'X5BTL202.BIN:03:C6': b'weapon'}
        for text in ['<00><12>文字<00>', '<00>文字<02><00>', '<00>文字\n<00>', '<00>文字']:
            with self.subTest(text=text), self.assertRaisesRegex(ValueError, 'plain text'):
                static_ui_preview({b'source': text, b'weapon': '<00>劍<00>'}, locations,
                                  ['equipment-description=SOURCE:00:00'])

    def test_ui_preview_rejects_unknown_duplicate_and_missing_slots(self):
        locations = {'SOURCE:00:00': b'source', 'X5BTL202.BIN:03:C6': b'weapon'}
        translations = {b'source': '<00>中文<00>', b'weapon': '<00>劍<00>'}
        for specs in [['unknown=SOURCE:00:00'], ['equipment-description=MISSING'],
                      ['equipment-description=SOURCE:00:00'] * 2,
                      ['item-description=SOURCE:00:00']]:
            with self.subTest(specs=specs), self.assertRaises(ValueError):
                static_ui_preview(translations, locations, specs)

    def test_short_automatic_page_tail_keeps_a_whole_preceding_line(self):
        words = [256] * 44 + [2, 0]
        original = layout(words, {256: 14}, {})
        balanced = layout(words, {256: 14}, {}, balance_short_pages=True)
        self.assertEqual([v for v in balanced if v >= 32], [v for v in original if v >= 32])
        self.assertEqual(original.count(1), balanced.count(1))
        self.assertEqual(balanced.index(1), 29)
        self.assertEqual(balanced[balanced.index(1) + 1:].count(3), 1)
        self.assertEqual(balanced[-2:], [2, 0])

    def test_empty_terminal_page_is_not_given_an_orphan_line(self):
        words = [256] * 40 + [3, 0]
        widths = {256: 14}
        self.assertEqual(layout(words, widths, {}, balance_short_pages=True),
                         layout(words, widths, {}))

    def test_authored_waits_and_control_arguments_are_never_balanced_away(self):
        words = [256] * 28 + [1, 17, 1, 257, 2, 0]
        normal = layout(words, {256: 14, 257: 14}, {1: 96})
        self.assertEqual(layout(words, {256: 14, 257: 14}, {1: 96}, balance_short_pages=True), normal)
        # The first 1 is an argument, not a page marker.
        words = [17, 1] + [256] * 38 + [2, 0]
        normal = layout(words, {256: 14}, {1: 96})
        balanced = layout(words, {256: 14}, {1: 96}, balance_short_pages=True)
        self.assertEqual(balanced[:2], [17, 1])
        self.assertEqual([v for v in balanced if v >= 32], [v for v in normal if v >= 32])

    def fixture(self):
        # The same source message appears both in UI and in name storage.
        records = [dict(page=p, line=n, id=f'{p:02X}:{n:02X}', words=[65, 0])
                   for p, count in ((0, 256), (1, 0x73)) for n in range(count)]
        font = b''.join(struct.pack('>13H', 6, *([slot] * 12)) for slot in range(32, 256))
        original, _ = build_bank(b'', records, font)
        config = {'name_storage_preserve': {'page': 1, 'first': 0x37, 'last': 0x72}}
        return original, records, font, config

    def test_native_wide_table_and_name_preservation(self):
        original, records, font, config = self.fixture()
        glyphs = {'中': (12, [0x7fe0] * 12)}
        updated, info = rebuild_bank(original, records, {b'\0A\0': '<00>中<00>'}, glyphs, config)
        self.assertEqual(updated[48:48 + len(font)], font)
        wide_start = u32(updated, 12) - BASE
        self.assertEqual(wide_start, 48 + 224 * 26)
        self.assertEqual(updated[wide_start:wide_start + 24], struct.pack('>12H', *glyphs['中'][1]))
        rows = read_words(updated)
        self.assertEqual(rows[0]['words'], [256, 0])
        self.assertEqual(rows[256 + 0x37]['words'], [65, 0])
        self.assertTrue(info['name_storage_preserved'])
        self.assertEqual(info['wide_advance'], 14)

    def test_missing_glyph_rejected(self):
        original, records, _, config = self.fixture()
        with self.assertRaisesRegex(ValueError, 'Missing Chinese glyphs'):
            rebuild_bank(original, records, {b'\0A\0': '<00>中<00>'}, {}, config)

    def test_explicit_glyph_order_keeps_text_glyphs_and_original_font(self):
        original, records, font, config = self.fixture()
        glyphs = {'中': (12, [0x7fe0] * 12), '文': (12, [0x4440] * 12)}
        translations = {b'\0A\0': '<00>中文中<00>'}
        results = []
        for order in ('中文', '文中'):
            data, info = rebuild_bank(original, records, translations, glyphs, config,
                                      glyph_order=order)
            self.assertEqual(data[48:48 + len(font)], font)
            rows = read_words(data)
            self.assertEqual(''.join(order[w - 256] for w in rows[0]['words'] if w >= 256), '中文中')
            self.assertEqual(rows[256 + 0x37]['words'], [65, 0])
            start = u32(data, 12) - BASE
            for slot, char in enumerate(order):
                self.assertEqual(data[start + slot * 24:start + (slot + 1) * 24],
                                 struct.pack('>12H', *glyphs[char][1]))
            self.assertEqual(info['glyph_order'], 'explicit')
            self.assertFalse(info['preview_glyph_order_adapted'])
            results.append(rows[0]['words'])
        self.assertNotEqual(results[0], results[1])

    def test_glyph_order_changes_require_explicit_preview_adaptation(self):
        original, records, _, config = self.fixture()
        glyphs = {c: (12, [0x7fe0] * 12) for c in '中文測'}
        translations = {b'\0A\0': '<00>中測<00>'}
        for invalid in ('中', '文中', '中中', 'A中'):
            with self.subTest(order=invalid), self.assertRaisesRegex(ValueError, 'glyph order|Glyph order'):
                rebuild_bank(original, records, translations, glyphs, config, glyph_order=invalid)
        data, info = rebuild_bank(original, records, translations, glyphs, config,
                                  glyph_order='文中', adapt_preview_order=True)
        self.assertEqual(read_words(data)[0]['words'], [256, 257, 0])
        self.assertTrue(info['preview_glyph_order_adapted'])

    def test_per_bank_glyph_order_file_is_hash_and_source_pinned(self):
        import hashlib
        import tempfile
        from unittest.mock import patch
        from sf3patch.scenario2 import glyph_orders
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'orders.json'
            data = {'schema_version': 1, 'source_sha256': 'source', 'orders': {'DEMO': '中文'}}
            path.write_text(json.dumps(data), encoding='utf-8')
            config = {'source_sha256': 'source', 'banks': ['DEMO'],
                      'glyph_orders': {'path': 'orders.json',
                                       'sha256': hashlib.sha256(path.read_bytes()).hexdigest()}}
            with patch('sf3patch.scenario2.ROOT', Path(directory)):
                self.assertEqual(glyph_orders(config), {'DEMO': '中文'})
                path.write_text(json.dumps(dict(data, source_sha256='other')), encoding='utf-8')
                with self.assertRaisesRegex(ValueError, 'hash mismatch'):
                    glyph_orders(config)
                config['glyph_orders']['sha256'] = hashlib.sha256(path.read_bytes()).hexdigest()
                with self.assertRaisesRegex(ValueError, 'Invalid per-bank'):
                    glyph_orders(config)

    def test_medion_and_julian_reserve_rename_width(self):
        for hero in (0x15,0x20):
            with self.subTest(hero=hero):
                _,records,font,config=self.fixture()
                config['editable_hero_name_ids']=manifest()['editable_hero_name_ids']
                records[0]['words']=[17,hero,65,2,0]
                original,_=build_bank(b'',records,font)
                raw=b'\0'+bytes(records[0]['words'])
                text=f'<00><11><{hero:02X}>'+('中'*8)+'<02><00>'
                updated,_=rebuild_bank(original,records,{raw:text},{'中':(12,[0x7fe0]*12)},config)
                # 96 reserved pixels + 8*14 Chinese pixels exceed the line.
                self.assertIn(3,read_words(updated)[0]['words'])

    def test_name_width_lookup_skips_sf2_control_entries(self):
        _,records,_,config=self.fixture()
        config['name_id_line_base']=manifest()['name_id_line_base']
        records[256+0x37]['words']=[12,0]
        records[256+0x38]['words']=[19,0]
        records[256+0x39]['words']=[23,6,0]
        records[256+0x3b]['words']=[65]*4+[0]
        records[256+0x5e]['words']=[65]*8+[0]
        widths=dialogue_name_widths(records,{65:6},config)
        self.assertEqual(widths[2],24)
        self.assertEqual(widths[0x25],48)
        self.assertEqual(widths[0x15],96)
        self.assertFalse(any(i<=0 for i in widths))

    def test_shared_tree_components_roundtrip_without_message_changes(self):
        original, records, font, _ = self.fixture()
        compact, stats = build_bank(original, records, font, share_trees=True)
        self.assertEqual(read_words(compact), records)
        self.assertEqual(compact[48:48 + len(font)], font)
        self.assertGreater(stats['tree_pool_bytes_saved'], 0)
        self.assertLess(len(compact), len(original))
        # Pool addresses may be unaligned: native trees are byte-addressed.
        table = u32(compact, 24) - BASE
        self.assertLess(len({u32(compact, table + i * 8) for i in range(256)}), 256)

    def test_tree_pool_overlaps_containment_and_determinism(self):
        components = [b'abcd', b'cdef', b'efab', b'bc', b'abcd']
        pool = pack_tree_components(components)
        self.assertLessEqual(len(pool), 8)
        self.assertEqual(pool, pack_tree_components(reversed(components)))
        for component in components:
            self.assertIn(component, pool)
        self.assertEqual(pack_tree_components([]), b'')

    def test_tree_pool_binary_components_never_exceed_previous_packing(self):
        # Includes zero bytes, high bytes, repeated values and equal overlaps.
        import random
        rng = random.Random(205)
        for _ in range(40):
            components = [bytes(rng.choice([0, 1, 128, 255]) for _ in range(rng.randrange(1, 12)))
                          for _ in range(20)]
            baseline = bytearray()
            for component in sorted(set(components), key=lambda part: (-len(part), part)):
                if component not in baseline:
                    baseline.extend(component)
            pool = pack_tree_components(components)
            self.assertLessEqual(len(pool), len(baseline))
            self.assertEqual(pool, pack_tree_components(reversed(components)))
            for component in components:
                self.assertIn(component, pool)

    def test_measure_can_report_oversize_but_normal_build_rejects_it(self):
        _, _, font, config = self.fixture()
        records=[];translations={};glyphs={}
        for index in range(1024):
            text=f'A{index:04d}'
            words=[ord(c) for c in text]+[0]
            records.append(dict(page=index//256,line=index%256,
                                id=f'{index//256:02X}:{index%256:02X}',words=words))
            chars=''.join(chr(0x4e00+index*3+n) for n in range(3))
            translations[b'\0'+bytes(words)]='<00>'+chars+'<00>'
            for n,c in enumerate(chars):glyphs[c]=(12,[(index*3+n+1)<<3]*12)
        original,_=build_bank(b'',records,font)
        with self.assertRaisesRegex(ValueError,'Bank exceeds 64 KiB'):
            rebuild_bank(original,records,translations,glyphs,config)
        _,stats=rebuild_bank(original,records,translations,glyphs,config,enforce_capacity=False)
        self.assertLess(stats['capacity_remaining'],0)

    def test_manifest_and_public_translation_schema(self):
        result = verify(manifest())
        self.assertEqual(result['banks'], 85)
        self.assertTrue(result['status'].startswith('partial-'))

    def test_west_scene_coverage_and_source_controls(self):
        review=json.loads((ROOT/'data/scenario2-p03-review.json').read_text(encoding='utf-8'))
        rows={r['key']:r for r in translation_rows(manifest())}
        expected={f'X5SAR_W.BIN:08:{n:02X}' for n in range(0xcc,256)}
        expected.update(f'X5SAR_W.BIN:09:{n:02X}' for n in range(0x4d))
        self.assertEqual({r['location'] for r in review['entries']},expected)
        self.assertEqual(len(review['entries']),len(expected))
        retained=[]
        for entry in review['entries']:
            if entry['decision']=='retain-original-ellipsis':
                retained.append(entry)
                self.assertNotIn(entry['key'],rows)
            else:
                self.assertEqual(CONTROL.findall(rows[entry['key']]['zh']),entry['controls'],entry['location'])
        self.assertEqual(len(retained),6)

    def test_question_preview_uses_question_event_and_keeps_normal_data(self):
        locations={'scene':b'target','X5JINMEI.BIN:04:4B':b'ordinary','X5JINMEI.BIN:04:59':b'question'}
        original={b'target':'<00>中<1E><00>',b'ordinary':'<00>A<02><00>',b'question':'<00>B<1E><00>'}
        preview,destination=dialogue_preview(original,locations,'scene')
        self.assertEqual(destination,'X5JINMEI.BIN:04:59')
        self.assertEqual(preview[b'ordinary'],original[b'ordinary'])
        self.assertEqual(preview[b'question'],original[b'target'])
        self.assertEqual(original[b'question'],'<00>B<1E><00>')
        with self.assertRaisesRegex(ValueError,'existing translated source'):
            dialogue_preview(original,locations,'missing')

    def test_caller_wait_text_gets_preview_only_terminal_wait(self):
        locations={'scene':b'target','X5JINMEI.BIN:04:4B':b'ordinary'}
        for text, expected in [('<00>中<03>文<03><00>', '<00>中<03>文<02><00>'),
                               ('<00>中<01><00>', '<00>中<02><00>'),
                               ('<00>中<00>', '<00>中<02><00>'),
                               ('<00>中<02><00>', '<00>中<02><00>')]:
            with self.subTest(text=text):
                original={b'target':text,b'ordinary':'<00>A<02><00>'}
                preview,destination=dialogue_preview(original,locations,'scene')
                self.assertEqual(preview[locations[destination]],expected)
                self.assertEqual(preview[b'target'],text)
                self.assertEqual(original[b'ordinary'],'<00>A<02><00>')

    def test_headquarters_scene_coverage_and_controls(self):
        review=json.loads((ROOT/'data/scenario2-p05-review.json').read_text(encoding='utf-8'))
        rows={r['key']:r for r in translation_rows(manifest())}
        expected={f"X5S2SRM1.BIN:08:{n:02X}" for n in range(0xcc,256)}
        expected.update(f"X5S2SRM1.BIN:09:{n:02X}" for n in range(0x40))
        expected.update(f"X5S2SRM2.BIN:08:{n:02X}" for n in range(0xcc,0xfa))
        self.assertEqual(len(expected),162)
        self.assertEqual({r['location'] for r in review['entries']},expected)
        self.assertEqual(len(review['entries']),len(expected))
        translated=set();retained=[]
        for entry in review['entries']:
            if entry['decision']=='retain-original-ellipsis':
                retained.append(entry['location'])
                self.assertNotIn(entry['key'],rows)
            else:
                row=rows[entry['key']]
                self.assertEqual(CONTROL.findall(row['zh']),entry['controls'],entry['location'])
                self.assertRegex(row['zh'],r'[\u3400-\u9fff]',entry['location'])
                translated.add(entry['key'])
        self.assertEqual(len(translated),158)
        self.assertEqual(set(retained),{'X5S2SRM1.BIN:08:D4','X5S2SRM1.BIN:09:18','X5S2SRM1.BIN:09:36'})

    def test_aftermath_scene_scope_and_branch_controls(self):
        review=json.loads((ROOT/'data/scenario2-p04-review.json').read_text(encoding='utf-8'))
        rows={r['key']:r for r in translation_rows(manifest())}
        expected={f"{s['bank']}:{s['page']}:{n:02X}" for s in review['scopes']
                  for n in range(int(s['first'],16),int(s['last'],16)+1)}
        expected.update(review['extra_locations'])
        self.assertEqual(len(expected),103)
        self.assertEqual({r['location'] for r in review['entries']},expected)
        retained=[]
        entries={r['location']:r for r in review['entries']}
        for entry in review['entries']:
            if entry['decision']=='retain-original-ellipsis':
                retained.append(entry)
                self.assertNotIn(entry['key'],rows)
            else:
                self.assertEqual(CONTROL.findall(rows[entry['key']]['zh']),entry['controls'],entry['location'])
                self.assertRegex(rows[entry['key']]['zh'],r'[\u3400-\u9fff]',entry['location'])
        self.assertEqual(len(retained),2)
        self.assertNotEqual(entries['X5SARA23.BIN:08:D1']['key'],entries['X5SARA23.BIN:08:D2']['key'])
        for locations in review['context_groups'].values():
            self.assertTrue(set(locations)<=expected)


if __name__ == '__main__':
    unittest.main()
