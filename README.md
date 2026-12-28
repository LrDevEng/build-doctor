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
| `rename-size` | Compiler error | category and file | 3/3 category and file |
| `add-median` | Linker error | category only | 3/3 category and file |
| `faster-wrap` | Memory error | category and file | 3/3 category and file |

Agent: Claude Haiku 5.5, three runs per case (`python evals/run.py --runs 3`), 2026-12-28, about
120,000 tokens in total. An earlier version missed 2 of 9 runs by hitting the 12-turn limit. Later
step logs showed the model putting the `file` field inside another field's text, so its answers were
rejected. Making the API enforce the schema (`strict`) cut rejected answers from 27 to 0 and tokens by 78%.

The baseline matches text patterns. It blames the test file for the linker error, while the real
cause is a missing entry in `CMakeLists.txt`.

## More

- [Step-by-step guide](docs/GUIDE.md)
- [Architecture and design decisions](docs/ARCHITECTURE.md)
