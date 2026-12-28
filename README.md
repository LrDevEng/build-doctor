# build-doctor

An AI agent that finds out why a C++ build failed in Jenkins.

It reads the build log, test report and code change, looks into source files when needed, and returns
the root cause with a quoted line of evidence. Quotes that do not exist are rejected.

## Try it

```bash
pip install -e ".[dev]"
python -m triage --baseline case add-median   # no AI, no API key
python -m triage case add-median              # needs ANTHROPIC_API_KEY
```

## Results

| Case | Failure | Baseline | Agent |
|---|---|---|---|
| `rename-size` | Compiler error | category and file | run `evals/run.py` |
| `add-median` | Linker error | category only | run `evals/run.py` |
| `faster-wrap` | Memory error | category and file | run `evals/run.py` |

The baseline matches text patterns. It blames the test file for the linker error, while the real
cause is a missing entry in `CMakeLists.txt`.

## More

- [Step-by-step guide](docs/GUIDE.md)
- [Architecture and design decisions](docs/ARCHITECTURE.md)
