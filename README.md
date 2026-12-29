# local-ai-study-tutor — Personalized Local AI Study Tutor

[![CI](https://github.com/vishalchoudhary182006-glitch/local-ai-study-tutor/actions/workflows/ci.yml/badge.svg)](https://github.com/vishalchoudhary182006-glitch/local-ai-study-tutor/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB.svg)](https://www.python.org/)

A privacy-first, local **AI Study Tutor** built in Python that ingests lecture notes (`.md`, `.txt`, or `.pdf`), organizes them into a **Topic Hierarchy** inside **SQLite**, retrieves relevant concepts with local **TF-IDF search**, generates and grades exam questions using a **Local LLM (Ollama)** with an automatic offline fallback, and schedules revisions using the **SM-2 Spaced Repetition** algorithm.

## Architecture

```mermaid
flowchart LR
    A[Lecture Notes<br/>.md / .txt / .pdf] --> B[Ingestion & Topic Parser<br/>ingest.py]
    B --> C[SQLite Knowledge Store<br/>+ TF-IDF Retrieval]
    C --> D[Local LLM / Offline Tutor<br/>Ollama + Fallback]
    D --> E[Student Quiz & Grading<br/>0-5 Quality Score]
    E --> F[SM-2 Spaced Repetition<br/>Mastery & Next Review]
    F --> C
```

## Key Features
- **Zero External Dependencies Core:** Runs out of the box on Python 3.10+ using only the standard library (`sqlite3`, `urllib.request`, `math`, `re`). Optional `pypdf` enables PDF lecture slides.
- **Topic Hierarchy Parsing** (`ingest.py`): Automatically splits Markdown/text notes into `Topic > Subtopic` chunks.
- **Local TF-IDF Retrieval** (`store.py`): Ranks the most relevant study chunks for any search query completely offline.
- **Local LLM + Offline Fallback** (`tutor.py`): Connects to local **Ollama** (`http://localhost:11434`) for semantic question generation and JSON-structured grading, automatically falling back to a deterministic keyword-coverage grader when Ollama is offline.
- **SM-2 Spaced Repetition Engine** (`scheduler.py`): Tracks repetitions, ease factor, mastery score (`0%–100%`), and next review date, prioritizing lowest-mastery due topics first.

## Sample Demo Output (`python app.py --demo`)

```text
=== Personalized Local AI Study Tutor: Interactive Demo ===

Ingested 3 study chunk(s) from 'java_oop_notes.md'.

--- 1. Local TF-IDF Retrieval: search('polymorphism dynamic dispatch') ---
[Score: 0.2586] Java OOP & Computer Science Foundations > Inheritance and Polymorphism (Mastery: 0%)
  Inheritance lets a subclass reuse and extend behavior from a superclass...

--- 2. Simulated Quiz & SM-2 Mastery Update ---
 Question    : Explain the core concept and key details of 'Encapsulation' ...
 Grade       : 5/5 (offline-heuristic)
 Feedback    : Strong recall! Covered key concepts (access, bundles, class, data, encapsulation).
 Mastery     : 0% -> 56% | Next review in 1 day(s)

--- 3. Updated Dashboard ---
=== Study Tutor Dashboard ===
 Total Topics  : 3
 Due Now       : 2
 Total Reviews : 1
 Avg Mastery   : 19%
```

## Quickstart

### 1. Run the Automated Tests
```bash
python test_tutor.py
```

### 2. Run the Self-Contained Demo
```bash
python app.py --demo
```

### 3. Use With Your Own Study Notes
```bash
python app.py ingest sample_notes/java_oop_notes.md
python app.py search "polymorphism"
python app.py quiz
python app.py stats
```
*(Optional: Start [Ollama](https://ollama.com) with `ollama run llama3.2` for local LLM question generation and grading, or pass `--no-llm` for instant offline mode. For PDF files, install `pip install pypdf`.)*

## Project Structure
- `ingest.py` — `.md` / `.txt` / `.pdf` text extraction and `Topic > Subtopic` parser
- `store.py` — SQLite persistence for topics, mastery, quiz history, and local TF-IDF retrieval
- `scheduler.py` — SM-2 spaced repetition algorithm & mastery scoring
- `tutor.py` — Local Ollama LLM client + automatic offline fallback grader
- `app.py` — CLI (`ingest`, `quiz`, `search`, `stats`, `--demo`)
- `test_tutor.py` — Automated unit & end-to-end test suite
- `.github/workflows/ci.yml` — GitHub Actions CI matrix (Ubuntu + Windows, Python 3.11 & 3.12)

## Author
**Vishal Choudhary** — B.Sc. Computer Science (Informatik), Technische Universität Darmstadt
