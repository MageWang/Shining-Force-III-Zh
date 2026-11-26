"""Compile native SPR text from bundled BDF glyphs, preserving held assets."""
import hashlib
import struct

from .graphics import validate_profile

ALLOWED_FILES = {'STTL1.SPR', 'LOGO.SPR'}


def word_colour(red, green, blue):
    return 0x8000 | ((red * 31 // 255) | ((green * 31 // 255) << 5) | ((blue * 31 // 255) << 10))


def text_mask(text, glyphs, scale):
    if not text or scale not in (1, 2):
        raise ValueError('Text and a supported integer scale are required')
    points = set()
    cursor = 0
    for char in text:
        if char not in glyphs:
            raise ValueError(f'Missing glyph: {char}')
        advance, rows = glyphs[char]
        for y, bits in enumerate(rows):
            for x in range(advance):
                if bits & (1 << (15 - x)):
                    for dy in range(scale):
                        for dx in range(scale):
                            points.add((cursor + x * scale + dx, y * scale + dy))
        cursor += advance * scale
    return cursor, points


def draw_text(data, width, height, text, glyphs, scale, top, colour):
    advance, mask = text_mask(text, glyphs, scale)
    left = (width - advance) // 2
    pixels = {(left + x, top + y) for x, y in mask}
    if not pixels or any(x < 1 or x >= width - 1 or y < 1 or y >= height - 1 for x, y in pixels):
        raise ValueError('Text or its outline would be clipped')
    outline = {(x + dx, y + dy) for x, y in pixels
               for dx in (-1, 0, 1) for dy in (-1, 0, 1)} - pixels
    for points, value in ((outline, 0x8000), (pixels, colour)):
        for x, y in points:
            struct.pack_into('>H', data, (y * width + x) * 2, value)


def chapter_banner(blank, region, glyphs):
    width, height = region['width'], region['height']
    if len(blank) != width * height * 2:
        raise ValueError('Blank banner dimensions do not match the chapter')
    lines = region.get('render_lines_zh', [region['title_zh']])
    if ''.join(lines) != region['title_zh'] or len(lines) not in (1, 2):
        raise ValueError('Chapter lines must preserve the full reviewed title')
    output = bytearray(blank)
    heading_top = 8 if len(lines) == 1 else 4
    body_top = 49 if len(lines) == 1 else 35
    draw_text(output, width, height, region['heading_zh'], glyphs, 2, heading_top, word_colour(255, 255, 232))
    for i, line in enumerate(lines):
        draw_text(output, width, height, line, glyphs, 2, body_top + i * 28, word_colour(255, 244, 192))
    return bytes(output)


def caption_panel(width, height, text, scale, glyphs):
    output = bytearray(struct.pack('>H', word_colour(20, 18, 28)) * (width * height))
    border = word_colour(172, 140, 82)
    for y in range(height):
        for x in range(width):
            if x in (0, width - 1) or y in (0, height - 1):
                struct.pack_into('>H', output, (y * width + x) * 2, border)
    draw_text(output, width, height, text, glyphs, scale, (height - 12 * scale) // 2,
              word_colour(255, 244, 192))
    return output


def chapter_panels(original, region, glyphs, panels):
    """Replace only verified caption rectangles, retaining original banner art."""
    width, height = region['width'], region['height']
    if len(original) != width * height * 2:
        raise ValueError('Chapter source dimensions do not match')
    if set(panels) != {'heading_zh', 'title_zh'}:
        raise ValueError('Chapter caption fields must be complete')
    output = bytearray(original)
    for field, rectangle in panels.items():
        x, y, w, h = (rectangle[k] for k in ('x', 'y', 'width', 'height'))
        if x < 0 or y < 0 or x + w > width or y + h > height:
            raise ValueError('Chapter caption rectangle outside banner')
        panel = caption_panel(w, h, region[field], rectangle['scale'], glyphs)
        for row in range(h):
            at = ((y + row) * width + x) * 2
            output[at:at + w * 2] = panel[row * w * 2:(row + 1) * w * 2]
    return bytes(output)


def validate_changes(originals, changes, profiles, policy):
    allowed = set(policy['allowed_graphics_files']) & ALLOWED_FILES
    if set(changes) - allowed or set(changes) & set(policy['held_graphics_files']):
        raise ValueError('Attempt to modify an unapproved or held asset')
    for name, updated in changes.items():
        original = originals[name]
        if len(updated) != len(original):
            raise ValueError(f'{name}: byte size changed')
        for start, end in policy['protected_ranges'].get(name, []):
            if original[start:end] != updated[start:end]:
                raise ValueError(f'{name}: protected End or blank-banner range changed')
        if name == 'STTL1.SPR':
            editable = [(r['offset'], r['offset'] + r['width'] * r['height'] * 2)
                        for r in profiles[name]['regions'] if r['id'].startswith('chapter-')]
            for offset, (a, b) in enumerate(zip(original, updated)):
                if a != b and not any(start <= offset < end for start, end in editable):
                    raise ValueError('STTL1: changed bytes outside chapter banners')
                if a != b and profiles[name].get('chapter_caption_panels'):
                    region = next(r for r in profiles[name]['regions']
                                  if r['offset'] <= offset < r['offset'] + r['width'] * r['height'] * 2)
                    pixel = (offset - region['offset']) // 2
                    x, y = pixel % region['width'], pixel // region['width']
                    if not any(r['x'] <= x < r['x'] + r['width'] and r['y'] <= y < r['y'] + r['height']
                               for r in profiles[name]['chapter_caption_panels'].values()):
                        raise ValueError('STTL1: changed pixels outside approved caption rectangles')
        else:
            width = profiles[name]['regions'][0]['width']
            rectangles = policy['logo_edit_rectangles']
            for offset in range(0, len(original), 2):
                if original[offset:offset + 2] == updated[offset:offset + 2]:
                    continue
                x, y = (offset // 2) % width, (offset // 2) // width
                if not any(r['x'] <= x < r['x'] + r['width'] and r['y'] <= y < r['y'] + r['height']
                           for r in rectangles):
                    raise ValueError('LOGO: changed pixels outside approved caption rectangles')


def compile_assets(originals, profiles, policy, glyphs):
    changes = {}
    for name in ALLOWED_FILES:
        profile = profiles[name]
        validate_profile(profile)
        original = originals[name]
        if len(original) != profile['bytes'] or hashlib.sha256(original).hexdigest() != profile['sha256']:
            raise ValueError(f'{name}: source asset hash/size mismatch')
        output = bytearray(original)
        if name == 'STTL1.SPR':
            panels = profile.get('chapter_caption_panels')
            if not panels:
                blank = next(r for r in profile['regions'] if r['id'] == 'blank-banner')
                blank_data = original[blank['offset']:blank['offset'] + blank['width'] * blank['height'] * 2]
            for region in profile['regions']:
                if region['id'].startswith('chapter-'):
                    if panels:
                        start = region['offset']
                        source = original[start:start + region['width'] * region['height'] * 2]
                        result = chapter_panels(source, region, glyphs, panels)
                    else:
                        result = chapter_banner(blank_data, region, glyphs)
                    output[region['offset']:region['offset'] + len(result)] = result
        else:
            width = profile['regions'][0]['width']
            for rectangle in policy['logo_edit_rectangles']:
                x, y, w, h = (rectangle[k] for k in ('x', 'y', 'width', 'height'))
                if x < 0 or y < 0 or x + w > width or y + h > profile['regions'][0]['height']:
                    raise ValueError('Caption rectangle outside title image')
                panel = caption_panel(w, h, rectangle['text_zh'], rectangle['scale'], glyphs)
                for row in range(h):
                    at = ((y + row) * width + x) * 2
                    output[at:at + w * 2] = panel[row * w * 2:(row + 1) * w * 2]
        changes[name] = bytes(output)
    validate_changes(originals, changes, profiles, policy)
    return changes
