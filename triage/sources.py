"""Where the evidence about a failed build comes from.

Both sources answer the same four questions, so the agent does not know or care
whether it is looking at a saved case or at a live Jenkins build.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from pathlib import Path, PurePosixPath
from typing import Protocol

import requests

REPO = Path(__file__).resolve().parent.parent

# The agent may read the C++ project, but not evals/ (the answers live there).
READABLE_DIRS = ("cpp",)
READABLE_FILES = ("CMakeLists.txt", "CMakePresets.json", "Jenkinsfile")


class SourceError(Exception):
    """A problem worth telling the model (or the user) about in plain words."""


class BuildSource(Protocol):
    def log(self) -> str: ...
    def test_report(self) -> str | None: ...
    def diff(self) -> str: ...
    def read_file(self, path: str) -> str: ...


def check_path(path: str) -> str:
    """Return a clean repo-relative path, or raise if it is off limits."""
    pure = PurePosixPath(path)
    allowed = str(pure) in READABLE_FILES or (pure.parts and pure.parts[0] in READABLE_DIRS)
    if pure.is_absolute() or ".." in pure.parts or not allowed:
        raise SourceError(f"{path!r} is not readable. Allowed: cpp/**, {', '.join(READABLE_FILES)}")
    return str(pure)


def _git(*args: str, cwd: Path = REPO) -> str:
    result = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, encoding="utf-8")
    if result.returncode != 0:
        raise SourceError(result.stderr.strip() or f"git {args[0]} failed")
    return result.stdout


class SavedCase:
    """A failure stored in evals/cases/<name>. Needs no Jenkins."""

    def __init__(self, folder: Path):
        if not (folder / "build.log").is_file():
            raise SourceError(f"no saved case in {folder}")
        self.folder = folder

    def log(self) -> str:
        return (self.folder / "build.log").read_text(encoding="utf-8")

    def test_report(self) -> str | None:
        report = self.folder / "junit.xml"
        return report.read_text(encoding="utf-8") if report.is_file() else None

    def diff(self) -> str:
        return (self.folder / "change.patch").read_text(encoding="utf-8")

    def read_file(self, path: str) -> str:
        path = check_path(path)
        # Rebuild the changed source tree: current C++ project + this case's patch.
        with tempfile.TemporaryDirectory() as tmp:
            for name in READABLE_FILES:
                shutil.copy(REPO / name, tmp)
            for name in READABLE_DIRS:
                shutil.copytree(REPO / name, Path(tmp) / name)
            _git("apply", str((self.folder / "change.patch").resolve()), cwd=Path(tmp))
            target = Path(tmp) / path
            if not target.is_file():
                raise SourceError(f"{path} does not exist in this change")
            return target.read_text(encoding="utf-8")


class JenkinsBuild:
    """A finished build of a multibranch job, read through the Jenkins REST API."""

    def __init__(self, job: str, branch: str, build: str = "lastCompletedBuild"):
        settings = {**_read_env_file(REPO / "jenkins" / ".env"), **os.environ}
        base = settings.get("JENKINS_BASE_URL", "http://localhost:8080").rstrip("/")
        self.url = f"{base}/job/{job}/job/{branch}/{build}"
        self.session = requests.Session()
        self.session.auth = ("triage", settings.get("JENKINS_TRIAGE_PASSWORD", ""))
        info = self._get("/api/json?tree=number,result,building,actions[lastBuiltRevision[SHA1]]").json()
        if info.get("building"):
            raise SourceError("that build is still running")
        if info.get("result") == "SUCCESS":
            raise SourceError(f"build #{info['number']} of {branch} passed, nothing to diagnose")
        shas = [a["lastBuiltRevision"]["SHA1"] for a in info.get("actions", []) if a.get("lastBuiltRevision")]
        if not shas:
            raise SourceError("Jenkins did not record a commit for this build")
        self.sha = shas[0]

    def _get(self, path: str, missing_ok: bool = False) -> requests.Response | None:
        try:
            response = self.session.get(self.url + path, timeout=30)
        except requests.ConnectionError as error:
            raise SourceError(f"cannot reach Jenkins at {self.url}") from error
        if response.status_code == 404 and missing_ok:
            return None
        if response.status_code == 404:
            raise SourceError(f"no such build: {self.url}")
        if response.status_code in (401, 403):
            raise SourceError("Jenkins refused the triage user, check jenkins/.env")
        response.raise_for_status()
        return response

    def log(self) -> str:
        return self._get("/consoleText").text

    def test_report(self) -> str | None:
        response = self._get("/testReport/api/json", missing_ok=True)
        return response.text if response else None

    def diff(self) -> str:
        return _git("diff", f"main...{self.sha}")

    def read_file(self, path: str) -> str:
        return _git("show", f"{self.sha}:{check_path(path)}")


def _read_env_file(path: Path) -> dict[str, str]:
    if not path.is_file():
        return {}
    pairs = (line.split("=", 1) for line in path.read_text(encoding="utf-8").splitlines() if "=" in line)
    return {key.strip(): value.strip() for key, value in pairs if not key.startswith("#")}
