from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path

ANSI_ESCAPE_RE = re.compile(r"\x1B\[[0-?]*[ -/]*[@-~]")
WHITESPACE_RE = re.compile(r"\s+")

FAILURE_PATTERNS = [
    re.compile(r"::error::(?P<message>.+)"),
    re.compile(r"##\[error\](?P<message>.+)"),
    re.compile(r"^ERROR:\s*(?P<message>.+)"),
    re.compile(r"^E\s+(?P<message>.+)"),
    re.compile(r"^FAILED\s+(?P<message>.+)"),
    re.compile(r"^(?P<message>.+\bAssertionError\b.+)$"),
    re.compile(r"^(?P<message>.+\bTraceback \(most recent call last\):.*)$"),
]

WARNING_PATTERNS = [
    re.compile(r"::warning::(?P<message>.+)"),
    re.compile(r"##\[warning\](?P<message>.+)"),
    re.compile(r"^WARNING:\s*(?P<message>.+)"),
]

PYTEST_SUMMARY_RE = re.compile(
    r"=+\s*(?P<body>.+?)\s+in\s+(?P<duration>[0-9.]+s)\s*=+$"
)
COUNT_RE = re.compile(r"(?P<count>\d+)\s+(?P<label>passed|failed|skipped|error|errors|warnings?)")
EXIT_CODE_RE = re.compile(r"Process completed with exit code (?P<code>\d+)")


@dataclass(slots=True)
class LogSummary:
    source: str
    status: str
    headline: str
    duration: str | None
    counts: dict[str, int]
    failures: list[str]
    warnings: list[str]
    actions: list[str]
    raw_line_count: int
    normalized_line_count: int

    def to_dict(self) -> dict[str, object]:
        return asdict(self)

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), indent=2)

    def to_markdown(self) -> str:
        lines = [
            f"# CI Summary: {self.source}",
            "",
            f"- Status: `{self.status}`",
            f"- Headline: {self.headline}",
            f"- Lines inspected: `{self.normalized_line_count}` normalized from `{self.raw_line_count}` raw",
        ]
        if self.duration:
            lines.append(f"- Duration: `{self.duration}`")
        if self.counts:
            count_text = ", ".join(f"{key}={value}" for key, value in sorted(self.counts.items()))
            lines.append(f"- Counts: `{count_text}`")
        lines.extend(["", "## Failures"])
        if self.failures:
            lines.extend(f"- {item}" for item in self.failures)
        else:
            lines.append("- None")
        lines.extend(["", "## Warnings"])
        if self.warnings:
            lines.extend(f"- {item}" for item in self.warnings)
        else:
            lines.append("- None")
        lines.extend(["", "## Suggested Agent Actions"])
        lines.extend(f"- {item}" for item in self.actions)
        return "\n".join(lines) + "\n"


class NormalizeError(ValueError):
    """Raised when a CI log cannot be normalized."""


def _clean_line(line: str) -> str:
    stripped = ANSI_ESCAPE_RE.sub("", line).strip()
    return WHITESPACE_RE.sub(" ", stripped)


def _collect_matches(lines: list[str], patterns: list[re.Pattern[str]], limit: int) -> list[str]:
    matches: list[str] = []
    seen: set[str] = set()
    for line in lines:
        for pattern in patterns:
            match = pattern.search(line)
            if not match:
                continue
            message = match.group("message").strip()
            if message.startswith("E "):
                message = message[2:].strip()
            if message and message not in seen:
                seen.add(message)
                matches.append(message)
                if len(matches) >= limit:
                    return matches
    return matches


def _extract_counts(lines: list[str]) -> tuple[dict[str, int], str | None]:
    counts: dict[str, int] = {}
    duration: str | None = None
    for line in lines:
        summary = PYTEST_SUMMARY_RE.search(line)
        if not summary:
            continue
        duration = summary.group("duration")
        for count_match in COUNT_RE.finditer(summary.group("body")):
            label = count_match.group("label")
            normalized = "warning" if label.startswith("warning") else label.rstrip("s")
            counts[normalized] = int(count_match.group("count"))
        return counts, duration

    for line in lines:
        exit_match = EXIT_CODE_RE.search(line)
        if exit_match:
            counts["exit_code"] = int(exit_match.group("code"))
            break
    return counts, duration


def _status(counts: dict[str, int], failures: list[str]) -> str:
    if counts.get("failed", 0) or counts.get("error", 0) or counts.get("exit_code", 0) not in (0, None):
        return "failed"
    if failures:
        return "failed"
    return "passed"


def _headline(status: str, counts: dict[str, int], failures: list[str], warnings: list[str]) -> str:
    if status == "passed":
        passed = counts.get("passed", 0)
        warning_count = counts.get("warning", len(warnings))
        if warning_count:
            noun = "warning" if warning_count == 1 else "warnings"
            return f"CI passed with {passed} passing checks and {warning_count} {noun}."
        return f"CI passed with {passed} passing checks."
    if failures:
        return f"CI failed; primary failure: {failures[0]}"
    exit_code = counts.get("exit_code")
    if exit_code is not None:
        return f"CI failed with exit code {exit_code}."
    return "CI failed."


def _suggest_actions(lines: list[str], failures: list[str], warnings: list[str], status: str) -> list[str]:
    actions: list[str] = []
    joined = "\n".join(lines)
    if "AssertionError" in joined or any("assert" in item.lower() for item in failures):
        actions.append("Inspect the failing assertion and compare expected versus actual values.")
    if "ModuleNotFoundError" in joined or "ImportError" in joined:
        actions.append("Check dependency installation and import paths before rerunning CI.")
    if "ruff" in joined or "flake8" in joined or "eslint" in joined:
        actions.append("Run the local lint command and fix the reported style or static-analysis violations.")
    if any("timeout" in item.lower() for item in failures + warnings):
        actions.append("Review timeout thresholds or long-running integration steps in the failing job.")
    if "coverage" in joined.lower():
        actions.append("Review coverage thresholds and update missing tests if the change is intentional.")
    if status == "passed":
        actions.append("Post the compact summary to the PR thread and keep the raw log as supporting detail.")
    else:
        actions.append("Link this summary in the PR thread and attach the raw failing log for deeper triage.")
    return actions


def normalize_ci_log(source: Path | str, text: str, max_items: int = 5) -> LogSummary:
    raw_lines = text.splitlines()
    normalized_lines = [_clean_line(line) for line in raw_lines]
    normalized_lines = [line for line in normalized_lines if line]
    if not normalized_lines:
        raise NormalizeError("CI log is empty after normalization.")

    failures = _collect_matches(normalized_lines, FAILURE_PATTERNS, limit=max_items)
    warnings = _collect_matches(normalized_lines, WARNING_PATTERNS, limit=max_items)
    counts, duration = _extract_counts(normalized_lines)
    status = _status(counts, failures)
    headline = _headline(status, counts, failures, warnings)
    actions = _suggest_actions(normalized_lines, failures, warnings, status)
    return LogSummary(
        source=Path(source).name if isinstance(source, Path) else str(source),
        status=status,
        headline=headline,
        duration=duration,
        counts=counts,
        failures=failures,
        warnings=warnings,
        actions=actions,
        raw_line_count=len(raw_lines),
        normalized_line_count=len(normalized_lines),
    )
