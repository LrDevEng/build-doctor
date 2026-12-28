"""Run every check that needs neither Jenkins nor an API key: python scripts/check.py"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent


def run(*command: str) -> None:
    print("+", " ".join(command), flush=True)
    if subprocess.run(command, cwd=REPO).returncode != 0:
        sys.exit(f"FAILED: {' '.join(command)}")


run(sys.executable, "-m", "pytest", "-q")
if shutil.which("cmake") and shutil.which("ninja"):
    run("cmake", "--preset", "ci")
    run("cmake", "--build", "--preset", "ci")
    run("ctest", "--preset", "ci")
else:
    print("cmake or ninja not found: skipped the C++ build, Jenkins will run it")
print("OK")
