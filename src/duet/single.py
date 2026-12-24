import json
import hashlib
import tempfile
from pathlib import Path
import numpy as np
from safetensors.torch import save_file

from .calibration import fit_scores, logistic
from .domain import require
from .experiment import compare, load_weights
from .metrics import summarize
from .quality import MIN_QUALITY
from .replay import verify_metrics
from .split import SEEDS, fingerprint
from .train import fit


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


def train_study(design, data, destination):
    require(not destination.exists(), "duplicate_destination")
    channel = design["channel"]
    with tempfile.TemporaryDirectory(dir=destination.parent) as temp:
        root = Path(temp) / "private"
        root.mkdir(mode=0o700)
        (root / "split.json").write_text(json.dumps(design, indent=2))
        runs = []
        for seed in SEEDS:
            network, log = fit(*data["train"], channel, seed)
            path = root / f"{channel}-{seed}.safetensors"
            save_file(network.state_dict(), path)
            log["sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
            runs.append({"training": log, **evaluate(network, data)})
            print("fit", seed, log["steps"], "steps", flush=True)
        result = {
            "schema": 1,
            "source": design["source"],
            "channel": channel,
            "split_sha256": fingerprint(design),
            "subjects": {key: len(value) for key, value in design["subjects"].items()},
            "device_count": design["device_count"],
            "device_disjoint": False,
            "runs": runs,
            "pixel_baseline": evaluate(None, data),
        }
        if "training_fingers" in design:
            result["train_finger_pairs"] = len(data["train"][0])
        (root / "report.json").write_text(json.dumps(result, indent=2, allow_nan=False))
        require(not destination.exists(), "duplicate_destination")
        root.rename(destination)
    return result


def verify_study(design, data, destination):
    channel = design["channel"]
    require(
        json.loads((destination / "split.json").read_text()) == json.loads(json.dumps(design)),
        "split_changed",
    )
    result = json.loads((destination / "report.json").read_text())
    require(
        result["split_sha256"] == fingerprint(design)
        and result["source"] == design["source"]
        and result["channel"] == channel
        and result["subjects"] == {name: len(ids) for name, ids in design["subjects"].items()}
        and result.get("train_finger_pairs", len(data["train"][0])) == len(data["train"][0])
        and result["device_count"] == design["device_count"]
        and result["device_disjoint"] is False,
        "invalid_provenance",
    )
    require([row["training"]["seed"] for row in result["runs"]] == list(SEEDS), "missing_seed")
    for row in result["runs"]:
        log = row["training"]
        require(log["steps"] == 360 and log["channel"] == channel, "invalid_training")
        network = load_weights(destination / f"{channel}-{log['seed']}.safetensors", log["sha256"])
        actual = evaluate(network, data)
        require(
            actual["calibration"] == row["calibration"] and actual["test"] == row["test"],
            "replay_mismatch",
        )
    require(evaluate(None, data) == result["pixel_baseline"], "replay_mismatch")
    return {
        "outcome": "verified",
        "seeds": len(SEEDS),
        "source": design["source"],
        "channel": channel,
    }
