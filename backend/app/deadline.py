import re

CLOCK = re.compile(r"(\d+):(\d{2}):(\d{2})")
CN = re.compile(r"(?:(\d+)\s*小时)?\s*(?:(\d+)\s*分钟)?\s*(?:(\d+)\s*秒)?")


def parse_remaining(text: str) -> int | None:
    if not text:
        return None
    match = CLOCK.search(text)
    if match:
        h, m, s = (int(v) for v in match.groups())
        return h * 3600 + m * 60 + s
    if "小时" in text or "分钟" in text or "秒" in text:
        match = CN.search(text)
        if match and any(match.groups()):
            h, m, s = (int(v) if v else 0 for v in match.groups())
            return h * 3600 + m * 60 + s
    return None


def budget(remaining_seconds: int | None, reserve: int = 90) -> dict:
    if remaining_seconds is None:
        return {"remaining": 0, "must_submit": False, "expired": False}
    return {
        "remaining": remaining_seconds,
        "must_submit": remaining_seconds <= reserve,
        "expired": remaining_seconds <= 0,
    }
