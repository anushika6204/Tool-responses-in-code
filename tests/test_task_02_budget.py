import json

from tool_responses import ObservationEngine, count_tokens, shape_observation


def test_shaping_prioritizes_answer_and_obeys_token_budget() -> None:
    shaped = shape_observation(
        {"debug": "noise " * 100, "answer": "retained", "summary": "short"},
        12,
    )
    assert isinstance(shaped, dict)
    assert shaped["answer"] == "retained"
    assert count_tokens(json.dumps(shaped, separators=(",", ":"))) <= 12


def test_input_budget_rejection_happens_before_tool_execution() -> None:
    called = {"value": False}

    def unused(**_: str) -> str:
        called["value"] = True
        return "unexpected"

    response = ObservationEngine().observe(
        "large", {"text": "x " * 50}, unused, input_budget=2
    )
    assert response["error"]["code"] == "input_budget_exceeded"
    assert called["value"] is False
