"""Bounded scratch training. No reads from the operator vault."""

import argparse
import hashlib
import json
from pathlib import Path
import time

import numpy as np
import torch
from safetensors.torch import save_file

from .domain import require
from .net import Encoder, paired_loss
from .quality import MIN_QUALITY
from .split import PARTITIONS, SEEDS, fingerprint, freeze, samples

BATCH = 32
STEPS = 360


def fit(images, grades, channel, seed, steps=STEPS):
    require(1 <= steps <= 4000, "invalid_steps")
    require(
        len(images) == len(grades)
        and images.shape[1:] == (2, 1, 64, 64)
        and grades.shape == (len(images), 2),
        "invalid_batch",
    )
    valid = np.flatnonzero(grades.min(axis=1) >= MIN_QUALITY)
    require(len(valid) >= BATCH, "insufficient_pairs")
    actual_seed = seed + (10000 if channel == "print" else 0)
    torch.manual_seed(actual_seed)
    torch.set_num_threads(4)
    torch.use_deterministic_algorithms(True)
    model = Encoder()
    initial = hashlib.sha256(b"".join(t.numpy().tobytes() for t in model.state_dict().values()))
    optimizer = torch.optim.AdamW(model.parameters(), lr=0.002, weight_decay=0.01)
    rng = np.random.default_rng(actual_seed)
    data = torch.from_numpy(images)
    losses = []
    for _ in range(steps):
        indices = rng.choice(valid, BATCH, replace=False)
        batch = data[indices].flatten(0, 1)
        embeddings = model(batch)
        loss = paired_loss(embeddings[::2], embeddings[1::2])
        require(torch.isfinite(loss).item(), "training_diverged")
        optimizer.zero_grad(set_to_none=True)
        loss.backward()
        optimizer.step()
        losses.append(loss.item())
    return model.eval(), {
        "channel": channel,
        "seed": seed,
        "initialization_seed": actual_seed,
        "initial_sha256": initial.hexdigest(),
        "optimizer": "AdamW",
        "batch_pairs": BATCH,
        "steps": int(optimizer.state[model.head.weight]["step"].item()),
        "first_loss": losses[0],
        "last_loss": losses[-1],
        "eligible_subjects": len(valid),
        "rejected_subjects": len(images) - len(valid),
    }


def train(destination):
    plan = freeze()
    destination.mkdir(mode=0o700, parents=True, exist_ok=False)
    (destination / "split.json").write_text(json.dumps(plan, indent=2))
    trained = []
    for channel in ("face", "print"):
        images, grades = samples(channel, PARTITIONS["train"])
        for seed in SEEDS:
            started = time.monotonic()
            model, log = fit(images, grades, channel, seed)
            path = destination / f"{channel}-{seed}.safetensors"
            save_file(model.state_dict(), path)
            log.update(
                weights=path.name,
                split=fingerprint(plan),
                sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                elapsed_seconds=round(time.monotonic() - started, 3),
            )
            trained.append(log)
            print(json.dumps(log), flush=True)
            (destination / "training.json").write_text(json.dumps(trained, indent=2))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("destination", type=Path)
    train(parser.parse_args().destination)


if __name__ == "__main__":
    main()
