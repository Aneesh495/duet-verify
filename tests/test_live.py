import struct

import pytest

from duet.domain import Fault
from duet.live import Live, decode_reader


def test_imaging_contract(monkeypatch):
    payload = struct.pack(">II", 96, 80) + bytes(96 * 80)
    monkeypatch.setattr("duet.live.call_reader", lambda key: payload)
    assert Live("print", "reader-a").capture().pixels.shape == (80, 96)
    for bad in (payload[:-1], b"", struct.pack(">II", 100000, 100000) + bytes(100)):
        with pytest.raises(Fault, match="invalid_scan"):
            decode_reader(bad)


def test_missing_camera(monkeypatch):
    monkeypatch.setattr("duet.live.cameras", lambda: {})
    with pytest.raises(Fault, match="device_changed"):
        Live("face", "unknown").capture()
