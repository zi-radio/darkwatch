import sqlite3
import json
import threading
from pathlib import Path


class Database:
    def __init__(self, db_path: str):
        self._lock = threading.Lock()
        self._path = db_path
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._init_schema()

    def _init_schema(self):
        with self._lock:
            self._conn.executescript("""
                CREATE TABLE IF NOT EXISTS raw_events (
                    id          INTEGER PRIMARY KEY AUTOINCREMENT,
                    source_type TEXT    NOT NULL,
                    source_name TEXT    NOT NULL,
                    raw_text    TEXT    NOT NULL,
                    url         TEXT,
                    author      TEXT,
                    collected_at DATETIME DEFAULT (datetime('now')),
                    hash        TEXT    UNIQUE
                );

                CREATE TABLE IF NOT EXISTS entities (
                    id          INTEGER PRIMARY KEY AUTOINCREMENT,
                    entity_type TEXT    NOT NULL,
                    entity_value TEXT   NOT NULL,
                    first_seen  DATETIME DEFAULT (datetime('now')),
                    last_seen   DATETIME DEFAULT (datetime('now')),
                    risk_score  REAL    DEFAULT 0.0,
                    metadata    TEXT    DEFAULT '{}',
                    UNIQUE(entity_type, entity_value)
                );

                CREATE TABLE IF NOT EXISTS entity_links (
                    id          INTEGER PRIMARY KEY AUTOINCREMENT,
                    entity_a_id INTEGER NOT NULL REFERENCES entities(id),
                    entity_b_id INTEGER NOT NULL REFERENCES entities(id),
                    link_type   TEXT    DEFAULT 'cooccurrence',
                    weight      INTEGER DEFAULT 1,
                    first_seen  DATETIME DEFAULT (datetime('now')),
                    last_seen   DATETIME DEFAULT (datetime('now')),
                    UNIQUE(entity_a_id, entity_b_id, link_type)
                );

                CREATE TABLE IF NOT EXISTS alerts (
                    id          INTEGER PRIMARY KEY AUTOINCREMENT,
                    entity_id   INTEGER REFERENCES entities(id),
                    severity    TEXT    DEFAULT 'info',
                    message     TEXT    NOT NULL,
                    notified    INTEGER DEFAULT 0,
                    created_at  DATETIME DEFAULT (datetime('now'))
                );

                CREATE INDEX IF NOT EXISTS idx_entities_type_value
                    ON entities(entity_type, entity_value);
                CREATE INDEX IF NOT EXISTS idx_entity_links_ab
                    ON entity_links(entity_a_id, entity_b_id);
            """)
            self._conn.commit()

    def insert_event(self, source_type: str, source_name: str,
                     raw_text: str, url: str = None,
                     author: str = None, hash_: str = None) -> int | None:
        with self._lock:
            try:
                cur = self._conn.execute(
                    """INSERT OR IGNORE INTO raw_events
                       (source_type, source_name, raw_text, url, author, hash)
                       VALUES (?, ?, ?, ?, ?, ?)""",
                    (source_type, source_name, raw_text, url, author, hash_),
                )
                self._conn.commit()
                return cur.lastrowid
            except sqlite3.IntegrityError:
                return None

    def upsert_entity(self, entity_type: str, entity_value: str) -> int:
        with self._lock:
            cur = self._conn.execute(
                """INSERT INTO entities (entity_type, entity_value)
                   VALUES (?, ?)
                   ON CONFLICT(entity_type, entity_value) DO UPDATE SET
                       last_seen = datetime('now'),
                       risk_score = MIN(10.0, risk_score + 0.5)""",
                (entity_type, entity_value),
            )
            self._conn.commit()
            if cur.lastrowid:
                return cur.lastrowid
            row = self._conn.execute(
                "SELECT id FROM entities WHERE entity_type=? AND entity_value=?",
                (entity_type, entity_value),
            ).fetchone()
            return row["id"] if row else 0

    def upsert_link(self, entity_a_id: int, entity_b_id: int,
                    link_type: str = "cooccurrence"):
        if entity_a_id == entity_b_id:
            return
        a, b = sorted((entity_a_id, entity_b_id))
        with self._lock:
            self._conn.execute(
                """INSERT INTO entity_links (entity_a_id, entity_b_id, link_type, weight)
                   VALUES (?, ?, ?, 1)
                   ON CONFLICT(entity_a_id, entity_b_id, link_type) DO UPDATE SET
                       weight = weight + 1,
                       last_seen = datetime('now')""",
                (a, b, link_type),
            )
            self._conn.commit()

    def insert_alert(self, entity_id: int, severity: str, message: str):
        with self._lock:
            self._conn.execute(
                "INSERT INTO alerts (entity_id, severity, message) VALUES (?, ?, ?)",
                (entity_id, severity, message),
            )
            self._conn.commit()

    def get_unnotified_alerts(self) -> list[sqlite3.Row]:
        with self._lock:
            return self._conn.execute(
                "SELECT * FROM alerts WHERE notified = 0 ORDER BY severity DESC"
            ).fetchall()

    def mark_notified(self, alert_id: int):
        with self._lock:
            self._conn.execute(
                "UPDATE alerts SET notified = 1 WHERE id = ?", (alert_id,))
            self._conn.commit()

    def get_graph_data(self) -> dict:
        with self._lock:
            nodes = self._conn.execute(
                "SELECT id, entity_type, entity_value, risk_score FROM entities"
            ).fetchall()
            edges = self._conn.execute(
                "SELECT entity_a_id, entity_b_id, weight, link_type FROM entity_links"
            ).fetchall()
        return {
            "nodes": [dict(n) for n in nodes],
            "edges": [dict(e) for e in edges],
        }

    def search_entities(self, query: str) -> list[sqlite3.Row]:
        with self._lock:
            return self._conn.execute(
                "SELECT * FROM entities WHERE entity_value LIKE ? ORDER BY risk_score DESC LIMIT 50",
                (f"%{query}%",),
            ).fetchall()

    def close(self):
        self._conn.close()
