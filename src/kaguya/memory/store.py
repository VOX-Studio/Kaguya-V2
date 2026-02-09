"""SQLite-backed structured memory store."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import sqlite3
import threading
from typing import Iterable, Sequence


@dataclass(slots=True, frozen=True)
class MemoryItem:
    """Normalized record used for inventory and search responses."""

    table_name: str
    id: int
    title: str
    content: str
    tags: str
    importance: int
    created_at: str
    updated_at: str


class MemoryStore:
    """Thread-safe SQLite helper around Kaguya memory schema."""

    def __init__(self, db_path: str | Path | None = None) -> None:
        if db_path is None:
            db_path = Path.cwd() / ".kaguya" / "memory.sqlite3"
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._schema_path = Path(__file__).with_name("schema.sql")
        self._lock = threading.RLock()

    def ensure_schema(self) -> None:
        """Create all required tables and indexes if missing."""
        schema = self._schema_path.read_text(encoding="utf-8")
        with self._lock, self._connect() as conn:
            conn.executescript(schema)

    def add_fact(
        self,
        *,
        title: str,
        content: str,
        tags: str | Sequence[str] | None = None,
        importance: int = 3,
    ) -> int:
        """Insert one fact and return inserted row id."""
        safe_importance = _clamp_importance(importance)
        safe_tags = _tags_to_string(tags)
        with self._lock, self._connect() as conn:
            cursor = conn.execute(
                """
                INSERT INTO facts(title, content, tags, importance, updated_at)
                VALUES(?, ?, ?, ?, CURRENT_TIMESTAMP)
                """,
                (title.strip(), content.strip(), safe_tags, safe_importance),
            )
            return int(cursor.lastrowid)

    def upsert_preference(
        self,
        *,
        key: str,
        value: str,
        tags: str | Sequence[str] | None = None,
        importance: int = 4,
    ) -> None:
        """Insert or update a preference entry."""
        safe_importance = _clamp_importance(importance)
        safe_tags = _tags_to_string(tags)
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO preferences(key, value, tags, importance, updated_at)
                VALUES(?, ?, ?, ?, CURRENT_TIMESTAMP)
                ON CONFLICT(key) DO UPDATE SET
                    value = excluded.value,
                    tags = excluded.tags,
                    importance = excluded.importance,
                    updated_at = CURRENT_TIMESTAMP
                """,
                (key.strip(), value.strip(), safe_tags, safe_importance),
            )

    def get_preference(self, key: str) -> str | None:
        """Return preference value by key, or None when missing."""
        safe_key = key.strip()
        if not safe_key:
            return None
        with self._lock, self._connect() as conn:
            row = conn.execute(
                "SELECT value FROM preferences WHERE key = ?",
                (safe_key,),
            ).fetchone()
            if row is None:
                return None
            return str(row["value"])

    def add_knowledge_item(
        self,
        *,
        title: str,
        content: str,
        tags: str | Sequence[str] | None = None,
        source: str = "manual",
        importance: int = 3,
    ) -> int:
        """Insert one generic knowledge item."""
        safe_importance = _clamp_importance(importance)
        safe_tags = _tags_to_string(tags)
        with self._lock, self._connect() as conn:
            cursor = conn.execute(
                """
                INSERT INTO knowledge_items(
                    title, content, tags, source, importance, updated_at
                )
                VALUES(?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
                """,
                (title.strip(), content.strip(), safe_tags, source.strip(), safe_importance),
            )
            return int(cursor.lastrowid)

    def add_session_summary(
        self,
        *,
        session_label: str,
        title: str,
        summary: str,
        tags: str | Sequence[str] | None = None,
        importance: int = 2,
    ) -> int:
        """Insert or update one session summary."""
        safe_importance = _clamp_importance(importance)
        safe_tags = _tags_to_string(tags)
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO session_summaries(
                    session_label, title, summary, tags, importance, updated_at
                )
                VALUES(?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
                ON CONFLICT(session_label) DO UPDATE SET
                    title = excluded.title,
                    summary = excluded.summary,
                    tags = excluded.tags,
                    importance = excluded.importance,
                    updated_at = CURRENT_TIMESTAMP
                """,
                (session_label.strip(), title.strip(), summary.strip(), safe_tags, safe_importance),
            )
            cursor = conn.execute(
                "SELECT id FROM session_summaries WHERE session_label = ?",
                (session_label.strip(),),
            )
            row = cursor.fetchone()
            if row is None:
                raise RuntimeError("Failed to resolve session summary row")
            return int(row["id"])

    def get_counts(self) -> dict[str, int]:
        """Return row counts for every memory table."""
        tables = ("facts", "preferences", "knowledge_items", "session_summaries")
        counts: dict[str, int] = {}
        with self._lock, self._connect() as conn:
            for table_name in tables:
                row = conn.execute(f"SELECT COUNT(*) AS n FROM {table_name}").fetchone()
                counts[table_name] = int(row["n"] if row is not None else 0)
        return counts

    def get_inventory(self, limit_per_table: int = 5) -> dict[str, list[MemoryItem]]:
        """Return top entries per table sorted by importance and freshness."""
        safe_limit = max(1, int(limit_per_table))
        queries = {
            "facts": """
                SELECT id, title, content, tags, importance, created_at, updated_at
                FROM facts
                ORDER BY importance DESC, updated_at DESC
                LIMIT ?
            """,
            "preferences": """
                SELECT id, key AS title, value AS content, tags, importance, created_at, updated_at
                FROM preferences
                ORDER BY importance DESC, updated_at DESC
                LIMIT ?
            """,
            "knowledge_items": """
                SELECT id, title, content, tags, importance, created_at, updated_at
                FROM knowledge_items
                ORDER BY importance DESC, updated_at DESC
                LIMIT ?
            """,
            "session_summaries": """
                SELECT id, title, summary AS content, tags, importance, created_at, updated_at
                FROM session_summaries
                ORDER BY importance DESC, updated_at DESC
                LIMIT ?
            """,
        }
        with self._lock, self._connect() as conn:
            result: dict[str, list[MemoryItem]] = {}
            for table_name, query in queries.items():
                rows = conn.execute(query, (safe_limit,)).fetchall()
                result[table_name] = _rows_to_items(table_name, rows)
        return result

    def search_knowledge(self, query: str, limit: int = 8) -> list[MemoryItem]:
        """Search title/content/tags across all memory tables."""
        needle = query.strip()
        if not needle:
            return []

        safe_limit = max(1, int(limit))
        like = f"%{needle.casefold()}%"
        sql = """
            WITH all_items AS (
                SELECT 'facts' AS table_name, id, title, content, tags, importance, created_at, updated_at
                FROM facts
                UNION ALL
                SELECT 'preferences' AS table_name, id, key AS title, value AS content, tags, importance, created_at, updated_at
                FROM preferences
                UNION ALL
                SELECT 'knowledge_items' AS table_name, id, title, content, tags, importance, created_at, updated_at
                FROM knowledge_items
                UNION ALL
                SELECT 'session_summaries' AS table_name, id, title, summary AS content, tags, importance, created_at, updated_at
                FROM session_summaries
            )
            SELECT table_name, id, title, content, tags, importance, created_at, updated_at
            FROM all_items
            WHERE
                lower(title) LIKE ?
                OR lower(content) LIKE ?
                OR lower(tags) LIKE ?
            ORDER BY importance DESC, updated_at DESC
            LIMIT ?
        """
        with self._lock, self._connect() as conn:
            rows = conn.execute(sql, (like, like, like, safe_limit)).fetchall()
        return [
            MemoryItem(
                table_name=str(row["table_name"]),
                id=int(row["id"]),
                title=str(row["title"]),
                content=str(row["content"]),
                tags=str(row["tags"] or ""),
                importance=int(row["importance"]),
                created_at=str(row["created_at"]),
                updated_at=str(row["updated_at"]),
            )
            for row in rows
        ]

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=5.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        return conn


def _rows_to_items(table_name: str, rows: Iterable[sqlite3.Row]) -> list[MemoryItem]:
    items: list[MemoryItem] = []
    for row in rows:
        items.append(
            MemoryItem(
                table_name=table_name,
                id=int(row["id"]),
                title=str(row["title"]),
                content=str(row["content"]),
                tags=str(row["tags"] or ""),
                importance=int(row["importance"]),
                created_at=str(row["created_at"]),
                updated_at=str(row["updated_at"]),
            )
        )
    return items


def _tags_to_string(tags: str | Sequence[str] | None) -> str:
    if tags is None:
        return ""
    if isinstance(tags, str):
        return tags.strip()
    cleaned = [piece.strip() for piece in tags if piece and piece.strip()]
    return ", ".join(cleaned)


def _clamp_importance(value: int) -> int:
    return max(1, min(10, int(value)))
