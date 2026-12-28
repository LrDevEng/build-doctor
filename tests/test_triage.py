"""Tests for the agent code. A scripted fake replaces the model, so they are free and repeatable."""

import json
import runpy
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from types import SimpleNamespace

import pytest

from triage import baseline, sources
from triage.agent import TriageError, diagnose
from triage.sources import REPO, JenkinsBuild, SavedCase, SourceError
from triage.tools import Toolbox, redact

CASES = REPO / "evals" / "cases"
GOOD = {
    "category": "link_error",
    "root_cause": "median.cpp is not compiled",
    "file": "CMakeLists.txt",
    "evidence": "collect2: error: ld returned 1 exit status",
    "suggested_fix": "add cpp/src/median.cpp to add_library",
    "confidence": "high",
}


class FakeClient:
    """Answers with a fixed list of tool calls, one per turn."""

    def __init__(self, *calls):
        self.calls = list(calls)
        self.requests = []
        self.messages = self

    def create(self, **request):
        self.requests.append({**request, "messages": list(request["messages"])})
        usage = SimpleNamespace(input_tokens=10, output_tokens=5)
        call = self.calls.pop(0) if self.calls else None
        if call is None:
            text = SimpleNamespace(type="text", text="hmm")
            return SimpleNamespace(content=[text], stop_reason="end_turn", usage=usage)
        block = SimpleNamespace(type="tool_use", id="t1", name=call[0], input=call[1])
        return SimpleNamespace(content=[block], stop_reason="tool_use", usage=usage)


@pytest.fixture
def median():
    return SavedCase(CASES / "add-median")


def test_agent_returns_diagnosis(median):
    client = FakeClient(("get_build_log", {}), ("submit_diagnosis", GOOD))
    result = diagnose(median, client=client)
    assert result.diagnosis == GOOD
    assert (result.turns, result.input_tokens) == (2, 20)
    tool_result = client.requests[1]["messages"][-1]["content"][0]
    assert "undefined reference" in tool_result["content"]


def test_invented_evidence_is_rejected(median):
    fake = {**GOOD, "evidence": "error: the moon is in the wrong phase"}
    client = FakeClient(("submit_diagnosis", fake), ("submit_diagnosis", GOOD))
    assert diagnose(median, client=client).turns == 2
    assert client.requests[1]["messages"][-1]["content"][0]["is_error"]


def test_field_inside_another_field_is_explained(median):
    garbled = {key: value for key, value in GOOD.items() if key != "file"}
    garbled["root_cause"] += '</root_cause>\n<parameter name="file">CMakeLists.txt'
    text, is_error = Toolbox(median).run("submit_diagnosis", garbled)
    assert is_error and "You put file inside the text of root_cause" in text


def test_leaked_tags_are_cut_off(median):
    cause = "std::vector<double> is not </b> closed"  # other angle brackets must survive
    leaked = {**GOOD, "root_cause": cause + '</root_cause>\n<parameter name="file">CMakeLists.txt'}
    toolbox = Toolbox(median)
    assert toolbox.run("submit_diagnosis", leaked) == ("accepted", False)
    assert toolbox.diagnosis == {**GOOD, "root_cause": cause}


def test_agent_gives_up_after_turn_limit(median):
    with pytest.raises(TriageError, match="no diagnosis"):
        diagnose(median, client=FakeClient())


def test_missed_run_is_explained(median):
    fake = {**GOOD, "evidence": "error: the moon is in the wrong phase"}
    with pytest.raises(TriageError) as caught:
        diagnose(median, client=FakeClient(("submit_diagnosis", fake)))
    assert caught.value.tokens == 12 * 15
    explain_miss = runpy.run_path(str(REPO / "evals" / "run.py"))["explain_miss"]
    row = {"category_ok": False, "file_ok": False, "error": str(caught.value), "steps": caught.value.steps}
    text = explain_miss(row, {"category": "link_error", "files": ["CMakeLists.txt"]})
    assert "the moon is in the wrong phase" in text
    assert "rejected: evidence was not found" in text
    assert "[2] no tool call, said: 'hmm'" in text


def test_wrong_answer_is_explained():
    explain_miss = runpy.run_path(str(REPO / "evals" / "run.py"))["explain_miss"]
    row = {"category_ok": True, "file_ok": False, "diagnosis": {**GOOD, "file": "cpp/tests/test_median.cpp"}}
    text = explain_miss(row, {"category": "link_error", "files": ["CMakeLists.txt"]})
    assert "file: expected CMakeLists.txt, got cpp/tests/test_median.cpp" in text
    assert "category:" not in text


@pytest.mark.parametrize("path", ["/etc/passwd", "../x", "cpp/../jenkins/.env", "evals/cases/add-median/expected.json"])
def test_private_files_are_off_limits(median, path):
    text, is_error = Toolbox(median).run("read_source_file", {"path": path})
    assert is_error and "not readable" in text


def test_source_file_includes_the_change(median):
    text, is_error = Toolbox(median).run("read_source_file", {"path": "CMakeLists.txt"})
    assert not is_error and "test_median.cpp" in text


def test_bad_tool_input_is_reported_not_raised(median):
    assert Toolbox(median).run("read_source_file", {"wrong": 1})[1]
    assert Toolbox(median).run("no_such_tool", {})[1]


def test_redact():
    assert redact("API_KEY=abc123 ok") == "API_KEY=[redacted] ok"


@pytest.mark.parametrize("name", [path.parent.name for path in CASES.glob("*/expected.json")])
def test_cases_are_complete_and_apply(name):
    case = SavedCase(CASES / name)
    expected = json.loads((CASES / name / "expected.json").read_text())
    assert baseline.diagnose(case).diagnosis["category"] == expected["category"]
    for file in expected["files"]:
        assert case.read_file(file)


@pytest.fixture
def jenkins(monkeypatch):
    """A tiny stand-in for the Jenkins REST API."""
    info = {"number": 3, "result": "FAILURE", "building": False,
            "actions": [{}, {"lastBuiltRevision": {"SHA1": "abc"}}]}

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            path = self.path.split("?")[0]
            pages = {
                "/job/sensorlib/job/add-median/lastCompletedBuild/api/json": json.dumps(info),
                "/job/sensorlib/job/add-median/lastCompletedBuild/consoleText": "a log",
            }
            self.send_response(200 if path in pages else 404)
            self.end_headers()
            self.wfile.write(pages.get(path, "").encode())

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setenv("JENKINS_BASE_URL", f"http://127.0.0.1:{server.server_port}")
    yield info
    server.shutdown()


def test_jenkins_build(jenkins, monkeypatch):
    build = JenkinsBuild("sensorlib", "add-median")
    assert (build.sha, build.log(), build.test_report()) == ("abc", "a log", None)
    calls = []
    monkeypatch.setattr(sources, "_git", lambda *args, **kw: calls.append(args) or "x")
    build.diff()
    build.read_file("cpp/a.cpp")
    assert calls == [("diff", "main...abc"), ("show", "abc:cpp/a.cpp")]


def test_jenkins_problems_are_explained(jenkins):
    with pytest.raises(SourceError, match="no such build"):
        JenkinsBuild("sensorlib", "nope")
    jenkins["result"] = "SUCCESS"
    with pytest.raises(SourceError, match="passed"):
        JenkinsBuild("sensorlib", "add-median")
