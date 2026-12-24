"""Research-only FEI face experiment. No access to enrollment records."""

import argparse
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

import numpy as np

from .adapters import decode
from .domain import Frame, Source, require
from .quality import inspect
from .split import SEEDS, TARGET
from .single import train_study, verify_study

SOURCE = "https://fei.edu.br/~cet/facedatabase.html"
ARCHIVES = {
    "frontalimages_manuallyaligned_part1.zip": "d0891640e52a3269eb065c398a2bf1577b60fe8f2342915c4ae3ce10ee5187c1",
    "frontalimages_manuallyaligned_part2.zip": "b3f8c9c170d5a31bb04ac790ede5dbaafbef7a780077cdcf6e10ebddd22fd57c",
}


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def plan():
    order = np.random.default_rng(271).permutation(np.arange(1, 201)).tolist()
    partition = {"train": order[:96], "calibration": order[96:148], "test": order[148:]}
    require(len(set(order)) == 200, "subject_leakage")
    return {
        "schema": 1,
        "source": SOURCE,
        "license": "FEI research only",
        "archives": ARCHIVES,
        "subjects": partition,
        "device_count": None,
        "device_disjoint": False,
        "seeds": SEEDS,
        "target": TARGET,
        "channel": "face",
        "pair_order": ["a", "b"],
        "distribution": "private_weights",
    }


def read_aligned(folder):
    frames = {}
    hashes = set()
    expected = {f"{subject}{letter}.jpg" for subject in range(1, 201) for letter in "ab"}
    for name, sha in ARCHIVES.items():
        file = folder / name
        require(file.stat().st_size < 12_000_000 and digest(file) == sha, "archive_changed")
        with ZipFile(file) as archive:
            require(len(archive.infolist()) == 200, "invalid_archive")
            for item in archive.infolist():
                require(
                    item.filename in expected
                    and item.filename not in frames
                    and 0 < item.file_size < 1_000_000,
                    "invalid_archive",
                )
                pixels = decode(archive.read(item))
                require(pixels.shape == (360, 260), "invalid_image")
                image, quality = inspect(Frame(Source("face", "fei-aligned", "offline"), pixels))
                key = hashlib.sha256(image.tobytes()).hexdigest()
                require(key not in hashes, "sample_leakage")
                hashes.add(key)
                frames[item.filename] = (image, quality.grade)
    require(set(frames) == expected, "missing_image")
    return {name: paired(frames, ids) for name, ids in plan()["subjects"].items()}


def paired(frames, subjects):
    pairs = [[frames[f"{subject}{letter}.jpg"] for letter in "ab"] for subject in subjects]
    images = np.stack([[p[0] for p in pair] for pair in pairs])[:, :, None]
    grades = np.array([[p[1] for p in pair] for pair in pairs])
    return images, grades


def main():
    parser = argparse.ArgumentParser(description="FEI private aligned face study")
    parser.add_argument("action", choices=["train", "verify"])
    parser.add_argument("archives", type=Path)
    parser.add_argument("destination", type=Path)
    options = parser.parse_args()
    action = train_study if options.action == "train" else verify_study
    print(json.dumps(action(plan(), read_aligned(options.archives), options.destination), indent=2))


if __name__ == "__main__":
    main()
