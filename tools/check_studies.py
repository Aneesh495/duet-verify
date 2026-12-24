"""Verify public aggregate invariants without accessing private research data."""

import json
import math
from pathlib import Path
import re

from duet import fei, unsw
from duet.domain import require
from duet.split import SEEDS, TARGET, fingerprint

REPORTS = Path(__file__).resolve().parents[1] / "docs" / "evidence"


def verify_row(row, subject_count):
    cal, test = row["calibration"], row["test"]
    require(
        cal["target"] == TARGET
        and cal["impostor"] * TARGET >= 20
        and cal["accepted_impostor"] <= math.floor(cal["impostor"] * TARGET)
        and cal["genuine"] >= 20
        and cal["slope"] > 0,
        "invalid_calibration",
    )
    require(
        test["threshold"] == cal["threshold"] and 0 < test["threshold"] <= 1, "invalid_threshold"
    )
    require(test["subjects"] == subject_count and test["bootstrap_draws"] == 300, "invalid_counts")
    for label, count, total in (
        ("genuine", "true_accept", subject_count),
        ("impostor", "false_accept", subject_count * (subject_count - 1)),
    ):
        require(
            0 <= test[count] <= test[label]
            and test[label] > 0
            and test[label] + test["abstained_" + label] == total,
            "invalid_counts",
        )
    tar = test["true_accept"] / test["genuine"]
    far = test["false_accept"] / test["impostor"]
    require(
        math.isclose(test["tar"], tar)
        and math.isclose(test["far"], far)
        and math.isclose(test["frr"], 1 - tar),
        "invalid_rates",
    )
    for metric in ("far", "frr", "tar"):
        lo, hi = test["ci95"][metric]
        require(0 <= lo <= hi <= 1, "invalid_interval")
    require(0 <= test["auc"] <= 1 and 0 <= test["eer"] <= 1, "invalid_roc")


def verify_report(report, design):
    groups = design["subjects"]
    require(
        report["schema"] == 1
        and report["source"] == design["source"]
        and report["channel"] == design["channel"]
        and report["split_sha256"] == fingerprint(design),
        "invalid_provenance",
    )
    require(
        report["device_count"] == design["device_count"] and report["device_disjoint"] is False,
        "invalid_device_claim",
    )
    require(
        report["subjects"] == {name: len(ids) for name, ids in groups.items()}, "invalid_counts"
    )
    require([r["training"]["seed"] for r in report["runs"]] == list(SEEDS), "missing_seed")
    pairs = len(groups["train"]) * len(design.get("training_fingers", [3]))
    if "training_fingers" in design:
        require(report["train_finger_pairs"] == pairs, "invalid_counts")
    for row in report["runs"]:
        log = row["training"]
        require(
            log["channel"] == design["channel"]
            and log["steps"] == 360
            and log["batch_pairs"] == 32
            and log["eligible_subjects"] >= 32
            and log["eligible_subjects"] + log["rejected_subjects"] == pairs,
            "invalid_training",
        )
        require(re.fullmatch("[0-9a-f]{64}", log["sha256"]), "invalid_weights")
        verify_row(row, len(groups["test"]))
    verify_row(report["pixel_baseline"], len(groups["test"]))


def main():
    for name, design in (
        ("fei-face", fei.plan()),
        ("unsw-print", unsw.plan()),
        ("unsw-expanded", unsw.plan(True)),
    ):
        report = json.loads((REPORTS / f"{name}.json").read_bytes())
        verify_report(report, design)
        print(name, "verified aggregate counters and split")
    camera = json.loads((REPORTS / "camera.json").read_bytes())
    require(
        camera["source"] == "live"
        and camera["target"] == "inert"
        and camera["raw_retention"] is False
        and camera["exit_codes"] == [0, 0, 3, 0, 2]
        and camera["steps"] == ["enrolled", "audit", "abstain", "erased", "unknown_claim"]
        and camera["reason"] == "uncalibrated_source",
        "invalid_camera_trace",
    )
    print("camera lifecycle checked")


if __name__ == "__main__":
    main()
