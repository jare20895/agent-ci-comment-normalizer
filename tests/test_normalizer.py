from __future__ import annotations

import json
from pathlib import Path

import pytest

from agent_ci_comment_normalizer.cli import main
from agent_ci_comment_normalizer.normalizer import NormalizeError, normalize_ci_log

FIXTURES = Path(__file__).resolve().parent.parent / "examples"


def test_normalize_pytest_failure_fixture() -> None:
    fixture = FIXTURES / "pytest_failure.log"
    summary = normalize_ci_log(fixture, fixture.read_text(encoding="utf-8"))
    assert summary.status == "failed"
    assert summary.counts["failed"] == 1
    assert summary.counts["passed"] == 12
    assert summary.duration == "3.21s"
    assert any("AssertionError" in failure for failure in summary.failures)
    assert summary.actions


def test_normalize_github_actions_warning_fixture() -> None:
    fixture = FIXTURES / "gha_warning.log"
    summary = normalize_ci_log(fixture, fixture.read_text(encoding="utf-8"))
    assert summary.status == "passed"
    assert summary.counts["passed"] == 18
    assert summary.warnings == ["cache miss for key linux-py310"]


def test_empty_log_raises() -> None:
    with pytest.raises(NormalizeError):
        normalize_ci_log("empty.log", " \n\t\n")


def test_markdown_output_contains_sections() -> None:
    fixture = FIXTURES / "pytest_failure.log"
    markdown = normalize_ci_log(fixture, fixture.read_text(encoding="utf-8")).to_markdown()
    assert "# CI Summary:" in markdown
    assert "## Failures" in markdown
    assert "## Suggested Agent Actions" in markdown


def test_json_output_is_machine_readable() -> None:
    fixture = FIXTURES / "gha_warning.log"
    payload = normalize_ci_log(fixture, fixture.read_text(encoding="utf-8")).to_json()
    data = json.loads(payload)
    assert data["status"] == "passed"
    assert data["warnings"] == ["cache miss for key linux-py310"]


def test_cli_writes_json_file(tmp_path: Path) -> None:
    output = tmp_path / "summary.json"
    exit_code = main(
        [
            "summarize",
            str(FIXTURES / "gha_warning.log"),
            "--format",
            "json",
            "--output",
            str(output),
        ]
    )
    assert exit_code == 0
    data = json.loads(output.read_text(encoding="utf-8"))
    assert data["headline"] == "CI passed with 18 passing checks and 1 warning."


def test_cli_missing_file_exits() -> None:
    with pytest.raises(SystemExit) as exc:
        main(["summarize", "missing.log"])
    assert exc.value.code == 2


def test_cli_empty_log_exits(tmp_path: Path) -> None:
    empty_log = tmp_path / "empty.log"
    empty_log.write_text("", encoding="utf-8")
    with pytest.raises(SystemExit) as exc:
        main(["summarize", str(empty_log)])
    assert exc.value.code == 2
