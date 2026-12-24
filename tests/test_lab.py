import pytest

from duet.demo import demo, sensors
from duet.domain import Consent, Fault, Mode, Request
from duet.keys import EphemeralKeys
from duet.lab import Lab
from duet.model import GeometryModel
from duet.vault import Vault


def test_operator_cycle():
    trace = demo()
    assert [step["outcome"] for step in trace["steps"]] == [
        "enrolled",
        "match",
        "abstain",
        "abstain",
        "erased",
        "unknown_claim",
    ]
    assert trace["steps"][2]["reason"] == "low_quality"
    assert trace["steps"][3]["reason"] == "missing_modality"
    assert trace["remaining_keys"] == 0


def test_capture_requires_permission(monkeypatch):
    def unexpected():
        pytest.fail("capture before authorization")

    devices = sensors(1)
    monkeypatch.setattr(devices["face"], "capture", unexpected)
    with Vault(EphemeralKeys()).session() as vault:
        lab = Lab(vault, GeometryModel())
        with pytest.raises(Fault, match="consent_required"):
            lab.enroll(Consent("a", Mode.BOTH, False), devices)
        lab.enroll(Consent("a", Mode.BOTH, True), sensors(0))
        with pytest.raises(Fault, match="scope_denied"):
            lab.verify(Request("a", Mode.FACE, True), {"face": devices["face"]})
        with pytest.raises(Fault, match="evaluation_denied"):
            lab.verify(Request("a", Mode.BOTH, True, evaluate=True), devices)
        with pytest.raises(Fault, match="duplicate_claim"):
            lab.enroll(Consent("a", Mode.BOTH, True), devices)
