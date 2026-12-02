"""Scenario 3 prototype compilation preserving byte-backed editable names."""
import hashlib
import collections
import json
import re
import struct
from pathlib import Path

from .codec import BASE, build_bank, read_words, u32
from .controls import canonical
from .project import ROOT, manifest, sha
from .rendering import bdf, words_for

CONTROL = re.compile(r'<[0-9A-F]{2}>')


def editable_name_record(source):
    # Preserve the sentinel and all 60 original byte-backed editable names.
    return source['page'] == 1 and 0x39 <= source['line'] <= 0x75


def validate_text(raw, text):
    if not raw or raw[0] != 0 or raw[-1] != 0 or any(ord(c) < 32 for c in text):
        raise ValueError('Source boundaries or literal control characters are invalid')
    if not text.startswith('<00>') or not text.endswith('<00>'):
        raise ValueError('Missing text boundaries')
    if CONTROL.findall(canonical(raw)) != CONTROL.findall(text):
        raise ValueError('Source/translation control sequence mismatch')
    tokens = re.findall(r'<[0-9A-F]{2}>|.', text, re.S)
    index = 0
    while index < len(tokens):
        token = tokens[index]
        index += 1
        if token in ('<08>', '<09>', '<11>'):
            if index >= len(tokens) or CONTROL.fullmatch(tokens[index]) is None:
                raise ValueError('Separated control argument')
            index += 1


def load_rules(disc, stems, page1_non_names=False):
    files = {r['name']: r for r in disc.files}
    decoded = {}
    page0, sites, seen = {}, {}, set()
    selected = {}

    def source_at(location):
        match = re.fullmatch(r'(X5[A-Z0-9_]+\.BIN):([0-9A-F]{2}:[0-9A-F]{2})', location)
        if not match:
            raise ValueError('Invalid translation location')
        name, identity = match.groups()
        if name not in decoded:
            rec = files[name]
            decoded[name] = {r['id']: r for r in read_words(disc.read(rec['lba'], rec['size']))}
        source = decoded[name][identity]
        return name, identity, source, b'\0' + bytes(source['words'])

    for stem in stems:
        if re.fullmatch(r'[a-z0-9_]+', stem) is None:
            raise ValueError('Invalid translation stem')
        rows = json.loads((ROOT / 'translations/scenario3' / (stem + '.json')).read_text(encoding='utf-8'))
        for row in rows:
            if set(row) != {'key', 'location', 'zh'}:
                raise ValueError('Unexpected translation fields')
            if row['key'] in seen:
                raise ValueError('Duplicate translation key')
            name, identity, source, raw = source_at(row['location'])
            if hashlib.sha256(raw).hexdigest()[:16] != row['key']:
                raise ValueError('Translation location/key mismatch')
            validate_text(raw, row['zh'])
            if source['page'] == 1 and (not page1_non_names or editable_name_record(source)):
                raise ValueError('Name-page translation is outside this prototype')
            if stem == 'ui':
                if source['page'] != 0:
                    raise ValueError('Shared UI must be bound to page zero')
                page0[row['key']] = row['zh']
            else:
                sites[(name, identity)] = row['zh']
            seen.add(row['key'])
            selected[row['key']] = row['zh']
    # Additional uses of a key are explicit, and only active with their set.
    # Identical strings elsewhere on the disc are not translated implicitly.
    path = ROOT / 'data/scenario3-bindings.json'
    bindings = json.loads(path.read_text(encoding='utf-8')) if path.exists() else []
    for binding in bindings:
        if set(binding) != {'set', 'key', 'locations'}:
            raise ValueError('Unexpected binding fields')
        if binding['set'] not in stems:
            continue
        text = selected.get(binding['key'])
        if text is None:
            raise ValueError('Binding requires a selected translation key')
        locations = binding['locations']
        if not isinstance(locations, list) or not locations or len(set(locations)) != len(locations):
            raise ValueError('Binding locations must be nonempty and unique')
        for location in locations:
            name, identity, source, raw = source_at(location)
            if source['page'] == 1 and (not page1_non_names or editable_name_record(source)):
                raise ValueError('Name-page binding is outside this prototype')
            if hashlib.sha256(raw).hexdigest()[:16] != binding['key']:
                raise ValueError('Binding location/key mismatch')
            validate_text(raw, text)
            if sites.get((name, identity), text) != text:
                raise ValueError('Conflicting location binding')
            sites[(name, identity)] = text
    return page0, sites


def load_glyphs():
    fonts = manifest('B30-R2')['fonts']
    glyphs = {}
    for path in reversed(list(fonts)):
        if sha(ROOT / path) != fonts[path]:
            raise ValueError('Font SHA-256 mismatch')
        glyphs.update(bdf(ROOT / path))
    return glyphs


def compile_bank(name, original, page0, sites, glyphs, page1_non_names=False, optimize=False,
                 glyph_order='frequency', packed_font=False):
    if u32(original, 0) != BASE + 48:
        raise ValueError('Unexpected glyph table start')
    if any(u32(original, offset) for offset in (4, 8, 16, 20, 28, 32, 40, 44)):
        raise ValueError('Unrecognized nonzero header fields')
    records = read_words(original)
    chosen = {}
    for row in records:
        key = hashlib.sha256(b'\0' + bytes(row['words'])).hexdigest()[:16]
        text = sites.get((name, row['id']))
        if text is None and row['page'] == 0:
            text = page0.get(key)
        if text is not None:
            if row['page'] == 1 and (not page1_non_names or editable_name_record(row)):
                raise ValueError('Name-page edits are outside this prototype')
            chosen[row['id']] = text
    original_font = original[48:u32(original, 12) - BASE]
    if len(original_font) % 26:
        raise ValueError('Unexpected font stride')
    # Common UI must keep the same codes when a scene adds its own dialogue.
    shared = sorted({c for text in page0.values() for c in text if ord(c) >= 128})
    ui_count = len(shared)
    if page1_non_names:
        page1_chars = {c for (_, identity), text in sites.items() if identity.startswith('01:')
                       for c in text if ord(c) >= 128}
        shared += sorted(page1_chars - set(shared))
    needed = {c for text in chosen.values() for c in text if ord(c) >= 128}
    local = sorted(needed - set(shared))
    if optimize:
        frequency = collections.Counter(c for text in chosen.values() for c in text if ord(c) >= 128)
        if glyph_order in ('frequency', 'frequency_only'):
            local.sort(key=lambda c: (-frequency[c], c))
        elif glyph_order == 'rare_first':
            local.sort(key=lambda c: (frequency[c], c))
        elif glyph_order == 'first_seen':
            first = list(dict.fromkeys(c for text in chosen.values() for c in text if ord(c) >= 128))
            order = {c: i for i, c in enumerate(first)}
            local.sort(key=lambda c: order[c])
        elif glyph_order != 'alphabetic':
            raise ValueError('Unsupported local glyph order')
    chars = shared + local
    if set(chars) - glyphs.keys():
        raise ValueError('Missing Chinese glyphs')
    if len(original_font) != 224 * 26:
        raise ValueError('Unexpected low-code font table size')
    # S3 uses a separate fixed-width table for codes >= 256. Header +12 is
    # that table's base, not the end of all glyph data / start of Huffman data.
    start = 256
    mapping = {}
    bitmaps = []
    seen_bitmaps = {}
    for index, char in enumerate(chars):
        bitmap = struct.pack('>12H', *glyphs[char][1])
        if optimize and index >= len(shared) and bitmap in seen_bitmaps:
            mapping[char] = seen_bitmaps[bitmap]
            continue
        slot = start + len(bitmaps)
        mapping[char] = slot
        seen_bitmaps[bitmap] = slot
        bitmaps.append(bitmap)
    if mapping and max(mapping.values()) >= 32768:
        raise ValueError('Glyph range exceeds the prototype bound')
    stub = b''
    if packed_font:
        from .scenario3_font import pack_rows, unpack_stub
        stub = unpack_stub()
        high_font = b''.join(pack_rows(struct.unpack('>12H', bitmap)) for bitmap in bitmaps)
    else:
        high_font = b''.join(bitmaps)
    revised = [dict(row, words=words_for(chosen[row['id']], mapping) if row['id'] in chosen else list(row['words']))
               for row in records]
    if optimize:
        from .scenario3_codec import build_shared_bank
        compiled, statistics = build_shared_bank(original, revised, original_font + stub + high_font)
    else:
        compiled, statistics = build_bank(original, revised, original_font + stub + high_font)
    compiled = bytearray(compiled)
    struct.pack_into('>I', compiled, 12, BASE + 48 + len(original_font) + len(stub))
    compiled = bytes(compiled)
    if len(compiled) > 65536:
        if optimize and glyph_order == 'frequency':
            for alternative in ('alphabetic', 'first_seen', 'rare_first'):
                try:
                    return compile_bank(name, original, page0, sites, glyphs,
                                        page1_non_names, optimize, alternative, packed_font)
                except ValueError as error:
                    if not str(error).startswith('Text bank exceeds 64 KiB:'):
                        raise
        raise ValueError(f'Text bank exceeds 64 KiB: {len(compiled)}')
    if read_words(compiled) != revised:
        raise ValueError('Compiled record roundtrip mismatch')
    if compiled[48:48 + len(original_font)] != original_font:
        raise ValueError('Original glyphs changed')
    if any(old['words'] != new['words'] for old, new in zip(records, revised) if old['id'] not in chosen):
        raise ValueError('Unselected source records changed')
    return compiled, mapping, {'bank': name, 'source_bytes': len(original), 'bytes': len(compiled),
                              'translated_positions': len(chosen), 'translated_ids': sorted(chosen),
                              'cjk_glyphs': len(chars), 'new_glyph_start': start,
                              'high_glyph_stride': 18 if packed_font else 24, 'high_glyph_width': 14,
                              'packed_font': packed_font, 'font_reader_stub_bytes': len(stub),
                              'high_glyph_base': u32(compiled, 12),
                              'shared_ui_glyphs': ui_count,
                              'shared_page1_extra_glyphs': len(shared) - ui_count,
                              'stored_high_glyphs': len(bitmaps), 'optimized': optimize, 'glyph_order': glyph_order,
                              'original_font_preserved': True, 'unselected_records_preserved': True,
                              'name_page_preserved': not any(k.startswith('01:') for k in chosen),
                              'editable_names_preserved': all(a == b for a, b in zip(records, revised) if editable_name_record(a)),
                              'roundtrip_verified': True,
                              'within_64k': True, 'max_record': statistics['max_record']}
