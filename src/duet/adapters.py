"""Offline acquisition. File reads are delayed until the lab authorizes capture."""

from io import BytesIO
from pathlib import Path
import stat
import os

import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError

from .domain import Fault, Frame, Source, require

MAX_BYTES = 8 * 1024 * 1024


def read_image(path):
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, "rb") as stream:
            info = os.fstat(fd)
            require(stat.S_ISREG(info.st_mode) and 0 < info.st_size <= MAX_BYTES, "invalid_file")
            raw = stream.read(MAX_BYTES + 1)
            require(len(raw) <= MAX_BYTES, "invalid_file")
        return raw
    except OSError as error:
        raise Fault("file_unavailable") from error


def decode(raw):
    try:
        with Image.open(BytesIO(raw), formats=["PNG", "JPEG", "PPM"]) as image:
            require(max(image.size) <= 4096 and min(image.size) >= 64, "invalid_size")
            require(getattr(image, "n_frames", 1) == 1, "invalid_image")
            return np.asarray(ImageOps.exif_transpose(image).convert("L"))
    except (Image.DecompressionBombError, UnidentifiedImageError, OSError, ValueError) as error:
        raise Fault("invalid_image") from error


class Offline:
    def __init__(self, channel, device, path, rotation=0):
        self.source = Source(channel, device, "offline")
        self.path = Path(path)
        self.rotation = rotation

    def capture(self):
        return Frame(self.source, decode(read_image(self.path)), self.rotation)
