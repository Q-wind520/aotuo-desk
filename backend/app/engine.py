from datetime import datetime, timedelta, timezone

from . import store
from .deadline import budget
from .memory import decide, fingerprint
from .results import apply_correctness, read_result
from .vision import VisionError, looks_obfuscated, transcribe


def _now(settings: dict) -> datetime:
    clock = settings.get("now")
    if callable(clock):
        return clock()
    return datetime.now(timezone.utc)


def _remaining(settings: dict) -> int | None:
    deadline = settings.get("deadlineAt")
    if not deadline:
        return None
    try:
        end = datetime.fromisoformat(deadline)
    except ValueError:
        return None
    if end.tzinfo is None:
        end = end.replace(tzinfo=timezone.utc)
    return int((end - _now(settings)).total_seconds())


def _reliability(memory: dict | None) -> float:
    if not memory:
        return 0.0
    used = max(int(memory.get("times_used") or 0), 1)
    correct = int(memory.get("times_correct") or 0)
    return correct / used


async def _submit(conn, task_id: int, adapter, driver) -> bool:
    try:
        await adapter.submit(driver)
    except Exception as exc:  # noqa: BLE001
        store.add_log(conn, task_id, "submit", "error", str(exc))
        try:
            png = await driver.screenshot()
            store.add_log(conn, task_id, "submit", "error", f"screenshot {len(png)} bytes")
        except Exception:
            pass
        raise
    store.add_log(conn, task_id, "submit", "info", "submitted")
    return True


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
    store.add_log(conn, task_id, "start", "info", task["url"])

    dry_run = bool(settings.get("dryRun", False))
    threshold = float(settings.get("confidenceThreshold", 0.6))
    answered = 0
    confidences: list[float] = []
    has_subjective = False
    forced = False
    answered_ids: list[str] = []

    try:
        await adapter.enter(driver)
        if not settings.get("deadlineAt") and hasattr(adapter, "remaining_seconds"):
            seconds = await adapter.remaining_seconds(driver)
            if isinstance(seconds, int):
                settings = {
                    **settings,
                    "deadlineAt": (_now(settings) + timedelta(seconds=seconds)).isoformat(),
                }
        questions = await adapter.questions(driver)

        for index, question in enumerate(questions):
            current = store.get_task(conn, task_id)
            if current and current["status"] == "paused":
                store.add_log(conn, task_id, "pause", "info", "paused by user")
                return {"status": "paused", "answered": answered, "submitted": False}

            if should_stop():
                store.set_task_status(conn, task_id, "paused")
                store.add_log(conn, task_id, "pause", "info", "paused before question")
                return {"status": "paused", "answered": answered, "submitted": False}

            remaining = _remaining(settings)
            state = budget(remaining)
            if state["expired"] or state["must_submit"]:
                store.add_log(conn, task_id, "deadline", "warning", f"remaining={remaining}")
                forced = True
                break

            if question.get("type") == 5:
                has_subjective = True

            stem = question.get("stem", "")
            if looks_obfuscated(stem) and settings.get("visionModel"):
                try:
                    stem = await transcribe(driver, settings)
                    question = {**question, "stem": stem}
                except VisionError as exc:
                    store.add_log(conn, task_id, "question", "error", f"{index + 1}: vision failed: {exc}")
                    if not dry_run:
                        store.add_question(
                            conn, task_id, task["account_id"], adapter.platform,
                            question.get("external_id"), question.get("type"), stem,
                            store.dump_json(question.get("options")), None, 0.0, "failed",
                        )
                    continue
            stem_hash = fingerprint(stem)
            memory = store.find_memory(conn, adapter.platform, stem_hash, task["account_id"])
            decision = decide(memory, _reliability(memory), threshold)

            if decision == "reuse" and memory is not None:
                import json

                values = json.loads(memory["answer_json"])
                confidence = _reliability(memory)
                source = "memory"
                store.add_log(conn, task_id, "question", "info", f"{index + 1}: memory reuse")
            else:
                try:
                    result = await solve_fn(question, settings)
                    values = result["answer"]
                    confidence = float(result["confidence"])
                except Exception as exc:  # noqa: BLE001 - one bad question must not kill the paper
                    store.add_log(conn, task_id, "question", "error", f"{index + 1}: solve failed: {exc}")
                    if not dry_run:
                        store.add_question(
                            conn, task_id, task["account_id"], adapter.platform,
                            question.get("external_id"), question.get("type"), stem,
                            store.dump_json(question.get("options")), None, 0.0, "failed",
                        )
                    continue
                source = "llm"

            confidences.append(confidence)

            if dry_run:
                store.add_log(conn, task_id, "question", "info", f"{index + 1}: dry-run skipped")
                continue

            try:
                await adapter.answer(driver, question, values)
                ok = await adapter.verify(driver, question, values)
            except Exception as exc:  # noqa: BLE001
                ok = False
                store.add_log(conn, task_id, "question", "error", f"{index + 1}: write failed: {exc}")

            if not ok:
                store.add_question(
                    conn, task_id, task["account_id"], adapter.platform,
                    question.get("external_id"), question.get("type"), stem,
                    store.dump_json(question.get("options")), store.dump_json(values),
                    0.0, "failed",
                )
                store.add_log(conn, task_id, "question", "warning", f"{index + 1}: verify failed")
                continue

            answered += 1
            answered_ids.append(str(question.get("external_id", "")))
            store.set_task_progress(conn, task_id, index + 1)
            store.add_question(
                conn, task_id, task["account_id"], adapter.platform,
                question.get("external_id"), question.get("type"), stem,
                store.dump_json(question.get("options")), store.dump_json(values),
                confidence, source,
            )
            store.upsert_memory(
                conn, adapter.platform, stem_hash, stem, store.dump_json(values), None, task["account_id"]
            )
            store.add_log(conn, task_id, "question", "info", f"{index + 1}: {source} {confidence:.2f}")

        if dry_run:
            store.set_task_status(conn, task_id, "dry_run")
            return {"status": "dry_run", "answered": 0, "submitted": False}

        mode = settings.get("submitMode", "confirm")
        all_confident = all(c >= threshold for c in confidences) if confidences else True
        should_submit = forced
        if not forced:
            if mode == "auto":
                should_submit = True
            elif mode == "hybrid":
                should_submit = all_confident and not has_subjective
            elif mode == "confirm":
                decision = confirm()
                if hasattr(decision, "__await__"):
                    decision = await decision
                should_submit = bool(decision)

        if should_submit:
            if hasattr(adapter, "sync_card"):
                await adapter.sync_card(driver, answered_ids)
            await _submit(conn, task_id, adapter, driver)
            try:
                result = await read_result(driver, adapter.platform)
                store.add_log(conn, task_id, "result", "info", str(result))
                if result.get("per_question"):
                    apply_correctness(conn, task_id, adapter.platform, result["per_question"])
            except Exception as exc:  # noqa: BLE001
                store.add_log(conn, task_id, "result", "warning", str(exc))
            store.set_task_status(conn, task_id, "completed")
            return {"status": "completed", "answered": answered, "submitted": True}

        store.set_task_status(conn, task_id, "awaiting_confirm")
        return {"status": "awaiting_confirm", "answered": answered, "submitted": False}
    except Exception as exc:  # noqa: BLE001
        store.set_task_status(conn, task_id, "failed", str(exc))
        store.add_log(conn, task_id, "error", "error", str(exc))
        return {"status": "failed", "answered": answered, "submitted": False, "error": str(exc)}
