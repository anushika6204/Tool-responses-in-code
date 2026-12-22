import json

from tool_responses import ObservationEngine, count_tokens


def run() -> None:
    engine = ObservationEngine()
    result = engine.observe(
        "search",
        {"query": "tool response shaping"},
        lambda query: {
            "summary": f"Found concise guidance for {query}.",
            "answer": "Use a bounded, typed observation.",
            "debug_dump": "irrelevant diagnostic detail " * 120,
        },
        budget=24,
    )
    rejected = engine.observe(
        "search",
        {"query": "oversized " * 100},
        lambda query: {"answer": query},
        input_budget=12,
    )
    print("shaped:", json.dumps(result, sort_keys=True))
    print("shaped token count:", count_tokens(json.dumps(result["data"], separators=(",", ":"))))
    print("budget rejection:", json.dumps(rejected, sort_keys=True))
    engine.trace.write_json("traces/task_02_budget.json")


if __name__ == "__main__":
    run()
