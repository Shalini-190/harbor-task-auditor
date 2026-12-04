# Harbor Task Auditor (`harbor-audit`)

Static grader-integrity auditor, Harbor harness pitfall scanner, and live `nop` (`0%`) vs `oracle` (`100%`) task verification suite, accompanied by two terminal engineering benchmark tasks.

## Why This Exists

Automated agent benchmarks frequently suffer from **environment leaks** (pre-solved images, swallowed `pytest` exit codes, `/tests` volume collisions, CRLF shell scripts) and **false-positive graders** (tests that only check file existence, swallow exceptions via `except Exception: pass`, rely on mocks, or contain zero real assertions).

`harbor-task-auditor` catches both classes of failures statically via AST and shell/Docker inspection before a task runs, then verifies `nop` fails (`exit != 0`) and `solution/solve.sh` passes (`exit == 0`) in an isolated sandbox workspace.

## Checks Implemented (`BaseCheck` Protocol)

1. **`HarborStructureCheck` (`structure` phase)**
   - Enforces lowercase `[a-z0-9_-]` task directory names (uppercase breaks Harbor Docker builds)
   - Verifies required Harbor files (`task.toml`, `instruction.md`, `environment/Dockerfile`, `solution/solve.sh`, `tests/test.sh`, `tests/test_*.py`)
   - Validates `task.toml` metadata, timeouts, instruction clarity, and Terminal-Bench canary GUIDs
2. **`EnvironmentPitfallCheck` (`environment` phase)**
   - Flags custom `docker-compose.yml/yaml` conflicts
   - Catches `/tests` volume collisions and `RUN pipx ensurepath` PATH failures in `Dockerfile`
   - Detects `solve.sh` / solution leaks inside container images
   - Flags `exec ... pytest` exit-code swallowing and missing `/logs/verifier/reward.txt` in `tests/test.sh`
   - Catches CRLF (`\r\n`) line endings in `.sh` scripts
3. **`GraderAstCheck` (`grader_ast` phase)**
   - Parses `tests/test_*.py` via Python's `ast` module to detect:
     - Tests with zero assertions (`GRADER_NO_ASSERTIONS`)
     - Tautologies such as `assert True` (`GRADER_TAUTOLOGY_ASSERT`)
     - Swallowed failures (`except Exception: pass`) (`GRADER_BROAD_EXCEPT_PASS`)
     - Existence-only suites lacking content/behavior assertions (`GRADER_ALL_EXISTENCE_ONLY`)
     - `unittest.mock` usage that can mask real defects (`GRADER_USES_MOCKING`)

## Included Harbor Terminal Benchmark Tasks

- **`tasks/sqlite-wal-worker-deadlock`** — Debug and fix a concurrent SQLite JSONL batch ingestion CLI suffering from writer lockups (missing WAL + busy timeout), partial-batch corruption (missing atomic transaction), and swallowed non-zero exit codes.
- **`tasks/c-parser-asan-makefile`** — Fix fixed-buffer overflow (`strcpy` bounds), missing empty-key/delimiter validation, and strict `-Wall -Wextra -Werror` compiler errors in a multi-file C parser without weakening `Makefile` flags.

## Usage

```bash
# Audit all tasks statically
python -m harbor_auditor.cli audit tasks

# Audit a single task with JSON output
python -m harbor_auditor.cli audit tasks/sqlite-wal-worker-deadlock --single --json

# Run static audit + live nop (fail) and oracle (pass) verification
python -m harbor_auditor.cli verify tasks/sqlite-wal-worker-deadlock
python -m harbor_auditor.cli verify tasks/c-parser-asan-makefile

# Run unit & live integration tests + linter
PYTHONPATH=src pytest -v
python -m ruff check src tests
```
