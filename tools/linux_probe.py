"""Integration probe for a disposable Linux runner inside a private D-Bus session."""

import json
from pathlib import Path
import secrets
import sqlite3
import subprocess
import sys
import tempfile

from duet.keys import SecretService
from duet.live import call_reader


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
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
