# Architecture

```text
git branch ──> Jenkins controller ──> cpp-agent (compiles, tests)
                      │
                      │ log, test report, commit id (REST, read-only user)
                      v
               triage/sources.py <── or a saved case from evals/cases/
                      │
               triage/tools.py      five read tools + submit_diagnosis
                      │
               triage/agent.py  <──> Claude API
                      │
                      v
                  diagnosis
```

| Part | Job |
|---|---|
| `cpp/` | `sensorlib`, the small C++ library that Jenkins builds |
| `Jenkinsfile` | The pipeline: configure, build, test |
| `jenkins/` | Three containers: controller, build worker, read-only git server |
| `triage/sources.py` | Fetches evidence from Jenkins or a saved case |
| `triage/tools.py` | What the model may do, and the checks on its answer |
| `triage/agent.py` | The loop between model and tools |
| `triage/baseline.py` | A no-AI comparison based on text patterns |
| `evals/` | Known failures with expected answers, and the scoring script |

## Design decisions

- **The loop is written by hand** instead of using a framework, because it is short and is the thing to learn here.
- **Evidence must be a real quote.** `submit_diagnosis` is rejected if the quoted line is not in the log or diff.
- **The answer's format is enforced twice.** `strict` makes the API return every field, but a field can still be
  empty or contain leaked tags. `triage/tools.py` cuts off the tags and rejects empty fields with a hint.
- **The model only reads.** It has no shell, cannot start builds, and sees only `cpp/` and the build files.
- **The triage user in Jenkins is read-only**, and the API key never enters Jenkins, where branch code runs.
- **Logs are untrusted.** A build can print text aimed at the model. With read-only tools, the worst result is a wrong diagnosis.
- **A baseline exists** so the evals show whether the AI adds anything over simple patterns.

## Local-only shortcuts

Plain HTTP on localhost, the unauthenticated `git://` protocol inside the Docker network, floating
image tags, and unpinned plugins are fine for learning. Do not copy them to a shared server.
