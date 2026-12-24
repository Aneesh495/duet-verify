"""Integration probe for a disposable Linux runner inside a private D-Bus session."""

import json
import hashlib
import io
import os
import socket
import struct
import time
from pathlib import Path
import secrets
import sqlite3
import subprocess
import sys
import tempfile

from duet.keys import SecretService
from duet.live import call_reader, decode_reader
from PIL import Image
import numpy as np


def cli(root, *args):
    cmd = [sys.executable, "-I", "-m", "duet.cli", "--vault", str(root), *args]
    result = subprocess.run(cmd, capture_output=True, timeout=30)
    return result.returncode, json.loads(result.stdout or result.stderr)


def check(root):
    claim = "isolated-test"
    inputs = ["--source", "synthetic", "--subject", "17", "--consent"]
    code, enrolled = cli(root, "enroll", claim, *inputs, "--sample", "0")
    if code or enrolled.get("outcome") != "enrolled":
        raise RuntimeError(f"Enrollment failed: {enrolled.get('error')}")
    with sqlite3.connect(root / "vault.sqlite") as db:
        key_id, blob = db.execute("SELECT key_id,ciphertext FROM profiles").fetchone()
    keys = SecretService()
    try:
        if len(keys.get(key_id)) != 32 or b"templates" in blob or b"isolated-test" in blob:
            raise RuntimeError("Invalid storage")
        code, match = cli(root, "verify", claim, *inputs, "--sample", "1")
        if code or match.get("outcome") != "match":
            raise RuntimeError("Cross-process check failed")
    finally:
        code, erased = cli(root, "erase", claim)
        if code or erased.get("outcome") != "erased" or keys.get(key_id) is not None:
            raise RuntimeError("Key retirement failed")
    code, denied = cli(root, "verify", claim, *inputs, "--sample", "2")
    if code != 2 or denied.get("error") != "unknown_claim":
        raise RuntimeError("Deleted profile is still visible")
    return {
        "schema": 1,
        "platform": "linux-x86_64",
        "source": "synthetic",
        "store": "GNOME Keyring via Secret Service",
        "restart": "match",
        "retired": True,
        "after_erase": denied["error"],
        "reader_count": len(call_reader()),
    }


def virtual_capture(root):
    # Use the upstream libfprint test fixture and a private virtual device.
    path = root / "virtual-image.sock"
    os.environ["FP_VIRTUAL_IMAGE"] = str(path)
    devices = call_reader()
    if len(devices) != 1:
        raise RuntimeError("Expected one virtual image device")
    device = next(iter(devices))
    image = Path(sys.argv[1]).read_bytes()
    if (
        hashlib.sha256(image).hexdigest()
        != "b957788d60d4d7f5527d455fa558707d127bed502118d4db3f8a44ac62b7ccda"
    ):
        raise RuntimeError("Upstream fixture changed")
    with Image.open(io.BytesIO(image)) as png:
        expected = np.pad(np.asarray(png.getchannel("A")), ((0, 2), (0, 2)))
    height, width = expected.shape
    process = subprocess.Popen(
        [sys.executable, "-I", "-m", "duet.reader", device],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as source:
            deadline = time.monotonic() + 6
            while True:
                try:
                    source.connect(str(path))
                    break
                except (FileNotFoundError, ConnectionRefusedError):
                    if process.poll() is not None or time.monotonic() >= deadline:
                        raise RuntimeError("Virtual reader unavailable")
                    time.sleep(0.05)
            source.sendall(struct.pack("ii", width, height) + expected.tobytes())
            data, error = process.communicate(timeout=10)
            if process.returncode:
                raise RuntimeError(
                    f"libfprint capture failed ({process.returncode}): {error.decode()[-1600:]}"
                )
    finally:
        if process.poll() is None:
            process.kill()
            process.wait(timeout=5)
    decoded = decode_reader(data)
    if not (decoded == expected).all():
        raise RuntimeError("Virtual image mismatch")
    return {
        "source": "libfprint virtual image",
        "width": width,
        "height": height,
        "pixel_match": True,
    }


def main():
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(
            ["gnome-keyring-daemon", "--unlock", "--components=secrets"],
            input=secrets.token_bytes(32).hex().encode(),
            capture_output=True,
            timeout=15,
            check=True,
        )
        result = check(Path(tmp))
        result["virtual_reader"] = virtual_capture(Path(tmp))
    result["revision"] = os.environ.get("GITHUB_SHA", "unversioned")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
