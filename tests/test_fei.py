import json

import pytest

from duet.domain import Fault
from duet.fei import ARCHIVES, plan, read_aligned


def test_fei_fixed_split_and_input_checks(tmp_path):
    design = plan()
    groups = design["subjects"]
    assert [len(group) for group in groups.values()] == [96, 52, 52]
    assert set(sum(groups.values(), [])) == set(range(1, 201))
    assert design["device_count"] is None
    assert design["device_disjoint"] is False
    assert all(len(value) == 64 for value in ARCHIVES.values())
    assert json.dumps(plan()) == json.dumps(design)
    for name in ARCHIVES:
        (tmp_path / name).write_bytes(b"not FEI")
    with pytest.raises(Fault, match="archive_changed"):
        read_aligned(tmp_path)
