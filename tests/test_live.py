import struct

import pytest

from duet.domain import Fault
from duet.live import Live, decode_reader


def test_camera_diagnostic(monkeypatch):
    from PySide6.QtGui import QImage
    from PySide6.QtMultimedia import QVideoFrame, QVideoSink
    from PySide6.QtWidgets import QApplication
    from duet.camera_test import diagnose
    from duet.live import frame_pixels

    app = QApplication.instance() or QApplication([])
    sink = QVideoSink()
    frames = []
    sink.videoFrameChanged.connect(lambda frame: frames.append(frame_pixels(frame)))
    data = QImage(97, 100, QImage.Format.Format_Grayscale8)
    data.fill(128)
    sink.setVideoFrame(QVideoFrame(data))
    app.processEvents()
    assert frames[0].shape == (100, 97)
    monkeypatch.setattr("duet.live.take_photo", lambda _: frames[0])
    with pytest.raises(Fault, match="inert_target_required"):
        diagnose("test", False)
    result = diagnose("test", True)
    assert result["reason"] == "contrast"
    assert result["encoded"] is result["raw_retention"] is result["profile_created"] is False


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
