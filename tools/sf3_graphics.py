#!/usr/bin/env python3
"""Extract or build experimental Scenario 1 graphics, using local game input only."""
import argparse
import hashlib
import json
import shutil
import sys
from pathlib import Path

from sf3patch import bps
from sf3patch.graphics import (chapter_parts, load_glyphs, pack, patch_resources, png,
                              prompt_data, read_resources, render_chapters, render_ending, render_loading,
                              render_prompt, render_title, tile_sheet, unpack)
from sf3patch.project import ROOT, manifest, require_source, sha, verify


def previews(out, resources, config):
    out.mkdir()
    ends, cards = chapter_parts(resources['STTL1.SPR'], config)
    layout = config['chapter_layout']
    for index, card in enumerate(cards):
        (out / f'chapter-{index + 1 if index < 6 else "blank"}.png').write_bytes(
            png(card, layout['card_width'], layout['card_height']))
    (out / 'end.png').write_bytes(png(ends[0], layout['end_width'], layout['end_height']))
    for name in ('NOWLOAD.SPR', 'LOGO.SPR', 'ENDLOGO.SPR'):
        spec = config['resources'][name]
        (out / (name + '.png')).write_bytes(png(resources[name], spec['width'], spec['height']))
    for name, spec in config['compressed_prompts'].items():
        layout = config['prompt_layout']
        (out / (name + '-prompt.png')).write_bytes(png(prompt_data(resources[name], spec, layout),
                                                      layout['width'], layout['height']))


def run(args):
    checked = verify("B30-R2")
    release = manifest("B30-R2")
    config = json.loads((ROOT / 'data/scenario1-graphics-experimental.json').read_text(encoding='utf-8'))
    source, out = args.source.resolve(), args.out.resolve()
    if not out.is_relative_to(ROOT / 'build'):
        raise ValueError('Graphics research outputs must be inside ignored build/')
    screens = args.screens.split(',')
    if not set(screens) <= {'chapter1', 'chapters', 'loading', 'title', 'ending'}:
        raise ValueError('Unknown screen selection')
    if 'chapter1' in screens and 'chapters' in screens:
        raise ValueError('Choose chapter1 or chapters, not both')
    if args.chapter_preview and 'chapters' not in screens:
        raise ValueError('--chapter-preview requires --screens chapters')
    if args.end_preview and ('chapters' not in screens or args.chapter_preview):
        raise ValueError('--end-preview requires chapters and cannot combine with --chapter-preview')
    if args.ending_preview and ('ending' not in screens or args.end_preview or args.chapter_preview):
        raise ValueError('--ending-preview requires ending and cannot combine with chapter previews')
    if args.audio and sha(args.audio.resolve()) != release['source_audio_sha256']:
        raise ValueError('Wrong audio Track 2')
    require_source(source, release)
    resources = read_resources(source, config)
    # Roundtrip every bit, including bit 15. Chapter prefix and blank are covered.
    for name, data in resources.items():
        if pack(unpack(data, len(data) // 2, 1), len(data) // 2, 1) != data:
            raise ValueError(f'Raw sprite roundtrip failed: {name}')
    out.mkdir(parents=True, exist_ok=False)
    previews(out / 'original', resources, config)
    report = dict(base_release=release['release'], source_sha256=release['source_sha256'],
                  status='experimental-unverified-in-game', raw_roundtrip='OK',
                  repository_verification=checked)
    if args.command == 'extract':
        for name, data in resources.items():
            (out / name).write_bytes(data)
    else:
        glyphs = load_glyphs(ROOT, release)
        changes = {}
        if 'chapter1' in screens or 'chapters' in screens:
            all_chapters = 'chapters' in screens
            changes['STTL1.SPR'] = render_chapters(resources['STTL1.SPR'], config, glyphs,
                                                  range(1, 7) if all_chapters else [1], all_chapters)
        if args.chapter_preview:
            ends, cards = chapter_parts(changes['STTL1.SPR'], config)
            cards[0] = cards[args.chapter_preview - 1]
            changes['STTL1.SPR'] = b''.join(ends + cards)
            report['chapter_preview_in_first_slot'] = args.chapter_preview
        if args.end_preview:
            ends, cards = chapter_parts(changes['STTL1.SPR'], config)
            layout = config['chapter_layout']
            sheet = tile_sheet(ends, layout['end_width'], layout['end_height'], 6, 2)
            if len(sheet) != len(cards[0]):
                raise ValueError('End label sheet does not fit the preview card')
            cards[0] = sheet
            changes['STTL1.SPR'] = b''.join(ends + cards)
            report['end_labels_preview_in_first_slot'] = True
        if 'loading' in screens:
            changes['NOWLOAD.SPR'] = render_loading(resources['NOWLOAD.SPR'], config, glyphs)
        if 'title' in screens:
            changes['LOGO.SPR'] = render_title(resources['LOGO.SPR'], config, glyphs)
            for name, spec in config['compressed_prompts'].items():
                changes[name] = render_prompt(resources[name], spec, config, glyphs)
        if 'ending' in screens:
            changes['ENDLOGO.SPR'] = render_ending(resources['ENDLOGO.SPR'], config, glyphs)
        if args.ending_preview:
            changes['LOGO.SPR'] = changes['ENDLOGO.SPR']
            report['ending_preview_in_title_slot'] = True
        previews(out / 'translated', {**resources, **changes}, config)
        target = out / 'SF3-Scenario1-ZH-Graphics-Test-Track1.bin'
        baseline = bps.apply(source.read_bytes(), (ROOT / release['patch']).read_bytes())
        if hashlib.sha256(baseline).hexdigest() != release['target_sha256']:
            raise ValueError('Base R2 hash mismatch')
        target.write_bytes(baseline)
        edits = patch_resources(target, changes)
        # Prove no additional sectors changed relative to R2, including padding.
        edited_set = set(edits)
        with target.open('rb') as stream:
            for lba, offset in enumerate(range(0, len(baseline), 2352)):
                actual = stream.read(2352)
                if lba not in edited_set and actual != baseline[offset:offset + 2352]:
                    raise ValueError(f'Unexpected change outside graphics: LBA {lba}')
            if stream.read(1):
                raise ValueError('Unexpected target growth')
        del baseline
        patch = bps.make(source, target, dict(game=release['game'], base=release['base'],
                         language='zh-TW', milestone='B30-R2 graphics experiment', screens=screens,
                         chapter_preview_in_first_slot=args.chapter_preview,
                         end_labels_preview_in_first_slot=args.end_preview,
                         ending_preview_in_title_slot=args.ending_preview))
        patch_path = out / 'SF3-Scenario1-ZH-Graphics-Test.bps'
        patch_path.write_bytes(patch)
        if hashlib.sha256(bps.apply(source.read_bytes(), patch)).hexdigest() != sha(target):
            raise ValueError('Experimental BPS roundtrip mismatch')
        if args.audio:
            audio = args.audio.resolve()
            if audio == source or sha(audio) != release['source_audio_sha256']:
                raise ValueError('Wrong audio Track 2')
            audio_name = 'SF3-Scenario1-ZH-Graphics-Test-Track2.bin'
            shutil.copyfile(audio, out / audio_name)
            if sha(out / audio_name) != release['source_audio_sha256']:
                raise ValueError('Copied audio mismatch')
            (out / 'SF3-Scenario1-ZH-Graphics-Test.cue').write_text(
                f'FILE "{target.name}" BINARY\n  TRACK 01 MODE1/2352\n    INDEX 01 00:00:00\n'
                f'FILE "{audio_name}" BINARY\n  TRACK 02 AUDIO\n    INDEX 00 00:00:00\n'
                '    INDEX 01 00:02:00\n', encoding='ascii')
        report.update(screens=screens, target_sha256=sha(target), patch_sha256=sha(patch_path),
                      resources={n: {'bytes': len(d), 'sha256': hashlib.sha256(d).hexdigest()}
                                 for n, d in changes.items()},
                      changed_sectors_from_r2=edits, unchanged_outside_graphics=True,
                      bps_roundtrip='OK', audio_included=bool(args.audio))
    require_source(source, release)
    report['source_unchanged'] = True
    (out / 'verification.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return {'output': str(out), 'raw_roundtrip': 'OK', 'status': report['status']}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('extract', 'build'))
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--audio', type=Path)
    parser.add_argument('--screens', default='chapter1', help='Comma-separated: chapter1 or chapters, loading, title, ending')
    parser.add_argument('--chapter-preview', type=int, choices=range(2, 7),
                        help='Test only: show another chapter artwork through the chapter 1 slot')
    parser.add_argument('--end-preview', action='store_true',
                        help='Test only: show all twelve end labels at native size in the chapter 1 slot')
    parser.add_argument('--ending-preview', action='store_true',
                        help='Test only: show the full ending image through the title-screen resource')
    args = parser.parse_args()
    try:
        print(json.dumps(run(args), ensure_ascii=False))
        return 0
    except (ValueError, OSError, KeyError, IndexError, StopIteration) as error:
        print(f'Error: {error}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
