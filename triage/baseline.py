"""A diagnosis without AI: fixed text patterns.

The agent has to beat this to be worth its cost. It also runs without an API key.
"""

from __future__ import annotations

import re

from triage.agent import Result
from triage.sources import BuildSource

RULES = [
    ("link_error", "undefined reference to"),
    ("memory_error", "ERROR: AddressSanitizer"),
    ("compile_error", " error: "),
    ("test_assertion", ": Failure"),
]


def diagnose(source: BuildSource) -> Result:
    lines = source.log().splitlines()
    for category, pattern in RULES:
        for number, line in enumerate(lines):
            if pattern in line:
                # Blame the first project file mentioned from here on.
                match = re.search(r"cpp/[\w/.]+\.[ch]pp", "\n".join(lines[number:]))
                return _result(category, match.group() if match else "unknown", line)
    return _result("unknown", "unknown", lines[-1] if lines else "")


def _result(category: str, file: str, evidence: str) -> Result:
    diagnosis = {
        "category": category,
        "root_cause": "Matched a text pattern, no analysis done.",
        "file": file,
        "evidence": evidence.strip(),
        "suggested_fix": "None",
        "confidence": "low",
    }
    return Result(diagnosis, turns=0, input_tokens=0, output_tokens=0)
