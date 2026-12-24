import hashlib
import json

import pytest
from PIL import Image

from duet.adapters import Offline
from duet.corpus import check_manifest, read_corpus
from duet.domain import Fault
from duet.synthetic import generate


def manifest():
    rights = dict(
        license="test only",
        revision="fixture",
        approval="fixture",
        training=True,
        evaluation=True,
        withdrawals_checked=True,
        share_weights=False,
        source="approved_research",
    )
    subjects = []
    for index in range(128):
        split = "train" if index < 32 else "calibration" if index < 80 else "test"
        row = dict(id=f"p{index}", split=split, consent=True, attributes={})
        for channel in ("face", "print"):
            row[channel] = [
                dict(
                    file=f"{channel}{index}_{k}.png",
                    device=f"{channel}-{split}",
                    sha256=hashlib.sha256(f"{channel}{index}_{k}".encode()).hexdigest(),
                )
                for k in (0, 1)
            ]
        subjects.append(row)
    return dict(schema=1, rights=rights, subjects=subjects)


def test_frozen_rights_and_partitions(tmp_path):
    doc = manifest()
    assert check_manifest(doc)["test"] == 48
    doc["subjects"][0]["consent"] = False
    with pytest.raises(Fault, match="consent_required"):
        check_manifest(doc)
    doc = manifest()
    doc["subjects"][1]["id"] = doc["subjects"][0]["id"]
    with pytest.raises(Fault, match="subject_leakage"):
        check_manifest(doc)
    doc = manifest()
    doc["subjects"][0]["print"][0]["device"] = doc["subjects"][-1]["print"][0]["device"]
    with pytest.raises(Fault, match="device_leakage"):
        check_manifest(doc)
    doc = manifest()
    doc["subjects"][0]["face"][0]["sha256"] = doc["subjects"][-1]["face"][0]["sha256"]
    with pytest.raises(Fault, match="sample_leakage"):
        check_manifest(doc)
    doc = manifest()
    doc["rights"]["training"] = False
    with pytest.raises(Fault, match="rights_missing"):
        check_manifest(doc)
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps(doc))
    with pytest.raises(Fault, match="approval_mismatch"):
        read_corpus(path, "invalid")


def test_offline_pixels_and_bounds(tmp_path):
    path = tmp_path / "image.png"
    Image.fromarray(generate("face", 32, 1).pixels).save(path)
    sensor = Offline("face", "camera-a", path)
    assert sensor.capture().pixels.shape == (96, 96)
    path.write_bytes(b"not an image")
    with pytest.raises(Fault, match="invalid_image"):
        sensor.capture()
    path.unlink()
    path.symlink_to(tmp_path / "outside")
    with pytest.raises(Fault, match="file_unavailable"):
        sensor.capture()
