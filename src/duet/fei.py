"""Research-only FEI face experiment. No access to enrollment records."""

import argparse
import hashlib
import json
from pathlib import Path
import tempfile
from zipfile import ZipFile

import numpy as np
from safetensors.torch import save_file

from .adapters import decode
from .calibration import fit_scores, logistic
from .domain import Frame, Source, require
from .experiment import compare, load_weights
from .metrics import summarize
from .quality import MIN_QUALITY, inspect
from .replay import verify_metrics
from .split import SEEDS, TARGET, fingerprint
from .train import fit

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


def similarities(model, data):
    if model is not None:
        scores, grades = compare(model, data)
    else:
        images, quality = data
        vectors = images.reshape(len(images), 2, -1).astype("float64")
        vectors /= np.linalg.norm(vectors, axis=2, keepdims=True)
        scores = vectors[:, 0] @ vectors[:, 1].T
        grades = np.minimum(quality[:, 0, None], quality[None, :, 1])
    return scores, grades >= MIN_QUALITY


def evaluate(model, data):
    scores, valid = similarities(model, data["calibration"])
    calibration = fit_scores(scores, valid)
    test, eligible = similarities(model, data["test"])
    probabilities = logistic(test, calibration)
    metrics = summarize(probabilities, eligible, calibration["threshold"])
    verify_metrics(metrics, probabilities, eligible, calibration["threshold"])
    return {"calibration": calibration, "test": metrics}


def train(folder, destination):
    require(not destination.exists(), "duplicate_destination")
    design = plan()
    data = read_aligned(folder)
    with tempfile.TemporaryDirectory(dir=destination.parent) as temp:
        root = Path(temp) / "private"
        root.mkdir(mode=0o700)
        (root / "split.json").write_text(json.dumps(design, indent=2))
        runs = []
        for seed in SEEDS:
            network, log = fit(*data["train"], "face", seed)
            path = root / f"face-{seed}.safetensors"
            save_file(network.state_dict(), path)
            log["sha256"] = digest(path)
            runs.append({"training": log, **evaluate(network, data)})
            print("fit", seed, log["steps"], "steps", flush=True)
        result = {
            "schema": 1,
            "source": SOURCE,
            "channel": "face",
            "split_sha256": fingerprint(design),
            "subjects": {key: len(value[0]) for key, value in data.items()},
            "device_count": None,
            "device_disjoint": False,
            "runs": runs,
            "pixel_baseline": evaluate(None, data),
        }
        (root / "report.json").write_text(json.dumps(result, indent=2, allow_nan=False))
        require(not destination.exists(), "duplicate_destination")
        root.rename(destination)
    return result


def verify(folder, destination):
    require(
        json.loads((destination / "split.json").read_text()) == json.loads(json.dumps(plan())),
        "split_changed",
    )
    data = read_aligned(folder)
    result = json.loads((destination / "report.json").read_text())
    require(
        result["split_sha256"] == fingerprint(plan())
        and result["source"] == SOURCE
        and result["device_count"] is None
        and result["device_disjoint"] is False,
        "invalid_provenance",
    )
    require([row["training"]["seed"] for row in result["runs"]] == list(SEEDS), "missing_seed")
    for row in result["runs"]:
        log = row["training"]
        require(log["steps"] == 360 and log["channel"] == "face", "invalid_training")
        network = load_weights(destination / f"face-{log['seed']}.safetensors", log["sha256"])
        actual = evaluate(network, data)
        require(
            actual["calibration"] == row["calibration"] and actual["test"] == row["test"],
            "replay_mismatch",
        )
    require(evaluate(None, data) == result["pixel_baseline"], "replay_mismatch")
    return {"outcome": "verified", "seeds": len(SEEDS), "source": SOURCE, "channel": "face"}


def main():
    parser = argparse.ArgumentParser(description="FEI private aligned face study")
    parser.add_argument("action", choices=["train", "verify"])
    parser.add_argument("archives", type=Path)
    parser.add_argument("destination", type=Path)
    options = parser.parse_args()
    action = train if options.action == "train" else verify
    print(json.dumps(action(options.archives, options.destination), indent=2))


if __name__ == "__main__":
    main()
