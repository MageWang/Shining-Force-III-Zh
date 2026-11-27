#!/usr/bin/env python3
"""Compile native Scenario 3 banks and optional private emulator test images."""
import argparse
import hashlib
import json
import shutil
import sys
from pathlib import Path

from sf3patch.disc import Disc
from sf3patch.project import ROOT, sha
from sf3patch.rendering import write_image
from sf3patch.scenario3 import compile_bank, load_glyphs, load_rules
from sf3patch.scenario3_graphics import prepare_graphics


def prepare(source, out, banks, stems, make_image=False, audio=None, report_only=False, graphics=False,
            page1_non_names=False, optimize=False, packed_font=False):
    config = json.loads((ROOT / 'data/scenario3.json').read_text(encoding='utf-8'))
    if sha(source) != config['source_sha256']:
        raise ValueError('Unsupported Scenario 3 source SHA-256')
    out = out.resolve()
    if not out.is_relative_to((ROOT / 'build').resolve()):
        raise ValueError('Prototype output must remain under ignored build/')
    known = {r['name']: r for r in config['banks']}
    if not banks or len(set(banks)) != len(banks) or set(banks) - known.keys():
        raise ValueError('Prototype banks must be unique Scenario 3 X5 files')
    if make_image and (report_only or audio is None):
        raise ValueError('Image requires --audio and cannot use --report-only')
    if make_image and sha(audio) != config['source_audio_sha256']:
        raise ValueError('Unexpected audio Track 2')
    out.mkdir(parents=True, exist_ok=False)
    glyphs = load_glyphs()
    disc = Disc(source)
    changes, results, failures = {}, [], []
    graphics_report = []
    engine_report = []
    try:
        files = {r['name']: r for r in disc.files}
        page0, sites = load_rules(disc, stems, page1_non_names)
        for name in banks:
            rec = files[name]
            original = disc.read(rec['lba'], rec['size'])
            if hashlib.sha256(original).hexdigest() != known[name]['sha256']:
                raise ValueError('Source bank hash mismatch')
            try:
                updated, mapping, result = compile_bank(name, original, page0, sites, glyphs,
                                                      page1_non_names, optimize, packed_font=packed_font)
                results.append(result)
                if not report_only:
                    changes[name] = updated
                    (out / 'banks').mkdir(exist_ok=True)
                    (out / 'banks' / name).write_bytes(updated)
                    (out / 'banks' / (name + '.glyph-map.json')).write_text(json.dumps(mapping, ensure_ascii=False, indent=2), encoding='utf-8')
            except (ValueError, AssertionError) as error:
                failures.append({'bank': name, 'reason': str(error)})
        if graphics:
            assets, graphics_report = prepare_graphics(disc, glyphs)
            if not report_only:
                changes.update(assets)
                (out / 'graphics').mkdir()
                for name, data in assets.items():
                    (out / 'graphics' / name).write_bytes(data)
        if packed_font:
            from sf3patch.scenario3_font import patch_engine
            entry = files['X003.BIN']
            original = disc.read(entry['lba'], entry['size'])
            engine = patch_engine(original)
            engine_report.append({'file': 'X003.BIN', 'source_sha256': hashlib.sha256(original).hexdigest(),
                                  'sha256': hashlib.sha256(engine).hexdigest(), 'bytes': len(engine),
                                  'instruction_patch_ranges': [{'offset': 0x21E0, 'size': 2},
                                                               {'offset': 0x21F0, 'size': 10}]})
            if not report_only:
                changes['X003.BIN'] = engine
                (out / 'engine').mkdir()
                (out / 'engine/X003.BIN').write_bytes(engine)
    finally:
        disc.fp.close()
    report = {'source_sha256': config['source_sha256'], 'translations': stems, 'banks': results,
              'build_options': {'graphics': graphics, 'page1_non_names': page1_non_names,
                                'optimize': optimize, 'packed_font': packed_font},
              'failures': failures, 'all_checks_passed': not failures, 'engine_modified': packed_font,
              'end_or_graphics_modified': bool(graphics_report), 'end_modified': False,
              'graphics': graphics_report, 'engine': engine_report, 'save_files_modified': False,
              'runtime_verified': False, 'image_created': False, 'release_created': False}
    if make_image and not failures:
        prefix = 'SF3-Scenario3-ZH-Prototype'
        image = out / (prefix + '-Track1.bin')
        write_image(source, image, changes)
        shutil.copyfile(audio, out / (prefix + '-Track2.bin'))
        (out / (prefix + '.cue')).write_text(
            f'FILE "{prefix}-Track1.bin" BINARY\n  TRACK 01 MODE1/2352\n    INDEX 01 00:00:00\n'
            f'FILE "{prefix}-Track2.bin" BINARY\n  TRACK 02 AUDIO\n    INDEX 00 00:00:00\n    INDEX 01 00:02:00\n', encoding='ascii')
        report.update(image_created=True, target_sha256=sha(image))
    if sha(source) != config['source_sha256']:
        raise ValueError('Source image changed')
    (out / 'prototype-report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--bank', action='append')
    parser.add_argument('--all-banks', action='store_true')
    parser.add_argument('--translation', action='append')
    parser.add_argument('--profile', choices=['integrated'], help='Use the reviewed current integration inputs')
    parser.add_argument('--image', action='store_true')
    parser.add_argument('--audio', type=Path)
    parser.add_argument('--report-only', action='store_true')
    parser.add_argument('--graphics', action='store_true', help='Include reviewed native S3 chapter/title captions')
    parser.add_argument('--page1-non-names', action='store_true', help='Allow explicit page-one sites except editable names')
    parser.add_argument('--optimize', action='store_true', help='Use lossless S3 glyph and context-tree sharing')
    parser.add_argument('--packed-font', action='store_true', help='Use lossless 18-byte glyphs with the S3 reader patch')
    args = parser.parse_args()
    try:
        if args.bank and args.all_banks:
            raise ValueError('Use --bank or --all-banks')
        config = json.loads((ROOT / 'data/scenario3.json').read_text(encoding='utf-8'))
        profile = None
        if args.profile:
            if args.translation:
                raise ValueError('Profile translations cannot be overridden')
            profile = json.loads((ROOT / 'data/scenario3-integration-profile.json').read_text(encoding='utf-8'))
            if profile['source_sha256'] != config['source_sha256']:
                raise ValueError('Integration profile source mismatch')
        banks = [r['name'] for r in config['banks']] if args.all_banks else args.bank or (profile['banks'] if profile else ['X5DREAM.BIN'])
        report = prepare(args.source, args.out, banks, profile['translations'] if profile else args.translation or ['ui'],
                         args.image, args.audio, args.report_only,
                         profile['graphics'] if profile else args.graphics,
                         profile['page1_non_names'] if profile else args.page1_non_names,
                         profile['optimize'] if profile else args.optimize,
                         profile.get('packed_font', False) if profile else args.packed_font)
        print(json.dumps({k: report[k] for k in ('all_checks_passed', 'failures', 'image_created', 'release_created')}
                         | {'banks': len(report['banks']), 'output': str(args.out)}, ensure_ascii=False))
        return 0 if report['all_checks_passed'] else 1
    except (ValueError, OSError, KeyError, IndexError, AssertionError) as error:
        print(f'Error: {error}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
