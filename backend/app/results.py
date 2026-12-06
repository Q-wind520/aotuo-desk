import re

from . import store
from .memory import fingerprint

SCORE = re.compile(r"(\d+(?:\.\d+)?)\s*/\s*(\d+(?:\.\d+)?)")


async def read_result(driver, platform: str) -> dict:
    text = str(await driver.evaluate("document.body.innerText || ''") or "")
    if platform == "qingline":
        text = str(await driver.evaluate("((document.querySelector('.sheng_time') || {}).innerText || document.body.innerText || '')") or text)
    match = SCORE.search(text)
    if not match:
        return {"score": None, "total": None, "per_question": None, "available": False}
    return {
        "score": float(match.group(1)),
        "total": float(match.group(2)),
        "per_question": None,
        "available": True,
    }


def apply_correctness(conn, task_id: int, platform: str, per_question: list | None) -> int:
    if not per_question:
        return 0
    updated = 0
    for entry in per_question:
        row = conn.execute(
            "SELECT account_id, stem FROM questions WHERE task_id = ? AND external_id = ?",
            (task_id, str(entry.get("external_id"))),
        ).fetchone()
        if row is None:
            continue
        memory = store.find_memory(conn, platform, fingerprint(row["stem"]), row["account_id"])
        if memory is None:
            continue
        conn.execute(
            "UPDATE memories SET times_correct = times_correct + ? WHERE id = ?",
            (1 if entry.get("correct") else 0, memory["id"]),
        )
        updated += 1
    conn.commit()
    return updated
