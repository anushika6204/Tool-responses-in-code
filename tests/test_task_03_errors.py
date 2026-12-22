import time

from tool_responses import ObservationEngine
from tool_responses.tracing import TraceRecorder


def test_retry_timeout_and_error_taxonomy() -> None:
    trace = TraceRecorder()
    engine = ObservationEngine(trace)
    calls = {"count": 0}

    def flaky() -> dict[str, str]:
        calls["count"] += 1
        if calls["count"] == 1:
            raise ConnectionError("retry me")
        return {"ok": "recovered"}

    assert engine.observe("flaky", {}, flaky, backoff_base=0)["ok"]
    assert calls["count"] == 2
    timed_out = engine.observe(
        "slow", {}, lambda: time.sleep(0.1), timeout=0.001, max_attempts=1
    )
    assert timed_out["error"]["kind"] == "retryable"
    user_error = engine.observe(
        "invalid", {}, lambda: (_ for _ in ()).throw(ValueError("fix input"))
    )
    fatal = engine.observe(
        "fatal", {}, lambda: (_ for _ in ()).throw(RuntimeError("stop"))
    )
    assert user_error["error"]["kind"] == "user_fixable"
    assert fatal["error"]["kind"] == "fatal"
    assert any(event["event"] == "retry_scheduled" for event in trace.events)
    assert any(event["event"] == "timeout_fired" for event in trace.events)


def test_retries_are_capped_at_configured_attempts() -> None:
    calls = {"count": 0}

    def unavailable() -> None:
        calls["count"] += 1
        raise ConnectionError("still unavailable")

    result = ObservationEngine().observe(
        "unavailable", {}, unavailable, max_attempts=2, backoff_base=0
    )
    assert result["meta"]["attempts"] == 2
    assert calls["count"] == 2
