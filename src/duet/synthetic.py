"""Inert geometry. The two channels share a subject index, never pixels."""

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from .domain import Frame, Source, require

SIZE = 96


def portrait(rng):
    image = Image.new("L", (SIZE, SIZE), 56)
    draw = ImageDraw.Draw(image)
    width, height = rng.integers([30, 35], [42, 45])
    tone = int(rng.integers(135, 214))
    draw.ellipse((48 - width, 48 - height, 48 + width, 48 + height), fill=tone, outline=92, width=2)
    spacing, eye, level = rng.integers([11, 3, 30], [23, 8, 45])
    for x in (48 - spacing, 48 + spacing):
        draw.ellipse((x - eye, level - 4, x + eye, level + 4), fill=238)
        draw.ellipse((x - 3, level - 3, x + 3, level + 3), fill=33)
        draw.line((x - eye, level - 9, x + eye, level - 7), fill=64, width=2)
    nose = int(rng.integers(4, 10))
    draw.line((48, level + 6, 48 - nose, 56, 48 + nose, 56), fill=74, width=2)
    mouth, curve = rng.integers([9, 2], [22, 12])
    draw.arc((48 - mouth, 65 - curve, 48 + mouth, 65 + curve), 0, 180, fill=55, width=3)
    for x, y in rng.integers([25, 47], [72, 62], size=(6, 2)):
        draw.ellipse((x, y, x + 2, y + 2), fill=90)
    return image


def ridges(rng):
    y, x = np.mgrid[-1 : 1 : complex(SIZE), -1 : 1 : complex(SIZE)]
    angle = rng.uniform(-1.2, 1.2)
    u = np.cos(angle) * x + np.sin(angle) * y
    v = -np.sin(angle) * x + np.cos(angle) * y
    u += rng.uniform(-0.4, 0.4)
    v += rng.uniform(-0.4, 0.4)
    field = u + rng.uniform(-0.7, 0.7) * v**2 + rng.uniform(-0.3, 0.3) * u * v
    field += rng.uniform(0.02, 0.14) * np.sin(rng.uniform(2, 6) * u + v)
    wave = np.cos(rng.uniform(28, 47) * field)
    contrast = np.clip(1.6 - (x * x + y * y), 0, 1)
    return Image.fromarray((145 + 85 * contrast * wave).astype("uint8"))


def generate(channel, subject, sample, device=0, condition="normal"):
    require(channel in ("face", "print"), "invalid_channel")
    require(
        all(type(v) is int and 0 <= v < 2**31 for v in (subject, sample, device)), "invalid_fixture"
    )
    require(condition in ("normal", "dim", "occlusion", "blur", "blank"), "invalid_condition")
    channel_id = int(channel == "print")
    identity = np.random.default_rng([701, subject, channel_id])
    noise = np.random.default_rng([900, subject, sample, device, channel_id])
    image = (portrait if channel == "face" else ridges)(identity)
    dx, dy = noise.integers(-2, 3, size=2)
    image = image.rotate(
        float(noise.uniform(-3, 3)),
        Image.Resampling.BILINEAR,
        translate=(int(dx), int(dy)),
        fillcolor=70 if channel == "face" else 145,
    )
    if condition == "blur":
        image = image.filter(ImageFilter.GaussianBlur(6))
    pixels = np.asarray(image, dtype=np.float32)
    pixels += noise.normal(0, 2 + device % 3, pixels.shape) + (device % 5 - 2) * 3
    if condition == "dim":
        pixels *= 0.65
    if condition == "occlusion":
        pixels[32:48, 16:80] = 70
    if condition == "blank":
        pixels[:] = 128
    source = Source(channel, f"geometry-{device}", "synthetic")
    return Frame(source, np.clip(pixels, 0, 255).astype("uint8"))


class Geometry:
    def __init__(self, channel, subject, sample, device=0, condition="normal"):
        self.source = Source(channel, f"geometry-{device}", "synthetic")
        self.args = (channel, subject, sample, device, condition)

    def capture(self):
        return generate(*self.args)
