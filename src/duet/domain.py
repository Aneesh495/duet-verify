"""The consent and acquisition boundary for one explicitly claimed profile."""

from dataclasses import dataclass
from enum import StrEnum
import re
import time


class Fault(Exception):
    def __init__(self, code: str, detail: str = ""):
        super().__init__(detail or code)
        self.code = code


class Mode(StrEnum):
    FACE = "face"
    PRINT = "print"
    BOTH = "both"

    @property
    def channels(self):
        return ("face", "print") if self == Mode.BOTH else (self.value,)


def require(condition, code, detail=""):
    if not condition:
        raise Fault(code, detail)


def validate_claim(claim):
    require(type(claim) is str and re.fullmatch(r"[a-zA-Z0-9_-]{1,40}", claim), "invalid_claim")


@dataclass(frozen=True)
class Consent:
    claim: str
    mode: Mode
    accepted: bool
    ttl_hours: int = 24
    evaluate: bool = False
    single: bool = False

    def check(self):
        validate_claim(self.claim)
        require(type(self.mode) is Mode, "invalid_mode")
        require(self.accepted is True, "consent_required")
        require(type(self.ttl_hours) is int and 1 <= self.ttl_hours <= 720, "invalid_expiry")
        require(type(self.evaluate) is bool and type(self.single) is bool, "invalid_consent")
        require(not self.single or self.mode == Mode.BOTH, "invalid_scope")


@dataclass(frozen=True)
class Request:
    claim: str
    mode: Mode
    accepted: bool
    evaluate: bool = False

    def check(self):
        validate_claim(self.claim)
        require(type(self.mode) is Mode, "invalid_mode")
        require(self.accepted is True, "consent_required")
        require(type(self.evaluate) is bool, "invalid_consent")


@dataclass(frozen=True)
class Source:
    channel: str
    device: str
    kind: str

    def check(self):
        require(self.channel in Mode.BOTH.channels, "invalid_channel")
        require(self.kind in ("synthetic", "offline", "live"), "invalid_source")
        require(
            type(self.device) is str and re.fullmatch(r"[a-zA-Z0-9_.:-]{1,96}", self.device),
            "invalid_device",
        )


@dataclass(frozen=True)
class Frame:
    source: Source
    pixels: object
    rotation: int = 0
    pressure: float | None = None


def timestamp():
    return int(time.time())
