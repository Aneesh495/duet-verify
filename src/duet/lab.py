"""Shared operator workflow. Capture starts only after scope and device checks."""

from dataclasses import asdict

import numpy as np

from .domain import Consent, Mode, Request, require
from .quality import MIN_QUALITY, inspect

POLICY = 1
OUTCOMES = ("match", "nonmatch", "abstain")


class GeometryBaseline:
    name = "geometry-baseline-v1"

    def encode(self, channel, pixels):
        if channel == "print":
            pixels = np.hypot(*np.gradient(pixels))
            pixels -= pixels.mean()
        pooled = pixels.reshape(16, 4, 16, 4).mean(axis=(1, 3)).ravel()
        return (pooled / np.linalg.norm(pooled)).tolist()

    def decide(self, scores, qualities):
        value = float(np.average(list(scores.values()), weights=list(qualities.values())))
        return {
            "score": value,
            "threshold": 0.6,
            "outcome": "match" if value >= 0.6 else "nonmatch",
        }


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
        samples, qualities = {}, {}
        for name in mode.channels:
            sensor = sensors[name]
            frame = sensor.capture()
            require(frame.source == sensor.source, "device_changed")
            pixels, quality = inspect(frame)
            qualities[name] = asdict(quality)
            if quality.grade < MIN_QUALITY:
                return {}, qualities, "low_quality"
            samples[name] = self.model.encode(name, pixels)
        return samples, qualities, None

    def enroll(self, consent: Consent, sensors):
        consent.check()
        self.vault.available(consent.claim)
        created = self.vault.clock()
        samples, qualities, error = self._capture(consent.mode, sensors)
        if error:
            return {"outcome": "rejected", "reason": error, "quality": qualities}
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
        samples, qualities, error = self._capture(request.mode, sensors, record["devices"])
        require(self.vault.clock() < record["expires"], "expired")
        result = {"quality": qualities, "mode": request.mode.value}
        if error:
            result.update(outcome="abstain", reason=error)
        else:
            scores = {
                channel: float(np.dot(vector, record["templates"][channel]))
                for channel, vector in samples.items()
            }
            weights = {
                channel: min(qualities[channel]["grade"], record["quality"][channel]["grade"])
                for channel in samples
            }
            result.update(self.model.decide(scores, weights), similarities=scores)
        if request.evaluate:
            self.vault.update_counts(request.claim, result["outcome"])
        return result

    def erase(self, claim):
        self.vault.erase(claim)
        return {"outcome": "erased"}
