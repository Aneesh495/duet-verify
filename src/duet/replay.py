"""Independent evidence calculations. No calls to Lab, Encoder, decide or summarize."""

import math
import hashlib

import numpy as np
from safetensors.torch import load_file
import torch
from torch.nn import functional as F

from .domain import require
from .model import ASSETS, REPORT_HASH, report
from .quality import inspect
from .split import PARTITIONS, SEEDS, fingerprint, freeze, samples
from .synthetic import generate


def close(value, expected, tolerance=1e-5):
    require(
        type(value) in (float, int) and math.isclose(value, expected, abs_tol=tolerance),
        "replay_mismatch",
    )


def coefficients(channel, seed):
    path = ASSETS / f"{channel}-{seed}.safetensors"
    fit = next(
        row for row in report()["training"] if row["channel"] == channel and row["seed"] == seed
    )
    require(hashlib.sha256(path.read_bytes()).hexdigest() == fit["sha256"], "weights_changed")
    return load_file(path)


@torch.inference_mode()
def forward(images, state):
    encoded = []
    for x in torch.from_numpy(images).split(64):
        for i in (0, 3, 6, 9):
            conv = state[f"features.{i}.weight"]
            x = F.conv2d(x, conv, stride=2, padding=conv.shape[-1] // 2)
            prefix = f"features.{i + 1}."
            x = F.batch_norm(
                x,
                state[prefix + "running_mean"],
                state[prefix + "running_var"],
                state[prefix + "weight"],
                state[prefix + "bias"],
            )
            x = x * torch.sigmoid(x)
        x = x.flatten(1) @ state["head.weight"].T + state["head.bias"]
        encoded.append(x.numpy())
    vectors = np.concatenate(encoded, axis=0).astype("float64")
    return vectors / np.linalg.norm(vectors, axis=1, keepdims=True)


def probability(raw, params):
    return 1 / (1 + np.exp(np.clip(-params["intercept"] - params["slope"] * raw, -35, 35)))


def trace_check(trace):
    require(
        set(trace) == {"schema", "model", "steps", "remaining_keys", "source"}
        and trace["schema"] == 1
        and trace["source"] == "synthetic",
        "invalid_trace",
    )
    require(trace["model"] == "geometry-v1:17:" + REPORT_HASH, "lineage_changed")
    require(trace["remaining_keys"] == 0, "key_not_retired")
    steps = trace["steps"]
    require(
        [row["outcome"] for row in steps]
        == ["enrolled", "match", "abstain", "abstain", "erased", "unknown_claim"],
        "invalid_sequence",
    )
    require(steps[0]["expires"] == 1800086400, "invalid_expiry")
    require(steps[4:] == [{"outcome": "erased"}, {"outcome": "unknown_claim"}], "invalid_erasure")
    require(
        steps[2]["reason"] == "low_quality"
        and steps[3]["reason"] == "missing_modality"
        and steps[3]["quality"] == {},
        "invalid_abstention",
    )
    require(
        set(steps[2]["quality"]) == {"face"}
        and steps[2]["quality"]["face"]["contrast"] == 0
        and steps[2]["quality"]["face"]["grade"] == 0,
        "invalid_quality",
    )
    require(
        all(set(row) == {"outcome", "reason", "mode", "quality"} for row in steps[2:4]),
        "invalid_abstention",
    )
    require(
        set(steps[0]) == {"outcome", "quality", "expires"}
        and set(steps[1])
        == {
            "outcome",
            "quality",
            "mode",
            "score",
            "threshold",
            "weights",
            "calibrated",
            "similarities",
        },
        "invalid_trace",
    )
    require(all(row["mode"] == "both" for row in steps[1:4]), "invalid_scope")
    fit = report()["runs"][0]["calibration"]
    values, weights = [], []
    for channel in ("face", "print"):
        samples = [inspect(generate(channel, 17, idx)) for idx in (0, 1)]
        for idx, (_, quality) in enumerate(samples):
            summary = steps[idx]["quality"][channel]
            require(summary == vars(quality) and quality.grade >= 0.45, "invalid_quality")
        images = np.stack([a for a, _ in samples])[:, None]
        vectors = forward(images, coefficients(channel, 17))
        cosine = vectors[0] @ vectors[1]
        close(steps[1]["similarities"][channel], cosine)
        calibrated = probability(cosine, fit[channel])
        close(steps[1]["calibrated"][channel], calibrated)
        weight = min(q.grade for _, q in samples)
        close(steps[1]["weights"][channel], weight)
        values.append(calibrated)
        weights.append(weight)
    score = probability(np.average(values, weights=weights), fit["both"])
    close(steps[1]["score"], score)
    close(steps[1]["threshold"], fit["both"]["threshold"], 1e-10)
    require(score >= fit["both"]["threshold"], "false_match")


def replay_scores(seed, data, calibration):
    scores, weights = {}, {}
    for channel in ("face", "print"):
        images, quality = data[channel]
        vectors = forward(images.reshape(-1, 1, 64, 64), coefficients(channel, seed))
        raw = vectors[::2] @ vectors[1::2].T
        scores[channel] = probability(raw, calibration[channel])
        weights[channel] = np.minimum(quality[:, 0, None], quality[None, :, 1])
    valid = (weights["face"] >= 0.45) & (weights["print"] >= 0.45)
    fused = np.divide(
        sum(scores[c] * weights[c] for c in scores),
        weights["face"] + weights["print"],
        out=np.zeros_like(valid, dtype=float),
        where=valid,
    )
    scores["both"] = probability(fused, calibration["both"])
    return scores, valid


def verify_metrics(reported, scores, valid, threshold):
    n = len(scores)
    diag = np.eye(n, dtype=bool)
    positive = valid & diag
    negative = valid & ~diag
    accepted = scores >= threshold
    tp, fp = (int(np.count_nonzero(accepted & mask)) for mask in (positive, negative))
    genuine, impostor = int(positive.sum()), int(negative.sum())
    expected = {
        "subjects": n,
        "true_accept": tp,
        "false_accept": fp,
        "genuine": genuine,
        "impostor": impostor,
        "abstained_genuine": n - genuine,
        "abstained_impostor": n * (n - 1) - impostor,
        "bootstrap_draws": 300,
    }
    require(
        all(
            type(reported[key]) is int and reported[key] == value for key, value in expected.items()
        ),
        "invalid_counts",
    )
    close(reported["threshold"], threshold, 1e-10)
    close(reported["far"], fp / impostor)
    close(reported["tar"], tp / genuine)
    close(reported["frr"], (genuine - tp) / genuine)
    pos, neg = scores[positive], np.sort(scores[negative])
    low = np.searchsorted(neg, pos, side="left")
    high = np.searchsorted(neg, pos, side="right")
    close(reported["auc"], (low + high).sum() / (2 * impostor * genuine))
    points = np.unique(np.r_[pos, neg])[::-1]
    tpr = np.r_[0, 1 - np.searchsorted(np.sort(pos), points) / genuine]
    fpr = np.r_[0, 1 - np.searchsorted(neg, points) / impostor]
    close(reported["eer"], np.interp(1.0, tpr + fpr, fpr))
    rng = np.random.default_rng(341)
    draws = rng.integers(n, size=(300, n))
    far, tar = [], []
    for idx in draws:
        ix = np.ix_(idx, idx)
        imp = negative[ix]
        gen = np.diag(positive)[idx]
        far.append((accepted[ix] & imp).sum() / imp.sum())
        tar.append((np.diag(accepted)[idx] & gen).sum() / gen.sum())
    for name, values in (("far", far), ("tar", tar), ("frr", 1 - np.array(tar))):
        for value, expected in zip(
            reported["ci95"][name], np.percentile(values, [2.5, 97.5]), strict=True
        ):
            close(value, expected)


def replay_experiment():
    torch.set_num_threads(2)
    data = report()
    require(data["plan"] == freeze() and len(data["training"]) == 6, "invalid_plan")
    require(
        {(row["seed"], row["channel"]) for row in data["training"]}
        == {(seed, channel) for seed in SEEDS for channel in ("face", "print")},
        "missing_fit",
    )
    for row in data["training"]:
        require(
            row["split"] == fingerprint(freeze())
            and row["steps"] == 360
            and row["eligible_subjects"] + row["rejected_subjects"] == 768,
            "invalid_training",
        )
    require([run["seed"] for run in data["runs"]] == list(SEEDS), "missing_seed")
    for condition in ("calibration", "normal", "dim", "occlusion", "same_device"):
        part = PARTITIONS["calibration" if condition == "calibration" else "test"]
        sample = {
            name: samples(
                name,
                part,
                condition if condition in ("dim", "occlusion") else "normal",
                same_device=condition == "same_device",
            )
            for name in ("face", "print")
        }
        for run in data["runs"]:
            calibration = run["calibration"]
            scores, valid = replay_scores(run["seed"], sample, calibration)
            for mode, values in scores.items():
                fit = calibration[mode]
                if condition == "calibration":
                    imp = valid & ~np.eye(len(valid), dtype=bool)
                    require(
                        fit["genuine"] == int(np.trace(valid))
                        and fit["impostor"] == int(imp.sum())
                        and fit["target"] == 0.01,
                        "invalid_calibration",
                    )
                    ordered = np.sort(values[imp])[::-1]
                    budget = int(len(ordered) * 0.01)
                    close(fit["threshold"], ordered[budget])
                    require(fit["accepted_impostor"] <= budget, "invalid_threshold")
                else:
                    verify_metrics(run["results"][condition][mode], values, valid, fit["threshold"])
    return {"seeds": 3, "fits": 6, "operating_points": 36, "bootstrap_draws_per_point": 300}
