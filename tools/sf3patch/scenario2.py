"""Scenario 2 prototype: retain original name storage and font slots; no engine edits."""
import hashlib
import json
import re
import struct

from .codec import BASE, build_bank, read_words, u32
from .controls import canonical
from .disc import Disc
from .graphics import chapter_parts, png, tile_sheet, prompt_data, patch_resources
from .project import ROOT, reconstruct, sha, source_records, translation_rows
from .rendering import bdf, layout, words_for, write_image


def manifest():
    return json.loads((ROOT / 'data/scenario2.json').read_text(encoding='utf-8'))


def verify(config):
    if (config['bank_order'] != config['banks'] or len(config['banks']) != len(set(config['banks']))
            or set(config['banks']) != set(config['source_banks'])):
        raise ValueError('Scenario 2 bank manifest mismatch')
    if (config['original_font_slots'] != [32, 255] or config['chinese_slots_start'] != 256
            or config['wide_font_record_bytes'] != 24 or config['wide_font_advance'] != 14):
        raise ValueError('Unexpected Scenario 2 native font configuration')
    for path, expected in config['fonts'].items():
        if sha(ROOT / path) != expected:
            raise ValueError(f'Font hash mismatch: {path}')
    glyph_orders(config)
    graphics_config(config)
    rows = list(translation_rows(config))
    return dict(release=config['release'], banks=len(config['banks']), entries=len(rows),
                status=config['status'], hashes='OK')


def glyph_orders(config):
    """Read optional, hash-pinned slot orders; normal builds require exact coverage."""
    spec = config.get('glyph_orders')
    if spec is None:
        return {}
    path = ROOT / spec['path']
    if sha(path) != spec['sha256']:
        raise ValueError('Glyph order hash mismatch')
    data = json.loads(path.read_text(encoding='utf-8'))
    if (data.get('schema_version') != 1 or data.get('source_sha256') != config['source_sha256']
            or not isinstance(data.get('orders'), dict)
            or set(data['orders']) - set(config['banks'])):
        raise ValueError('Invalid per-bank glyph orders')
    for order in data['orders'].values():
        if (not isinstance(order, str) or len(order) != len(set(order))
                or any(ord(c) < 128 for c in order)):
            raise ValueError('Invalid per-bank glyph order characters')
    return data['orders']


def graphics_config(config):
    spec = config.get('graphics')
    if spec is None:
        return None
    path = ROOT / spec['path']
    if sha(path) != spec['sha256']:
        raise ValueError('Graphics configuration hash mismatch')
    return json.loads(path.read_text(encoding='utf-8'))


def inventory(source, out, config):
    """All source text and previews remain in an exclusive ignored directory."""
    out.mkdir(parents=True, exist_ok=False)
    banks, locations, _ = source_records(source, config)
    contexts = {}
    for location, raw in locations.items():
        key = hashlib.sha256(raw).hexdigest()[:16]
        entry = contexts.setdefault(key, dict(key=key, source=canonical(raw), locations=[]))
        entry['locations'].append(location)
    report = dict(volume=config['volume'], file_count=config['file_count'], banks=len(banks),
                  records=len(locations), unique_keys=len(contexts),
                  bank_details=[dict(name=n, bytes=len(b), records=len(rows),
                                     sha256=hashlib.sha256(b).hexdigest(),
                                     max_word=max(w for r in rows for w in r['words']))
                                for n, (b, rows) in banks.items()])
    (out / 'source-context.json').write_text(json.dumps(list(contexts.values()), ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    graphics = json.loads((ROOT / 'data/scenario2-graphics.json').read_text(encoding='utf-8'))
    disc = Disc(source)
    try:
        files = {r['name']: r for r in disc.files}
        for name, expected in graphics['resources'].items():
            rec = files[name]
            data = disc.read(rec['lba'], rec['size'])
            if len(data) != expected['bytes'] or hashlib.sha256(data).hexdigest() != expected['sha256']:
                raise ValueError(f'Graphics source mismatch: {name}')
            if name == 'STTL1.SPR':
                ends, cards = chapter_parts(data, graphics)
                (out / 'chapters.png').write_bytes(png(tile_sheet(cards[:6], 288, 96, 2, 3), 576, 288))
                (out / 'ends.png').write_bytes(png(tile_sheet(ends, 48, 48, 4, 3), 192, 144))
                (out / 'blank.png').write_bytes(png(cards[6], 288, 96))
            elif name in graphics.get('compressed_prompts', {}):
                raw = prompt_data(data, graphics['compressed_prompts'][name], graphics['prompt_layout'])
                (out / (name + '-prompt.png')).write_bytes(png(raw, 192, 32))
            else:
                (out / (name + '.png')).write_bytes(png(data, expected['width'], expected['height']))
        report['spr_resources'] = sum(n.endswith('.SPR') for n in graphics['resources'])
        report['embedded_prompt_resources'] = len(graphics.get('compressed_prompts', {}))
        report['other_image_formats_reviewed'] = False
        (out / 'inventory.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    finally:
        disc.fp.close()
    return {k: v for k, v in report.items() if k != 'bank_details'}


def name_storage(row, config):
    keep = config['name_storage_preserve']
    return row['page'] == keep['page'] and keep['first'] <= row['line'] <= keep['last']


def dialogue_name_widths(records, widths, config):
    # SF2 has three control-only entries before the names. ID 01 is line 3A,
    # whereas SF1 starts its ID 01 name at line 37. Do not reuse SF1's base.
    base = config.get('name_id_line_base', 0x39)
    result = {r['line'] - base: sum(widths.get(w, 0) for w in r['words'])
              for r in records if name_storage(r, config) and r['line'] > base}
    result.update({i: 96 for i in config.get('editable_hero_name_ids', [1, 0x15, 0x20])})
    return result


def rebuild_bank(data, records, translations, glyphs, config, *, enforce_capacity=True,
                 glyph_order=None, adapt_preview_order=False):
    font = bytearray(data[48:u32(data, 12) - BASE])
    original_font = bytes(font)
    if len(font) != 224 * 26:
        raise ValueError('Unexpected Scenario 2 original font layout')
    selected = {b'\0' + bytes(r['words']): translations[b'\0' + bytes(r['words'])]
                for r in records if not name_storage(r, config) and b'\0' + bytes(r['words']) in translations}
    chars = sorted({c for text in selected.values() for c in text if ord(c) >= 128})
    order_adapted = False
    if glyph_order is not None:
        if (not isinstance(glyph_order, str) or len(glyph_order) != len(set(glyph_order))
                or any(ord(c) < 128 for c in glyph_order)):
            raise ValueError('Invalid glyph order')
        if set(glyph_order) != set(chars):
            if not adapt_preview_order:
                raise ValueError('Glyph order differs from translated character set; regenerate order')
            order_adapted = True
        used = set(chars)
        chars = [c for c in glyph_order if c in used] + sorted(used - set(glyph_order))
    missing = set(chars) - set(glyphs)
    if missing:
        raise ValueError(f'Missing Chinese glyphs: {sorted(missing)}')
    mapping = {c: slot for slot, c in enumerate(chars, 256)}
    widths = {slot: struct.unpack_from('>H', font, (slot - 32) * 26)[0] for slot in range(32, 256)}
    for c, slot in mapping.items():
        # SF2's native wide-character path (code >= 256) reads 24 bitmap bytes
        # from header[12], with a fixed 14-pixel advance. SF1's 26-byte format
        # for every character produces garbage here. Keep both native tables.
        widths[slot] = 14
        font.extend(struct.pack('>12H', *glyphs[c][1]))
    name_widths = dialogue_name_widths(records, widths, config)
    punctuation = {mapping[c] for c in '。！？，、：；' if c in mapping}
    updated_records = []
    translated = 0
    for row in records:
        new = dict(row, words=list(row['words']))
        raw = b'\0' + bytes(row['words'])
        if raw in selected and not name_storage(row, config):
            new['words'] = words_for(selected[raw], mapping)
            if any(v in row['words'] for v in (1, 2, 3)):
                new['words'] = layout(new['words'], widths, name_widths, punctuation_slots=punctuation,
                                      balance_short_pages=config.get('balance_short_pages', False))
            translated += 1
        updated_records.append(new)
    updated, stats = build_bank(data, updated_records, font, share_trees=config.get('share_huffman_trees', False))
    updated = bytearray(updated)
    struct.pack_into('>I', updated, 12, BASE + 48 + len(original_font))
    updated = bytes(updated)
    if enforce_capacity and len(updated) > 65536:
        raise ValueError(f'Bank exceeds 64 KiB: {len(updated)}')
    if updated[48:48 + len(original_font)] != original_font:
        raise ValueError('Original font slots changed')
    actual = read_words(updated)
    if actual != updated_records:
        raise ValueError('Codec roundtrip mismatch')
    for old, new in zip(records, actual):
        raw = b'\0' + bytes(old['words'])
        if (name_storage(old, config) or raw not in selected) and old != new:
            raise ValueError(f'Untranslated/name record changed: {old["id"]}')
    stats['font_slots'] = 224 + len(mapping)
    return updated, dict(**stats, translated_records=translated, chinese_glyphs=len(mapping),
                         capacity_remaining=65536 - len(updated),
                         font_layout='26-byte-original-plus-24-byte-wide', wide_advance=14,
                         original_font_preserved=True, name_storage_preserved=True,
                         glyph_order='explicit' if glyph_order is not None else 'unicode',
                         preview_glyph_order_adapted=order_adapted)


def dialogue_preview(translations, locations, location):
    if location not in locations or locations[location] not in translations:
        raise ValueError('Preview must reference an existing translated source location')
    text = translations[locations[location]]
    # Question text needs a question event callsite. Putting it in the ordinary
    # opening line lets the next event run while the choice box is still open.
    destination = 'X5JINMEI.BIN:04:59' if text.endswith('<1E><00>') else 'X5JINMEI.BIN:04:4B'
    # Encyclopedia descriptions and labels rely on their caller to wait. The
    # opening dialogue caller does not, so give only the display copy a final
    # wait. Drop trailing line breaks to avoid an empty last preview page.
    if not text.endswith(('<02><00>', '<1E><00>')):
        text = text[:-4]
        while text.endswith(('<03>', '<01>')):
            text = text[:-4]
        text += '<02><00>'
    preview = dict(translations)
    preview[locations[destination]] = text
    return preview, destination


UI_PREVIEW_SLOTS = {'equipment-description': 'X5BTL202.BIN:03:C6',
                    'item-description': 'X5BTL202.BIN:04:12'}


def static_ui_preview(translations, locations, specifications):
    """Substitute plain descriptions at two reachable UI entries; test only."""
    selected = dict(translations)
    details = []
    seen = set()
    for specification in specifications:
        slot, separator, source = specification.partition('=')
        if not separator or slot not in UI_PREVIEW_SLOTS or slot in seen:
            raise ValueError('UI preview expects distinct SLOT=LOCATION descriptions')
        seen.add(slot)
        if source not in locations or locations[source] not in translations:
            raise ValueError('UI preview source must be an existing translated location')
        text = translations[locations[source]]
        if (not text.startswith('<00>') or not text.endswith('<00>')
                or re.findall(r'<[0-9A-F]{2}>', text) != ['<00>', '<00>']
                or any(ord(c) < 32 for c in text)):
            raise ValueError('UI description previews require plain text without dynamic controls')
        destination = UI_PREVIEW_SLOTS[slot]
        if destination not in locations or locations[destination] not in translations:
            raise ValueError('UI preview destination is missing')
        selected[locations[destination]] = text
        details.append(dict(slot=slot, source_location=source, destination=destination,
                            translation_sha256=hashlib.sha256(text.encode('utf-8')).hexdigest()))
    return selected, details


def build(source, target, config, *, preview_location=None, graphics_preview=None, ui_previews=None):
    """Compile all banks; target=None measures capacity without writing a disc."""
    banks, locations, _ = source_records(source, config)
    if ui_previews and (target is None or preview_location is not None or graphics_preview is not None):
        raise ValueError('UI preview requires a test image and cannot combine with other previews')
    if graphics_preview and (target is None or preview_location is not None):
        raise ValueError('Graphics preview requires a test image and cannot combine with dialogue preview')
    translations = reconstruct(config, locations)
    orders = glyph_orders(config)
    ui_translations, ui_details = static_ui_preview(translations, locations, ui_previews or [])
    preview_destination = None
    preview_footer_adapted = False
    if preview_location is not None:
        if target is None:
            raise ValueError('Dialogue previews require an explicit test image')
        # The opening dialogue is a display harness only. Its event script is
        # unchanged, so a preview must never be described as scene gameplay.
        original_preview_text = translations.get(locations.get(preview_location))
        translations, preview_destination = dialogue_preview(translations, locations, preview_location)
        preview_footer_adapted = translations[locations[preview_destination]] != original_preview_text
    glyphs = {}
    for path in reversed(list(config['fonts'])):
        glyphs.update(bdf(ROOT / path))
    changes = {}
    stats = []
    for name, (data, records) in banks.items():
        expected = config['source_banks'][name]
        if len(data) != expected['bytes'] or hashlib.sha256(data).hexdigest() != expected['sha256']:
            raise ValueError(f'Source bank mismatch: {name}')
        try:
            ui_bank = bool(ui_details) and name == 'X5BTL202.BIN'
            updated, info = rebuild_bank(data, records, ui_translations if ui_bank else translations, glyphs, config,
                                         enforce_capacity=target is not None,
                                         glyph_order=orders.get(name),
                                         adapt_preview_order=preview_location is not None or ui_bank)
        except ValueError as error:
            raise ValueError(f'{name}: {error}') from error
        changes[name] = updated
        stats.append(dict(bank=name, sha256=hashlib.sha256(updated).hexdigest(), **info))
    gfx = graphics_config(config)
    gfx_info = None
    gfx_changes = {}
    if gfx is not None:
        from .scenario2_graphics import prepare
        gfx_changes, gfx_info = prepare(source, gfx, config, ROOT, graphics_preview)
    elif graphics_preview:
        raise ValueError('Graphics preview requires configured Scenario 2 graphics')
    sectors = write_image(source, target, changes) if target is not None else 0
    if target is not None and gfx_changes:
        gfx_info['changed_sectors'] = patch_resources(target, gfx_changes)
    return dict(banks=stats, translated_keys=len(translations), unique_source_keys=config['unique_source_keys'],
                engine_edits=[], appended_sectors=sectors, untranslated_records_preserved=True,
                fits_capacity=all(r['capacity_remaining'] >= 0 for r in stats),
                measured_only=target is None, preview_only=preview_location is not None or graphics_preview is not None or bool(ui_details),
                ui_previews=ui_details,
                preview_location=preview_location,
                preview_destination=preview_destination,
                preview_footer_adapted=preview_footer_adapted, graphics=gfx_info)
