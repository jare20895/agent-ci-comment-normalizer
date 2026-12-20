# Validation

- [x] `python -m pytest -q`
  - Input: test suite in `tests/test_normalizer.py` against the fixture logs in `examples/`.
  - Output: `8 passed in 0.08s`.
  - Why this demonstrates correctness: covers failing pytest logs, passing logs with warnings, JSON serialization, Markdown rendering, and CLI error behavior for missing and empty files.

- [x] `python -m ruff check .`
  - Input: the full repository source and tests.
  - Output: `All checks passed!`
  - Why this demonstrates correctness: confirms the shipped Python code and tests are lint-clean.

- [x] `python -m pip install -e .`
  - Input: the local package metadata in `pyproject.toml`.
  - Output: editable package installed successfully as `agent-ci-comment-normalizer-0.1.0`.
  - Why this demonstrates correctness: verifies the manifest is internally consistent and the CLI entry point can be installed from a clean checkout.

- [x] `ci-comment-normalizer summarize examples/pytest_failure.log --output examples/generated_summary.md`
  - Input: `examples/pytest_failure.log`
  - Output: Markdown summary written to `examples/generated_summary.md`, matching `examples/expected_failure_summary.md`.
  - Why this demonstrates correctness: proves the tool extracts failure counts, headline, and actionable next steps from a noisy failing CI log.

- [x] `ci-comment-normalizer summarize examples/gha_warning.log --format json --output examples/generated_warning_summary.json`
  - Input: `examples/gha_warning.log`
  - Output: JSON summary with `status: "passed"`, `passed: 18`, and one warning for the cache miss line.
  - Why this demonstrates correctness: proves the machine-readable contract works for passing CI runs that still need a compact warning summary.

## Re-validation: restored example CI logs (2026-11-24)

The repository root `.gitignore` ignores `*.log`, so `examples/pytest_failure.log`, `examples/gha_warning.log`
and `examples/lint_failure.log` were never committed and the fixture-based tests failed on a fresh checkout. The
three logs were recreated from the golden outputs and test assertions. A project `.gitignore` re-includes them,
and `git check-ignore -v examples/*.log` reports only the `!examples/...` negation rules (lines 10-12).

- `pytest_failure.log`: 17 raw / 13 non-blank lines, `1 failed, 12 passed in 3.21s`, one
  `AssertionError: assert [] == ['missing job name']`. The output is byte-identical to
  `examples/expected_failure_summary.md` and `examples/generated_summary.md`.
- `gha_warning.log`: 6 lines, `18 passed, 1 warning in 5.10s`, `::warning::cache miss for key linux-py310`.
  The output is byte-identical to `examples/generated_warning_summary.json`.
- `lint_failure.log`: a ruff failure with `::error::` and `##[error]` annotations (no golden file existed).
  `--max-items 3` gives status `failed`, `exit_code=1`, and the lint action.
- Newer ruff (0.16.9) flagged import sorting (I001) in `tests/test_normalizer.py`. `ruff check --fix` changed
  whitespace only.

```text
$ .venv/bin/python -m pytest -q
........                                                                 [100%]
8 passed in 0.02s
$ ruff check .
All checks passed!
$ diff <(ci-comment-normalizer summarize examples/pytest_failure.log) examples/expected_failure_summary.md   # no differences
$ diff <(ci-comment-normalizer summarize examples/gha_warning.log --format json) examples/generated_warning_summary.json   # no differences
```
