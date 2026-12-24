"""Operator entry points. JSON results are local displays, with separate summary export."""

import argparse
import json
from pathlib import Path
import sys

from .adapters import Offline
from .demo import demo
from .domain import Consent, Fault, Mode, Request, require, validate_claim
from .keys import platform_keys
from .lab import Lab
from .model import GeometryModel
from .synthetic import Geometry
from .vault import Vault


def parser():
    cli = argparse.ArgumentParser(prog="duet", description="One-to-one research lab")
    cli.add_argument("--vault", type=Path, default=Path.home() / ".duet-verify")
    actions = cli.add_subparsers(dest="command", required=True)
    for command in ("demo", "desktop", "devices", "report"):
        actions.add_parser(command)
    for command in ("erase", "audit"):
        actions.add_parser(command).add_argument("claim")
    actions.add_parser("summary").add_argument("claims", nargs="+")
    for command in ("enroll", "verify"):
        action = actions.add_parser(command)
        action.add_argument("claim")
        action.add_argument("--mode", choices=list(Mode), default=Mode.BOTH, type=Mode)
        action.add_argument("--consent", action="store_true")
        action.add_argument("--evaluate", action="store_true")
        action.add_argument("--source", choices=["synthetic", "offline", "live"], required=True)
        action.add_argument("--subject", type=int)
        action.add_argument("--sample", type=int)
        action.add_argument("--condition", choices=["normal", "blur", "blank", "dim", "occlusion"])
        for channel in Mode.BOTH.channels:
            action.add_argument(f"--{channel}-device")
            action.add_argument(f"--{channel}-file", type=Path)
        if command == "enroll":
            action.add_argument("--hours", type=int, default=24)
            action.add_argument("--allow-single", action="store_true")
    camera = actions.add_parser("camera-test")
    camera.add_argument("--face-device", required=True)
    checks = camera.add_mutually_exclusive_group(required=True)
    checks.add_argument("--inert-target", action="store_true")
    checks.add_argument("--permission-only", action="store_true")
    checks.add_argument("--transport-only", action="store_true")
    private = actions.add_parser("study")
    private.add_argument("manifest", type=Path)
    private.add_argument("approved_sha256")
    private.add_argument("destination", type=Path)
    evidence = actions.add_parser("acceptance")
    evidence.add_argument("destination", type=Path)
    check = actions.add_parser("check")
    check.add_argument("evidence", type=Path)
    return cli


def inputs(options):
    sensors = {}
    fixture = options.source == "synthetic"
    if fixture:
        require(options.subject is not None and options.sample is not None, "missing_fixture")
        require(all(0 <= n < 2**31 for n in (options.subject, options.sample)), "invalid_fixture")
    else:
        require(options.subject is options.sample is options.condition is None, "invalid_source")
    for name in Mode.BOTH.channels:
        device = getattr(options, name + "_device")
        file = getattr(options, name + "_file")
        if name not in options.mode.channels or fixture:
            require(device is None and file is None, "scope_denied")
        if name not in options.mode.channels:
            continue
        if fixture:
            sensors[name] = Geometry(
                name, options.subject, options.sample, condition=options.condition or "normal"
            )
        elif options.source == "offline":
            require(bool(device) == bool(file), "missing_device")
            if device:
                sensors[name] = Offline(name, device, file)
        else:
            from .live import Live

            require(file is None, "invalid_source")
            if device:
                sensors[name] = Live(name, device)
    for sensor in sensors.values():
        sensor.source.check()
    return sensors


def execute(options):
    command = options.command
    if command == "demo":
        return demo()
    if command == "report":
        from .model import report

        return report()
    if command == "study":
        from .study import study

        return study(options.manifest, options.approved_sha256, options.destination)
    if command == "acceptance":
        from .evidence import capture

        return capture(options.destination)
    if command == "check":
        from .evidence import verify

        return verify(options.evidence)
    app = None
    if (
        command in ("desktop", "devices", "camera-test")
        or getattr(options, "source", None) == "live"
    ):
        from PySide6.QtWidgets import QApplication

        app = QApplication.instance() or QApplication([])
        if command == "camera-test":
            from .camera_test import diagnose

            if options.transport_only:
                from .live import take_photo

                height, width = take_photo(options.face_device, transport_only=True)
                return {
                    "outcome": "frame_delivered",
                    "source": "live",
                    "channel": "face",
                    "frames": 1,
                    "width": width,
                    "height": height,
                    "pixels_read": False,
                    "raw_retention": False,
                    "profile_created": False,
                }
            if options.permission_only:
                from .live import camera_permission, cameras

                require(options.face_device in cameras(), "device_changed")
                camera_permission()
                return {"outcome": "camera_permission_granted", "frames": 0}

            return diagnose(options.face_device, options.inert_target)
        if command == "devices":
            from .live import devices

            return devices()
        if command == "desktop":
            from .desktop import start

            return start(app, options.vault)
    if command in ("enroll", "verify"):
        request = Request(options.claim, options.mode, options.consent, options.evaluate)
        if command == "enroll":
            request = Consent(
                options.claim,
                options.mode,
                options.consent,
                options.hours,
                options.evaluate,
                options.allow_single,
            )
        request.check()
        sensors = inputs(options)
    elif command == "summary":
        for name in options.claims:
            validate_claim(name)
    else:
        validate_claim(options.claim)
    model = GeometryModel() if command in ("enroll", "verify") else None
    with Vault(platform_keys(), options.vault).session() as vault:
        lab = Lab(vault, model)
        if command == "enroll":
            return lab.enroll(request, sensors)
        if command == "verify":
            return lab.verify(request, sensors)
        if command == "erase":
            return lab.erase(options.claim)
        if command == "audit":
            return lab.audit(options.claim)
        return lab.summary(options.claims)


def main(argv=None):
    options = parser().parse_args(argv)
    try:
        result = execute(options)
        print(json.dumps(result, allow_nan=False, indent=2))
        return 3 if result.get("outcome") in ("abstain", "rejected") else 0
    except Fault as error:
        print(json.dumps({"error": error.code, "detail": str(error)}), file=sys.stderr)
        return 2
    except (OSError, ValueError, TypeError, KeyError, RuntimeError) as error:
        print(
            json.dumps({"error": "operation_failed", "type": type(error).__name__}), file=sys.stderr
        )
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
