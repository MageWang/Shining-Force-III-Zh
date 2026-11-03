"""Read-only previews of verified, uncompressed 16-bit SPR regions."""
import struct
import zlib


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
