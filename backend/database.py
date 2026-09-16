import json
import os
import sqlite3
from datetime import datetime, timezone
from typing import Any, List, Optional, Dict

DATABASE_PATH = os.environ.get(
    "LECTURE_DATABASE_PATH",
    os.path.join(os.path.dirname(__file__), "lectures.db"),
)

def get_connection() -> sqlite3.Connection:
    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row
    return connection

def init_db() -> None:
    """Initialize database tables and automatically migrate missing columns."""
    with get_connection() as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS lectures (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                url TEXT NOT NULL,
                title TEXT NOT NULL,
                summary TEXT NOT NULL DEFAULT '',
                notes TEXT NOT NULL DEFAULT '',
                sections TEXT NOT NULL DEFAULT '[]',
                takeaways TEXT NOT NULL DEFAULT '[]',
                concepts TEXT NOT NULL DEFAULT '[]',
                concepts_detail TEXT NOT NULL DEFAULT '[]',
                graph TEXT NOT NULL DEFAULT '{"nodes": [], "edges": []}',
                flashcards TEXT NOT NULL DEFAULT '[]',
                source TEXT NOT NULL DEFAULT '',
                transcript_length INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            )
            """
        )
        
        # Check if new columns exist, if not add them safely
        cursor = connection.execute("PRAGMA table_info(lectures)")
        existing_cols = {row["name"] for row in cursor.fetchall()}
        
        needed_columns = {
            "takeaways": "TEXT NOT NULL DEFAULT '[]'",
            "flashcards": "TEXT NOT NULL DEFAULT '[]'",
        }
        for col, col_def in needed_columns.items():
            if col not in existing_cols:
                try:
                    connection.execute(f"ALTER TABLE lectures ADD COLUMN {col} {col_def}")
                except Exception:
                    pass

def _decode_lecture(row: sqlite3.Row) -> Dict[str, Any]:
    lecture = dict(row)
    json_fields = ("sections", "takeaways", "concepts", "concepts_detail", "graph", "flashcards")
    for field in json_fields:
        if field in lecture and isinstance(lecture[field], str):
            try:
                lecture[field] = json.loads(lecture[field])
            except Exception:
                lecture[field] = [] if field != "graph" else {"nodes": [], "edges": []}
    return lecture

def save_lecture(url: str, result: Dict[str, Any]) -> Dict[str, Any]:
    created_at = datetime.now(timezone.utc).isoformat()
    with get_connection() as connection:
        cursor = connection.execute(
            """
            INSERT INTO lectures (
                url, title, summary, notes, sections, takeaways, concepts, concepts_detail,
                graph, flashcards, source, transcript_length, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                url,
                result.get("title", "Lecture Notes"),
                result.get("summary", ""),
                result.get("notes", ""),
                json.dumps(result.get("sections", [])),
                json.dumps(result.get("takeaways", [])),
                json.dumps(result.get("concepts", [])),
                json.dumps(result.get("concepts_detail", [])),
                json.dumps(result.get("graph", {"nodes": [], "edges": []})),
                json.dumps(result.get("flashcards", [])),
                result.get("source", "hybrid"),
                result.get("transcript_length", 0),
                created_at,
            ),
        )
        lecture_id = cursor.lastrowid

    saved = get_lecture(lecture_id)
    if saved is None:
        raise RuntimeError("Failed to retrieve newly saved lecture.")
    return saved

def list_lectures(limit: int = 100, query: Optional[str] = None) -> List[Dict[str, Any]]:
    with get_connection() as connection:
        if query and query.strip():
            wildcard = f"%{query.strip()}%"
            rows = connection.execute(
                """
                SELECT * FROM lectures 
                WHERE title LIKE ? OR summary LIKE ? OR url LIKE ?
                ORDER BY created_at DESC LIMIT ?
                """,
                (wildcard, wildcard, wildcard, limit),
            ).fetchall()
        else:
            rows = connection.execute(
                "SELECT * FROM lectures ORDER BY created_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
    return [_decode_lecture(row) for row in rows]

def get_lecture(lecture_id: int) -> Optional[Dict[str, Any]]:
    with get_connection() as connection:
        row = connection.execute(
            "SELECT * FROM lectures WHERE id = ?",
            (lecture_id,),
        ).fetchone()
    return _decode_lecture(row) if row else None

def delete_lecture(lecture_id: int) -> bool:
    with get_connection() as connection:
        cursor = connection.execute("DELETE FROM lectures WHERE id = ?", (lecture_id,))
    return cursor.rowcount > 0
