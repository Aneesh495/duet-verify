"""Shared operator workflow. Capture starts only after scope and device checks."""

from dataclasses import asdict
import hashlib

import numpy as np

from .domain import Consent, Fault, Mode, Request, require
from .quality import MIN_QUALITY, inspect

POLICY = 1
OUTCOMES = ("match", "nonmatch", "abstain")


class Lab:
    def __init__(self, vault, model):
        self.vault = vault
        self.model = model

    def _capture(self, mode, sensors, bindings=None):
        require(set(sensors) <= set(mode.channels), "scope_denied")
        for name, sensor in sensors.items():
            sensor.source.check()
            require(sensor.source.channel == name, "invalid_channel")
            if bindings is not None:
                require(bindings[name] == asdict(sensor.source), "device_changed")
        require(len({s.source.kind for s in sensors.values()}) <= 1, "mixed_sources")
        if set(sensors) != set(mode.channels):
            return {}, {}, "missing_modality"
        samples, qualities, inputs = {}, {}, {}
        for name in mode.channels:
            sensor = sensors[name]
            frame = sensor.capture()
            require(frame.source == sensor.source, "device_changed")
            pixels, quality = inspect(frame)
            qualities[name] = asdict(quality)
            if quality.grade < MIN_QUALITY:
                return {}, qualities, "low_quality"
            inputs[name] = hashlib.sha256(pixels.tobytes()).hexdigest()
            samples[name] = self.model.encode(name, pixels)
        return samples, qualities, inputs

    def enroll(self, consent: Consent, sensors):
        consent.check()
        self.vault.available(consent.claim)
        created = self.vault.clock()
        samples, qualities, inputs = self._capture(consent.mode, sensors)
        if not samples:
            return {"outcome": "rejected", "reason": inputs, "quality": qualities}
        record = {
            "policy": POLICY,
            "claim": consent.claim,
            "mode": consent.mode.value,
            "accepted": True,
            "created": created,
            "expires": created + 3600 * consent.ttl_hours,
            "evaluate": consent.evaluate,
            "single": consent.single,
            "raw_retention": False,
            "model": self.model.name,
            "counts": dict.fromkeys(OUTCOMES, 0),
            "devices": {name: asdict(sensor.source) for name, sensor in sensors.items()},
            "quality": qualities,
            "templates": samples,
            "inputs": inputs,
        }
        self.vault.create(consent.claim, record)
        return {"outcome": "enrolled", "quality": qualities, "expires": record["expires"]}

    def verify(self, request: Request, sensors):
        request.check()
        record = self.vault.read(request.claim)
        require(
            record["model"] == self.model.name and record["policy"] == POLICY, "lineage_changed"
        )
        require(
            record["mode"] == request.mode or (record["single"] and request.mode != Mode.BOTH),
            "scope_denied",
        )
        require(not request.evaluate or record["evaluate"], "evaluation_denied")
        samples, qualities, inputs = self._capture(request.mode, sensors, record["devices"])
        if self.vault.clock() >= record["expires"]:
            self.vault.erase(request.claim)
            raise Fault("expired")
        result = {"quality": qualities, "mode": request.mode.value}
        if not samples:
            result.update(outcome="abstain", reason=inputs)
        elif any(inputs[name] == record["inputs"][name] for name in samples):
            result.update(outcome="abstain", reason="duplicate_input")
        else:
            scores = {
                channel: float(np.dot(vector, record["templates"][channel]))
                for channel, vector in samples.items()
            }
            weights = {
                channel: min(qualities[channel]["grade"], record["quality"][channel]["grade"])
                for channel in samples
            }
            result.update(similarities=scores)
            if all(sensor.source.kind == "synthetic" for sensor in sensors.values()):
                result.update(self.model.decide(scores, weights))
            else:
                result.update(outcome="abstain", reason="uncalibrated_source")
        if request.evaluate:
            self.vault.update_counts(request.claim, result["outcome"])
        return result

    def audit(self, claim):
        record = self.vault.read(claim)
        return {
            key: record[key]
            for key in (
                "policy",
                "accepted",
                "created",
                "expires",
                "mode",
                "evaluate",
                "single",
                "raw_retention",
                "devices",
                "model",
            )
        }

    def summary(self, claims):
        require(10 <= len(claims) <= 256 and len(set(claims)) == len(claims), "invalid_cohort")
        records = [self.vault.read(claim) for claim in claims]
        require(
            all(row["evaluate"] and sum(row["counts"].values()) for row in records),
            "evaluation_denied",
        )
        first = records[0]
        require(
            all(
                (row["model"], row["devices"], row["mode"], row["single"])
                == (first["model"], first["devices"], first["mode"], False)
                for row in records
            ),
            "mixed_cohort",
        )
        totals = {key: sum(row["counts"][key] for row in records) for key in OUTCOMES}
        require(
            all(
                sum(row["counts"][key] > 0 for row in records) >= 5
                for key in OUTCOMES
                if totals[key]
            ),
            "small_cell",
        )
        return {
            "schema": 1,
            "profiles": len(records),
            "mode": first["mode"],
            "source": next(iter(first["devices"].values()))["kind"],
            "outcomes": totals,
        }

    def erase(self, claim):
        self.vault.erase(claim)
        return {"outcome": "erased"}
