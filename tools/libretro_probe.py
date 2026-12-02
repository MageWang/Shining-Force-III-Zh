#!/usr/bin/env python3
"""Local, offscreen libretro smoke test with isolated firmware/save directories.

No core, firmware, disc, states or captured frames are included in this project.
Use only a trusted, locally installed libretro core. All output stays in build/.
"""
import argparse
import ctypes as C
import hashlib
import json
import struct
import sys
import zlib
from pathlib import Path

from sf3patch.libretro_vfs import ReadOnlyVFS

ROOT = Path(__file__).resolve().parents[1]
BUTTONS = {'b': 0, 'y': 1, 'select': 2, 'start': 3, 'up': 4, 'down': 5,
           'left': 6, 'right': 7, 'a': 8, 'x': 9, 'l': 10, 'r': 11}


class Variable(C.Structure):
    _fields_ = [('key', C.c_char_p), ('value', C.c_char_p)]


class GameInfo(C.Structure):
    _fields_ = [('path', C.c_char_p), ('data', C.c_void_p), ('size', C.c_size_t), ('meta', C.c_char_p)]


class InputDescriptor(C.Structure):
    _fields_ = [('port', C.c_uint), ('device', C.c_uint), ('index', C.c_uint),
                ('id', C.c_uint), ('description', C.c_char_p)]


def save_frame(path, raw, width, height, pitch, pixel_format):
    rows = bytearray()
    for y in range(height):
        rows.append(0)
        for x in range(width):
            if pixel_format == 1:
                b, g, r = raw[y * pitch + x * 4:y * pitch + x * 4 + 3]
            else:
                v = struct.unpack_from('<H', raw, y * pitch + x * 2)[0]
                if pixel_format == 2:
                    r, g, b = (v >> 11) * 255 // 31, ((v >> 5) & 63) * 255 // 63, (v & 31) * 255 // 31
                else:
                    r, g, b = ((v >> 10) & 31) * 255 // 31, ((v >> 5) & 31) * 255 // 31, (v & 31) * 255 // 31
            rows.extend((r, g, b))
    def chunk(kind, payload):
        return struct.pack('>I', len(payload)) + kind + payload + struct.pack('>I', zlib.crc32(kind + payload))
    path.write_bytes(b'\x89PNG\r\n\x1a\n'
                     + chunk(b'IHDR', struct.pack('>2I5B', width, height, 8, 2, 0, 0, 0))
                     + chunk(b'IDAT', zlib.compress(rows)) + chunk(b'IEND', b''))


def step_command(value):
    """Validate a bounded stdin action before advancing an isolated core."""
    if not isinstance(value, dict) or set(value) - {'frames', 'buttons', 'state', 'quit'}:
        raise ValueError('Expected frames/buttons/state or quit')
    if value.get('quit') is True:
        if set(value) != {'quit'}:
            raise ValueError('quit must be a separate command')
        return None
    count = value.get('frames', 1)
    buttons = value.get('buttons', [])
    if type(count) is not int or not 1 <= count <= 10000:
        raise ValueError('Step frames must be 1..10000')
    if not isinstance(buttons, list) or any(not isinstance(b, str) or b not in BUTTONS for b in buttons):
        raise ValueError('Unknown step buttons')
    if type(value.get('state', False)) is not bool or 'quit' in value:
        raise ValueError('Invalid state/quit flag')
    return count, buttons, value.get('state', False)


def run(args):
    out = args.out.resolve()
    if not out.is_relative_to(ROOT / 'build'):
        raise ValueError('Emulator output must be inside ignored build/')
    if args.frames < 1 or args.every < 1:
        raise ValueError('Frame counts must be positive')
    if args.reset_at is not None and not 0 <= args.reset_at < args.frames:
        raise ValueError('Reset frame must be within the run')
    out.mkdir(parents=True, exist_ok=False)
    saves = out / 'saves'
    saves.mkdir()
    core = C.CDLL(str(args.core.resolve()))
    directory = str(args.system.resolve()).encode('utf-8')
    save_dir = str(saves).encode('utf-8')
    asset_dir = str(out).encode('utf-8')
    options, descriptors, messages = {}, [], []
    pixel_format, frame, latest, stopped, callback_errors = 0, 0, None, False, []
    vfs = ReadOnlyVFS(lambda: frame) if args.trace_io else None
    timeline = json.loads(args.inputs.read_text(encoding='utf-8')) if args.inputs else []
    for event in timeline:
        if event['start'] < 0 or event['end'] <= event['start'] or not set(event['buttons']) <= BUTTONS.keys():
            raise ValueError('Invalid input timeline')

    @C.CFUNCTYPE(C.c_bool, C.c_uint, C.c_void_p)
    def environment(command, data):
        nonlocal pixel_format, stopped
        try:
            command &= ~0x10000  # Experimental flag; base command retains its meaning.
            if command in (9, 30, 31):
                C.cast(data, C.POINTER(C.c_char_p))[0] = {9: directory, 30: asset_dir, 31: save_dir}[command]
            elif command == 10:
                value = C.cast(data, C.POINTER(C.c_uint))[0]
                if value not in (0, 1, 2):
                    return False
                pixel_format = value
            elif command == 15:
                variable = C.cast(data, C.POINTER(Variable)).contents
                variable.value = options.get(variable.key)
                return variable.value is not None
            elif command == 16:
                if not data:
                    return True
                values = C.cast(data, C.POINTER(Variable))
                i = 0
                while values[i].key:
                    options[values[i].key] = values[i].value.split(b'; ', 1)[-1].split(b'|')[0]
                    i += 1
            elif command == 11:
                if not data:
                    return True
                values = C.cast(data, C.POINTER(InputDescriptor))
                i = 0
                while values[i].description:
                    if values[i].port == 0 and values[i].device == 1:
                        descriptors.append({'port': values[i].port, 'id': values[i].id,
                                            'description': values[i].description.decode('utf-8')})
                    i += 1
            elif command == 51:
                return True
            elif command == 3:
                C.cast(data, C.POINTER(C.c_bool))[0] = True
            elif command in (2, 17):
                C.cast(data, C.POINTER(C.c_bool))[0] = False
            elif command in (39, 52, 59):
                C.cast(data, C.POINTER(C.c_uint))[0] = 0
            elif command == 47:
                C.cast(data, C.POINTER(C.c_int))[0] = 3
            elif command == 45 and vfs is not None:
                return vfs.provide(data)
            elif command == 24:
                C.cast(data, C.POINTER(C.c_uint64))[0] = 2
            elif command == 7:
                stopped = True
            elif command == 6:
                text = C.cast(data, C.POINTER(C.c_char_p))[0]
                messages.append(text.decode('utf-8', errors='replace'))
            elif command in (8, 18, 35, 37, 42, 44):
                pass
            else:
                return False
            return True
        except Exception as error:
            callback_errors.append(f'command {command}: {error}')
            return False

    @C.CFUNCTYPE(None, C.c_void_p, C.c_uint, C.c_uint, C.c_size_t)
    def video(data, width, height, pitch):
        nonlocal latest
        if data and data != C.c_void_p(-1).value:
            latest = (C.string_at(data, pitch * height), width, height, pitch, pixel_format)

    @C.CFUNCTYPE(None, C.c_int16, C.c_int16)
    def audio(left, right):
        pass

    @C.CFUNCTYPE(C.c_size_t, C.POINTER(C.c_int16), C.c_size_t)
    def audio_batch(data, frames):
        return frames

    @C.CFUNCTYPE(None)
    def poll():
        pass

    @C.CFUNCTYPE(C.c_int16, C.c_uint, C.c_uint, C.c_uint, C.c_uint)
    def inputs(port, device, index, button):
        if port != 0 or device != 1:
            return 0
        pressed = {BUTTONS[b] for event in timeline if event['start'] <= frame < event['end'] for b in event['buttons']}
        if button == 256:
            mask = sum(1 << b for b in pressed)
            return mask if mask < 32768 else mask - 65536
        return int(button in pressed)

    for name, callback in [('environment', environment), ('video_refresh', video),
                           ('audio_sample', audio), ('audio_sample_batch', audio_batch),
                           ('input_poll', poll), ('input_state', inputs)]:
        function = getattr(core, 'retro_set_' + name)
        function.argtypes = [type(callback)]
        function.restype = None
        function(callback)
    for name in ('init', 'run', 'reset', 'unload_game', 'deinit'):
        getattr(core, 'retro_' + name).argtypes = []
        getattr(core, 'retro_' + name).restype = None
    core.retro_load_game.argtypes = [C.POINTER(GameInfo)]
    core.retro_load_game.restype = C.c_bool
    core.retro_set_controller_port_device.argtypes = [C.c_uint, C.c_uint]
    core.retro_set_controller_port_device.restype = None
    core.retro_serialize_size.argtypes = []
    core.retro_serialize_size.restype = C.c_size_t
    for name in ('serialize', 'unserialize'):
        getattr(core, 'retro_' + name).argtypes = [C.c_void_p, C.c_size_t]
        getattr(core, 'retro_' + name).restype = C.c_bool
    core.retro_init()
    loaded = False
    try:
        game_path = ('trace://' + args.game.resolve().as_posix()) if vfs else str(args.game.resolve())
        game = GameInfo(game_path.encode('utf-8'), None, 0, None)
        if not core.retro_load_game(C.byref(game)):
            raise ValueError('Core could not load game; check trusted core, firmware and CUE paths')
        loaded = True
        core.retro_set_controller_port_device(0, 1)
        if args.load_state:
            state = args.load_state.read_bytes()
            buffer = C.create_string_buffer(state)
            if not core.retro_unserialize(buffer, len(state)):
                raise ValueError('Core rejected state')
        for frame in range(args.frames):
            if frame == args.reset_at:
                core.retro_reset()
            core.retro_run()
            if latest and (frame % args.every == 0 or frame == args.frames - 1):
                save_frame(out / f'frame-{frame:06d}.png', *latest)
            if stopped:
                break
        if args.interactive and not stopped:
            print(json.dumps({'interactive': 'ready', 'frames': frame + 1, 'output': str(out)}), flush=True)
            step_number = 0
            for line in sys.stdin:
                try:
                    command = step_command(json.loads(line))
                except (ValueError, TypeError) as error:
                    print(json.dumps({'error': str(error)}), flush=True)
                    continue
                if command is None:
                    break
                count, buttons, capture_state = command
                timeline.append(dict(start=frame + 1, end=frame + 1 + count, buttons=buttons))
                for _ in range(count):
                    frame += 1
                    core.retro_run()
                    if stopped:
                        break
                step_number += 1
                prefix = f'step-{step_number:04d}'
                if latest:
                    save_frame(out / (prefix + '.png'), *latest)
                if capture_state:
                    size = core.retro_serialize_size()
                    state = C.create_string_buffer(size)
                    if not size or not core.retro_serialize(state, size):
                        raise ValueError('Step state capture failed')
                    (out / (prefix + '.state')).write_bytes(state.raw)
                print(json.dumps({'step': step_number, 'frames': frame + 1,
                                  'image': prefix + '.png', 'state': capture_state}), flush=True)
                if stopped:
                    break
        size = core.retro_serialize_size()
        if size:
            state = C.create_string_buffer(size)
            if not core.retro_serialize(state, size):
                raise ValueError('Core state capture failed')
            (out / 'final.state').write_bytes(state.raw)
        report = dict(frames=frame + 1, stopped=stopped, messages=messages,
                      core_sha256=hashlib.sha256(args.core.read_bytes()).hexdigest(),
                      game_entry_sha256=hashlib.sha256(args.game.read_bytes()).hexdigest(),
                      callback_errors=callback_errors, descriptors=descriptors,
                      options={k.decode(): v.decode() for k, v in options.items()},
                      video_dimensions=list(latest[1:3]) if latest else None, pixel_format=pixel_format,
                      inputs=timeline, saves_isolated=True)
        report['interactive'] = args.interactive
        if vfs is not None:
            (out / 'io-trace.json').write_text(json.dumps(vfs.events) + '\n', encoding='utf-8')
            report.update(io_events=len(vfs.events), vfs_errors=vfs.errors, vfs_read_only=True)
        report['reset_at'] = args.reset_at
        (out / 'probe.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        print(json.dumps({'frames': frame + 1, 'video': bool(latest), 'messages': messages,
                          'callback_errors': callback_errors, 'output': str(out)}, ensure_ascii=False))
    finally:
        if loaded:
            core.retro_unload_game()
        core.retro_deinit()
        if vfs is not None:
            vfs.shutdown()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--core', type=Path, required=True)
    parser.add_argument('--system', type=Path, required=True)
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--frames', type=int, default=600)
    parser.add_argument('--every', type=int, default=120)
    parser.add_argument('--inputs', type=Path)
    parser.add_argument('--load-state', type=Path)
    parser.add_argument('--interactive', action='store_true', help='Advance bounded stdin JSON steps, capture each result')
    parser.add_argument('--trace-io', action='store_true', help='Use read-only VFS and log core reads')
    parser.add_argument('--reset-at', type=int, help='Reset the isolated core before this frame')
    args = parser.parse_args()
    try:
        run(args)
        return 0
    except (ValueError, OSError) as error:
        print(f'Error: {error}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
