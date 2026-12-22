import json
from typing import Any

from tool_responses import ObservationEngine, count_tokens, shape_observation, truncate_to_budget
from tool_responses.agent import run_bounded_steps, validate_agent_output
from tool_responses.tracing import TraceRecorder

GOALS = [
    {"goal": f"Find the answer for case {number}", "answer": f"answer-{number}"}
    for number in range(1, 11)
]
AGENT_BUDGET = 72


def _tool_result(goal: dict[str, str]) -> dict[str, Any]:
    return {
        "debug_dump": "irrelevant verbose log details " * 60,
        "answer": goal["answer"],
        "goal": goal["goal"],
    }


def run_ablation(trace: TraceRecorder | None = None) -> dict[str, Any]:
    recorder = trace or TraceRecorder()
    raw_successes = 0
    shaped_successes = 0
    quarantined = 0
    raw_tokens = 0
    shaped_tokens = 0

    for goal in GOALS:
        recorder.record("model_call", model="deterministic-json-validator", goal=goal["goal"])
        raw_text = json.dumps(_tool_result(goal), separators=(",", ":"))
        raw_observation = truncate_to_budget(raw_text, AGENT_BUDGET)
        raw_tokens += count_tokens(raw_observation)
        raw_ok, _, raw_error = _validate_observation(raw_observation, goal["answer"])
        raw_successes += int(raw_ok)
        if raw_error and raw_error.startswith("invalid_"):
            quarantined += 1
            recorder.record("output_quarantined", goal=goal["goal"], reason=raw_error)

        shaped_data = shape_observation(_tool_result(goal), AGENT_BUDGET)
        shaped_observation = json.dumps(shaped_data, separators=(",", ":"))
        shaped_tokens += count_tokens(shaped_observation)
        shaped_ok, _, shaped_error = _validate_observation(shaped_observation, goal["answer"])
        shaped_successes += int(shaped_ok)
        recorder.record(
            "tool_observation",
            goal=goal["goal"],
            mode="raw",
            tokens=count_tokens(raw_observation),
            validated=raw_error is None,
        )
        recorder.record(
            "tool_observation",
            goal=goal["goal"],
            mode="shaped",
            tokens=count_tokens(shaped_observation),
            validated=shaped_error is None,
        )

    result = {
        "goals": len(GOALS),
        "budget_tokens": AGENT_BUDGET,
        "raw": {
            "successes": raw_successes,
            "success_rate": raw_successes / len(GOALS),
            "mean_observation_tokens": round(raw_tokens / len(GOALS), 2),
        },
        "shaped": {
            "successes": shaped_successes,
            "success_rate": shaped_successes / len(GOALS),
            "mean_observation_tokens": round(shaped_tokens / len(GOALS), 2),
        },
        "quarantined_invalid_outputs": quarantined,
    }
    recorder.record("ablation_result", **result)
    return result


def _validate_observation(text: str, expected: str) -> tuple[bool, dict[str, Any] | None, str | None]:
    try:
        observation = json.loads(text)
    except json.JSONDecodeError:
        return validate_agent_output(text, expected)
    if not isinstance(observation, dict) or not isinstance(observation.get("answer"), str):
        return False, None, "invalid_observation_schema"
    model_output = json.dumps({"answer": observation["answer"]}, separators=(",", ":"))
    return validate_agent_output(model_output, expected)


def run() -> None:
    trace = TraceRecorder()
    result = run_ablation(trace)
    # Demonstrate the hard cap without affecting the ten measured goals.
    run_bounded_steps(
        [lambda: None, lambda: None, lambda: None],
        trace,
        max_steps=2,
    )
    print(json.dumps(result, indent=2, sort_keys=True))
    print("guardrail:", json.dumps(trace.events[-1], sort_keys=True))
    trace.write_json("traces/task_05_ablation.json")


if __name__ == "__main__":
    run()
