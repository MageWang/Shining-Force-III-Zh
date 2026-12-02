#!/usr/bin/env python3
"""Summarize Scenario 1–3 text-key denominators and translation-data matches.

The report contains sanitized counts and hashes only. Source text is never
written to the output. This is a data inventory, not a completion estimate.
"""
import argparse
import hashlib
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from sf3patch.codec import read_words
from sf3patch.controls import canonical
from sf3patch.disc import Disc
from sf3patch.project import sha

CONTROL = re.compile(r'<[0-9A-F]{2}>')
PARTS = ('scenario1', 'scenario2', 'scenario3')


def source_inventory(part, source, expected_sha=None, expected_volume=None):
    source = source.resolve()
    digest = sha(source)
    if expected_sha and digest != expected_sha:
        raise ValueError(f'{part} source SHA-256 does not match its public metadata')

    disc = Disc(source)
    keys = {}
    record_count = bank_count = unkeyable = 0
    try:
        volume = disc.volume
        if expected_volume and volume != expected_volume:
            raise ValueError(f'{part} source volume ID is {volume!r}, expected {expected_volume!r}')
        for record in disc.files:
            name = record['name']
            if not (name.startswith('X5') and name.endswith('.BIN')):
                continue
            bank_count += 1
            for row in read_words(disc.read(record['lba'], record['size'])):
                record_count += 1
                words = row['words']
                if any(word > 255 for word in words):
                    unkeyable += 1
                    continue
                raw = b'\0' + bytes(words)
                key = hashlib.sha256(raw).hexdigest()[:16]
                entry = keys.setdefault(key, {'has_letters': False})
                plain = CONTROL.sub('', canonical(raw))
                if any(char.isalpha() for char in plain):
                    entry['has_letters'] = True
    finally:
        disc.fp.close()

    return {
        'source_sha256': digest,
        'volume_id': volume,
        'x5_bank_count': bank_count,
        'record_count': record_count,
        'unique_raw_keys': len(keys),
        'unique_keys_with_letters': sum(value['has_letters'] for value in keys.values()),
        'unkeyable_records': unkeyable,
    }, set(keys)


def translation_inventory(part, source_keys):
    folder = ROOT / 'translations' / part
    metadata_path = ROOT / 'data' / (part + '.json')
    metadata = json.loads(metadata_path.read_text(encoding='utf-8')) if metadata_path.exists() else {}
    if 'translation_stems' in metadata:
        folder = ROOT / metadata.get('translation_dir', 'translations/' + part)
        files = [folder / (stem + '.json') for stem in metadata['translation_stems']]
    else:
        files = sorted(folder.glob('*.json')) if folder.exists() else []
    zh_rows = defaultdict(int)
    preserve_rows = defaultdict(int)
    file_count = 0

    for path in files:
        file_count += 1
        rows = json.loads(path.read_text(encoding='utf-8-sig'))
        if isinstance(rows, dict):
            rows = rows.get('translations', [])
        if not isinstance(rows, list):
            raise ValueError(f'Invalid translation data in {path.name}')
        for row in rows:
            if not isinstance(row, dict) or not row.get('key'):
                raise ValueError(f'Invalid translation row in {path.name}')
            key = row['key']
            if not re.fullmatch(r'[0-9a-f]{16}', key):
                raise ValueError(f'Invalid source key in {path.name}')
            if row.get('preserve') is True:
                preserve_rows[key] += 1
            elif isinstance(row.get('zh'), str):
                zh_rows[key] += 1
            else:
                raise ValueError(f'Row has neither zh nor preserve in {path.name}')

    zh_keys = set(zh_rows)
    preserve_keys = set(preserve_rows)
    cross_type = zh_keys & preserve_keys
    duplicate_zh_rows = sum(count - 1 for count in zh_rows.values() if count > 1)
    duplicate_preserve_rows = sum(count - 1 for count in preserve_rows.values() if count > 1)
    matched_zh = zh_keys & source_keys
    matched_preserve = preserve_keys & source_keys

    return {
        'translation_files': file_count,
        'zh_unique_keys_excluding_preserve': len(zh_keys),
        'zh_keys_matching_source': len(matched_zh),
        'zh_keys_not_in_source': len(zh_keys - source_keys),
        'zh_key_source_match_rate': len(matched_zh) / len(zh_keys) if zh_keys else None,
        'preserve_unique_keys': len(preserve_keys),
        'preserve_keys_matching_source': len(matched_preserve),
        'preserve_keys_not_in_source': len(preserve_keys - source_keys),
        'preserve_key_source_match_rate': len(matched_preserve) / len(preserve_keys) if preserve_keys else None,
        'duplicate_zh_rows': duplicate_zh_rows,
        'duplicate_preserve_rows': duplicate_preserve_rows,
        'keys_marked_both_zh_and_preserve': len(cross_type),
    }


def build_summary(sources):
    scenario1_meta = json.loads((ROOT / 'data/scenario1.json').read_text(encoding='utf-8'))
    scenario3_meta = json.loads((ROOT / 'data/scenario3.json').read_text(encoding='utf-8'))
    scenario2_path = ROOT / 'data/scenario2.json'
    scenario2_meta = json.loads(scenario2_path.read_text(encoding='utf-8')) if scenario2_path.exists() else {}
    expected = {
        'scenario1': scenario1_meta['source_sha256'],
        'scenario2': scenario2_meta.get('source_sha256'),
        'scenario3': scenario3_meta['source_sha256'],
    }
    volumes = {'scenario1': 'SHINING_FORCE_3_1',
               'scenario2': 'SHINING_FORCE_3_2',
               'scenario3': 'SHINING_FORCE_3_3'}

    scenarios = {}
    keysets = {}
    for part in PARTS:
        source_stats, keysets[part] = source_inventory(
            part, sources[part], expected[part], volumes[part])
        trans_stats = translation_inventory(part, keysets[part])
        if any(trans_stats[field] for field in (
                'zh_keys_not_in_source', 'preserve_keys_not_in_source', 'duplicate_zh_rows',
                'duplicate_preserve_rows', 'keys_marked_both_zh_and_preserve')):
            raise ValueError(f'{part} has duplicate, conflicting, or unmatched translation keys')
        scenarios[part] = {**source_stats, **trans_stats}

    denominator = sum(scenarios[part]['unique_raw_keys'] for part in PARTS)
    matched_zh_total = sum(scenarios[part]['zh_keys_matching_source'] for part in PARTS)
    preserve_total = sum(scenarios[part]['preserve_unique_keys'] for part in PARTS)
    return {
        'schema_version': 1,
        'status': 'source-key and translation-data audit; not an overall completion estimate',
        'all_translation_key_checks_passed': True,
        'scenarios': scenarios,
        'trilogy_denominator_unique_raw_keys_sum_no_cross_scenario_dedup': denominator,
        'trilogy_matching_zh_keys_sum': matched_zh_total,
        'trilogy_source_key_data_coverage_ratio': matched_zh_total / denominator if denominator else None,
        'trilogy_unique_preserve_keys_sum_separate': preserve_total,
        'source_hash_validation': {
            'scenario1': 'matches data/scenario1.json pinned SHA-256',
            'scenario2': ('matches data/scenario2.json pinned SHA-256' if expected['scenario2'] else
                          'SHA-256 computed for this audit only; volume checked; no pinned manifest'),
            'scenario3': 'matches data/scenario3.json pinned SHA-256',
        },
        'limits': [
            'Scenario denominators are summed separately; matching keys across scenarios are not deduplicated.',
            'A source-key match is translation data only, not compiled, installed, or playable coverage.',
            'Letter detection is mechanical after canonical control-token removal; UI, story, names, and code are not classified separately.',
            'Preserve keys are listed separately and are excluded from zh-key counts.',
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--scenario1-source', type=Path, required=True,
                        help='Scenario 1 English v24 Track 1 BIN')
    parser.add_argument('--scenario2-source', type=Path, required=True,
                        help='Scenario 2 English v24 Track 1 BIN')
    parser.add_argument('--scenario3-source', type=Path, required=True,
                        help='Scenario 3 English v24 Track 1 BIN')
    parser.add_argument('--out', type=Path, required=True,
                        help='New sanitized JSON output path under ignored build/')
    args = parser.parse_args()
    try:
        out = args.out.resolve()
        build = (ROOT / 'build').resolve()
        if not out.is_relative_to(build) or out.suffix.lower() != '.json':
            raise ValueError('--out must be a .json path under ignored build/')
        if out.exists():
            raise ValueError('--out must not already exist')
        summary = build_summary({
            'scenario1': args.scenario1_source,
            'scenario2': args.scenario2_source,
            'scenario3': args.scenario3_source,
        })
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        print(json.dumps({
            'output': str(out.relative_to(ROOT / 'build')),
            'trilogy_denominator_unique_raw_keys_sum_no_cross_scenario_dedup': summary['trilogy_denominator_unique_raw_keys_sum_no_cross_scenario_dedup'],
            'trilogy_matching_zh_keys_sum': summary['trilogy_matching_zh_keys_sum'],
            'trilogy_source_key_data_coverage_ratio': summary['trilogy_source_key_data_coverage_ratio'],
            'trilogy_unique_preserve_keys_sum_separate': summary['trilogy_unique_preserve_keys_sum_separate'],
        }, ensure_ascii=False, separators=(',', ':')))
        return 0
    except (OSError, ValueError, KeyError, IndexError) as exc:
        print(f'Error: {exc}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
