#!/usr/bin/env python3
"""Inventory non-X5 assets and preview known SPR regions; never edit a disc."""
import argparse
import collections
import hashlib
import json
import re
import sys
from pathlib import Path

from sf3patch.disc import Disc
from sf3patch.graphics import region_png, validate_profile
from sf3patch.project import ROOT, manifest, sha

PRINTABLE = re.compile(rb'[\x20-\x7e]{4,}')
UI_WORDS = re.compile(rb'\b(?:save|load|continue|start|game|battle|attack|defend|magic|item|option|sound|stereo|mono|memory|chapter|complete|level|experience|configuration|new|overwrite|controller|return|status|equip|class|skill|team|name|music|jingle|voice)\b', re.I)
MEDIA_EXTENSIONS = {'.CPK', '.SEQ', '.TON'}


def ascii_candidates(data):
    """Heuristics only; offsets do not establish reachability or rendering."""
    result = []
    for match in PRINTABLE.finditer(data):
        text = match.group()
        if len(text) > 180 or not UI_WORDS.search(text):
            continue
        result.append({'offset': match.start(), 'source_ascii': text.decode('ascii'),
                       'nul_terminated': match.end() < len(data) and data[match.end()] == 0,
                       'status': 'needs_reference_and_runtime_review'})
    return result


def audit(image, out):
    config = manifest()
    digest = sha(image)
    previous = manifest('B30-R2')
    allowed = {config['source_sha256']: 'english-v24', previous['target_sha256']: previous['release'],
               config['target_sha256']: config['release']}
    if digest not in allowed:
        raise ValueError('Image SHA-256 is not a supported English v24 or released Scenario 1 image')
    out = out.resolve()
    if not out.is_relative_to((ROOT / 'build').resolve()):
        raise ValueError('Audit contains original text and previews; output must be under ignored build/')
    profiles = json.loads((ROOT / 'data/scenario1-graphics.json').read_text(encoding='utf-8'))
    by_name = {item['file']: item for item in profiles['resources']}
    if len(by_name) != len(profiles['resources']):
        raise ValueError('Duplicate sprite profile')
    for profile in by_name.values():
        validate_profile(profile)
    out.mkdir(parents=True, exist_ok=False)
    disc = Disc(image)
    inventory, strings, previews = [], [], []
    extensions = collections.Counter()
    skipped_media = 0
    x5_count = 0
    try:
        for record in disc.files:
            name = record['name']
            if name in config['banks']:
                x5_count += 1
                continue
            data = disc.read(record['lba'], record['size'])
            extension = Path(name).suffix.upper()
            extensions[extension or '(none)'] += 1
            inventory.append({'file': name, 'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()})
            if extension in MEDIA_EXTENSIONS or name == 'VOICE.DAT':
                skipped_media += 1
            else:
                for candidate in ascii_candidates(data):
                    strings.append({'file': name, **candidate})
            if name not in by_name:
                continue
            profile = by_name[name]
            expected = profile['sha256']
            if digest == config['target_sha256']:
                expected = config.get('graphics', {}).get('asset_sha256', {}).get(name, expected)
            if len(data) != profile['bytes'] or hashlib.sha256(data).hexdigest() != expected:
                raise ValueError(f'{name}: sprite profile hash/size mismatch')
            for region in profile['regions']:
                filename = Path(name).stem + '-' + region['id'] + '.png'
                (out / filename).write_bytes(region_png(data, region))
                previews.append({'file': name, 'png': filename, 'region': region['id'],
                                 'offset': region['offset'], 'width': region['width'], 'height': region['height']})
        if set(by_name) - {r['file'] for r in inventory}:
            raise ValueError('A configured sprite is absent from the image')
    finally:
        disc.fp.close()
    summary = {'image_kind': allowed[digest], 'image_sha256': digest,
               'disc_files': len(inventory) + x5_count, 'x5_files_excluded': x5_count,
               'nonx5_files': len(inventory), 'extensions': dict(sorted(extensions.items())),
               'media_files_not_string_scanned': skipped_media, 'ascii_candidates': len(strings),
               'ascii_candidate_files': len({r['file'] for r in strings}),
               'sprite_files_previewed': len(by_name), 'preview_regions': len(previews),
               'disc_modified': False, 'runtime_verified': False}
    report = {'summary': summary, 'files': inventory, 'ascii_candidates': strings, 'previews': previews,
              'limitations': ['ASCII matches are candidates, not confirmed visible text.',
                              'Keyword heuristics omit other labels, short strings and non-ASCII encodings.',
                              'Media, compressed resources and non-ASCII text are not text-decoded.',
                              'The STTL1 End prefix is preserved pending user confirmation.',
                              'SPR previews do not establish runtime placement or transparency.']}
    (out / 'audit.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--image', required=True, type=Path, help='Supported English v24 or R2 Track 1 BIN')
    parser.add_argument('--out', required=True, type=Path, help='New directory under ignored build/')
    args = parser.parse_args()
    try:
        print(json.dumps(audit(args.image, args.out), ensure_ascii=False))
        return 0
    except (ValueError, OSError, KeyError) as error:
        print(f'Error: {error}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
