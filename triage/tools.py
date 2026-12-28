"""The tools the model can call, and the code that runs them."""

from __future__ import annotations

import re

from triage.sources import BuildSource, SourceError

CATEGORIES = ["compile_error", "link_error", "memory_error", "test_assertion", "environment", "unknown"]
MAX_LINES = 150
MAX_CHARS = 20_000

TOOLS = [
    {
        "name": "get_build_log",
        "description": f"Read part of the build log with line numbers, at most {MAX_LINES} lines per call. "
        "Without arguments it returns the end of the log.",
        "input_schema": {
            "type": "object",
            "properties": {"start_line": {"type": "integer", "description": "First line to read, from 1."}},
        },
    },
    {
        "name": "search_build_log",
        "description": "Find log lines containing a text (plain text, ignores case). "
        "Useful for the FIRST error in a long log, which is often the real cause.",
        "input_schema": {
            "type": "object",
            "properties": {"text": {"type": "string"}},
            "required": ["text"],
        },
    },
    {
        "name": "get_test_results",
        "description": "Get the test report. Says so if the build failed before any test ran.",
        "input_schema": {"type": "object", "properties": {}},
    },
    {
        "name": "get_commit_diff",
        "description": "Get the code change that was being built, compared with main.",
        "input_schema": {"type": "object", "properties": {}},
    },
    {
        "name": "read_source_file",
        "description": "Read a project file as it was in this build, e.g. CMakeLists.txt or cpp/src/x.cpp.",
        "input_schema": {
            "type": "object",
            "properties": {"path": {"type": "string"}},
            "required": ["path"],
        },
    },
    {
        "name": "submit_diagnosis",
        "description": "Hand in the final diagnosis. Call this once, when the evidence supports it.",
        "strict": True,  # the API enforces the schema, so no field can be left out
        "input_schema": {
            "type": "object",
            "additionalProperties": False,  # required by strict
            "properties": {
                "category": {"type": "string", "enum": CATEGORIES},
                "root_cause": {"type": "string", "description": "What went wrong and why, in 1-3 sentences."},
                "file": {"type": "string", "description": "Repo-relative path of the file that needs the fix."},
                "evidence": {
                    "type": "string",
                    "description": "One line copied exactly from the log or diff, without its line number.",
                },
                "suggested_fix": {"type": "string"},
                "confidence": {"type": "string", "enum": ["low", "medium", "high"]},
            },
            "required": ["category", "root_cause", "file", "evidence", "suggested_fix", "confidence"],
        },
    },
]

_SECRETS = re.compile(r"(?i)\b(password|passwd|token|secret|api[_-]?key)(\s*[=:]\s*)\S+")

# The model sometimes writes tool-call tags into a field's text. Only our own field names count, so C++ is safe.
_LEAKED_TAG = re.compile(rf"\s*(</({'|'.join(TOOLS[-1]['input_schema']['required'])})>|<parameter name=\").*", re.DOTALL)


def redact(text: str) -> str:
    """Hide obvious secrets before text leaves this machine. A safety net, not a guarantee."""
    return _SECRETS.sub(r"\1\2[redacted]", text)


def _squash(text: str) -> str:
    return " ".join(text.split())


class Toolbox:
    def __init__(self, source: BuildSource):
        self.source = source
        self.diagnosis: dict | None = None

    def run(self, name: str, args: dict) -> tuple[str, bool]:
        """Run one tool. Returns (text for the model, whether it is an error)."""
        handler = getattr(self, f"_tool_{name}", None)
        if handler is None:
            return f"unknown tool {name}", True
        try:
            text = redact(handler(**args))
            if len(text) > MAX_CHARS:
                text = text[:MAX_CHARS] + "\n(cut off here, the rest is not shown)"
            return text, False
        except (SourceError, TypeError, ValueError) as error:
            return str(error), True

    def _lines(self) -> list[str]:
        return self.source.log().splitlines()

    def _tool_get_build_log(self, start_line: int | None = None) -> str:
        lines = self._lines()
        start = max(1, start_line if start_line is not None else len(lines) - MAX_LINES + 1)
        chunk = lines[start - 1 : start - 1 + MAX_LINES]
        body = "\n".join(f"{number}: {line}" for number, line in enumerate(chunk, start))
        return f"(log has {len(lines)} lines)\n{body}"

    def _tool_search_build_log(self, text: str) -> str:
        if not text.strip():
            raise ValueError("search text is empty")
        hits = [f"{n}: {line}" for n, line in enumerate(self._lines(), 1) if text.lower() in line.lower()]
        return f"{len(hits)} matching lines\n" + "\n".join(hits[:40])

    def _tool_get_test_results(self) -> str:
        return self.source.test_report() or "No test report: the build failed before any test ran."

    def _tool_get_commit_diff(self) -> str:
        return self.source.diff() or "No difference from main."

    def _tool_read_source_file(self, path: str) -> str:
        return self.source.read_file(path)

    def _tool_submit_diagnosis(self, **diagnosis: str) -> str:
        required = TOOLS[-1]["input_schema"]["required"]
        clean = {key: _LEAKED_TAG.sub("", str(value)) for key, value in diagnosis.items()}
        missing = [key for key in required if not clean.get(key, "").strip()]
        if missing:
            message = f"missing fields: {', '.join(missing)}"
            # Seen in evals: a field written as a tag inside another field's text. Say so, or the model repeats it.
            for key in missing:
                for other, value in diagnosis.items():
                    if f'<parameter name="{key}">' in str(value):
                        message += f". You put {key} inside the text of {other}; send it as its own field, without tags"
            raise ValueError(message)
        diagnosis = clean
        if diagnosis["category"] not in CATEGORIES:
            raise ValueError(f"category must be one of {CATEGORIES}")
        # The key guardrail: a quote that is not in the material is rejected.
        material = _squash(redact(self.source.log()) + "\n" + redact(self.source.diff()))
        quote = _squash(diagnosis["evidence"])
        if len(quote) < 10 or quote not in material:
            raise ValueError("evidence was not found in the log or diff; copy one line exactly")
        self.diagnosis = diagnosis
        return "accepted"
