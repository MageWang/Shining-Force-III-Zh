#!/usr/bin/env python3
"""Compile local chapter/title assets; leave End, engine labels and R2 untouched."""
import argparse
import hashlib
import json
import sys
from pathlib import Path

from sf3patch.disc import Disc
from sf3patch.graphics import region_png
from sf3patch.graphics_build import compile_assets
from sf3patch.project import ROOT, manifest, sha
from sf3patch.rendering import bdf


def prepare(image, out):
    config = manifest('B30-R2')
    digest = sha(image)
    if digest not in (config['source_sha256'], config['target_sha256']):
        raise ValueError('Expected the supported English v24 or R2 Track 1 image')
    out = out.resolve()
    if not out.is_relative_to((ROOT / 'build').resolve()):
        raise ValueError('Native assets and previews must stay under ignored build/')
    profiles = {r['file']: r for r in json.loads((ROOT / 'data/scenario1-graphics.json').read_text(encoding='utf-8'))['resources']}
    policy = json.loads((ROOT / 'data/graphics-policy.json').read_text(encoding='utf-8'))
    originals = {}
    disc = Disc(image)
    try:
        for record in disc.files:
            if record['name'] in profiles:
                originals[record['name']] = disc.read(record['lba'], record['size'])
    finally:
        disc.fp.close()
    glyphs = {}
    for path in reversed(list(config['fonts'])):
        if sha(ROOT / path) != config['fonts'][path]:
            raise ValueError(f'Font hash mismatch: {path}')
        glyphs.update(bdf(ROOT / path))
    changes = compile_assets(originals, profiles, policy, glyphs)
    out.mkdir(parents=True, exist_ok=False)
    assets = []
    for name in sorted(changes):
        data = changes[name]
        (out / name).write_bytes(data)
        for region in profiles[name]['regions']:
            if name == 'LOGO.SPR' or region['id'].startswith('chapter-'):
                filename = Path(name).stem + '-' + region['id'] + '.png'
                (out / filename).write_bytes(region_png(data, region))
        assets.append({'file': name, 'bytes': len(data),
                       'source_sha256': hashlib.sha256(originals[name]).hexdigest(),
                       'target_sha256': hashlib.sha256(data).hexdigest(),
                       'changed_bytes': sum(a != b for a, b in zip(originals[name], data))})
    report = {'input_image_sha256': digest, 'assets': assets, 'output_stage': 'local_assets_preview',
              'end_unchanged': True, 'engine_labels_unchanged': True, 'source_disc_modified': False,
              'playable_image_created': False, 'runtime_verified': False}
    (out / 'graphics-build.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--image', required=True, type=Path)
    parser.add_argument('--out', required=True, type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps(prepare(args.image, args.out), ensure_ascii=False))
        return 0
    except (ValueError, OSError, KeyError) as error:
        print(f'Error: {error}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
