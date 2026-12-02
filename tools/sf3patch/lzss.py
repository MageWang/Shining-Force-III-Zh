"""Bounded word LZSS for SF3: MSB-first flags, 11-bit distance, 5-bit length.

Format research reference: SF3Tools CommonLib/Utils/Compression.cs.
This encoder uses pair-indexed match search and emits a deterministic stream.
"""
from collections import defaultdict, deque
import struct


def decompress(data, offset=0, max_output=1024 * 1024):
    if offset < 0 or offset % 2 or max_output < 0:
        raise ValueError('Invalid LZSS bounds')
    pos, output = offset, []

    def word():
        nonlocal pos
        if pos + 2 > len(data):
            raise ValueError('Truncated LZSS stream')
        value = struct.unpack_from('>H', data, pos)[0]
        pos += 2
        return value

    while True:
        flags = word()
        for bit in range(15, -1, -1):
            value = word()
            if flags & (1 << bit):
                if value == 0:
                    return struct.pack(f'>{len(output)}H', *output), pos - offset
                distance, count = value >> 5, (value & 31) + 2
                if not 0 < distance <= len(output):
                    raise ValueError('LZSS reference precedes output')
                if (len(output) + count) * 2 > max_output:
                    raise ValueError('LZSS output exceeds bound')
                for _ in range(count):
                    output.append(output[-distance])
            else:
                if (len(output) + 1) * 2 > max_output:
                    raise ValueError('LZSS output exceeds bound')
                output.append(value)


def compress(data):
    if len(data) % 2:
        raise ValueError('LZSS input must have an even byte length')
    words = struct.unpack(f'>{len(data) // 2}H', data)
    positions = defaultdict(deque)
    tokens, pos = [], 0
    while pos < len(words):
        best_count, best_distance = 1, 0
        if pos + 1 < len(words):
            candidates = positions[(words[pos], words[pos + 1])]
            while candidates and pos - candidates[0] > 2015:
                candidates.popleft()
            for previous in reversed(candidates):
                distance, count = pos - previous, 2
                while count < 33 and pos + count < len(words) and words[pos + count] == words[pos + count - distance]:
                    count += 1
                if count > best_count:
                    best_count, best_distance = count, distance
                if count == 33:
                    break
        if best_distance:
            tokens.append((True, (best_distance << 5) | (best_count - 2)))
        else:
            tokens.append((False, words[pos]))
        for added in range(pos, pos + best_count):
            if added + 1 < len(words):
                positions[(words[added], words[added + 1])].append(added)
        pos += best_count
    tokens.append((True, 0))
    packed = bytearray()
    for start in range(0, len(tokens), 16):
        group = tokens[start:start + 16]
        flags = sum(1 << (15 - bit) for bit, (reference, _) in enumerate(group) if reference)
        packed.extend(struct.pack('>' + 'H' * (len(group) + 1), flags, *(value for _, value in group)))
    return bytes(packed)
