"""Parsing and validation for the free browser agent's action protocol."""

from __future__ import annotations

import json


class ActionError(ValueError):
    """Raised when the model does not return a usable action."""


ALLOWED_ACTIONS = frozenset(
    {
        "click",
        "js",
        "type",
        "press",
        "scroll",
        "navigate",
        "back",
        "forward",
        "wait",
        "submit",
        "done",
    }
)

_EXECUTABLE_ACTIONS = ALLOWED_ACTIONS - {"submit", "done"}


def _number(value: object, field: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ActionError(f"{field} must be a number")
    return float(value)


def _string(value: object, field: str) -> str:
    if not isinstance(value, str):
        raise ActionError(f"{field} must be a string")
    return value


def _validate(action: object) -> dict:
    if not isinstance(action, dict):
        raise ActionError("action must be an object")
    name = action.get("action")
    if not isinstance(name, str) or name not in ALLOWED_ACTIONS:
        raise ActionError(f"unknown action: {name!r}")

    if name == "click":
        _number(action.get("x"), "x")
        _number(action.get("y"), "y")
    elif name == "js":
        _string(action.get("code"), "code")
    elif name == "type":
        _string(action.get("text"), "text")
    elif name == "press":
        _string(action.get("key"), "key")
    elif name == "scroll":
        _number(action.get("dy"), "dy")
    elif name == "navigate":
        _string(action.get("url"), "url")
    elif name == "wait":
        _number(action.get("ms"), "ms")
    elif name == "submit":
        nxt = action.get("next")
        if not isinstance(nxt, dict) or nxt.get("action") not in _EXECUTABLE_ACTIONS:
            raise ActionError("submit.next must be an executable action")
        action["next"] = _validate(nxt)
    elif name == "done":
        if not isinstance(action.get("submitted"), bool):
            raise ActionError("done.submitted must be a boolean")
        _string(action.get("summary"), "summary")
    return action


def parse_action(text: str) -> dict:
    """Extract one action object from a model reply."""
    if not isinstance(text, str):
        raise ActionError("reply must be text")
    raw = text.strip()
    if raw.startswith("```"):
        lines = raw.splitlines()
        lines = lines[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        raw = "\n".join(lines).strip()
    start = raw.find("{")
    end = raw.rfind("}")
    if start < 0 or end <= start:
        raise ActionError("no json object in reply")
    try:
        data = json.loads(raw[start : end + 1])
    except json.JSONDecodeError as exc:
        raise ActionError(f"invalid json: {exc}") from exc
    return _validate(data)


def map_image_point(
    x: float,
    y: float,
    image: tuple[int, int],
    viewport: tuple[int, int],
) -> tuple[int, int]:
    """Map a screenshot pixel to the page's CSS pixel coordinates."""
    image_w, image_h = image
    viewport_w, viewport_h = viewport
    if image_w <= 0 or image_h <= 0:
        raise ActionError("image size must be positive")
    return (
        round(float(x) * viewport_w / image_w),
        round(float(y) * viewport_h / image_h),
    )
