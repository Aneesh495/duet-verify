"""Private paired research corpus. The operator supplies a separately reviewed digest."""

from collections import Counter
import hashlib
import json
from pathlib import Path
import re

import numpy as np

from .adapters import decode, read_image
from .domain import Frame, Source, require
from .quality import inspect

GROUPS = ("train", "calibration", "test")
CHANNELS = ("face", "print")
ATTRIBUTES = ("lighting", "occlusion", "enrollment_age", "acquisition", "skin_tone")
MAX_SUBJECTS = 2048


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def token(value):
    return type(value) is str and re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", value)


def check_manifest(manifest):
    require(
        type(manifest) is dict
        and set(manifest) == {"schema", "rights", "subjects"}
        and manifest["schema"] == 1,
        "invalid_manifest",
    )
    rights = manifest["rights"]
    require(
        type(rights) is dict
        and set(rights)
        == {
            "license",
            "revision",
            "approval",
            "training",
            "evaluation",
            "withdrawals_checked",
            "share_weights",
            "source",
        },
        "rights_missing",
    )
    require(
        rights["source"] == "approved_research"
        and all(
            rights[field] is True for field in ("training", "evaluation", "withdrawals_checked")
        )
        and type(rights["share_weights"]) is bool,
        "rights_missing",
    )
    require(
        all(
            type(rights[k]) is str and 0 < len(rights[k].strip()) <= 256
            for k in ("approval", "revision", "license")
        ),
        "rights_missing",
    )
    subjects = manifest["subjects"]
    require(type(subjects) is list and 0 < len(subjects) <= MAX_SUBJECTS, "invalid_subjects")
    seen, hashes, devices = set(), set(), {}
    counts = Counter()
    for subject in subjects:
        require(
            type(subject) is dict
            and set(subject)
            == {"id", "split", "consent", "attributes", "face", "print", "self_reported"},
            "invalid_subject",
        )
        require(subject["consent"] is True, "consent_required")
        name, split = subject["id"], subject["split"]
        require(token(name) and name not in seen, "subject_leakage")
        require(split in GROUPS, "invalid_split")
        seen.add(name)
        counts[split] += 1
        attrs = subject["attributes"]
        require(
            type(subject["self_reported"]) is bool and (not attrs or subject["self_reported"]),
            "missing_self_report",
        )
        require(
            type(attrs) is dict
            and set(attrs) <= set(ATTRIBUTES)
            and all(token(v) for v in attrs.values()),
            "invalid_attributes",
        )
        for channel in CHANNELS:
            pair = subject[channel]
            require(type(pair) is list and len(pair) == 2, "missing_pair")
            for item in pair:
                require(
                    type(item) is dict and set(item) == {"file", "sha256", "device"},
                    "invalid_capture",
                )
                require(
                    type(item["file"]) is str
                    and re.fullmatch(r"[A-Za-z0-9_-]{1,96}\.(png|jpg|pgm)", item["file"]),
                    "invalid_path",
                )
                digest, device = item["sha256"], item["device"]
                require(
                    type(digest) is str
                    and re.fullmatch("[0-9a-f]{64}", digest)
                    and digest not in hashes,
                    "sample_leakage",
                )
                hashes.add(digest)
                require(token(device), "invalid_device")
                require(devices.setdefault(device, split) == split, "device_leakage")
    require(
        counts["train"] >= 32 and counts["calibration"] >= 46 and counts["test"] >= 46,
        "insufficient_subjects",
    )
    return {group: counts[group] for group in GROUPS}


def read_corpus(path, approval):
    raw = read_image(path)
    require(sha(raw) == approval, "approval_mismatch")
    manifest = json.loads(raw)
    counts = check_manifest(manifest)
    data = {
        group: {
            channel: (
                np.empty((counts[group], 2, 1, 64, 64), dtype=np.float32),
                np.empty((counts[group], 2)),
            )
            for channel in CHANNELS
        }
        for group in GROUPS
    }
    positions = Counter()
    now_seen = set()
    total_bytes = 0
    for subject in manifest["subjects"]:
        group = subject["split"]
        index = positions[group]
        positions[group] += 1
        for channel in CHANNELS:
            images, grades = data[group][channel]
            for capture, item in enumerate(subject[channel]):
                sample = read_image(Path(path).parent / item["file"])
                total_bytes += len(sample)
                require(total_bytes <= 1_000_000_000, "corpus_limit")
                require(sha(sample) == item["sha256"], "sample_changed")
                frame = Frame(Source(channel, item["device"], "offline"), decode(sample))
                pixels, quality = inspect(frame)
                digest = sha(pixels.tobytes())
                require(digest not in now_seen, "sample_leakage")
                now_seen.add(digest)
                images[index, capture, 0] = pixels
                grades[index, capture] = quality.grade
    return manifest, data
