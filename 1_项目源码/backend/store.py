"""每次操作独立连接；不在 SQLite 保存任何凭据。"""
import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path


def now():
    return datetime.now(timezone.utc).isoformat()


class Store:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.executescript("""
            PRAGMA journal_mode=WAL;
            CREATE TABLE IF NOT EXISTS runs (
                run_id TEXT PRIMARY KEY, status TEXT NOT NULL, created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL, result_json TEXT, error TEXT);
            CREATE TABLE IF NOT EXISTS events (
                run_id TEXT NOT NULL, seq INTEGER NOT NULL, event_json TEXT NOT NULL,
                PRIMARY KEY(run_id,seq));
            CREATE TABLE IF NOT EXISTS agent_records (
                run_id TEXT NOT NULL, agent TEXT NOT NULL, iteration INTEGER NOT NULL,
                payload_json TEXT NOT NULL, created_at TEXT NOT NULL,
                PRIMARY KEY(run_id,agent,iteration));
            """)
            db.execute("UPDATE runs SET status='interrupted',error='上次服务退出，任务中断，请重新提交',updated_at=? WHERE status='running'", (now(),))

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=15)
        db.row_factory = sqlite3.Row
        try:
            with db:
                yield db
        finally:
            # sqlite连接的with只负责事务，不负责close；Windows文件锁必须显式释放。
            db.close()

    def create(self, run_id):
        with self.connect() as db:
            db.execute("INSERT INTO runs VALUES (?,?,?,?,NULL,NULL)", (run_id, "waiting", now(), now()))

    def get(self, run_id):
        with self.connect() as db:
            row = db.execute("SELECT * FROM runs WHERE run_id=?", (run_id,)).fetchone()
        if row is None:
            return None
        result = dict(row)
        result["result"] = json.loads(result.pop("result_json") or "null")
        return result

    def claim(self, run_id):
        with self.connect() as db:
            return db.execute("UPDATE runs SET status='running',updated_at=? WHERE run_id=? AND status='waiting'", (now(), run_id)).rowcount == 1

    def finish(self, run_id, status, result=None, error=None):
        with self.connect() as db:
            db.execute("UPDATE runs SET status=?,updated_at=?,result_json=?,error=? WHERE run_id=?", (status, now(), json.dumps(result, ensure_ascii=False) if result else None, error, run_id))

    def record(self, run_id, agent, iteration, payload):
        with self.connect() as db:
            db.execute("INSERT OR REPLACE INTO agent_records VALUES (?,?,?,?,?)", (run_id, agent, iteration, json.dumps(payload, ensure_ascii=False), now()))

    def add_event(self, run_id, event):
        with self.connect() as db:
            seq = db.execute("SELECT COALESCE(MAX(seq),0)+1 FROM events WHERE run_id=?", (run_id,)).fetchone()[0]
            event = {**event, "run_id": run_id, "seq": seq, "at": now()}
            db.execute("INSERT INTO events VALUES (?,?,?)", (run_id, seq, json.dumps(event, ensure_ascii=False)))
        return event

    def events(self, run_id, after=0):
        with self.connect() as db:
            rows = db.execute("SELECT event_json FROM events WHERE run_id=? AND seq>? ORDER BY seq", (run_id, after)).fetchall()
        return [json.loads(row[0]) for row in rows]
