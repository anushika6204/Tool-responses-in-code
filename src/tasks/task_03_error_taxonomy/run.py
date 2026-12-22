import json

from tool_responses import ObservationEngine


def run() -> None:
    engine = ObservationEngine()
    tries = {"count": 0}

    def transient() -> dict[str, str]:
        tries["count"] += 1
        if tries["count"] < 3:
            raise ConnectionError("temporary network issue")
        return {"status": "recovered"}

    recovered = engine.observe("transient", {}, transient, backoff_base=0.01, max_attempts=3)
    user_error = engine.observe(
        "invalid_input", {}, lambda: (_ for _ in ()).throw(ValueError("correct the input"))
    )
    fatal = engine.observe(
        "fatal", {}, lambda: (_ for _ in ()).throw(RuntimeError("non-retryable failure"))
    )
    timed_out = engine.observe(
        "slow", {}, lambda: __import__("time").sleep(0.1), timeout=0.005, max_attempts=1
    )
    print("recovered:", json.dumps(recovered, sort_keys=True))
    print("user-fixable:", json.dumps(user_error, sort_keys=True))
    print("fatal:", json.dumps(fatal, sort_keys=True))
    print("timeout:", json.dumps(timed_out, sort_keys=True))
    for event in engine.trace.events:
        if event["event"] in {"retry_scheduled", "timeout_fired", "tool_error"}:
            print("trace:", json.dumps(event, sort_keys=True))
    engine.trace.write_json("traces/task_03_errors.json")


if __name__ == "__main__":
    run()
