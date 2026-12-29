"""
Module 3: SQLite Knowledge Store & Local Retrieval Engine (store.py)

Persists study chunks, mastery scores, SM-2 spaced repetition schedules, and
quiz attempts in a local SQLite database. Provides lightweight TF-IDF keyword
retrieval so the tutor works 100% offline with zero external dependencies.
"""

from collections import Counter
from contextlib import contextmanager
from datetime import datetime, timezone
import math
from pathlib import Path
import re
import sqlite3
from typing import Any, Iterator

from ingest import StudyChunk
from scheduler import ScheduleState

TOKEN_RE = re.compile(r"[a-zA-Z0-9äöüÄÖÜß]+")


def tokenize(text: str) -> list[str]:
    return [t.lower() for t in TOKEN_RE.findall(text) if len(t) > 2]


class StudyStore:
    def __init__(self, db_path: Path):
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS chunks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    topic TEXT NOT NULL,
                    subtopic TEXT NOT NULL,
                    content TEXT NOT NULL,
                    source_file TEXT NOT NULL,
                    repetitions INTEGER NOT NULL DEFAULT 0,
                    interval_days INTEGER NOT NULL DEFAULT 0,
                    ease_factor REAL NOT NULL DEFAULT 2.5,
                    mastery REAL NOT NULL DEFAULT 0.0,
                    next_review_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS quiz_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    chunk_id INTEGER NOT NULL,
                    question TEXT NOT NULL,
                    user_answer TEXT NOT NULL,
                    quality INTEGER NOT NULL,
                    feedback TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (chunk_id) REFERENCES chunks(id)
                );
                """
            )

    def add_chunks(self, chunks: list[StudyChunk]) -> int:
        now_iso = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            for c in chunks:
                conn.execute(
                    """
                    INSERT INTO chunks (topic, subtopic, content, source_file, next_review_at)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (c.topic, c.subtopic, c.content, c.source_file, now_iso),
                )
        return len(chunks)

    def get_all_chunks(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM chunks ORDER BY id ASC").fetchall()
            return [dict(r) for r in rows]

    def get_next_due_chunk(self, now: datetime | None = None) -> dict[str, Any] | None:
        """Pick the lowest-mastery chunk that is currently due for revision."""
        now_iso = (now or datetime.now(timezone.utc)).isoformat()
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT * FROM chunks
                WHERE next_review_at <= ?
                ORDER BY mastery ASC, next_review_at ASC
                LIMIT 1
                """,
                (now_iso,),
            ).fetchone()
            return dict(row) if row else None

    def save_review(
        self,
        chunk_id: int,
        question: str,
        user_answer: str,
        quality: int,
        feedback: str,
        state: ScheduleState,
    ) -> None:
        now_iso = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE chunks
                SET repetitions = ?, interval_days = ?, ease_factor = ?,
                    mastery = ?, next_review_at = ?
                WHERE id = ?
                """,
                (
                    state.repetitions,
                    state.interval_days,
                    state.ease_factor,
                    state.mastery,
                    state.next_review_at,
                    chunk_id,
                ),
            )
            conn.execute(
                """
                INSERT INTO quiz_history (chunk_id, question, user_answer, quality, feedback, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (chunk_id, question, user_answer, quality, feedback, now_iso),
            )

    def search(self, query: str, top_k: int = 3) -> list[tuple[float, dict[str, Any]]]:
        """Lightweight local TF-IDF retrieval over stored study chunks."""
        chunks = self.get_all_chunks()
        if not chunks:
            return []

        q_tokens = set(tokenize(query))
        if not q_tokens:
            return []

        docs = [tokenize(f"{c['topic']} {c['subtopic']} {c['content']}") for c in chunks]
        n_docs = len(docs)
        df = Counter(tok for doc in docs for tok in set(doc))

        scored: list[tuple[float, dict[str, Any]]] = []
        for chunk, doc_tokens in zip(chunks, docs):
            if not doc_tokens:
                continue
            tf = Counter(doc_tokens)
            score = 0.0
            for tok in q_tokens:
                if tok in tf:
                    idf = math.log((n_docs + 1) / (df[tok] + 1)) + 1.0
                    score += (tf[tok] / len(doc_tokens)) * idf
            if score > 0:
                scored.append((round(score, 4), chunk))

        scored.sort(key=lambda item: item[0], reverse=True)
        return scored[:top_k]

    def summary_stats(self) -> dict[str, Any]:
        with self._connect() as conn:
            total = conn.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]
            avg_mastery = conn.execute("SELECT COALESCE(AVG(mastery), 0.0) FROM chunks").fetchone()[0]
            reviews = conn.execute("SELECT COUNT(*) FROM quiz_history").fetchone()[0]
            now_iso = datetime.now(timezone.utc).isoformat()
            due = conn.execute(
                "SELECT COUNT(*) FROM chunks WHERE next_review_at <= ?", (now_iso,)
            ).fetchone()[0]
        return {
            "total_topics": total,
            "due_now": due,
            "total_reviews": reviews,
            "avg_mastery": round(avg_mastery, 2),
        }
