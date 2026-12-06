from . import store
from .deadline import budget
from .memory import decide, fingerprint


async def run_task(
    conn,
    task_id: int,
    *,
    adapter,
    driver,
    solve_fn,
    settings: dict,
    should_stop,
    confirm,
) -> dict:
    task = store.get_task(conn, task_id)
    if task is None:
        raise ValueError(f"task {task_id} not found")

    store.set_task_status(conn, task_id, "running")
    await adapter.enter(driver)
    questions = await adapter.questions(driver)

    dry_run = bool(settings.get("dryRun", False))
    threshold = float(settings.get("confidenceThreshold", 0.6))
    answered = 0
    confidences: list[float] = []
    has_subjective = False

    for index, question in enumerate(questions):
        if should_stop():
            store.set_task_status(conn, task_id, "paused")
            return {"status": "paused", "answered": answered, "submitted": False}

        remaining = settings.get("remainingSeconds")
        state = budget(remaining if isinstance(remaining, int) else None)
        if state["expired"]:
            break
        if state["must_submit"]:
            break

        if question.get("type") == 5:
            has_subjective = True

        stem = question.get("stem", "")
        stem_hash = fingerprint(stem)
        memory = store.find_memory(conn, adapter.platform, stem_hash, task["account_id"])
        decision = decide(memory, 1.0 if memory else 0.0, threshold)

        if decision == "reuse" and memory is not None:
            import json

            values = json.loads(memory["answer_json"])
            confidence = 1.0
            source = "memory"
        else:
            result = await solve_fn(question, settings)
            values = result["answer"]
            confidence = float(result["confidence"])
            source = "llm"

        confidences.append(confidence)

        if not dry_run:
            await adapter.answer(driver, question, values)
            await adapter.verify(driver, question, values)
            store.upsert_memory(
                conn, adapter.platform, stem_hash, stem,
                store.dump_json(values), confidence >= threshold, task["account_id"],
            )
            answered += 1
            store.set_task_progress(conn, task_id, index + 1)

        store.add_question(
            conn, task_id, task["account_id"], adapter.platform,
            question.get("external_id"), question.get("type"), stem,
            store.dump_json(question.get("options")), store.dump_json(values),
            confidence, source,
        )

    if dry_run:
        store.set_task_status(conn, task_id, "completed")
        return {"status": "completed", "answered": answered, "submitted": False}

    mode = settings.get("submitMode", "confirm")
    all_confident = all(c >= threshold for c in confidences) if confidences else True
    should_submit = False
    if mode == "auto":
        should_submit = True
    elif mode == "hybrid":
        should_submit = all_confident and not has_subjective
    elif mode == "confirm":
        should_submit = bool(confirm())

    if should_submit:
        await adapter.submit(driver)
        store.set_task_status(conn, task_id, "completed")
        return {"status": "completed", "answered": answered, "submitted": True}

    store.set_task_status(conn, task_id, "awaiting_confirm")
    return {"status": "awaiting_confirm", "answered": answered, "submitted": False}
