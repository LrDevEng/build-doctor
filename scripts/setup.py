"""One-time setup: python scripts/setup.py

Creates local passwords, the first git commit and one branch per broken build.
Safe to run again: it keeps whatever already exists.
"""

from __future__ import annotations

import json
import secrets
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
ENV_FILE = REPO / "jenkins" / ".env"


def git(*args: str, cwd: Path = REPO, check: bool = True) -> subprocess.CompletedProcess:
    done = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, encoding="utf-8")
    if check and done.returncode != 0:
        sys.exit(f"git {' '.join(args)} failed:\n{done.stderr or done.stdout}")
    return done


def create_env_file() -> None:
    if ENV_FILE.exists():
        print("jenkins/.env already exists, keeping it")
        return
    ENV_FILE.write_text(
        "# Local passwords. Ignored by git, never commit this file.\n"
        f"JENKINS_ADMIN_PASSWORD={secrets.token_hex(12)}\n"
        f"JENKINS_TRIAGE_PASSWORD={secrets.token_hex(12)}\n"
        "# Copied from the Jenkins page of cpp-agent, see docs/GUIDE.md step 5.\n"
        "JENKINS_AGENT_SECRET=\n",
        encoding="utf-8",
    )
    print("created jenkins/.env with random passwords")


def create_repository() -> None:
    if not (REPO / ".git").exists():
        git("init", "-b", "main")
    if git("rev-parse", "--verify", "main", check=False).returncode != 0:
        git("add", ".")
        git("commit", "-m", "Start build-doctor")
        print("created the first commit on main")


def create_branches() -> None:
    for case in sorted(path.parent for path in (REPO / "evals" / "cases").glob("*/change.patch")):
        name = case.name
        if git("rev-parse", "--verify", f"refs/heads/{name}", check=False).returncode == 0:
            print(f"branch {name} already exists, keeping it")
            continue
        message = json.loads((case / "expected.json").read_text(encoding="utf-8"))["commit_message"]
        with tempfile.TemporaryDirectory() as tmp:
            # A worktree is a second checkout, so your own files stay untouched.
            work = Path(tmp) / name
            git("worktree", "add", "-b", name, str(work), "main")
            try:
                git("apply", "--index", str(case / "change.patch"), cwd=work)
                git("commit", "-m", message, cwd=work)
            finally:
                git("worktree", "remove", "--force", str(work))
        print(f"created branch {name}")


if __name__ == "__main__":
    if shutil.which("git") is None:
        sys.exit("git is not installed")
    for key in ("user.name", "user.email"):
        if not git("config", key, check=False).stdout.strip():
            sys.exit(f'git does not know who you are yet. Run: git config --global {key} "..."')
    create_env_file()
    create_repository()
    create_branches()
    print("done")
