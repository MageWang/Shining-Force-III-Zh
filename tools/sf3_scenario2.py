#!/usr/bin/env python3
"""Verify, measure or build the partial Scenario 2 prototype; output stays local."""
import argparse
import hashlib
import json
import shutil
import sys
from pathlib import Path

from sf3patch import bps
from sf3patch.disc import Disc
from sf3patch.project import ROOT, reconstruct, sha, source_records, translation_rows
from sf3patch.controls import canonical
from sf3patch.scenario2 import build, inventory, manifest, verify, graphics_config


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    commands.add_parser('verify')
    for name in ('build', 'context', 'inventory', 'measure'):
        sub = commands.add_parser(name)
        sub.add_argument('--source', type=Path, required=True)
        sub.add_argument('--out', type=Path, required=True)
        if name == 'build':
            sub.add_argument('--audio', type=Path, required=True)
            sub.add_argument('--dialogue-preview', help='Display one translated source location in the opening; TEST ONLY')
            sub.add_argument('--ui-preview', action='append', metavar='SLOT=LOCATION',
                             help='Substitute plain text in equipment-description or item-description; repeat for both; TEST ONLY')
            sub.add_argument('--graphics-preview', choices=('chapter1', 'chapter2', 'chapter3', 'chapter4', 'chapter5', 'chapter6', 'ends', 'ending'), help='Display graphics in the title slot; TEST ONLY')
    args = parser.parse_args()
    try:
        config = manifest()
        result = verify(config)
        if args.command != 'verify':
            source, out = args.source.resolve(), args.out.resolve()
            if not out.is_relative_to(ROOT / 'build'):
                raise ValueError('Scenario 2 prototype/context output must remain under ignored build/')
            if sha(source) != config['source_sha256']:
                raise ValueError('Wrong Scenario 2 source Track 1 SHA-256')
            disc = Disc(source)
            if disc.volume != config['volume'] or len(disc.files) != config['file_count']:
                raise ValueError('Unexpected Scenario 2 disc layout')
            disc.fp.close()
            if args.command == 'inventory':
                result.update(inventory(source, out, config))
            elif args.command == 'measure':
                result.update(build(source, None, config))
                out.parent.mkdir(parents=True, exist_ok=True)
                with out.open('x', encoding='utf-8') as stream:
                    json.dump(result, stream, ensure_ascii=False, indent=2)
            elif args.command == 'context':
                _, locations, _ = source_records(source, config)
                reconstruct(config, locations)
                out.parent.mkdir(parents=True, exist_ok=True)
                with out.open('x', encoding='utf-8') as stream:
                    json.dump([{**r, 'source': canonical(locations[r['location']])}
                               for r in translation_rows(config)], stream, ensure_ascii=False, indent=2)
                result.update(context=str(out), local_only=True)
            else:
                audio = args.audio.resolve()
                if sha(audio) != config['source_audio_sha256']:
                    raise ValueError('Wrong Scenario 2 source Track 2 SHA-256')
                out.mkdir(parents=True, exist_ok=False)
                preview = args.dialogue_preview
                gfx_preview = args.graphics_preview
                ui = args.ui_preview
                if sum(bool(mode) for mode in (preview, gfx_preview, ui)) > 1:
                    raise ValueError('Choose dialogue, graphics or UI preview')
                prefix = config['prefix']
                if preview:
                    import re
                    prefix += '-PREVIEW-' + re.sub('[^A-Za-z0-9_-]', '_', preview)
                if gfx_preview:
                    prefix += '-PREVIEW-GRAPHICS-' + gfx_preview
                if ui:
                    prefix += '-PREVIEW-UI'
                target = out / (prefix + '-Track1.bin')
                result.update(build(source, target, config, preview_location=preview, graphics_preview=gfx_preview, ui_previews=ui))
                metadata = dict(game=config['game'], release=config['release'], status=config['status'], language='zh-TW')
                if preview or gfx_preview or ui:
                    metadata.update(preview_only=True, preview_location=preview, graphics_preview=gfx_preview)
                    if ui:
                        metadata['ui_previews'] = result['ui_previews']
                    (out / 'PREVIEW-ONLY.txt').write_text(
                        'TEST ONLY: dialogue, graphics or UI displayed at a substitute call site.\n'
                        'This is not normal scene gameplay or a playable release.\n', encoding='ascii')
                if result.get('graphics'):
                    from sf3patch.graphics import read_resources
                    from sf3patch.scenario2_graphics import previews
                    gfx = graphics_config(config)
                    previews(out / 'graphics', read_resources(target, dict(gfx, resources=result['graphics']['resources'])), gfx)
                patch = bps.make(source, target, metadata)
                if bps.apply(source.read_bytes(), patch) != target.read_bytes():
                    raise ValueError('BPS roundtrip failed')
                (out / (prefix + '.bps')).write_bytes(patch)
                shutil.copyfile(audio, out / (prefix + '-Track2.bin'))
                if sha(out / (prefix + '-Track2.bin')) != config['source_audio_sha256']:
                    raise ValueError('Copied audio hash mismatch')
                (out / (prefix + '.cue')).write_text(
                    f'FILE "{prefix}-Track1.bin" BINARY\n  TRACK 01 MODE1/2352\n    INDEX 01 00:00:00\n'
                    f'FILE "{prefix}-Track2.bin" BINARY\n  TRACK 02 AUDIO\n    INDEX 00 00:00:00\n    INDEX 01 00:02:00\n', encoding='ascii')
                if sha(source) != config['source_sha256'] or sha(audio) != config['source_audio_sha256']:
                    raise ValueError('Original source changed during build')
                result.update(source_sha256=config['source_sha256'], target_sha256=sha(target),
                              patch_sha256=hashlib.sha256(patch).hexdigest(), audio_sha256=sha(audio),
                              bps_roundtrip=True, output=str(out), full_gameplay_verified=False)
                (out / 'verification.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        summary = {k: v for k, v in result.items() if k not in ('banks', 'graphics')}
        if result.get('graphics'):
            info = result['graphics']
            summary.update(graphics_resources=list(info['resources']),
                           graphics_preview=info['preview'],
                           graphics_changed_sectors=len(info['changed_sectors']) if 'changed_sectors' in info else None)
        print(json.dumps(summary, ensure_ascii=False))
        return 0
    except (ValueError, OSError, KeyError, IndexError, AssertionError) as error:
        print(f'Error: {error}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
