"""Quality proxies for pre-framed images. A low score stops encoding."""

from dataclasses import dataclass

import numpy as np
from PIL import Image

from .domain import Frame, require

SIZE = 64
MIN_QUALITY = 0.45


@dataclass(frozen=True)
class Quality:
    grade: float
    reason: str
    brightness: float
    contrast: float
    sharpness: float
    coverage: float
    noise: float
    pressure: float | None


def inspect(frame: Frame):
    frame.source.check()
    pixels = frame.pixels
    require(
        isinstance(pixels, np.ndarray) and pixels.dtype == np.uint8 and pixels.ndim == 2,
        "invalid_pixels",
    )
    height, width = pixels.shape
    require(64 <= min(height, width) and max(height, width) <= 4096, "invalid_size")
    require(type(frame.rotation) is int and frame.rotation in (0, 90, 180, 270), "invalid_rotation")
    pressure = frame.pressure
    if pressure is not None:
        require(
            frame.source.channel == "print"
            and type(pressure) in (float, int)
            and 0 <= pressure <= 1,
            "invalid_pressure",
        )
    pixels = np.rot90(pixels, frame.rotation // 90)
    side = min(height, width)
    y, x = ((length - side) // 2 for length in pixels.shape)
    crop = pixels[y : y + side, x : x + side]
    image = Image.fromarray(crop).resize((SIZE, SIZE), Image.Resampling.LANCZOS)
    a = np.asarray(image, dtype=np.float32)
    brightness = float(a.mean())
    contrast = float(a.std())
    inner = a[1:-1, 1:-1]
    laplace = 4 * inner - a[:-2, 1:-1] - a[2:, 1:-1] - a[1:-1, :-2] - a[1:-1, 2:]
    sharpness = float(np.sqrt(np.mean(laplace**2)))
    noise = float(np.median(np.abs(laplace)))
    blocks = a.reshape(8, 8, 8, 8).std(axis=(1, 3))
    coverage = float(np.mean(blocks[1:-1, 1:-1] > 8))
    clipped = float(np.mean((a < 5) | (a > 250)))
    center = float(a[16:48, 16:48].std())
    checks = [
        (max(height, width) <= side * 2, "crop"),
        (40 <= brightness <= 218 and clipped < 0.22, "exposure"),
        (contrast >= 18, "contrast"),
        (center >= 12 and coverage >= 0.22, "coverage"),
        (sharpness >= 10, "blur"),
        (noise < (92 if frame.source.channel == "print" else 44), "noise"),
        (pressure is None or 0.12 <= pressure <= 0.90, "pressure"),
    ]
    reason = next((code for valid, code in checks if not valid), "ok")
    grade = min(1.0, contrast / 42, sharpness / 22, coverage / 0.48) if reason == "ok" else 0.0
    if grade < MIN_QUALITY and reason == "ok":
        reason = "quality"
    quality = Quality(grade, reason, brightness, contrast, sharpness, coverage, noise, pressure)
    return (a - brightness) / max(contrast, 1), quality
