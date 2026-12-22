import json

from tool_responses import ObservationEngine


def run() -> None:
    engine = ObservationEngine()
    calls = {"count": 0}

    def lookup(item: str) -> dict[str, str]:
        calls["count"] += 1
        return {"item": item, "status": "found"}

    first = engine.observe("lookup", {"item": "widget"}, lookup)
    second = engine.observe("lookup", {"item": "widget"}, lookup)
    print("first:", json.dumps(first, sort_keys=True))
    print("second:", json.dumps(second, sort_keys=True))
    print("tool executions:", calls["count"])
    print("cache-hit log:", json.dumps(engine.trace.events[-1], sort_keys=True))
    engine.trace.write_json("traces/task_04_cache.json")


if __name__ == "__main__":
    run()
