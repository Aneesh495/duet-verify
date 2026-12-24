"""Isolated libfprint 2 imaging adapter. The child only returns one grayscale frame."""

import ctypes as ct
import hashlib
import json
import struct
import sys

from .domain import require

P = ct.c_void_p
FP_DEVICE_FEATURE_CAPTURE = 1 << 0


class PointerArray(ct.Structure):
    _fields_ = [("pdata", ct.POINTER(P)), ("length", ct.c_uint)]


def bind(lib, name, result, *args):
    func = getattr(lib, name)
    func.restype, func.argtypes = result, args
    return func


def run(selected=None):
    lib = ct.CDLL("libfprint-2.so.2")
    obj = ct.CDLL("libgobject-2.0.so.0")
    release = bind(obj, "g_object_unref", None, P)
    context = bind(lib, "fp_context_new", P)()
    require(context, "reader_unavailable")
    try:
        array = bind(lib, "fp_context_get_devices", ct.POINTER(PointerArray), P)(context).contents
        require(array.length <= 32, "too_many_devices")
        devices = {}
        for index in range(array.length):
            device = array.pdata[index]
            if not bind(lib, "fp_device_has_feature", ct.c_int, P, ct.c_uint)(
                device, FP_DEVICE_FEATURE_CAPTURE
            ):
                continue
            driver = bind(lib, "fp_device_get_driver", ct.c_char_p, P)(device)
            identifier = bind(lib, "fp_device_get_device_id", ct.c_char_p, P)(device)
            name = bind(lib, "fp_device_get_name", ct.c_char_p, P)(device)
            require(driver and identifier and name, "invalid_device")
            key = hashlib.sha256(driver + b":" + identifier).hexdigest()
            require(key not in devices, "ambiguous_device")
            devices[key] = (device, name.decode("utf-8")[:120])
        if selected is None:
            print(json.dumps({key: name for key, (_, name) in devices.items()}))
            return
        require(selected in devices, "device_changed")
        device = devices[selected][0]
        open_device = bind(lib, "fp_device_open_sync", ct.c_int, P, P, P)
        close_device = bind(lib, "fp_device_close_sync", ct.c_int, P, P, P)
        require(open_device(device, None, None), "reader_unavailable")
        try:
            capture = bind(lib, "fp_device_capture_sync", P, P, ct.c_int, P, P)
            image = capture(device, 1, None, None)
            require(image, "capture_failed")
            try:
                width = bind(lib, "fp_image_get_width", ct.c_int, P)(image)
                height = bind(lib, "fp_image_get_height", ct.c_int, P)(image)
                size = ct.c_size_t()
                data = bind(lib, "fp_image_get_data", P, P, ct.POINTER(ct.c_size_t))(
                    image, ct.byref(size)
                )
                require(
                    data
                    and 64 <= min(width, height) <= max(width, height) <= 4096
                    and size.value == width * height,
                    "invalid_image",
                )
                frame = struct.pack(">II", width, height) + ct.string_at(data, size.value)
            finally:
                release(image)
        finally:
            require(close_device(device, None, None), "reader_close_failed")
        sys.stdout.buffer.write(frame)
    finally:
        release(context)


if __name__ == "__main__":
    run(*sys.argv[1:])
