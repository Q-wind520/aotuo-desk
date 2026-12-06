import json
import uuid
from datetime import datetime, timezone


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def init_schema(conn) -> None:
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS accounts (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            platform TEXT NOT NULL,
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            account_id TEXT NOT NULL,
            url TEXT NOT NULL,
            mode TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'queued',
            progress INTEGER NOT NULL DEFAULT 0,
            deadline_at TEXT,
            error TEXT,
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS questions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            task_id INTEGER NOT NULL,
            account_id TEXT NOT NULL,
            platform TEXT NOT NULL,
            external_id TEXT,
            qtype INTEGER,
            stem TEXT,
            options_json TEXT,
            answer_json TEXT,
            confidence REAL,
            source TEXT,
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS memories (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            account_id TEXT NOT NULL,
            platform TEXT NOT NULL,
            stem_hash TEXT NOT NULL,
            stem TEXT NOT NULL,
            answer_json TEXT NOT NULL,
            times_used INTEGER NOT NULL DEFAULT 0,
            times_correct INTEGER NOT NULL DEFAULT 0,
            updated_at TEXT NOT NULL,
            UNIQUE(account_id, platform, stem_hash)
        );
        CREATE TABLE IF NOT EXISTS logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            task_id INTEGER,
            step TEXT,
            level TEXT,
            detail TEXT,
            created_at TEXT NOT NULL
        );
        """
    )
    conn.commit()


def create_account(conn, name: str, platform: str) -> str:
    name = (name or "").strip()
    if not name:
        raise ValueError("account name required")
    existing = conn.execute(
        "SELECT id FROM accounts WHERE platform = ? AND lower(name) = lower(?)",
        (platform, name),
    ).fetchone()
    if existing is not None:
        raise ValueError("account already exists")
    account_id = str(uuid.uuid4())
    conn.execute(
        "INSERT INTO accounts(id, name, platform, created_at) VALUES(?,?,?,?)",
        (account_id, name, platform, _now()),
    )
    conn.commit()
    return account_id


def update_account(conn, account_id: str, name: str) -> None:
    name = (name or "").strip()
    if not name:
        raise ValueError("account name required")
    row = conn.execute("SELECT platform FROM accounts WHERE id = ?", (account_id,)).fetchone()
    if row is None:
        raise ValueError("account not found")
    duplicate = conn.execute(
        "SELECT id FROM accounts WHERE platform = ? AND lower(name) = lower(?) AND id != ?",
        (row["platform"], name, account_id),
    ).fetchone()
    if duplicate is not None:
        raise ValueError("account already exists")
    conn.execute("UPDATE accounts SET name = ? WHERE id = ?", (name, account_id))
    conn.commit()


def delete_account(conn, account_id: str) -> None:
    conn.execute(
        "DELETE FROM questions WHERE account_id = ? "
        "OR task_id IN (SELECT id FROM tasks WHERE account_id = ?)",
        (account_id, account_id),
    )
    conn.execute(
        "DELETE FROM logs WHERE task_id IN (SELECT id FROM tasks WHERE account_id = ?)",
        (account_id,),
    )
    conn.execute("DELETE FROM tasks WHERE account_id = ?", (account_id,))
    conn.execute("DELETE FROM memories WHERE account_id = ?", (account_id,))
    conn.execute("DELETE FROM accounts WHERE id = ?", (account_id,))
    conn.commit()


def count_accounts(conn, platform: str) -> int:
    row = conn.execute("SELECT COUNT(*) FROM accounts WHERE platform = ?", (platform,)).fetchone()
    return int(row[0])


def list_accounts(conn) -> list[dict]:
    rows = conn.execute("SELECT id, name, platform FROM accounts ORDER BY created_at").fetchall()
    return [dict(row) for row in rows]


def create_task(conn, account_id: str, url: str, mode: str, deadline_at: str | None) -> int:
    cur = conn.execute(
        "INSERT INTO tasks(account_id, url, mode, status, progress, deadline_at, created_at) "
        "VALUES(?,?,?,'queued',0,?,?)",
        (account_id, url, mode, deadline_at, _now()),
    )
    conn.commit()
    return int(cur.lastrowid)


def get_task(conn, task_id: int) -> dict | None:
    row = conn.execute(
        "SELECT id, account_id, url, mode, status, progress, deadline_at, error, created_at "
        "FROM tasks WHERE id = ?",
        (task_id,),
    ).fetchone()
    return dict(row) if row else None


def list_tasks(conn) -> list[dict]:
    rows = conn.execute(
        "SELECT id, account_id, url, mode, status, progress, deadline_at, error, created_at "
        "FROM tasks ORDER BY id DESC"
    ).fetchall()
    return [dict(row) for row in rows]


def set_task_status(conn, task_id: int, status: str, error: str | None = None) -> None:
    conn.execute("UPDATE tasks SET status = ?, error = ? WHERE id = ?", (status, error, task_id))
    conn.commit()


def set_task_progress(conn, task_id: int, progress: int) -> None:
    conn.execute("UPDATE tasks SET progress = ? WHERE id = ?", (progress, task_id))
    conn.commit()


def add_question(
    conn,
    task_id: int,
    account_id: str,
    platform: str,
    external_id: str | None,
    qtype: int | None,
    stem: str | None,
    options_json: str | None,
    answer_json: str | None,
    confidence: float | None,
    source: str | None,
) -> int:
    cur = conn.execute(
        "INSERT INTO questions(task_id, account_id, platform, external_id, qtype, stem, "
        "options_json, answer_json, confidence, source, created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
        (task_id, account_id, platform, external_id, qtype, stem, options_json,
         answer_json, confidence, source, _now()),
    )
    conn.commit()
    return int(cur.lastrowid)


def upsert_memory(
    conn,
    platform: str,
    stem_hash: str,
    stem: str,
    answer_json: str,
    correct: bool | None,
    account_id: str,
) -> None:
    conn.execute(
        "INSERT INTO memories(account_id, platform, stem_hash, stem, answer_json, "
        "times_used, times_correct, updated_at) VALUES(?,?,?,?,?,1,?,?) "
        "ON CONFLICT(account_id, platform, stem_hash) DO UPDATE SET "
        "answer_json = excluded.answer_json, times_used = times_used + 1, "
        "times_correct = times_correct + ?, updated_at = excluded.updated_at",
        (account_id, platform, stem_hash, stem, answer_json, 1 if correct else 0, _now(),
         1 if correct else 0),
    )
    conn.commit()


def find_memory(conn, platform: str, stem_hash: str, account_id: str) -> dict | None:
    row = conn.execute(
        "SELECT * FROM memories WHERE account_id = ? AND platform = ? AND stem_hash = ?",
        (account_id, platform, stem_hash),
    ).fetchone()
    return dict(row) if row else None


def add_log(conn, task_id: int | None, step: str, level: str, detail: str) -> None:
    conn.execute(
        "INSERT INTO logs(task_id, step, level, detail, created_at) VALUES(?,?,?,?,?)",
        (task_id, step, level, detail, _now()),
    )
    conn.commit()


def list_logs(conn, task_id: int, limit: int = 100) -> list[dict]:
    rows = conn.execute(
        "SELECT step, level, detail, created_at FROM logs WHERE task_id = ? "
        "ORDER BY id DESC LIMIT ?",
        (task_id, limit),
    ).fetchall()
    return [dict(row) for row in reversed(rows)]


def dump_json(value) -> str:
    return json.dumps(value, ensure_ascii=False)
