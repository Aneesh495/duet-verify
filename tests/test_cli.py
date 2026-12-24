import json

import pytest
from PIL import Image

from duet.cli import main
from duet.demo import sensors
from duet.domain import Consent, Fault, Mode, Request
from duet.keys import EphemeralKeys
from duet.lab import Lab
from duet.model import GeometryModel
from duet.synthetic import generate
from duet.vault import Vault


def test_cli_cycle(tmp_path, monkeypatch, capsys):
    keys = EphemeralKeys()
    monkeypatch.setattr("duet.cli.platform_keys", lambda: keys)

    def invoke(command, sample, *args):
        return main(
            [
                "--vault",
                str(tmp_path),
                command,
                "example",
                "--source",
                "synthetic",
                "--subject",
                "17",
                "--sample",
                str(sample),
                *args,
            ]
        )

    assert invoke("enroll", 0) == 2
    assert not keys.keys
    assert invoke("enroll", 0, "--consent", "--allow-single") == 0
    assert invoke("verify", 0, "--consent") == 3
    assert invoke("verify", 1, "--consent", "--mode", "face") == 0
    assert invoke("verify", 2, "--consent", "--condition", "blank") == 3
    assert main(["--vault", str(tmp_path), "erase", "example"]) == 0
    assert invoke("verify", 3, "--consent") == 2
    assert "unknown_claim" in capsys.readouterr().err
    assert not keys.keys


def test_offline_abstains_without_calibration(tmp_path, monkeypatch, capsys):
    keys = EphemeralKeys()
    monkeypatch.setattr("duet.cli.platform_keys", lambda: keys)
    for i in (0, 1):
        file = tmp_path / f"{i}.png"
        Image.fromarray(generate("face", 17, i).pixels).save(file)
        code = main(
            [
                "--vault",
                str(tmp_path),
                "enroll" if i == 0 else "verify",
                "demo",
                "--mode",
                "face",
                "--consent",
                "--source",
                "offline",
                "--face-file",
                str(file),
                "--face-device",
                "optics",
            ]
        )
        row = json.loads(capsys.readouterr().out)
        if i == 1:
            assert code == 3 and row["reason"] == "uncalibrated_source"
            assert "score" not in row
        else:
            assert code == 0


def test_device_and_model_lineage():
    with Vault(EphemeralKeys()).session() as vault:
        lab = Lab(vault, GeometryModel())
        lab.enroll(Consent("demo", Mode.BOTH, True), sensors(0))
        probe = sensors(1)
        probe["face"] = probe["face"].__class__("face", 17, 1, device=2)
        with pytest.raises(Fault, match="device_changed"):
            lab.verify(Request("demo", Mode.BOTH, True), probe)
        other = Lab(vault, GeometryModel(67))
        with pytest.raises(Fault, match="lineage_changed"):
            other.verify(Request("demo", Mode.BOTH, True), sensors(1))
