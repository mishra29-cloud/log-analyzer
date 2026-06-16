"""
Extract structured information from raw log files.

This runs BEFORE the LLM — it uses regex and heuristics to find
the error-relevant sections of a log file. The goal is to reduce
a 2000-line log to the 50-100 lines that matter.
"""

import re
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class LogEntry:
    """A single parsed log line."""
    line_number: int
    timestamp: str | None
    level: str
    source: str
    message: str
    raw: str


@dataclass
class ExtractionResult:
    """The output of log analysis — everything the LLM needs to see."""
    total_lines: int
    error_count: int
    warn_count: int
    error_lines: list[LogEntry] = field(default_factory=list)
    stack_traces: list[str] = field(default_factory=list)
    error_region: str = ""  # The focused text we'll send to the LLM
    summary_stats: dict = field(default_factory=dict)


# Regex pattern for common log formats
# Matches: 2026-06-01 10:00:20 ERROR [db] message here
LOG_PATTERN = re.compile(
    r"(?P<timestamp>\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2})\s+"
    r"(?P<level>DEBUG|INFO|WARN|WARNING|ERROR|FATAL|CRITICAL)\s+"
    r"\[(?P<source>[^\]]+)\]\s+"
    r"(?P<message>.+)"
)

# Stack trace detection
STACK_TRACE_START = re.compile(r"^Traceback \(most recent call last\):")
STACK_TRACE_LINE = re.compile(r"^\s+(File |.*Error:|.*Exception:)")


def parse_log_file(filepath: str | Path) -> ExtractionResult:
    """
    Parse a log file and extract error-relevant information.

    This is the main entry point. It reads the file line by line
    (memory efficient — works on GB-sized logs), identifies errors
    and stack traces, and packages them for the LLM.
    """
    filepath = Path(filepath)
    if not filepath.exists():
        raise FileNotFoundError(f"Log file not found: {filepath}")

    entries: list[LogEntry] = []
    error_lines: list[LogEntry] = []
    stack_traces: list[str] = []
    current_stack: list[str] = []
    in_stack_trace = False
    error_count = 0
    warn_count = 0
    total_lines = 0

    with open(filepath) as f:
        for line_num, raw_line in enumerate(f, 1):
            total_lines += 1
            line = raw_line.rstrip()

            # Check if we're inside a stack trace
            if in_stack_trace:
                if STACK_TRACE_LINE.match(line) or line.startswith("  "):
                    current_stack.append(line)
                    continue
                else:
                    # Stack trace ended
                    stack_traces.append("\n".join(current_stack))
                    current_stack = []
                    in_stack_trace = False

            # Check for stack trace start
            if STACK_TRACE_START.match(line):
                in_stack_trace = True
                current_stack = [line]
                continue

            # Try to parse as structured log line
            match = LOG_PATTERN.match(line)
            if match:
                entry = LogEntry(
                    line_number=line_num,
                    timestamp=match.group("timestamp"),
                    level=match.group("level"),
                    source=match.group("source"),
                    message=match.group("message"),
                    raw=line,
                )

                if entry.level in ("ERROR", "FATAL", "CRITICAL"):
                    error_count += 1
                    error_lines.append(entry)
                elif entry.level in ("WARN", "WARNING"):
                    warn_count += 1

    # Capture any remaining stack trace
    if current_stack:
        stack_traces.append("\n".join(current_stack))

    # Build the error region — this is what we send to the LLM
    error_region_parts = []

    if error_lines:
        error_region_parts.append("=== ERROR LINES ===")
        for entry in error_lines:
            error_region_parts.append(
                f"[Line {entry.line_number}] {entry.timestamp} "
                f"{entry.level} [{entry.source}] {entry.message}"
            )

    if stack_traces:
        error_region_parts.append("\n=== STACK TRACES ===")
        for i, trace in enumerate(stack_traces, 1):
            error_region_parts.append(f"--- Stack Trace {i} ---")
            error_region_parts.append(trace)

    return ExtractionResult(
        total_lines=total_lines,
        error_count=error_count,
        warn_count=warn_count,
        error_lines=error_lines,
        stack_traces=stack_traces,
        error_region="\n".join(error_region_parts),
        summary_stats={
            "total_lines": total_lines,
            "errors": error_count,
            "warnings": warn_count,
            "stack_traces": len(stack_traces),
        },
    )


if __name__ == "__main__":
    # Quick test — run against our sample logs
    import sys

    test_files = [
        "tests/fixtures/db_timeout.log",
        "tests/fixtures/test_failure.log",
        "tests/fixtures/dependency_error.log",
    ]

    for filepath in test_files:
        print(f"\n{'='*60}")
        print(f"Analyzing: {filepath}")
        print(f"{'='*60}")

        result = parse_log_file(filepath)
        print(f"Total lines: {result.total_lines}")
        print(f"Errors: {result.error_count}")
        print(f"Warnings: {result.warn_count}")
        print(f"Stack traces: {len(result.stack_traces)}")
        print(f"\n--- Error Region (what the LLM would see) ---")
        print(result.error_region)
