from tool_responses import ObservationEngine


def test_identical_calls_cache_but_budget_changes_cache_key() -> None:
    engine = ObservationEngine()
    calls = {"count": 0}

    def lookup() -> dict[str, str]:
        calls["count"] += 1
        return {"answer": "cached"}

    first = engine.observe("lookup", {}, lookup)
    cached = engine.observe("lookup", {}, lookup)
    another_budget = engine.observe("lookup", {}, lookup, budget=20)
    assert first["meta"]["cached"] is False
    assert cached["meta"]["cached"] is True
    assert another_budget["meta"]["cached"] is False
    assert calls["count"] == 2
