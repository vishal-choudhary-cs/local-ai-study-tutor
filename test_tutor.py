"""Automated unit and end-to-end tests for local-ai-study-tutor."""

from datetime import datetime, timezone
from pathlib import Path
import tempfile

from ingest import ingest_file
from scheduler import update_schedule
from store import StudyStore
from tutor import LocalTutor


def run_tests() -> None:
    sample_file = Path(__file__).parent / "sample_notes" / "java_oop_notes.md"

    # 1. Ingestion & Topic Hierarchy
    chunks = ingest_file(sample_file)
    assert len(chunks) == 3
    assert chunks[0].topic == "Java OOP & Computer Science Foundations"
    assert chunks[0].subtopic == "Encapsulation"
    print("[PASS] Markdown topic hierarchy parsed into 3 chunks")

    # 2. SM-2 Spaced Repetition Math
    now = datetime(2026, 12, 29, 12, 0, tzinfo=timezone.utc)
    s1 = update_schedule(quality=5, repetitions=0, interval_days=0, ease_factor=2.5, now=now)
    assert s1.repetitions == 1 and s1.interval_days == 1 and s1.ease_factor == 2.6
    s2 = update_schedule(quality=4, repetitions=s1.repetitions, interval_days=s1.interval_days, ease_factor=s1.ease_factor, now=now)
    assert s2.repetitions == 2 and s2.interval_days == 6
    s_fail = update_schedule(quality=1, repetitions=2, interval_days=6, ease_factor=2.5, now=now)
    assert s_fail.repetitions == 0 and s_fail.interval_days == 1
    print("[PASS] SM-2 spaced repetition intervals & streak reset verified")

    # 3. SQLite Store + TF-IDF Retrieval + Offline Quiz Grading
    with tempfile.TemporaryDirectory() as tmp:
        db_path = Path(tmp) / "test.db"
        store = StudyStore(db_path)
        assert store.add_chunks(chunks) == 3

        hits = store.search("polymorphism dynamic dispatch", top_k=2)
        assert len(hits) >= 1 and hits[0][1]["subtopic"] == "Inheritance and Polymorphism"
        print("[PASS] Local TF-IDF retrieval ranked Polymorphism #1")

        due = store.get_next_due_chunk()
        assert due is not None
        tutor = LocalTutor()
        q = tutor.generate_question(due["topic"], due["subtopic"], due["content"], use_llm=False)

        strong = tutor.grade_answer(
            q,
            due["content"],
            "Encapsulation bundles data fields and methods inside a class using private modifiers and getters/setters.",
            use_llm=False,
        )
        assert strong.quality >= 4

        weak = tutor.grade_answer(q, due["content"], "I forgot this completely.", use_llm=False)
        assert weak.quality <= 2

        new_state = update_schedule(strong.quality, due["repetitions"], due["interval_days"], due["ease_factor"], now=now)
        store.save_review(due["id"], q, "Encapsulation answer", strong.quality, strong.feedback, new_state)

        stats = store.summary_stats()
        assert stats["total_topics"] == 3 and stats["total_reviews"] == 1 and stats["avg_mastery"] > 0
        print("[PASS] End-to-end quiz, grading, mastery persistence, and dashboard stats")

    print("\nALL LOCAL AI STUDY TUTOR TESTS PASSED!")


if __name__ == "__main__":
    run_tests()
