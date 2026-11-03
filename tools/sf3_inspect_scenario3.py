#!/usr/bin/env python3
"""Inventory the supported local Scenario 3 English v24 image (local-only context)."""
import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from sf3patch.codec import BASE, build_bank, read_words, u32
from sf3patch.disc import Disc
from sf3patch.project import manifest, sha as file_sha

SOURCE_SHA256 = '5f843eedc1ff5b680c0a3437a75091db3d6f2216075aa94a910b71ba46701b5a'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def inventory(source, out, audio=None, scenario1_source=None):
    source = source.resolve()
    if sha(source.read_bytes()) != SOURCE_SHA256:
        raise ValueError('Unsupported source Track 1 SHA-256')
    out = out.resolve()
    if not out.is_relative_to(ROOT / 'build'):
        raise ValueError('Private context output must remain under build/')
    disc = Disc(source)
    try:
        files = {r['name']: r for r in disc.files}
        banks, failures, context = [], [], []
        for name, rec in sorted(files.items()):
            if not (name.startswith('X5') and name.endswith('.BIN')):
                continue
            raw = disc.read(rec['lba'], rec['size'])
            try:
                records = read_words(raw)
            except (ValueError, IndexError, StopIteration, OverflowError) as exc:
                failures.append({'name': name, 'error': type(exc).__name__})
                continue
            banks.append({'name': name, 'lba': rec['lba'], 'size': rec['size'], 'sha256': sha(raw),
                          'records': len(records), 'page_0_7_records': sum(x['page'] < 8 for x in records),
                          'page_8_plus_records': sum(x['page'] >= 8 for x in records),
                          'header_pointer_offsets': {str(i): u32(raw, i) for i in (0, 12, 24, 36)}})
            context.extend({'bank': name, **row} for row in records)
        if not banks or failures:
            raise ValueError(f'Bank parsing failures: {failures}')
        roundtrips = {}
        for name in ('X5DREAM.BIN', 'X5BTL304.BIN'):
            rec = files[name]
            original = disc.read(rec['lba'], rec['size'])
            rows = read_words(original)
            font = original[48:u32(original, 12) - BASE]
            rebuilt, stats = build_bank(original, rows, font)
            decoded_rebuilt = read_words(rebuilt)
            if decoded_rebuilt != rows:
                raise ValueError(f'{name} rebuilt decode differs from source records')
            if len(rebuilt) > 65536:
                raise ValueError(f'{name} rebuilt beyond 65536 bytes')
            roundtrips[name] = {'records': len(rows), 'font_bytes': len(font), **stats,
                                'read_words_matches_source': True, 'within_65536': True}
        overlap = {'status': 'not calculated; pass --scenario1-source to compare'}
        if scenario1_source:
            cfg = manifest('B30-R2')
            if file_sha(scenario1_source) != cfg['source_sha256']:
                raise ValueError('Scenario 1 source does not match B30-R2 source SHA-256')
            s1disc = Disc(scenario1_source)
            try:
                s1files = {r['name']: r for r in s1disc.files}
                s1keys, s1wide = set(), 0
                for bank_name in cfg['bank_order']:
                    r = s1files[bank_name]
                    for row in read_words(s1disc.read(r['lba'], r['size'])):
                        if any(word > 255 for word in row['words']):
                            s1wide += 1
                        else:
                            s1keys.add(sha(b'\0' + bytes(row['words']))[:16])
            finally:
                s1disc.fp.close()
            s3keys, s3wide = set(), 0
            for row in context:
                if any(word > 255 for word in row['words']):
                    s3wide += 1
                else:
                    s3keys.add(sha(b'\0' + bytes(row['words']))[:16])
            overlap = {'status': 'calculated', 'scenario1_unique_keys': len(s1keys),
                       'scenario3_unique_keys': len(s3keys), 'shared_keys': len(s1keys & s3keys),
                       'scenario1_records_excluded_words_over_255': s1wide,
                       'scenario3_records_excluded_words_over_255': s3wide,
                       'note': 'key overlap count only; no Scenario 1 translations copied'}
        metadata = {
            'schema_version': 1, 'game': 'Shining Force III Scenario 3', 'base': 'English v24',
            'source_sha256': SOURCE_SHA256,
            'volume': disc.volume, 'x5_bank_count': len(banks), 'record_count': sum(b['records'] for b in banks),
            'page_0_7_records': sum(b['page_0_7_records'] for b in banks),
            'page_8_plus_records': sum(b['page_8_plus_records'] for b in banks),
            'parse_failures': failures, 'banks': banks,
            'opening_bank_candidates': [b['name'] for b in banks if b['name'] in ('X5DREAM.BIN', 'X5SAMPLE.BIN')],
            'battle_bank_filenames': [b['name'] for b in banks if 'BTL' in b['name']],
            'page_layout_observations': [
                {'bank': 'X5DREAM.BIN', 'page_8': 'FrostBlade/MetalJacket shared skills',
                 'page_9': 'generic field descriptions', 'classification': 'structural; broader script mapping pending'},
                {'bank': 'X5BTL304.BIN', 'page_8': 'shared skills', 'page_9': 'shared battle messages',
                 'page_10': 'distinct trial story', 'classification': 'structural; broader script mapping pending'},
                {'bank': 'X5OP201.BIN', 'page_8': 'equipment prompts',
                 'classification': 'different page layout; broader script mapping pending'},
            ],
            'roundtrip_build_checks': roundtrips,
            'scenario1_exact_raw_key_overlap': overlap,
            'local_context_export': str(out.relative_to(ROOT) / 'context.json') + ' (original decoded words; local only)',
            'status': 'inventory only; Scenario 3 is not localized or playable as a patched build',
        }
        out.mkdir(parents=True, exist_ok=False)
        (out / 'context.json').write_text(json.dumps(context, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
        if audio:
            metadata['source_audio_sha256'] = sha(audio.read_bytes())
        (out / 'metadata.json').write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        return metadata
    finally:
        disc.fp.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, required=True, help='English v24 MODE1/2352 Track 1 BIN')
    parser.add_argument('--out', type=Path, required=True, help='New private output directory under build/')
    parser.add_argument('--audio', type=Path, help='Optional raw Track 2 audio file')
    parser.add_argument('--scenario1-source', type=Path, help='Optional B30-R2 Scenario 1 source for overlap count')
    args = parser.parse_args()
    try:
        result = inventory(args.source, args.out, args.audio, args.scenario1_source)
        print(json.dumps({k: result[k] for k in ('x5_bank_count', 'record_count', 'page_0_7_records',
              'page_8_plus_records', 'parse_failures', 'scenario1_exact_raw_key_overlap',
              'roundtrip_build_checks', 'status')}, ensure_ascii=False))
        return 0
    except (ValueError, OSError, KeyError, IndexError, AssertionError) as exc:
        print(f'Error: {exc}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
