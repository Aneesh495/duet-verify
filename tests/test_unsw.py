from io import BytesIO

import numpy as np
from PIL import Image
import pytest

from duet.domain import Fault
from duet.unsw import check_inputs, normalize, plan, training_fingers


def test_optical_split_and_archive_hashes(tmp_path):
    groups = plan()["subjects"]
    assert [len(group) for group in groups.values()] == [48, 51, 51]
    assert set(sum(groups.values(), [])) == set(range(1, 151))
    assert set(range(100, 120)).issubset(groups["train"])
    assert plan()["device_disjoint"] is False
    (tmp_path / "2D_Database.7z").write_bytes(b"incorrect")
    with pytest.raises(Fault, match="archive_changed"):
        check_inputs(tmp_path)


def test_expanded_training_keeps_original_holdouts():
    baseline, expanded = plan(), plan(expanded=True)
    assert baseline["subjects"] == expanded["subjects"]
    assert len(training_fingers(expanded, "train")) == 10
    for split in ("test", "calibration"):
        assert training_fingers(expanded, split) == training_fingers(baseline, split) == [3]


def test_weak_optical_print_is_rejected():
    raw = BytesIO()
    Image.fromarray(np.full((480, 640), 255, dtype="uint8")).save(raw, format="BMP")
    pixels, grade = normalize(raw.getvalue())
    assert pixels.shape == (64, 64)
    assert grade == 0
