import json
import sys

import pytest

from duet.demo import sensors
from duet.domain import Consent, Fault, Mode, Request
from duet.keys import EphemeralKeys, Keychain
from duet.lab import Lab
from duet.model import GeometryModel
from duet.vault import Vault


@pytest.fixture(scope="module")
def model():
    return GeometryModel()


def test_encrypted_restart_and_erasure(tmp_path, model):
    keys = EphemeralKeys()
    with Vault(keys, tmp_path).session() as vault:
        lab = Lab(vault, model)
        lab.enroll(Consent("confidential", Mode.BOTH, True, evaluate=True), sensors(0))
        key_id = next(iter(keys.keys))
        assert not lab.audit("confidential")["raw_retention"]
        with pytest.raises(Fault, match="busy"):
            with Vault(keys, tmp_path).session():
                pass
    blob = (tmp_path / "vault.sqlite").read_bytes()
    assert all(
        value not in blob for value in (b"confidential", b"templates", b"geometry-0", b"evaluate")
    )
    with Vault(keys, tmp_path).session() as vault:
        lab = Lab(vault, model)
        assert (
            lab.verify(Request("confidential", Mode.BOTH, True), sensors(1))["outcome"] == "match"
        )
        lab.erase("confidential")
    assert keys.get(key_id) is None
    with Vault(keys, tmp_path).session() as vault:
        with pytest.raises(Fault, match="unknown_claim"):
            vault.read("confidential")


class Interrupted(BaseException):
    pass


@pytest.mark.parametrize("point", ["key_written", "deleting", "retired"])
def test_crash_recovery(tmp_path, model, point):
    keys = EphemeralKeys()

    def interrupt(name):
        if name == point:
            raise Interrupted()

    with pytest.raises(Interrupted):
        with Vault(keys, tmp_path, checkpoint=interrupt).session() as vault:
            lab = Lab(vault, model)
            lab.enroll(Consent("case", Mode.BOTH, True), sensors(0))
            lab.erase("case")
    with Vault(keys, tmp_path).session() as vault:
        assert not keys.keys
        with pytest.raises(Fault, match="unknown_claim"):
            vault.read("case")


def test_expiry_and_rollback(tmp_path, model):
    keys = EphemeralKeys()
    with Vault(keys, tmp_path, clock=lambda: 100).session() as vault:
        Lab(vault, model).enroll(Consent("case", Mode.BOTH, True, ttl_hours=1), sensors(0))
    with pytest.raises(Fault, match="clock_rollback"):
        with Vault(keys, tmp_path, clock=lambda: 99).session():
            pass
    with Vault(keys, tmp_path, clock=lambda: 3700).session() as vault:
        assert not keys.keys
        with pytest.raises(Fault, match="unknown_claim"):
            vault.read("case")


def test_owner_and_ciphertext_binding(tmp_path, model):
    keys = EphemeralKeys()
    with Vault(keys, tmp_path).session() as vault:
        lab = Lab(vault, model)
        for name in ("one", "two"):
            lab.enroll(Consent(name, Mode.BOTH, True), sensors(0))
        vault.db.execute(
            "UPDATE profiles SET ciphertext=(SELECT ciphertext FROM profiles WHERE slot=?)",
            (vault.slot("one"),),
        )
        with pytest.raises(Fault, match="integrity_failure"):
            vault.read("two")
        vault.db.execute("UPDATE meta SET owner=owner+1")
    with pytest.raises(Fault, match="wrong_owner"):
        with Vault(keys, tmp_path).session():
            pass


def test_evaluation_minimum(model):
    with Vault(EphemeralKeys()).session() as vault:
        lab = Lab(vault, model)
        names = [f"case{i}" for i in range(10)]
        for name in names:
            lab.enroll(Consent(name, Mode.BOTH, True, evaluate=True), sensors(0))
            lab.verify(Request(name, Mode.BOTH, True, evaluate=True), sensors(1))
        summary = lab.summary(names)
        assert summary["outcomes"]["match"] == 10
        assert "case" not in json.dumps(summary)
        with pytest.raises(Fault, match="invalid_cohort"):
            lab.summary(names[:9])
        lab.erase(names[0])
        with pytest.raises(Fault, match="unknown_claim"):
            lab.summary(names)


@pytest.mark.skipif(sys.platform != "darwin", reason="macOS Keychain")
def test_platform_keychain(tmp_path, model):
    keys = Keychain()
    with Vault(keys, tmp_path).session() as vault:
        lab = Lab(vault, model)
        lab.enroll(Consent("key-test", Mode.BOTH, True), sensors(0))
        key_id = vault.db.execute("SELECT key_id FROM profiles").fetchone()[0]
        try:
            assert len(keys.get(key_id)) == 32
            assert (
                lab.verify(Request("key-test", Mode.BOTH, True), sensors(1))["outcome"] == "match"
            )
        finally:
            lab.erase("key-test")
    assert keys.get(key_id) is None
