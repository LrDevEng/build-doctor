"""Build one or all saved cases and store the real log: python scripts/capture_case.py [name]

Needs cmake, ninja, a C++ compiler and GoogleTest on this machine.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
STAGES = [  # keep in step with the Jenkinsfile
    ["cmake", "--preset", "ci"],
    ["cmake", "--build", "--preset", "ci"],
    ["ctest", "--preset", "ci", "--output-junit", "junit.xml"],
]


def capture(case: Path) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp).resolve() / "sensorlib"
        work.mkdir()
        for name in ("CMakeLists.txt", "CMakePresets.json"):
            shutil.copy(REPO / name, work)
        shutil.copytree(REPO / "cpp", work / "cpp")
        subprocess.run(["git", "apply", str(case / "change.patch")], cwd=work, check=True)

        log = ""
        for command in STAGES:
            log += "+ " + " ".join(command) + "\n"
            done = subprocess.run(
                command, cwd=work, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT
            )
            log += done.stdout
            if done.returncode != 0:
                log += f"ERROR: script returned exit code {done.returncode}\nFinished: FAILURE\n"
                break
        else:
            sys.exit(f"{case.name}: the build passed, so there is no failure to save")

        def clean(text: str) -> str:
            return text.replace(str(work), "/home/jenkins/agent/workspace/sensorlib")

        (case / "build.log").write_text(clean(log), encoding="utf-8")
        report = work / "build" / "junit.xml"
        (case / "junit.xml").unlink(missing_ok=True)
        if report.is_file():
            (case / "junit.xml").write_text(clean(report.read_text(encoding="utf-8")), encoding="utf-8")
    print(f"{case.name}: saved a {len(log.splitlines())}-line log")


if __name__ == "__main__":
    names = sys.argv[1:] or sorted(p.name for p in (REPO / "evals" / "cases").iterdir() if p.is_dir())
    for name in names:
        capture(REPO / "evals" / "cases" / name)
