"""An independent balanced logistic fit and an empirical operating point for each mode."""

import math

import numpy as np

from .domain import require
from .split import TARGET


def sigmoid(values):
    return 1 / (1 + np.exp(-np.clip(values, -35, 35)))


def logistic(raw, fitted):
    return sigmoid(fitted["slope"] * raw + fitted["intercept"])


def fit_scores(raw, valid, target=TARGET):
    require(
        raw.ndim == 2 and raw.shape == valid.shape and raw.shape[0] == raw.shape[1],
        "invalid_scores",
    )
    require(0 < target < 1 and np.isfinite(raw).all(), "invalid_scores")
    diagonal = np.eye(len(raw), dtype=bool)
    positives, negatives = raw[valid & diagonal], raw[valid & ~diagonal]
    require(len(positives) >= 20 and len(negatives) * target >= 20, "insufficient_calibration")
    # The class-balanced objective deliberately uses a 50:50 trial prior.
    x = np.concatenate([positives, negatives])
    y = np.arange(len(x)) < len(positives)
    weight = np.where(y, 0.5 / len(positives), 0.5 / len(negatives))
    design = np.column_stack([x, np.ones(len(x))])
    params = np.zeros(2)
    penalty = np.diag([0.0005, 0.00001])
    for _ in range(30):
        p = sigmoid(design @ params)
        gradient = design.T @ (weight * (p - y)) + penalty @ params
        hessian = design.T @ ((weight * p * (1 - p))[:, None] * design) + penalty
        step = np.linalg.solve(hessian, gradient)
        params -= step
        if np.linalg.norm(step) < 1e-8:
            break
    require(params[0] > 0, "unusable_calibration")
    fitted = {"slope": float(params[0]), "intercept": float(params[1])}
    probs = np.sort(logistic(negatives, fitted))[::-1]
    budget = math.floor(target * len(probs))
    threshold = float(np.nextafter(probs[budget], np.inf))
    fitted.update(
        threshold=threshold,
        target=target,
        genuine=len(positives),
        impostor=len(negatives),
        accepted_impostor=int((probs >= threshold).sum()),
    )
    return fitted


def fuse(probabilities, grades):
    return (probabilities["face"] * grades["face"] + probabilities["print"] * grades["print"]) / (
        grades["face"] + grades["print"]
    )


def decide(scores, grades, calibration):
    calibrated = {name: logistic(value, calibration[name]) for name, value in scores.items()}
    mode = next(iter(scores))
    raw = calibrated[mode]
    if len(scores) == 2:
        mode = "both"
        raw = fuse(calibrated, grades)
    fitted = calibration[mode]
    confidence = float(logistic(raw, fitted)) if mode == "both" else float(raw)
    threshold = fitted["threshold"]
    return {
        "score": confidence,
        "threshold": threshold,
        "outcome": "match" if confidence >= threshold else "nonmatch",
        "weights": grades,
        "calibrated": {name: float(v) for name, v in calibrated.items()},
    }
