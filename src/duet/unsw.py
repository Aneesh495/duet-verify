"""Private optical fingerprint experiment on the 2D subset of Hu and Zhou."""

import argparse
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess

import numpy as np
from PIL import Image

from .domain import Frame, Source, require
from .quality import inspect
from .single import train_study, verify_study
from .split import SEEDS, TARGET

SOURCE = "https://zenodo.org/records/10432121"
ARCHIVE_SHA = "6bae764887655e79f643d9aca925f79cd85274a011903a0031a3dd2ecb3b6560"
LICENSE_SHA = "aea6bf963555126ae728a209fd294d487c93016b249c219c772b5b700a43c366"
IMAGE_BYTES = 308278
FILTERS = ("-ssc-", "-ir!*_3_1.bmp", "-ir!*_3_2.bmp")


def plan(expanded=False):
    # The first twenty inspected participants are reserved for development.
    development = list(range(100, 120))
    remaining = sorted(set(range(1, 151)) - set(development))
    order = development + np.random.default_rng(271).permutation(remaining).tolist()
    require(len(set(order)) == 150, "subject_leakage")
    design = {
        "schema": 1,
        "source": SOURCE,
        "archive_sha256": ARCHIVE_SHA,
        "license_sha256": LICENSE_SHA,
        "license": "Hu and Zhou 2D and 3D v1.0 research only",
        "channel": "print",
        "device_count": 1,
        "device_disjoint": False,
        "device_scope": "one reported optical acquisition system, serials unknown",
        "finger": 3,
        "pair_order": [1, 2],
        "crop": [160, 80, 480, 400],
        "brightness": "floor(3*x/4)+10",
        "seeds": SEEDS,
        "target": TARGET,
        "subjects": {"train": order[:48], "calibration": order[48:99], "test": order[99:]},
        "distribution": "private_weights",
    }
    if expanded:
        design["training_fingers"] = list(range(1, 11))
    return design


def check_inputs(folder):
    archive = folder / "2D_Database.7z"
    license_path = folder / "license.pdf"
    for path, size, digest in (
        (archive, 614529117, ARCHIVE_SHA),
        (license_path, 75421, LICENSE_SHA),
    ):
        require(path.stat().st_size == size, "archive_changed")
        with path.open("rb") as stream:
            require(hashlib.file_digest(stream, "sha256").hexdigest() == digest, "archive_changed")
    return archive


def order(archive, filters, design):
    listing = subprocess.run(
        ["7zz", "l", "-slt", *filters, archive],
        timeout=30,
        check=True,
        capture_output=True,
        text=True,
    )
    keys = [
        (int(subject), int(finger), int(sample))
        for subject, finger, sample in re.findall(
            r"^Path = 2D Database/(\d+)_(\d+)_([12])\.bmp$",
            listing.stdout,
            re.MULTILINE | re.IGNORECASE,
        )
    ]
    expected = {
        (user, finger, idx)
        for split, subjects in design["subjects"].items()
        for user in subjects
        for finger in training_fingers(design, split)
        for idx in (1, 2)
    }
    require(set(keys) == expected and len(keys) == len(expected), "missing_image")
    return keys


def normalize(raw):
    with Image.open(io.BytesIO(raw), formats=["BMP"]) as image:
        require(image.size == (640, 480), "invalid_image")
        crop = np.asarray(image.crop((160, 80, 480, 400)).convert("L"), dtype=np.uint16)
    # White optical backgrounds occupy most of the original histogram. Preserve ridge
    # ordering while moving the white point into the lab's exposure range.
    pixels = (crop * 3 // 4 + 10).astype(np.uint8)
    image, quality = inspect(Frame(Source("print", "unsw-optical", "offline"), pixels))
    return image, quality.grade


def training_fingers(design, split):
    if split == "train":
        return design.get("training_fingers", [3])
    return [3]


def read_optical(folder, design):
    archive = check_inputs(folder)
    filters = list(FILTERS)
    if "training_fingers" in design:
        filters.extend(
            f"-ir!{subject}_*_{sample}.bmp"
            for subject in design["subjects"]["train"]
            for sample in (1, 2)
        )
    keys = order(archive, filters, design)
    frames = {}
    seen = set()
    # The pinned archive is solid. Extract the selected images to an in-memory
    # stream, never into the checkout. A timeout bounds decompression.
    result = subprocess.run(
        ["7zz", "x", "-so", *filters, archive], capture_output=True, timeout=180, check=True
    )
    require(len(result.stdout) == IMAGE_BYTES * len(keys), "invalid_archive")
    for index, key in enumerate(keys):
        image, grade = normalize(result.stdout[index * IMAGE_BYTES : (index + 1) * IMAGE_BYTES])
        digest = hashlib.sha256(image.tobytes()).hexdigest()
        require(digest not in seen, "sample_leakage")
        seen.add(digest)
        frames[key] = (image, grade)
    data = {}
    for split, subjects in design["subjects"].items():
        pairs = [
            [frames[subject, finger, idx] for idx in (1, 2)]
            for subject in subjects
            for finger in training_fingers(design, split)
        ]
        images = np.stack([[p[0] for p in pair] for pair in pairs])[:, :, None]
        grades = np.array([[p[1] for p in pair] for pair in pairs])
        data[split] = (images, grades)
    return data


def main():
    parser = argparse.ArgumentParser(description="Private 2D optical print study")
    parser.add_argument("action", choices=["train", "verify"])
    parser.add_argument("archives", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--expanded", action="store_true")
    options = parser.parse_args()
    design = plan(options.expanded)
    action = train_study if options.action == "train" else verify_study
    print(
        json.dumps(
            action(design, read_optical(options.archives, design), options.destination), indent=2
        )
    )


if __name__ == "__main__":
    main()
