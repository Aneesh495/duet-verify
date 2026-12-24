"""Run an approved experiment in a private, new destination. Summary only."""

from collections import defaultdict
import hashlib
import json
from pathlib import Path
import tempfile

import numpy as np
from safetensors.torch import save_file

from .corpus import ATTRIBUTES, CHANNELS, read_corpus
from .domain import require
from .experiment import calibrate, evaluate
from .quality import MIN_QUALITY
from .split import SEEDS, TARGET
from .train import fit


def strata(rows, data, models, calibration):
    """Use one attribute at a time. Suppress cells with fewer than 50 participants."""
    groups = defaultdict(list)
    for index, row in enumerate(rows):
        for attribute in ATTRIBUTES:
            if attribute in row["attributes"]:
                groups[attribute, row["attributes"][attribute]].append(index)
        for channel in CHANNELS:
            a, b = row[channel]
            label = "same" if a["device"] == b["device"] else "cross"
            groups[channel + "_device", label].append(index)
    summaries = {}
    suppressed = set()
    for (attribute, label), indices in groups.items():
        if len(indices) < 50:
            suppressed.add(attribute)
            continue
        subset = {
            channel: (images[indices], grades[indices])
            for channel, (images, grades) in data.items()
        }
        if (
            np.sum(
                np.logical_and.reduce(
                    [grades.min(axis=1) >= MIN_QUALITY for _, grades in subset.values()]
                )
            )
            < 50
        ):
            suppressed.add(attribute)
            continue
        summaries.setdefault(attribute, {})[label] = evaluate(models, subset, calibration)
    return {
        "supported": summaries,
        "suppressed_attributes": sorted(suppressed),
        "missing_attributes": sorted(set(ATTRIBUTES) - {key[0] for key in groups}),
    }


def study(path, approved_digest, destination):
    manifest, data = read_corpus(path, approved_digest)
    destination = Path(destination)
    require(not destination.exists(), "duplicate_destination")
    rows = [s for s in manifest["subjects"] if s["split"] == "test"]
    device_counts = {
        split: {
            channel: len(
                {
                    item["device"]
                    for s in manifest["subjects"]
                    if s["split"] == split
                    for item in s[channel]
                }
            )
            for channel in CHANNELS
        }
        for split in data
    }
    report = {
        "schema": 1,
        "source": "approved_research",
        "manifest_sha256": approved_digest,
        "rights": manifest["rights"],
        "device_counts": device_counts,
        "target": TARGET,
        "model_revision": hashlib.sha256(
            b"".join(path.read_bytes() for path in sorted(Path(__file__).parent.glob("*.py")))
        ).hexdigest(),
        "subjects": {k: len(v["face"][0]) for k, v in data.items()},
        "runs": [],
    }
    with tempfile.TemporaryDirectory(dir=destination.parent) as staging:
        directory = Path(staging) / "results"
        directory.mkdir(mode=0o700)
        (directory / "plan.json").write_text(json.dumps(report, indent=2))
        for seed in SEEDS:
            models, training = {}, []
            for channel in CHANNELS:
                model, log = fit(*data["train"][channel], channel, seed)
                models[channel] = model
                weights = directory / f"{channel}-{seed}.safetensors"
                save_file(model.state_dict(), weights)
                log.update(sha256=hashlib.sha256(weights.read_bytes()).hexdigest())
                training.append(log)
            fitted = calibrate(models, data["calibration"])
            metrics = evaluate(models, data["test"], fitted)
            report["runs"].append(
                {
                    "seed": seed,
                    "training": training,
                    "calibration": fitted,
                    "results": metrics,
                    "strata": strata(rows, data["test"], models, fitted),
                }
            )
        (directory / "study.json").write_text(json.dumps(report, indent=2, allow_nan=False))
        require(not destination.exists(), "duplicate_destination")
        directory.rename(destination)
    return {"outcome": "study_complete", "source": "approved_research", "runs": len(SEEDS)}
