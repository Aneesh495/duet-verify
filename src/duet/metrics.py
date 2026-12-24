"""Trial metrics and paired identity bootstrap. Cross-trials share both endpoints."""

import numpy as np

from .domain import require


def curve(genuine, impostor):
    require(len(genuine) and len(impostor), "insufficient_trials")
    # Group ties before integration so the AUC gives a tie half credit.
    values = np.concatenate([genuine, impostor])
    labels = np.arange(len(values)) < len(genuine)
    order = np.argsort(-values)
    ends = np.r_[np.flatnonzero(np.diff(values[order])), len(values) - 1]
    tp = np.cumsum(labels[order])[ends]
    fpr = np.r_[0, (ends + 1 - tp) / len(impostor)]
    tpr = np.r_[0, tp / len(genuine)]
    crossing = int(np.searchsorted(fpr + tpr, 1.0))
    left = crossing - 1
    delta = (1 - fpr[left] - tpr[left]) / (fpr[crossing] + tpr[crossing] - fpr[left] - tpr[left])
    eer = fpr[left] + delta * (fpr[crossing] - fpr[left])
    return float(np.trapezoid(tpr, fpr)), float(eer)


def rates(score, valid, threshold, counts):
    selected = score >= threshold
    genuine = np.diag(valid)
    accepted = np.diag(selected)
    impostor = valid & ~np.eye(len(score), dtype=bool)
    pair_weights = counts[:, None] * counts[None, :]
    positive = int(counts @ genuine)
    negative = int(np.sum(pair_weights * impostor))
    require(positive and negative, "insufficient_trials")
    fa = int(np.sum(pair_weights * impostor * selected))
    ta = int(counts @ (genuine & accepted))
    return {
        "far": fa / negative,
        "frr": 1 - ta / positive,
        "tar": ta / positive,
        "false_accept": fa,
        "true_accept": ta,
        "genuine": positive,
        "impostor": negative,
    }


def summarize(score, valid, threshold, draws=300):
    n = len(score)
    require(score.shape == valid.shape == (n, n) and n >= 20, "insufficient_trials")
    observed = rates(score, valid, threshold, np.ones(n, dtype=int))
    diagonal = np.eye(n, dtype=bool)
    auc, eer = curve(score[valid & diagonal], score[valid & ~diagonal])
    rng = np.random.default_rng(341)
    runs = [
        rates(score, valid, threshold, np.bincount(rng.integers(n, size=n), minlength=n))
        for _ in range(draws)
    ]
    intervals = {
        metric: np.quantile([r[metric] for r in runs], [0.025, 0.975]).tolist()
        for metric in ("far", "frr", "tar")
    }
    return dict(
        observed,
        auc=auc,
        eer=eer,
        threshold=threshold,
        subjects=n,
        abstained_genuine=n - observed["genuine"],
        abstained_impostor=n * (n - 1) - observed["impostor"],
        ci95=intervals,
        bootstrap_draws=draws,
    )
