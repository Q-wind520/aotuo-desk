import re

from . import store
from .memory import fingerprint

SCORE_LABELED = re.compile(r"(?:得分|成绩|分数)[^0-9]{0,8}(\d+(?:\.\d+)?)\s*/\s*(\d+(?:\.\d+)?)")
SCORE_BARE = re.compile(r"(\d+(?:\.\d+)?)\s*/\s*(\d+(?:\.\d+)?)")


async def read_result(driver, platform: str) -> dict:
    text = str(await driver.evaluate("document.body.innerText || ''") or "")
    if platform == "qingline":
        score_text = str(
            await driver.evaluate(
                "((document.querySelector('.score, .exam_score') || {}).innerText || '')"
            )
            or ""
        )
        text = score_text or text
        if score_text:
            match = SCORE_LABELED.search(text) or SCORE_BARE.search(text)
        else:
            match = SCORE_LABELED.search(text)
            if not match and ("得分" in text or "成绩" in text):
                match = SCORE_BARE.search(text)
    else:
        match = SCORE_LABELED.search(text)
        if not match and ("得分" in text or "成绩" in text):
            match = SCORE_BARE.search(text)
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
