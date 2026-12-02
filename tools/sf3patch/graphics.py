"""Lossless raw sprite I/O and deterministic BDF lettering; no game art embedded."""
import hashlib
import struct
import zlib

from .disc import Disc
from .rendering import bdf
from .sectors import rebuild_sector
from .lzss import compress, decompress


def unpack(data, width, height):
    if width <= 0 or height <= 0 or len(data) != width * height * 2:
        raise ValueError('Sprite dimensions do not match byte length')
    return [v[0] for v in struct.iter_unpack('>H', data)]


def pack(pixels, width, height):
    if width <= 0 or height <= 0 or len(pixels) != width * height:
        raise ValueError('Sprite dimensions do not match pixel count')
    if any(not isinstance(v, int) or not 0 <= v <= 65535 for v in pixels):
        raise ValueError('Pixel outside unsigned 16-bit range')
    return struct.pack(f'>{len(pixels)}H', *pixels)


def png(data, width, height):
    """RGB preview only. Bit 15 is kept in raw resources, not inferred as alpha."""
    pixels = unpack(data, width, height)
    rows = bytearray()
    for y in range(height):
        rows.append(0)
        for v in pixels[y * width:(y + 1) * width]:
            rows.extend(((v & 31) * 255 // 31, ((v >> 5) & 31) * 255 // 31,
                         ((v >> 10) & 31) * 255 // 31))

    def chunk(kind, payload):
        return (struct.pack('>I', len(payload)) + kind + payload
                + struct.pack('>I', zlib.crc32(kind + payload)))
    return (b'\x89PNG\r\n\x1a\n'
            + chunk(b'IHDR', struct.pack('>2I5B', width, height, 8, 2, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(rows)) + chunk(b'IEND', b''))


def load_glyphs(root, release):
    glyphs = {}
    for path in reversed(list(release['fonts'])):
        glyphs.update(bdf(root / path))
    return glyphs


def lettering(pixels, width, height, text, glyphs, y, scale=1,
              color=0xffff, outline=0x8000):
    if not text or scale not in (1, 2):
        raise ValueError('Expected nonempty text and integer scale 1 or 2')
    missing = set(text) - glyphs.keys()
    if missing:
        raise ValueError(f'Missing glyphs: {sorted(missing)}')
    advances = [glyphs[c][0] * scale for c in text]
    total = sum(advances)
    x = (width - total) // 2
    if x < 2 or y < 2 or y + 12 * scale + 2 > height:
        raise ValueError('Lettering does not fit inside sprite')
    mask = set()
    for char, advance in zip(text, advances):
        for row, bits in enumerate(glyphs[char][1]):
            for col in range(16):
                if bits & (1 << (15 - col)):
                    for dy in range(scale):
                        for dx in range(scale):
                            px, py = x + col * scale + dx, y + row * scale + dy
                            if not 0 <= px < width or not 0 <= py < height:
                                raise ValueError('Glyph escapes sprite')
                            mask.add((px, py))
        x += advance
    for x, y in mask:
        for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1), (1, 1)):
            if 0 <= x + dx < width and 0 <= y + dy < height:
                pixels[(y + dy) * width + x + dx] = outline
    for x, y in mask:
        pixels[y * width + x] = color


def chapter_parts(data, config):
    layout = config['chapter_layout']
    count, width, height = (layout['end_count'], layout['end_width'], layout['end_height'])
    end_bytes = width * height * 2
    offset = layout['cards_offset']
    if offset != count * end_bytes:
        raise ValueError('Invalid chapter prefix layout')
    card_bytes = layout['card_width'] * layout['card_height'] * 2
    if len(data) != offset + (layout['blank_card_index'] + 1) * card_bytes:
        raise ValueError('Invalid chapter resource length')
    return ([data[i * end_bytes:(i + 1) * end_bytes] for i in range(count)],
            [data[i:i + card_bytes] for i in range(offset, len(data), card_bytes)])


def tile_sheet(tiles, width, height, columns, rows):
    """Arrange raw sprites without changing any pixel or its color flag."""
    if min(width, height, columns, rows) <= 0 or len(tiles) != columns * rows:
        raise ValueError('Tile count does not match sheet dimensions')
    if any(len(tile) != width * height * 2 for tile in tiles):
        raise ValueError('Tile dimensions do not match byte length')
    stride = width * 2
    return b''.join(tiles[row * columns + col][y * stride:(y + 1) * stride]
                    for row in range(rows) for y in range(height) for col in range(columns))


def render_chapters(data, config, glyphs, numbers, translate_end=False):
    numbers = list(numbers)
    ends, cards = chapter_parts(data, config)
    layout = config['chapter_layout']
    width, height = layout['card_width'], layout['card_height']
    if not numbers or not set(numbers) <= set(range(1, layout['chapter_count'] + 1)):
        raise ValueError('Invalid chapter selection')
    if translate_end:
        end = [0x8000] * (layout['end_width'] * layout['end_height'])
        lettering(end, layout['end_width'], layout['end_height'], config['end_label'],
                  glyphs, 12, scale=2)
        ends = [pack(end, layout['end_width'], layout['end_height'])] * len(ends)
    blank = cards[layout['blank_card_index']]
    for number in numbers:
        row = config['chapters'][number - 1]
        if row['number'] != number or len(row['lines']) not in (1, 2):
            raise ValueError('Invalid chapter lettering specification')
        pixels = unpack(blank, width, height)
        lettering(pixels, width, height, row['heading'], glyphs, 12, color=0xafff)
        ys = (42,) if len(row['lines']) == 1 else (32, 60)
        for line, y in zip(row['lines'], ys):
            lettering(pixels, width, height, line, glyphs, y, scale=2)
        cards[number - 1] = pack(pixels, width, height)
    return b''.join(ends + cards)


def render_loading(data, config, glyphs):
    width, height = 192, 32
    pixels = unpack(data, width, height)
    pixels[:width * 16] = [0x8000] * (width * 16)
    lettering(pixels, width, height, config['loading_label'], glyphs, 2, color=0xff80)
    return pack(pixels, width, height)


def render_title(data, config, glyphs):
    """Prototype subtitle panels; keep the original masthead and copyright."""
    width, height = 320, 224
    pixels = unpack(data, width, height)
    panels = config.get('title_panels', ((91, 110, 106, 214), (112, 155, 33, 287)))
    for top, bottom, left, right in panels:
        if not (0 <= top < bottom <= height and 0 <= left < right <= width):
            raise ValueError('Title panel escapes original image')
        for y in range(top, bottom):
            for x in range(left, right):
                edge = y in (top, bottom - 1)
                pixels[y * width + x] = 0x9675 if edge else 0x8842
    lettering(pixels, width, height, config['title_heading'], glyphs,
              config.get('title_heading_y', 94), color=0xafff)
    lettering(pixels, width, height, config['title_subtitle'], glyphs,
              config.get('title_subtitle_y', 122), scale=2, color=0xafff)
    original = unpack(data, width, height)
    if any(a != b and not any(top <= y < bottom and left <= x < right
                             for top, bottom, left, right in panels)
           for y in range(height) for x in range(width)
           for a, b in [(original[y * width + x], pixels[y * width + x])]):
        raise ValueError('Title lettering escapes approved panels')
    return pack(pixels, width, height)


def render_ending(data, config, glyphs):
    """A Chinese closing label on a bounded dark panel; keep the original mark."""
    size = config.get('resources', {}).get('ENDLOGO.SPR', {})
    width, height = size.get('width', 320), size.get('height', 224)
    pixels = unpack(data, width, height)
    panels = list(config.get('ending_extra_panels', []))
    panels.append(dict(config['ending_label_panel'], text=config['ending_label']))
    for panel in panels:
        ending_panel(pixels, width, height, panel, panel['text'], glyphs)
    return pack(pixels, width, height)


def ending_panel(pixels, image_width, image_height, panel, text, glyphs):
    left, top, width, height, radius = (panel[k] for k in ('left', 'top', 'width', 'height', 'radius'))
    if min(left, top) < 0 or left + width > image_width or top + height > image_height or not 0 < radius <= min(width, height) // 2:
        raise ValueError('Ending label panel escapes the original image')
    canvas = [pixels[(top + y) * image_width + left + x] for y in range(height) for x in range(width)]
    for y in range(height):
        for x in range(width):
            dx = max(radius - x, 0, x - (width - radius - 1))
            dy = max(radius - y, 0, y - (height - radius - 1))
            if dx * dx + dy * dy <= radius * radius:
                canvas[y * width + x] = 0x8421
    lettering(canvas, width, height, text, glyphs, panel['text_y'], scale=panel.get('scale', 2))
    for y in range(height):
        pixels[(top + y) * image_width + left:(top + y) * image_width + left + width] = canvas[y * width:(y + 1) * width]


def prompt_data(data, spec, layout):
    start, capacity = spec['offset'], spec['compressed_bytes']
    if start < 0 or start % 2 or capacity < 4 or capacity % 2 or start + capacity > len(data):
        raise ValueError('Invalid compressed prompt bounds')
    raw, consumed = decompress(data[:start + capacity], start, layout['decoded_bytes'])
    if len(raw) != layout['decoded_bytes'] or consumed > spec['compressed_bytes']:
        raise ValueError('Invalid compressed prompt extent')
    return raw


def render_prompt(data, spec, config, glyphs):
    layout = config['prompt_layout']
    raw = prompt_data(data, spec, layout)
    if hashlib.sha256(raw).hexdigest() != layout['decoded_sha256']:
        raise ValueError('Unexpected original prompt bitmap')
    width, height = layout['width'], layout['height']
    pixels = unpack(raw, width, height)
    top, bottom = layout['editable_top'], layout['editable_bottom']
    pixels[top * width:bottom * width] = [0] * ((bottom - top) * width)
    lettering(pixels, width, height, config['start_label'], glyphs, 10, outline=0x8808)
    translated = pack(pixels, width, height)
    if translated[:top * width * 2] != raw[:top * width * 2] or translated[bottom * width * 2:] != raw[bottom * width * 2:]:
        raise ValueError('Prompt lettering escapes editable rows')
    encoded = compress(translated)
    if len(encoded) > spec['compressed_bytes']:
        raise ValueError('Translated prompt exceeds original reserved space')
    if decompress(encoded, max_output=layout['decoded_bytes'])[0] != translated:
        raise ValueError('Prompt compression roundtrip failed')
    start, capacity = spec['offset'], spec['compressed_bytes']
    return data[:start] + encoded.ljust(capacity, b'\0') + data[start + capacity:]


def read_resources(source, config):
    disc = Disc(source)
    try:
        resources = {}
        for name, spec in config['resources'].items():
            rec = next(r for r in disc.files if r['name'] == name)
            data = disc.read(rec['lba'], rec['size'])
            if len(data) != spec['bytes'] or hashlib.sha256(data).hexdigest() != spec['sha256']:
                raise ValueError(f'Unexpected graphics source: {name}')
            resources[name] = data
        return resources
    finally:
        disc.fp.close()


def patch_resources(target, changes):
    """Same-size edits keep extents and directory records in their original place."""
    disc = Disc(target)
    try:
        records = {r['name']: r for r in disc.files}
    finally:
        disc.fp.close()
    edits = []
    # Validate every change before touching the image.
    for name, data in changes.items():
        if name not in records or len(data) != records[name]['size']:
            raise ValueError(f'Resource must retain its original length: {name}')
    with target.open('r+b') as stream:
        for name, data in changes.items():
            rec = records[name]
            for offset in range(0, len(data), 2048):
                lba = rec['lba'] + offset // 2048
                stream.seek(lba * 2352)
                original = stream.read(2352)
                if len(original) != 2352 or original[15] != 1:
                    raise ValueError('Expected complete MODE1 sectors')
                part = data[offset:offset + 2048]
                if original[16:16 + len(part)] == part:
                    continue
                sector = bytearray(original)
                sector[16:16 + len(part)] = part
                stream.seek(lba * 2352)
                stream.write(rebuild_sector(sector))
                edits.append(lba)
    check = Disc(target)
    try:
        for name, data in changes.items():
            rec = next(r for r in check.files if r['name'] == name)
            if rec != records[name] or check.read(rec['lba'], rec['size']) != data:
                raise ValueError(f'Written resource mismatch: {name}')
    finally:
        check.fp.close()
    return sorted(set(edits))


# Region profiles used by released graphics and Scenario 3 previews.
def validate_profile(profile):
    """Require non-overlapping regions, with only an explicitly unresolved prefix."""
    size = profile['bytes']
    position = profile.get('unresolved_prefix_bytes', 0)
    if not isinstance(size, int) or not 0 <= position <= size:
        raise ValueError('Invalid sprite size or unresolved prefix')
    seen = set()
    for region in sorted(profile['regions'], key=lambda r: r['offset']):
        if region['id'] in seen or region['offset'] != position:
            raise ValueError('Sprite regions have duplicate IDs, gaps or overlaps')
        seen.add(region['id'])
        if region['width'] <= 0 or region['height'] <= 0:
            raise ValueError('Sprite dimensions must be positive')
        position += region['width'] * region['height'] * 2
    if position != size:
        raise ValueError('Sprite regions do not cover the declared file size')


def rgb555(data, width, height):
    """Decode big-endian words: low five bits red, then green, then blue.

    The high control bit is not a colour channel. Previews use an opaque black
    background and do not claim to reproduce the game's compositing.
    """
    if width <= 0 or height <= 0 or len(data) != width * height * 2:
        raise ValueError('Sprite region must exactly match its declared dimensions')
    rgb = bytearray()
    for (pixel,) in struct.iter_unpack('>H', data):
        rgb.extend(((pixel & 31) * 255 // 31,
                    ((pixel >> 5) & 31) * 255 // 31,
                    ((pixel >> 10) & 31) * 255 // 31))
    return bytes(rgb)


def png_bytes(width, height, rgb):
    if width <= 0 or height <= 0 or len(rgb) != width * height * 3:
        raise ValueError('RGB buffer must exactly match its declared dimensions')

    def chunk(kind, payload):
        return struct.pack('>I', len(payload)) + kind + payload + struct.pack('>I', zlib.crc32(kind + payload))

    scanlines = b''.join(b'\0' + rgb[y * width * 3:(y + 1) * width * 3] for y in range(height))
    return (b'\x89PNG\r\n\x1a\n'
            + chunk(b'IHDR', struct.pack('>IIBBBBB', width, height, 8, 2, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(scanlines)) + chunk(b'IEND', b''))


def region_png(data, region):
    start = region['offset']
    width, height = region['width'], region['height']
    end = start + width * height * 2
    if start < 0 or end > len(data):
        raise ValueError('Sprite region is outside the file')
    return png_bytes(width, height, rgb555(data[start:end], width, height))
