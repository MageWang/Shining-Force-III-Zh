"""Opt-in lossless S3 context-tree sharing; the original decoder is unchanged."""
import collections
import heapq
import struct

from .codec import BASE, huffman_tree, read_words, tree_bytes


def _cost(count):
    heap = list(count.values())
    heapq.heapify(heap)
    bits = 0
    while len(heap) > 1:
        combined = heapq.heappop(heap) + heapq.heappop(heap)
        bits += combined
        heapq.heappush(heap, combined)
    leaves = len(count)
    return bits, leaves + (2 * leaves + 6) // 8


def _shared_counts(counts):
    groups = {i: ({i}, count) for i, count in enumerate(counts) if count}
    costs = {i: _cost(count) for i, (_, count) in groups.items()}
    candidates = []
    next_id = 256
    merges = 0

    def offer(a, b):
        bits, size = _cost(groups[a][1] + groups[b][1])
        abits, asize = costs[a]
        bbits, bsize = costs[b]
        gain = (asize + bsize - size) * 8 - (bits - abits - bbits)
        if gain > 0:
            heapq.heappush(candidates, (-gain, a, b))

    ids = list(groups)
    for n, a in enumerate(ids):
        for b in ids[n + 1:]:
            offer(a, b)
    while candidates:
        _, a, b = heapq.heappop(candidates)
        if a not in groups or b not in groups:
            continue
        amembers, acount = groups.pop(a)
        bmembers, bcount = groups.pop(b)
        del costs[a], costs[b]
        current = next_id
        next_id += 1
        groups[current] = (amembers | bmembers, acount + bcount)
        costs[current] = _cost(acount + bcount)
        merges += 1
        for other in list(groups):
            if other != current:
                offer(other, current)
    by_context = {context: count for members, count in groups.values() for context in members}
    return [by_context.get(i, collections.Counter()) for i in range(256)], merges


def build_shared_bank(original, records, font):
    """Keep source words and native trees, sharing trees where storage decreases.

    Context grouping uses aggregate bit cost as a heuristic. The final bank is
    still checked for each record's byte limit and exact decoded roundtrip;
    callers must enforce the native 64 KiB text/CHR boundary separately.
    """
    counts = [collections.Counter() for _ in range(256)]
    for record in records:
        context = 0
        for word in record['words']:
            if not 0 <= word <= 65535:
                raise ValueError('Text word outside unsigned 16-bit range')
            for byte in (word >> 8, word & 255):
                counts[context][byte] += 1
                context = byte
    counts, merges = _shared_counts(counts)
    content = bytearray(48) + font
    tree_start = len(content)
    pool, pointers, maps = {}, [], []

    def intern(blob):
        # Native pointers address byte arrays independently. Exact sequences
        # may share immutable font/tree bytes without changing either format.
        found = content.find(blob, 48)
        if found >= 0:
            return BASE + found
        overlap = min(len(blob), len(content) - 48)
        while overlap and content[-overlap:] != blob[:overlap]:
            overlap -= 1
        address = BASE + len(content) - overlap
        content.extend(blob[overlap:])
        return address

    for count in counts:
        symbols, structure, codes = tree_bytes(huffman_tree(count))
        maps.append(codes)
        identity = (symbols, structure)
        if identity not in pool:
            a = intern(symbols)
            b = intern(structure)
            pool[identity] = (a, b)
        pointers.append(pool[identity])
    tree_size = len(content) - tree_start
    content.extend(b'\0' * (-len(content) % 4))
    table = len(content)
    for a, b in pointers:
        content.extend(struct.pack('>II', a, b))
    pages = []
    max_record = 0
    for record in records:
        if record['line'] == 0:
            pages.append(BASE + len(content))
        context = 0
        parts = []
        for word in record['words']:
            for byte in (word >> 8, word & 255):
                parts.append(maps[context][byte])
                context = byte
        bits = ''.join(parts)
        bits += '0' * (-len(bits) % 8)
        blob = bytes(int(bits[n:n + 8], 2) for n in range(0, len(bits), 8)) or b'\0'
        if len(blob) > 255:
            raise ValueError(f"Compressed message exceeds 255 bytes: {record['id']}")
        max_record = max(max_record, len(blob))
        content.append(len(blob))
        content.extend(blob)
    content.extend(b'\0' * (-len(content) % 4))
    page_table = len(content)
    for address in pages:
        content.extend(struct.pack('>I', address))
    for offset, value in [(0, BASE + 48), (12, BASE + 48 + 224 * 26),
                          (24, BASE + table), (36, BASE + page_table)]:
        struct.pack_into('>I', content, offset, value)
    if read_words(content) != records:
        raise ValueError('Shared-tree bank roundtrip mismatch')
    return bytes(content), {'context_merges': merges, 'tree_bytes': tree_size,
                            'unique_tree_pairs': len(pool), 'max_record': max_record}
