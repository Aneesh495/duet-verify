"""Build and exercise the wheel outside the source tree. Run only in tagged CI."""

import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def run(*args, cwd=ROOT, **kwargs):
    subprocess.run(args, cwd=cwd, check=True, timeout=240, **kwargs)


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()


def main():
    tag = os.environ["GITHUB_REF_NAME"]
    sha = os.environ["GITHUB_SHA"]
    if (
        git("rev-parse", "HEAD") != sha
        or git("rev-parse", tag + "^{commit}") != sha
        or git("status", "--porcelain")
        or os.environ["GITHUB_REF_TYPE"] != "tag"
    ):
        raise SystemExit("Expected clean checkout of the release tag")
    out = ROOT / "dist"
    out.mkdir(exist_ok=False)
    run(sys.executable, "-m", "build", "--wheel", "--no-isolation", "--outdir", out)
    (wheel,) = out.glob("*.whl")
    with tempfile.TemporaryDirectory() as temp:
        directory = Path(temp)
        env = dict(
            os.environ,
            UV_PROJECT_ENVIRONMENT=str(directory / "env"),
            DUET_REVISION=sha,
            QT_QPA_PLATFORM="offscreen",
        )
        run(
            "uv",
            "sync",
            "--locked",
            "--no-install-project",
            "--no-dev",
            "--python",
            "3.13.11",
            env=env,
        )
        bin_dir = directory / "env" / "bin"
        run("uv", "pip", "install", "--python", bin_dir / "python", "--no-deps", wheel, env=env)
        run(bin_dir / "duet", "acceptance", out / "evidence.json", cwd=directory, env=env)
        with (out / "verification.json").open("w") as stream:
            run(
                bin_dir / "duet",
                "check",
                out / "evidence.json",
                cwd=directory,
                env=env,
                stdout=stream,
            )
        result = json.loads((out / "verification.json").read_text())
        if result["revision"] != sha or result["outcome"] != "verified":
            raise SystemExit("Verification mismatch")
        rejected = subprocess.run(
            [
                bin_dir / "duet",
                "enroll",
                "probe",
                "--source",
                "synthetic",
                "--subject",
                "17",
                "--sample",
                "0",
            ],
            cwd=directory,
            env=env,
            timeout=30,
            capture_output=True,
        )
        if rejected.returncode != 2 or json.loads(rejected.stderr)["error"] != "consent_required":
            raise SystemExit("Consent check failed")
    shutil.copy(ROOT / "src/duet/assets/experiment.json", out / "experiment.json")
    shutil.copy(ROOT / "uv.lock", out / "uv.lock")
    platform = ROOT / "work/linux-platform.json"
    proof = json.loads(platform.read_text())
    if (
        proof["revision"] != sha
        or proof["retired"] is not True
        or proof["restart"] != "match"
        or proof["after_erase"] != "unknown_claim"
        or proof["virtual_reader"]["pixel_match"] is not True
    ):
        raise SystemExit("Linux platform verification mismatch")
    shutil.copy(platform, out / platform.name)
    for name in ("camera.json", "fei-face.json", "unsw-print.json", "unsw-expanded.json"):
        shutil.copy(ROOT / "docs/evidence" / name, out / name)
    notes = (
        (ROOT / "docs/preview.md")
        .read_text()
        .replace("SOURCE_SHA", sha)
        .replace("VERSION_TAG", tag)
    )
    (out / "release-notes.md").write_text(notes)
    manifest = [
        hashlib.sha256(p.read_bytes()).hexdigest() + "  " + p.name for p in sorted(out.iterdir())
    ]
    (out / "SHA256SUMS").write_text("\n".join(manifest) + "\n")


if __name__ == "__main__":
    main()
