"""Read-only libretro VFS v3 for local core I/O tracing.

ABI reference: libretro-common/include/libretro.h. No core implementation embedded.
"""
import ctypes as C
import os
from pathlib import Path


FIELDS = ('get_path', 'open', 'close', 'size', 'tell', 'seek', 'read', 'write',
          'flush', 'remove', 'rename', 'truncate', 'stat', 'mkdir', 'opendir',
          'readdir', 'dirent_get_name', 'dirent_is_dir', 'closedir')


class Interface(C.Structure):
    _fields_ = [(name, C.c_void_p) for name in FIELDS]


class InterfaceInfo(C.Structure):
    _fields_ = [('version', C.c_uint32), ('interface', C.POINTER(Interface))]


class ReadOnlyVFS:
    def __enter__(self):
        return self

    def __exit__(self, *exception):
        self.shutdown()

    def __init__(self, frame):
        self.frame = frame
        self.handles = {}
        self.events = []
        self.errors = []
        self.callbacks = []
        self.next_handle = 1
        self.interface = Interface()
        pointer, integer, long = C.c_void_p, C.c_int, C.c_int64

        def bind(name, result, args, function, failure=-1):
            def guarded(*values):
                try:
                    return function(*values)
                except (OSError, ValueError, KeyError, OverflowError) as error:
                    self.errors.append(f'{name}: {error}')
                    return failure
            callback = C.CFUNCTYPE(result, *args)(guarded)
            self.callbacks.append(callback)
            setattr(self.interface, name, C.cast(callback, pointer).value)

        bind('get_path', pointer, [pointer], lambda h: C.addressof(self.handles[h][2]), None)
        bind('open', pointer, [C.c_char_p, C.c_uint, C.c_uint], self.open, None)
        bind('close', integer, [pointer], self.close)
        bind('size', long, [pointer], lambda h: os.fstat(self.handles[h][0].fileno()).st_size)
        bind('tell', long, [pointer], lambda h: self.handles[h][0].tell())
        bind('seek', long, [pointer, long, integer], lambda h, n, w: self.handles[h][0].seek(n, w))
        bind('read', long, [pointer, pointer, C.c_uint64], self.read)
        bind('write', long, [pointer, pointer, C.c_uint64], lambda *args: -1)
        bind('flush', integer, [pointer], lambda h: 0 if h in self.handles else -1)
        bind('remove', integer, [C.c_char_p], lambda *args: -1)
        bind('rename', integer, [C.c_char_p, C.c_char_p], lambda *args: -1)
        bind('truncate', long, [pointer, long], lambda *args: -1)
        bind('stat', integer, [C.c_char_p, C.POINTER(C.c_int32)], self.stat, 0)
        bind('mkdir', integer, [C.c_char_p], lambda *args: -1)
        bind('opendir', pointer, [C.c_char_p, C.c_bool], lambda *args: None, None)
        bind('readdir', C.c_bool, [pointer], lambda *args: False, False)
        bind('dirent_get_name', pointer, [pointer], lambda *args: None, None)
        bind('dirent_is_dir', C.c_bool, [pointer], lambda *args: False, False)
        bind('closedir', integer, [pointer], lambda *args: -1)

    def provide(self, data):
        if not data:
            return True
        info = C.cast(data, C.POINTER(InterfaceInfo)).contents
        if info.version > 3:
            return False
        info.version = 3
        info.interface = C.pointer(self.interface)
        return True

    def open(self, path, mode, hints):
        if mode != 1:  # No writes or update handles, even within build/.
            return None
        name = self.local_path(path)
        if not name.is_file():
            return None
        stream = name.open('rb')
        handle = self.next_handle
        self.next_handle += 1
        self.handles[handle] = (stream, name, C.create_string_buffer(path))
        self.events.append({'frame': self.frame(), 'op': 'open', 'handle': handle, 'file': name.name})
        return handle

    def close(self, handle):
        stream, name, buffer = self.handles.pop(handle)
        stream.close()
        return 0

    def read(self, handle, destination, length):
        if length > 16 * 1024 * 1024 or (length and not destination):
            return -1
        stream, name, buffer = self.handles[handle]
        offset = stream.tell()
        data = stream.read(length)
        if data:
            C.memmove(destination, data, len(data))
        self.events.append({'frame': self.frame(), 'op': 'read', 'handle': handle,
                            'file': name.name, 'offset': offset, 'bytes': len(data)})
        return len(data)

    @staticmethod
    def local_path(path):
        value = path.decode('utf-8')
        return Path(value[8:] if value.startswith('trace://') else value)

    @staticmethod
    def stat(path, size):
        name = ReadOnlyVFS.local_path(path)
        if not name.exists():
            return 0
        if size:
            size[0] = min(name.stat().st_size, 2147483647)
        return 1 | (2 if name.is_dir() else 0)

    def shutdown(self):
        for handle in list(self.handles):
            self.close(handle)
