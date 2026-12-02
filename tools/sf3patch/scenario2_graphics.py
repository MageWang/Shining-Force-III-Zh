"""Scenario 2 sprite lettering and explicit title-slot previews."""
import hashlib
from .graphics import (chapter_parts, load_glyphs, pack, png, prompt_data, read_resources,
                       render_chapters, render_ending, render_loading, render_prompt,
                       render_title, tile_sheet, unpack)


PREVIEWS = tuple(f'chapter{i}' for i in range(1, 7)) + ('ends', 'ending')


def prepare(source, config, release, root, preview=None):
    if preview is not None and preview not in PREVIEWS:
        raise ValueError('Unknown graphics preview')
    original = read_resources(source, config)
    glyphs = load_glyphs(root, release)
    changed = {
        'STTL1.SPR': render_chapters(original['STTL1.SPR'], config, glyphs, range(1, 7), True),
        'NOWLOAD.SPR': render_loading(original['NOWLOAD.SPR'], config, glyphs),
        'LOGO.SPR': render_title(original['LOGO.SPR'], config, glyphs),
        'ENDLOGO.SPR': render_ending(original['ENDLOGO.SPR'], config, glyphs),
    }
    for name, spec in config['compressed_prompts'].items():
        changed[name] = render_prompt(original[name], spec, config, glyphs)
    crop = None
    if preview:
        ends, cards = chapter_parts(changed['STTL1.SPR'], config)
        if preview == 'ending':
            width = config['resources']['ENDLOGO.SPR']['width']
            height = config['resources']['ENDLOGO.SPR']['height']
            if width != 320 or height < 224:
                raise ValueError('Ending preview requires a 320-pixel image at least 224 rows high')
            changed['LOGO.SPR'] = changed['ENDLOGO.SPR'][:320 * 224 * 2]
            crop = dict(left=0, top=0, width=320, height=224, original_height=height)
        else:
            tile = (tile_sheet(ends, 48, 48, 6, 2) if preview == 'ends'
                    else cards[int(preview[-1]) - 1])
            canvas = [0x8000] * (320 * 224)
            pixels = unpack(tile, 288, 96)
            for y in range(96):
                canvas[(64 + y) * 320 + 16:(64 + y) * 320 + 304] = pixels[y * 288:(y + 1) * 288]
            changed['LOGO.SPR'] = pack(canvas, 320, 224)
    if any(len(data) != len(original[name]) for name, data in changed.items()):
        raise ValueError('Graphics resource length changed')
    # Embedded prompt edits must not touch instruction/pointer bytes around it.
    for name, spec in config['compressed_prompts'].items():
        start, end = spec['offset'], spec['offset'] + spec['compressed_bytes']
        if changed[name][:start] != original[name][:start] or changed[name][end:] != original[name][end:]:
            raise ValueError('Embedded prompt edit escapes its reserved extent')
    return changed, dict(resources={n: dict(bytes=len(d), sha256=hashlib.sha256(d).hexdigest())
                                    for n, d in changed.items()},
                         same_lengths=True, embedded_prompt_code_preserved=True,
                         preview=preview, preview_in_title_slot=bool(preview), ending_preview_crop=crop,
                         normal_chapter_transitions_verified=False, normal_ending_verified=False)


def previews(out, resources, config):
    """All images are local artifacts; no original artwork is embedded in this tool."""
    out.mkdir(parents=True, exist_ok=False)
    ends, cards = chapter_parts(resources['STTL1.SPR'], config)
    for i, card in enumerate(cards):
        (out / f'chapter-{i + 1 if i < 6 else "blank"}.png').write_bytes(png(card, 288, 96))
    (out / 'end-labels.png').write_bytes(png(tile_sheet(ends, 48, 48, 6, 2), 288, 96))
    for name in ['NOWLOAD.SPR', 'LOGO.SPR', 'ENDLOGO.SPR']:
        spec = config['resources'][name]
        (out / (name + '.png')).write_bytes(png(resources[name], spec['width'], spec['height']))
    for name, spec in config['compressed_prompts'].items():
        raw = prompt_data(resources[name], spec, config['prompt_layout'])
        (out / (name + '-prompt.png')).write_bytes(png(raw, 192, 32))
