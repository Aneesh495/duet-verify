import json

import pytest

from duet.domain import Fault
from duet.evidence import capture, negative_controls, validate_envelope


def test_evidence_controls(tmp_path):
    path = tmp_path / "trace.json"
    capture(path)
    record = json.loads(path.read_text())
    validate_envelope(record)
    controls = negative_controls(record["payload"])
    assert len(controls) == 8
    record["payload"]["trace"]["steps"][0]["expires"] = 1
    with pytest.raises(Fault, match="hash_mismatch"):
        validate_envelope(record)
    with pytest.raises(Fault, match="duplicate_destination"):
        capture(path)
