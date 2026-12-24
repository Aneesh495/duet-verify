import numpy as np
import pytest

from duet.calibration import decide, fit_scores
from duet.domain import Fault
from duet.metrics import curve, summarize


def test_tied_roc():
    assert curve(np.ones(10), np.ones(30)) == (0.5, 0.5)
    assert curve(np.ones(10), np.zeros(30)) == (1.0, 0.0)


def test_shared_abstention_and_denominators():
    valid = np.ones((25, 25), bool)
    valid[:, 0] = False
    row = summarize(np.eye(25), valid, 0.5, draws=20)
    assert row["true_accept"] == 24
    assert row["abstained_genuine"] == 1
    assert row["impostor"] == 24 * 24
    assert row["abstained_impostor"] == 24
    assert row["tar"] == row["auc"] == 1
    assert row["frr"] == row["far"] == row["eer"] == 0


def test_operating_point_excludes_ties():
    scores = np.eye(50)
    valid = np.ones_like(scores, bool)
    fitted = fit_scores(scores, valid)
    assert fitted["accepted_impostor"] == 0
    decisions = {name: fitted for name in ("face", "print", "both")}
    result = decide({"face": 1.0, "print": 0.0}, {"face": 1.0, "print": 0.5}, decisions)
    assert 0 < result["score"] < 1
    assert result["calibrated"]["face"] > result["calibrated"]["print"]
    with pytest.raises(Fault, match="insufficient_calibration"):
        fit_scores(scores[:20, :20], valid[:20, :20])
