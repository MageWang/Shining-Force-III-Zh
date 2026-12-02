"""Optional Scenario 3 native chapter/title captions with explicit edit bounds."""
import hashlib
import json

from .graphics_build import compile_assets
from .project import ROOT


def prepare_graphics(disc, glyphs):
    config = json.loads((ROOT / 'data/scenario3-graphics.json').read_text(encoding='utf-8'))
    policy = json.loads((ROOT / 'data/scenario3-graphics-policy.json').read_text(encoding='utf-8'))
    if config['source_sha256'] != policy['source_sha256']:
        raise ValueError('Scenario 3 graphics source profiles disagree')
    profiles = {r['file']: r for r in config['resources']}
    originals = {r['name']: disc.read(r['lba'], r['size']) for r in disc.files if r['name'] in profiles}
    if set(originals) != set(profiles):
        raise ValueError('Scenario 3 graphics resource missing')
    changes = compile_assets(originals, profiles, policy, glyphs)
    if set(policy['asset_order']) != set(changes) or len(policy['asset_order']) != len(changes):
        raise ValueError('Scenario 3 graphics order is incomplete or duplicated')
    ordered = {name: changes[name] for name in policy['asset_order']}
    report = [{'file': name, 'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}
              for name, data in ordered.items()]
    return ordered, report
