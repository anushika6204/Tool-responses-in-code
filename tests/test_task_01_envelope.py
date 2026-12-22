from tool_responses import ObservationEngine


def test_envelope_success_and_user_fixable_failure() -> None:
    engine = ObservationEngine()
    success = engine.observe("ok", {}, lambda: {"answer": "yes"})
    failure = engine.observe("bad", {}, lambda: (_ for _ in ()).throw(ValueError("bad input")))
    assert set(success) == {"ok", "data", "error", "meta"}
    assert success["ok"] is True and success["error"] is None
    assert failure["ok"] is False
    assert failure["error"]["kind"] == "user_fixable"
    assert failure["data"] is None
