"""A frozen paired experimental design. Device numbers are simulator parameters."""

from dataclasses import asdict, dataclass
import hashlib
import json

import numpy as np

from .domain import require
from .quality import inspect
from .synthetic import generate


@dataclass(frozen=True)
class Partition:
    start: int
    stop: int
    devices: tuple[int, int]

    @property
    def subjects(self):
        return range(self.start, self.stop)


PARTITIONS = {
    "train": Partition(1000, 1768, (0, 1)),
    "calibration": Partition(2000, 2128, (2, 3)),
    "test": Partition(3000, 3192, (4, 5)),
}
SEEDS = (17, 67, 149)
CONDITIONS = ("normal", "dim", "occlusion")
TARGET = 0.01


def freeze():
    subjects, devices = set(), set()
    for part in PARTITIONS.values():
        require(not subjects.intersection(part.subjects), "subject_leakage")
        require(
            len(set(part.devices)) == 2 and not devices.intersection(part.devices), "device_leakage"
        )
        subjects.update(part.subjects)
        devices.update(part.devices)
    plan = {
        "schema": 1,
        "partitions": {k: asdict(v) for k, v in PARTITIONS.items()},
        "conditions": CONDITIONS,
        "target": TARGET,
        "seeds": SEEDS,
        "generator": "geometry-v1",
        "license": "original synthetic shapes",
    }
    return json.loads(json.dumps(plan))


def fingerprint(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, allow_nan=False).encode()).hexdigest()


def samples(channel, part, condition="normal", same_device=False):
    images, grades = [], []
    for subject in part.subjects:
        for index, device in enumerate(part.devices):
            frame = generate(
                channel,
                subject,
                index,
                part.devices[0] if same_device else device,
                condition if index else "normal",
            )
            image, quality = inspect(frame)
            images.append(image)
            grades.append(quality.grade)
    return np.stack(images).reshape(-1, 2, 1, 64, 64), np.array(grades).reshape(-1, 2)
