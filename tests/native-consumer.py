"""Verify embedded R behavior and the paths of its actually loaded DLLs."""
import ctypes
import hashlib
import json
import os
from pathlib import Path
import sys
import threading

library = Path(sys.argv[1])
metadata = json.loads((library.parent.parent / 'native-library.json').read_text())
assert hashlib.sha256(library.read_bytes()).hexdigest() == metadata['librarySHA256']
if sys.argv[2] == 'ctypes':
    bridge = ctypes.CDLL(str(library))
    bridge.native_answer.argtypes = [ctypes.c_int]
    bridge.native_dll_path.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_size_t]
else:
    from cffi import FFI
    ffi = FFI()
    ffi.cdef('int native_init(void); int native_answer(int);')
    bridge = ffi.dlopen(str(library))
assert bridge.native_init() == 0
assert all(bridge.native_answer(i) == i + 42 for i in range(100))
if sys.argv[2] == 'ctypes':
    for index, name in enumerate(('jsonlite', 'xml2', 'openssl')):
        buffer = ctypes.create_string_buffer(4096)
        assert bridge.native_dll_path(index, buffer, len(buffer)) == 0
        path = Path(os.fsdecode(buffer.value)).resolve()
        assert path == Path(metadata['dlls'][name])
        assert hashlib.sha256(path.read_bytes()).hexdigest() == metadata['inputs'][str(path)]
    foreign = []
    thread = threading.Thread(target=lambda: foreign.append(bridge.native_answer(1)))
    thread.start()
    thread.join()
    assert foreign == [-1]
    assert bridge.native_answer(1) == 43
