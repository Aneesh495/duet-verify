"""Inert one-frame camera diagnostic. No profile or image file is created."""

from .domain import require
from .live import Live
from .model import GeometryModel
from .quality import MIN_QUALITY, inspect


def diagnose(identifier, inert_target):
    require(inert_target is True, "inert_target_required")
    frame = Live("face", identifier).capture()
    pixels, quality = inspect(frame)
    accepted = quality.grade >= MIN_QUALITY
    if accepted:
        vector = GeometryModel().encode("face", pixels)
        require(len(vector) == 64, "encoder_failure")
    height, width = frame.pixels.shape
    return {
        "schema": 1,
        "source": "live",
        "channel": "face",
        "frames": 1,
        "height": height,
        "width": width,
        "outcome": "sampled",
        "quality": quality.grade,
        "reason": quality.reason,
        "encoded": accepted,
        "raw_retention": False,
        "profile_created": False,
    }
