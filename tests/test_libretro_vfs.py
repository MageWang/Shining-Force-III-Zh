"""Exercise the native callback boundary with synthetic files only."""
import ctypes as C
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from sf3patch.libretro_vfs import InterfaceInfo, ReadOnlyVFS


class ReadOnlyVFSTests(unittest.TestCase):
    def test_native_read_seek_stat_and_mutation_rejection(self):
        with tempfile.TemporaryDirectory() as directory, ReadOnlyVFS(lambda: 42) as vfs:
            path = Path(directory) / 'fixture.dat'
            path.write_bytes(b'0123456789')
            info = InterfaceInfo(3, None)
            self.assertTrue(vfs.provide(C.addressof(info)))
            self.assertEqual(info.version, 3)
            interface = info.interface.contents
            open_file = C.CFUNCTYPE(C.c_void_p, C.c_char_p, C.c_uint, C.c_uint)(interface.open)
            read_file = C.CFUNCTYPE(C.c_int64, C.c_void_p, C.c_void_p, C.c_uint64)(interface.read)
            seek_file = C.CFUNCTYPE(C.c_int64, C.c_void_p, C.c_int64, C.c_int)(interface.seek)
            get_path = C.CFUNCTYPE(C.c_void_p, C.c_void_p)(interface.get_path)
            write_file = C.CFUNCTYPE(C.c_int64, C.c_void_p, C.c_void_p, C.c_uint64)(interface.write)
            stat_file = C.CFUNCTYPE(C.c_int, C.c_char_p, C.POINTER(C.c_int32))(interface.stat)
            handle = open_file(str(path).encode(), 1, 0)
            self.assertTrue(handle)
            self.assertEqual(C.string_at(get_path(handle)), str(path).encode())
            self.assertEqual(seek_file(handle, 3, 0), 3)
            buffer = C.create_string_buffer(4)
            self.assertEqual(read_file(handle, buffer, 4), 4)
            self.assertEqual(buffer.raw, b'3456')
            self.assertEqual(write_file(handle, buffer, 4), -1)
            self.assertIsNone(open_file(str(path).encode(), 3, 0))
            missing = Path(directory) / 'not-created.dat'
            self.assertIsNone(open_file(str(missing).encode(), 2, 0))
            self.assertFalse(missing.exists())
            size = C.c_int32()
            self.assertEqual(stat_file(str(path).encode(), C.byref(size)), 1)
            self.assertEqual(size.value, 10)
            self.assertEqual(path.read_bytes(), b'0123456789')
            self.assertEqual(vfs.events[-1]['frame'], 42)
            self.assertEqual(vfs.events[-1]['offset'], 3)
            self.assertFalse(vfs.errors)
            future_info = InterfaceInfo(4, None)
            self.assertFalse(vfs.provide(C.addressof(future_info)))
            vfs.shutdown()
            self.assertFalse(vfs.handles)


if __name__ == '__main__':
    unittest.main()
