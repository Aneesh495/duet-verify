import numpy as np
import pytest
import torch

from duet.domain import Fault
from duet.net import Encoder, paired_loss
from duet.split import PARTITIONS, Partition, freeze
from duet.train import BATCH, fit


def test_partition_leakage(monkeypatch):
    monkeypatch.setitem(PARTITIONS, "test", Partition(1001, 1002, (4, 5)))
    with pytest.raises(Fault, match="subject_leakage"):
        freeze()
    monkeypatch.setitem(PARTITIONS, "test", Partition(3000, 3002, (0, 5)))
    with pytest.raises(Fault, match="device_leakage"):
        freeze()


def test_contrastive_alignment():
    features = torch.eye(8)
    assert paired_loss(features, features) < paired_loss(features, features.roll(1, 0))
    model = Encoder()
    assert torch.allclose(model(torch.randn(4, 1, 64, 64)).norm(dim=1), torch.ones(4))


def test_scratch_fit_and_rejection():
    data = np.random.default_rng(7).normal(size=(BATCH, 2, 1, 64, 64)).astype("float32")
    grades = np.ones((BATCH, 2))
    _, face = fit(data, grades, "face", 17, 2)
    _, print_log = fit(data, grades, "print", 17, 2)
    assert face["initial_sha256"] != print_log["initial_sha256"]
    assert face["steps"] == print_log["steps"] == 2
    grades[0, 0] = 0
    with pytest.raises(Fault, match="insufficient_pairs"):
        fit(data, grades, "face", 17, 2)
