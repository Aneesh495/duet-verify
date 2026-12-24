"""Collect and validate a synthetic transcript, storage proof and frozen experiment."""

import copy
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import sys
import tempfile

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from .demo import sensors
from .domain import Consent, Fault, Mode, Request, require
from .keys import EphemeralKeys
from .lab import Lab
from .model import ASSETS, GeometryModel, REPORT_HASH
from .replay import replay_experiment, trace_check
from .split import fingerprint, freeze
from .vault import Vault

ROOT = Path(__file__).parent
CONTROLS = ("consent", "deletion", "score", "quality", "missing", "device", "lineage", "counters")


def source_hashes():
    return {
        str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted([*ROOT.glob("*.py"), *ASSETS.glob("*")])
        if path.is_file()
    }


def storage_proof():
    keys = EphemeralKeys()
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        with Vault(keys, root, clock=lambda: 1800000000).session() as vault:
            lab = Lab(vault, GeometryModel())
            lab.enroll(Consent("proof", Mode.BOTH, True, evaluate=True), sensors(0))
            lab.verify(Request("proof", Mode.BOTH, True, evaluate=True), sensors(1))
        with sqlite3.connect(root / "vault.sqlite") as db:
            uid, namespace, _ = db.execute("SELECT * FROM meta").fetchone()
            slot, key_id, expires, state, blob = db.execute("SELECT * FROM profiles").fetchone()
            require(uid == os.getuid() and state == "active", "wrong_owner")
            aad = json.dumps(
                [1, uid, namespace, slot, key_id, expires], separators=(",", ":")
            ).encode()
            record = json.loads(AESGCM(keys.get(key_id)).decrypt(blob[:12], blob[12:], aad))
            require(
                record["claim"] == "proof"
                and record["mode"] == "both"
                and record["accepted"]
                and record["evaluate"]
                and not record["single"]
                and record["raw_retention"] is False,
                "consent_mismatch",
            )
            require(record["counts"] == {"match": 1, "abstain": 0, "nonmatch": 0}, "invalid_counts")
            require(
                set(record["templates"]) == {"face", "print"}
                and all(len(vector) == 64 for vector in record["templates"].values()),
                "invalid_template",
            )
            require(b"proof" not in (root / "vault.sqlite").read_bytes(), "plaintext_leak")
        with Vault(keys, root, clock=lambda: 1800000001).session() as vault:
            Lab(vault, None).erase("proof")
        with sqlite3.connect(root / "vault.sqlite") as db:
            rows = db.execute("SELECT count(*) FROM profiles").fetchone()[0]
        return {
            "accepted": record["accepted"],
            "retained_raw": record["raw_retention"],
            "mode": record["mode"],
            "evaluated": record["counts"]["match"],
            "key_retired": keys.get(key_id) is None,
            "remaining_rows": rows,
        }


def validate(payload):
    require(
        set(payload)
        == {
            "schema",
            "revision",
            "files",
            "experiment",
            "split",
            "trace",
            "storage",
            "counters",
            "devices",
            "gates",
        },
        "invalid_evidence",
    )
    require(
        payload["schema"] == 1 and re.fullmatch("[0-9a-f]{40}|unversioned", payload["revision"]),
        "invalid_revision",
    )
    require(
        payload["files"] == source_hashes()
        and payload["experiment"] == REPORT_HASH
        and payload["split"] == fingerprint(freeze()),
        "lineage_changed",
    )
    require(
        payload["storage"]
        == {
            "accepted": True,
            "retained_raw": False,
            "mode": "both",
            "evaluated": 1,
            "key_retired": True,
            "remaining_rows": 0,
        },
        "invalid_storage",
    )
    require(
        payload["devices"] == {"source": "synthetic", "train": 2, "calibration": 2, "test": 2},
        "invalid_devices",
    )
    require(
        payload["counters"] == {"fits": 6, "steps": 2160, "seeds": 3, "operating_points": 36},
        "invalid_counts",
    )
    require(
        payload["gates"]
        == {
            "G01": "synthetic",
            "G02": "open",
            "G03": "open",
            "G04": "synthetic",
            "G05": "synthetic",
            "G06": "open",
        },
        "invalid_claims",
    )
    trace_check(payload["trace"])


def envelope(payload):
    return {"payload": payload, "sha256": fingerprint(payload)}


def validate_envelope(record):
    require(
        set(record) == {"payload", "sha256"} and record["sha256"] == fingerprint(record["payload"]),
        "hash_mismatch",
    )
    validate(record["payload"])


def negative_controls(payload):
    rejected = {}
    for name in CONTROLS:
        altered = copy.deepcopy(payload)
        steps = altered["trace"]["steps"]
        if name == "consent":
            altered["storage"]["accepted"] = False
        elif name == "deletion":
            altered["trace"]["remaining_keys"] = 1
        elif name == "score":
            steps[1]["score"] = 0.72
        elif name == "quality":
            steps[2]["quality"]["face"]["grade"] = 1
        elif name == "missing":
            steps[3]["outcome"] = "match"
        elif name == "device":
            altered["devices"]["test"] = 0
        elif name == "lineage":
            altered["experiment"] = "0" * 64
        elif name == "counters":
            altered["counters"]["steps"] = 0
        try:
            validate_envelope(envelope(altered))
        except Fault as exc:
            require(exc.code != "hash_mismatch", "invalid_control")
            rejected[name] = exc.code
    require(len(rejected) == len(CONTROLS), "negative_control_accepted")
    return rejected


def verify(path):
    require(path.stat().st_size <= 256_000, "evidence_limit")
    record = json.loads(path.read_bytes())
    validate_envelope(record)
    controls = negative_controls(record["payload"])
    return {
        "outcome": "verified",
        "revision": record["payload"]["revision"],
        "controls": controls,
        "experiment": replay_experiment(),
    }


def capture(destination):
    require(not destination.exists(), "duplicate_destination")
    trace = subprocess.run(
        [sys.executable, "-I", "-m", "duet.cli", "demo"],
        capture_output=True,
        timeout=30,
        check=True,
    )
    payload = {
        "schema": 1,
        "revision": os.environ.get("DUET_REVISION", "unversioned"),
        "files": source_hashes(),
        "experiment": REPORT_HASH,
        "split": fingerprint(freeze()),
        "trace": json.loads(trace.stdout),
        "storage": storage_proof(),
        "devices": {"source": "synthetic", "train": 2, "calibration": 2, "test": 2},
        "counters": {"fits": 6, "steps": 2160, "seeds": 3, "operating_points": 36},
        "gates": {
            "G01": "synthetic",
            "G02": "open",
            "G03": "open",
            "G04": "synthetic",
            "G05": "synthetic",
            "G06": "open",
        },
    }
    record = envelope(payload)
    validate_envelope(record)
    with destination.open("x") as stream:
        json.dump(record, stream, indent=2, allow_nan=False)
    return {"outcome": "captured", "sha256": record["sha256"], "revision": payload["revision"]}
