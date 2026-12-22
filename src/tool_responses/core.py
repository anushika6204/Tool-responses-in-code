"""Tool invocation, uniform envelopes, retry policy, and per-run caching."""

from __future__ import annotations

import hashlib
import json
import queue
import threading
import time
from dataclasses import dataclass
from enum import Enum
from typing import Any, Callable

from .shaping import count_tokens, shape_observation
from .tracing import TraceRecorder


class ErrorKind(str, Enum):
    RETRYABLE = "retryable"
    FATAL = "fatal"
    USER_FIXABLE = "user_fixable"


@dataclass(frozen=True)
class ToolError:
    code: str
    kind: ErrorKind
    message: str
    retryable: bool

    def as_dict(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "kind": self.kind.value,
            "message": self.message,
            "retryable": self.retryable,
        }


def envelope(
    ok: bool,
    data: Any = None,
    error: dict[str, Any] | None = None,
    **meta: Any,
) -> dict[str, Any]:
    """Return the sole public response shape for tool observations."""
    return {"ok": ok, "data": data, "error": error, "meta": meta}


def classify_error(exc: Exception) -> ToolError:
    if isinstance(exc, (TimeoutError, ConnectionError)):
        return ToolError(type(exc).__name__.lower(), ErrorKind.RETRYABLE, str(exc), True)
    if isinstance(exc, (ValueError, TypeError, KeyError)):
        return ToolError(type(exc).__name__.lower(), ErrorKind.USER_FIXABLE, str(exc), False)
    return ToolError(type(exc).__name__.lower(), ErrorKind.FATAL, str(exc), False)


def _call_with_timeout(fn: Callable[..., Any], args: dict[str, Any], timeout: float) -> Any:
    result_queue: queue.Queue[tuple[bool, Any]] = queue.Queue(maxsize=1)

    def invoke() -> None:
        try:
            result_queue.put((True, fn(**args)))
        except Exception as exc:
            result_queue.put((False, exc))

    threading.Thread(target=invoke, daemon=True, name="tool-call").start()
    try:
        succeeded, result = result_queue.get(timeout=timeout)
    except queue.Empty as exc:
        raise TimeoutError(f"tool call exceeded {timeout:.3f}s timeout") from exc
    if not succeeded:
        raise result
    return result


class ObservationEngine:
    """A per-run tool observer with budgets, bounded retries, and cache tracing."""

    def __init__(self, trace: TraceRecorder | None = None) -> None:
        self.trace = trace or TraceRecorder()
        self._cache: dict[str, dict[str, Any]] = {}

    @staticmethod
    def _cache_key(name: str, args: dict[str, Any], budget: int) -> str:
        canonical = json.dumps(
            {"name": name, "args": args, "budget": budget},
            sort_keys=True,
            separators=(",", ":"),
            default=str,
        )
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()

    def observe(
        self,
        name: str,
        args: dict[str, Any],
        fn: Callable[..., Any],
        *,
        budget: int = 600,
        input_budget: int = 1200,
        timeout: float = 2.0,
        max_attempts: int = 3,
        backoff_base: float = 0.05,
    ) -> dict[str, Any]:
        if not isinstance(args, dict):
            return envelope(
                False,
                error=ToolError(
                    "invalid_arguments",
                    ErrorKind.USER_FIXABLE,
                    "tool arguments must be a dictionary",
                    False,
                ).as_dict(),
            )
        if budget < 1 or input_budget < 1 or timeout <= 0 or max_attempts < 1:
            return envelope(
                False,
                error=ToolError(
                    "invalid_limits",
                    ErrorKind.USER_FIXABLE,
                    "budgets, timeout, and max_attempts must be positive",
                    False,
                ).as_dict(),
            )

        args_text = json.dumps(args, ensure_ascii=False, sort_keys=True, default=str)
        input_tokens = count_tokens(args_text)
        if input_tokens > input_budget:
            self.trace.record(
                "budget_rejected",
                tool=name,
                input_tokens=input_tokens,
                input_budget=input_budget,
            )
            return envelope(
                False,
                error=ToolError(
                    "input_budget_exceeded",
                    ErrorKind.USER_FIXABLE,
                    f"arguments require {input_tokens} tokens; limit is {input_budget}",
                    False,
                ).as_dict(),
                input_tokens=input_tokens,
                input_budget=input_budget,
            )

        key = self._cache_key(name, args, budget)
        if key in self._cache:
            cached = {**self._cache[key], "meta": {**self._cache[key]["meta"], "cached": True}}
            self.trace.record("cache_hit", tool=name, cache_key=key)
            return cached

        attempts = min(max_attempts, 5)
        for attempt in range(1, attempts + 1):
            self.trace.record(
                "tool_call",
                tool=name,
                attempt=attempt,
                timeout_seconds=timeout,
            )
            started = time.monotonic()
            try:
                raw = _call_with_timeout(fn, args, timeout)
                shaped = shape_observation(raw, budget)
                output_text = (
                    json.dumps(shaped, ensure_ascii=False, separators=(",", ":"), default=str)
                    if not isinstance(shaped, str)
                    else shaped
                )
                result = envelope(
                    True,
                    shaped,
                    tokens=count_tokens(output_text),
                    truncated=shaped != raw,
                    cached=False,
                    attempts=attempt,
                    elapsed_ms=round((time.monotonic() - started) * 1000, 3),
                )
                if result["meta"]["tokens"] > budget:
                    raise RuntimeError("observation shaper exceeded its token budget")
                self.trace.record(
                    "tool_success",
                    tool=name,
                    attempts=attempt,
                    tokens=result["meta"]["tokens"],
                    truncated=result["meta"]["truncated"],
                )
                self._cache[key] = result
                return result
            except Exception as exc:
                tool_error = classify_error(exc)
                self.trace.record(
                    "tool_error",
                    tool=name,
                    attempt=attempt,
                    code=tool_error.code,
                    kind=tool_error.kind.value,
                    message=tool_error.message,
                )
                if tool_error.retryable and attempt < attempts:
                    delay = min(backoff_base * (2 ** (attempt - 1)), 0.5)
                    self.trace.record("retry_scheduled", tool=name, attempt=attempt, delay_seconds=delay)
                    if delay:
                        time.sleep(delay)
                    continue
                if tool_error.code == "timeouterror":
                    self.trace.record("timeout_fired", tool=name, attempt=attempt)
                return envelope(
                    False,
                    error=tool_error.as_dict(),
                    attempts=attempt,
                    cached=False,
                    elapsed_ms=round((time.monotonic() - started) * 1000, 3),
                )

        raise RuntimeError("unreachable retry loop exit")
