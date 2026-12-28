"""Command line: python -m triage case <name>  |  python -m triage jenkins <branch>"""

from __future__ import annotations

import argparse
import os
import sys

from triage import baseline
from triage.agent import TriageError, diagnose
from triage.sources import REPO, JenkinsBuild, SavedCase, SourceError


def show_step(turn: int, tool: str, args: dict, is_error: bool) -> None:
    if tool == "submit_diagnosis":
        args = {}
    details = ", ".join(f"{key}={value!r}" for key, value in args.items())
    print(f"  [{turn}] {tool}({details}){'  -> rejected' if is_error else ''}", file=sys.stderr)


def main() -> int:
    parser = argparse.ArgumentParser(prog="triage", description=__doc__)
    parser.add_argument("--baseline", action="store_true", help="use text patterns instead of AI (free)")
    commands = parser.add_subparsers(dest="command", required=True)
    case = commands.add_parser("case", help="diagnose a saved failure")
    case.add_argument("name")
    live = commands.add_parser("jenkins", help="diagnose a build in Jenkins")
    live.add_argument("branch")
    live.add_argument("--job", default="sensorlib")
    live.add_argument("--build", default="lastCompletedBuild", help="build number, default: the latest")
    args = parser.parse_args()

    if not args.baseline and not os.environ.get("ANTHROPIC_API_KEY"):
        print("ANTHROPIC_API_KEY is not set. Set it, or add --baseline to run without AI.", file=sys.stderr)
        return 2

    try:
        if args.command == "case":
            source = SavedCase(REPO / "evals" / "cases" / args.name)
        else:
            source = JenkinsBuild(args.job, args.branch, args.build)
        result = baseline.diagnose(source) if args.baseline else diagnose(source, on_step=show_step)
    except (SourceError, TriageError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1

    for key in ("category", "file", "root_cause", "evidence", "suggested_fix", "confidence"):
        print(f"{key.replace('_', ' ').capitalize() + ':':<15}{result.diagnosis[key]}")
    print(f"\n{result.turns} turns, {result.input_tokens} input + {result.output_tokens} output tokens")
    return 0


if __name__ == "__main__":
    sys.exit(main())
