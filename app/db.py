"""SQLite 持久化：任务表、定时表、抖音授权令牌。"""
import sqlite3
import json
from datetime import datetime
from pathlib import Path
from app.config import settings

DB_PATH = settings.db_path


def _conn():
    Path(DB_PATH).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with _conn() as c:
        c.executescript(
            """
            CREATE TABLE IF NOT EXISTS tasks (
                id TEXT PRIMARY KEY,
                description TEXT,
                style TEXT,
                publish_mode TEXT,
                status TEXT,
                title TEXT,
                tags TEXT,
                final_video TEXT,
                error TEXT,
                schedule_id TEXT,
                created_at TEXT,
                updated_at TEXT
            );
            CREATE TABLE IF NOT EXISTS schedules (
                id TEXT PRIMARY KEY,
                description TEXT,
                style TEXT,
                publish_mode TEXT,
                cron TEXT,
                next_run TEXT,
                enabled INTEGER DEFAULT 1,
                created_at TEXT
            );
            CREATE TABLE IF NOT EXISTS kv (
                key TEXT PRIMARY KEY,
                value TEXT
            );
            """
        )


def _now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def create_task(tid, description, style, publish_mode, schedule_id=None):
    with _conn() as c:
        c.execute(
            "INSERT INTO tasks (id,description,style,publish_mode,status,created_at,updated_at,schedule_id) "
            "VALUES (?,?,?,?,?,?,?,?)",
            (tid, description, style, publish_mode, "pending", _now(), _now(), schedule_id),
        )


def get_task(tid):
    with _conn() as c:
        row = c.execute("SELECT * FROM tasks WHERE id=?", (tid,)).fetchone()
    return dict(row) if row else None


def update_task(tid, **fields):
    fields["updated_at"] = _now()
    cols = ", ".join(f"{k}=?" for k in fields)
    vals = list(fields.values()) + [tid]
    with _conn() as c:
        c.execute(f"UPDATE tasks SET {cols} WHERE id=?", vals)


def list_tasks(limit=50):
    with _conn() as c:
        rows = c.execute(
            "SELECT * FROM tasks ORDER BY created_at DESC LIMIT ?", (limit,)
        ).fetchall()
    return [dict(r) for r in rows]


def create_schedule(sid, description, style, publish_mode, cron, next_run):
    with _conn() as c:
        c.execute(
            "INSERT INTO schedules (id,description,style,publish_mode,cron,next_run,created_at) "
            "VALUES (?,?,?,?,?,?,?)",
            (sid, description, style, publish_mode, cron, next_run, _now()),
        )


def list_schedules():
    with _conn() as c:
        rows = c.execute("SELECT * FROM schedules ORDER BY created_at DESC").fetchall()
    return [dict(r) for r in rows]


def delete_schedule(sid):
    with _conn() as c:
        c.execute("DELETE FROM schedules WHERE id=?", (sid,))


def set_kv(key, value):
    with _conn() as c:
        c.execute(
            "INSERT INTO kv(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=?",
            (key, value, value),
        )


def get_kv(key, default=None):
    with _conn() as c:
        row = c.execute("SELECT value FROM kv WHERE key=?", (key,)).fetchone()
    return row["value"] if row else default


def set_douyin_token(access_token, open_id, refresh_token="", expires_in=0):
    set_kv("douyin_token", json.dumps({
        "access_token": access_token, "open_id": open_id,
        "refresh_token": refresh_token, "expires_in": expires_in,
        "updated_at": _now(),
    }))


def get_douyin_token():
    raw = get_kv("douyin_token")
    return json.loads(raw) if raw else None
