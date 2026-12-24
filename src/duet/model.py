"""The packaged model is bound to its training record, split and calibration."""

import hashlib
import json
from pathlib import Path

import torch

from .calibration import decide
from .domain import require
from .experiment import CHANNELS, load_weights
from .split import SEEDS, fingerprint, freeze

ASSETS = Path(__file__).with_name("assets")
REPORT_HASH = "fa97476ed50d1ff1fcd3dc53a46af64fbfeae0ef906f8e625c5e114af98defd0"


def report():
    content = (ASSETS / "experiment.json").read_bytes()
    require(hashlib.sha256(content).hexdigest() == REPORT_HASH, "lineage_changed")
    data = json.loads(content)
    require(data["plan"] == freeze() and data["source"] == "synthetic", "split_changed")
    return data


class GeometryModel:
    def __init__(self, seed=17):
        require(seed in SEEDS, "invalid_seed")
        torch.set_num_threads(2)
        data = report()
        self.name = f"geometry-v1:{seed}:{REPORT_HASH}"
        self.calibration = next(row["calibration"] for row in data["runs"] if row["seed"] == seed)
        self.models = {}
        for name in CHANNELS:
            fit = next(
                row for row in data["training"] if row["channel"] == name and row["seed"] == seed
            )
            require(fit["split"] == fingerprint(freeze()), "split_changed")
            self.models[name] = load_weights(ASSETS / f"{name}-{seed}.safetensors", fit["sha256"])

    @torch.inference_mode()
    def encode(self, channel, pixels):
        features = self.models[channel](torch.from_numpy(pixels)[None, None])[0]
        require(
            torch.isfinite(features).all().item() and abs(features.norm().item() - 1) < 1e-5,
            "encoder_failure",
        )
        return features.tolist()

    def decide(self, scores, qualities):
        return decide(scores, qualities, self.calibration)
