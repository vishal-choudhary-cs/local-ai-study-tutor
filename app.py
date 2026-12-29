"""
Module 5: CLI Entry Point & Interactive Demo (app.py)

Usage:
  python app.py --demo                    # Run automated local walkthrough
  python app.py ingest <path/to/file.md>  # Ingest .md, .txt, or .pdf notes
  python app.py quiz                      # Practice the next due topic
  python app.py search "<query>"          # Retrieve relevant study chunks
  python app.py stats                     # View mastery & review dashboard
"""

import argparse
from pathlib import Path

from ingest import ingest_file
from scheduler import update_schedule
from store import StudyStore
from tutor import LocalTutor

DEFAULT_DB = Path(__file__).parent / "data" / "study_tutor.db"


def cmd_ingest(store: StudyStore, file_path: Path) -> None:
    chunks = ingest_file(file_path)
    count = store.add_chunks(chunks)
    print(f"Ingested {count} study chunk(s) from '{file_path.name}'.")


def cmd_search(store: StudyStore, query: str) -> None:
    results = store.search(query, top_k=3)
    if not results:
        print("No matching study notes found.")
        return
    for score, chunk in results:
        print(f"\n[Score: {score}] {chunk['topic']} > {chunk['subtopic']} (Mastery: {chunk['mastery']:.0%})")
        print(f"  {chunk['content'][:160]}...")


def cmd_stats(store: StudyStore) -> None:
    stats = store.summary_stats()
    print("=== Study Tutor Dashboard ===")
    print(f" Total Topics  : {stats['total_topics']}")
    print(f" Due Now       : {stats['due_now']}")
    print(f" Total Reviews : {stats['total_reviews']}")
    print(f" Avg Mastery   : {stats['avg_mastery']:.0%}")


def cmd_quiz(store: StudyStore, tutor: LocalTutor, use_llm: bool = True) -> None:
    chunk = store.get_next_due_chunk()
    if not chunk:
        print("All caught up! No topics are currently due for review.")
        return

    print(f"\nTopic   : {chunk['topic']} > {chunk['subtopic']}")
    print(f"Mastery : {chunk['mastery']:.0%} | Reps: {chunk['repetitions']} | Ease: {chunk['ease_factor']}")
    question = tutor.generate_question(chunk["topic"], chunk["subtopic"], chunk["content"], use_llm=use_llm)
    print(f"\nQuestion: {question}\n")

    user_answer = input("Your answer: ")
    grade = tutor.grade_answer(question, chunk["content"], user_answer, use_llm=use_llm)
    new_state = update_schedule(
        quality=grade.quality,
        repetitions=chunk["repetitions"],
        interval_days=chunk["interval_days"],
        ease_factor=chunk["ease_factor"],
    )
    store.save_review(chunk["id"], question, user_answer, grade.quality, grade.feedback, new_state)

    print(f"\nScore        : {grade.quality}/5 ({grade.backend})")
    print(f"Feedback     : {grade.feedback}")
    print(f"New Mastery  : {new_state.mastery:.0%} | Next review in {new_state.interval_days} day(s)")


def run_demo() -> None:
    demo_db = Path(__file__).parent / "data" / "demo_tutor.db"
    if demo_db.exists():
        demo_db.unlink()

    store = StudyStore(demo_db)
    tutor = LocalTutor()
    sample_file = Path(__file__).parent / "sample_notes" / "java_oop_notes.md"

    print("=== Personalized Local AI Study Tutor: Interactive Demo ===\n")
    cmd_ingest(store, sample_file)

    print("\n--- 1. Local TF-IDF Retrieval: search('polymorphism dynamic dispatch') ---")
    cmd_search(store, "polymorphism dynamic dispatch")

    print("\n--- 2. Simulated Quiz & SM-2 Mastery Update ---")
    chunk = store.get_next_due_chunk()
    assert chunk is not None
    q = tutor.generate_question(chunk["topic"], chunk["subtopic"], chunk["content"], use_llm=False)
    sample_ans = (
        "Encapsulation bundles data fields and methods inside a class using private access "
        "modifiers, and getters or setters protect object invariants."
    )
    grade = tutor.grade_answer(q, chunk["content"], sample_ans, use_llm=False)
    state = update_schedule(grade.quality, chunk["repetitions"], chunk["interval_days"], chunk["ease_factor"])
    store.save_review(chunk["id"], q, sample_ans, grade.quality, grade.feedback, state)

    print(f" Question    : {q}")
    print(f" Answer      : {sample_ans}")
    print(f" Grade       : {grade.quality}/5 ({grade.backend})")
    print(f" Feedback    : {grade.feedback}")
    print(f" Mastery     : 0% -> {state.mastery:.0%} | Next review in {state.interval_days} day(s)")

    print("\n--- 3. Updated Dashboard ---")
    cmd_stats(store)


def main() -> None:
    parser = argparse.ArgumentParser(description="Personalized Local AI Study Tutor")
    parser.add_argument("--demo", action="store_true", help="Run a self-contained demo")
    parser.add_argument("--no-llm", action="store_true", help="Skip Ollama and use offline grader")
    sub = parser.add_subparsers(dest="command")

    p_ing = sub.add_parser("ingest", help="Ingest a .md, .txt, or .pdf study file")
    p_ing.add_argument("file", type=Path)

    sub.add_parser("quiz", help="Quiz the next due topic")
    sub.add_parser("stats", help="Show mastery dashboard")

    p_search = sub.add_parser("search", help="Search stored study notes")
    p_search.add_argument("query", type=str)

    args = parser.parse_args()
    if args.demo:
        run_demo()
        return

    store = StudyStore(DEFAULT_DB)
    tutor = LocalTutor()

    if args.command == "ingest":
        cmd_ingest(store, args.file)
    elif args.command == "quiz":
        cmd_quiz(store, tutor, use_llm=not args.no_llm)
    elif args.command == "search":
        cmd_search(store, args.query)
    elif args.command == "stats":
        cmd_stats(store)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
