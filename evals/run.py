"""Score the agent on failures whose cause is known: python evals/run.py [--baseline] [--runs 3]"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from triage import baseline  # noqa: E402
from triage.agent import TriageError, diagnose  # noqa: E402
from triage.sources import SavedCase  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", action="store_true", help="score the text patterns instead of the AI")
    parser.add_argument("--runs", type=int, default=1, help="repeat each case; answers can vary between runs")
    args = parser.parse_args()
    if not args.baseline and not os.environ.get("ANTHROPIC_API_KEY"):
        print("ANTHROPIC_API_KEY is not set. Set it, or add --baseline.", file=sys.stderr)
        return 2

    rows = []
    for folder in sorted(path.parent for path in HERE.glob("cases/*/expected.json")):
        expected = json.loads((folder / "expected.json").read_text(encoding="utf-8"))
        for _ in range(args.runs):
            row = {"case": folder.name, "category_ok": False, "file_ok": False, "tokens": 0}
            try:
                source = SavedCase(folder)
                result = baseline.diagnose(source) if args.baseline else diagnose(source)
                row["category_ok"] = result.diagnosis["category"] == expected["category"]
                row["file_ok"] = result.diagnosis["file"] in expected["files"]
                row["tokens"] = result.input_tokens + result.output_tokens
                row["diagnosis"] = result.diagnosis
            except TriageError as error:
                row["error"] = str(error)
            rows.append(row)
            print(
                f"{row['case']:<16} category {'ok  ' if row['category_ok'] else 'MISS'}  "
                f"file {'ok  ' if row['file_ok'] else 'MISS'}  {row['tokens']:>7} tokens  {row.get('error', '')}"
            )

    print(f"\ncategory {sum(r['category_ok'] for r in rows)}/{len(rows)}   file {sum(r['file_ok'] for r in rows)}/{len(rows)}")
    results = HERE / "results"
    results.mkdir(exist_ok=True)
    name = f"{datetime.now():%Y%m%d-%H%M%S}-{'baseline' if args.baseline else 'agent'}.json"
    (results / name).write_text(json.dumps(rows, indent=2), encoding="utf-8")
    print(f"details: evals/results/{name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
