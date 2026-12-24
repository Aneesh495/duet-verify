"""Fit calibration once, then compare all modes on exactly the same paired trials."""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from safetensors.torch import load_file
import torch

from .calibration import fit_scores, fuse, logistic
from .domain import require
from .metrics import summarize
from .net import Encoder
from .quality import MIN_QUALITY
from .split import CONDITIONS, PARTITIONS, SEEDS, fingerprint, freeze, samples

CHANNELS = ("face", "print")


def load_weights(path, digest):
    require(
        path.stat().st_size < 2_000_000 and hashlib.sha256(path.read_bytes()).hexdigest() == digest,
        "weights_changed",
    )
    model = Encoder()
    model.load_state_dict(load_file(path))
    return model.eval()


@torch.inference_mode()
def compare(model, data):
    images, quality = data
    parts = torch.from_numpy(images).flatten(0, 1).split(64)
    features = torch.cat([model(part) for part in parts]).reshape(len(images), 2, -1)
    score = (features[:, 0] @ features[:, 1].T).double().numpy()
    grade = np.minimum(quality[:, 0, None], quality[None, :, 1])
    return score, grade


def score_pairs(models, data):
    pairs = {name: compare(models[name], data[name]) for name in CHANNELS}
    scores = {name: pair[0] for name, pair in pairs.items()}
    grades = {name: pair[1] for name, pair in pairs.items()}
    valid = (grades["face"] >= MIN_QUALITY) & (grades["print"] >= MIN_QUALITY)
    return scores, grades, valid


def calibrate(models, data):
    scores, grades, valid = score_pairs(models, data)
    fitted = {name: fit_scores(scores[name], valid) for name in CHANNELS}
    probabilities = {name: logistic(scores[name], fitted[name]) for name in CHANNELS}
    fused = fuse(probabilities, np_weights(grades))
    fitted["both"] = fit_scores(fused, valid)
    return fitted


def np_weights(grades):
    # Invalid cells are excluded before fitting or counting. Avoid 0/0 in those cells.
    return {name: np.maximum(quality, 1e-6) for name, quality in grades.items()}


def evaluate(models, data, fitted):
    scores, grades, valid = score_pairs(models, data)
    probabilities = {name: logistic(scores[name], fitted[name]) for name in CHANNELS}
    probabilities["both"] = logistic(fuse(probabilities, np_weights(grades)), fitted["both"])
    return {
        mode: summarize(values, valid, fitted[mode]["threshold"])
        for mode, values in probabilities.items()
    }


def prepare(part, condition="normal", same_device=False):
    return {name: samples(name, part, condition, same_device) for name in CHANNELS}


def run(folder):
    torch.set_num_threads(4)
    plan = freeze()
    require(json.loads((folder / "split.json").read_text()) == plan, "split_changed")
    training = json.loads((folder / "training.json").read_text())
    require(len(training) == 6, "missing_fit")
    fits = {(row["channel"], row["seed"]): row for row in training}
    calibration = prepare(PARTITIONS["calibration"])
    runs = []
    for seed in SEEDS:
        models = {}
        for name in CHANNELS:
            item = fits[name, seed]
            require(item["split"] == fingerprint(plan), "split_changed")
            models[name] = load_weights(folder / f"{name}-{seed}.safetensors", item["sha256"])
        fitted = calibrate(models, calibration)
        runs.append({"seed": seed, "calibration": fitted, "results": {}})
    for condition in (*CONDITIONS, "same_device"):
        data = prepare(
            PARTITIONS["test"],
            "normal" if condition == "same_device" else condition,
            same_device=condition == "same_device",
        )
        for run in runs:
            seed = run["seed"]
            models = {
                name: load_weights(
                    folder / f"{name}-{seed}.safetensors", fits[name, seed]["sha256"]
                )
                for name in CHANNELS
            }
            run["results"][condition] = evaluate(models, data, run["calibration"])
            print(
                seed,
                condition,
                {name: round(row["tar"], 3) for name, row in run["results"][condition].items()},
                flush=True,
            )
    result = {"schema": 1, "source": "synthetic", "plan": plan, "training": training, "runs": runs}
    (folder / "experiment.json").write_text(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    run(parser.parse_args().directory)
