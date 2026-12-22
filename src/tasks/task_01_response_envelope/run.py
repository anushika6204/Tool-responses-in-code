import json

from tool_responses import ObservationEngine


def run() -> None:
    engine = ObservationEngine()
    success = engine.observe("greet", {"name": "Ada"}, lambda name: {"message": f"Hello, {name}"})
    failure = engine.observe("missing", {}, lambda: (_ for _ in ()).throw(KeyError("not found")))
    print("success:", json.dumps(success, sort_keys=True))
    print("failure:", json.dumps(failure, sort_keys=True))
    engine.trace.write_json("traces/task_01_envelope.json")


if __name__ == "__main__":
    run()
