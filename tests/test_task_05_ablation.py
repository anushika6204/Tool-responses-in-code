from tool_responses.agent import run_bounded_steps, validate_agent_output
from tool_responses.tracing import TraceRecorder
from tasks.task_05_ablation.run import run_ablation


def test_agent_validation_quarantines_invalid_output_and_honors_step_cap() -> None:
    assert validate_agent_output('{"answer":"ok"}', "ok")[0]
    valid, parsed, error = validate_agent_output('{"answer":"ok"', "ok")
    assert not valid and parsed is None and error.startswith("invalid_json:")

    trace = TraceRecorder()
    results = run_bounded_steps([lambda: 1, lambda: 2, lambda: 3], trace, max_steps=2)
    assert results == [1, 2]
    assert trace.events[-1]["event"] == "step_limit_reached"


def test_ten_goal_ablation_measures_raw_and_shaped() -> None:
    result = run_ablation()
    assert result["goals"] == 10
    assert result["raw"]["successes"] == 0
    assert result["shaped"]["successes"] == 10
    assert result["quarantined_invalid_outputs"] == 10
