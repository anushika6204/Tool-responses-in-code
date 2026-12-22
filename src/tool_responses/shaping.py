"""Deterministic token estimation and observation shaping."""

from __future__ import annotations

import json
import re
from typing import Any

_TOKEN_PATTERN = re.compile(r"\w+|[^\w\s]", re.UNICODE)
_PRIORITY_KEYS = ("answer", "summary", "result", "data", "items")


def count_tokens(text: str) -> int:
    """Return a dependency-free token estimate based on words and punctuation."""
    return len(_TOKEN_PATTERN.findall(text))


def truncate_to_budget(text: str, budget: int) -> str:
    """Keep the text within the estimated token budget, marking omitted content."""
    if budget <= 0:
        return ""
    matches = list(_TOKEN_PATTERN.finditer(text))
    if len(matches) <= budget:
        return text
    if budget == 1:
        return "…"
    return text[: matches[budget - 2].end()].rstrip() + " …"


def _json_text(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), default=str)


def shape_observation(value: Any, budget: int) -> Any:
    """Compact a result without exceeding budget; prefer semantically useful fields."""
    if budget <= 0:
        return ""
    text = _json_text(value)
    if count_tokens(text) <= budget:
        return value

    if isinstance(value, dict):
        ordered_keys = [key for key in _PRIORITY_KEYS if key in value]
        ordered_keys.extend(key for key in value if key not in ordered_keys)
        selected: dict[str, Any] = {}
        for key in ordered_keys:
            candidate = {**selected, key: value[key]}
            if count_tokens(_json_text(candidate)) <= budget:
                selected = candidate
        omitted = len(selected) != len(value)
        if omitted:
            candidate = {**selected, "_truncated": True}
            if count_tokens(_json_text(candidate)) <= budget:
                selected = candidate
        if selected:
            return selected

    return truncate_to_budget(text, budget)
