# build-doctor

An AI agent (Python, `triage/`) that diagnoses failed C++ builds (`cpp/`) from Jenkins.

## Commands
- Setup: `pip install -e ".[dev]"`, then `python scripts/setup.py`
- Before finishing any change: `python scripts/check.py` must pass
- One test: `python -m pytest tests/test_triage.py -k <name>`
- Score without AI: `python evals/run.py --baseline`
- Start Jenkins: `docker compose -f jenkins/compose.yaml up -d --build`

## Boundaries
- Never read or commit `jenkins/.env`.
- `python evals/run.py` and `python -m triage` without `--baseline` call a paid API: ask first.
- Do not fix the bugs in `evals/cases/*/change.patch` or on the branches made from them. They are broken on purpose.
- Never edit `build.log` or `junit.xml` by hand; regenerate them with `scripts/capture_case.py`.
- Never give the model access to `evals/`: it holds the expected answers.
- The owner is learning. Explain the reason for a change, and keep it small.

## Gotchas
- Changing files in `cpp/` or `CMakeLists.txt` can stop the case patches from applying. `check.py` catches this.
- The build commands exist in both `Jenkinsfile` and `scripts/capture_case.py`. Keep them the same.
- Jenkins builds committed code, not your working folder.

## Read when relevant
- How the parts connect: `docs/ARCHITECTURE.md`
- Walkthrough and next steps: `docs/GUIDE.md`
