"""Bounded deterministic agent loop and strict output validation."""

from __future__ import annotations

import json
from typing import Any, Callable, Iterable

from .tracing import TraceRecorder

HARD_STEP_LIMIT = 10


def validate_agent_output(text: str, expected: str) -> tuple[bool, dict[str, Any] | None, str | None]:
    """Accept only valid JSON with exactly one non-empty string answer field."""
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError as exc:
        return False, None, f"invalid_json:{exc.msg}"
    if not isinstance(parsed, dict) or set(parsed) != {"answer"}:
        return False, None, "invalid_schema"
    answer = parsed["answer"]
    if not isinstance(answer, str) or not answer.strip():
        return False, None, "invalid_answer"
    return answer == expected, parsed, None if answer == expected else "answer_mismatch"


def run_bounded_steps(
    steps: Iterable[Callable[[], Any]],
    trace: TraceRecorder,
    *,
    max_steps: int = HARD_STEP_LIMIT,
) -> list[Any]:
    """Execute at most the hard-capped number of steps and record limit exhaustion."""
    limit = min(max(1, max_steps), HARD_STEP_LIMIT)
    results: list[Any] = []
    iterator = iter(steps)
    for _ in range(limit):
        try:
            step = next(iterator)
        except StopIteration:
            return results
        results.append(step())
    try:
        next(iterator)
    except StopIteration:
        return results
    trace.record("step_limit_reached", limit=limit, message=f"step limit reached ({limit})")
    return results
