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
| `simplify-index` | Failing test | category only | 3/3 category and file |
| `split-template` | Linker error | category only | 3/3 category and file |
| `reset-capacity` | Memory error | category and file | 3/3 category and file |

Agent: Claude Haiku 5.5, three runs per case (`python evals/run.py --runs 3`), 2026-12-30. It got 18 of
18 runs right and used about 319,000 tokens in total. The baseline gets 6 of 6 categories, but only 3 of
6 files. Six cases are still too few to say how the agent does on failures it has not seen.

The baseline matches text patterns and blames the first project file it finds after the error. That is
wrong when the error shows up far from its cause:

- `add-median`: a source file is missing from `CMakeLists.txt`.
- `split-template`: the same linker error, but the cause is a template defined in a `.cpp` file.
- `simplify-index`: the test of one class fails because of a bug in another.

In `reset-capacity` the file alone proves little, because the crash and the bug are in the same file. All
three answers also explained the real cause: a reference to memory that was already freed.

### What went wrong on the way

An early version missed 2 of 9 runs by hitting the 12-turn limit. Later step logs showed the model
writing the `file` field inside another field's text, so its answers were rejected. Making the API
enforce the schema (`strict`) cut rejected answers from 27 to 0 and tokens by 78% on the first three cases.

The habit is still there. In the latest run, 16 of 19 submitted answers contained such leaked tags, which
the code cuts off. One had an empty `file`, which the schema allows. It was rejected with a hint, and the
model corrected it on the next try.

## More

- [Step-by-step guide](docs/GUIDE.md)
- [Architecture and design decisions](docs/ARCHITECTURE.md)
