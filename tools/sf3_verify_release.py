#!/usr/bin/env python3
"""Read back a Scenario 1 release and verify text, graphics and held boundaries."""
import argparse
import hashlib
import json
import sys
from pathlib import Path

from sf3patch.codec import read_words
from sf3patch.disc import Disc
from sf3patch.graphics_build import validate_changes
from sf3patch.project import ROOT, manifest, require_source, sha, verify
from sf3patch.rendering import patch_dialog_confirm


def check(source, target, audio, release=None):
    verify(release)
    cfg = manifest(release)
    require_source(source, cfg)
    if sha(target) != cfg['target_sha256'] or sha(audio) != cfg['source_audio_sha256']:
        raise ValueError('Release image/audio SHA-256 mismatch')
    source_disc, target_disc = Disc(source), Disc(target)
    name_records = 0
    unchanged = 0
    banks = set(cfg['banks'])
    graphics = cfg.get('graphics', {}).get('asset_sha256', {})
    source_graphics, target_graphics = {}, {}
    try:
        before = {r['name']: r for r in source_disc.files}
        after = {r['name']: r for r in target_disc.files}
        if before.keys() != after.keys() or source_disc.volume != target_disc.volume:
            raise ValueError('Disc identity or file inventory changed')
        if source_disc.read(0, 16 * 2048) != target_disc.read(0, 16 * 2048):
            raise ValueError('Saturn boot/system area changed')
        for name in before:
            a, b = before[name], after[name]
            original = source_disc.read(a['lba'], a['size'])
            localized = target_disc.read(b['lba'], b['size'])
            if name in banks:
                if hashlib.sha256(localized).hexdigest() != cfg['bank_sha256'][name]:
                    raise ValueError(f'{name}: compiled text hash mismatch')
                names = lambda rows: {(r['page'], r['line']): r['words'] for r in rows
                                      if r['page'] == 1 and 0x37 <= r['line'] <= 0x4e}
                old = names(read_words(original))
                if old != names(read_words(localized)):
                    raise ValueError(f'{name}: player-editable names changed')
                name_records += len(old)
            elif name == 'X003.BIN':
                if localized != patch_dialog_confirm(original)[0]:
                    raise ValueError('Unexpected engine changes')
            elif name in graphics:
                if hashlib.sha256(localized).hexdigest() != graphics[name]:
                    raise ValueError(f'{name}: graphics hash mismatch')
                source_graphics[name], target_graphics[name] = original, localized
            elif original != localized:
                raise ValueError(f'{name}: unapproved non-text change')
            else:
                unchanged += 1
        if graphics:
            settings = cfg['graphics']
            profiles = {r['file']: r for r in json.loads((ROOT / settings['profiles']).read_text(encoding='utf-8'))['resources']}
            policy = json.loads((ROOT / settings['policy']).read_text(encoding='utf-8'))
            validate_changes(source_graphics, target_graphics, profiles, policy)
    finally:
        source_disc.fp.close()
        target_disc.fp.close()
    require_source(source, cfg)
    return {'release': cfg['release'], 'source_sha256': cfg['source_sha256'], 'track1_sha256': cfg['target_sha256'],
            'all_checks_passed': True, 'files_checked': len(before), 'text_banks_checked': len(banks),
            'player_name_records_checked': name_records, 'unchanged_files_outside_allowlist': unchanged,
            'graphics_checked': sorted(graphics), 'end_and_embedded_labels_preserved': True,
            'boot_and_identity_preserved': True, 'audio_unchanged': True, 'source_unchanged': True,
            'normal_save_runtime_verified': False, 'trilogy_inheritance_verified': False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--target', type=Path, required=True)
    parser.add_argument('--audio', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True, help='New verification JSON file')
    parser.add_argument('--release')
    args = parser.parse_args()
    try:
        result = check(args.source, args.target, args.audio, args.release)
        args.out.parent.mkdir(parents=True, exist_ok=True)
        with args.out.open('x', encoding='utf-8') as stream:
            json.dump(result, stream, ensure_ascii=False, indent=2)
        print(json.dumps(result, ensure_ascii=False))
        return 0
    except (ValueError, OSError, KeyError, IndexError, AssertionError) as error:
        print(f'Error: {error}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
