#!/usr/bin/env python3
"""Create a conservative, private Scenario 3 DREAM page-00 UI seed."""
import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from sf3patch.codec import read_words
from sf3patch.controls import canonical
from sf3patch.disc import Disc
from sf3patch.project import manifest

CJK = re.compile('[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]')
TOKENS = re.compile(r'<[0-9A-F]{2}>')


def sha(data):
    return hashlib.sha256(data).hexdigest()


def review_hash(rows):
    # Hash parsed content so Git's LF/CRLF conversion cannot invalidate it.
    payload = json.dumps(rows, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode('utf-8')
    return sha(payload)


def scenario1_seed():
    cfg = manifest('B30-R2')
    if len(cfg['translation_stems']) != 34:
        raise ValueError('Expected all 34 B30-R2 translation files')
    translations = {}
    preserved = set()
    for stem in cfg['translation_stems']:
        rows = json.loads((ROOT / 'translations/scenario1' / (stem + '.json')).read_text(encoding='utf-8'))
        for row in rows:
            key = row['key']
            if key in translations or key in preserved:
                raise ValueError(f'Conflicting or duplicate Scenario 1 key: {key}')
            if row.get('preserve') is True:
                preserved.add(key)
            else:
                translations[key] = row
    return cfg, translations, preserved


def reviewed_edits():
    path = ROOT / 'data/scenario3-ui-edits.json'
    rows = json.loads(path.read_text(encoding='utf-8'))
    edits = {}
    for row in rows:
        if set(row) != {'key', 'zh', 'notes'}:
            raise ValueError('Review edits must contain only key, zh, and notes')
        key, zh, notes = row['key'], row['zh'], row['notes']
        if not re.fullmatch(r'[0-9a-f]{16}', key) or key in edits:
            raise ValueError(f'Invalid or duplicate review edit key: {key}')
        if not isinstance(zh, str) or not isinstance(notes, str) or not CJK.search(notes):
            raise ValueError(f'Review edit requires Chinese text and notes: {key}')
        edits[key] = {'zh': zh, 'notes': notes}
    return edits, review_hash(rows)


def font_glyphs(cfg):
    glyphs = set()
    checked = []
    for rel, expected in cfg['fonts'].items():
        path = ROOT / rel
        raw = path.read_bytes()
        if sha(raw) != expected:
            raise ValueError(f'B30-R2 font hash mismatch: {rel}')
        checked.append({'path': rel, 'sha256': expected})
        for line in raw.decode('ascii').splitlines():
            if line.startswith('ENCODING '):
                fields = line.split()
                if len(fields) == 2:
                    try:
                        value = int(fields[1])
                    except ValueError:
                        continue
                    if value >= 0:
                        glyphs.add(value)
    return glyphs, checked


def atomic_controls(text):
    pos = 0
    while True:
        match = TOKENS.search(text, pos)
        if match is None:
            return True
        token = match.group(0)
        pos = match.end()
        if token in ('<08>', '<09>', '<11>'):
            argument = TOKENS.match(text, pos)
            if argument is None:
                return False
            pos = argument.end()


def validate_controls(raw, zh):
    source = canonical(raw)
    if not (source.startswith('<00>') and source.endswith('<00>') and
            zh.startswith('<00>') and zh.endswith('<00>')):
        return False
    if not atomic_controls(source) or not atomic_controls(zh):
        return False
    return TOKENS.findall(source) == TOKENS.findall(zh)


def prepare(source, out):
    source = source.resolve()
    scenario3 = json.loads((ROOT / 'data/scenario3.json').read_text(encoding='utf-8'))
    source_sha256 = scenario3['source_sha256']
    if sha(source.read_bytes()) != source_sha256:
        raise ValueError('Unsupported Scenario 3 source Track 1 SHA-256')
    out = out.resolve()
    if not out.is_relative_to(ROOT / 'build'):
        raise ValueError('Private outputs must remain under ignored build/')
    cfg, s1, preserves = scenario1_seed()
    edits, edits_sha256 = reviewed_edits()
    if not set(edits).issubset(s1):
        raise ValueError('Every review edit must refer to a non-preserve Scenario 1 translation key')
    glyphs, fonts = font_glyphs(cfg)
    disc = Disc(source)
    try:
        files = {record['name']: record for record in disc.files}
        record = files.get('X5DREAM.BIN')
        if not record:
            raise ValueError('X5DREAM.BIN not found in supported source')
        bank = disc.read(record['lba'], record['size'])
        pinned_bank = next(row for row in scenario3['banks'] if row['name'] == 'X5DREAM.BIN')
        if sha(bank) != pinned_bank['sha256']:
            raise ValueError('X5DREAM.BIN does not match data/scenario3.json')
        rows = read_words(bank)
        page0 = [row for row in rows if row['page'] == 0]
        unique_keys = {}
        for row in page0:
            words = row['words']
            if any(word > 255 for word in words):
                continue
            raw = b'\0' + bytes(words)
            key = sha(raw)[:16]
            unique_keys.setdefault(key, []).append(row)

        candidate, context = [], []
        counts = {'page00_records': len(page0), 'page00_unique_source_keys': len(unique_keys),
                  'matched_unique_keys': 0, 'matched_locations': 0, 'skipped_preserve': 0,
                  'skipped_no_match': 0, 'skipped_control_mismatch': 0,
                  'skipped_without_cjk': 0, 'skipped_unsupported_glyph': 0,
                  'skipped_non_byte_words': sum(1 for row in rows if row['page'] == 0 and any(w > 255 for w in row['words']))}
        accepted_keys = set()
        applied_edits = set()
        for key, matches in unique_keys.items():
            if key in preserves:
                counts['skipped_preserve'] += len(matches)
                continue
            row = s1.get(key)
            if row is None:
                counts['skipped_no_match'] += len(matches)
                continue
            zh = row['zh']
            raw = b'\0' + bytes(matches[0]['words'])
            if not validate_controls(raw, zh):
                counts['skipped_control_mismatch'] += len(matches)
                continue
            if key in edits:
                zh = edits[key]['zh']
                if not validate_controls(raw, zh):
                    raise ValueError(f'Review edit control sequence mismatch: {key}')
                applied_edits.add(key)
            if not CJK.search(zh):
                counts['skipped_without_cjk'] += len(matches)
                continue
            unsupported = sorted({ord(ch) for ch in zh if ord(ch) > 127 and ord(ch) not in glyphs})
            if unsupported:
                counts['skipped_unsupported_glyph'] += len(matches)
                continue
            accepted_keys.add(key)
            counts['matched_unique_keys'] = len(accepted_keys)
            candidate.append({'key': key, 'location': f"X5DREAM.BIN:00:{matches[0]['line']:02X}", 'zh': zh})
            for match in matches:
                match_raw = b'\0' + bytes(match['words'])
                if sha(match_raw)[:16] != key:
                    raise ValueError(f'Source key self-check failed at X5DREAM.BIN:{match["id"]}')
                match_source = canonical(match_raw)
                if not (match_source.startswith('<00>') and match_source.endswith('<00>') and atomic_controls(match_source)):
                    raise ValueError(f'Canonical source validation failed at X5DREAM.BIN:{match["id"]}')
                context.append({'location': f"X5DREAM.BIN:00:{match['line']:02X}", 'key': key,
                                'source': match_source, 'zh': zh})
                counts['matched_locations'] += 1
        if applied_edits != set(edits):
            missing_edits = sorted(set(edits) - applied_edits)
            raise ValueError(f'Review edit keys did not match supported page 00: {missing_edits}')
        candidate.sort(key=lambda row: row['location'])
        identity = [(row['key'], row['location'], row['zh']) for row in candidate]
        if len(set(identity)) != len(identity) or len({row['location'] for row in candidate}) != len(candidate):
            raise ValueError('Candidate row/location duplication')
        if len({row['key'] for row in candidate}) != len(candidate):
            raise ValueError('Candidate contains duplicate keys')
        for row in candidate:
            if not (row['zh'].startswith('<00>') and row['zh'].endswith('<00>') and atomic_controls(row['zh'])):
                raise ValueError(f'Candidate boundary/control validation failed: {row["key"]}')
            if not CJK.search(row['zh']) or any(ord(ch) > 127 and ord(ch) not in glyphs for ch in row['zh']):
                raise ValueError(f'Candidate CJK/font coverage validation failed: {row["key"]}')
        if not candidate:
            raise ValueError('No supported UI matches; refusing empty output directory')
        out.mkdir(parents=True, exist_ok=False)
        (out / 'context.json').write_text(json.dumps(context, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        (out / 'candidate-ui.json').write_text(json.dumps(candidate, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        summary = {'schema_version': 1, 'status': 'private conservative S3 page-00 seed; review required',
                   'source_sha256': source_sha256, 'source_bank': 'X5DREAM.BIN',
                   'source_bank_sha256': sha(bank), 'source_page': '00',
                   'scenario1_release': 'B30-R2', 'scenario1_translation_files': len(cfg['translation_stems']),
                   'scenario1_unique_translation_keys': len(s1) + len(preserves),
                   'scenario1_preserve_keys_skipped': len(preserves),
                   'review_edits': {'path': 'data/scenario3-ui-edits.json',
                                    'sha256': edits_sha256, 'hash_basis': 'canonical-json-utf8',
                                    'applied': sum(row['key'] in edits for row in candidate)},
                   'fonts': fonts,
                   'supported_glyphs_used': len({ord(ch) for row in candidate for ch in row['zh'] if ord(ch) > 127}),
                   'counts': counts, 'coverage_locations': counts['matched_locations'],
                   'coverage_unique_keys': counts['matched_unique_keys'],
                   'candidate_schema': ['key', 'location', 'zh'],
                   'public_candidate_path': 'translations/scenario3/ui.json',
                   'no_source_or_raw_words_in_public_rows': True,
                   'not_compiled_or_playable': True}
        (out / 'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        return summary
    finally:
        disc.fp.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, required=True, help='English v24 Scenario 3 Track 1 BIN')
    parser.add_argument('--out', type=Path, required=True, help='New private output directory under build/')
    args = parser.parse_args()
    try:
        result = prepare(args.source, args.out)
        print(json.dumps(result, ensure_ascii=False))
        return 0
    except (ValueError, OSError, KeyError, IndexError) as exc:
        print(f'Error: {exc}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
