"""Build a local, consent-aware launcher for the current Python environment."""

from pathlib import Path
import plistlib
import subprocess
import sys
import sysconfig
import tempfile


def main():
    if sys.platform != "darwin" or sys.prefix == sys.base_prefix:
        raise SystemExit("Use the project virtual environment on macOS")
    root = Path(__file__).resolve().parents[1]
    apps = root / "work"
    apps.mkdir(exist_ok=True)
    output = apps / "Duet Verify.app"
    if output.exists():
        raise SystemExit("The launcher already exists. Use a new build directory.")
    with tempfile.TemporaryDirectory(dir=apps) as tmp:
        app = Path(tmp) / output.name
        contents = app / "Contents"
        executable = contents / "MacOS" / "Duet Verify"
        executable.parent.mkdir(parents=True)
        info = {
            "CFBundleExecutable": executable.name,
            "CFBundleIdentifier": "org.aneesh495.duet.verify",
            "CFBundleName": "Duet Verify",
            "CFBundlePackageType": "APPL",
            "CFBundleVersion": "1",
            "CFBundleShortVersionString": "0.1.0",
            "NSCameraUsageDescription": "Duet Verify captures a single frame for an explicitly requested lab test.",
        }
        (contents / "Info.plist").write_bytes(plistlib.dumps(info))
        code = r"""
#include <Python.h>
#include <stdlib.h>
int main(int argc, char **argv) {
    char **arguments = calloc((size_t)argc + 4, sizeof(char *));
    if (!arguments) return 1;
    arguments[0] = PYTHON;
    arguments[1] = "-I";
    arguments[2] = "-m";
    arguments[3] = "duet.cli";
    for (int i = 1; i < argc; ++i) arguments[i + 3] = argv[i];
    if (argc == 1) arguments[4] = "desktop";
    int status = Py_BytesMain(argc == 1 ? 5 : argc + 3, arguments);
    free(arguments);
    return status;
}
"""
        launcher = Path(tmp) / "launcher.c"
        launcher.write_text(code)
        subprocess.run(
            [
                "clang",
                "-I" + sysconfig.get_path("include"),
                "-DPYTHON=" + str('"' + sys.executable + '"'),
                str(launcher),
                "-L" + sysconfig.get_config_var("LIBDIR"),
                "-lpython3.13",
                "-o",
                str(executable),
            ],
            check=True,
            timeout=60,
        )
        subprocess.run(["codesign", "--sign", "-", str(app)], check=True, timeout=30)
        app.rename(output)
    print(output)


if __name__ == "__main__":
    main()
