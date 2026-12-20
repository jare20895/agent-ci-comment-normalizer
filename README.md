# agent-ci-comment-normalizer

`agent-ci-comment-normalizer` is a local Python CLI that turns noisy CI log text into compact summaries an agent can post back to a pull request or task thread.

## Safe Public Boundary

- Log summarizer only.
- No CI orchestration, reruns, job control, or account integration.
- Local files in, Markdown or JSON summaries out.

## What It Accepts

V1 accepts one plain-text CI log file. The parser is deterministic and tuned for common patterns such as:

- `pytest` result summaries
- GitHub Actions `::warning::` and `::error::` lines
- `##[error]` and `##[warning]` workflow annotations
- assertion and traceback-style failure lines

## Installation

```bash
python -m pip install -e .
```

## Usage

```bash
ci-comment-normalizer summarize examples/pytest_failure.log
ci-comment-normalizer summarize examples/gha_warning.log --format json
ci-comment-normalizer summarize examples/lint_failure.log --max-items 3
```

Write to a file:

```bash
ci-comment-normalizer summarize examples/pytest_failure.log \
  --output examples/generated_summary.md
```

## Output Contract

Markdown output includes:

- overall status
- compact headline
- normalized line count
- parsed duration and result counts when present
- top failure lines
- top warning lines
- suggested next actions for an agent

JSON output uses the same fields in a machine-readable structure:

```json
{
  "source": "pytest_failure.log",
  "status": "failed",
  "headline": "CI failed; primary failure: AssertionError: assert [] == ['missing job name']",
  "duration": "3.21s",
  "counts": {
    "failed": 1,
    "passed": 12,
    "exit_code": 1
  },
  "failures": [
    "AssertionError: assert [] == ['missing job name']"
  ],
  "warnings": [],
  "actions": [
    "Inspect the failing assertion and compare expected versus actual values.",
    "Link this summary in the PR thread and attach the raw failing log for deeper triage."
  ],
  "raw_line_count": 13,
  "normalized_line_count": 11
}
```

## Examples

- [examples/pytest_failure.log](examples/pytest_failure.log)
- [examples/gha_warning.log](examples/gha_warning.log)
- [examples/lint_failure.log](examples/lint_failure.log)
- [examples/expected_failure_summary.md](examples/expected_failure_summary.md)

## Non-Goals

- live GitHub, Azure DevOps, or other CI API integration
- comment posting or PR mutation
- log streaming, chunk stitching, or multi-job correlation
- flaky test classification or root-cause inference beyond lightweight heuristics
